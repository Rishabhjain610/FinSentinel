# FinSentinel — Explainable AML Risk Scoring & Cited SAR Investigation Platform

FinSentinel is an end-to-end Anti-Money Laundering (AML) & Financial Crime Investigation platform combining **calibrated XGBoost + SHAP explainability**, a **Multi-Factor AML Rule Engine**, **Hybrid Policy RAG** (`bge-m3` Dense + BM25 + RRF + Cross-Encoder + `qwen/qwen3.8-27b`), **Neon PostgreSQL**, a **3-Node LangGraph Compliance Agent** with Human-in-the-Loop (HITL) verification, and a **React Compliance Workstation** with **pdfmake** SAR export.

---

## Live Demo

https://github.com/user-attachments/assets/04eab792-2762-473a-a1d9-462920cc14db

---

## Architecture Overview

1. **Stage 1 — Real-Time Risk Scoring & Multi-Factor AML Rules:**
   - Calibrated **XGBoost** model trained on `6.36M` PaySim transactions scores incoming transactions and extracts the **top 3 SHAP risk drivers**.
   - **Multi-Factor Rule Layer** in Neon PostgreSQL:
     - **FATF Jurisdiction Screening:** Blacklist (`KP`, `IR`, `MM` → `>= 0.90` auto-flag) and Greylist (`NG`, `SY`, `VE`, `YE`, etc. → `>= 0.55` risk boost).
     - **24-Hour Near-₹50k Structuring:** Detects `3+` transfers/cash-outs clustered in `₹35,000–₹49,999` within 24 hours to evade the RBI ₹50,000 reporting threshold (`>= 0.85`).
     - **24-Hour High-Velocity Burst:** `4+` outflows totaling `>= ₹1,00,000` within 24 hours (`>= 0.82`).
     - **Income-to-Volume Mismatch:** 90-day outflow exceeding `3× declared_income` (`>= ₹1,00,000` → `>= 0.80`).
     - **New Mule Account & KYC Tier Checks:** Accounts `< 30 days` old (`>= 0.78`) or `TIER_1` KYC (`>= 0.76`) moving `>= ₹1,00,000`.
2. **Stage 2 — Hybrid Policy RAG & Qwen 3.8 Compliance Assistant:**
   - Parses RBI KYC Directions & PMLA PDFs with **PyMuPDF + `RecursiveCharacterTextSplitter`** while preserving `doc_name`, `page_num`, and `section` metadata.
   - **4-Stage Retrieval:** Qdrant Dense (`bge-m3`, 1024-dim via Ollama) + `BM25Okapi` Sparse → Reciprocal Rank Fusion (`k=60`) → `CrossEncoder` reranking (`top_k=5`).
   - Synthesizes direct, grounded compliance answers with `[Document | Section]` citations via **Groq `qwen/qwen3.8-27b`**.
3. **Stage 3 — LangGraph Investigation, HITL & PDF Reporting:**
   - **Node 1 (`gather`):** Guarded read-only SQL tool (`fetch_customer_context`) + Hybrid Policy Search (`search_rbi_policies`).
   - **Node 2 (`draft_sar`):** Generates a strict Pydantic `SARReport` via Groq (`with_structured_output`).
   - **Node 3 (`fact_check`):** Verifies every cited `[Section]` against retrieved chunks and loops back to rewrite (up to 2 retries) if any unverified section is found.
   - **Analyst Workstation & Audit Trail:** React frontend (`/`, `/reports`, `/investigate/:alertId`) with analyst sign-in, batch CSV scoring (`data/sample_fatf_test.csv`), chatbot-style Policy Assistant, `X`-day manual ledger check, HITL `ESCALATED` / `DISMISSED` resolution (`AuditLog`), and **pdfmake** A4 SAR PDF export.

---

## Observed Benchmarks & Evaluation Results

### 1. Offline ML Pipeline (`ml_training/train_xgboost.py` & `evals/ml_eval.py`)
Trained on the full **PaySim** dataset (`6,362,620` transactions, `8,213` fraud cases) using `tree_method="hist"` on NVIDIA GPU (`cuda:0`) with an 80/20 stratified split and `CalibratedClassifierCV`, and evaluated on the `1,272,524`-row holdout test split (`1,643` fraud cases) at `0.50` probability threshold:

| Metric | Observed Result |
| :--- | :--- |
| **Dataset Size** | 6,362,620 rows (8,213 fraud) |
| **Holdout Test Split** | 1,272,524 rows (1,643 fraud) |
| **Train ROC-AUC** | **1.0000** |
| **Test ROC-AUC** | **0.9996** |
| **Test PR-AUC** | **0.9776** |
| **Test Accuracy** | **99.9781%** |
| **Fraud Precision (Class 1)** | **85.63%** |
| **Fraud Recall (Class 1)** | **99.76%** (1,639 / 1,643 caught) |
| **Fraud F1-Score (Class 1)** | **92.16%** |
| **Confusion Matrix** | `TN=1,270,606` \| `FP=275` \| `FN=4` \| `TP=1,639` |
| **Serialized Artifact** | `163 KB` (`aml_xgb_model.joblib`) |

### 2. Batch CSV Scoring Test (`data/sample_batch_test.csv`)
| Metric | Observed Result |
| :--- | :--- |
| **Total Processed** | 65 transactions |
| **Flagged Alerts** | 13 (10 full-drain ML frauds + 3 multi-step structuring alerts) |

