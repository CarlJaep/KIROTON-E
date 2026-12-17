"""Garment_Adapter (M5): expose tools/outfit-3d as ``generate_garment_model``.

The adapter maps a short-sleeve T-shirt image and an optional size chart to the
existing ``tools/outfit-3d/generate.py`` CLI and returns the generated
``tshirt.glb``. It does not reimplement any generation step. Standard library
only, so the Backend can import it without MediaPipe or Blender; the real mode
runs the tool in its own virtualenv (same setup as ``body_adapter``).

Mode selection (``mode`` argument, otherwise env ``FITMIRROR_GARMENT``):
  mock  -> return the prebaked ``models/outfit-v1/tshirt.glb`` (default)
  real  -> run the tool; fall back to the prebaked model if the tool,
           its Python environment or Blender is unavailable or fails.

Size mapping (Req 3.2-3.5): ``size_chart["total_length"]`` (cm, 48-80) is
passed as ``--shirt-length`` in metres (cm / 100, 4 decimals = 0.1 mm).
Without it the tool default 0.64 m is used and ``size_source`` is "default".

Optional environment variables:
  OUTFIT3D_PYTHON            Python used to run the tool
                             (default: tools/outfit-3d/.venv Python)
  BLENDER_EXECUTABLE         read by the tool itself
  FITMIRROR_GARMENT_TIMEOUT  seconds before a run is abandoned (default 600)
"""
from __future__ import annotations

import os
import subprocess
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL_DIR = REPO / "tools" / "outfit-3d"
PREBAKED_SHIRT = REPO / "models" / "outfit-v1" / "tshirt.glb"
# Already ignored by tools/outfit-3d/.gitignore (generated/).
DEFAULT_OUTPUT_ROOT = TOOL_DIR / "generated" / "web-garment"
SHIRT_LENGTH_RANGE_CM = (48.0, 80.0)
SUPPORTED_CATEGORY = "short_sleeve_tee"
SUPPORTED_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}

# Tool error text -> (code, user message). Status comes from the Backend's
# CLIENT_ERROR_STATUS table. Anything not listed falls back to the prebaked model.
_USER_ERRORS = (
    ("outside the supported basic T-shirt proportions", "unsupported_category",
     "반팔 티셔츠만 지원합니다. 기본 반팔 티셔츠 사진을 사용해 주세요."),
    ("Garment silhouette has missing sections", "unsupported_category",
     "반팔 티셔츠 형태를 인식하지 못했습니다. 옷 전체가 보이는 사진을 사용해 주세요."),
    ("No garment was isolated", "invalid_image",
     "의류를 배경에서 분리하지 못했습니다. 단색 배경의 단독 의류 사진을 사용해 주세요."),
    ("Garment isolation is unreliable", "invalid_image",
     "의류를 배경에서 분리하지 못했습니다. 단색 배경의 단독 의류 사진을 사용해 주세요."),
    ("Automatic mask touches the image border", "invalid_image",
     "의류가 사진 가장자리에 닿아 있습니다. 옷 전체가 가운데에 오도록 찍어 주세요."),
    ("No clean central fabric region", "invalid_image",
     "원단 영역을 찾지 못했습니다. 가려진 부분이 없는 티셔츠 사진을 사용해 주세요."),
    ("Could not extract an unobstructed fabric texture", "invalid_image",
     "원단 영역을 찾지 못했습니다. 가려진 부분이 없는 티셔츠 사진을 사용해 주세요."),
    ("cannot identify image file", "invalid_image",
     "이미지 파일을 읽을 수 없습니다. JPG, PNG, WEBP 파일을 사용해 주세요."),
)
_STATUS = {"unsupported_category": 422, "size_out_of_range": 422, "invalid_image": 400}


