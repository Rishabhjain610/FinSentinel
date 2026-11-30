
from fastapi import APIRouter, Depends, File, UploadFile

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.services.transaction_service import (
    get_recent_alerts,
    process_batch_csv,
    process_transaction_score,
)

from app.validator_schema.transactions import BatchScoreOut, ScoreOut, TransactionIn

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.post("/score", response_model=ScoreOut)
async def score_transaction(payload: TransactionIn, db: AsyncSession = Depends(get_db)):
    return await process_transaction_score(payload, db)


@router.post("/batch-csv", response_model=BatchScoreOut)
async def score_batch_csv(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    """Uploaded CSV file ki saari transactions ko batch-score karta hai."""
    return await process_batch_csv(file, db)


@router.get("/alerts")
async def get_transaction_alerts(db: AsyncSession = Depends(get_db)):
    return await get_recent_alerts(db)