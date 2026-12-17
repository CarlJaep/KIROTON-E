"""Mock modules. Same signatures and return shapes as the real ones (design.md > Module Function Interfaces)."""
from pathlib import Path

from .. import config
from . import catalog


class ModuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def generate_body_model(person_image_path: str | None, height_m: float | None) -> dict:
    lo, hi = config.HEIGHT_RANGE_M
    if height_m is not None and not (lo <= height_m <= hi):
        raise ModuleError("height_out_of_range", f"키는 {lo}~{hi}m 범위여야 합니다.")
    h = round((height_m or 1.75) * 100, 1)
    return {
        "model_path": str(config.MOCK_MODEL_DIR / "body.glb"),
        "measurements": {"height": h, "shoulder_width": round(h * 0.25, 1),
                         "chest": round(h * 0.55, 1), "torso_length": round(h * 0.355, 1)},
        "source": "prebaked", "elapsed_ms": 5, "is_mock": True,
    }


def generate_garment_model(clothing_image_path: str, size_chart: dict | None) -> dict:
    total = (size_chart or {}).get("total_length")
    lo, hi = config.SHIRT_LENGTH_RANGE_CM
    if total is not None and not (lo <= total <= hi):
        raise ModuleError("size_out_of_range", f"총장은 {lo:g}~{hi:g}cm 범위여야 합니다.")
    return {
        "model_path": str(config.MOCK_MODEL_DIR / "tshirt.glb"),
        "size_source": "chart" if total is not None else "default",
        "source": "prebaked", "elapsed_ms": 5, "is_mock": True,
    }


def recommend_clothes(preferences: dict, top_k: int = 5) -> list[dict]:
    weights = {"style": 0.30, "color": 0.25, "fit": 0.15, "occasion": 0.15}
    used = {k: w for k, w in weights.items() if preferences.get(k)}
    if not used:
        raise ModuleError("insufficient_input", "스타일, 색상, 핏, 착용 목적 중 하나 이상을 입력해 주세요.")
    total_w = sum(used.values())
    out = []
    for c in catalog.raw_catalog():
        if preferences.get("category") and c.get("category") != preferences["category"]:
            continue
        comp = {k: (100.0 if c.get(k) == preferences[k] else 0.0) for k in used}
        score = sum(used[k] * comp[k] for k in used) / total_w
        reasons = [f"선호 {k} '{preferences[k]}' 일치" for k in used if comp[k] == 100.0]
        out.append({"id": c["id"], "name": c["name"], "category": c["category"],
                    "image_path": c["image_path"], "match_score": round(score, 1),
                    "component_scores": comp, "reasons": reasons})
    out.sort(key=lambda x: (-x["match_score"], x["id"]))
    for i, it in enumerate(out[:top_k], 1):
        it["rank"] = i
    return out[:top_k]


def mock_model_exists() -> bool:
    return Path(config.MOCK_MODEL_DIR, "body.glb").exists()
