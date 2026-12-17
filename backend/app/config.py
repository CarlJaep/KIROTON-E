"""Backend settings. Names follow the common spec (.env.example on main)."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


def _load_env_file(path: Path) -> None:
    """Minimal .env loader (no extra dependency). Existing env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


_load_env_file(ROOT_DIR / ".env")
_load_env_file(BACKEND_DIR / ".env")


def _path(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else ROOT_DIR / p


def _mode(name: str, default="mock") -> str:
    v = os.getenv(name, default).strip().lower()
    return v if v in ("mock", "real") else default


MODE = {
    "body": _mode("FITMIRROR_BODY", "real"),
    "garment": _mode("FITMIRROR_GARMENT", "real"),
    "recommend": _mode("FITMIRROR_RECOMMEND"),
}
HOST = os.getenv("FITMIRROR_HOST", "127.0.0.1")
PORT = int(os.getenv("FITMIRROR_PORT", "8000"))
TMP_DIR = _path(os.getenv("FITMIRROR_TMP_DIR", "backend/storage/tmp"))

CATALOG_FILE = ROOT_DIR / "data" / "clothes" / "catalog.json"
CLOTHES_IMAGE_DIR = ROOT_DIR / "data" / "clothes" / "images"
GARMENT_GLB_DIR = ROOT_DIR / "data" / "garments_glb"
FALLBACK_CATALOG = BACKEND_DIR / "app" / "providers" / "sample_catalog.json"


def _mock_model_dir() -> Path:
    for d in (ROOT_DIR / "models" / "outfit-v1", BACKEND_DIR / "storage" / "mock"):
        if (d / "body.glb").exists():
            return d
    return BACKEND_DIR / "storage" / "mock"


MOCK_MODEL_DIR = _mock_model_dir()

MAX_UPLOAD_BYTES = int(float(os.getenv("FITMIRROR_MAX_UPLOAD_MB", "10")) * 1024 * 1024)
CORS_ORIGINS = [o.strip() for o in os.getenv(
    "FITMIRROR_CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000").split(",") if o.strip()]
ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}

HEIGHT_RANGE_M = (1.45, 2.05)
SHIRT_LENGTH_RANGE_CM = (48.0, 80.0)
