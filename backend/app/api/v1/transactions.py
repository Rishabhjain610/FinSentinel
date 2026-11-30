
from fastapi import APIRouter,Depends

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.services.transaction_service import get_recent_alerts, process_transaction_score

from app.validator_schema.transactions import ScoreOut,TransactionIn

router=APIRouter(prefix="/transactions",tags=["Transactions"])

@router.post("/score",response_model=ScoreOut)
async def score_transaction(payload:TransactionIn,db:AsyncSession=Depends(get_db)):
    return await process_transaction_score(payload,db)

@router.get("/alerts")
async def get_transaction_alerts(db:AsyncSession=Depends(get_db)):
    return await get_recent_alerts(db)