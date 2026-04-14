"""Transform Celery tasks — async data export/transform."""
import logging
from app.tasks.celery_app import app, job_store

logger = logging.getLogger(__name__)


def _set_status(task_id: str, status: str, result=None, error=None):
    job_store[task_id] = {"status": status, "result": result, "error": error}


@app.task(bind=True, name="app.tasks.transform_tasks.export_job")
def export_job(self, job_id: int, format: str = "csv"):
    """Async export — transform job result to CSV/JSON/XLSX.

    Args:
        job_id: ProcessingJob DB id
        format: export format (csv, json, xlsx)
    """
    task_id = self.request.id
    _set_status(task_id, "processing")
    logger.info(f"Export task started: {task_id} job_id={job_id} format={format}")

    try:
        # Export logic lives in export_service; this task wraps it async
        from app.services.export_service import export_job_result
        file_path = export_job_result(job_id=job_id, format=format)
        result = {"job_id": job_id, "format": format, "file_path": file_path, "status": "exported"}
        _set_status(task_id, "done", result=result)
        return result

    except Exception as e:
        logger.exception(f"Export task failed: {task_id}")
        _set_status(task_id, "failed", error=str(e))
        raise
