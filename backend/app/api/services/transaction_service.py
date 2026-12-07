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
        customer = Customer(
            customer_id=payload.customer_id,
            name=f"Customer {payload.customer_id}",
            country=payload.country.strip().upper() if payload.country else "IN",
            declared_income=payload.declared_income if payload.declared_income is not None else 0.0,
            account_age_days=payload.account_age_days if payload.account_age_days is not None else 30,
            kyc_tier=payload.kyc_tier.strip().upper() if payload.kyc_tier else "TIER_1",
        )
        db.add(customer)
        # flush(): bina commit kiye DB ko row bhejta hai taaki aage ki queries aur FK checks pass ho sakein
        await db.flush()
    else:
        if payload.country:
            customer.country = payload.country.strip().upper()
        if payload.declared_income is not None:
            customer.declared_income = payload.declared_income
        if payload.account_age_days is not None:
            customer.account_age_days = payload.account_age_days
        if payload.kyc_tier:
            customer.kyc_tier = payload.kyc_tier.strip().upper()

    # 2. XGBoost + SHAP model se base risk_score aur top 3 SHAP drivers nikalo
    # payload.model_dump(): Pydantic object (TransactionIn) ko plain Python dict mein badalta hai taaki scorer.py txn["amount"] read kar sake
    risk_score, top_3 = score_transaction(payload.model_dump())

    # 3. FATF Black / Grey List country check:
    if customer.country in FATF_BLACK_LIST:
        risk_score = max(risk_score, 0.90)  # Blacklist -> auto-flag
    elif customer.country in FATF_GREY_LIST:
        risk_score = max(risk_score, 0.55)  # Greylist -> elevated monitoring

    # 4. Multi-Factor AML Rules (Velocity + Near-Threshold + Income Mismatch + Mule Account + KYC Tier):
    now = datetime.now(timezone.utc)
    since_24h = now - timedelta(hours=24)
    since_90d = now - timedelta(days=LOOKBACK_DAYS)

    # 4a. 24-hour near-threshold (Rs 35,000 - 49,999) structuring check (evading Rs 50k RBI limit)
    near_res = await db.execute(
        select(func.count(Transaction.txn_id)).where(
            Transaction.customer_id == payload.customer_id,
            Transaction.timestamp >= since_24h,
            Transaction.txn_type.in_(["TRANSFER", "CASH_OUT"]),
            Transaction.amount >= 35000,
            Transaction.amount < 50000,
        )
    )
    near_24h_count = near_res.scalar_one()
    if (
        payload.txn_type in ("TRANSFER", "CASH_OUT")
        and 35000 <= payload.amount < 50000
        and near_24h_count >= 2
    ):
        risk_score = max(risk_score, 0.85)

    # 4b. 24-hour high-velocity burst (>= 3 prior outflows & >= Rs 1,00,000 total in 24h)
    vel_res = await db.execute(
        select(
            func.count(Transaction.txn_id),
            func.coalesce(func.sum(Transaction.amount), 0.0),
        ).where(
            Transaction.customer_id == payload.customer_id,
            Transaction.timestamp >= since_24h,
            Transaction.txn_type.in_(["TRANSFER", "CASH_OUT"]),
        )
    )
    count_24h, sum_24h = vel_res.one()
    if payload.txn_type in ("TRANSFER", "CASH_OUT") and count_24h >= 3 and (sum_24h + payload.amount) >= 100000:
        risk_score = max(risk_score, 0.82)

    # 4c. 90-day Income-to-Volume mismatch (> 3x declared_income & >= Rs 1,00,000)
    vol_90_res = await db.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0.0)).where(
            Transaction.customer_id == payload.customer_id,
            Transaction.timestamp >= since_90d,
            Transaction.txn_type.in_(["TRANSFER", "CASH_OUT"]),
        )
    )
    sum_90d = vol_90_res.scalar_one()
    if (
        customer.declared_income > 0
        and payload.txn_type in ("TRANSFER", "CASH_OUT")
        and (sum_90d + payload.amount) > (3.0 * customer.declared_income)
        and (sum_90d + payload.amount) >= 100000
    ):
        risk_score = max(risk_score, 0.80)

    # 4d. New / Mule account (< 30 days) or TIER_1 KYC moving >= Rs 1,00,000
    if payload.txn_type in ("TRANSFER", "CASH_OUT") and payload.amount >= 100000:
        if customer.account_age_days < 30:
            risk_score = max(risk_score, 0.78)
        elif customer.kyc_tier == "TIER_1":
            risk_score = max(risk_score, 0.76)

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
    # flush(): pehle Transaction Neon mein insert ho jaaye, tabhi Alert ka Foreign Key (txn_id) pass hoga
    await db.flush()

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

    # Empty trailing rows (e.g. Excel/Sheets saved blank comma rows) ko skip karo
    required_cols = [
        "customer_id",
        "amount",
        "txn_type",
        "old_balance_orig",
        "new_balance_orig",
        "old_balance_dest",
        "new_balance_dest",
    ]
    df = df.dropna(subset=required_cols)

    flagged_list: list[ScoreOut] = []
    # 2. df.iterrows(): har step par 2 cheezein deta hai -> (index, row_data), jaise (0, Row_0_Data)
    # `_` (underscore) ka matlab: index (0, 1, 2...) humein nahi chahiye toh ignore karo, sirf `row` use karo
    for _, row in df.iterrows():
        row_country = (
            str(row["country"]).strip().upper()
            if "country" in df.columns and pd.notna(row["country"]) and str(row["country"]).strip()
            else None
        )
        row_income = (
            float(row["declared_income"])
            if "declared_income" in df.columns and pd.notna(row["declared_income"])
            else None
        )
        row_age = (
            int(row["account_age_days"])
            if "account_age_days" in df.columns and pd.notna(row["account_age_days"])
            else None
        )
        row_tier = (
            str(row["kyc_tier"]).strip().upper()
            if "kyc_tier" in df.columns and pd.notna(row["kyc_tier"]) and str(row["kyc_tier"]).strip()
            else None
        )
        payload = TransactionIn(
            customer_id=str(row["customer_id"]).strip(),
            amount=float(row["amount"]),
            txn_type=str(row["txn_type"]).strip(),
            old_balance_orig=float(row["old_balance_orig"]),
            new_balance_orig=float(row["new_balance_orig"]),
            old_balance_dest=float(row["old_balance_dest"]),
            new_balance_dest=float(row["new_balance_dest"]),
            country=row_country,
            declared_income=row_income,
            account_age_days=row_age,
            kyc_tier=row_tier,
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