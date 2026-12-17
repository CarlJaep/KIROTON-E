"""Reads the clothing catalog. data/clothes/catalog.json is owned by M1; until it
exists on main, the bundled sample catalog is used."""
import json
from pathlib import PurePosixPath

from .. import config

_INTERNAL = {"image_path", "glb_path", "embedding"}


def raw_catalog() -> list[dict]:
    f = config.CATALOG_FILE if config.CATALOG_FILE.exists() else config.FALLBACK_CATALOG
    return json.loads(f.read_text(encoding="utf-8-sig"))


def find(catalog_id: str) -> dict | None:
    return next((c for c in raw_catalog() if c.get("id") == catalog_id), None)


def image_url(image_path: str | None) -> str:
    return f"/static/clothes/{PurePosixPath((image_path or '').replace(chr(92), '/')).name}"


def public(item: dict) -> dict:
    out = {k: v for k, v in item.items() if k not in _INTERNAL}
    out["image_url"] = image_url(item.get("image_path"))
    return out
