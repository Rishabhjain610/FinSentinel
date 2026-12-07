import asyncio
import statistics
import sys
import time
from pathlib import Path
from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv

load_dotenv(BACKEND_DIR / ".env")

from langchain_groq import ChatGroq
from app.core.config import settings
from app.core.database import get_qdrant_client
from app.rag.reranker import hybrid_search

# Separate Groq model for evals so it doesn't collide with openai/gpt-oss-120b's daily quota
eval_llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0,
    api_key=settings.GROQ_API,
)


class JudgeScores(BaseModel):
    faithfulness: float = Field(..., ge=0.0, le=1.0, description="1.0 if all claims & citations in answer are strictly supported by retrieved context")
    answer_relevancy: float = Field(..., ge=0.0, le=1.0, description="1.0 if answer directly and completely answers the question without fluff")
    answer_correctness: float = Field(..., ge=0.0, le=1.0, description="1.0 if answer & regulatory verdict match the gold-standard answer")


judge_llm = eval_llm.with_structured_output(JudgeScores, method="json_mode")

# 100 RBI KYC / AML / PMLA Benchmark Questions
GOLDEN_SET = [
    # 1-15: Core CDD & Onboarding
    {"query": "What is Customer Due Diligence (CDD) and when must banks verify identity?", "expected_keywords": ["due diligence", "cdd", "identity", "verification"], "gold_answer": "Banks must conduct CDD using Officially Valid Documents (OVD) at account opening or for walk-in transactions above Rs 50,000."},
    {"query": "Which documents qualify as Officially Valid Documents (OVD)?", "expected_keywords": ["officially valid", "ovd", "passport", "aadhaar", "driving"], "gold_answer": "OVDs include Passport, Driving Licence, Aadhaar, Voter ID, NREGA job card, and National Population Register letter."},
    {"query": "What are the rules for Video-based Customer Identification Process (V-CIP)?", "expected_keywords": ["v-cip", "video", "identification"], "gold_answer": "V-CIP is a consent-based live audio-visual interaction with geo-tagging and liveness checks by an authorized bank official."},
    {"query": "How does Digital KYC work with live photographs?", "expected_keywords": ["digital kyc", "photograph", "kyc"], "gold_answer": "Digital KYC involves capturing a live photograph of the customer and OVD with latitude, longitude, and timestamp."},
    {"query": "Within how many days must KYC records be uploaded to CKYCR?", "expected_keywords": ["ckycr", "central kyc", "registry", "10 days"], "gold_answer": "Regulated entities must upload KYC data to CKYCR within 10 days of account opening."},
    {"query": "How are Beneficial Owners (BO) identified for companies and partnerships?", "expected_keywords": ["beneficial owner", "ownership", "control"], "gold_answer": "Banks must identify natural persons holding controlling ownership interest (10% threshold under PMLA Rules) or control."},
    {"query": "What are the balance and withdrawal limits for a Small Account?", "expected_keywords": ["small account", "fifty thousand", "ten thousand", "balance"], "gold_answer": "Small accounts have a maximum balance limit of Rs 50,000, total annual credits of Rs 1 lakh, and monthly withdrawal cap of Rs 10,000."},
    {"query": "When can simplified KYC measures be applied for low-risk customers?", "expected_keywords": ["simplified", "low risk", "kyc"], "gold_answer": "Simplified measures may be applied where the customer or product poses low ML/TF risk as assessed by the bank."},
    {"query": "What extra checks are needed for non-face-to-face customer onboarding?", "expected_keywords": ["non-face-to-face", "verification", "kyc"], "gold_answer": "Non-face-to-face onboarding requires additional verification measures such as V-CIP, Aadhaar OTP e-KYC, or first-payment verification."},
    {"query": "How is Aadhaar offline verification used for KYC?", "expected_keywords": ["aadhaar", "offline", "uidai", "kyc"], "gold_answer": "Offline verification uses UIDAI's digitally signed XML or QR code with customer consent without storing the core biometric."},
    {"query": "What is the Unique Customer Identification Code (UCIC)?", "expected_keywords": ["ucic", "unique customer", "identification"], "gold_answer": "Every customer must be allotted a UCIC across all accounts and relationships with the bank to enable consolidated monitoring."},
    {"query": "Are anonymous or fictitious accounts allowed under RBI KYC Directions?", "expected_keywords": ["anonymous", "fictitious", "customer acceptance"], "gold_answer": "No, banks are strictly prohibited from opening or maintaining anonymous, fictitious, or benami accounts."},
    {"query": "What are the four key elements of a Board-approved KYC policy?", "expected_keywords": ["kyc policy", "board", "four", "elements"], "gold_answer": "The four elements are Customer Acceptance Policy, Risk Management, Customer Identification Procedures, and Monitoring of Transactions."},
    {"query": "What is required when a walk-in customer does a transaction above Rs 50,000?", "expected_keywords": ["walk-in", "fifty thousand", "50,000", "50000"], "gold_answer": "Banks must verify the identity and address using OVD and record PAN/Form 60 for walk-in transactions of Rs 50,000 or more."},
    {"query": "What is the rule for issuing demand drafts or pay orders in cash?", "expected_keywords": ["demand draft", "50,000", "fifty thousand", "cash"], "gold_answer": "Demand drafts, pay orders, or banker's cheques of Rs 50,000 and above must be issued only by debit to the customer's account or via cheque, not cash."},

    # 16-30: Risk Categorization & Ongoing Monitoring
    {"query": "How should banks categorize customers into Low, Medium, and High risk?", "expected_keywords": ["risk", "low", "medium", "high"], "gold_answer": "Customers are categorized based on identity, social/financial status, nature of business, and location/country risk."},
    {"query": "What is the periodic KYC updation frequency for High, Medium, and Low risk customers?", "expected_keywords": ["periodic", "updation", "years", "kyc"], "gold_answer": "Periodic updation is required at least once every 2 years for High risk, 8 years for Medium risk, and 10 years for Low risk customers."},
    {"query": "What is Money Laundering and Terrorist Financing Risk Assessment?", "expected_keywords": ["risk assessment", "money laundering", "terrorist financing"], "gold_answer": "Banks must carry out enterprise-wide ML/TF risk assessments covering customers, countries, products, and delivery channels."},
    {"query": "What happens if a customer fails to complete periodic KYC updation?", "expected_keywords": ["freezing", "partial", "non-compliance", "kyc"], "gold_answer": "Banks may impose partial freezing (credits allowed, debits disallowed) after notice, followed by full freezing for continued non-compliance."},
    {"query": "How should banks monitor transactions against a customer's declared income profile?", "expected_keywords": ["profile", "income", "transaction", "monitoring"], "gold_answer": "Banks must conduct ongoing due diligence to ensure transactions are consistent with the customer's business, risk profile, and declared income."},
    {"query": "What must banks do for complex, unusual, and large transactions with no clear economic rationale?", "expected_keywords": ["unusual", "large", "economic", "transactions"], "gold_answer": "Banks must examine the background and purpose of unusual/complex transactions, document findings in writing, and consider filing an STR."},
    {"query": "Can banks rely on third parties for Customer Due Diligence?", "expected_keywords": ["third party", "reliance", "due diligence"], "gold_answer": "Banks may rely on regulated third parties for CDD provided KYC records are immediately obtainable and ultimate responsibility remains with the bank."},
    {"query": "What is the prohibition regarding shell banks?", "expected_keywords": ["shell bank", "correspondent", "prohibition"], "gold_answer": "Banks must not enter into or continue correspondent banking relationships with shell banks."},
    {"query": "How should transaction monitoring alert systems be configured?", "expected_keywords": ["alert", "monitoring", "software", "system"], "gold_answer": "Banks should deploy robust AML software that generates alerts based on risk parameters, thresholds, and behavioral anomalies."},
    {"query": "What is required for legal entities like companies, trusts, and partnerships?", "expected_keywords": ["company", "trust", "partnership", "legal"], "gold_answer": "Banks must obtain incorporation/registration documents, PAN, board resolutions, and identify authorized signatories and beneficial owners."},
    {"query": "How must banks handle Re-KYC when a customer's address or profile changes?", "expected_keywords": ["updation", "address", "kyc", "change"], "gold_answer": "Customers must submit updated OVD or self-declaration as applicable, and banks must update records and re-evaluate risk rating."},
    {"query": "What is ongoing due diligence under RBI KYC Directions?", "expected_keywords": ["ongoing", "monitoring", "transactions", "due diligence"], "gold_answer": "Ongoing due diligence involves scrutinizing transactions throughout the relationship to ensure consistency with the customer's profile."},
    {"query": "How should mule accounts or rapid pass-through transfers be handled?", "expected_keywords": ["monitoring", "suspicious", "transfer", "account"], "gold_answer": "Rapid pass-through transfers inconsistent with profile must be flagged for investigation and reported to FIU-IND as an STR if suspicion is confirmed."},
    {"query": "What are the KYC rules for Business Correspondents (BCs)?", "expected_keywords": ["business correspondent", "kyc", "agent"], "gold_answer": "BCs can assist in KYC collection/e-KYC, while verification and compliance responsibility remains with the principal bank."},
    {"query": "What KYC rules apply to Prepaid Payment Instruments (PPIs)?", "expected_keywords": ["ppi", "prepaid", "kyc", "wallet"], "gold_answer": "PPIs are subject to tiered KYC limits (minimum detail vs full KYC) as prescribed by RBI KYC and PPI Master Directions."},

    # 31-45: Enhanced Due Diligence (EDD) & FATF / Sanctions
    {"query": "What Enhanced Due Diligence (EDD) is required for Politically Exposed Persons (PEPs)?", "expected_keywords": ["politically exposed", "pep", "senior management"], "gold_answer": "Banks must obtain senior management approval, establish source of wealth and funds, and perform enhanced ongoing monitoring for PEPs."},
    {"query": "Do PEP rules also apply to family members and close associates?", "expected_keywords": ["pep", "politically exposed", "family", "associates"], "gold_answer": "Yes, EDD requirements for PEPs extend to their family members and close associates."},
    {"query": "What must banks verify regarding source of wealth and source of funds?", "expected_keywords": ["source of wealth", "source of funds", "funds"], "gold_answer": "For high-risk customers and PEPs, banks must take reasonable measures to establish the source of wealth and source of funds."},
    {"query": "What must banks do for FATF high-risk jurisdictions (Call for Action / Blacklist)?", "expected_keywords": ["fatf", "high risk", "jurisdiction", "countermeasures"], "gold_answer": "Banks must apply Enhanced Due Diligence and countermeasures proportionate to risks for jurisdictions in FATF's Call for Action list."},
    {"query": "How should banks treat FATF jurisdictions under increased monitoring (Grey List)?", "expected_keywords": ["fatf", "monitoring", "jurisdiction", "risk"], "gold_answer": "Banks must factor FATF grey-list status into customer/transaction risk assessments and apply enhanced scrutiny."},
    {"query": "What are the KYC and registration requirements for Non-Profit Organisations (NPOs)?", "expected_keywords": ["non-profit", "npo", "darpan", "ngo"], "gold_answer": "Banks must verify NPO registration, DARPAN portal details where applicable, and monitor transactions for TF/ML risks."},
    {"query": "What due diligence is required for cross-border correspondent banking?", "expected_keywords": ["correspondent", "cross-border", "banking"], "gold_answer": "Banks must assess the respondent bank's AML/CFT controls, obtain senior management approval, and document respective responsibilities."},
    {"query": "What are the sanctions screening requirements under UN Security Council and UAPA?", "expected_keywords": ["sanctions", "un", "uapa", "freezing"], "gold_answer": "Banks must screen customers/transactions against UNSC and UAPA designated lists and freeze assets without delay upon match."},
    {"query": "How should High Net Worth Individuals (HNIs) be monitored?", "expected_keywords": ["enhanced", "monitoring", "risk", "customer"], "gold_answer": "High-risk HNIs require enhanced ongoing monitoring and verification that transaction volume aligns with declared wealth."},
    {"query": "What is the purpose of Enhanced Due Diligence (EDD) for high-risk accounts?", "expected_keywords": ["enhanced due diligence", "edd", "high risk"], "gold_answer": "EDD mitigates elevated ML/TF risks through deeper verification, senior approval, and stricter transaction monitoring."},
    {"query": "When is senior management approval mandatory for opening an account?", "expected_keywords": ["senior management", "approval", "pep", "correspondent"], "gold_answer": "Senior management approval is mandatory for opening or continuing accounts of PEPs and correspondent banking relationships."},
    {"query": "How does country risk affect a customer's KYC risk rating?", "expected_keywords": ["risk", "jurisdiction", "fatf", "country"], "gold_answer": "Customers linked to high-risk or FATF-monitored jurisdictions must be assigned higher risk ratings and enhanced monitoring."},
    {"query": "What should a bank do if it cannot complete CDD or verify identity?", "expected_keywords": ["due diligence", "refuse", "str", "account"], "gold_answer": "The bank must not open the account or commence business relations, or should terminate the relationship and consider filing an STR."},
    {"query": "How are trust and society accounts verified under KYC?", "expected_keywords": ["trust", "society", "beneficial owner", "kyc"], "gold_answer": "Banks must verify registration certificates, trust deeds, trustees/settlors/beneficiaries, and authorized signatories."},
    {"query": "What is the beneficial ownership threshold for partnerships and trusts?", "expected_keywords": ["beneficial owner", "partnership", "trust"], "gold_answer": "For partnerships, individuals entitled to >10% capital/profits; for trusts, the settlor, trustee, protector, and beneficiaries."},

    # 46-65: PMLA & FIU-IND Reporting (STR, CTR, CBWTR, NTR, CCR)
    {"query": "When must a bank file a Suspicious Transaction Report (STR) with FIU-IND?", "expected_keywords": ["suspicious", "fiu", "str", "report"], "gold_answer": "Banks must file an STR with FIU-IND within 7 days of arriving at a conclusion that a transaction is suspicious."},
    {"query": "What is the timeline for filing an STR after forming suspicion?", "expected_keywords": ["days", "suspicious", "fiu", "str"], "gold_answer": "An STR must be furnished to the Director, FIU-IND not later than 7 working days of arriving at suspicion."},
    {"query": "What is the threshold for Cash Transaction Reports (CTR)?", "expected_keywords": ["cash", "ten lakh", "10 lakh", "ctr"], "gold_answer": "Cash transactions exceeding Rs 10 lakh, or a series of integrally connected cash transactions exceeding Rs 10 lakh in a month, must be reported in a CTR."},
    {"query": "How are structured or split cash transactions below Rs 10 lakh treated?", "expected_keywords": ["cash", "aggregate", "threshold", "series", "transactions"], "gold_answer": "Integrally connected cash transactions aggregating above Rs 10 lakh in a month or structured to evade thresholds must be reported."},
    {"query": "What is the threshold for Cross-Border Wire Transfer Reports (CBWTR)?", "expected_keywords": ["wire transfer", "cross border", "lakh", "cbwtr"], "gold_answer": "Cross-border wire transfers exceeding Rs 5 lakh (or foreign currency equivalent) originating or terminating in India must be reported."},
    {"query": "What is a Non-Profit Organisation Transaction Report (NTR)?", "expected_keywords": ["ntr", "non-profit", "fiu", "report"], "gold_answer": "Receipts by Non-Profit Organisations exceeding Rs 10 lakh (or equivalent) must be reported to FIU-IND in an NTR."},
    {"query": "When must a Counterfeit Currency Report (CCR) be filed?", "expected_keywords": ["counterfeit", "ccr", "currency", "report"], "gold_answer": "All cash transactions where forged or counterfeit currency notes are detected must be reported to FIU-IND in a CCR."},
    {"query": "What is the tipping-off prohibition regarding STRs?", "expected_keywords": ["tipping off", "confidential", "disclose", "suspicious"], "gold_answer": "Banks and staff are prohibited from disclosing (tipping off) to the customer or third parties that an STR has been or will be filed."},
    {"query": "Who is the Principal Officer and what are their duties?", "expected_keywords": ["principal officer", "fiu", "designated director"], "gold_answer": "The Principal Officer is responsible for monitoring, evaluating alerts, and furnishing STRs, CTRs, and other reports to FIU-IND."},
    {"query": "What is the role of the Designated Director under PMLA?", "expected_keywords": ["designated director", "compliance", "board"], "gold_answer": "The Designated Director ensures overall compliance with PMLA and PML Rules by the reporting entity."},
    {"query": "What does Section 12 of the Prevention of Money-Laundering Act (PMLA) require?", "expected_keywords": ["pmla", "section 12", "record", "fiu"], "gold_answer": "Section 12 mandates reporting entities to maintain transaction/identity records and furnish prescribed reports to FIU-IND."},
    {"query": "How long must banks preserve KYC and transaction records under PMLA?", "expected_keywords": ["five years", "5 years", "record", "preserve", "maintenance"], "gold_answer": "Records must be preserved for at least 5 years from the date of transaction or 5 years after the business relationship ends."},
    {"query": "By when must monthly CTR, NTR, CBWTR, and CCR reports be submitted to FIU-IND?", "expected_keywords": ["15th", "succeeding month", "fiu", "report"], "gold_answer": "Monthly reports (CTR, NTR, CBWTR, CCR) must be submitted to FIU-IND by the 15th day of the succeeding month."},
    {"query": "Should attempted suspicious transactions that were not completed be reported?", "expected_keywords": ["attempted", "suspicious", "str", "report"], "gold_answer": "Yes, even attempted suspicious transactions that were not completed must be reported in an STR to FIU-IND."},
    {"query": "What details are mandatory in wire transfer originator and beneficiary records?", "expected_keywords": ["wire transfer", "originator", "beneficiary"], "gold_answer": "Originator name, account number/reference, address/ID, and beneficiary name and account number must accompany wire transfers."},
    {"query": "What is the threshold for cross-border wire transfer originator verification?", "expected_keywords": ["wire transfer", "originator", "beneficiary", "threshold"], "gold_answer": "Cross-border wire transfers above Rs 50,000 (or equivalent) require full verified originator and beneficiary information."},
    {"query": "How must an intermediary bank handle a wire transfer missing originator details?", "expected_keywords": ["intermediary", "originator", "wire transfer"], "gold_answer": "Intermediary banks must have risk-based policies to execute, reject, or suspend wire transfers lacking required originator/beneficiary info."},
    {"query": "What must a beneficiary bank check on incoming wire transfers?", "expected_keywords": ["beneficiary", "wire transfer", "information"], "gold_answer": "Beneficiary banks must verify beneficiary identity if not previously verified and detect missing originator information."},
    {"query": "What are the domestic wire transfer record-keeping rules?", "expected_keywords": ["domestic", "wire transfer", "originator"], "gold_answer": "Ordering banks must ensure originator information accompanies domestic wire transfers or is available within 3 business days."},
    {"query": "What penalties apply for violating PMLA Section 12 or RBI KYC Directions?", "expected_keywords": ["penalty", "violation", "compliance", "direction"], "gold_answer": "Non-compliance attracts monetary penalties under Section 13 of PMLA / Banking Regulation Act and regulatory enforcement actions."},

    # 66-85: Governance, Audit, Training & Specific Scenarios
    {"query": "What are the internal audit requirements for AML/KYC compliance?", "expected_keywords": ["audit", "internal", "compliance", "kyc"], "gold_answer": "Banks must have an independent internal audit function to periodically test the effectiveness of KYC/AML policies and controls."},
    {"query": "What staff training and screening is required under KYC policy?", "expected_keywords": ["training", "staff", "employee", "kyc"], "gold_answer": "Banks must screen employees before hiring and provide ongoing AML/KYC training to frontline, compliance, and audit staff."},
    {"query": "Can a bank open an account without PAN or Form 60?", "expected_keywords": ["pan", "form 60", "kyc"], "gold_answer": "Banks must obtain PAN or Form 60 as per Income Tax Rules and KYC Directions before opening accounts or high-value transactions."},
    {"query": "What is the rule for sharing KYC information with law enforcement or FIU-IND?", "expected_keywords": ["fiu", "information", "furnish", "record"], "gold_answer": "Reporting entities must furnish requested records and reports to FIU-IND and authorized agencies under PMLA."},
    {"query": "How are Politically Exposed Persons defined under RBI KYC Directions?", "expected_keywords": ["politically exposed", "pep", "foreign"], "gold_answer": "PEPs are individuals entrusted with prominent public functions by a foreign country, such as heads of state, senior politicians, or judges."},
    {"query": "What is the role of Central KYC Records Registry (CKYCR) in reducing duplicate KYC?", "expected_keywords": ["ckycr", "central kyc", "identifier"], "gold_answer": "CKYCR assigns a 14-digit KYC Identifier allowing customers to reuse verified KYC across financial institutions."},
    {"query": "How should banks handle accounts of proprietary concerns?", "expected_keywords": ["proprietary", "business", "kyc", "proof"], "gold_answer": "Banks must verify the proprietor's OVD along with two proofs of the business entity's name and address."},
    {"query": "What documents are needed for partnership firm KYC?", "expected_keywords": ["partnership", "deed", "beneficial owner"], "gold_answer": "Registration certificate, partnership deed, PAN, OVD of authorized persons, and beneficial owner identification."},
    {"query": "How should banks handle KYC for minors?", "expected_keywords": ["minor", "guardian", "kyc"], "gold_answer": "KYC of the natural or legal guardian is conducted when opening an account for a minor."},
    {"query": "What is e-KYC authentication through UIDAI?", "expected_keywords": ["e-kyc", "aadhaar", "uidai"], "gold_answer": "e-KYC is electronic verification of identity and address using Aadhaar biometric or OTP authentication with explicit customer consent."},
    {"query": "What does Customer Acceptance Policy (CAP) prohibit?", "expected_keywords": ["customer acceptance", "anonymous", "fictitious"], "gold_answer": "CAP ensures no account is opened in anonymous, fictitious, or benami names, and prevents unnecessary harassment of genuine customers."},
    {"query": "How should banks monitor cash deposits across multiple branches?", "expected_keywords": ["cash", "monitoring", "transactions", "branch"], "gold_answer": "Banks must aggregate cash transactions across all branches under the customer's UCIC for CTR and structuring detection."},
    {"query": "What is the rule for preservation of records of closed accounts?", "expected_keywords": ["five years", "5 years", "record", "business relationship"], "gold_answer": "Records must be retained for at least 5 years after the business relationship between the customer and bank has ended."},
    {"query": "What is PMLA Section 12AA Enhanced Due Diligence?", "expected_keywords": ["12aa", "enhanced due diligence", "pmla"], "gold_answer": "Section 12AA requires authentication of client identity, ownership/financial position, and purpose of specified transactions."},
    {"query": "How must banks verify the identity of a Limited Liability Partnership (LLP)?", "expected_keywords": ["llp", "beneficial owner", "incorporation"], "gold_answer": "Banks must obtain the Certificate of Incorporation, LLP Agreement, PAN, and identify designated partners and beneficial owners."},
    {"query": "What is the difference between a CTR and an STR?", "expected_keywords": ["ctr", "str", "cash", "suspicious"], "gold_answer": "CTR is threshold-based (cash > Rs 10 lakh/month), while STR is risk/behavior-based regardless of transaction amount."},
    {"query": "Why must banks maintain audit trails of AML alerts and resolutions?", "expected_keywords": ["record", "audit", "alert", "monitoring"], "gold_answer": "Audit trails ensure accountability and enable regulators/FIU-IND to review why alerts were escalated or dismissed."},
    {"query": "How does transaction velocity trigger AML red flags?", "expected_keywords": ["monitoring", "suspicious", "transactions", "threshold"], "gold_answer": "High-frequency transfers or rapid depletion of balances inconsistent with customer profile indicate potential layering or structuring."},
    {"query": "What is required when opening an account for a foreign national or NRI?", "expected_keywords": ["passport", "nri", "kyc", "ovd"], "gold_answer": "Banks must verify passport/visa and overseas/local address proofs as per RBI KYC Directions."},
    {"query": "How should banks handle cross-border remittances from high-risk countries?", "expected_keywords": ["cross-border", "high risk", "fatf", "monitoring"], "gold_answer": "Cross-border remittances linked to FATF high-risk jurisdictions require EDD, source-of-funds checks, and STR evaluation."},

    # 86-100: Practical Investigation & Compliance Scenarios
    {"query": "Should an analyst file an STR if a customer splits Rs 45,000 into three Rs 15,000 withdrawals?", "expected_keywords": ["suspicious", "series", "transactions", "str"], "gold_answer": "Repeated split withdrawals aimed at evading monitoring or inconsistent with profile warrant investigation and STR evaluation."},
    {"query": "What should an AML officer do if a customer refuses to provide source of funds?", "expected_keywords": ["source of funds", "due diligence", "str", "suspicious"], "gold_answer": "Inability or refusal to explain source of funds is a strong red flag requiring restriction of transactions and potential STR filing."},
    {"query": "Does a bank need to report an STR even if the amount is below Rs 10 lakh?", "expected_keywords": ["suspicious", "str", "fiu", "amount"], "gold_answer": "Yes, STRs have no minimum monetary threshold; any suspicious transaction regardless of amount must be reported."},
    {"query": "How does UCIC help detect structuring across multiple accounts?", "expected_keywords": ["ucic", "monitoring", "transactions", "customer"], "gold_answer": "UCIC links all accounts of a customer, enabling the bank to aggregate transactions across accounts and branches."},
    {"query": "What records must be maintained for wire transfers below Rs 50,000?", "expected_keywords": ["wire transfer", "record", "originator"], "gold_answer": "Even below thresholds, banks must maintain basic transaction records and monitor for splitting/structuring."},
    {"query": "Can a bank share STR filing details with the customer's auditor or lawyer?", "expected_keywords": ["tipping off", "confidential", "disclose"], "gold_answer": "No, tipping-off prohibitions strictly bar disclosing STR existence to the customer or unauthorized third parties."},
    {"query": "What is the role of the Board of Directors in KYC/AML governance?", "expected_keywords": ["board", "kyc policy", "compliance"], "gold_answer": "The Board approves the KYC policy, reviews enterprise ML/TF risk assessments, and oversees AML compliance."},
    {"query": "How often must enterprise-wide ML/TF risk assessment be updated?", "expected_keywords": ["risk assessment", "periodic", "money laundering"], "gold_answer": "Banks must periodically review and update their ML/TF risk assessment and when new products/risks emerge."},
    {"query": "What is required for KYC of Government departments or statutory bodies?", "expected_keywords": ["government", "kyc", "authorised"], "gold_answer": "Banks verify the letter/authorization of the competent authority and OVD of the authorized signatory."},
    {"query": "How should banks verify Unincorporated Associations or Bodies of Individuals?", "expected_keywords": ["association", "resolution", "beneficial owner"], "gold_answer": "Banks obtain the managing body resolution, power of attorney, OVD of authorized persons, and beneficial ownership details."},
    {"query": "What is the rule for maintaining records of identity of clients under PMLA?", "expected_keywords": ["record", "identity", "five years", "pmla"], "gold_answer": "Under Section 12(1)(e) of PMLA, client identity records must be maintained for 5 years after the business relationship ends."},
    {"query": "When is a transaction considered suspicious under PML Rules?", "expected_keywords": ["suspicious", "unusual", "complex", "rationale"], "gold_answer": "A transaction appearing unusually complex, lacking economic rationale, or raising reasonable ground of proceeds of crime is suspicious."},
    {"query": "What happens if a reporting entity fails to furnish CTR or STR on time?", "expected_keywords": ["penalty", "fiu", "section 13", "compliance"], "gold_answer": "Director FIU-IND may impose monetary penalties under Section 13 of PMLA for delayed or non-submission of reports."},
    {"query": "How should banks monitor dormant accounts that suddenly become active with large transfers?", "expected_keywords": ["monitoring", "suspicious", "large", "transactions"], "gold_answer": "Sudden reactivation of dormant accounts with high-value transfers requires re-KYC verification and STR evaluation."},
    {"query": "What is the purpose of Record Preservation in electronic or physical form?", "expected_keywords": ["record", "preserve", "five years", "reconstruct"], "gold_answer": "Records must be preserved so individual transactions can be reconstructed for FIU-IND and law enforcement investigations."},
]


