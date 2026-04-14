"""Upload route — accepts files, creates processing job in DB."""
import os
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.config import settings
from app.main import get_db
from app.models.database import ProcessingJob

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/")
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Accept file upload, store locally, create DB job, return job_id."""
    ext = file.filename.split(".")[-1].lower()
    if ext not in settings.allowed_extensions:
        raise HTTPException(400, f"Extension .{ext} not allowed")

    content = await file.read()
    if len(content) > settings.max_file_size_mb * 1024 * 1024:
        raise HTTPException(413, "File too large")

    # Persist file
    job_id = db.query(ProcessingJob).count() + 1
    dest = os.path.join(settings.upload_dir, f"{job_id}_{file.filename}")
    with open(dest, "wb") as f:
        f.write(content)

    # Create DB record
    job = ProcessingJob(
        id=job_id,
        filename=file.filename,
        status="pending",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    logger.info(f"Uploaded {file.filename} → job_id={job.id}")
    return {"job_id": job.id, "filename": file.filename, "status": "pending"}
