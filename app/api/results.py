"""Results route — fetch structured output after processing."""
import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.main import get_db
from app.models.database import ProcessingJob

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/{job_id}")
async def get_results(job_id: int, db: Session = Depends(get_db)):
    """Fetch results for a given job_id."""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")

    structured = None
    if job.structured_data:
        try:
            structured = json.loads(job.structured_data)
        except Exception:
            structured = job.structured_data

    return {
        "job_id": job.id,
        "filename": job.filename,
        "status": job.status,
        "raw_text": job.raw_text,
        "structured_data": structured,
        "upload_time": job.upload_time.isoformat() if job.upload_time else None,
    }
