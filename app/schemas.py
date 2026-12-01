from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .models import Channel, Role, SessionStatus

PHONE_PATTERN = r"^\+[1-9]\d{7,14}$"  # E.164, e.g. +919876543210


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)


class AdminUserCreate(UserCreate):
    role: Role = Role.user


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    phone: str | None
    role: Role
    is_active: bool


class RoleUpdate(BaseModel):
    role: Role


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LotCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    location: str
    capacity: int = Field(gt=0)
    hourly_rate: float = Field(gt=0)


class LotUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    capacity: int | None = Field(default=None, gt=0)
    hourly_rate: float | None = Field(default=None, gt=0)


class LotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    location: str
    capacity: int
    hourly_rate: float


class Availability(BaseModel):
    lot_id: int
    capacity: int
    occupied: int
    available: int


class EntryRequest(BaseModel):
    lot_id: int
    plate_number: str = Field(min_length=3, max_length=20)
    notify_phone: str = Field(pattern=PHONE_PATTERN)
    channel: Channel = Channel.sms
    max_hours: float | None = Field(default=None, gt=0, le=72)
    user_id: int | None = None


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    lot_id: int
    user_id: int | None
    plate_number: str
    notify_phone: str
    channel: Channel
    max_hours: float
    entry_time: datetime
    exit_time: datetime | None
    fee: float | None
    status: SessionStatus
    alert_sent: bool
