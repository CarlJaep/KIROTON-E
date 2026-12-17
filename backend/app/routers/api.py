import inspect
import json
import logging
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import ValidationError

from .. import config, storage
from ..errors import ApiError, from_module_exception
from ..providers import catalog, registry
from ..schemas import (BodyResponse, Clothing, GarmentRequest, GarmentResponse, HealthResponse, Preferences,
                       RecommendResponse, ResetResponse, SizeChart)

log = logging.getLogger("fitmirror")
router = APIRouter()
VERSION = "0.2.0"


def _is_mock(name: str) -> bool:
    return registry.MODES[name] == "mock"


def _call(name: str, *args):
    return registry.FUNCS[name](*args)


def _call_body(photo_path: str | None, height: float | None, gen_dir: Path, sides=(), back=None):
    """Passes output_dir (M4 adapter) so intermediate files stay inside the client's temp dir."""
    fn = registry.FUNCS["body"]
    parameters = inspect.signature(fn).parameters
    kwargs = {}
    if "output_dir" in parameters:
        kwargs["output_dir"] = str(gen_dir)
    if "side_image_paths" in parameters:
        kwargs.update(side_image_paths=sides, back_image_path=back)
    if "mode" in parameters:
        kwargs["mode"] = registry.MODES["body"]
    return fn(photo_path, height, **kwargs)


def _call_garment(image_path, chart, gen_dir, photo_path=None, height=None, sides=(), back=None):
    fn = registry.FUNCS["garment"]
    parameters = inspect.signature(fn).parameters
    kwargs = {}
    if "output_dir" in parameters:
        kwargs["output_dir"] = str(gen_dir)
    if "person_image_path" in parameters:
        kwargs.update(person_image_path=photo_path, height_m=height, side_image_paths=sides, back_image_path=back)
    if "mode" in parameters:
        kwargs["mode"] = registry.MODES["garment"]
    return fn(image_path, chart, **kwargs)


async def _save_views(cid, paths, photo, sides, back):
    if len(sides) > 2 or ((sides or back) and not photo):
        raise ApiError(422, "invalid_request", "정면 사진과 함께 측면 사진 최대 두 장·후면 사진 한 장을 올려 주세요.")
    async def save(file, label):
        if file is None:
            return None
        if not hasattr(file, "read"):
            raise ApiError(422, "invalid_request", f"{label}: 이미지 파일이 필요합니다.")
        path = await storage.save_upload(file, label, cid)
        paths.append(path)
        return str(path)
    return (await save(photo, "photo"), [await save(side, "side_photo") for side in sides], await save(back, "back_photo"))


def _reason_code(reason: str | None) -> str | None:
    """Keeps only the code before ':'; details may contain tool output."""
    return reason.split(":", 1)[0].strip()[:64] if reason else None


def _publish(model_path: str | None, client_id: str, kind: str) -> str:
    """Returns a /static URL for a module-produced .glb. Mock assets are served in place."""
    p = Path(model_path) if model_path else None
    if not p or not p.is_file():
        log.error("%s module returned a missing model file", kind)
        raise ApiError(502, "module_error", "모델 파일을 생성하지 못했습니다.")
    if p.parent.resolve() == config.MOCK_MODEL_DIR.resolve():
        return f"/static/mock/{p.name}"
    name = storage.store_model(p, client_id)
    return f"/static/body/{client_id}/{name}" if kind == "body" else f"/static/garments/upload/{client_id}/{name}"


@router.get("/api/health", response_model=HealthResponse)
def health():
    return {"status": "ok", "version": VERSION, "providers": registry.MODES}


@router.get("/api/clothes", response_model=list[Clothing])
def clothes(category: Optional[str] = None):
    items = catalog.raw_catalog()
    if category:
        items = [c for c in items if c.get("category") == category]
    return [catalog.public(c) for c in items]


