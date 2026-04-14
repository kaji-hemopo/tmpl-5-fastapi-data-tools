"""OCR Celery tasks — async document processing."""
import json
import logging
from app.tasks.celery_app import app, job_store
from app.services.ocr_service import extract_text_from_file, extract_structured_data

logger = logging.getLogger(__name__)


def _set_status(task_id: str, status: str, result=None, error=None):
    job_store[task_id] = {"status": status, "result": result, "error": error}


@app.task(bind=True, name="app.tasks.ocr_tasks.process_document")
def process_document(self, file_bytes: bytes, content_type: str, filename: str):
    """Sync OCR: extract text + structured data from uploaded file bytes.

    Args:
        file_bytes: raw file bytes
        content_type: MIME type (application/pdf, image/png, etc.)
        filename: original filename for extension detection
    """
    task_id = self.request.id
    _set_status(task_id, "processing")
    logger.info(f"OCR task started: {task_id} ({filename})")

    try:
        raw_text = extract_text_from_file(file_bytes, filename)
        structured = extract_structured_data(raw_text)

        result = {
            "filename": filename,
            "raw_text_length": len(raw_text),
            "confidence": structured.get("confidence", 0),
            "fields": structured.get("fields", {}),
            "summary": raw_text[:500],
        }
        _set_status(task_id, "done", result=result)
        return result

    except Exception as e:
        logger.exception(f"OCR task failed: {task_id}")
        _set_status(task_id, "failed", error=str(e))
        raise


@app.task(bind=True, name="app.tasks.ocr_tasks.process_pdf_async")
def process_pdf_async(self, job_id: int, file_path: str):
    """Async PDF processing via job_id — used when file bytes already stored.

    Args:
        job_id: ProcessingJob DB id
        file_path: path to file on disk
    """
    import os
    task_id = self.request.id
    _set_status(task_id, "processing")
    logger.info(f"PDF async task started: task_id={task_id} job_id={job_id}")

    try:
        with open(file_path, "rb") as f:
            file_bytes = f.read()
        filename = os.path.basename(file_path)
        raw_text = extract_text_from_file(file_bytes, filename)
        structured = extract_structured_data(raw_text)

        result = {
            "job_id": job_id,
            "filename": filename,
            "raw_text_length": len(raw_text),
            "confidence": structured.get("confidence", 0),
            "fields": structured.get("fields", {}),
        }
        _set_status(task_id, "done", result=result)
        return result

    except Exception as e:
        logger.exception(f"PDF async task failed: {task_id}")
        _set_status(task_id, "failed", error=str(e))
        raise


def get_job_status(task_id: str) -> dict:
    """Read job status from in-memory store (Celery result backend fallback)."""
    if task_id in job_store:
        return job_store[task_id]
    return {"status": "unknown"}
