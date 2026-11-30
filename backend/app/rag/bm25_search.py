# AsyncQdrantClient: Qdrant se stored policy chunks fetch karne ke liye
from qdrant_client import AsyncQdrantClient
# BM25Okapi: exact keyword matching algorithm (TF-IDF ka upgraded version)
from rank_bm25 import BM25Okapi
from app.core.config import settings


async def bm25_search(query: str, qdrant: AsyncQdrantClient, limit: int = 20) -> list[dict]:
    """Exact keywords ("Section 12", "10 lakh", "PMLA") match karke top-20 chunks nikalta hai."""

    # 1. scroll() Qdrant se stored points batch mein padhta hai (500-500 karke, while loop taaki 500+ chunks bhi aayein)
    #    scroll_pts output example: [Record(id="uuid-1", payload={"doc_name": "RBI.pdf", "section": "Section 12", "text": "..."}), ...]
    #    offset output example: "uuid-500" (aur pages baaki hain) ya None (sab fetch ho gaya)
    all_docs = []
    offset = None
    while True:
        scroll_pts, offset = await qdrant.scroll(
            collection_name=settings.QDRANT_COLLECTION,
            limit=500,
            offset=offset,
            with_payload=True,
        )
        # pt.payload kahan se aaya? ingest.py mein humne PointStruct(..., payload=chunks[i]) save kiya tha —
        # with_payload=True karne se Qdrant har Record (pt) ke saath wahi dict {"doc_name", "page_num", "section", "text"} wapas deta hai!
        for pt in scroll_pts:
            if pt.payload:
                all_docs.append(pt.payload)
        if offset is None:  # Jab offset None aaye matlab Qdrant mein aur pages nahi bache
            break

    if not all_docs:
        return []

    # 2. Har chunk ke text ko lowercase words mein todo
    #    corpus output example: [["section", "12", "requires", "cash", ...], ["customer", "kyc", ...]]
    corpus = []
    for doc in all_docs:
        words = doc["text"].lower().split()
        corpus.append(words)
    bm25 = BM25Okapi(corpus)

    # 3. Query ke words (e.g. ["section", "12", "cash"]) ko har chunk ke against score karo
    #    scores output example: [2.41, 0.0, 0.85] -> idx 0 par teeno words mile isliye highest score 2.41
    scores = bm25.get_scores(query.lower().split())

    # 4. Scores ke hisaab se descending indices nikalo (e.g. top_idx = [0, 2, 1]) aur top-20 dicts return karo
    top_idx = sorted(range(len(all_docs)), key=lambda i: scores[i], reverse=True)[:limit]
    results = []
    for i in top_idx:
        results.append(all_docs[i])
    return results
