"""의존성 없이 돌아가는 스모크 체크 (pytest/hypothesis 불필요).

실행 (저장소 루트에서):
    python ai/recommendation/tests/smoke.py
정식 Property-Based Test는 test_recommend.py (pytest + hypothesis)에 있다.
이 스크립트는 환경에 pytest가 없을 때 핵심 불변식을 빠르게 확인한다.
"""
from __future__ import annotations

import itertools
import random
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ai.recommendation import recommend_clothes, load_catalog, load_weights
from ai.recommendation.scoring import component_scores, match_score

CATALOG = load_catalog()
WEIGHTS = load_weights()

colors = ["white", "black", "navy", "olive", "gray", "beige", "red", "blue", "charcoal"]
styles = ["casual", "street", "minimal", "sporty", "formal"]
fits = ["regular", "slim", "oversized"]
occasions = ["daily", "sport", "work"]

checks = 0
fails = 0


def check(cond: bool, msg: str) -> None:
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print(f"FAIL: {msg}")


def random_prefs(rng: random.Random) -> dict:
    prefs = {"category": "short_sleeve_tee"}
    if rng.random() < 0.7:
        prefs["color"] = rng.choice(colors)
    if rng.random() < 0.7:
        prefs["style"] = rng.choice(styles)
    if rng.random() < 0.7:
        prefs["fit"] = rng.choice(fits)
    if rng.random() < 0.7:
        prefs["occasion"] = rng.choice(occasions)
    if rng.random() < 0.5:
        prefs["height"] = rng.randint(150, 195)
    return prefs


def main() -> int:
    rng = random.Random(1234)

    # 고정 예시
    check(recommend_clothes({"category": "none"}, 5) == [], "no candidate -> empty")
    check(recommend_clothes({"category": "short_sleeve_tee", "color": "white"}, 0) == [], "top_k=0 -> empty")

    for _ in range(400):
        prefs = random_prefs(rng)
        top_k = rng.randint(1, 8)
        out = recommend_clothes(prefs, top_k=top_k)

        # Property 1: 길이, 내림차순, rank 연속
        check(len(out) <= top_k, f"len<=top_k {prefs} {top_k}")
        scores = [r["match_score"] for r in out]
        check(scores == sorted(scores, reverse=True), f"sorted {prefs}")
        check([r["rank"] for r in out] == list(range(1, len(out) + 1)), f"rank seq {prefs}")

        # Property 2: 범위
        for r in out:
            check(0.0 <= r["match_score"] <= 100.0, f"score range {r['id']}")
            for v in r["component_scores"].values():
                check(0.0 <= v <= 100.0, f"component range {r['id']}")

        # Property 4: 멱등
        out2 = recommend_clothes(prefs, top_k=top_k)
        check([r["id"] for r in out] == [r["id"] for r in out2], f"deterministic {prefs}")

        # size_fit은 height+size_chart가 모두 있을 때만
        if "height" not in prefs:
            check(all("size_fit" not in r["component_scores"] for r in out), "no size_fit without height")

    # Property 3: 재정규화 검산
    for prefs in [
        {"category": "short_sleeve_tee", "color": "white"},
        {"category": "short_sleeve_tee", "style": "casual", "fit": "slim"},
        {"category": "short_sleeve_tee", "height": 170, "occasion": "work"},
    ]:
        for item in CATALOG:
            comp = component_scores(prefs, item)
            if not comp:
                continue
            total = match_score(comp, WEIGHTS)
            used = {k: WEIGHTS[k] for k in comp}
            expected = 100.0 * sum(WEIGHTS[k] * comp[k] for k in comp) / sum(used.values())
            check(abs(total - expected) < 1e-9, f"renorm {prefs} {item['id']}")

    print(f"\nchecks={checks} fails={fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
