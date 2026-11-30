# datetime, timedelta, timezone: 90 din pehle ki date nikalne ke liye (structuring check ke liye)
from datetime import datetime, timedelta, timezone
# io: uploaded CSV file ke raw bytes ko file-like stream mein badalne ke liye (taaki Pandas padh sake)
import io
# uuid: har transaction (TXN-...) aur alert (ALT-...) ke liye unique ID banane ke liye
import uuid
# UploadFile: FastAPI mein multipart file upload receive karne ke liye
from fastapi import UploadFile
# func: SQL ke COUNT() aur SUM() functions chalane ke liye; select: SQL SELECT query banane ke liye
from sqlalchemy import func, select
# AsyncSession: Neon Postgres ke saath async DB operations karne ke liye
from sqlalchemy.ext.asyncio import AsyncSession

# Humara ML scorer jo risk_score + top 3 SHAP drivers nikalta hai
from app.ml.scorer import score_transaction
# Neon Postgres ki 3 SQL tables import ki
from app.models.sql_models import Alert, Customer, Transaction
# Pydantic schemas jo API input/output validate karte hain
from app.validator_schema.transactions import ScoreOut, TransactionIn, BatchScoreOut
import pandas as pd
# Agar final risk_score >= 0.75 ho toh transaction flag hogi aur Alert banega
RISK_THRESHOLD = 0.75
# Pichle 90 din ki transaction history check karenge structuring pakadne ke liye
LOOKBACK_DAYS = 90

# FATF Black List: sabse high-risk countries (North Korea, Iran, Myanmar)
FATF_BLACK_LIST = {"KP", "IR", "MM"}
# FATF Grey List: extra monitoring wali countries
FATF_GREY_LIST = {
    "BF", "BG", "CM", "CD", "HR", "HT", "KE", "ML", "MC", "MZ",
    "NA", "NG", "PH", "SN", "ZA", "SS", "SY", "TZ", "VE", "VN", "YE",
}


