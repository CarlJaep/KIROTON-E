import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config  # noqa: E402
from app.main import app  # noqa: E402
from app.providers import registry  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "TMP_DIR", tmp_path / "tmp")
    for name in config.MODE:
        monkeypatch.setitem(config.MODE, name, "mock")
        monkeypatch.setitem(registry.MODES, name, "mock")
        monkeypatch.setitem(registry.FUNCS, name, registry._MOCK[name])
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def img(fmt="PNG", size=(64, 96)):
    b = io.BytesIO()
    Image.new("RGB", size, (200, 50, 50)).save(b, fmt)
    return b.getvalue()


def tmp_files():
    return [p for p in config.TMP_DIR.rglob("*") if p.is_file()]


def uploads_left():
    return [p for p in tmp_files() if p.parent.name == "in"]


# ---- health / clothes
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["providers"] == {"body": "mock", "garment": "mock", "recommend": "mock"}


def test_clothes_list_and_filter(client):
    items = client.get("/api/clothes").json()
    assert isinstance(items, list) and items[0]["image_url"].startswith("/static/clothes/")
    assert "glb_path" not in items[0] and "image_path" not in items[0]
    assert client.get("/api/clothes?category=none").json() == []


# ---- body
def test_body_with_photo_and_height(client):
    r = client.post("/api/body", files={"photo": ("a.png", img(), "image/png")}, data={"height": "1.8"})
    assert r.status_code == 200
    j = r.json()
    assert j["is_mock"] is True and j["measurements"]["height"] == 180.0
    glb = client.get(j["model_url"])
    assert glb.status_code == 200 and glb.content[:4] == b"glTF"
    assert uploads_left() == []  # photo deleted


def test_body_no_photo_standard_avatar(client):
    r = client.post("/api/body")
    assert r.status_code == 200 and r.json()["measurements"]["height"] == 175.0


@pytest.mark.parametrize("h", ["1.2", "2.5"])
def test_body_height_out_of_range(client, h):
    r = client.post("/api/body", data={"height": h})
    assert r.status_code == 422 and r.json()["code"] == "height_out_of_range"


def test_body_invalid_image(client):
    r = client.post("/api/body", files={"photo": ("a.png", b"nope", "image/png")})
    assert r.status_code == 400 and r.json()["code"] == "invalid_image"


def test_body_unsupported_format(client):
    r = client.post("/api/body", files={"photo": ("a.gif", img("GIF"), "image/gif")})
    assert r.status_code == 415 and r.json()["code"] == "unsupported_format"


def test_body_too_large(client, monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 100)
    r = client.post("/api/body", files={"photo": ("a.png", img(size=(200, 200)), "image/png")})
    assert r.status_code == 413 and r.json()["code"] == "file_too_large"


def test_body_module_failure_deletes_photo_and_hides_details(client, monkeypatch):
    def boom(p, h):
        raise RuntimeError("secret detail")
    monkeypatch.setitem(registry.FUNCS, "body", boom)
    r = client.post("/api/body", files={"photo": ("a.png", img(), "image/png")})
    assert r.status_code == 502 and r.json()["code"] == "module_error" and "secret" not in r.text
    assert uploads_left() == []


def test_body_module_client_error_code(client, monkeypatch):
    class BodyError(Exception):
        code, message = "no_person", "사람을 찾지 못했습니다."
    def f(p, h):
        raise BodyError()
    monkeypatch.setitem(registry.FUNCS, "body", f)
    r = client.post("/api/body", files={"photo": ("a.png", img(), "image/png")})
    assert r.status_code == 422 and r.json() == {"code": "no_person", "message": "사람을 찾지 못했습니다."}


# ---- garment
def test_garment_catalog(client):
    r = client.post("/api/garment", json={"catalog_id": "ts_001"})
    assert r.status_code == 200
    j = r.json()
    assert j["is_mock"] is True and j["size_source"] == "chart" and j["preview_url"].startswith("/static/clothes/")
    assert j["source"] == "prebaked" and j["fallback_reason"] is None
    assert client.get(j["model_url"]).content[:4] == b"glTF"


def test_real_garment_does_not_return_demo_after_tool_failure(client, monkeypatch):
    monkeypatch.setitem(config.MODE, "garment", "real")
    monkeypatch.setitem(registry.MODES, "garment", "real")
    monkeypatch.setitem(registry.FUNCS, "garment", lambda *_: {
        "model_path": str(config.MOCK_MODEL_DIR / "tshirt.glb"),
        "source": "prebaked", "is_mock": False,
        "fallback_reason": "tool_failed: private tool output",
    })
    response = client.post("/api/garment", files={"image": ("black.png", img(), "image/png")})
    assert response.status_code == 502
    assert response.json()["code"] == "garment_generation_failed"
    assert "tool_failed" in response.json()["message"] and "private" not in response.text


def test_real_garment_missing_adapter_is_not_a_success(client, monkeypatch):
    monkeypatch.setitem(config.MODE, "garment", "real")
    response = client.post("/api/garment", files={"image": ("black.png", img(), "image/png")})
    assert response.status_code == 502
    assert response.json()["code"] == "garment_generation_failed"
    assert "garment_provider_unavailable" in response.json()["message"]


def test_generated_garment_source_is_returned(client, monkeypatch, tmp_path):
    output = tmp_path / "shirt.glb"
    output.write_bytes(b"glTF")
    monkeypatch.setitem(config.MODE, "garment", "real")
    monkeypatch.setitem(registry.MODES, "garment", "real")
    monkeypatch.setitem(registry.FUNCS, "garment", lambda *_: {
        "model_path": str(output), "source": "generated", "is_mock": False,
    })
    response = client.post("/api/garment", files={"image": ("black.png", img(), "image/png")})
    assert response.status_code == 200
    assert response.json()["source"] == "generated"
    assert response.json()["model_url"].startswith("/static/garments/upload/")
    assert response.json()["is_mock"] is False


