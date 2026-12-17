"""Temp files under FITMIRROR_TMP_DIR/{client_id}/ (Req 11).
  in/      uploaded photos / garment images, deleted as soon as processing ends
  models/  generated .glb served via /static, deleted by /api/reset or at server start
Original file names are never used or logged."""
import io
import re
import shutil
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from . import config
from .errors import ApiError

_CLIENT_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_FILE_RE = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")


def clean_all() -> None:
    """Server start: remove leftovers from previous runs."""
    shutil.rmtree(config.TMP_DIR, ignore_errors=True)
    config.TMP_DIR.mkdir(parents=True, exist_ok=True)


def valid_client_id(client_id: str | None) -> str:
    if not client_id:
        return uuid.uuid4().hex
    if not _CLIENT_RE.match(client_id):
        raise ApiError(422, "invalid_request", "client_id 형식이 올바르지 않습니다.")
    return client_id


def client_dir(client_id: str) -> Path:
    return config.TMP_DIR / client_id


def delete_client(client_id: str | None) -> None:
    """Delete one client's files, or everything when client_id is None."""
    if client_id is None:
        clean_all()
    else:
        shutil.rmtree(client_dir(valid_client_id(client_id)), ignore_errors=True)


async def save_upload(file: UploadFile, field: str, client_id: str) -> Path:
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if not data:
        raise ApiError(400, "empty_file", f"'{field}' 파일이 비어 있습니다.")
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise ApiError(413, "file_too_large", f"'{field}' 파일이 {config.MAX_UPLOAD_BYTES // (1024 * 1024)}MB를 초과합니다.")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            img.load()  # full decode check
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ApiError(400, "invalid_image", f"'{field}'는 올바른 이미지가 아닙니다.")
    if fmt not in config.ALLOWED_FORMATS:
        raise ApiError(415, "unsupported_format", f"'{field}'는 JPEG, PNG, WEBP만 지원합니다.")
    d = client_dir(client_id) / "in"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{uuid.uuid4().hex}{config.ALLOWED_FORMATS[fmt]}"
    path.write_bytes(data)
    return path


@contextmanager
def uploads_scope():
    """Collects upload paths; they are deleted on exit (success or failure)."""
    paths: list[Path] = []
    try:
        yield paths
    finally:
        for p in paths:
            p.unlink(missing_ok=True)


def store_model(src: str | Path, client_id: str) -> str:
    """Copies a generated .glb into the client's models dir, returns its file name."""
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError("model file missing")
    d = client_dir(client_id) / "models"
    d.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex[:12]}.glb"
    shutil.copyfile(src, d / name)
    return name


def resolve_static(path: str) -> Path | None:
    """Whitelisted static roots only. Returns None for anything else (incl. traversal)."""
    parts = path.split("/")
    if not parts or not all(_FILE_RE.match(p) and p not in (".", "..") for p in parts):
        return None
    head, rest = parts[0], parts[1:]
    if head == "body" and len(rest) == 2 and _CLIENT_RE.match(rest[0]):
        base, rel = client_dir(rest[0]) / "models", rest[1:]
    elif head == "garments" and len(rest) == 3 and rest[0] == "upload" and _CLIENT_RE.match(rest[1]):
        base, rel = client_dir(rest[1]) / "models", rest[2:]
    elif head == "garments" and len(rest) == 1:
        base, rel = config.GARMENT_GLB_DIR, rest
    elif head == "clothes" and len(rest) == 1:
        base, rel = config.CLOTHES_IMAGE_DIR, rest
    elif head == "mock" and len(rest) == 1:
        base, rel = config.MOCK_MODEL_DIR, rest
    else:
        return None
    f = base.joinpath(*rel)
    return f if f.is_file() else None
