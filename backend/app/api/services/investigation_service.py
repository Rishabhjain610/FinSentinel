from datetime import datetime, timedelta, timezone
import json
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.nodes.draft_sar_node import llm
from app.agents.nodes.graph import investigation_graph
from app.models.sql_models import Alert, AuditLog, Customer, Transaction
from app.validator_schema.investigation import ChatIn, ResolveIn


async def run_investigation(alert_id: str, db: AsyncSession) -> dict:
    """LangGraph agent ko run karke final SARReport Neon Postgres mein save karta hai."""
    initial_state = {
        "alert_id": alert_id,
        "txn_data": {},
        "shap_drivers": [],
        "kyc_data": None,
        "ledger_history": None,
        "retrieved_docs": None,
        "valid_sections": None,
        "sar_draft": None,
        "fact_check_passed": False,
        "rewrite_count": 0,
        "feedback": "",
    }

    # Graph ko end-to-end chalao (gather -> draft_sar -> fact_check)
    result = await investigation_graph.ainvoke(initial_state)
    final_sar = result.get("sar_draft")

    # Final SARReport Neon ke `alerts` table mein save karo + AuditLog likho
    if final_sar:
        res = await db.execute(select(Alert).where(Alert.alert_id == alert_id))
        alert = res.scalar_one_or_none()
        if alert:
            alert.sar_report = final_sar
            db.add(AuditLog(alert_id=alert_id, actor="AGENT", action="SAR_DRAFTED", details=final_sar))
            await db.commit()

    return {
        "alert_id": alert_id,
        "fact_check_passed": result.get("fact_check_passed"),
        "rewrite_count": result.get("rewrite_count"),
        "sar_report": final_sar,
    }


async def chat_about_alert(alert_id: str, payload: ChatIn, db: AsyncSession) -> dict:
    """Saved SAR report ke basis par analyst ke follow-up sawaal ka jawab deta hai."""
    res = await db.execute(select(Alert).where(Alert.alert_id == alert_id))
    alert = res.scalar_one_or_none()
    if not alert or not alert.sar_report:
        return {"answer": "Please run the investigation first so a SAR report exists."}

    prompt = f"""Answer the AML analyst's question strictly using this SAR report:
SAR Report: {json.dumps(alert.sar_report)}
Question: {payload.question}"""

    ai_msg = await llm.ainvoke(prompt)
    return {"alert_id": alert_id, "answer": ai_msg.content}


async def resolve_alert(alert_id: str, payload: ResolveIn, db: AsyncSession) -> dict:
    """Human-in-the-Loop: Analyst ESCALATED ya DISMISSED mark karta hai + AuditLog save hota hai."""
    res = await db.execute(select(Alert).where(Alert.alert_id == alert_id))
    alert = res.scalar_one_or_none()
    if not alert:
        raise ValueError(f"Alert {alert_id} not found")

    alert.status = payload.status
    alert.analyst_notes = payload.analyst_notes
    alert.resolved_at = datetime.now(timezone.utc)

    db.add(
        AuditLog(
            alert_id=alert_id,
            actor="ANALYST",
            action=payload.status,
            details={"notes": payload.analyst_notes},
        )
    )
    await db.commit()
    return {"alert_id": alert_id, "status": alert.status}


async def get_analyst_manual_check(
    alert_id: str,
    days: int,
    flagged_only: bool,
    db: AsyncSession,
) -> dict:
    """Manual Check (Read-Only): Final Escalate/Dismiss se pehle analyst ko X-day history aur flagged count dikhata hai."""
    # 1. Alert -> Flagged Transaction -> Customer fetch karo
    alert_res = await db.execute(select(Alert).where(Alert.alert_id == alert_id))
    alert = alert_res.scalar_one_or_none()
    if not alert:
        raise ValueError(f"Alert {alert_id} not found")

    txn_res = await db.execute(select(Transaction).where(Transaction.txn_id == alert.txn_id))
    # scalar_one(): exact 1 row expect karta hai aur seedha Transaction object deta hai (0 ya >1 rows par error deta hai)
    current_txn = txn_res.scalar_one()

    cust_res = await db.execute(select(Customer).where(Customer.customer_id == current_txn.customer_id))
    customer = cust_res.scalar_one()

    # 2. Last `days` din ki transactions fetch karo (strictly parameterized SELECT — SQL injection impossible)
    since = datetime.now(timezone.utc) - timedelta(days=days)
    query = (
        select(Transaction)
        .where(Transaction.customer_id == current_txn.customer_id, Transaction.timestamp >= since)
        .order_by(Transaction.timestamp.desc())
    )
    if flagged_only:
        query = query.where(Transaction.is_flagged.is_(True))

    rows_res = await db.execute(query.limit(200))
    rows = rows_res.scalars().all()

    # 3. Summary stats: pichle `days` din mein kitni txns aur kitni flagged huin
    # func.coalesce(SUM, 0.0): agar 0 rows milein toh SQL SUM() `None` (NULL) deta hai -> coalesce us `None` ko `0.0` bana deta hai!
    stats_res = await db.execute(
        select(
            func.count(Transaction.txn_id),
            func.coalesce(func.sum(Transaction.amount), 0.0),
        ).where(Transaction.customer_id == current_txn.customer_id, Transaction.timestamp >= since)
    )
    total_txns_in_window, total_amount_in_window = stats_res.one()

    flagged_res = await db.execute(
        select(func.count(Transaction.txn_id)).where(
            Transaction.customer_id == current_txn.customer_id,
            Transaction.timestamp >= since,
            Transaction.is_flagged.is_(True),
        )
    )
    # scalar_one(): COUNT(*) hamesha exact 1 number deta hai (e.g. 3) -> seedha int return karega (tuple (3,) nahi)
    flagged_count_in_window = flagged_res.scalar_one()

    history = []
    for row in rows:
        history.append({
            "txn_id": row.txn_id,
            "amount": row.amount,
            "txn_type": row.txn_type,
            "risk_score": row.risk_score,
            "is_flagged": row.is_flagged,
            "shap_drivers": row.shap_drivers,
            "timestamp": row.timestamp.isoformat() if row.timestamp else "",
        })

    return {
        "alert_id": alert_id,
        "status": alert.status,
        "sar_report": alert.sar_report,
        "analyst_notes": alert.analyst_notes,
        "lookback_days": days,
        "customer": {
            "customer_id": customer.customer_id,
            "name": customer.name,
            "kyc_tier": customer.kyc_tier,
            "declared_income": customer.declared_income,
            "risk_rating": customer.risk_rating,
            "country": customer.country,
        },
        "summary": {
            "total_transactions": total_txns_in_window,
            "total_amount": round(float(total_amount_in_window), 2),
            "previously_flagged_count": flagged_count_in_window,
        },
        "transactions": history,
    }