async def process_transaction_score(payload: TransactionIn, db: AsyncSession) -> ScoreOut:
    # 1. Check karo customer Neon ke `customers` table mein pehle se hai ya nahi
    res = await db.execute(select(Customer).where(Customer.customer_id == payload.customer_id))
    # scalar_one_or_none(): agar 1 row mili toh seedha Customer object dega, 0 rows par None dega (crash nahi hoga)
    customer = res.scalar_one_or_none()
    # Agar naya customer hai toh pehle default Customer row add karo (taaki Foreign Key error na aaye)
    if not customer:
        customer = Customer(customer_id=payload.customer_id, name=f"Customer {payload.customer_id}")
        db.add(customer)
        # flush(): bina commit kiye DB ko row bhejta hai taaki aage ki queries aur FK checks pass ho sakein
        await db.flush()

    # 2. XGBoost + SHAP model se base risk_score aur top 3 SHAP drivers nikalo
    # payload.model_dump(): Pydantic object (TransactionIn) ko plain Python dict mein badalta hai taaki scorer.py txn["amount"] read kar sake
    risk_score, top_3 = score_transaction(payload.model_dump())

    # 3. FATF Black / Grey List country check:
    # Agar customer high-risk country se hai toh ML score kam hone par bhi risk boost karo
    if customer.country in FATF_BLACK_LIST:
        risk_score = max(risk_score, 0.90)  # Blacklist -> seedha 0.90+ (auto-flag)
    elif customer.country in FATF_GREY_LIST:
        risk_score = max(risk_score, 0.50)  # Grey list -> kam se kam 0.50 medium risk

    # 4. 90-day Structuring / Smurfing Check:
    # Pichle 90 din mein is customer ne kitne TRANSFER/CASH_OUT kiye aur total kitna paisa nikala
    since = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)
    hist = await db.execute(
        select(
            func.count(Transaction.txn_id),                # Kitni baar paisa nikala
            func.coalesce(func.sum(Transaction.amount), 0.0),  # Total amount (coalesce: agar koi row na ho toh None ki jagah 0.0 de)
        ).where(
            Transaction.customer_id == payload.customer_id,
            Transaction.timestamp >= since,
            Transaction.txn_type.in_(["TRANSFER", "CASH_OUT"]),
        )
    )
    # hist.one(): aggregate query (COUNT, SUM) hamesha exact 1 row return karti hai jaise (2, 30000.0)
    # Us 1 row ko unpack karke past_count aur past_sum variables mein nikal liya (scalar_one sirf 1 column ke liye hota hai, .one() 2+ columns ke liye)
    past_count, past_sum = hist.one()

    # Example: Customer ne pehle 2 baar 15,000 nikala (past_count=2, past_sum=30,000) aur ab 3rd baar 15,000 nikal raha hai -> total 45,000 -> Flag!
    if payload.txn_type in ("TRANSFER", "CASH_OUT") and past_count >= 2 and (past_sum + payload.amount) >= 45000:
        risk_score = max(risk_score, 0.80)

    # Final decision: 0.75 ya usse upar -> suspicious flag
    is_flagged = risk_score >= RISK_THRESHOLD

    # 5. Unique transaction ID banakar Transaction table mein save karo
    txn_id = f"TXN-{uuid.uuid4().hex[:10].upper()}"
    db.add(
        Transaction(
            txn_id=txn_id,
            customer_id=payload.customer_id,
            amount=payload.amount,
            txn_type=payload.txn_type,
            old_balance_orig=payload.old_balance_orig,
            new_balance_orig=payload.new_balance_orig,
            old_balance_dest=payload.old_balance_dest,
            new_balance_dest=payload.new_balance_dest,
            risk_score=risk_score,
            is_flagged=is_flagged,
            shap_drivers=top_3,
        )
    )

    # 6. Agar transaction flag hui toh `alerts` table mein ek OPEN alert bhi banao (LangGraph agent baad mein isko investigate karega)
    alert_id = None
    if is_flagged:
        alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
        db.add(Alert(alert_id=alert_id, txn_id=txn_id, status="OPEN"))

    # commit(): saare changes (Customer + Transaction + Alert) permanently Neon Postgres mein save karta hai
    await db.commit()

    # Frontend / Swagger ko ScoreOut JSON return karo
    return ScoreOut(
        txn_id=txn_id,
        risk_score=risk_score,
        is_flagged=is_flagged,
        top_drivers=top_3,
        alert_id=alert_id,
    )


async def get_recent_alerts(db: AsyncSession):
    """Frontend Live Feed ke liye latest 50 alerts descending order mein return karta hai."""
    res = await db.execute(select(Alert).order_by(Alert.created_at.desc()).limit(50))
    return res.scalars().all()



async def process_batch_csv(file: UploadFile, db: AsyncSession) -> BatchScoreOut:
    # 1. Uploaded CSV ke bytes async read karke Pandas DataFrame mein load karo
    # io.BytesIO(contents): memory ke bytes ko ek virtual CSV file jaisa banata hai
    contents = await file.read()
    df = pd.read_csv(io.BytesIO(contents))

    flagged_list: list[ScoreOut] = []
    # 2. df.iterrows(): har step par 2 cheezein deta hai -> (index, row_data), jaise (0, Row_0_Data)
    # `_` (underscore) ka matlab: index (0, 1, 2...) humein nahi chahiye toh ignore karo, sirf `row` use karo
    for _, row in df.iterrows():
        payload = TransactionIn(
            customer_id=str(row["customer_id"]),
            amount=float(row["amount"]),
            txn_type=str(row["txn_type"]),
            old_balance_orig=float(row["old_balance_orig"]),
            new_balance_orig=float(row["new_balance_orig"]),
            old_balance_dest=float(row["old_balance_dest"]),
            new_balance_dest=float(row["new_balance_dest"]),
        )
        # Existing single-transaction scorer + Neon save logic reuse kar rahe hain
        result = await process_transaction_score(payload, db)
        if result.is_flagged:
            flagged_list.append(result)

    # 3. Total kitni rows process huin aur unme se kitni flag huin, uska summary return karo
    return BatchScoreOut(
        total_processed=len(df),
        flagged_count=len(flagged_list),
        flagged_transactions=flagged_list,
    )