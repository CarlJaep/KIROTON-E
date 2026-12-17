"""추천 이유 생성. 실제 점수 계산에 사용된 항목(component_scores)만 설명한다."""
from __future__ import annotations

from typing import Any

# 부분 점수 이상일 때만 이유로 노출할 임계값
_REASON_THRESHOLD = 0.5


def build_reasons(
    preferences: dict[str, Any],
    item: dict[str, Any],
    comp_scores: dict[str, float],
) -> list[str]:
    """comp_scores에 포함된 항목에 대해서만 한국어 이유를 만든다."""
    reasons: list[str] = []

    if comp_scores.get("style", 0.0) >= _REASON_THRESHOLD:
        reasons.append(f"선택한 '{item.get('style')}' 스타일과 유사")
    if comp_scores.get("color", 0.0) >= _REASON_THRESHOLD:
        reasons.append(f"선호하는 '{item.get('color')}' 색상")
    if comp_scores.get("fit", 0.0) >= _REASON_THRESHOLD:
        reasons.append(f"원하는 '{item.get('fit')}' 핏")
    if comp_scores.get("occasion", 0.0) >= _REASON_THRESHOLD:
        reasons.append(f"'{item.get('occasion')}' 상황에 적합")
    if comp_scores.get("size_fit", 0.0) >= _REASON_THRESHOLD:
        height = preferences.get("height")
        height_txt = f"{height:g}" if isinstance(height, (int, float)) else str(height)
        reasons.append(f"키 {height_txt}cm에 총장이 적합")

    if not reasons:
        reasons.append("선호 조건과 부분적으로 일치")
    return reasons
