"""Process route — triggers OCR/RAG/data transformation pipeline."""
import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.main import get_db
from app.models.database import ProcessingJob

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/")
async def list_jobs(db: Session = Depends(get_db), limit: int = 20):
    """List recent processing jobs."""
    return db.query(ProcessingJob).order_by(ProcessingJob.upload_time.desc()).limit(limit).all()


@router.post("/")
async def process_file(job_id: int, mode: str = "ocr", db: Session = Depends(get_db)):
    """Trigger OCR or RAG processing on a previously uploaded file."""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")

    job.status = "processing"
    db.commit()
    logger.info(f"Processing job_id={job_id} mode={mode}")

    try:
        if mode == "ocr":
            _run_ocr(job, db)
        elif mode == "rag":
            _run_rag(job, db)
        else:
            _run_transform(job, db)

        job.status = "done"
        job.error_message = None
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        logger.exception(f"Job {job_id} failed")
        db.commit()
        raise HTTPException(500, f"Processing failed: {e}")

    db.commit()
    return {"job_id": job_id, "mode": mode, "status": "done"}


def _run_ocr(job: ProcessingJob, db: Session):
    """Run OCR on the uploaded file bytes stored in raw_text as file_path."""
    import os
    from app.services.ocr_service import extract_text_from_file, extract_structured_data

    # raw_text is used as file_path in our upload implementation
    file_path = job.raw_text
    if not file_path or not os.path.exists(file_path):
        # Fallback: structured_data holds the raw file bytes path or it's already extracted
        # If job.raw_text is empty but structured_data has a path, use that
        if job.structured_data:
            try:
                stored = json.loads(job.structured_data)
                file_path = stored.get("file_path", "")
            except Exception:
                pass
        if not file_path or not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found for job {job.id}: {file_path}")

    with open(file_path, "rb") as f:
        file_bytes = f.read()

    filename = job.filename
    raw_text = extract_text_from_file(file_bytes, filename)
    structured = extract_structured_data(raw_text)

    job.raw_text = raw_text
    job.structured_data = json.dumps(structured, ensure_ascii=False)
    logger.info(f"OCR done for job {job.id}: confidence={structured.get('confidence', 0)}")


def _run_rag(job: ProcessingJob, db: Session):
    """Run RAG indexing on previously extracted text."""
    import os
    import json as json_mod
    from app.services.rag_service import add_documents

    file_path = job.raw_text
    if not file_path or not os.path.exists(file_path):
        if job.structured_data:
            try:
                stored = json_mod.loads(job.structured_data)
                file_path = stored.get("file_path", "")
            except Exception:
                pass
        if not file_path or not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found for job {job.id}: {file_path}")

    with open(file_path, "rb") as f:
        file_bytes = f.read()

    from app.services.ocr_service import extract_text_from_file
    filename = job.filename
    raw_text = extract_text_from_file(file_bytes, filename)

    collection_name = f"job_{job.id}"
    add_documents(
        collection_name=collection_name,
        texts=[raw_text],
        metadata=[{"filename": filename}],
        persist_dir="./chroma_data",
    )
    # Store collection name for later querying
    job.structured_data = json_mod.dumps({"collection": collection_name, "indexed": True}, ensure_ascii=False)
    logger.info(f"RAG indexing done for job {job.id}")


def _run_transform(job: ProcessingJob, db: Session):
    """Run data transformation (already done by OCR)."""
    # Transform step assumes OCR was already run
    if not job.structured_data:
        raise ValueError("Run OCR (mode=ocr) first before transform")
    logger.info(f"Transform done for job {job.id}")
