"""Garment_Adapter tests (M5). Property 5 (Task 10.5) + mock/fallback examples.

    python -m pytest integration/tests -q
"""
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from integration import garment_adapter as ga  # noqa: E402
from integration.garment_adapter import GarmentError, generate_garment_model, shirt_length_m  # noqa: E402

# Size charts use 0.1 cm resolution at most.
in_range_cm = st.integers(480, 800).map(lambda tenths: tenths / 10)
out_of_range_cm = st.one_of(st.floats(max_value=47.99, allow_nan=False),
                            st.floats(min_value=80.01, allow_nan=False))


# Feature: fitmirror, Property 5: size-correction mapping is monotonic and one-to-one
@settings(max_examples=200)
@given(in_range_cm, in_range_cm)
def test_property5_distinct_lengths_map_to_distinct_cli_values(a, b):
    ma, mb = shirt_length_m({"total_length": a}), shirt_length_m({"total_length": b})
    assert 0.48 <= ma <= 0.80 and 0.48 <= mb <= 0.80
    assert (a < b) == (ma < mb) and (a == b) == (ma == mb)


@settings(max_examples=100)
@given(out_of_range_cm)
def test_property5_out_of_range_rejected(cm):
    with pytest.raises(GarmentError) as info:
        shirt_length_m({"total_length": cm})
    assert info.value.code == "size_out_of_range"


@settings(max_examples=100, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(cm=in_range_cm)
def test_property5_value_reaches_cli(cm, monkeypatch, tmp_path):
    image = tmp_path / "shirt.jpg"
    image.write_bytes(b"x")
    seen = {}

    def fake_run(command, **_):
        seen["cmd"] = command
        out = Path(command[command.index("--output") + 1])
        out.mkdir(parents=True)
        (out / "tshirt.glb").write_bytes(b"glTF")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(ga, "_tool_python", lambda: sys.executable)
    monkeypatch.setattr(ga.subprocess, "run", fake_run)
    result = generate_garment_model(str(image), {"total_length": cm}, mode="real",
                                    output_dir=tmp_path / "out")
    cmd = seen["cmd"]
    assert float(cmd[cmd.index("--shirt-length") + 1]) == pytest.approx(cm / 100, abs=1e-4)
    assert result["size_source"] == "chart" and result["source"] == "generated"


def test_mock_returns_prebaked_with_is_mock():
    r = generate_garment_model("", {"total_length": 70}, mode="mock")
    assert r["is_mock"] is True and r["source"] == "prebaked"
    assert r["size_source"] == "chart" and Path(r["model_path"]).name == "tshirt.glb"


def test_default_size_source_without_chart():
    assert generate_garment_model("", None, mode="mock")["size_source"] == "default"


def test_unsupported_category():
    with pytest.raises(GarmentError) as info:
        generate_garment_model("", None, category="long_sleeve", mode="mock")
    assert info.value.code == "unsupported_category"


def test_real_without_tool_falls_back(monkeypatch, tmp_path):
    image = tmp_path / "shirt.png"
    image.write_bytes(b"x")
    monkeypatch.setattr(ga, "_tool_python", lambda: None)
    r = generate_garment_model(str(image), None, mode="real")
    assert r["source"] == "prebaked" and r["is_mock"] is True
    assert r["fallback_reason"] == "tool_python_missing"


def test_tool_shape_error_maps_to_unsupported_category(monkeypatch, tmp_path):
    image = tmp_path / "shirt.jpg"
    image.write_bytes(b"x")
    monkeypatch.setattr(ga, "_tool_python", lambda: sys.executable)
    monkeypatch.setattr(ga.subprocess, "run", lambda cmd, **_: subprocess.CompletedProcess(
        cmd, 1, "", "ValueError: Silhouette is outside the supported basic T-shirt proportions"))
    with pytest.raises(GarmentError) as info:
        generate_garment_model(str(image), None, mode="real", output_dir=tmp_path)
    assert info.value.code == "unsupported_category"


def test_rejects_unsupported_extension(tmp_path):
    with pytest.raises(GarmentError) as info:
        generate_garment_model(str(tmp_path / "shirt.gif"), None, mode="mock")
    assert info.value.code == "invalid_image"
