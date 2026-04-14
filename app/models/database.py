"""SQLAlchemy database models and base."""
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class ProcessingJob(Base):
    """SQLAlchemy model for document processing jobs."""
    __tablename__ = "processing_jobs"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    upload_time = Column(DateTime, default=datetime.utcnow)
    status = Column(Enum("pending", "processing", "done", "failed"), default="pending")
    raw_text = Column(Text, nullable=True)
    structured_data = Column(Text, nullable=True)  # JSON string
    error_message = Column(Text, nullable=True)
