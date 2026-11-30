from qdrant_client import AsyncQdrantClient
from sentence_transformers import CrossEncoder
from app.rag.bm25_search import bm25_search
from app.rag.dense_search import dense_search
from app.rag.rrf import rrf_fuse

reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", device="cpu")


async def hybrid_search(query: str, qdrant: AsyncQdrantClient, top_k: int = 5) -> list[dict]:
    """Hybrid search: BM25 (20) + Dense (20) -> RRF (10) -> Cross-Encoder Rerank (Top 5)."""
    bm25_results = await bm25_search(query, qdrant, limit=20)
    dense_results = await dense_search(query, qdrant, limit=20)
    fused_results = rrf_fuse(dense_results, bm25_results, top_n=10)
    if not fused_results:
        return []

    # Cross-Encoder ke liye (query, chunk_text) ke pairs banao
    pairs = []
    for doc in fused_results:
        pairs.append((query, doc["text"]))

    ce_scores = reranker.predict(pairs)

    # zip(fused_results, ce_scores): dono lists ko pair mein jodta hai -> [(docA, 2.1), (docB, 8.5), (docC, 0.4)]
    # key=lambda x: x[1]: har pair `x` mein x[0]=doc dict aur x[1]=score hai -> sirf score (x[1]) dekh kar sort karo!
    # reverse=True: sabse highest Cross-Encoder score wala chunk sabse upar aayega
    reranked = sorted(zip(fused_results, ce_scores), key=lambda x: x[1], reverse=True)

    # Reranked list mein se sirf Top-5 (top_k) docs nikal kar return karo
    final_docs = []
    for doc, _score in reranked[:top_k]:
        final_docs.append(doc)
    return final_docs
