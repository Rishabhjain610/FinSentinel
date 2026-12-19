import os

# httpx: async HTTP calls bhejne ke liye (local Ollama server se baat karne ke liye)
import httpx

# Local Ollama server ka batch embedding endpoint (Docker mein host.docker.internal use hota hai)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/embed")
# bge-m3: strong multilingual/legal embedding model (koi search_document prefix nahi maangta)
EMBED_MODEL = "bge-m3"
# bge-m3 har text ko 1024 decimal numbers ke vector mein convert karta hai (Qdrant collection size isi se match hona chahiye)
VECTOR_SIZE = 1024


async def embed_texts(texts: list[str], batch_size: int = 32) -> list[list[float]]:
    # Badi RBI PDF mein 400-600+ chunks hote hain — ek saath bhejne par Ollama timeout ho jaata hai!
    # Isliye 32-32 chunks ke chhote batches mein Ollama ko bhej kar 1024-dim vectors nikalte hain
    all_embeddings = []
    async with httpx.AsyncClient(timeout=300.0) as client:
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            res = await client.post(OLLAMA_URL, json={"model": EMBED_MODEL, "input": batch})
            res.raise_for_status()
            all_embeddings.extend(res.json()["embeddings"])
    return all_embeddings


async def embed_query(query: str) -> list[float]:
    # Single search query (e.g. "cash structuring limit") ke liye ek 1024-dim vector nikalta hai
    vectors = await embed_texts([query])
    return vectors[0]
