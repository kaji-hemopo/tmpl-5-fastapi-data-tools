"""Export service — CSV, JSON, Excel output for structured results."""
import csv
import io
import json
from typing import Any


def export_to_csv(data: list[dict[str, Any]]) -> bytes:
    """Convert list of dicts to CSV bytes."""
    output = io.StringIO()
    if not data:
        return b""
    writer = csv.DictWriter(output, fieldnames=data[0].keys())
    writer.writeheader()
    for row in data:
        writer.writerow(row)
    return output.getvalue().encode("utf-8")


def export_to_json(data: list[dict[str, Any]], indent: int = 2) -> bytes:
    """Convert list of dicts to JSON bytes."""
    return json.dumps(data, indent=indent, ensure_ascii=False).encode("utf-8")


def export_to_excel(data: list[dict[str, Any]]) -> bytes:
    """Convert list of dicts to Excel (.xlsx) bytes using openpyxl."""
    from io import BytesIO

    from openpyxl import Workbook

    if not data:
        return b""

    wb = Workbook()
    ws = wb.active
    ws.title = "Results"

    # Header row
    headers = list(data[0].keys())
    ws.append(headers)

    # Data rows
    for row in data:
        ws.append([row.get(h, "") for h in headers])

    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def export_job_result(job_id: int, format: str = "csv", db=None) -> str:
    """Export processing job result to file.

    Args:
        job_id: ProcessingJob DB id
        format: csv | json | xlsx
        db: optional SQLAlchemy session (creates one if not provided)

    Returns:
        file path of exported file
    """
    from pathlib import Path

    if db is None:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        engine = create_engine("sqlite:///./tmpl5.db")
        Session = sessionmaker(bind=engine)
        db = Session()

    from app.models.database import ProcessingJob
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    db.close()

    if not job:
        raise ValueError(f"Job {job_id} not found")

    # Build results list from job data
    results = []
    if job.structured_data:
        try:
            import json
            data = json.loads(job.structured_data)
            if isinstance(data, list):
                results = data
            elif isinstance(data, dict):
                results = [data]
        except Exception:
            pass

    # Fall back to fields if no structured_data
    if not results and job.raw_text:
        from app.services.ocr_service import extract_structured_data
        parsed = extract_structured_data(job.raw_text)
        results = [parsed.get("fields", {})]

    out_dir = Path("./exports")
    out_dir.mkdir(exist_ok=True)

    if format == "csv":
        out_bytes = export_to_csv(results)
        out_path = out_dir / f"job_{job_id}_export.csv"
    elif format == "json":
        out_bytes = export_to_json(results)
        out_path = out_dir / f"job_{job_id}_export.json"
    elif format == "xlsx":
        out_bytes = export_to_excel(results)
        out_path = out_dir / f"job_{job_id}_export.xlsx"
    else:
        raise ValueError(f"Unknown format: {format}")

    with open(out_path, "wb") as f:
        f.write(out_bytes)

    return str(out_path)
