"""App configuration."""
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "TMPL-5 Data Tools"
    debug: bool = True
    database_url: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./tmpl5_dev.db",
    )
    upload_dir: str = os.getenv("UPLOAD_DIR", "./uploads")
    max_file_size_mb: int = 50
    allowed_extensions: list[str] = ["pdf", "csv", "xlsx", "xls", "png", "jpg", "jpeg"]
    redis_url: str = "redis://localhost:6379/0"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
os.makedirs(settings.upload_dir, exist_ok=True)
