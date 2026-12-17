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

Python 3.12 (검증: 3.12.1). Baseline은 표준 라이브러리만 쓴다.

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
- Stage 2 CLIP 임베딩: 아래 스크립트로 `catalog.json`의 `embedding`을 채우고 호출 시 `preferences["style_embedding"]`을 넘기면 style 항이 Cosine Similarity로 자동 전환된다. 모듈 코드는 그대로다.

```powershell
# 1) 의류 임베딩 사전 계산 (CLIP 설치 필요, 가중치는 Git에 올리지 않음)
pip install torch open-clip-torch pillow
python ai/recommendation/embed_catalog.py          # catalog.json 갱신
python ai/recommendation/embed_catalog.py --dry-run # 저장 없이 미리보기

# 2) 런타임에 선호 스타일 텍스트를 임베딩해 전달
#    from ai.recommendation.embed_catalog import encode_style_text
#    prefs["style_embedding"] = encode_style_text("minimal navy tee")
#    recommend_clothes(prefs, top_k=5)
```

CLIP 미설치 시 `embed_catalog.py`는 안내 후 종료하고, Baseline은 영향받지 않는다.
