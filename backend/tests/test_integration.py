"""End-to-end flow (spec Task 12) and the 'real' provider path using fake adapter modules."""
import io
import sys
import types
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config  # noqa: E402
from app.main import app  # noqa: E402
from app.providers import registry  # noqa: E402


def png():
    b = io.BytesIO()
    Image.new("RGB", (64, 96), (10, 120, 200)).save(b, "PNG")
    return b.getvalue()


@pytest.fixture()
def tmp_cfg(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "TMP_DIR", tmp_path / "tmp")
    return tmp_path


def test_e2e_flow_mock(tmp_cfg):
    cid = str(uuid.uuid4())  # same style as the frontend's crypto.randomUUID()
    with TestClient(app) as c:
        assert c.get("/api/health").json()["status"] == "ok"
        body = c.post("/api/body", files={"photo": ("p.png", png(), "image/png")},
                      data={"height": "1.72", "client_id": cid}).json()
        assert c.get(body["model_url"]).content[:4] == b"glTF"
        clothes = c.get("/api/clothes").json()
        rec = c.post("/api/recommend", json={"category": "short_sleeve_tee", "style": "casual",
                                             "height": 172}).json()
        assert rec["items"] and rec["items"][0]["id"] in {x["id"] for x in clothes}
        g = c.post("/api/garment", json={"catalog_id": rec["items"][0]["id"], "client_id": cid}).json()
        assert c.get(g["model_url"]).content[:4] == b"glTF"
        assert c.post("/api/reset", json={"client_id": cid}).json() == {"deleted": True}
        assert not (config.TMP_DIR / cid).exists()


@pytest.fixture()
def real_mode(tmp_cfg, monkeypatch):
    """Injects fake integration.* / ai.recommendation modules and switches all providers to real."""
    glb = tmp_cfg / "real.glb"
    glb.write_bytes(b"glTFreal")
    seen = {}

    def body_fn(person_image_path, height_m):
        seen["photo_existed"] = person_image_path is not None and Path(person_image_path).is_file()
        seen["photo_path"] = person_image_path
        return {"model_path": str(glb), "measurements": {"height": 172.0, "shoulder_width": 43.0,
                "chest": 94.0, "torso_length": 61.0}, "source": "generated", "elapsed_ms": 1234, "is_mock": False}

    def garment_fn(image_path, size_chart):
        seen["garment_chart"] = size_chart
        return {"model_path": str(glb), "size_source": "chart" if size_chart else "default",
                "elapsed_ms": 10, "is_mock": False}

    def rec_fn(preferences, top_k=5):
        seen["prefs"] = preferences
        return [{"id": "ts_002", "name": "Oversized Black Tee", "category": "short_sleeve_tee",
                 "image_path": "data/clothes/images/ts_002.jpg", "rank": 1, "match_score": 88.0,
                 "component_scores": {"style": 88.0}, "reasons": ["ok"]}] * 7

    for name, attr, fn in (("integration.body_adapter", "generate_body_model", body_fn),
                           ("integration.garment_adapter", "generate_garment_model", garment_fn),
                           ("ai.recommendation", "recommend_clothes", rec_fn)):
        m = types.ModuleType(name)
        setattr(m, attr, fn)
        monkeypatch.setitem(sys.modules, name, m)
    for k in config.MODE:
        monkeypatch.setitem(config.MODE, k, "real")
    funcs, modes = registry._build()
    monkeypatch.setattr(registry, "FUNCS", funcs)
    monkeypatch.setattr(registry, "MODES", modes)
    return seen


def test_real_path(real_mode):
    seen = real_mode
    with TestClient(app) as c:
        assert c.get("/api/health").json()["providers"] == {"body": "real", "garment": "real", "recommend": "real"}

        b = c.post("/api/body", files={"photo": ("p.png", png(), "image/png")},
                   data={"height": "1.72", "client_id": "u1"}).json()
        assert b["is_mock"] is False and b["source"] == "generated" and b["elapsed_ms"] == 1234
        assert b["model_url"].startswith("/static/body/u1/")
        assert c.get(b["model_url"]).content == b"glTFreal"
        assert seen["photo_existed"] is True and not Path(seen["photo_path"]).exists()  # deleted after

        g = c.post("/api/garment", files={"image": ("t.png", png(), "image/png")},
                   data={"size_chart": '{"total_length": 66}', "client_id": "u1"}).json()
        assert g["is_mock"] is False and g["size_source"] == "chart" and seen["garment_chart"] == {"total_length": 66}
        assert g["model_url"].startswith("/static/garments/upload/u1/")
        assert c.get(g["model_url"]).content == b"glTFreal"

        r = c.post("/api/recommend", json={"style": "casual", "height": 170}).json()
        assert r["is_mock"] is False and len(r["items"]) == 5  # capped at 5
        assert r["items"][0]["image_url"] == "/static/clothes/ts_002.jpg"
        assert seen["prefs"] == {"style": "casual", "height": 170}

        c.post("/api/reset", json={"client_id": "u1"})
        assert c.get(b["model_url"]).status_code == 404


def test_real_module_returns_missing_file(real_mode, monkeypatch):
    monkeypatch.setitem(registry.FUNCS, "body", lambda p, h: {"model_path": "nope.glb", "measurements": {}})
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/body")
        assert r.status_code == 502 and r.json()["code"] == "module_error"
