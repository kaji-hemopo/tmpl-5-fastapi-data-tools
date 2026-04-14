"""RAG Celery tasks — async vector indexing and querying."""
import logging
from app.tasks.celery_app import app, job_store
from app.services.rag_service import add_documents, query_collection

logger = logging.getLogger(__name__)


def _set_status(task_id: str, status: str, result=None, error=None):
    job_store[task_id] = {"status": status, "result": result, "error": error}


@app.task(bind=True, name="app.tasks.rag_tasks.ingest_document_async")
def ingest_document_async(self, texts: list, collection_name: str, metadata: list = None):
    """Async RAG ingestion — add documents to Chroma vector store.

    Args:
        texts: list of text strings to index
        collection_name: Chroma collection name
        metadata: optional list of metadata dicts
    """
    task_id = self.request.id
    _set_status(task_id, "processing")
    logger.info(f"RAG ingest task started: {task_id} ({collection_name})")

    try:
        add_documents(
            collection_name=collection_name,
            texts=texts,
            metadata=metadata or [{}] * len(texts),
            persist_dir="./chroma_data",
        )
        result = {"collection": collection_name, "indexed_count": len(texts), "status": "indexed"}
        _set_status(task_id, "done", result=result)
        return result

    except Exception as e:
        logger.exception(f"RAG ingest task failed: {task_id}")
        _set_status(task_id, "failed", error=str(e))
        raise


@app.task(bind=True, name="app.tasks.rag_tasks.query_async")
def query_async(self, collection_name: str, query_text: str, top_k: int = 5):
    """Async RAG query — search vector store.

    Args:
        collection_name: Chroma collection name
        query_text: natural language query
        top_k: number of results to retrieve
    """
    task_id = self.request.id
    _set_status(task_id, "processing")
    logger.info(f"RAG query task started: {task_id} ({collection_name})")

    try:
        results = query_collection(
            collection_name=collection_name,
            query_text=query_text,
            top_k=top_k,
            persist_dir="./chroma_data",
        )
        _set_status(task_id, "done", result=results)
        return results

    except Exception as e:
        logger.exception(f"RAG query task failed: {task_id}")
        _set_status(task_id, "failed", error=str(e))
        raise
