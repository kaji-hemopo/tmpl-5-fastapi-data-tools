"""RAG query route — query indexed documents via natural language."""
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.services.rag_service import rag_query

logger = logging.getLogger(__name__)
router = APIRouter()


class RagQueryRequest(BaseModel):
    collection_name: str
    query_text: str
    top_k: int = 5


class RagQueryResponse(BaseModel):
    collection_name: str
    query_text: str
    context: str
    sources_count: int


@router.post("/query")
async def query_rag(
    req: RagQueryRequest,
) -> RagQueryResponse:
    """Query the RAG vector store with a natural language question.
    
    Returns retrieved context chunks for use in an LLM prompt.
    """
    if not req.query_text.strip():
        raise HTTPException(400, "query_text cannot be empty")
    if not req.collection_name.strip():
        raise HTTPException(400, "collection_name cannot be empty")

    try:
        context = rag_query(
            collection_name=req.collection_name,
            query_text=req.query_text,
            top_k=req.top_k,
        )
        # Count chunks in context (split by --- separator)
        sources_count = context.count("---") + (1 if context.strip() and "No relevant" not in context else 0)

        logger.info(f"RAG query on '{req.collection_name}': {sources_count} chunks retrieved")
        return RagQueryResponse(
            collection_name=req.collection_name,
            query_text=req.query_text,
            context=context,
            sources_count=sources_count,
        )
    except Exception as e:
        logger.exception(f"RAG query failed for '{req.collection_name}'")
        raise HTTPException(500, f"RAG query failed: {e}")


@router.get("/collections/{collection_name}/exists")
async def collection_exists(collection_name: str) -> dict:
    """Check if a RAG collection exists."""
    from app.services.rag_service import _get_chroma_client
    try:
        client = _get_chroma_client()
        client.get_collection(collection_name)
        return {"collection_name": collection_name, "exists": True}
    except Exception:
        return {"collection_name": collection_name, "exists": False}
