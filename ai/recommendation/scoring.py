"""추천 점수 계산 (순수 함수).

Spec: .kiro/specs/fitmirror/design.md 'AI Recommendation Algorithm'

Match(u, c) = 100 * ( Σ_{k∈A} w_k * score_k ) / ( Σ_{k∈A} w_k )
A ⊆ {style, color, fit, occasion, size_fit}

여기서는 외부 모델 없이 동작하는 Baseline을 제공한다. style 유사도는
선택적으로 전달된 임베딩(Cosine Similarity)을 쓰고, 없으면 메타데이터 일치로
대체한다. 모든 함수는 부작용이 없고 결정적이다.
"""
from __future__ import annotations

import math
from typing import Any

# A에 들어갈 수 있는 모든 항목
COMPONENT_KEYS = ("style", "color", "fit", "occasion", "size_fit")

# 색상 유사도 그룹: 같은 그룹이면 부분 점수를 준다.
_COLOR_GROUPS = {
    "white": "light", "beige": "light", "cream": "light",
    "black": "dark", "charcoal": "dark",
    "gray": "neutral", "grey": "neutral",
    "navy": "blue", "blue": "blue", "sky": "blue",
    "red": "warm", "orange": "warm", "pink": "warm",
    "olive": "green", "green": "green", "khaki": "green",
}


def clamp01(value: float) -> float:
    """[0, 1]로 자른다."""
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """두 벡터의 Cosine Similarity. 길이가 다르거나 0벡터면 0."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def style_score(
    pref_style: str | None,
    item_style: str | None,
    pref_embedding: list[float] | None = None,
    item_embedding: list[float] | None = None,
) -> float:
    """스타일 적합도 [0,1].

    임베딩이 둘 다 있으면 Cosine Similarity를 (cos+1)/2로 매핑한다.
    없으면 메타데이터 일치(1.0) / 불일치(0.0)로 대체한다.
    """
    if pref_embedding and item_embedding:
        cos = cosine_similarity(pref_embedding, item_embedding)
        return clamp01((cos + 1.0) / 2.0)
    if pref_style is None or item_style is None:
        return 0.0
    return 1.0 if pref_style == item_style else 0.0


def color_score(pref_color: str | None, item_color: str | None) -> float:
    """색상 적합도 [0,1]. 정확 일치 1.0, 같은 색 그룹 0.5, 그 외 0.0."""
    if pref_color is None or item_color is None:
        return 0.0
    if pref_color == item_color:
        return 1.0
    if _COLOR_GROUPS.get(pref_color) is not None and (
        _COLOR_GROUPS.get(pref_color) == _COLOR_GROUPS.get(item_color)
    ):
        return 0.5
    return 0.0


def fit_score(pref_fit: str | None, item_fit: str | None) -> float:
    """핏 적합도 [0,1]. 일치 1.0, 불일치 0.0."""
    if pref_fit is None or item_fit is None:
        return 0.0
    return 1.0 if pref_fit == item_fit else 0.0


def occasion_score(pref_occasion: str | None, item_occasion: str | None) -> float:
    """착용 목적 적합도 [0,1]. 일치 1.0, 불일치 0.0."""
    if pref_occasion is None or item_occasion is None:
        return 0.0
    return 1.0 if pref_occasion == item_occasion else 0.0


# 키(cm)에 대한 권장 총장(cm) 근사: 선형 모델. size_fit 계산용.
def _recommended_total_length(height_cm: float) -> float:
    return 0.30 * height_cm + 17.5


def size_fit_score(
    height_cm: float | None,
    size_chart: dict[str, Any] | None,
    tolerance_cm: float = 8.0,
) -> float | None:
    """사이즈 적합도 [0,1] 또는 None.

    키와 size_chart.total_length가 모두 있을 때만 계산한다. 없으면 None을
    반환하여 호출자가 A 집합에서 제외하도록 한다.
    권장 총장과의 차이를 허용 오차 대비 1에서 선형 감소시킨다.
    """
    if height_cm is None or not size_chart:
        return None
    total_length = size_chart.get("total_length")
    if total_length is None:
        return None
    diff = abs(float(total_length) - _recommended_total_length(float(height_cm)))
    return clamp01(1.0 - diff / tolerance_cm)


def component_scores(preferences: dict[str, Any], item: dict[str, Any]) -> dict[str, float]:
    """사용 가능한 항목만 담은 score_k [0,1] 맵을 반환한다.

    값이 None인 항목(입력 부족)은 제외한다.
    """
    scores: dict[str, float] = {}

    s = style_score(
        preferences.get("style"),
        item.get("style"),
        preferences.get("style_embedding"),
        item.get("embedding"),
    )
    if preferences.get("style") is not None or (
        preferences.get("style_embedding") and item.get("embedding")
    ):
        scores["style"] = s

    if preferences.get("color") is not None:
        scores["color"] = color_score(preferences.get("color"), item.get("color"))
    if preferences.get("fit") is not None:
        scores["fit"] = fit_score(preferences.get("fit"), item.get("fit"))
    if preferences.get("occasion") is not None:
        scores["occasion"] = occasion_score(
            preferences.get("occasion"), item.get("occasion")
        )

    size = size_fit_score(preferences.get("height"), item.get("size_chart"))
    if size is not None:
        scores["size_fit"] = size

    return scores


def match_score(
    comp_scores: dict[str, float], weights: dict[str, float]
) -> float:
    """사용된 항목의 가중합을 사용 가중치 합으로 재정규화하여 0~100으로 반환.

    comp_scores가 비면 ValueError (입력 부족).
    """
    if not comp_scores:
        raise ValueError("no usable preference components")
    used = {k: weights[k] for k in comp_scores if k in weights}
    denom = sum(used.values())
    if denom == 0.0:
        raise ValueError("used weights sum to zero")
    numer = sum(weights[k] * comp_scores[k] for k in used)
    return 100.0 * numer / denom
