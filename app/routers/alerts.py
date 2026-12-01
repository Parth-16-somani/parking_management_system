import asyncio

from fastapi import APIRouter, Depends

from ..alert_engine import run_alert_cycle
from ..deps import admin_only

router = APIRouter(prefix="/alerts", tags=["Alerts"], dependencies=[Depends(admin_only)])


@router.post("/run")
async def run_now():
    """Trigger the alert engine immediately (handy for demos/testing)."""
    return await asyncio.to_thread(run_alert_cycle)
