"""Streamlit PDF Viewer — stream and display processed PDF results inline."""
import streamlit as st

st.set_page_config(page_title="PDF Viewer", page_icon="📄")

st.title("📄 PDF Viewer")
st.markdown(
    "Stream a processed PDF from any job and view it inline — no download required. "
    "Supports original uploads and OCR/RAG-generated output."
)

API_BASE = "http://localhost:8000"


def api_headers():
    token = st.session_state.get("token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def poll_job_done(job_id: int, max_wait: int = 90) -> dict | None:
    """Poll until job is done, returning job record or None on failure."""
    import time
    import requests as _req

    for _ in range(max_wait // 3):
        time.sleep(3)
        try:
            r = _req.get(f"{API_BASE}/results/{job_id}", headers=api_headers(), timeout=15)
            if r.status_code == 200:
                data = r.json()
                if data.get("status") in ("done", "failed"):
                    return data
        except Exception:
            pass
    return None


job_id = st.number_input("Job ID", min_value=1, step=1, value=1, help="ID of the job whose PDF you want to view.")

col_view, col_check = st.columns(2)
with col_view:
    view_original = st.checkbox("Show original file", value=False)
with col_check:
    auto_poll = st.checkbox("Auto-poll until done", value=True)

if st.button("📺 Load PDF", type="primary"):
    job = None

    # First check job status
    try:
        r = st.session_state.get("token") and __import__("requests").get(
            f"{API_BASE}/results/{job_id}", headers=api_headers(), timeout=10
        )
        if r and r.status_code == 200:
            job = r.json()
    except Exception as e:
        st.error(f"Could not reach API: {e}")
        st.stop()

    if not job:
        st.error(f"Job {job_id} not found.")
        st.stop()

    status = job.get("status", "unknown")
    if status == "processing" and auto_poll:
        with st.spinner(f"Job {job_id} still processing — polling..."):
            job = poll_job_done(job_id)
        if not job:
            st.error("Job timed out. Check back later.")
            st.stop()

    final_status = job.get("status", "unknown") if job else "unknown"
    if final_status == "failed":
        st.error(f"Job {job_id} failed. No PDF available.")
        st.stop()
    elif final_status != "done":
        st.warning(f"Job status: {final_status}. Wait for 'done' before viewing PDF.")
        st.stop()

    st.success(f"Job {job_id} is done. Fetching PDF…")

    # Stream PDF from API — two modes:
    # 1. original=true → stream the raw uploaded file
    # 2. default → stream generated output PDF
    params = {"job_id": job_id}
    if view_original:
        params["original"] = "true"

    try:
        import requests as _req2
        with _req2.get(
            f"{API_BASE}/pdf/{job_id}",
            headers=api_headers(),
            params=params,
            stream=True,
            timeout=60,
        ) as resp:
            if resp.status_code == 404:
                st.info(
                    f"No PDF available for job {job_id}. "
                    "This job may not have a PDF output yet — "
                    "try a completed OCR or RAG job."
                )
                st.stop()
            elif resp.status_code != 200:
                st.error(f"API returned {resp.status_code}")
                st.stop()

            # Stream chunks and assemble
            st.info("Streaming PDF…")
            chunks = []
            for chunk in resp.iter_content(chunk_size=65536):
                chunks.append(chunk)
            pdf_bytes = b"".join(chunks)

        if not pdf_bytes:
            st.warning("PDF is empty.")
            st.stop()

        st.balloons()
        st.divider()
        st.subheader(f"📄 Job #{job_id} — PDF Output")
        st.caption(f"{len(pdf_bytes):,} bytes · streamed")
        with st.container():
            st.pdf(pdf_bytes)

        # Download button as fallback
        st.divider()
        st.download_button(
            "💾 Download PDF",
            data=pdf_bytes,
            file=f"job_{job_id}_output.pdf",
            mime="application/pdf",
        )

    except Exception as e:
        st.error(f"Failed to load PDF: {e}")

# ── Job status quick glance ──────────────────────────────────────────────────
st.divider()
st.subheader("📋 Job Status")
try:
    import requests as _req3
    r = _req3.get(f"{API_BASE}/results/{job_id}", headers=api_headers(), timeout=10)
    if r.status_code == 200:
        j = r.json()
        c1, c2 = st.columns(2)
        with c1:
            st.metric("Job ID", j.get("job_id", job_id))
            st.metric("Filename", j.get("filename", "—"))
            st.metric("Status", j.get("status", "—"))
        with c2:
            st.metric("Upload Time", (j.get("upload_time") or "—")[:16])
            has_text = bool(j.get("raw_text"))
            st.metric("Has Text", "✅" if has_text else "❌")
            has_data = bool(j.get("structured_data"))
            st.metric("Has Structured Data", "✅" if has_data else "❌")
    else:
        st.info(f"Job {job_id} not found (HTTP {r.status_code})")
except Exception as e:
    st.caption(f"Could not fetch status: {e}")
