# httpx: async HTTP calls bhejne ke liye (local Ollama server se baat karne ke liye)
import httpx

# Local Ollama server ka batch embedding endpoint
OLLAMA_URL = "http://localhost:11434/api/embed"
# bge-m3: strong multilingual/legal embedding model (koi search_document prefix nahi maangta)
EMBED_MODEL = "bge-m3"
# bge-m3 har text ko 1024 decimal numbers ke vector mein convert karta hai (Qdrant collection size isi se match hona chahiye)
VECTOR_SIZE = 1024


async def embed_texts(texts: list[str]) -> list[list[float]]:
    # Saare PDF chunks ko ek hi HTTP POST call mein Ollama ko bhej kar 1024-dim vectors nikalte hain
    async with httpx.AsyncClient(timeout=120.0) as client:
        res = await client.post(OLLAMA_URL, json={"model": EMBED_MODEL, "input": texts})
        res.raise_for_status()  # Agar Ollama band ho ya error de toh turant exception raise karega
        return res.json()["embeddings"]


async def embed_query(query: str) -> list[float]:
    # Single search query (e.g. "cash structuring limit") ke liye ek 1024-dim vector nikalta hai
    vectors = await embed_texts([query])
    return vectors[0]
