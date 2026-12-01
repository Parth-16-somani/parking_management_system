import math

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user, staff_only
from ..models import ParkingLot, ParkingSession, Role, SessionStatus, User, utcnow
from ..notifications import send_alert
from ..schemas import EntryRequest, SessionOut
from ..services import get_availability, invalidate_availability

router = APIRouter(prefix="/sessions", tags=["Parking sessions"])


@router.post("/entry", response_model=SessionOut, status_code=201)
def vehicle_entry(
    data: EntryRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: User = Depends(staff_only),
):
    """Attendant/admin checks a vehicle in."""
    # Row lock on the lot so two simultaneous entries can't exceed capacity
    lot = db.query(ParkingLot).filter(ParkingLot.id == data.lot_id).with_for_update().first()
    if not lot:
        raise HTTPException(404, "Lot not found")

    plate = data.plate_number.upper().replace(" ", "")
    already = (
        db.query(ParkingSession)
        .filter(ParkingSession.plate_number == plate, ParkingSession.status == SessionStatus.active)
        .first()
    )
    if already:
        raise HTTPException(status.HTTP_409_CONFLICT, "Vehicle already has an active session")

    occupied = (
        db.query(ParkingSession)
        .filter(ParkingSession.lot_id == lot.id, ParkingSession.status == SessionStatus.active)
        .count()
    )
    if occupied >= lot.capacity:
        raise HTTPException(status.HTTP_409_CONFLICT, "Parking lot is full")

    if data.user_id is not None and not db.get(User, data.user_id):
        raise HTTPException(404, "user_id not found")

    session = ParkingSession(
        lot_id=lot.id,
        user_id=data.user_id,
        plate_number=plate,
        notify_phone=data.notify_phone,
        channel=data.channel,
        max_hours=data.max_hours or settings.default_max_hours,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    invalidate_availability(lot.id)

    background.add_task(
        send_alert,
        session.notify_phone,
        f"Welcome to {lot.name}. Vehicle {plate} checked in. "
        f"Rate: Rs {lot.hourly_rate:g}/hr. Limit: {session.max_hours:g}h.",
        session.channel.value,
    )
    return session


@router.post("/{session_id}/exit", response_model=SessionOut)
def vehicle_exit(
    session_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: User = Depends(staff_only),
):
    """Check a vehicle out and calculate the fee (billed per started hour, min 1h)."""
    session = db.get(ParkingSession, session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status != SessionStatus.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Session already completed")

    lot = db.get(ParkingLot, session.lot_id)
    now = utcnow()
    hours = max(1, math.ceil((now - session.entry_time).total_seconds() / 3600))
    session.exit_time = now
    session.fee = round(hours * lot.hourly_rate, 2)
    session.status = SessionStatus.completed
    db.commit()
    db.refresh(session)
    invalidate_availability(lot.id)

    background.add_task(
        send_alert,
        session.notify_phone,
        f"Thanks for parking at {lot.name}. Vehicle {session.plate_number}: "
        f"{hours}h billed, total Rs {session.fee:g}.",
        session.channel.value,
    )
    return session


@router.get("", response_model=list[SessionOut])
def list_sessions(
    status_filter: SessionStatus | None = None,
    lot_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Staff see all sessions; regular users see only their own."""
    q = db.query(ParkingSession)
    if user.role == Role.user:
        q = q.filter(ParkingSession.user_id == user.id)
    if status_filter:
        q = q.filter(ParkingSession.status == status_filter)
    if lot_id:
        q = q.filter(ParkingSession.lot_id == lot_id)
    return q.order_by(ParkingSession.entry_time.desc()).limit(200).all()


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    session = db.get(ParkingSession, session_id)
    if not session or (user.role == Role.user and session.user_id != user.id):
        raise HTTPException(404, "Session not found")
    return session
