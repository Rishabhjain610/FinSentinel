from fastapi import UploadFile
from langchain_groq import ChatGroq

from app.core.config import settings
from app.core.database import get_qdrant_client
from app.rag.ingest import ingest_pdf_to_qdrant
from app.rag.reranker import hybrid_search

policy_llm = ChatGroq(
    model="qwen/qwen3.8-27b",
    temperature=0,
    api_key=settings.GROQ_API,
)


async def upload_policy_pdfs(files: list[UploadFile]) -> dict:
    """Upload and index compliance PDFs into the policy knowledge base."""
    qdrant = get_qdrant_client()
    uploaded = []

    try:
        for file in files:
            pdf_bytes = await file.read()
            count = await ingest_pdf_to_qdrant(pdf_bytes, file.filename, qdrant)
            uploaded.append({"filename": file.filename, "chunks_indexed": count})
    finally:
        await qdrant.close()

    return {"uploaded": uploaded}


async def search_policy_rules(query: str, top_k: int = 5) -> dict:
    """Retrieve relevant policy passages and synthesize a direct cited answer with Qwen 3.8."""
    qdrant = get_qdrant_client()
    try:
        results = await hybrid_search(query, qdrant, top_k=top_k)
    finally:
        await qdrant.close()

    if not results:
        return {
            "query": query,
            "answer": "No matching policy rules were found. Please upload an RBI or PMLA compliance PDF first.",
            "citations": [],
        }

    context_blocks = []
    citations = []
    seen = set()
    for doc in results:
        doc_name = doc.get("doc_name", "Policy Document")
        section = doc.get("section", "General")
        page_num = doc.get("page_num")
        context_blocks.append(f"[{doc_name} | {section}]: {doc.get('text', '')}")
        key = (doc_name, section, page_num)
        if key not in seen:
            seen.add(key)
            citations.append(
                {"doc_name": doc_name, "section": section, "page_num": page_num}
            )

    prompt = (
        "You are an expert AML/KYC Compliance Assistant. Answer the user's compliance question "
        "clearly, concisely, and strictly using ONLY the policy excerpts below. "
        "Cite the exact [Document | Section] for every key rule. Do not invent any rules.\n\n"
        f"Policy Excerpts:\n{chr(10).join(context_blocks)}\n\n"
        f"Question: {query}"
    )

    ai_msg = await policy_llm.ainvoke(prompt)
    return {
        "query": query,
        "answer": ai_msg.content,
        "citations": citations,
    }
