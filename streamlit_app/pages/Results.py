"""Streamlit Results page — view extraction results."""
import requests
import streamlit as st

st.title("📋 Extraction Results")

job_id = st.number_input("Job ID", min_value=1, step=1)

if st.button("🔍 Load Results"):
    try:
        # TODO: replace with actual API URL
        resp = requests.get(f"http://localhost:8000/api/results/{job_id}")
        if resp.status_code == 200:
            data = resp.json()
            st.json(data)
        else:
            st.error(f"Error: {resp.status_code}")
    except Exception as e:
        st.error(f"Could not connect to API: {e}")