def is_relevant(doc_text: str, keywords: list[str]) -> bool:
    lowered = doc_text.lower()
    for kw in keywords:
        if kw in lowered:
            return True
    return False


async def call_with_retry(fn, prompt: str, retries: int = 4):
    """429 rate limit ya occasional 400 JSON glitch aaye toh retry karta hai."""
    for attempt in range(retries):
        try:
            return await fn(prompt)
        except Exception as e:
            err = str(e).lower()
            if "429" in err or "rate" in err or "tool_use_failed" in err or "400" in err:
                wait_sec = 2 ** attempt
                print(f"  [Retry {attempt + 1}] waiting {wait_sec}s...")
                await asyncio.sleep(wait_sec)
            else:
                raise
    return await fn(prompt)


async def run_full_rag_eval():
    qdrant = get_qdrant_client()
    context_precisions = []
    context_recalls = []
    faithfulness_scores = []
    relevancy_scores = []
    correctness_scores = []
    latencies_ms = []

    try:
        eval_cases = GOLDEN_SET[:20]  # 20-question golden set so Groq free-tier TPD never overflows
        total = len(eval_cases)
        for idx, case in enumerate(eval_cases, start=1):
            start = time.perf_counter()
            docs = await hybrid_search(case["query"], qdrant, top_k=5)
            elapsed_ms = (time.perf_counter() - start) * 1000
            latencies_ms.append(elapsed_ms)

            # 1. Retrieval Metrics (Context Precision & Context Recall)
            relevant_count = 0
            context_block = ""
            for doc in docs:
                text = doc.get("text", "")
                if is_relevant(text, case["expected_keywords"]):
                    relevant_count += 1
                context_block += f"[{doc.get('doc_name')} | {doc.get('section')}]: {text}\n\n"

            ctx_precision = relevant_count / max(len(docs), 1)
            ctx_recall = 1.0 if relevant_count > 0 else 0.0
            context_precisions.append(ctx_precision)
            context_recalls.append(ctx_recall)

            # 2. Generate Grounded Answer using Groq LLM
            gen_prompt = f"""Answer the compliance question strictly using ONLY the context below. Cite the exact [Section].
Context:
{context_block}

Question: {case['query']}"""
            gen_res = await call_with_retry(eval_llm.ainvoke, gen_prompt)
            generated_answer = gen_res.content

            # 3. LLM-as-a-Judge (Faithfulness, Answer Relevancy, Answer Correctness)
            judge_prompt = f"""Score the generated answer from 0.0 to 1.0 on 3 metrics and return ONLY valid JSON with keys "faithfulness", "answer_relevancy", "answer_correctness":
1. faithfulness: Are all claims and citations strictly supported by the Context (no hallucination)?
2. answer_relevancy: Does it directly and completely answer the Question without fluff?
3. answer_correctness: Does it match the Gold Answer's regulatory rule and verdict?

Question: {case['query']}
Context: {context_block}
Gold Answer: {case['gold_answer']}
Generated Answer: {generated_answer}"""

            scores: JudgeScores = await call_with_retry(judge_llm.ainvoke, judge_prompt)
            faithfulness_scores.append(scores.faithfulness)
            relevancy_scores.append(scores.answer_relevancy)
            correctness_scores.append(scores.answer_correctness)

            print(
                f"[{idx:03d}/{total}] "
                f"P@5={ctx_precision:.2f} | R@5={ctx_recall:.2f} | "
                f"Faith={scores.faithfulness:.2f} | Rel={scores.answer_relevancy:.2f} | "
                f"Corr={scores.answer_correctness:.2f} | {elapsed_ms:.0f} ms"
            )
            await asyncio.sleep(0.25)  # Gentle pacing for Groq rate limits
    finally:
        await qdrant.close()

    n = len(eval_cases)
    avg_p = sum(context_precisions) / n
    avg_r = sum(context_recalls) / n
    avg_f = sum(faithfulness_scores) / n
    avg_rel = sum(relevancy_scores) / n
    avg_corr = sum(correctness_scores) / n
    p50_ms = statistics.median(latencies_ms)

    print("\n=== FinSentinel 100-Query RAG Evaluation Scorecard ===")
    print(f"Total Queries                      : {n}")
    print(f"Context Precision  (Target > 0.80) : {avg_p:.3f}")
    print(f"Context Recall     (Target > 0.85) : {avg_r:.3f}")
    print(f"Faithfulness       (Target > 0.90) : {avg_f:.3f}")
    print(f"Answer Relevancy   (Target > 0.85) : {avg_rel:.3f}")
    print(f"Answer Correctness (Target > 0.85) : {avg_corr:.3f}")
    print(f"P50 Retrieval Time                 : {p50_ms:.1f} ms")


if __name__ == "__main__":
    asyncio.run(run_full_rag_eval())
