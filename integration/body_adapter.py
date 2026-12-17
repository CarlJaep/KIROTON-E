"""Body_Adapter (M4): expose tools/outfit-3d as ``generate_body_model``.

The adapter only maps arguments to the existing ``tools/outfit-3d/generate.py``
CLI and reads its outputs. It does not reimplement any generation step.
Standard library only, so the Backend can import it without installing
MediaPipe or Blender; the real mode runs the tool in its own virtualenv.

Mode selection (``mode`` argument, otherwise env ``FITMIRROR_BODY``):
  mock  -> return the prebaked ``models/outfit-v1/body.glb`` (default)
  real  -> run the tool; fall back to the prebaked model if the tool,
           its Python environment or Blender is unavailable or fails.

Optional environment variables:
  OUTFIT3D_PYTHON          Python used to run the tool
                           (default: tools/outfit-3d/.venv Python)
  BLENDER_EXECUTABLE       read by the tool itself
  FITMIRROR_BODY_TIMEOUT   seconds before a run is abandoned (default 600)
"""
from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL_DIR = REPO / "tools" / "outfit-3d"
PREBAKED_BODY = REPO / "models" / "outfit-v1" / "body.glb"
# Already ignored by tools/outfit-3d/.gitignore (generated/).
DEFAULT_OUTPUT_ROOT = TOOL_DIR / "generated" / "web-body"
HEIGHT_RANGE_M = (1.45, 2.05)
# Approximate adult proportions (value / height), sex-neutral. Used only for
# fields the tool cannot measure; see _measurements.
ESTIMATE_RATIOS = {"shoulder_width": 0.25, "chest": 0.54, "torso_length": 0.30}
SUPPORTED_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}

# Tool error text -> (code, HTTP status, user message). Anything not listed is
# treated as a tool failure and falls back to the prebaked model.
_USER_ERRORS = (
    ("No person detected", "no_person", 422,
     "사진에서 사람을 찾지 못했습니다. 한 명이 나온 정면 전신 사진을 사용해 주세요."),
    ("Insufficient shoulder/hip visibility", "no_person", 422,
     "어깨와 골반이 잘 보이는 정면 사진을 사용해 주세요."),
    ("Invalid body proportions", "no_person", 422,
     "신체 비율을 추정하지 못했습니다. 정면 전신 사진을 사용해 주세요."),
    ("Full-body silhouette could not be measured", "no_person", 422,
     "체형 윤곽을 추정하지 못했습니다. 머리와 발이 모두 보이는 정면 전신 사진을 사용해 주세요."),
    ("cannot identify image file", "invalid_image", 400,
     "이미지 파일을 읽을 수 없습니다. JPG, PNG, WEBP 파일을 사용해 주세요."),
)


class BodyError(Exception):
    """User-correctable input error; the Backend should return ``status``."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


def generate_body_model(person_image_path: str | None = None,
                        height_m: float | None = None,
                        *,
                        side_image_paths: tuple[str, ...] = (),
                        back_image_path: str | None = None,
                        output_dir: str | os.PathLike | None = None,
                        shirt_image_path: str | os.PathLike | None = None,
                        mode: str | None = None) -> dict:
    """Return a body ``.glb`` path and measurements (cm).

    person_image_path: front-facing photo; ``None`` uses the standard avatar.
    height_m: body height in metres (1.45-2.05); ``None`` uses the tool's 1.75.
    output_dir: parent directory for this run (e.g. backend/storage/tmp/<id>);
        a new unique subdirectory is created inside it.
    shirt_image_path: the tool always builds a T-shirt too; when omitted the
        tool's public reference shirt photo is used.

    Returns ``{model_path, measurements, measurements_estimated, source,
    elapsed_ms, is_mock, fallback_reason}``. ``measurements`` values are cm
    floats; shoulder_width, chest and torso_length are height-based estimates.
    Raises ``BodyError`` for invalid input.
    """
    started = time.monotonic()
    height_m = _validate_height(height_m)
    person = _validate_image(person_image_path, "person")
    sides = [_validate_image(path, "side") for path in side_image_paths]
    back = _validate_image(back_image_path, "back")
    if (sides or back) and person is None:
        raise BodyError("invalid_image", "정면 사진과 함께 측면·후면 사진을 올려 주세요.")
    mode = (mode or os.environ.get("FITMIRROR_BODY", "mock")).strip().lower()
    if mode not in ("mock", "real"):
        raise ValueError(f"FITMIRROR_BODY must be 'mock' or 'real', not {mode!r}")
    if mode == "mock":
        return _prebaked(started, is_mock=True, reason=None)

    python = _tool_python()
    if python is None:
        return _prebaked(started, is_mock=True, reason="tool_python_missing")
    try:
        shirt = (_validate_image(shirt_image_path, "shirt")
                 or _reference_shirt(python))
    except (OSError, subprocess.SubprocessError) as error:
        return _prebaked(started, is_mock=True,
                         reason=f"reference_shirt_unavailable: {_short(error)}")

    root = Path(output_dir) if output_dir else DEFAULT_OUTPUT_ROOT
    root.mkdir(parents=True, exist_ok=True)
    run_dir = root / f"body-{uuid.uuid4().hex[:12]}"  # tool requires a new dir
    command = [python, str(TOOL_DIR / "generate.py"),
               "--shirt", str(shirt), "--output", str(run_dir)]
    if person is not None:
        command += ["--person", str(person)]
    for side in sides:
        command += ["--side", str(side)]
    if back is not None:
        command += ["--back", str(back)]
    if height_m is not None:
        command += ["--height", f"{height_m:.4f}"]
    try:
        # Output is captured and never logged: it may describe the user's photo.
        completed = subprocess.run(command, cwd=TOOL_DIR, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace",
                                   timeout=_timeout())
    except subprocess.TimeoutExpired:
        return _prebaked(started, is_mock=True, reason="tool_timeout")
    except OSError as error:
        return _prebaked(started, is_mock=True, reason=f"tool_not_runnable: {_short(error)}")

    output = f"{completed.stdout}\n{completed.stderr}"
    body = run_dir / "body.glb"
    if completed.returncode != 0 or not body.is_file():
        for needle, code, status, message in _USER_ERRORS:
            if needle in output:
                raise BodyError(code, message, status)
        if "Blender 5.0 executable not found" in output:
            reason = "blender_not_found"
        else:
            reason = f"tool_failed: {_last_line(output)}"
        return _prebaked(started, is_mock=True, reason=reason)

    return {
        "model_path": str(body),
        "measurements": _measurements(body, run_dir / "glb-verification.json"),
        "measurements_estimated": True,
        "source": "generated",
        "elapsed_ms": _elapsed(started),
        "is_mock": False,
        "fallback_reason": None,
    }


# ---------------------------------------------------------------- helpers

def _validate_height(height_m):
    if height_m is None:
        return None
    try:
        value = float(height_m)
    except (TypeError, ValueError):
        raise BodyError("height_out_of_range", "키는 숫자로 입력해 주세요.") from None
    low, high = HEIGHT_RANGE_M
    if not low <= value <= high:
        raise BodyError("height_out_of_range",
                        f"키는 {low * 100:.0f}~{high * 100:.0f}cm 사이여야 합니다.")
    return value


def _validate_image(path, label):
    if path is None:
        return None
    image = Path(path)
    if image.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
        raise BodyError("invalid_image", "JPG, PNG, WEBP 이미지만 지원합니다.")
    if not image.is_file():
        raise BodyError("invalid_image", f"{label} 이미지 파일을 찾을 수 없습니다.")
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


def _reference_shirt(python):
    """Download (or reuse the cached) public reference shirt via the tool's assets.py."""
    script = ("import assets; print(assets.download(assets.DEFAULT_CACHE, "
              "'tshirt-source.jpg', assets.SHIRT_SAMPLE))")
    completed = subprocess.run([python, "-c", script], cwd=TOOL_DIR, capture_output=True,
                               text=True, timeout=120, check=True)
    shirt = Path(completed.stdout.strip().splitlines()[-1])
    if not shirt.is_file():
        raise FileNotFoundError(shirt)
    return shirt


