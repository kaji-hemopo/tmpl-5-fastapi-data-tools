"""Streamlit Process page — async OCR/RAG via Celery task queue.

Submits to POST /jobs/async, polls GET /jobs/tasks/{task_id},
shows st.progress() bar with exponential-backoff polling.
"""
import time
import httpx
import streamlit as st

st.set_page_config(page_title="Process (Async)", page_icon="⚙️")

API_BASE = "http://api:8000"


def _get(path: str, params: dict = None, headers: dict = None):
    try:
        r = httpx.get(f"{API_BASE}{path}", params=params or {}, headers=headers or {}, timeout=30)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


def _post(path: str, json: dict = None, headers: dict = None):
    try:
        r = httpx.post(f"{API_BASE}{path}", json=json or {}, headers=headers or {}, timeout=30)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


def poll_task(task_id: str, max_wait: int = 300) -> dict:
    """Poll /jobs/tasks/{task_id} with exponential backoff, update st.progress."""
    status_labels = {
        "queued": "Queued...",
        "processing": "Processing...",
        "done": "Done!",
        "failed": "Failed",
        "unknown": "Checking...",
    }
    poll_interval = 1.0   # start at 1s
    max_interval = 8.0  # cap at 8s
    elapsed = 0

    progress_bar = st.progress(0, text=status_labels.get("queued", "Starting..."))
    status_placeholder = st.empty()

    for step in range(max_wait):
        time.sleep(poll_interval)
        elapsed += poll_interval

        result = _get(f"/jobs/tasks/{task_id}")
        if "error" in result and "422" not in str(result.get("error", "")):
            # 422 means task not registered yet (normal for async)
            pass

        status = result.get("status", "unknown")
        pct = min(int(elapsed / max_wait * 100), 99)
        progress_bar.progress(pct, text=status_labels.get(status, f"Status: {status}"))
        status_placeholder.caption(f"⏱ {elapsed:.0f}s elapsed — {status}")

        if status in ("done", "failed"):
            progress_bar.progress(100, text=status_labels.get(status, status))
            return result

        # Exponential backoff
        poll_interval = min(poll_interval * 1.4, max_interval)

    return {"error": "Timeout waiting for job completion", "status": "timeout"}


# ── Page layout ──────────────────────────────────────────────────────────────
st.title("⚙️ Process Documents (Async)")
st.markdown("Submit files to the Celery task queue — results update live via polling.")

# ── Job selector ────────────────────────────────────────────────────────────
st.subheader("📋 Select Job to Process")
jobs_resp = _get("/process/")
if isinstance(jobs_resp, dict) and "error" in jobs_resp:
    st.warning(f"API unreachable: {jobs_resp['error']}. Is the server running?")
    st.stop()

jobs = jobs_resp if isinstance(jobs_resp, list) else []
if not jobs:
    st.info("No jobs found. Upload files first on the **Upload** page.")
    st.stop()

import pandas as pd
df = pd.DataFrame(jobs)
st.dataframe(df[["id", "filename", "status", "upload_time"]], use_container_width=True)

# ── Processing controls ──────────────────────────────────────────────────────
st.divider()
job_id = st.number_input("Job ID to process", min_value=1, step=1, value=jobs[-1]["id"] if jobs else 1)
mode = st.selectbox("Processing mode", ["ocr", "rag", "transform"], index=0)

col_start, col_clear = st.columns(2)
with col_start:
    start_pressed = st.button("🚀 Start Async Processing", type="primary", use_container_width=True)
with col_clear:
    st.button("🗑 Clear", use_container_width=True)

if start_pressed:
    # 1. Submit job
    submit_resp = _post("/jobs/async", json={"job_id": int(job_id), "mode": mode})
    if "error" in submit_resp:
        st.error(f"Failed to submit: {submit_resp['error']}")
        st.stop()

    task_id = submit_resp["task_id"]
    st.success(f"✅ Job submitted! Task ID: `{task_id}`")
    st.info(f"Mode: **{mode}** | Job ID: **{job_id}** — polling for result...")

    # 2. Poll with progress bar
    result = poll_task(task_id)

    # 3. Show result
    st.divider()
    if result.get("status") == "done":
        st.success("🎉 Processing complete!")
        result_data = result.get("result", {})
        st.json(result_data)

        # Download button if file_path in result
        if "file_path" in result_data:
            st.info(f"Exported file: `{result_data['file_path']}`")

    elif result.get("status") == "failed":
        st.error(f"❌ Processing failed: {result.get('error', 'Unknown error')}")
        if st.button("🔄 Retry"):
            st.rerun()
    else:
        st.warning(f"⚠️ {result.get('error', 'Unknown state')}")

st.divider()
st.caption("Async processing · Celery task queue · Exponential backoff polling")
