import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "elcp-fallback-secret-key")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "elcp-fallback-jwt-secret-key")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.getenv("JWT_ACCESS_TOKEN_HOURS", "12"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)

    raw_db_url = os.getenv("DATABASE_URL", "sqlite:///elcp_enterprise.db")
    if raw_db_url.startswith("sqlite:///") and not raw_db_url.startswith("sqlite:////"):
        db_name = raw_db_url.replace("sqlite:///", "", 1)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{BASE_DIR / db_name}"
    else:
        SQLALCHEMY_DATABASE_URI = raw_db_url

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if o.strip()
    ]

    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH_MB", "25")) * 1024 * 1024
    ALLOWED_EXTENSIONS = {
        "pdf", "png", "jpg", "jpeg", "gif", "svg", "csv", "xlsx", "xls",
        "doc", "docx", "txt", "json", "xml", "step", "stp", "dxf", "dwg", "zip"
    }

    STORAGE_ROOT = str((BASE_DIR / os.getenv("STORAGE_ROOT", "storage")).resolve())
    ATTACHMENTS_DIR = str(Path(STORAGE_ROOT) / "attachments")
    EXPORTS_DIR = str(Path(STORAGE_ROOT) / "exports")

    SOCKETIO_ASYNC_MODE = os.getenv("SOCKETIO_ASYNC_MODE", "threading")
    JSON_SORT_KEYS = False


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
