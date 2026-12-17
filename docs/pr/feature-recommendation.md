# PR: feat(recommendation) — 메타데이터 기반 의류 추천 Baseline

base: `main` ← compare: `feature/recommendation`

## 요약

Backend가 호출하는 공개 함수 `recommend_clothes(preferences, top_k=5)`를 구현했다. 외부 모델 없이 표준 라이브러리만으로 동작하는 Stage 1 Baseline이며, CLIP 임베딩(Stage 2)을 사전 계산해 채우면 코드 변경 없이 style 항이 Cosine Similarity로 전환된다.

## 변경 내용

- `ai/recommendation/` — 공개 `recommend_clothes`, 점수 계산(`scoring.py`), 이유 생성(`reasons.py`), 데모, 테스트, Stage 2 임베딩 스크립트(`embed_catalog.py`)
- `contracts/weights.json` — 추천 가중치(style .30, color .25, fit .15, occasion .15, size_fit .15)
- `contracts/types.md` — Preferences/Clothing/Recommendation 공통 타입, height 단위 주의(cm)
- `data/clothes/catalog.json` — 반팔 티셔츠 10종

## 점수식

```
Match = 100 * Σ_{k∈A} w_k·score_k / Σ_{k∈A} w_k,  A ⊆ {style, color, fit, occasion, size_fit}
```

입력이 없는 항목은 A에서 제외하고 사용된 가중치 합으로 재정규화한다. `size_fit`는 키(cm)와 의류 `size_chart`가 모두 있을 때만 포함한다. 점수는 0~100 선호 적합도이며 외모·신체 평가가 아니다. 모델을 학습하지 않는다.

## 검증

- 단위/Property: `pytest` 10 passed (정렬·범위·재정규화·멱등), 의존성 없는 smoke `checks=9732 fails=0`
- Backend 연동: `feature/backend`와 결합해 `FITMIRROR_RECOMMEND=real`로 실행 → `/api/health` recommend=real, `/api/recommend` 200·`is_mock:false`·5개·빈 결과 `[]` 확인 (Backend 코드는 수정하지 않음)

## 호환성 메모

- `/api/recommend`의 `height`는 cm(예 175), `/api/body`의 `height`는 미터(예 1.75). `contracts/types.md`에 명시.
- Backend 레지스트리가 `("ai.recommendation", "recommend_clothes")`와 `data/clothes/catalog.json`을 참조하므로, 이 PR 병합 시 Backend가 fallback 샘플 대신 실제 catalog를 사용한다.

## 리뷰 포인트

- 가중치 기본값과 `size_fit` 허용 오차(±8cm) 적절성
- catalog 10종의 스타일/색상 분포
