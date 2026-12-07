# uuid: Qdrant mein har PDF chunk ko ek unique ID dene ke liye
import uuid
# AsyncQdrantClient: Qdrant Cloud se async operations (collection check/create/upsert) karne ke liye
from qdrant_client import AsyncQdrantClient
# Distance (COSINE similarity), PointStruct (ek vector + payload record), VectorParams (vector size config)
from qdrant_client.models import Distance, PointStruct, VectorParams

# settings: .env se QDRANT_COLLECTION name lene ke liye
from app.core.config import settings
# parse_pdf_into_chunks: PDF bytes ko section-wise chunks mein todne ke liye
from app.rag.chunks import parse_pdf_into_chunks
# VECTOR_SIZE (1024 for bge-m3) aur embed_texts (Ollama se vectors nikalne ke liye)
from app.rag.embeddings import VECTOR_SIZE, embed_texts


async def ingest_pdf_to_qdrant(pdf_bytes: bytes, doc_name: str, qdrant: AsyncQdrantClient) -> int:
    # 1. PDF ke raw bytes ko chunks list mein convert karo (har chunk mein doc_name, page_num, section, text hoga)
    chunks = parse_pdf_into_chunks(pdf_bytes, doc_name)
    if not chunks:
        return 0  # Agar PDF khali ya scanned image nikli toh 0 chunks return karo

    # 2. Check karo ki Qdrant mein humari collection pehle se bani hai ya nahi
    collections = await qdrant.get_collections()
    existing = set()
    for c in collections.collections:
        existing.add(c.name)

    # Agar collection nahi hai, toh 1024-dim (bge-m3) + COSINE distance ke saath nayi collection banao
    if settings.QDRANT_COLLECTION not in existing:
        await qdrant.create_collection(
            collection_name=settings.QDRANT_COLLECTION,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )

    # 3. Saare chunks mein se sirf "text" nikal kar Ollama (bge-m3) se 1024-dim vectors mangwao
    texts = []
    for c in chunks:
        texts.append(c["text"])
    vectors = await embed_texts(texts)

    # 4. PointStruct kya hota hai? Jaise SQL DB mein ek "Row" hoti hai, waise hi Qdrant Vector DB mein ek "Point" hota hai!
    #    Har PointStruct mein 3 cheezein hoti hain:
    #    - id: unique UUID (SQL Primary Key jaisa, taaki multiple PDFs ek-dusre ko overwrite na karein)
    #    - vector: 1024 numbers ki list (semantic search ke liye)
    #    - payload: JSON dict (original text + doc_name + section + page_num — search ke baad yahi wapas milta hai)
    points = []
    for i in range(len(chunks)):
        points.append(PointStruct(id=str(uuid.uuid4()), vector=vectors[i], payload=chunks[i]))

    # 5. Saare points 100-100 ke batches mein Qdrant Cloud mein upload karo (taaki badi PDF par network timeout na ho)
    batch_size = 100
    for i in range(0, len(points), batch_size):
        await qdrant.upsert(collection_name=settings.QDRANT_COLLECTION, points=points[i : i + batch_size])
    return len(points)
