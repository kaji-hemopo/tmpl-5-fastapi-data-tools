"""PDF route — stream original uploaded file or generate output PDF."""
import io
import json
import logging
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.main import get_db
from app.models.database import ProcessingJob

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pdf", tags=["pdf"])


def _build_report_pdf(job: ProcessingJob) -> bytes:
    """Render a ProcessingJob into a plain-text PDF using reportlab."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm)
    style = ParagraphStyle("body", fontSize=10, leading=14)
    story = []

    story.append(Paragraph(f"<b>Job #{job.id}</b> — Extraction Report", style))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph(f"<b>Filename:</b> {job.filename or '—'}", style))
    story.append(Paragraph(f"<b>Status:</b> {job.status}", style))
    story.append(Paragraph(f"<b>Upload Time:</b> {job.upload_time.isoformat() if job.upload_time else '—'}", style))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("<b>Raw Text:</b>", style))
    raw = job.raw_text or "(no raw text)"
    story.append(Paragraph(raw[:8000].replace("\n", "<br/>"), style))
    story.append(Spacer(1, 0.5 * cm))

    structured = job.structured_data
    if structured:
        try:
            structured = json.loads(structured)
        except Exception:
            pass
        story.append(Paragraph("<b>Structured Data:</b>", style))
        story.append(Paragraph(
            json.dumps(structured, indent=2, ensure_ascii=False)[:4000].replace("\n", "<br/>"),
            style,
        ))

    doc.build(story)
    buf.seek(0)
    return buf.read()


@router.get("/{job_id}")
async def stream_pdf(
    job_id: int,
    original: bool = Query(False, description="If true, stream the original uploaded file"),
    db: Session = Depends(get_db),
):
    """
    Stream the PDF for a given job.
    - original=false (default): generate a report PDF from OCR/RAG results
    - original=true: stream the raw uploaded file if it exists on disk
    """
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")

    if original:
        # Try to stream the raw uploaded file
        upload_dir = Path("/app/uploads")
        candidates = [
            upload_dir / f"{job_id}_{job.filename}",
            upload_dir / job.filename,
            upload_dir / str(job_id),
        ]
        for path in candidates:
            if path.exists() and path.is_file():
                def file_iter():
                    with open(path, "rb") as f:
                        for chunk in iter(lambda: f.read(65536), b""):
                            yield chunk
                ext = path.suffix.lower()
                media = {
                    ".pdf": "application/pdf",
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                }.get(ext, "application/octet-stream")
                return StreamingResponse(
                    file_iter(),
                    media_type=media,
                    headers={"Content-Disposition": f"inline; filename={path.name}"},
                )

        raise HTTPException(404, f"Original file for job {job_id} not found on disk")

    # Generate report PDF from job data
    if job.status != "done":
        raise HTTPException(400, f"Job {job_id} status is '{job.status}'. PDF available only when done.")

    try:
        pdf_bytes = _build_report_pdf(job)
    except Exception as e:
        logger.error(f"PDF generation failed for job {job_id}: {e}")
        raise HTTPException(500, f"PDF generation failed: {e}")

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=job_{job_id}_report.pdf"},
    )
