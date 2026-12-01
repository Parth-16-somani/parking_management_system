from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.orm import Session

from .cache import redis_client
from .database import get_db
from .models import Role, User
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

_401 = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or expired token",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    try:
        payload = decode_token(token)
    except JWTError:
        raise _401
    # Logged-out tokens are blacklisted in Redis until they expire
    if redis_client.exists(f"blacklist:{payload['jti']}"):
        raise _401
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise _401
    return user


def require_roles(*roles: Role):
    """RBAC dependency: allow only the listed roles."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return user

    return checker


admin_only = require_roles(Role.admin)
staff_only = require_roles(Role.admin, Role.attendant)
