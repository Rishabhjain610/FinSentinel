from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.services.investigation_service import (
    chat_about_alert,
    get_analyst_manual_check,
    resolve_alert,
    run_investigation,
)
from app.core.database import get_db
from app.validator_schema.investigation import ChatIn, ResolveIn

router = APIRouter(prefix="/investigate", tags=["Investigations"])


@router.get("/{alert_id}/history")
async def manual_check_history(
    alert_id: str,
    days: int = Query(90, ge=1, le=3650, description="Lookback days (1 to 3650)"),
    flagged_only: bool = Query(False, description="True karein agar sirf flagged transactions dekhni hain"),
    db: AsyncSession = Depends(get_db),
):
    """Manual Check: Final resolve se pehle analyst X days ka data aur previous flagged count dekh sakta hai."""
    try:
        return await get_analyst_manual_check(alert_id, days, flagged_only, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{alert_id}")
async def investigate_alert(alert_id: str, db: AsyncSession = Depends(get_db)):
    """LangGraph investigation run karke cited SARReport return karta hai."""
    return await run_investigation(alert_id, db)


@router.post("/{alert_id}/chat")
async def investigate_chat(alert_id: str, payload: ChatIn, db: AsyncSession = Depends(get_db)):
    """Saved SAR report par analyst ka follow-up Q&A."""
    return await chat_about_alert(alert_id, payload, db)


@router.post("/{alert_id}/resolve")
async def resolve_alert_endpoint(alert_id: str, payload: ResolveIn, db: AsyncSession = Depends(get_db)):
    """Analyst decision (ESCALATED / DISMISSED) save karta hai."""
    try:
        return await resolve_alert(alert_id, payload, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
