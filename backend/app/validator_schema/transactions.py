from pydantic import BaseModel, Field

class TransactionIn(BaseModel):
    customer_id: str = Field(...,description="Customer ID associated with the transaction")
    amount:float=Field(...,description="Transaction amount",gt=0)##... means reuired
    txn_type:str=Field(...,description="Transaction type: TRANSFER, CASH_OUT, PAYMENT")
    old_balance_orig:float=Field(...,description="Old balance of the origin account",ge=0)
    new_balance_orig:float=Field(...,description="New balance of the origin account",ge=0)
    old_balance_dest:float=Field(...,description="Old balance of the destination account",ge=0)
    new_balance_dest:float=Field(...,description="New balance of the destination account",ge=0)
    country: str | None = Field(None, description="Optional 2-letter ISO country code for FATF screening")
    declared_income: float | None = Field(None, ge=0, description="Optional customer monthly/declared income")
    account_age_days: int | None = Field(None, ge=0, description="Optional customer account age in days")
    kyc_tier: str | None = Field(None, description="Optional customer KYC tier (TIER_1, TIER_2, TIER_3)")
    
    
class ShapDriver(BaseModel):
    feature:str=Field(...,description="Feature name contributing to the risk score")
    value:float=Field(...,description="Value of the feature")
    impact:float=Field(...,description="Contribution of the impact to the risk score")
    

class ScoreOut(BaseModel):
    txn_id:str=Field(...,description="Transaction ID")
    risk_score:float=Field(...,description="Risk score of the transaction",ge=0,le=1)
    is_flagged:bool=Field(...,description="True if the transaction is flagged as suspicious")
    top_drivers:list[ShapDriver]=Field(...,description="Top 3 SHAP drivers contributing to the risk score")
    alert_id:str|None=Field(None,description="Alert ID if the transaction is flagged, else None")
    
class BatchScoreOut(BaseModel):
    total_processed:int=Field(...,description="Total number of transactions processed in the batch")
    flagged_count:int=Field(...,description="Number of transactions flagged as suspicious in the batch")
    flagged_transactions:list[ScoreOut]=Field(...,description="List of flagged transactions with their details")