@router.post("/api/body", response_model=BodyResponse)
async def body(photo: Optional[UploadFile] = File(None), height: Optional[float] = Form(None),
               client_id: Optional[str] = Form(None), side_photos: Optional[list[UploadFile]] = File(None),
               back_photo: Optional[UploadFile] = File(None)):
    """height: meters (1.45~2.05). photo omitted -> standard avatar."""
    cid = storage.valid_client_id(client_id)
    lo, hi = config.HEIGHT_RANGE_M
    if height is not None and not (lo <= height <= hi):
        raise ApiError(422, "height_out_of_range", f"키는 {lo}~{hi}m 범위여야 합니다.")
    gen_dir = storage.client_dir(cid) / f"gen-body-{uuid.uuid4().hex}"
    try:
        with storage.uploads_scope() as paths:  # photo deleted on success AND failure (Req 11.3)
            photo_path, sides, back = await _save_views(cid, paths, photo if photo and photo.filename else None,
                                                       side_photos or [], back_photo)
            t0 = time.monotonic()
            try:
                r = await run_in_threadpool(_call_body, photo_path, height, gen_dir, sides, back)
            except Exception as e:
                raise from_module_exception(e)
        try:
            reason = _reason_code(r.get("fallback_reason"))
            source = r.get("source", "generated")
            is_mock = bool(r.get("is_mock")) or _is_mock("body") or source == "prebaked"
            if photo_path and config.MODE["body"] == "real" and is_mock:
                reason = reason or "body_provider_unavailable"
            url = _publish(r.get("model_path"), cid, "body")
            return {"model_url": url, "measurements": r["measurements"], "source": source,
                    "elapsed_ms": int(r.get("elapsed_ms") or (time.monotonic() - t0) * 1000),
                    "is_mock": is_mock, "client_id": cid,
                    "fallback_reason": reason}
        except ApiError:
            raise
        except (KeyError, TypeError, AttributeError):
            raise ApiError(502, "module_error", "인체 모델 결과 형식이 올바르지 않습니다.")
    finally:
        # masks/landmarks derived from the photo must not outlive the request
        shutil.rmtree(gen_dir, ignore_errors=True)

def _parse_size_chart(raw: Optional[str]) -> Optional[dict]:
    if not raw:
        return None
    try:
        chart = SizeChart.model_validate(json.loads(raw)).model_dump(exclude_none=True)
    except (ValueError, ValidationError):
        raise ApiError(422, "invalid_request", "size_chart는 cm 단위 숫자 JSON이어야 합니다.")
    total = chart.get("total_length")
    lo, hi = config.SHIRT_LENGTH_RANGE_CM
    if total is not None and not (lo <= total <= hi):
        raise ApiError(422, "size_out_of_range", f"총장은 {lo:g}~{hi:g}cm 범위여야 합니다.")
    return chart or None


@router.post("/api/garment", response_model=GarmentResponse)
async def garment(request: Request):
    """JSON {catalog_id} (prebaked) or multipart image + optional size_chart (JSON string, cm)."""
    ctype = request.headers.get("content-type", "")
    if ctype.startswith("multipart/form-data"):
        form = await request.form()
        image = form.get("image")
        catalog_id = form.get("catalog_id")
        if not catalog_id and (image is None or not hasattr(image, "read")):
            raise ApiError(422, "invalid_request", "입력값이 올바르지 않습니다: image")
        cid = storage.valid_client_id(form.get("client_id"))
        chart = _parse_size_chart(form.get("size_chart"))
        try:
            height = float(form["height"]) if form.get("height") else None
        except (TypeError, ValueError):
            raise ApiError(422, "height_out_of_range", "키를 숫자로 입력해 주세요.")
        if height is not None and not config.HEIGHT_RANGE_M[0] <= height <= config.HEIGHT_RANGE_M[1]:
            raise ApiError(422, "height_out_of_range", "키는 1.45~2.05m 범위여야 합니다.")
        preview = None
        if catalog_id:
            item = catalog.find(str(catalog_id))
            if item is None:
                raise ApiError(404, "catalog_not_found", "해당 의류를 찾을 수 없습니다.")
            chart = item.get("size_chart") or chart
            preview = catalog.image_url(item.get("image_path"))
        gen_dir = storage.client_dir(cid) / f"gen-garment-{uuid.uuid4().hex}"
        try:
            with storage.uploads_scope() as paths:
                if catalog_id:
                    img_path = str(config.ROOT_DIR / item["image_path"]) if item.get("image_path") else ""
                else:
                    img_path = await storage.save_upload(image, "image", cid)
                    paths.append(img_path)
                photo_path, sides, back = await _save_views(cid, paths, form.get("body_photo"),
                                                           form.getlist("side_photos"), form.get("back_photo"))
                try:
                    r = await run_in_threadpool(_call_garment, str(img_path), chart, gen_dir, photo_path, height, sides, back)
                except Exception as e:
                    raise from_module_exception(e)
            return _garment_response(r, cid, chart, preview)
        finally:
            shutil.rmtree(gen_dir, ignore_errors=True)

    try:
        req = GarmentRequest.model_validate(await request.json())
    except (ValueError, ValidationError):
        raise ApiError(422, "invalid_request", "입력값이 올바르지 않습니다: catalog_id")
    item = catalog.find(req.catalog_id)
    if item is None:
        raise ApiError(404, "catalog_not_found", "해당 의류를 찾을 수 없습니다.")
    chart = item.get("size_chart") or None
    preview = catalog.image_url(item.get("image_path"))
    glb = Path(item["glb_path"]) if item.get("glb_path") else None
    glb = (config.ROOT_DIR / glb) if glb and not glb.is_absolute() else glb
    if glb and glb.is_file() and not _is_mock("garment"):
        return {"model_url": f"/static/garments/{glb.name}", "size_source": "chart" if chart else "default",
                "preview_url": preview, "is_mock": False, "source": "catalog"}
    cid = storage.valid_client_id(req.client_id)
    image_path = str(config.ROOT_DIR / item["image_path"]) if item.get("image_path") else ""
    gen_dir = storage.client_dir(cid) / f"gen-garment-{uuid.uuid4().hex}"
    try:
        try:
            r = await run_in_threadpool(_call_garment, image_path, chart, gen_dir)
        except Exception as e:
            raise from_module_exception(e)
        return _garment_response(r, cid, chart, preview)
    finally:
        shutil.rmtree(gen_dir, ignore_errors=True)


