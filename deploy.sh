# TMPL-5 FastAPI Data Tools

## Stack
- FastAPI (Python 3.11+) + Uvicorn
- Streamlit (dashboard frontend)
- PostgreSQL (prod) / SQLite (dev)
- SQLAlchemy 2.x
- Docker + Railway/Render

## Quick Start

```bash
# Local dev
pip install -r requirements.txt
export DATABASE_URL="sqlite:///./tmpl5_dev.db"
mkdir -p uploads
uvicorn app.main:app --reload --port 8000

# Streamlit dashboard
streamlit run streamlit_app/app.py

# Docker
docker build -t tmpl5 .
docker run -p 8000:8000 -p 8501:8501 tmpl5
```

## Routes
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/upload` | Upload file → job_id |
| POST | `/process` | Trigger OCR/RAG/transform |
| GET | `/results/{job_id}` | Fetch structured results |
| GET | `/export/{job_id}` | Download CSV/JSON/Excel |
| GET | `/health` | Health check |

## Deployment
```bash
# Railway
railway init && railway up

# Render
render blueprint convert
```

## Directory Layout
```
TMPL-5_fastapi_data_tools/
├── app/
│   ├── main.py          # FastAPI entry
│   ├── config.py        # Settings
│   ├── api/             # Route modules
│   │   ├── upload.py
│   │   ├── process.py
│   │   ├── results.py
│   │   └── export.py
│   └── models/
│       └── schemas.py   # Pydantic models
├── services/            # Business logic stubs
│   ├── ocr_service.py
│   ├── rag_service.py
│   └── export_service.py
├── streamlit_app/       # Dashboard
│   └── app.py
├── deploy.sh           # Railway/Render
├── Dockerfile
├── requirements.txt
└── README.md
```
