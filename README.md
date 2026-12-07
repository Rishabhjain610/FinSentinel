# FinSentinel — Explainable AML Risk Scoring & Cited SAR Investigation Agent

FinSentinel is an end-to-end Anti-Money Laundering (AML) & Financial Crime Investigation platform combining **calibrated XGBoost + SHAP explainability**, **Hybrid RAG** (`bge-m3` Dense + BM25 + RRF + Cross-Encoder), **Neon PostgreSQL**, and a **3-Node LangGraph Compliance Agent** with Human-in-the-Loop (HITL) verification.

---

## Architecture Overview

1. **Stage 1 — Real-Time Risk Scoring (`< 15 ms`):**
   - Calibrated **XGBoost** model trained on 6.36M PaySim transactions scores incoming transactions and extracts the **top 3 SHAP risk drivers**.
   - Rule layer applies **FATF Black/Grey List** country checks and **90-day structuring/smurfing** detection in Neon PostgreSQL.
2. **Stage 2 — Hybrid Policy RAG:**
   - Parses RBI KYC Directions & PMLA PDFs with **PyMuPDF + `RecursiveCharacterTextSplitter`** while preserving `doc_name`, `page_num`, and `section` metadata.
   - **4-Stage Retrieval:** Qdrant Dense (`bge-m3`, 1024-dim via Ollama) + `BM25Okapi` Sparse → Reciprocal Rank Fusion (`k=60`) → `CrossEncoder` reranking (`top_k=5`).
3. **Stage 3 — LangGraph Investigation & HITL:**
   - **Node 1 (`gather`):** Guarded read-only SQL tool (`fetch_customer_context`) + Hybrid Policy Search tool (`search_rbi_policies`).
   - **Node 2 (`draft_sar`):** Generates a strict Pydantic `SARReport` via Groq (`with_structured_output`).
   - **Node 3 (`fact_check`):** Verifies every cited `[Section]` against retrieved chunks and loops back to rewrite (up to 2 retries) if any unverified section is found.
   - **Manual Check & Resolution:** Analysts inspect `X`-day customer history (`GET /investigate/{id}/history?days=90`) and approve/dismiss (`POST /investigate/{id}/resolve`) with full `AuditLog` tracking.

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

1. **ROC-AUC (ML Risk Scorer — `train_xgboost.py`):**
   - **What it means:** Probability that the model assigns a higher risk score to a random fraudulent transaction than to a random legitimate transaction (`0.50` = random guess, `1.00` = perfect separation).
   - **How measured:** Computed on a stratified 20% holdout test split (`1,272,524` unseen PaySim rows) using `sklearn.metrics.roc_auc_score(y_test, preds)`.
2. **Recall@5 / Hit@5 (Retrieval — `evals/rag_eval.py`):**
   - **What it means:** Percentage of test queries where at least one relevant RBI/PMLA rule appears in the top-5 retrieved chunks.
   - **How measured:** $\frac{\text{Queries with } \ge 1 \text{ relevant chunk in Top-5}}{\text{Total Queries}}$.
3. **Precision@5 (Retrieval Signal-to-Noise — `evals/rag_eval.py`):**
   - **What it means:** Out of the 5 chunks returned per query, what percentage are actually relevant (e.g. `0.93` = ~4.65 out of 5 chunks are on-topic).
   - **How measured:** Average of $\frac{\text{Relevant chunks in Top-5}}{5}$ across all queries.
4. **MRR — Mean Reciprocal Rank (`evals/rag_eval.py`):**
   - **What it means:** How high the *first* relevant chunk ranks (`1.0` = always #1, `0.5` = #2, `0.2` = #5). `0.981` means the right rule is almost always Rank #1.
   - **How measured:** $\text{MRR} = \frac{1}{N} \sum_{i=1}^{N} \frac{1}{\text{rank}_i}$.
5. **NDCG@5 — Normalized Discounted Cumulative Gain (`evals/rag_eval.py`):**
   - **What it means:** Evaluates the ranking order of *all* relevant chunks in the top-5 (penalizing relevant chunks pushed down to rank 4 or 5). `0.979` means relevant rules are consistently ranked at the top.
   - **How measured:** $\text{NDCG@5} = \frac{\text{DCG@5}}{\text{IDCG@5}}$ where $\text{DCG@5} = \sum_{i=1}^{5} \frac{\text{rel}_i}{\log_2(i + 1)}$.
6. **Metadata / Section Integrity (`evals/rag_eval.py`):**
   - **What it means:** Percentage of retrieved chunks that preserve valid `section` and `text` fields so LangGraph can produce verifiable `[Section]` citations.
7. **Faithfulness, Answer Relevancy & Answer Correctness (`evals/rag_eval.py`):**
   - **What they mean:** *Faithfulness* checks for zero hallucination against retrieved context; *Answer Relevancy* checks directness without fluff; *Answer Correctness* compares the verdict against a compliance officer's gold-standard answer.
   - **How measured:** Automated LLM-as-a-Judge (`JudgeScores` Pydantic schema) scoring each generated answer `0.0–1.0` against the retrieved context and gold answer.

---

## API Endpoints (`/api/v1`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/v1/transactions/score` | Score single transaction + SHAP + FATF/90-day structuring rules |
| `POST` | `/api/v1/transactions/batch-csv` | Batch score uploaded CSV transactions |
| `GET` | `/api/v1/transactions/alerts` | List recent flagged alerts |
| `POST` | `/api/v1/policies/upload` | Ingest & index RBI/PMLA PDF into Qdrant |
| `GET` | `/api/v1/policies/search` | Hybrid Search (Dense + BM25 + RRF + Cross-Encoder) |
| `POST` | `/api/v1/investigate/{alert_id}` | Run 3-node LangGraph SAR investigation |
| `GET` | `/api/v1/investigate/{alert_id}/history` | Analyst read-only manual check (`days`, `flagged_only`) |
| `POST` | `/api/v1/investigate/{alert_id}/chat` | Follow-up Q&A grounded in saved SAR |
| `POST` | `/api/v1/investigate/{alert_id}/resolve` | HITL `ESCALATED` / `DISMISSED` resolution + AuditLog |

---

## Running Locally

### Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```
Open Swagger UI at `http://127.0.0.1:8000/docs` (ensure `ollama serve` is running locally with `bge-m3` pulled).

### Frontend
```powershell
cd frontend
npm install
npm run dev
```