def _prebaked(started, *, is_mock, reason):
    return {
        "model_path": str(PREBAKED_BODY),
        "measurements": _measurements(PREBAKED_BODY, None),
        "measurements_estimated": True,
        "source": "prebaked",
        "elapsed_ms": _elapsed(started),
        "is_mock": is_mock,
        "fallback_reason": reason,
    }


def _measurements(glb, verification_json):
    """Height (cm) from the tool's verification report, else from GLB bounds.

    Uses the fitted silhouette when available. Unmeasured fields retain
    height-based estimates; results carry ``measurements_estimated: True``.
    """
    height = None
    if verification_json is not None and verification_json.is_file():
        height = json.loads(verification_json.read_text(encoding="utf-8")).get("body_height_m")
    if height is None:
        low, high = glb_bounds(glb)
        height = high[1] - low[1]
    height_cm = height * 100
    result = {"height": round(height_cm, 1)}
    for name, ratio in ESTIMATE_RATIOS.items():
        result[name] = round(height_cm * ratio, 1)
    if verification_json is not None:
        fit_path = verification_json.parent / "fit-report.json"
        if fit_path.is_file():
            fit = json.loads(fit_path.read_text(encoding="utf-8"))
            chest = fit.get("estimated_torso_sections", {}).get("chest")
            if chest:
                a = chest["estimated_width_m"] / 2
                b = chest["estimated_depth_m"] / 2
                # Ramanujan ellipse perimeter approximation, in centimeters.
                result["chest"] = round(100 * math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b))), 1)
                # Base template has a shoulder-joint span of about 21.6% of height.
                actual_span = fit.get("body_joint_proportions", {}).get("shoulder", {}).get("model_span_fraction")
                result["shoulder_width"] = round(height_cm * (actual_span if actual_span is not None else .216 * fit.get("shoulder_factor", 1)), 1)
    return result


def glb_bounds(path):
    """Axis-aligned bounds (metres) of all POSITION accessors in a GLB.

    Valid for the Outfit_Tool output, whose mesh nodes carry no transforms.
    """
    with Path(path).open("rb") as stream:
        magic, version, _length, json_length, chunk_type = struct.unpack("<4sIII4s", stream.read(20))
        if magic != b"glTF" or version != 2 or chunk_type != b"JSON":
            raise ValueError(f"Not a glTF 2.0 binary: {path}")
        document = json.loads(stream.read(json_length))
    accessors = [document["accessors"][primitive["attributes"]["POSITION"]]
                 for mesh in document["meshes"] for primitive in mesh["primitives"]]
    low = [min(a["min"][axis] for a in accessors) for axis in range(3)]
    high = [max(a["max"][axis] for a in accessors) for axis in range(3)]
    return low, high


def _timeout():
    try:
        return float(os.environ.get("FITMIRROR_BODY_TIMEOUT", "600"))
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