class GarmentError(Exception):
    """User-correctable input error; the Backend maps ``code`` to a 4xx status."""

    def __init__(self, code: str, message: str, status: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status or _STATUS.get(code, 400)

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


def shirt_length_m(size_chart: dict | None) -> float | None:
    """``total_length`` (cm) -> ``--shirt-length`` (m). ``None`` = tool default.

    Monotonic and one-to-one at 0.1 mm resolution inside 48-80 cm.
    Raises ``GarmentError('size_out_of_range')`` outside the range.
    """
    total = (size_chart or {}).get("total_length")
    if total is None:
        return None
    low, high = SHIRT_LENGTH_RANGE_CM
    try:
        value = float(total)
    except (TypeError, ValueError):
        raise GarmentError("size_out_of_range", "총장은 cm 단위 숫자로 입력해 주세요.") from None
    if not low <= value <= high:  # also rejects NaN
        raise GarmentError("size_out_of_range", f"총장은 {low:g}~{high:g}cm 범위여야 합니다.")
    return round(value / 100, 4)


def generate_garment_model(clothing_image_path: str | None,
                           size_chart: dict | None = None,
                           *,
                           person_image_path: str | None = None,
                           height_m: float | None = None,
                           side_image_paths: tuple[str, ...] = (),
                           back_image_path: str | None = None,
                           category: str | None = None,
                           output_dir: str | os.PathLike | None = None,
                           mode: str | None = None) -> dict:
    """Return a ``tshirt.glb`` path for a short-sleeve T-shirt image.

    clothing_image_path: garment photo (JPG/PNG/WEBP). May be empty/None in
        mock mode (catalog item without an image).
    size_chart: ``{"total_length", "shoulder_width", "chest_width",
        "sleeve_length"}`` in cm; only ``total_length`` reaches the tool.
    category: if given and not ``short_sleeve_tee`` -> ``unsupported_category``.
    output_dir: parent directory for this run; a new subdirectory is created.

    Returns ``{model_path, size_source, source, elapsed_ms, is_mock,
    fallback_reason}``. Raises ``GarmentError`` for invalid input.
    """
    started = time.monotonic()
    if category is not None and category != SUPPORTED_CATEGORY:
        raise GarmentError("unsupported_category", "반팔 티셔츠만 지원합니다.")
    length_m = shirt_length_m(size_chart)
    size_source = "chart" if length_m is not None else "default"
    mode = (mode or os.environ.get("FITMIRROR_GARMENT", "mock")).strip().lower()
    if mode not in ("mock", "real"):
        raise ValueError(f"FITMIRROR_GARMENT must be 'mock' or 'real', not {mode!r}")
    if mode == "mock":
        _validate_image(clothing_image_path, required=False)
        return _prebaked(started, size_source, reason=None)

    image = _validate_image(clothing_image_path, required=False)
    if image is None:
        return _prebaked(started, size_source, reason="garment_image_missing")
    python = _tool_python()
    if python is None:
        return _prebaked(started, size_source, reason="tool_python_missing")

    root = Path(output_dir) if output_dir else DEFAULT_OUTPUT_ROOT
    root.mkdir(parents=True, exist_ok=True)
    run_dir = root / f"garment-{uuid.uuid4().hex[:12]}"  # tool requires a new dir
    command = [python, str(TOOL_DIR / "generate.py"), "--shirt", str(image),
               "--output", str(run_dir)]
    if person_image_path is not None:
        command += ["--person", str(person_image_path)]
    if height_m is not None:
        command += ["--height", str(height_m)]
    for side in side_image_paths:
        command += ["--side", str(side)]
    if back_image_path is not None:
        command += ["--back", str(back_image_path)]
    if length_m is not None:
        command += ["--shirt-length", f"{length_m:.4f}"]
    try:
        completed = subprocess.run(command, cwd=TOOL_DIR, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace",
                                   timeout=_timeout())
    except subprocess.TimeoutExpired:
        return _prebaked(started, size_source, reason="tool_timeout")
    except OSError as error:
        return _prebaked(started, size_source,
                         reason=f"tool_not_runnable: {_short(error)}")

    output = f"{completed.stdout}\n{completed.stderr}"
    shirt = run_dir / "tshirt.glb"
    if completed.returncode != 0 or not shirt.is_file():
        for needle, code, message in _USER_ERRORS:
            if needle in output:
                raise GarmentError(code, message)
        if "Blender 5.0 executable not found" in output:
            reason = "blender_not_found"
        else:
            reason = f"tool_failed: {_last_line(output)}"
        return _prebaked(started, size_source, reason=reason)

    return {
        "model_path": str(shirt),
        "size_source": size_source,
        "source": "generated",
        "elapsed_ms": _elapsed(started),
        "is_mock": False,
        "fallback_reason": None,
    }


# ---------------------------------------------------------------- helpers

def _validate_image(path, *, required):
    if not path:
        if required:
            raise GarmentError("invalid_image", "의류 이미지가 필요합니다.")
        return None
    image = Path(path)
    if image.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
        raise GarmentError("invalid_image", "JPG, PNG, WEBP 이미지만 지원합니다.")
    if not image.is_file():
        # Catalog images are not in Git (data/clothes/images/ is ignored).
        return None
    return image.resolve()


def _tool_python():
    explicit = os.environ.get("OUTFIT3D_PYTHON")
    candidates = [Path(explicit)] if explicit else [
        TOOL_DIR / ".venv" / "Scripts" / "python.exe",
        TOOL_DIR / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def _prebaked(started, size_source, *, reason):
    return {
        "model_path": str(PREBAKED_SHIRT),
        "size_source": size_source,
        "source": "prebaked",
        "elapsed_ms": _elapsed(started),
        "is_mock": True,
        "fallback_reason": reason,
    }


def _timeout():
    try:
        return float(os.environ.get("FITMIRROR_GARMENT_TIMEOUT", "600"))
    except ValueError:
        return 600.0


def _elapsed(started):
    return int((time.monotonic() - started) * 1000)


def _last_line(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return _short(lines[-1] if lines else "unknown error")


def _short(value, limit=200):
    text = str(value)
    return text if len(text) <= limit else text[:limit] + "..."
