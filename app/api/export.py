"""Export route — download results as CSV/JSON/Excel."""
import io
import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.main import get_db
from app.models.database import ProcessingJob
from app.services.export_service import export_to_csv, export_to_json, export_to_excel

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/{job_id}")
async def export_results(
    job_id: int,
    format: str = "csv",
    db: Session = Depends(get_db),
):
    """Export job results as CSV, JSON, or Excel."""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")

    structured = None
    if job.structured_data:
        try:
            structured = json.loads(job.structured_data)
        except Exception:
            structured = {"raw": job.structured_data}

    if format == "json":
        data = [structured or {"job_id": job.id, "filename": job.filename}]
        content = export_to_json(data)
        return StreamingResponse(
            io.BytesIO(content),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=job_{job_id}.json"},
        )

    if format == "csv":
        data = [{"job_id": job.id, "filename": job.filename, "status": job.status, "raw_text": job.raw_text or ""}]
        content = export_to_csv(data)
        return StreamingResponse(
            io.BytesIO(content),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=job_{job_id}.csv"},
        )

    if format == "excel":
        data = [{"job_id": job.id, "filename": job.filename, "status": job.status, "raw_text": job.raw_text or ""}]
        content = export_to_excel(data)
        if not content:
            raise HTTPException(500, "No data to export")
        return StreamingResponse(
            io.BytesIO(content),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=job_{job_id}.xlsx"},
        )

    raise HTTPException(400, f"Unsupported format: {format}")
