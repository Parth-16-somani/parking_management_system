"""Automated alert engine.

Runs in the background every ALERT_INTERVAL_SECONDS and sends SMS/WhatsApp
alerts (via Twilio) for:
  1. Overstay  - a vehicle has been parked longer than its allowed hours.
  2. Capacity  - a lot has reached CAPACITY_ALERT_THRESHOLD of its capacity
                 (admins are notified).

Redis is used to de-duplicate alerts so nobody gets spammed every cycle.
"""
import asyncio
import logging
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from .cache import redis_client
from .config import settings
from .database import SessionLocal
from .models import ParkingLot, ParkingSession, Role, SessionStatus, User, utcnow
from .notifications import send_alert

logger = logging.getLogger("alert_engine")


def _overstay_alerts(db: Session) -> int:
    sent = 0
    now = utcnow()
    sessions = (
        db.query(ParkingSession)
        .filter(ParkingSession.status == SessionStatus.active, ParkingSession.alert_sent.is_(False))
        .all()
    )
    for s in sessions:
        if now < s.entry_time + timedelta(hours=s.max_hours):
            continue
        key = f"alert:overstay:{s.id}"
        if not redis_client.set(key, 1, nx=True, ex=86400):
            continue  # already alerted
        parked_hours = (now - s.entry_time).total_seconds() / 3600
        body = (
            f"Parking alert: vehicle {s.plate_number} has been parked for "
            f"{parked_hours:.1f}h, exceeding the {s.max_hours:g}h limit. "
            f"Please exit soon to avoid extra charges."
        )
        if send_alert(s.notify_phone, body, s.channel.value):
            s.alert_sent = True
            sent += 1
        else:
            redis_client.delete(key)  # retry next cycle
    db.commit()
    return sent


def _capacity_alerts(db: Session) -> int:
    sent = 0
    admins = db.query(User).filter(User.role == Role.admin, User.is_active.is_(True), User.phone.isnot(None)).all()
    for lot in db.query(ParkingLot).all():
        occupied = (
            db.query(func.count(ParkingSession.id))
            .filter(ParkingSession.lot_id == lot.id, ParkingSession.status == SessionStatus.active)
            .scalar()
        )
        if occupied < lot.capacity * settings.capacity_alert_threshold:
            continue
        if not redis_client.set(f"alert:capacity:{lot.id}", 1, nx=True, ex=1800):
            continue  # alerted in the last 30 minutes
        body = f"Capacity alert: '{lot.name}' is {occupied}/{lot.capacity} full."
        for admin in admins:
            if send_alert(admin.phone, body, "sms"):
                sent += 1
    return sent


def run_alert_cycle() -> dict:
    db = SessionLocal()
    try:
        return {"overstay_alerts": _overstay_alerts(db), "capacity_alerts": _capacity_alerts(db)}
    finally:
        db.close()


async def alert_loop() -> None:
    while True:
        try:
            result = await asyncio.to_thread(run_alert_cycle)
            if any(result.values()):
                logger.info("Alert cycle: %s", result)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Alert cycle failed")
        await asyncio.sleep(settings.alert_interval_seconds)
