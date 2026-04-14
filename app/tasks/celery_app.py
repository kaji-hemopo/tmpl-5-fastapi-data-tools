"""Celery app — async task queue for TMPL-5.

Uses in-memory broker for dev (no Redis required).
Swap broker_url to 'redis://localhost:6379/0' for prod with Redis.
"""
from celery import Celery

broker_url = "memory://"
result_backend = "cache+memory://"

app = Celery(
    "tmpl5",
    broker=broker_url,
    backend=result_backend,
    include=[
        "app.tasks.ocr_tasks",
        "app.tasks.rag_tasks",
        "app.tasks.transform_tasks",
    ],
)

# Per-queue routing
app.conf.task_routes = {
    "app.tasks.ocr_tasks.*": {"queue": "ocr"},
    "app.tasks.rag_tasks.*": {"queue": "rag"},
    "app.tasks.transform_tasks.*": {"queue": "transform"},
}

# Hard timeout + task acknowledgement
app.conf.task_acks_late = True
app.conf.task_reject_on_worker_lost = True
app.conf.task_soft_time_limit = 300  # 5 min soft
app.conf.task_time_limit = 600       # 10 min hard

# Result expiry
app.conf.result_expires = 3600

# Serialize
app.conf.task_serializer = "json"
app.conf.result_serializer = "json"
app.conf.accept_content = ["json"]

# In-memory job status store (shared across tasks)
# task_id → {"status": "queued"|"processing"|"done"|"failed", "result": ..., "error": ...}
job_store: dict = {}
