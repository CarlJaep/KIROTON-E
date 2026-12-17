# AI Recommendation (Member 1)

선호도 기반 의류 추천 모듈. Backend는 공개 함수 `recommend_clothes`만 호출한다.

## 공개 Interface

```python
from ai.recommendation import recommend_clothes

results = recommend_clothes(preferences: dict, top_k: int = 5) -> list[dict]
```

- 입력 `preferences`: `category`(필수), `color`/`style`/`fit`/`occasion`/`height`(선택). 자세한 타입은 `contracts/types.md`.
- 출력: `match_score` 내림차순 목록(최대 top_k). 각 항목에 `id, name, category, image_url, rank, match_score, score, component_scores, reasons`.
- 후보가 없으면 빈 목록을 반환한다.

## 점수 계산

```
Match = 100 * Σ_{k∈A} w_k * score_k / Σ_{k∈A} w_k
A ⊆ {style, color, fit, occasion, size_fit}
```

- 가중치: `contracts/weights.json` (style .30, color .25, fit .15, occasion .15, size_fit .15).
- 입력이 없는 항목은 A에서 제외하고 사용된 가중치 합으로 재정규화한다.
- `size_fit`는 `height`와 의류 `size_chart`가 모두 있을 때만 포함한다.
- `style`은 임베딩(`preferences.style_embedding` + 의류 `embedding`)이 있으면 Cosine Similarity, 없으면 메타데이터 일치로 계산한다(Baseline).

## 실행

```powershell
# 데모
python ai/recommendation/demo.py

# 테스트 (hypothesis 미설치 시 Property 테스트는 건너뜀)
pip install -r ai/recommendation/requirements.txt
python -m pytest ai/recommendation/tests -q
```

## 데이터

`data/clothes/catalog.json` (반팔 티셔츠 10개). 항목 추가로 확장한다. 상품 이미지와 생성 GLB는 Git에 올리지 않는다(`.gitignore`).

## 단계

- Stage 1 Baseline: 메타데이터 기반 (현재, 외부 모델 불필요).
- Stage 2 CLIP 임베딩: `embedding` 필드와 `style_embedding`을 채우면 style 항이 Cosine Similarity로 자동 전환된다. 코드 변경 불필요.
