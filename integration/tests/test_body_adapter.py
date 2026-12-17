"""Body_Adapter tests (Spec Task 4.1, 6) that run without Blender or MediaPipe.

The Outfit_Tool subprocess is replaced by a fake so every branch of the
adapter (generated, fallback, user errors) is checked deterministically.

Run from the repository root:  python -m pytest integration/tests -q
"""
import shutil
import subprocess
import sys

import pytest

from integration import body_adapter as ba

FLOAT_FIELDS = ("height", "shoulder_width", "chest", "torso_length")


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "person.png"
    path.write_bytes(b"not decoded by the adapter")
    return path


@pytest.fixture
def real_env(monkeypatch):
    """Real mode with an existing interpreter so the subprocess branch runs."""
    monkeypatch.setenv("FITMIRROR_BODY", "real")
    monkeypatch.setenv("OUTFIT3D_PYTHON", sys.executable)


def fake_tool(monkeypatch, *, returncode=0, stdout="", write_body=True):
    """Replace subprocess.run; on success copy the prebaked GLB as the tool output."""
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        run_dir = command[command.index("--output") + 1]
        if returncode == 0 and write_body:
            from pathlib import Path
            Path(run_dir).mkdir(parents=True)
            shutil.copy(ba.PREBAKED_BODY, Path(run_dir) / "body.glb")
        return subprocess.CompletedProcess(command, returncode, stdout, "")

    monkeypatch.setattr(ba.subprocess, "run", run)
    return calls


def assert_contract(result):
    assert set(result) >= {"model_path", "measurements", "source", "elapsed_ms", "is_mock"}
    for name in FLOAT_FIELDS:
        assert isinstance(result["measurements"][name], float), name
    assert result["source"] in ("generated", "prebaked")
    assert isinstance(result["elapsed_ms"], int)


# ---------------------------------------------------------------- mock (4.1)

def test_mock_returns_prebaked_body(monkeypatch):
    monkeypatch.delenv("FITMIRROR_BODY", raising=False)
    result = ba.generate_body_model(None, None)
    assert_contract(result)
    assert result["model_path"] == str(ba.PREBAKED_BODY)
    assert result["source"] == "prebaked" and result["is_mock"] is True
    assert result["measurements"]["height"] == 175.0
    assert result["measurements_estimated"] is True


def test_prebaked_glb_is_metre_scale_with_feet_at_zero():
    low, high = ba.glb_bounds(ba.PREBAKED_BODY)
    assert abs(low[1]) < 0.01
    assert 1.70 < high[1] - low[1] < 1.80


def test_estimates_scale_with_height():
    m = ba._measurements(ba.PREBAKED_BODY, None)
    assert m["shoulder_width"] == round(m["height"] * 0.25, 1)
    assert m["chest"] == round(m["height"] * 0.54, 1)
    assert m["torso_length"] == round(m["height"] * 0.30, 1)


# ---------------------------------------------------------------- validation

@pytest.mark.parametrize("height", [1.44, 2.06, "abc"])
def test_height_out_of_range(height):
    with pytest.raises(ba.BodyError) as error:
        ba.generate_body_model(None, height, mode="mock")
    assert error.value.code == "height_out_of_range" and error.value.status == 400


def test_unsupported_image_suffix(tmp_path):
    bad = tmp_path / "person.gif"
    bad.write_bytes(b"x")
    with pytest.raises(ba.BodyError) as error:
        ba.generate_body_model(str(bad), None, mode="mock")
    assert error.value.code == "invalid_image"


def test_missing_image_file(tmp_path):
    with pytest.raises(ba.BodyError) as error:
        ba.generate_body_model(str(tmp_path / "none.png"), None, mode="mock")
    assert error.value.code == "invalid_image"


def test_unknown_mode():
    with pytest.raises(ValueError):
        ba.generate_body_model(None, None, mode="fast")


# ---------------------------------------------------------------- real (6)

def test_real_passes_cli_arguments_and_returns_generated(real_env, monkeypatch, photo, tmp_path):
    calls = fake_tool(monkeypatch)
    result = ba.generate_body_model(str(photo), 1.8, output_dir=tmp_path,
                                    shirt_image_path=str(photo))
    assert_contract(result)
    assert result["source"] == "generated" and result["is_mock"] is False
    assert result["fallback_reason"] is None
    command = calls[0]
    assert command[1].endswith("generate.py")
    assert command[command.index("--person") + 1] == str(photo.resolve())
    assert command[command.index("--height") + 1] == "1.8000"
    run_dir = command[command.index("--output") + 1]
    assert run_dir.startswith(str(tmp_path))           # stays inside output_dir
    assert result["model_path"].startswith(run_dir)


def test_real_without_photo_omits_person(real_env, monkeypatch, photo, tmp_path):
    calls = fake_tool(monkeypatch)
    ba.generate_body_model(None, None, output_dir=tmp_path, shirt_image_path=str(photo))
    assert "--person" not in calls[0] and "--height" not in calls[0]


def test_real_without_tool_python_falls_back(monkeypatch, tmp_path):
    monkeypatch.setenv("FITMIRROR_BODY", "real")
    monkeypatch.setenv("OUTFIT3D_PYTHON", str(tmp_path / "missing-python.exe"))
    result = ba.generate_body_model(None, 1.8)
    assert_contract(result)
    assert result["source"] == "prebaked" and result["is_mock"] is False
    assert result["fallback_reason"] == "tool_python_missing"


@pytest.mark.parametrize("output, code, status", [
    ("ValueError: No person detected", "no_person", 422),
    ("ValueError: Insufficient shoulder/hip visibility", "no_person", 422),
    ("PIL.UnidentifiedImageError: cannot identify image file", "invalid_image", 400),
])
def test_real_user_errors(real_env, monkeypatch, photo, tmp_path, output, code, status):
    fake_tool(monkeypatch, returncode=1, stdout=output)
    with pytest.raises(ba.BodyError) as error:
        ba.generate_body_model(str(photo), None, output_dir=tmp_path, shirt_image_path=str(photo))
    assert (error.value.code, error.value.status) == (code, status)


@pytest.mark.parametrize("output, reason", [
    ("RuntimeError: Blender 5.0 executable not found", "blender_not_found"),
    ("Traceback ...\nRuntimeError: boom", "tool_failed: RuntimeError: boom"),
])
def test_real_tool_failure_falls_back(real_env, monkeypatch, photo, tmp_path, output, reason):
    fake_tool(monkeypatch, returncode=1, stdout=output)
    result = ba.generate_body_model(str(photo), None, output_dir=tmp_path,
                                    shirt_image_path=str(photo))
    assert result["source"] == "prebaked" and result["fallback_reason"] == reason


def test_real_timeout_falls_back(real_env, monkeypatch, photo, tmp_path):
    def run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, kwargs.get("timeout"))
    monkeypatch.setattr(ba.subprocess, "run", run)
    result = ba.generate_body_model(None, None, output_dir=tmp_path, shirt_image_path=str(photo))
    assert result["fallback_reason"] == "tool_timeout"
