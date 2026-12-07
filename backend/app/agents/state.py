from typing import Any, TypedDict


# `Any` vs `| None` ka difference:
# - `dict[str, Any]`: keys string hongi, par values kuch bhi ho sakti hain (str, float, int, list, bool)
#     Example: kyc_data = {"name": "Rishabh" (str), "declared_income": 50000.0 (float), "age": 30 (int)}
# - `| None`: is field ki value abhi khali (`None`) bhi ho sakti hai
#     Example: jab investigation start hoti hai toh `sar_draft` pehle `None` hota hai, Node 2 ke baad dict banta hai!
class InvestigationState(TypedDict):
    """LangGraph agent ke har node ke beech mein share hone wala state."""
    alert_id: str
    txn_data: dict[str, Any]            # Flagged transaction details (amount, txn_type, balances, risk_score)
    shap_drivers: list[dict]            # Top 3 ML risk drivers
    kyc_data: dict[str, Any] | None     # Neon se aayi customer KYC profile
    ledger_history: list[dict] | None   # Pichle 90 din ke transactions
    retrieved_docs: list[dict] | None   # Qdrant Hybrid Search se aaye Top 5 RBI rules
    valid_sections: list[str] | None    # Allowed [Section] names (fake citations rokne ke liye)
    sar_draft: dict[str, Any] | None    # Final SARReport dict (start mein None rahega) any is for data type
    fact_check_passed: bool             # True agar saare citations & numbers verified hain
    rewrite_count: int                  # Max 2 rewrites (infinite loop rokne ke liye)
    feedback: str                       # Agar fact-check fail ho toh kya fix karna hai
