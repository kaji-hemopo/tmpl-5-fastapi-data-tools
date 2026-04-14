"""Async jobs API — submit Celery tasks and poll for status."""
import logging
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from celery.result import AsyncResult

from app.tasks.celery_app import app, job_store
from app.tasks.ocr_tasks import process_document, get_job_status

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["jobs"])


class AsyncJobSubmit(BaseModel):
    job_id: int
    mode: str  # ocr | rag | transform
    file_bytes: str | None = None   # base64 encoded file bytes (optional; use job_id for stored files)
    content_type: str | None = None
    filename: str | None = None


class JobStatusResponse(BaseModel):
    task_id: str
    status: str       # queued | processing | done | failed | unknown
    result: dict | None = None
    error: str | None = None


@router.post("/async")
async def submit_async_job(payload: AsyncJobSubmit) -> dict:
    """Submit a processing job asynchronously.

    Returns immediately with a task_id. Poll GET /jobs/tasks/{task_id} for status.
    """
    logger.info(f"Async job submitted: mode={payload.mode} job_id={payload.job_id}")

    if payload.mode == "ocr":
        if payload.file_bytes and payload.content_type and payload.filename:
            # Inline file bytes path
            import base64
            file_bytes = base64.b64decode(payload.file_bytes)
            task = process_document.delay(
                file_bytes=file_bytes,
                content_type=payload.content_type,
                filename=payload.filename,
            )
        else:
            # Use stored file via job_id
            from app.main import get_db
            from app.models.database import ProcessingJob
            db = next(get_db())
            job = db.query(ProcessingJob).filter(ProcessingJob.id == payload.job_id).first()
            db.close()
            if not job:
                raise HTTPException(404, f"Job {payload.job_id} not found")

            import os, base64
            file_path = job.raw_text
            if not file_path or not os.path.exists(file_path):
                if job.structured_data:
                    try:
                        stored = __import__("json").loads(job.structured_data)
                        file_path = stored.get("file_path", "")
                    except Exception:
                        pass
                if not file_path or not os.path.exists(file_path):
                    raise HTTPException(400, f"No file found for job {payload.job_id}")

            with open(file_path, "rb") as f:
                file_bytes = f.read()

            task = process_document.delay(
                file_bytes=file_bytes,
                content_type=payload.content_type or "application/octet-stream",
                filename=job.filename or f"job_{payload.job_id}",
            )

    elif payload.mode == "rag":
        from app.tasks.rag_tasks import ingest_document_async
        # For RAG: require texts in structured_data of the job
        from app.main import get_db
        from app.models.database import ProcessingJob
        db = next(get_db())
        job = db.query(ProcessingJob).filter(ProcessingJob.id == payload.job_id).first()
        db.close()
        if not job:
            raise HTTPException(404, f"Job {payload.job_id} not found")
        texts = [job.raw_text] if job.raw_text else []
        task = ingest_document_async.delay(
            texts=texts,
            collection_name=f"job_{payload.job_id}",
            metadata=[{"filename": job.filename}],
        )

    elif payload.mode == "transform":
        from app.tasks.transform_tasks import export_job
        task = export_job.delay(job_id=payload.job_id, format="csv")

    else:
        raise HTTPException(400, f"Unknown mode: {payload.mode}")

    return {"task_id": task.id, "job_id": payload.job_id, "mode": payload.mode, "status": "queued"}


@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str) -> JobStatusResponse:
    """Poll Celery task status + result."""
    # Check in-memory store first (fast path for sync tasks that update it)
    store = get_job_status(task_id)
    if store["status"] != "unknown":
        return JobStatusResponse(
            task_id=task_id,
            status=store["status"],
            result=store.get("result"),
            error=store.get("error"),
        )

    # Fall back to Celery result backend
    result = AsyncResult(task_id, app=app)
    state = result.state.lower()  # PENDING, STARTED, SUCCESS, FAILURE, ...

    status_map = {
        "pending": "queued",
        "started": "processing",
        "success": "done",
        "failure": "failed",
        "retry": "processing",
    }
    status = status_map.get(state, state)

    return JobStatusResponse(
        task_id=task_id,
        status=status,
        result=result.result if result.ready() else None,
        error=str(result.info) if result.failed() else None,
    )
