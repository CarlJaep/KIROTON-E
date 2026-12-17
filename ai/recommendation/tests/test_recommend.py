"""추천 모듈 예시 테스트 + Property-Based Test.

실행:
    cd ai/recommendation 없이 저장소 루트에서
    python -m pytest ai/recommendation/tests -q
hypothesis가 없으면 Property 테스트는 자동으로 건너뛴다.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# 저장소 루트를 import 경로에 추가
_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ai.recommendation import recommend_clothes, load_catalog, load_weights  # noqa: E402
from ai.recommendation.scoring import match_score, component_scores  # noqa: E402

CATALOG = load_catalog()
WEIGHTS = load_weights()


# ----- 예시 테스트 -----

def test_returns_at_most_top_k():
    prefs = {"category": "short_sleeve_tee", "color": "white", "style": "casual"}
    out = recommend_clothes(prefs, top_k=3)
    assert len(out) <= 3


def test_ranks_are_sequential_and_sorted():
    prefs = {"category": "short_sleeve_tee", "color": "black", "style": "street", "fit": "oversized"}
    out = recommend_clothes(prefs, top_k=5)
    assert [r["rank"] for r in out] == list(range(1, len(out) + 1))
    scores = [r["match_score"] for r in out]
    assert scores == sorted(scores, reverse=True)


def test_reasons_only_from_used_components():
    # color만 제공하면 color 이유만 나와야 한다 (style/fit/occasion 미사용).
    prefs = {"category": "short_sleeve_tee", "color": "white"}
    out = recommend_clothes(prefs, top_k=5)
    top = out[0]
    assert "color" in top["component_scores"]
    assert "style" not in top["component_scores"]
    assert "fit" not in top["component_scores"]


def test_empty_when_no_candidates():
    prefs = {"category": "no_such_category", "color": "white"}
    assert recommend_clothes(prefs, top_k=5) == []


def test_deterministic():
    prefs = {"category": "short_sleeve_tee", "color": "navy", "style": "casual", "fit": "regular"}
    a = recommend_clothes(prefs, top_k=5)
    b = recommend_clothes(prefs, top_k=5)
    assert [r["id"] for r in a] == [r["id"] for r in b]
    assert [r["match_score"] for r in a] == [r["match_score"] for r in b]


def test_size_fit_included_only_with_height_and_chart():
    with_h = {"category": "short_sleeve_tee", "fit": "regular", "height": 175}
    out = recommend_clothes(with_h, top_k=5)
    assert any("size_fit" in r["component_scores"] for r in out)

    without_h = {"category": "short_sleeve_tee", "fit": "regular"}
    out2 = recommend_clothes(without_h, top_k=5)
    assert all("size_fit" not in r["component_scores"] for r in out2)


# ----- Property-Based Test (hypothesis) -----

hypothesis = pytest.importorskip("hypothesis")
from hypothesis import given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

_colors = ["white", "black", "navy", "olive", "gray", "beige", "red", "blue", "charcoal"]
_styles = ["casual", "street", "minimal", "sporty", "formal"]
_fits = ["regular", "slim", "oversized"]
_occasions = ["daily", "sport", "work"]

_pref_strategy = st.fixed_dictionaries(
    {"category": st.just("short_sleeve_tee")},
    optional={
        "color": st.sampled_from(_colors),
        "style": st.sampled_from(_styles),
        "fit": st.sampled_from(_fits),
        "occasion": st.sampled_from(_occasions),
        "height": st.integers(min_value=150, max_value=195),
    },
)


@settings(max_examples=150)
@given(prefs=_pref_strategy, top_k=st.integers(min_value=1, max_value=8))
def test_property_sorted_and_ranked(prefs, top_k):
    # Property 1: 내림차순 정렬 + rank 연속 + 길이 제한
    out = recommend_clothes(prefs, top_k=top_k)
    assert len(out) <= top_k
    scores = [r["match_score"] for r in out]
    assert scores == sorted(scores, reverse=True)
    assert [r["rank"] for r in out] == list(range(1, len(out) + 1))


@settings(max_examples=150)
@given(prefs=_pref_strategy, top_k=st.integers(min_value=1, max_value=8))
def test_property_score_range(prefs, top_k):
    # Property 2: match_score와 component_scores 모두 0~100
    out = recommend_clothes(prefs, top_k=top_k)
    for r in out:
        assert 0.0 <= r["match_score"] <= 100.0
        for v in r["component_scores"].values():
            assert 0.0 <= v <= 100.0


@settings(max_examples=150)
@given(prefs=_pref_strategy)
def test_property_renormalization(prefs):
    # Property 3: 사용된 항목의 가중치 합이 분모. 결과 0~100.
    for item in CATALOG:
        comp = component_scores(prefs, item)
        if not comp:
            continue
        total = match_score(comp, WEIGHTS)
        assert 0.0 <= total <= 100.0
        # 재정규화 식과 동일한지 직접 검산
        used = {k: WEIGHTS[k] for k in comp}
        expected = 100.0 * sum(WEIGHTS[k] * comp[k] for k in comp) / sum(used.values())
        assert abs(total - expected) < 1e-9


@settings(max_examples=100)
@given(prefs=_pref_strategy, top_k=st.integers(min_value=1, max_value=8))
def test_property_deterministic(prefs, top_k):
    # Property 4: 멱등
    a = recommend_clothes(prefs, top_k=top_k)
    b = recommend_clothes(prefs, top_k=top_k)
    assert [r["id"] for r in a] == [r["id"] for r in b]
    assert [r["match_score"] for r in a] == [r["match_score"] for r in b]
