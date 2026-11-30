from fastapi import UploadFile
from app.core.database import get_qdrant_client
from app.rag.ingest import ingest_pdf_to_qdrant
from app.rag.reranker import hybrid_search


async def upload_policy_pdfs(files: list[UploadFile]) -> dict:
    """Ek ya multiple RBI/AML PDFs ko chunk + embed karke Qdrant mein save karta hai."""
    qdrant = get_qdrant_client()
    uploaded = []

    try:
        for file in files:
            # Uploaded PDF ke raw bytes padho
            pdf_bytes = await file.read()
            # Chunking + bge-m3 embedding + Qdrant upsert
            count = await ingest_pdf_to_qdrant(pdf_bytes, file.filename, qdrant)
            uploaded.append({"filename": file.filename, "chunks_indexed": count})
    finally:
        # Chahe error aaye ya success, Qdrant connection hamesha cleanly close hoga
        await qdrant.close()

    return {"uploaded": uploaded}


async def search_policy_rules(query: str, top_k: int = 5) -> dict:
    """Hybrid Search (Dense + BM25 + RRF + Cross-Encoder) se top_k rules nikalta hai."""
    qdrant = get_qdrant_client()
    try:
        results = await hybrid_search(query, qdrant, top_k=top_k)
    finally:
        await qdrant.close()

    return {"query": query, "results": results}