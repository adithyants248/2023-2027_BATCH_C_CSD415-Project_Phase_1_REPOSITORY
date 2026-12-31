import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env", override=False)

APP_ENV = os.getenv("SDAI_ENV", "development").strip().lower()
if APP_ENV not in {"development", "production"}:
    raise RuntimeError("SDAI_ENV must be either 'development' or 'production'")
raw_database_path = Path(os.getenv("SDAI_DATABASE_PATH", "data/sookshma_dharshini.db"))
DATABASE_PATH = raw_database_path if raw_database_path.is_absolute() else BASE_DIR / raw_database_path
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_MINUTES = int(os.getenv("SDAI_JWT_ACCESS_MINUTES", "60"))
if JWT_ACCESS_TOKEN_MINUTES < 1:
    raise RuntimeError("SDAI_JWT_ACCESS_MINUTES must be at least 1")
JWT_SECRET = os.getenv("SDAI_JWT_SECRET", "").strip()
if not JWT_SECRET:
    if APP_ENV == "production":
        raise RuntimeError("SDAI_JWT_SECRET must be set when SDAI_ENV=production")
    JWT_SECRET = secrets.token_urlsafe(48)
    logging.getLogger(__name__).warning(
        "SDAI_JWT_SECRET is unset; using a temporary development secret. Tokens will expire when the backend restarts."
    )
if len(JWT_SECRET) < 32:
    raise RuntimeError("SDAI_JWT_SECRET must contain at least 32 characters")

if APP_ENV == "development":
    BOOTSTRAP_USERNAME = os.getenv("SDAI_BOOTSTRAP_USERNAME", "admin").strip()
    BOOTSTRAP_PASSWORD = os.getenv("SDAI_BOOTSTRAP_PASSWORD", "demo123")
else:
    BOOTSTRAP_USERNAME = os.getenv("SDAI_BOOTSTRAP_USERNAME", "").strip()
    BOOTSTRAP_PASSWORD = os.getenv("SDAI_BOOTSTRAP_PASSWORD", "")
    if BOOTSTRAP_PASSWORD == "demo123":
        raise RuntimeError("Replace the development bootstrap password before starting in production")

BOOTSTRAP_NAME = os.getenv("SDAI_BOOTSTRAP_NAME", "Administrator").strip() or "Admin"
BOOTSTRAP_HOSPITAL = os.getenv("SDAI_BOOTSTRAP_HOSPITAL", "City Care Hospital").strip() or "City Care Hospital"

MAX_VIDEO_UPLOAD_BYTES = int(os.getenv("SDAI_MAX_VIDEO_UPLOAD_BYTES", str(100 * 1024 * 1024)))
VIDEO_SAMPLE_INTERVAL = int(os.getenv("SDAI_VIDEO_SAMPLE_INTERVAL", "30"))
VIDEO_MAX_EXTRACTED_FRAMES = int(os.getenv("SDAI_VIDEO_MAX_EXTRACTED_FRAMES", "8"))
MAX_CAMERA_FRAME_BYTES = int(os.getenv("SDAI_MAX_CAMERA_FRAME_BYTES", str(2 * 1024 * 1024)))
MAX_CAMERA_FRAME_DIMENSION = int(os.getenv("SDAI_MAX_CAMERA_FRAME_DIMENSION", "4096"))
VIDEO_UPLOAD_DIR = BASE_DIR / "data" / "videos"
VIDEO_PROCESSING_DIR = BASE_DIR / "data" / "processing"
if min(MAX_VIDEO_UPLOAD_BYTES, VIDEO_SAMPLE_INTERVAL, VIDEO_MAX_EXTRACTED_FRAMES, MAX_CAMERA_FRAME_BYTES, MAX_CAMERA_FRAME_DIMENSION) < 1:
    raise RuntimeError("Video and camera frame configuration values must be positive")
