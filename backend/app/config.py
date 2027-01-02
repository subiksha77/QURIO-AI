import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

APP_ENV = os.getenv("APP_ENV", "development").lower()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./qurio.db")
SECRET_KEY = os.getenv("SECRET_KEY", "")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5500").rstrip("/")
FRONTEND_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        f"{FRONTEND_ORIGIN},http://127.0.0.1:5500,http://localhost:4173,http://127.0.0.1:4173",
    ).split(",")
    if origin.strip()
]
SESSION_IDLE_TIMEOUT_MINUTES = int(os.getenv("SESSION_IDLE_TIMEOUT_MINUTES", "60"))
SESSION_MAX_AGE_HOURS = int(os.getenv("SESSION_MAX_AGE_HOURS", "12"))
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", str(APP_ENV == "production")).lower() in {"1", "true", "yes"}
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
OCR_LANGUAGES = os.getenv("OCR_LANGUAGES", "eng+tam+hin")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
DOCUMENT_STORAGE_BACKEND = os.getenv("DOCUMENT_STORAGE_BACKEND", "local").lower()
S3_BUCKET = os.getenv("S3_BUCKET", "")
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BACKEND_DIR / "uploads"))).resolve()
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "")
EMAIL_API_KEY = os.getenv("EMAIL_API_KEY", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "")
RESET_PASSWORD_URL = os.getenv("RESET_PASSWORD_URL", "http://localhost:5500/reset-password.html")
SESSION_COOKIE_NAME = "qurio_session"

if APP_ENV == "production" and (not SECRET_KEY or SECRET_KEY == "replace-with-a-random-secret"):
    raise RuntimeError("SECRET_KEY must be configured with a strong random value in production.")

if SESSION_IDLE_TIMEOUT_MINUTES < 1 or SESSION_MAX_AGE_HOURS < 1:
    raise RuntimeError("Session expiration settings must be positive.")

if MAX_UPLOAD_SIZE_MB < 1:
    raise RuntimeError("MAX_UPLOAD_SIZE_MB must be positive.")

if DOCUMENT_STORAGE_BACKEND not in {"local", "s3"}:
    raise RuntimeError("DOCUMENT_STORAGE_BACKEND must be 'local' or 's3'.")
