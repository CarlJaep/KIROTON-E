"""추천 Baseline 수동 실행 데모.

실행 (저장소 루트에서):
    python ai/recommendation/demo.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ai.recommendation import recommend_clothes  # noqa: E402


def main() -> None:
    preferences = {
        "category": "short_sleeve_tee",
        "color": "black",
        "style": "street",
        "fit": "oversized",
        "occasion": "daily",
        "height": 178,
    }
    results = recommend_clothes(preferences, top_k=5)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
