from datetime import datetime, timedelta, timezone
from langchain_core.tools import tool
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.sql_models import Alert, Customer, Transaction


@tool
async def fetch_customer_context(alert_id: str) -> dict:
    """Fetches flagged transaction, customer KYC profile, and 90-day ledger history from Neon (read-only)."""
    async with AsyncSessionLocal() as db:
        # 1. Alert aur uski transaction details fetch karo (sirf SELECT — koi write/delete nahi)
        alert_res = await db.execute(select(Alert).where(Alert.alert_id == alert_id))
        # scalar_one_or_none(): 1 row mili toh seedha Alert object dega, 0 rows par None dega (crash nahi), >1 par error
        alert = alert_res.scalar_one_or_none()
        if not alert:
            raise ValueError(f"Alert {alert_id} not found")

        txn_res = await db.execute(select(Transaction).where(Transaction.txn_id == alert.txn_id))
        # scalar_one() vs scalar_one_or_none():
        # - scalar_one_or_none(): 0 rows par None deta hai (safe jab row missing ho sakti hai)
        # - scalar_one(): 0 rows par error/crash deta hai (yahan Alert mil chuka hai, toh Transaction 100% hogi hi!)
        txn = txn_res.scalar_one()

        # 2. Customer KYC profile fetch karo
        cust_res = await db.execute(select(Customer).where(Customer.customer_id == txn.customer_id))
        customer = cust_res.scalar_one()

        # 3. Pichle 90 din ki max 20 recent transactions fetch karo
        since = datetime.now(timezone.utc) - timedelta(days=90)
        hist_res = await db.execute(
            select(Transaction)
            .where(Transaction.customer_id == txn.customer_id, Transaction.timestamp >= since)
            .order_by(Transaction.timestamp.desc())
            .limit(20)
        )
        # scalars(): har row tuple (Transaction(...),) se seedha Transaction object nikalta hai
        # .all(): saari rows ko ek Python list [txn1, txn2, ...] mein return karta hai (0 rows par [] deta hai, crash nahi)
        history_rows = hist_res.scalars().all()

    ledger = []
    for row in history_rows:
        ledger.append({
            "txn_id": row.txn_id,
            "amount": row.amount,
            "txn_type": row.txn_type,
            "risk_score": row.risk_score,
            "timestamp": row.timestamp.isoformat() if row.timestamp else "",
        })

    return {
        "txn_data": {
            "txn_id": txn.txn_id,
            "amount": txn.amount,
            "txn_type": txn.txn_type,
            "risk_score": txn.risk_score,
            "old_balance_orig": txn.old_balance_orig,
            "new_balance_orig": txn.new_balance_orig,
        },
        "shap_drivers": txn.shap_drivers or [],
        "kyc_data": {
            "customer_id": customer.customer_id,
            "name": customer.name,
            "kyc_tier": customer.kyc_tier,
            "declared_income": customer.declared_income,
            "risk_rating": customer.risk_rating,
            "country": customer.country,
        },
        "ledger_history": ledger,
    }