def _garment_response(r: dict, cid: str, chart: Optional[dict], preview: Optional[str]) -> dict:
    try:
        is_mock = bool(r.get("is_mock")) or _is_mock("garment")
        source = r.get("source") or ("prebaked" if is_mock else "generated")
        is_mock = is_mock or source == "prebaked"
        reason = _reason_code(r.get("fallback_reason"))
        if config.MODE["garment"] == "real" and is_mock:
            reason = reason or "garment_provider_unavailable"
            raise ApiError(502, "garment_generation_failed", f"의류 모델을 생성하지 못했습니다. ({reason})")
        return {"model_url": _publish(r.get("model_path"), cid, "garment"),
                "size_source": r.get("size_source") or ("chart" if chart else "default"),
                "preview_url": preview, "elapsed_ms": r.get("elapsed_ms"),
                "is_mock": is_mock, "source": source, "fallback_reason": reason}
    except (KeyError, TypeError, AttributeError):
        raise ApiError(502, "module_error", "의류 모델 결과 형식이 올바르지 않습니다.")


@router.post("/api/recommend", response_model=RecommendResponse)
async def recommend(prefs: Preferences):
    data = prefs.model_dump(exclude_none=True)
    try:
        result = await run_in_threadpool(_call, "recommend", data, 5)
    except Exception as e:
        raise from_module_exception(e)
    if not isinstance(result, list):
        raise ApiError(502, "module_error", "추천 결과 형식이 올바르지 않습니다.")
    items = []
    for i, r in enumerate(result[:5], 1):
        if not isinstance(r, dict):
            raise ApiError(502, "module_error", "추천 결과 형식이 올바르지 않습니다.")
        r = dict(r)
        r.pop("embedding", None)
        r.setdefault("rank", i)
        r.setdefault("image_url", catalog.image_url(r.get("image_path")))
        items.append(r)
    return {"items": items, "is_mock": _is_mock("recommend")}


@router.post("/api/reset", response_model=ResetResponse)
async def reset(request: Request):
    """Deletes the client's generated files. Without client_id every client's temp files are removed."""
    cid = None
    try:
        body = await request.json()
        cid = body.get("client_id") if isinstance(body, dict) else None
    except ValueError:
        pass
    storage.delete_client(cid)
    return {"deleted": True}


@router.get("/static/{path:path}", include_in_schema=False)
def static_file(path: str):
    f = storage.resolve_static(path)
    if f is None:
        raise ApiError(404, "not_found", "파일을 찾을 수 없습니다.")
    media = "model/gltf-binary" if f.suffix == ".glb" else None
    return FileResponse(f, media_type=media, headers={"Cache-Control": "no-store"})
