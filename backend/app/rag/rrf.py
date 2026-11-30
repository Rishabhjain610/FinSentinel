# RRF (Reciprocal Rank Fusion) Formula:
#   RRF_score(doc) = 1 / (k + rank_dense) + 1 / (k + rank_bm25)
#
# Kyun use karte hain?
#   - Qdrant Cosine score 0.0-1.0 ke beech hota hai, jabki BM25 score 0-25+ kuch bhi ho sakta hai — dono ko seedha add nahi kar sakte!
#   - Isliye RRF raw scores ko ignore karke sirf RANK (1st, 2nd, 3rd...) use karta hai.
#   - k=60 standard smoothing constant hai taaki rank 1 ko rank 2 ke mukable bahut zyada unfair advantage na mile.
#
# Example (k=60):
#   - Chunk A: Dense mein Rank 1 + BM25 mein Rank 2 -> 1/(60+1) + 1/(60+2) = 0.01639 + 0.01613 = 0.03252 (Winner!)
#   - Chunk B: Sirf Dense mein Rank 1 (BM25 mein nahi) -> 1/(60+1) + 0 = 0.01639


def rrf_fuse(dense_hits: list[dict], bm25_hits: list[dict], k: int = 60, top_n: int = 10) -> list[dict]:
    """Reciprocal Rank Fusion: Dense aur BM25 rankings ko milakar Top-10 candidates deta hai."""
    # scores: har chunk text ka combined RRF score store karega
    scores: dict[str, float] = {}
    # doc_map: chunk text se wapas poora dict {"doc_name", "section", "text"} nikalne ke liye
    doc_map: dict[str, dict] = {}

    # 1. Dense Search (Qdrant) ke har result ko rank ke hisaab se score do: 1 / (k + rank)
    for rank, doc in enumerate(dense_hits, start=1):
        key = doc["text"]
        doc_map[key] = doc
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)

    # 2. BM25 Search ke har result ka score bhi usi chunk mein add karo
    #    Jo chunk Dense aur BM25 DONO mein upar aayega, uska score double boost ho jayega!
    for rank, doc in enumerate(bm25_hits, start=1):
        key = doc["text"]
        doc_map[key] = doc
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)

    # 3. Highest RRF score ke hisaab se top_n (10) chunks return karo
    top_keys = sorted(scores, key=lambda x: scores[x], reverse=True)[:top_n]
    results = []
    for key in top_keys:
        results.append(doc_map[key])
    return results
