# TMPL-5: FastAPI Data Tools Boilerplate

## Stack
- FastAPI (Python 3.11+)
- Streamlit (frontend dashboard)
- PostgreSQL (prod) / SQLite (dev)
- SQLAlchemy 2.x + Alembic
- Docker + Railway/Render deploy

## Architecture
```
app/
├── api/           # FastAPI route modules
│   ├── upload.py
│   ├── process.py
│   ├── results.py
│   └── export.py
├── models/        # SQLAlchemy models
│   └── schemas.py
├── services/     # Business logic
│   ├── ocr_service.py
│   ├── rag_service.py
│   └── export_service.py
├── main.py       # FastAPI app entry
└── config.py     # Settings
streamlit_app/    # Dashboard frontend
├── app.py
└── pages/
    ├── 1_Upload.py
    ├── 2_Results.py
    └── 3_Export.py
deploy.sh         # Railway/Render deployment
Dockerfile
requirements.txt
README.md
```

## Routes
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/upload` | Upload file → store → return job_id |
| POST | `/process` | Trigger processing (OCR/RAG/transform) |
| GET | `/results/{job_id}` | Fetch structured results |
| GET | `/export/{job_id}` | Download CSV/JSON/Excel |
| GET | `/health` | Health check |

## Use Cases
- OCR pipeline (paper slips → structured data)
- RAG internal search (PDF docs → vector DB → Q&A)
- Data dashboard (CSV upload →可视化)
- Admin panel (CRUD for business data)

## Triggers
Streamlit, FastAPI, ダッシュボード, データ可視化, RAG, 社内検索AI, OCR, 業務ツール

## Deploy
```bash
# Railway
railway init
railway up

# Render
render blueprint convert

# Local dev
docker-compose up -d
```
