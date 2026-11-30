# AsyncQdrantClient: Qdrant Cloud par async vector search chalane ke liye
from qdrant_client import AsyncQdrantClient
# settings: .env se QDRANT_COLLECTION name lene ke liye
from app.core.config import settings
# embed_query: search query string ko Ollama (bge-m3) se 1024-dim vector mein badalne ke liye
from app.rag.embeddings import embed_query


async def dense_search(query: str, qdrant: AsyncQdrantClient, limit: int = 20) -> list[dict]:
    # 1. Search query (e.g. "cash structuring reporting limit") ko 1024-dim vector mein convert karo
    query_vector = await embed_query(query)

    # 2. Qdrant Cloud par semantic (meaning-based) vector search chalao:
    #    - query=query_vector: bge-m3 query vector (note: query_points mein param ka naam `query` hota hai)
    #    - limit=20: top-20 sabse similar chunks nikalega (COSINE similarity se)
    #    - with_payload=True: sirf vector ID nahi, original text + doc_name + section + page_num bhi wapas laao
    search_result = await qdrant.query_points(
        collection_name=settings.QDRANT_COLLECTION,
        query=query_vector,
        limit=limit,
        with_payload=True,
    )

    # 3. search_result.points mein saare matched points hote hain -> unme se payload dict list return karo
    results = []
    for hit in search_result.points:
        if hit.payload:
            results.append(hit.payload)
    return results
