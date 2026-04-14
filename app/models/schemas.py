"""Pydantic schemas for TMPL-5 — re-exports ProcessingJob from database.py."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

# Re-export so existing imports still work
from app.models.database import ProcessingJob  # noqa: F401


class UploadResponse(BaseModel):
    job_id: int
    filename: str
    status: str


class ProcessRequest(BaseModel):
    job_id: int
    mode: Optional[str] = "ocr"  # "ocr", "rag", "transform"


class ProcessResponse(BaseModel):
    job_id: int
    status: str
    message: Optional[str] = None


class ResultResponse(BaseModel):
    job_id: int
    filename: str
    status: str
    raw_text: Optional[str] = None
    structured_data: Optional[dict] = None
    upload_time: datetime


class ExportRequest(BaseModel):
    job_ids: list[int]
    format: str = "csv"  # "csv", "json", "excel"