### 3. 60-Query Hybrid RAG Retrieval Benchmark (`evals/rag_eval.py`)
Evaluated across 60 RBI KYC / AML / PMLA compliance queries:

| Metric | Observed Result |
| :--- | :--- |
| **Recall@5 (Hit@5)** | **100.0% (60/60)** |
| **Precision@5** | **93.0%** |
| **MRR (Mean Reciprocal Rank)** | **0.981** |
| **NDCG@5** | **0.979** |
| **Metadata / Section Integrity** | **100.0%** |
| **P50 Retrieval Latency** | **1364.4 ms** |
| **Avg Retrieval Latency** | **2272.5 ms** |

### 4. End-to-End LLM Generation & Faithfulness (`evals/rag_eval.py` — 20-Query Golden AML Set)
Evaluated with Groq `openai/gpt-oss-20b` (`json_mode` LLM-as-a-Judge) over the 20-query Golden AML compliance set:

| Category | Metric | Target | Observed |
| :--- | :--- | :--- | :--- |
| **Retrieval Quality** | **Context Precision** | > 0.80 | **0.890** |
| **Retrieval Quality** | **Context Recall** | > 0.85 | **1.000** |
| **Generation Quality** | **Faithfulness (Groundedness)** | > 0.90 | **0.891** |
| **Generation Quality** | **Answer Relevancy** | > 0.85 | **0.895** |
| **End-to-End** | **Answer Correctness / Citation** | > 0.85 | **0.850** |
| **Latency** | **P50 Retrieval Time** | — | **2584.3 ms** |

---

## How Each Metric Is Measured & What It Means

1. **ROC-AUC & PR-AUC (`evals/ml_eval.py`):** ROC-AUC measures fraud vs. legitimate separation (`0.9996`); PR-AUC (`0.9776`) measures precision-recall trade-off under heavy class imbalance (`0.13%` fraud).
2. **Recall@5 / Hit@5 (`evals/rag_eval.py`):** Percentage of queries where at least one relevant RBI/PMLA rule appears in the top-5 retrieved chunks.
3. **Precision@5 (`evals/rag_eval.py`):** Out of the 5 chunks returned per query, the proportion that are actually relevant (`0.93` = ~4.65 / 5 chunks on-topic).
4. **MRR & NDCG@5 (`evals/rag_eval.py`):** MRR (`0.981`) measures how high the *first* relevant chunk ranks (`1.0` = always #1); NDCG@5 (`0.979`) scores the ranking order of *all* relevant chunks in top-5.
5. **Faithfulness, Answer Relevancy & Answer Correctness (`evals/rag_eval.py`):** Automated LLM-as-a-Judge (`JudgeScores` Pydantic schema) scoring generated answers `0.0–1.0` against retrieved context and human-written gold compliance verdicts.

---

## Project Structure

```text
FinSentinel/
├── backend/                  # FastAPI + SQLAlchemy (Neon) + Qdrant + LangGraph + XGBoost/SHAP
│   └── app/
│       ├── agents/           # 3-node LangGraph SAR workflow (gather -> draft_sar -> fact_check)
│       ├── api/              # v1 routes & services (transactions, policies, investigations)
│       ├── ml/               # XGBoost + SHAP scorer
│       ├── models/           # SQLAlchemy ORM models (Customer, Transaction, Alert, AuditLog)
│       └── rag/              # PyMuPDF chunking, Ollama bge-m3 embeddings, BM25 + RRF + CrossEncoder
├── frontend/                 # React 19 + Vite + Tailwind CSS v4 + Axios + React Context + pdfmake
│   └── src/
│       ├── components/       # Navbar, ShapChart, SarReportCard (with pdfmake export)
│       ├── context/          # ServerDataContext, AlertDataContext
│       └── pages/            # Login, Home (Transactions + Policy Chatbot), Investigate, Reports
├── ml_training/              # PaySim GPU XGBoost training script & serialized model artifact
├── evals/                    # ML holdout evaluation (ml_eval.py) & RAG benchmark (rag_eval.py)
└── data/                     # Sample multi-scenario CSV (sample_fatf_test.csv)
```

---

## API Endpoints (`/api/v1`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/v1/transactions/score` | Score single transaction + SHAP + FATF & multi-factor AML rules |
| `POST` | `/api/v1/transactions/batch-csv` | Batch score uploaded CSV transactions |
| `GET` | `/api/v1/transactions/alerts` | List recent flagged alerts & saved SAR reports |
| `POST` | `/api/v1/policies/upload` | Ingest & index RBI/PMLA PDF into Qdrant |
| `GET` | `/api/v1/policies/search` | Hybrid retrieval + `qwen/qwen3.8-27b` cited compliance answer |
| `POST` | `/api/v1/investigate/{alert_id}` | Run 3-node LangGraph SAR investigation & save to DB |
| `GET` | `/api/v1/investigate/{alert_id}/history` | Analyst read-only manual check (`days`, `flagged_only`) |
| `POST` | `/api/v1/investigate/{alert_id}/chat` | Follow-up Q&A grounded in saved SAR |
| `POST` | `/api/v1/investigate/{alert_id}/resolve` | HITL `ESCALATED` / `DISMISSED` resolution + AuditLog |

---

## Running Locally

### 1. Local Embeddings (Ollama)
```powershell
ollama serve
ollama pull bge-m3
```

### 2. Backend (FastAPI)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```
Open Swagger UI at `http://127.0.0.1:8000/docs`.

### 3. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.
