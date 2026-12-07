from langgraph.graph import END
from app.agents.state import InvestigationState


def fact_check_node(state: InvestigationState) -> dict:
    """Node 3: Verify karta hai ki sar_draft ke saare cited_claims valid_sections mein se hi hain."""
    draft = state.get("sar_draft") or {}
    valid_list = state.get("valid_sections") or []

    # Fast lookup ke liye valid_sections ko set banaya
    valid_set = set()
    for sec in valid_list:
        valid_set.add(sec)

    # Check karo ki LLM ne koi aisa section toh nahi likha jo Qdrant se aaya hi nahi tha
    invalid_found = []
    claims = draft.get("cited_claims") or []
    for claim in claims:
        sec = claim.get("section", "")
        if valid_set and sec not in valid_set:
            invalid_found.append(sec)

    # Agar fake section mila -> fact_check fail karo aur rewrite ke liye feedback likho
    if invalid_found:
        return {
            "fact_check_passed": False,
            "rewrite_count": state.get("rewrite_count", 0) + 1,
            "feedback": f"Invalid sections cited: {invalid_found}. ONLY cite from {valid_list}.",
        }

    # Sab citations verified -> pass!
    return {"fact_check_passed": True, "feedback": ""}


def route_after_fact_check(state: InvestigationState) -> str:
    """Conditional edge: pass hua (ya 2 rewrites ho chuke) toh END, warna wapas draft_sar par jaao."""
    if state.get("fact_check_passed") or state.get("rewrite_count", 0) >= 2:
        return END
    return "draft_sar"