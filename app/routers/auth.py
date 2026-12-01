from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from ..cache import redis_client
from ..database import get_db
from ..deps import get_current_user, oauth2_scheme
from ..models import Role, User
from ..schemas import Token, UserCreate, UserOut
from ..security import create_access_token, decode_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    """Public sign-up. Always creates a regular 'user' (admins assign higher roles)."""
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=data.email,
        full_name=data.full_name,
        phone=data.phone,
        hashed_password=hash_password(data.password),
        role=Role.user,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """`username` is the account email."""
    user = db.query(User).filter(User.email == form.username).first()
    if not user or not verify_password(form.password, user.hashed_password) or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    return Token(access_token=create_access_token(user.id, user.role.value))


@router.post("/logout", status_code=204)
def logout(token: str = Depends(oauth2_scheme), _: User = Depends(get_current_user)):
    """Invalidate the current JWT by blacklisting its id in Redis until it expires."""
    payload = decode_token(token)
    ttl = int(payload["exp"] - datetime.now(timezone.utc).timestamp())
    if ttl > 0:
        redis_client.setex(f"blacklist:{payload['jti']}", ttl, 1)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
