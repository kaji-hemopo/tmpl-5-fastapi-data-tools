"""Streamlit Export page — bulk download results as CSV, JSON, Excel, or ZIP."""
import io
import zipfile

import streamlit as st

st.set_page_config(page_title="Export", page_icon="📥")

st.title("📥 Bulk Export Results")
st.markdown(
    "Download results for one or many jobs. Select CSV, JSON, Excel, or bundle "
    "everything into a **ZIP archive**."
)

API_BASE = "http://localhost:8000"


def api_headers():
    token = st.session_state.get("token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def fetch_job_result(job_id: int, fmt: str = "json") -> tuple[dict | None, str]:
    """Fetch structured result for a job. Returns (data, error_msg)."""
    import requests as _req

    try:
        r = _req.get(
            f"{API_BASE}/results/{job_id}",
            headers=api_headers(),
            timeout=20,
        )
        if r.status_code == 404:
            return None, f"Job {job_id} not found"
        r.raise_for_status()
        return r.json(), ""
    except Exception as e:
        return None, str(e)


def format_result(data: dict, fmt: str) -> tuple[bytes, str]:
    """Convert job result dict to formatted bytes + suggested filename."""
    if fmt == "csv":
        import csv, io as _io
        output = _io.StringIO()
        structured = data.get("structured_data") or {}
        if isinstance(structured, dict):
            writer = csv.DictWriter(output, fieldnames=structured.keys())
            writer.writeheader()
            writer.writerow(structured)
        elif isinstance(structured, list) and structured:
            writer = csv.DictWriter(output, fieldnames=structured[0].keys())
            writer.writeheader()
            writer.writerows(structured)
        filename = f"job_{data['job_id']}_result.csv"
        return output.getvalue().encode("utf-8"), filename

    elif fmt == "json":
        import json as _json
        payload = {
            "job_id": data["job_id"],
            "filename": data.get("filename"),
            "status": data.get("status"),
            "raw_text": data.get("raw_text"),
            "structured_data": data.get("structured_data"),
            "upload_time": data.get("upload_time"),
        }
        filename = f"job_{data['job_id']}_result.json"
        return _json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8"), filename

    elif fmt == "xlsx":
        from openpyxl import Workbook
        from io import BytesIO

        wb = Workbook()
        ws = wb.active
        ws.title = "Results"

        structured = data.get("structured_data")
        if isinstance(structured, dict):
            ws.append(list(structured.keys()))
            ws.append([structured[k] for k in structured.keys()])
        elif isinstance(structured, list) and structured:
            ws.append(list(structured[0].keys()))
            for row in structured:
                ws.append([row.get(k, "") for k in structured[0].keys()])
        elif isinstance(structured, str):
            ws.append(["raw_text", "structured_data"])
            ws.append([structured, ""])

        buf = BytesIO()
        wb.save(buf)
        filename = f"job_{data['job_id']}_result.xlsx"
        return buf.getvalue(), filename

    # Fallback: raw JSON
    import json as _json2
    filename = f"job_{data['job_id']}_result.json"
    return _json2.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"), filename


# ── Config ──────────────────────────────────────────────────────────────────
st.subheader("⚙️ Export Configuration")

job_ids_raw = st.text_input(
    "Job IDs",
    value="1,2,3",
    help="Comma-separated job IDs, e.g. 1,2,3 or a single ID like 5",
)
fmt = st.selectbox("Format", ["zip", "csv", "json", "xlsx"], format_func=lambda x: x.upper())
as_zip = fmt == "zip"
if as_zip:
    st.caption("ZIP bundles every job as its own file inside one archive.")

# ── Parse IDs ────────────────────────────────────────────────────────────────
try:
    job_ids = [int(x.strip()) for x in job_ids_raw.split(",") if x.strip().isdigit() or (x.strip().lstrip("-").isdigit())]
    job_ids = [int(x) for x in (y.strip() for y in job_ids_raw.split(",")) if y.strip()]
except ValueError:
    job_ids = []

if not job_ids:
    st.warning("Enter at least one job ID.")
    st.stop()

st.write(f"**Jobs to export:** `{job_ids}`")

# ── Preview ─────────────────────────────────────────────────────────────────
if st.button("🔍 Preview"):
    with st.spinner("Fetching job metadata…"):
        results = []
        errors = []
        for jid in job_ids:
            data, err = fetch_job_result(jid)
            if data:
                results.append(data)
            else:
                errors.append(f"Job {jid}: {err}")

        if results:
            st.success(f"Found {len(results)} job(s).")
            for r in results:
                with st.expander(f"Job #{r['job_id']} — {r.get('filename','—')} ({r.get('status','?')})", expanded=False):
                    st.json(r)
        if errors:
            for e in errors:
                st.error(e)

# ── Download ─────────────────────────────────────────────────────────────────
if st.button("📥 Download", type="primary"):
    if as_zip:
        # Bulk: ZIP all jobs together
        with st.spinner(f"Packaging {len(job_ids)} job(s) into ZIP…"):
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                success_count = 0
                for jid in job_ids:
                    data, err = fetch_job_result(jid, fmt="json")
                    if not data:
                        st.warning(f"Skipping job {jid}: {err}")
                        continue
                    # Write each job as JSON
                    import json as _json
                    zf.writestr(
                        f"job_{jid}_result.json",
                        _json.dumps(data, indent=2, ensure_ascii=False),
                    )
                    success_count += 1

            zip_buffer.seek(0)
            st.success(f"ZIP created with {success_count} file(s).")
            st.download_button(
                "💾 Save ZIP",
                data=zip_buffer.read(),
                file=f"tmpl5_export_{len(job_ids)}jobs.zip",
                mime="application/zip",
            )
    else:
        # Single-job or multi-job (multi → multi-file download via st.download_button per job)
        if len(job_ids) == 1:
            # Single job — direct download
            with st.spinner(f"Fetching job {job_ids[0]}…"):
                data, err = fetch_job_result(job_ids[0])
                if err:
                    st.error(err)
                    st.stop()
                file_bytes, filename = format_result(data, fmt)
                st.success(f"Ready: {filename}")
                st.download_button(
                    "💾 Save file",
                    data=file_bytes,
                    file=filename,
                    mime="application/octet-stream",
                )
        else:
            # Multi-job, individual files — show all download buttons
            st.info(f"Downloading {len(job_ids)} jobs individually…")
            for jid in job_ids:
                data, err = fetch_job_result(jid)
                if err:
                    st.error(f"Job {jid}: {err}")
                    continue
                file_bytes, filename = format_result(data, fmt)
                st.download_button(
                    f"💾 {filename}",
                    data=file_bytes,
                    file=filename,
                    mime="application/octet-stream",
                )
