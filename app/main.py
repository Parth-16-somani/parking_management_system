import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from .alert_engine import alert_loop
from .cache import redis_client
from .config import settings
from .database import Base, SessionLocal, engine
from .models import Role, User
from .routers import alerts, auth, lots, sessions, users
from .security import hash_password

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def seed_admin() -> None:
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.email == settings.admin_email).first():
            db.add(
                User(
                    email=settings.admin_email,
                    full_name="System Admin",
                    phone=settings.admin_phone or None,
                    hashed_password=hash_password(settings.admin_password),
                    role=Role.admin,
                )
            )
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_admin()
    task = asyncio.create_task(alert_loop())
    yield
    task.cancel()


app = FastAPI(
    title="Parking Management System",
    description="FastAPI + PostgreSQL + Redis + Twilio. JWT auth, RBAC, automated SMS/WhatsApp alerts.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(lots.router)
app.include_router(sessions.router)
app.include_router(alerts.router)


@app.get("/health", tags=["Health"])
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    redis_client.ping()
    return {"status": "ok"}
