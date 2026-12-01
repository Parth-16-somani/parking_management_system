import json

from sqlalchemy import func
from sqlalchemy.orm import Session

from .cache import redis_client
from .models import ParkingLot, ParkingSession, SessionStatus

AVAILABILITY_TTL = 10  # seconds


def _key(lot_id: int) -> str:
    return f"lot:{lot_id}:availability"


def get_availability(db: Session, lot: ParkingLot) -> dict:
    cached = redis_client.get(_key(lot.id))
    if cached:
        return json.loads(cached)

    occupied = (
        db.query(func.count(ParkingSession.id))
        .filter(ParkingSession.lot_id == lot.id, ParkingSession.status == SessionStatus.active)
        .scalar()
    )
    data = {
        "lot_id": lot.id,
        "capacity": lot.capacity,
        "occupied": occupied,
        "available": max(lot.capacity - occupied, 0),
    }
    redis_client.setex(_key(lot.id), AVAILABILITY_TTL, json.dumps(data))
    return data


def invalidate_availability(lot_id: int) -> None:
    redis_client.delete(_key(lot_id))
