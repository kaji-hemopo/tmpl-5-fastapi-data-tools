"""Streamlit Upload page — file upload UI."""
import streamlit as st

st.title("📤 Upload Documents")
st.markdown("Upload PDF or image files for OCR, RAG, or data extraction.")

uploaded_files = st.file_uploader(
    "Choose files",
    type=["pdf", "png", "jpg", "jpeg", "tiff"],
    accept_multiple_files=True,
)

if uploaded_files:
    st.success(f"{len(uploaded_files)} file(s) selected.")
    for f in uploaded_files:
        st.write(f"- **{f.name}** ({f.size / 1024:.1f} KB)")

    if st.button("🚀 Process Files"):
        st.info("Processing would start here — connects to /api/process endpoint.")
        # TODO: POST to /api/upload then trigger /api/process