def test_real_body_identifies_demo_after_tool_failure(client, monkeypatch):
    monkeypatch.setitem(config.MODE, "body", "real")
    monkeypatch.setitem(registry.MODES, "body", "real")
    monkeypatch.setitem(registry.FUNCS, "body", lambda *_: {
        "model_path": str(config.MOCK_MODEL_DIR / "body.glb"),
        "measurements": {"height": 175.0},
        "source": "prebaked", "is_mock": False,
        "fallback_reason": "tool_python_missing",
    })
    response = client.post("/api/body", files={"photo": ("person.png", img(), "image/png")})
    assert response.status_code == 200
    assert response.json()["is_mock"] is True
    assert response.json()["source"] == "prebaked"
    assert response.json()["fallback_reason"] == "tool_python_missing"
    assert uploads_left() == []


def test_garment_catalog_not_found(client):
    r = client.post("/api/garment", json={"catalog_id": "zzz"})
    assert r.status_code == 404 and r.json()["code"] == "catalog_not_found"


def test_garment_bad_json(client):
    r = client.post("/api/garment", json={})
    assert r.status_code == 422 and r.json()["code"] == "invalid_request"


def test_garment_upload_default_and_chart(client):
    f = {"image": ("t.png", img(), "image/png")}
    assert client.post("/api/garment", files=f).json()["size_source"] == "default"
    r = client.post("/api/garment", files=f, data={"size_chart": '{"total_length": 70}'})
    assert r.status_code == 200 and r.json()["size_source"] == "chart"
    assert uploads_left() == []


def test_garment_size_out_of_range(client):
    r = client.post("/api/garment", files={"image": ("t.png", img(), "image/png")},
                    data={"size_chart": '{"total_length": 120}'})
    assert r.status_code == 422 and r.json()["code"] == "size_out_of_range"


def test_garment_bad_size_chart_and_missing_image(client):
    f = {"image": ("t.png", img(), "image/png")}
    assert client.post("/api/garment", files=f, data={"size_chart": "x"}).json()["code"] == "invalid_request"
    r = client.post("/api/garment", files={"size_chart": (None, "{}")})
    assert r.status_code == 422 and r.json()["code"] == "invalid_request"


# ---- recommend
def test_recommend(client):
    r = client.post("/api/recommend", json={"category": "short_sleeve_tee", "color": "white", "style": "casual"})
    assert r.status_code == 200
    j = r.json()
    assert j["is_mock"] is True and 0 < len(j["items"]) <= 5
    scores = [i["match_score"] for i in j["items"]]
    assert scores == sorted(scores, reverse=True) and [i["rank"] for i in j["items"]] == list(range(1, len(scores) + 1))
    assert j["items"][0]["id"] == "ts_001" and all(0 <= s <= 100 for s in scores)


def test_recommend_insufficient_input(client):
    r = client.post("/api/recommend", json={})
    assert r.status_code == 400 and r.json()["code"] == "insufficient_input"


def test_recommend_invalid_height(client):
    r = client.post("/api/recommend", json={"style": "casual", "height": 5})
    assert r.status_code == 422 and r.json()["code"] == "invalid_request"


def test_recommend_failure_isolated(client, monkeypatch):
    def boom(p, k=5):
        raise RuntimeError("x")
    monkeypatch.setitem(registry.FUNCS, "recommend", boom)
    assert client.post("/api/recommend", json={"style": "casual"}).status_code == 502
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/body").status_code == 200


# ---- reset / static / lifecycle
def test_reset_deletes_client_files(client):
    j = client.post("/api/body", data={"client_id": "abc"}).json()
    # mock assets are served in place, so create a generated file to verify deletion
    d = config.TMP_DIR / "abc" / "models"
    d.mkdir(parents=True, exist_ok=True)
    (d / "x.glb").write_bytes(b"glTF")
    assert client.get("/static/body/abc/x.glb").status_code == 200
    assert client.post("/api/reset", json={"client_id": "abc"}).json() == {"deleted": True}
    assert client.get("/static/body/abc/x.glb").status_code == 404
    assert j["client_id"] == "abc"


def test_reset_without_body(client):
    assert client.post("/api/reset").json() == {"deleted": True}


def test_invalid_client_id(client):
    r = client.post("/api/body", data={"client_id": "../x"})
    assert r.status_code == 422


def test_static_traversal_blocked(client):
    for p in ("body/../../etc", "mock/..%2f..%2fapp", "mock/nope.glb", "other/x"):
        assert client.get(f"/static/{p}").status_code == 404


def test_startup_cleans_tmp(tmp_path, monkeypatch):
    t = tmp_path / "tmp"
    (t / "old" / "models").mkdir(parents=True)
    (t / "old" / "models" / "a.glb").write_bytes(b"x")
    monkeypatch.setattr(config, "TMP_DIR", t)
    with TestClient(app):
        assert not (t / "old").exists()


def test_real_mode_falls_back_when_module_missing(monkeypatch):
    monkeypatch.setitem(config.MODE, "body", "real")
    monkeypatch.setitem(config.MODE, "garment", "real")
    monkeypatch.setitem(config.MODE, "recommend", "real")
    _, modes = registry._build()
    assert set(modes.values()) <= {"mock", "real"}  # never raises, even if modules are absent


def test_unknown_route_uniform_error(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and set(r.json()) == {"code", "message"}
