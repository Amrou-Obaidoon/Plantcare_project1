"""Application configuration for the AI-Based PlantCare Diagnosis System.

Values can be overridden with environment variables so the same code base runs
on Windows 10/11 and Ubuntu 20.04 LTS (NFR: Portability).
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
UPLOAD_DIR = INSTANCE_DIR / "uploads"
PREPROCESSED_DIR = INSTANCE_DIR / "preprocessed"
REPORT_DIR = INSTANCE_DIR / "reports"
MODEL_DIR = BASE_DIR / "models"
DATABASE_PATH = INSTANCE_DIR / "plantcare.sqlite3"

# Image handling (FR1, FR2, UC01, UC02)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "bmp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "BMP"}
MAX_CONTENT_LENGTH = 200 * 1024 * 1024  # 200 MB per request (batch uploads)
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB per individual image
MAX_BATCH_FILES = 100  # NFR: Scalability - 100 images at a time
IMAGE_SIZE = (224, 224)

# Classification (UC03)
MODEL_PATH = Path(os.environ.get("PLANTCARE_MODEL", MODEL_DIR / "plantcare_efficientnetb0.keras"))
CLASS_INDEX_PATH = Path(os.environ.get("PLANTCARE_CLASS_INDEX", MODEL_DIR / "class_indices.json"))
METRICS_PATH = Path(os.environ.get("PLANTCARE_METRICS", MODEL_DIR / "metrics.json"))
CONFIDENCE_THRESHOLD = float(os.environ.get("PLANTCARE_CONFIDENCE_THRESHOLD", "0.60"))

# Security / retention (NFR: Security - images are not stored long term)
SECRET_KEY = os.environ.get("PLANTCARE_SECRET_KEY", "dev-only-change-me-plantcare-449")
UPLOAD_RETENTION_HOURS = int(os.environ.get("PLANTCARE_RETENTION_HOURS", "24"))

# Administrator bootstrap account (UC07, UC08)
ADMIN_USERNAME = os.environ.get("PLANTCARE_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("PLANTCARE_ADMIN_PASSWORD", "PlantCare@2026")

# Performance target used for reporting (NFR: Performance)
PERFORMANCE_TARGET_SECONDS = 3.0

for _directory in (INSTANCE_DIR, UPLOAD_DIR, PREPROCESSED_DIR, REPORT_DIR):
    _directory.mkdir(parents=True, exist_ok=True)


class Config:
    SECRET_KEY = SECRET_KEY
    MAX_CONTENT_LENGTH = MAX_CONTENT_LENGTH
    DATABASE = str(DATABASE_PATH)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    TEMPLATES_AUTO_RELOAD = True
