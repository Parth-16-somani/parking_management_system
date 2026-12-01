from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import admin_only, get_current_user
from ..models import ParkingLot, ParkingSession, SessionStatus
from ..schemas import Availability, LotCreate, LotOut, LotUpdate
from ..services import get_availability, invalidate_availability

router = APIRouter(prefix="/lots", tags=["Parking lots"])


@router.get("", response_model=list[LotOut], dependencies=[Depends(get_current_user)])
def list_lots(db: Session = Depends(get_db)):
    return db.query(ParkingLot).order_by(ParkingLot.id).all()


@router.get("/{lot_id}/availability", response_model=Availability, dependencies=[Depends(get_current_user)])
def lot_availability(lot_id: int, db: Session = Depends(get_db)):
    """Live availability, cached in Redis for a few seconds."""
    lot = db.get(ParkingLot, lot_id)
    if not lot:
        raise HTTPException(404, "Lot not found")
    return get_availability(db, lot)


@router.post("", response_model=LotOut, status_code=201, dependencies=[Depends(admin_only)])
def create_lot(data: LotCreate, db: Session = Depends(get_db)):
    lot = ParkingLot(**data.model_dump())
    db.add(lot)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A lot with this name already exists")
    db.refresh(lot)
    return lot


@router.put("/{lot_id}", response_model=LotOut, dependencies=[Depends(admin_only)])
def update_lot(lot_id: int, data: LotUpdate, db: Session = Depends(get_db)):
    lot = db.get(ParkingLot, lot_id)
    if not lot:
        raise HTTPException(404, "Lot not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(lot, field, value)
    db.commit()
    db.refresh(lot)
    invalidate_availability(lot_id)
    return lot


@router.delete("/{lot_id}", status_code=204, dependencies=[Depends(admin_only)])
def delete_lot(lot_id: int, db: Session = Depends(get_db)):
    lot = db.get(ParkingLot, lot_id)
    if not lot:
        raise HTTPException(404, "Lot not found")
    has_sessions = db.query(ParkingSession.id).filter(ParkingSession.lot_id == lot_id).first()
    if has_sessions:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lot has parking history and cannot be deleted")
    db.delete(lot)
    db.commit()
    invalidate_availability(lot_id)
