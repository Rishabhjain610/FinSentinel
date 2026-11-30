from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text

# database.py se Base import kiya — isi se inherit karke tables banenge
from app.core.database import Base


# 1. Customer Table: user ki KYC profile aur risk level store karne ke liye
class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    kyc_tier = Column(String, default="TIER_1")          # TIER_1, TIER_2, TIER_3
    declared_income = Column(Float, default=0.0)
    risk_rating = Column(String, default="LOW")          # LOW, MEDIUM, HIGH
    account_age_days = Column(Integer, default=30)
    country = Column(String, default="IN")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


# 2. Transaction Table: har transaction + uska XGBoost risk_score & top 3 SHAP drivers
class Transaction(Base):
    __tablename__ = "transactions"

    txn_id = Column(String, primary_key=True, index=True)
    customer_id = Column(String, ForeignKey("customers.customer_id"), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    txn_type = Column(String, nullable=False)            # TRANSFER, CASH_OUT, PAYMENT
    old_balance_orig = Column(Float, default=0.0)
    new_balance_orig = Column(Float, default=0.0)
    old_balance_dest = Column(Float, default=0.0)
    new_balance_dest = Column(Float, default=0.0)
    risk_score = Column(Float, default=0.0)              # ML model score (0.0 to 1.0)
    is_flagged = Column(Boolean, default=False)          # True agar risk_score >= threshold
    shap_drivers = Column(JSON, default=list)            # Top 3 SHAP reasons JSON mein
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


# 3. Alert Table: jab transaction flag ho, toh investigation aur SAR report yahan save hoti hai
class Alert(Base):
    __tablename__ = "alerts"

    alert_id = Column(String, primary_key=True, index=True)
    txn_id = Column(String, ForeignKey("transactions.txn_id"), nullable=False, unique=True)
    status = Column(String, default="OPEN")              # OPEN, ESCALATED, DISMISSED
    sar_report = Column(JSON, nullable=True)             # LangGraph agent ka final SARReport JSON
    analyst_notes = Column(Text, nullable=True)          # Human analyst ke notes
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    resolved_at = Column(DateTime(timezone=True), nullable=True)


# 4. AuditLog Table: compliance track rakhne ke liye (agent ya analyst ne kya action liya)
class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id = Column(Integer, primary_key=True, autoincrement=True)
    alert_id = Column(String, ForeignKey("alerts.alert_id"), nullable=False, index=True)
    actor = Column(String, nullable=False)               # AGENT ya ANALYST
    action = Column(String, nullable=False)              # SAR_DRAFTED, ESCALATED, DISMISSED
    details = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))