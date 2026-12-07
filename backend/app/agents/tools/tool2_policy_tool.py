from langchain_core.tools import tool
##python function ko langchain/langraph tool banate hai (llm ya node dono call kar sakhte hain)
from app.core.database import get_qdrant_client
from app.rag.reranker import hybrid_search

@tool
async def search_rbi_policies(query:str)->list[dict]:
    """searches uploaded rbi kyc/aml policies using hybrid search (bm25+dense+rrf+cross-encoder)"""
    
    qdrant=get_qdrant_client()
    
    try:
        #top 5 sabse releveant rbi policies using hybrid search (doc_name,section,page_num,text) nikalega
        docs=await hybrid_search(query,qdrant=qdrant,top_k=5)
    finally:
        await qdrant.close()
    
    return docs
