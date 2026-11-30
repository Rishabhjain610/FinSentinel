from fastapi import APIRouter, File, UploadFile
from app.api.services.policy_service import search_policy_rules, upload_policy_pdfs

router = APIRouter(prefix="/policies", tags=["Policies"])


@router.post("/upload")
async def upload_policies(files: list[UploadFile] = File(...)):
    """RBI KYC/AML PDFs upload karke Qdrant mein index karta hai."""
    return await upload_policy_pdfs(files)


@router.get("/search")
async def search_policies(query: str, top_k: int = 5):
    """Uploaded RBI policies par Hybrid Search test karne ke liye."""
    return await search_policy_rules(query, top_k=top_k)