# ChatGroq: Groq Cloud par Llama 3.3 70B model fast run karne ke liye (< 500ms)
from langchain_groq import ChatGroq

# InvestigationState: Node 1 se aaya shared state padhne ke liye
from app.agents.state import InvestigationState
# settings: .env se GROQ_API_KEY lene ke liye
from app.core.config import settings
# SARReport: strict Pydantic schema jo LLM ko forced JSON format mein rakhta hai (anti-hallucination)
from app.validator_schema.investigation import SARReport

# LLM setup:
# - model="llama-3.3-70b-versatile": tool-calling aur structured JSON ke liye strong aur fast model
# - temperature=0: creativity OFF — taaki LLM sirf facts aur exact RBI quotes likhe, random guesses na kare
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0,
    api_key=settings.GROQ_API,
)
# with_structured_output(SARReport): LLM ko guarantee se SARReport schema (alert_id, cited_claims, recommended_action, confidence) return karne par force karta hai
structured_llm = llm.with_structured_output(SARReport)


async def draft_sar_node(state: InvestigationState) -> dict:
    """Node 2: Evidence + RBI rules padh kar strict SARReport JSON draft karta hai."""
    # 1. `retrieved_docs` state mein dicts ki list hai; prompt mein bhejne ke liye usse ek readable string `policy_text` mein joda
    #    state.get(...) or [] isliye use kiya taaki agar Qdrant khali ho ya None mile toh crash na ho
    policy_text = ""
    docs = state.get("retrieved_docs") or []
    for doc in docs:
        policy_text += f"\n[{doc['doc_name']} | {doc['section']}]: {doc['text']}\n"

    # `valid_sections`: Node 1 ne whitelist banayi thi -> LLM ko dikhate hain taaki sirf inhi sections ko cite kare
    valid_sections = state.get("valid_sections") or []
    # `feedback`: 1st run mein "None" hota hai; agar Node 3 (fact-check) fail kare toh yahan error message aata hai taaki LLM fix kare
    feedback = state.get("feedback") or "None"

    # 2. LLM ke liye strict prompt — saara SQL + SHAP + RAG evidence ek saath diya
    prompt = f"""You are a senior AML Compliance Officer writing a Suspicious Activity Report (SAR).
Alert ID: {state['alert_id']}
Transaction: {state['txn_data']}
Top SHAP Risk Drivers: {state['shap_drivers']}
Customer KYC: {state['kyc_data']}
90-Day Ledger (recent): {state['ledger_history']}

RBI Policy Rules (ONLY cite sections from this list: {valid_sections}):
{policy_text}

Previous Fact-Check Feedback (fix if any): {feedback}

Rules:
- Every cited_claim MUST use an exact `section` from {valid_sections} and an exact `quote` from the policy text above.
- Never invent numbers, dates, or section names."""

    # 3. Groq LLM ko async call karo -> return mein validated SARReport Pydantic object milega
    report: SARReport = await structured_llm.ainvoke(prompt)
    # model_dump() Pydantic object ko plain dict mein badal kar `state["sar_draft"]` mein save karta hai (taaki Node 3 aur Neon JSONB use kar sakein)
    return {"sar_draft": report.model_dump()}
