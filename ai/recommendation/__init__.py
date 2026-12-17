"""FitMirror AI Recommendation 모듈 (Member 1).

공개 Interface:
    recommend_clothes(preferences: dict, top_k: int = 5) -> list[dict]

Spec: .kiro/specs/fitmirror/{requirements.md Req 7, design.md}
Backend는 이 함수만 호출한다. 모델을 처음부터 학습하지 않는다.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .reasons import build_reasons
from .scoring import component_scores, match_score

# 저장소 루트 기준 기본 경로
_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CATALOG = _ROOT / "data" / "clothes" / "catalog.json"
_DEFAULT_WEIGHTS = _ROOT / "contracts" / "weights.json"


def load_catalog(path: str | os.PathLike[str] | None = None) -> list[dict[str, Any]]:
    """catalog.json을 읽어 Clothing 목록을 반환한다."""
    p = Path(path) if path else _DEFAULT_CATALOG
    with p.open(encoding="utf-8") as fh:
        return json.load(fh)


def load_weights(path: str | os.PathLike[str] | None = None) -> dict[str, float]:
    """weights.json을 읽어 가중치를 반환한다."""
    p = Path(path) if path else _DEFAULT_WEIGHTS
    with p.open(encoding="utf-8") as fh:
        return json.load(fh)


def _image_url(item: dict[str, Any]) -> str:
    """정적 제공 URL. image_path(data/clothes/images/x.jpg)를 /static/clothes/x.jpg로."""
    name = Path(item.get("image_path", "")).name
    return f"/static/clothes/{name}" if name else ""


def score_items(
    preferences: dict[str, Any],
    catalog: list[dict[str, Any]],
    weights: dict[str, float],
) -> list[dict[str, Any]]:
    """category 필터 후 각 의류의 match_score와 이유를 계산한다 (정렬 전)."""
    category = preferences.get("category")
    scored: list[dict[str, Any]] = []
    for item in catalog:
        if category is not None and item.get("category") != category:
            continue
        comp = component_scores(preferences, item)
        if not comp:
            # 사용할 수 있는 선호 항목이 하나도 없으면 건너뛴다.
            continue
        total = match_score(comp, weights)
        comp_100 = {k: round(v * 100.0, 1) for k, v in comp.items()}
        scored.append(
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "category": item.get("category"),
                "image_url": _image_url(item),
                "match_score": round(total, 1),
                "score": round(total, 1),  # Member 1 지침 6 호환 별칭
                "component_scores": comp_100,
                "reasons": build_reasons(preferences, item, comp),
            }
        )
    return scored


def recommend_clothes(
    preferences: dict[str, Any],
    top_k: int = 5,
    catalog: list[dict[str, Any]] | None = None,
    weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """선호도 기반 추천. match_score 내림차순, 최대 top_k.

    후보가 없으면 빈 목록을 반환하고 임의의 결과를 만들지 않는다 (Req 7.4).
    동일 입력에 동일 순위를 보장하기 위해 (-score, id)로 안정 정렬한다 (Req 7.12).
    """
    if top_k <= 0:
        return []
    cat = catalog if catalog is not None else load_catalog()
    w = weights if weights is not None else load_weights()

    scored = score_items(preferences, cat, w)
    scored.sort(key=lambda r: (-r["match_score"], str(r["id"])))

    result = scored[:top_k]
    for rank, row in enumerate(result, start=1):
        row["rank"] = rank
    return result
