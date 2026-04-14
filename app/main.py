"""TMPL-5 FastAPI Data Tools — Entry Point"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import upload, process, results, export, rag, auth, pdf, jobs
from app.config import settings
from app.models.database import Base

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── Database Setup ────────────────────────────────────────────────────────────
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Dependency that provides a DB session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup (use Alembic migrations for Postgres in prod)
    Base.metadata.create_all(bind=engine)
    logger.info(f"TMPL-5 starting up — DB: {settings.database_url}")
    yield
    logger.info("TMPL-5 shutting down")


app = FastAPI(
    title="TMPL-5 Data Tools API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(upload.router, prefix="/upload", tags=["upload"])
app.include_router(process.router, prefix="/process", tags=["process"])
app.include_router(results.router, prefix="/results", tags=["results"])
app.include_router(export.router, prefix="/export", tags=["export"])
app.include_router(rag.router, prefix="/rag", tags=["RAG"])
app.include_router(pdf.router, prefix="/pdf", tags=["pdf"])
app.include_router(jobs.router, prefix="/jobs", tags=["jobs"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "TMPL-5"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
