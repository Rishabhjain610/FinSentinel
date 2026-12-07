# isme SQL DB (Tool 1) aur Qdrant RAG (Tool 2) dono ka data gather hota hai

from app.agents.state import InvestigationState
from app.agents.tools.tool1_sql_tool import fetch_customer_context
from app.agents.tools.tool2_policy_tool import search_rbi_policies


async def gather_node(state: InvestigationState) -> dict:
    """Node 1: Neon SQL se KYC/90-day history aur Qdrant se RBI rules gather karta hai."""
    # 1. Tool 1: SQL DB se data lao -> txn_data, shap_drivers, kyc_data, ledger_history milenge
    ctx = await fetch_customer_context.ainvoke({"alert_id": state["alert_id"]})

    # 2. Top 3 SHAP driver names nikal kar easy step-by-step query banao
    driver_names = []
    for d in ctx["shap_drivers"]:
        driver_names.append(d.get("feature", "Unknown"))

    txn_type = ctx["txn_data"]["txn_type"]        # e.g. "TRANSFER" ya "CASH_OUT"
    drivers_text = " ".join(driver_names)         # e.g. "balance_drain_pct is_transfer_or_cash_out amount"
    # Final query example: "TRANSFER suspicious balance_drain_pct is_transfer_or_cash_out amount structuring AML reporting"
    query = txn_type + " suspicious " + drivers_text + " structuring AML reporting"

    # 3. Tool 2 (Hybrid Search) chalao -> Top 5 RBI policy chunks milenge
    docs = await search_rbi_policies.ainvoke({"query": query})

    # 4. Valid [Section] names ki unique list banao (Node 3 isi se fake citations pakdega)
    valid_sections = []
    for doc in docs:
        sec = doc.get("section", "General")
        if sec not in valid_sections:
            valid_sections.append(sec)

    # 5. State mein saara gathered data save karo
    return {
        "txn_data": ctx["txn_data"],
        "shap_drivers": ctx["shap_drivers"],
        "kyc_data": ctx["kyc_data"],
        "ledger_history": ctx["ledger_history"],
        "retrieved_docs": docs,
        "valid_sections": valid_sections,
    }
