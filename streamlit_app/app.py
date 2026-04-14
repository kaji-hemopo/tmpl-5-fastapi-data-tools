"""TMPL-5 Streamlit Dashboard — full RAG + OCR + processing UI."""
import streamlit as st
import requests
import json
import time
from datetime import datetime

API_BASE = "http://localhost:8000"

# ── Auth state ──────────────────────────────────────────────────────────────────────
if "token" not in st.session_state:
    st.session_state["token"] = None
if "username" not in st.session_state:
    st.session_state["username"] = None


def require_auth():
    """Redirect to login if not authenticated."""
    if not st.session_state.get("token"):
        st.warning("🔒 Sign in to access this page.")
        st.stop()

st.set_page_config(page_title="TMPL-5 Data Tools", page_icon="📊", layout="wide")
st.title("📊 TMPL-5: FastAPI Data Tools Dashboard")

# ── Login block ────────────────────────────────────────────────────────────────────
if st.session_state.get("token") is None:
    st.subheader("🔐 Sign In")
    username = st.text_input("Username", value="admin", disabled=True)
    password = st.text_input("Password", type="password", value="tmpl5-demo-2026", disabled=True)
    if st.button("Sign In", type="primary"):
        try:
            r = requests.post(
                f"{API_BASE}/auth/login",
                json={"username": username, "password": password},
                timeout=10,
            )
            r.raise_for_status()
            st.session_state["token"] = r.json()["access_token"]
            st.session_state["username"] = username
            st.success("Signed in!")
            st.rerun()
        except Exception as e:
            st.error(f"Login failed: {e}")
    st.stop()

def api_headers():
    """Return headers with Bearer token for authenticated API calls."""
    token = st.session_state.get("token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}

# ── Sidebar navigation ─────────────────────────────────────────────────────────
page = st.sidebar.radio("Navigate", ["📤 Upload & Process", "📋 Job List", "🔍 RAG Query", "📤 Export"], index=0)


# ── Upload & Process ──────────────────────────────────────────────────────────
if page == "📤 Upload & Process":
    st.header("Upload a File")
    uploaded = st.file_uploader(
        "Choose PDF, CSV, or image file",
        type=["pdf", "csv", "xlsx", "xls", "png", "jpg", "jpeg"],
    )
    mode = st.selectbox("Processing mode", ["ocr", "rag", "transform"])

    if uploaded:
        st.info(f"Ready: **{uploaded.name}** ({uploaded.size:,} bytes)")
        if st.button("🚀 Upload & Process", type="primary"):
            with st.spinner("Uploading..."):
                files = {"file": (uploaded.name, uploaded.getvalue())}
                try:
                    r = requests.post(f"{API_BASE}/upload/", files=files, headers=api_headers(), timeout=60)
                    r.raise_for_status()
                    job_data = r.json()
                    job_id = job_data["job_id"]
                    st.success(f"Uploaded! Job ID: {job_id}")
                except Exception as e:
                    st.error(f"Upload failed: {e}")
                    job_id = None

            if job_id:
                with st.spinner(f"Processing ({mode})..."):
                    try:
                        r2 = requests.post(f"{API_BASE}/process/", params={"job_id": job_id, "mode": mode}, headers=api_headers(), timeout=120)
                        r2.raise_for_status()
                        st.success(f"✅ Done! Status: {r2.json()['status']}")
                    except Exception as e:
                        st.error(f"Processing failed: {e}")

# ── Job List ──────────────────────────────────────────────────────────────────
elif page == "📋 Job List":
    st.header("Recent Jobs")
    try:
        r = requests.get(f"{API_BASE}/process/", params={"limit": 20}, headers=api_headers(), timeout=10)
        jobs = r.json()
    except Exception as e:
        st.error(f"Could not reach API: {e}")
        jobs = []

    if jobs:
        for job in jobs:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.caption(f"Job #{job['id']}")
                st.write(job.get("filename", "—"))
            with col2:
                status = job.get("status", "—")
                color = {"done": "🟢", "failed": "🔴", "processing": "🟡", "pending": "⚪"}.get(status, "⚪")
                st.write(f"{color} {status}")
            with col3:
                t = job.get("upload_time", "")
                if t:
                    st.write(t[:16])
            with col4:
                if job.get("status") == "done":
                    rid = job["id"]
                    if st.button("View", key=f"view_{rid}"):
                        st.session_state["view_job_id"] = rid
                        st.experimental_rerun()
    else:
        st.info("No jobs found. Upload a file first.")

    if "view_job_id" in st.session_state:
        jid = st.session_state["view_job_id"]
        st.divider()
        st.subheader(f"Job #{jid} Results")
        try:
            r = requests.get(f"{API_BASE}/results/{jid}", headers=api_headers(), timeout=10)
            res = r.json()
            st.json(res)
        except Exception as e:
            st.error(f"Failed to load results: {e}")


# ── RAG Query ─────────────────────────────────────────────────────────────────
elif page == "🔍 RAG Query":
    st.header("Query RAG Knowledge Base")
    collection = st.text_input("Collection name", value="default").strip()
    query = st.text_area("Your question (自然言語)", height=100)
    top_k = st.slider("Results to retrieve", 1, 20, 5)

    if st.button("🔎 Query", type="primary") and query and collection:
        with st.spinner("Querying vector store..."):
            try:
                payload = {"collection_name": collection, "query_text": query, "top_k": top_k}
                r = requests.post(f"{API_BASE}/rag/query", json=payload, headers=api_headers(), timeout=60)
                r.raise_for_status()
                result = r.json()
                st.success(f"Retrieved {result['sources_count']} chunks")
                st.divider()
                st.markdown("**Retrieved Context:**")
                st.code(result["context"], language=None)
            except Exception as e:
                st.error(f"RAG query failed: {e}")


# ── Export ────────────────────────────────────────────────────────────────────
elif page == "📤 Export":
    st.header("Export Job Results")
    job_id = st.number_input("Job ID", min_value=1, step=1, value=1)
    fmt = st.selectbox("Format", ["csv", "json", "xlsx"])

    if st.button("📥 Download", type="primary"):
        try:
            r = requests.get(f"{API_BASE}/export/{int(job_id)}", params={"format": fmt}, headers=api_headers(), timeout=30)
            r.raise_for_status()
            ext = fmt
            mime = r.headers.get("Content-Type", "application/octet-stream")
            st.success("Download ready!")
            st.download_button(
                "💾 Save file",
                data=r.content,
                file=f"job_{job_id}.{ext}",
                mime=mime,
            )
        except Exception as e:
            st.error(f"Export failed: {e}")

st.divider()
st.caption(f"TMPL-5 Dashboard · {datetime.now().strftime('%Y-%m-%d %H:%M')}")
