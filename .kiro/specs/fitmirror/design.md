# Design Document

## Overview

FitMirror는 사용자의 전신 사진으로 3D 인체 모델을 만들고, 반팔 티셔츠 상품 이미지와 사이즈 정보로 만든 3D 의류 모델을 같은 좌표계에서 입혀 브라우저에서 회전하며 확인하는 단일 페이지 웹 애플리케이션이다. 선호도 기반 추천 TOP 5를 제공하고, 추천 의류를 바로 3D 착장에 적용한다.

3D 생성은 저장소에 이미 있는 도구 `tools/outfit-3d`(Outfit_Tool)가 담당한다. 이 문서는 **새 생성 모델을 설계하지 않고**, Outfit_Tool의 입력·출력 Interface와 웹 연동(Adapter, API, 좌표계 통일, Mock/Real 교체)만 정의한다. 실제 구현은 하지 않는다.

### 설계 원칙

- 5명이 **3시간 이내**에 통합하는 것을 최우선으로 한다. 기능과 테스트를 최소화하고 실제 작동과 모듈 통합을 우선한다.
- 명시적 데모 모드에는 사전 생성 GLB를 사용한다. 실제 모드에서는 인체와 의류를 같은 사진 기반 체형으로 생성하고 실패 원인을 표시한다.
- 각 모듈(body/garment/recommend)은 Mock/Real을 **독립 환경변수**로 교체한다. Frontend는 Mock API만으로 전체 화면을 완성할 수 있다.
- Backend는 `.glb`를 정적 경로로 제공하고, Frontend의 Three.js 뷰어가 직접 렌더링한다. 서버는 3D 렌더링을 하지 않는다.

### 확인된 사실과 설계 제안의 구분

- **확인된 사실(최신 저장소 `origin/codex/starfall-3d`, 커밋 `08599f4`)**: `tools/outfit-3d/`에 Python 3.12 + Blender 5.0 기반 CPU 생성 도구가 있다. `generate.py` CLI가 `body.glb`, `tshirt.glb`, `outfit.glb`(미터 단위 glTF 좌표계, 같은 원점 정렬)와 `fit-report.json`, `glb-verification.json`을 만든다. `models/outfit-v1/`에 사전 생성 GLB 3개가 있다. 기반 메시는 CC0이다.
- **설계 제안**: 아래 Adapter, API, 디렉터리, 추천 알고리즘은 이 문서의 제안이며 구현 전까지 확정이 아니다. 성능 수치는 U1 검증 이후 확정한다.

## Key Decisions

| 결정 | 선택 | 근거 | 대안 |
|---|---|---|---|
| 3D 생성 | 기존 Outfit_Tool 재사용 (재작성 금지) | 담당자가 이미 구현·검증. 좌표계·단위·입구 검증 완료 | 새 생성 모델 조사: 범위에서 제외 |
| Backend↔생성 결합 | Body/Garment Adapter가 `generate.py`를 subprocess 호출하거나 사전 생성 GLB 반환 | 내부 구현을 감춰 병렬 개발 가능 | 코드 직접 import: Blender 의존으로 결합도↑ |
| 좌표계·단위 | Outfit_Tool의 미터 단위 glTF, 같은 원점 | 도구가 `body.glb`/`tshirt.glb` 정렬을 보장 | 자체 정렬 로직: 중복이라 불필요 |
| 크기 보정 | 사용자 키→`--height`, 총장→`--shirt-length` | 실제 크기·의류 간 사이즈 차이 반영 | 고정 크기: 사이즈 차이 손실 |
| 무거운 생성 | 사전 생성 + 실패 시 폴백 | 3시간·CPU·Blender 지연 위험 제거 | 전부 실시간 생성: 시연 리스크 |
| 착장 방식 | 공통 좌표계 정렬(도구 보장) | 추가 구현 없음 | Cloth Simulation: 제외 |
| Frontend | React + Vite + React Three Fiber + Tailwind | 빠른 셋업, 선언적 Three.js | 순수 Three.js: 보일러플레이트↑ |
| Backend | Python + FastAPI + Pydantic | 자동 OpenAPI, 생성 도구와 같은 언어 | Flask: 스키마 수작업 |
| 저장소 | JSON + 로컬 파일 | Database 금지, 데이터 5~10개 | SQLite: 불필요 |
| Mock/Real | 모듈별 독립 환경변수 | 모듈별 완성 속도 차이 흡수 | 단일 플래그: 독립 개발 저해 |

## Architecture

```mermaid
graph TD
  subgraph Browser
    UI[React UI]
    R3F[React Three Fiber Viewer]
  end
  subgraph Server[FastAPI Local Server]
    API[REST API Layer]
    STATIC[Static .glb / image files]
    REG[Provider Registry per-module Mock/Real]
  end
  subgraph Modules
    BODY[Body_Adapter]
    GAR[Garment_Adapter]
    REC[Recommendation_Module]
    CAT[Clothing_Catalog JSON]
  end
  subgraph Existing[tools/outfit-3d - 기존, 재작성 금지]
    TOOL[generate.py CLI + Blender]
    PRE[models/outfit-v1/*.glb]
  end
  UI -->|REST JSON / multipart| API
  R3F -->|GET .glb| STATIC
  API --> REG
  REG --> BODY
  REG --> GAR
  REG --> REC
  API --> CAT
  BODY -->|subprocess / 사전생성| TOOL
  BODY --> PRE
  GAR -->|subprocess / 사전생성| TOOL
  GAR --> PRE
  TOOL -->|writes| STATIC
```

### Module Dependency Diagram

```mermaid
graph LR
  FE[Frontend M2] -->|API contract| BE[Backend M3]
  BE -->|recommend_clothes| REC[Recommendation M1]
  BE -->|generate_body_model| BODY[Body_Adapter M4]
  BE -->|generate_garment_model| GAR[Garment_Adapter M5]
  BODY -->|CLI| TOOL[tools/outfit-3d 기존]
  GAR -->|CLI| TOOL
  REC --> CAT[catalog.json M1]
  GAR --> CAT
  FE -->|GET .glb| SF[(static files)]
  TOOL --> SF
```

모든 모듈 간 결합은 세 함수(`generate_body_model`, `generate_garment_model`, `recommend_clothes`)와 정적 `.glb` URL로만 이뤄진다. 한 모듈 내부 변경은 다른 모듈에 영향을 주지 않는다. Outfit_Tool은 Adapter 뒤에 숨겨 재작성 없이 호출만 한다.

### 책임 경계

| 경계 | 주 담당 | 협업 | 규칙 |
|---|---|---|---|
| 화면 vs 3D 뷰어 내부 | M2(Frontend) | M4 | 뷰어 Props는 M2, 두 GLB 로딩·카메라는 M2가 구현하되 좌표계는 M4가 검토 |
| 파일 관리 vs 인체 생성 호출 | M3(Backend) | M4 | 업로드·임시파일·subprocess 실행은 M3, 생성 도구 인자 매핑은 M4 |
| 추천 vs 의류 생성 | M1(Recommendation) | M5 | catalog 스키마는 M1 소유, 사전 생성 GLB는 M5 |
| Shared Schema 변경 | M1 승인 | 전원 합의 | contracts/ 변경은 같은 PR에서 API·Spec 동시 수정 |

## Project Directory Structure

기존 `tools/outfit-3d/`와 `models/`는 이동·수정하지 않는다. 제안 구조는 다음과 같다.

```text
KIROTON-E/
├── .kiro/specs/fitmirror/        # requirements.md, design.md, tasks.md (M1)
├── frontend/                     # React + Vite (M2)
│   └── src/{components, viewer, api, state}
├── backend/                      # FastAPI (M3)
│   └── app/{main.py, routers, schemas, providers, storage}
├── ai/recommendation/            # recommend_clothes (M1)
├── integration/
│   ├── body_adapter.py           # generate_body_model (M4) - outfit-3d 호출
│   └── garment_adapter.py        # generate_garment_model (M5) - outfit-3d 호출
├── contracts/                    # openapi.yaml, 타입, 예시 JSON, weights.json (M1)
├── tools/outfit-3d/              # 기존 3D 생성 도구 (유지, 재작성 금지)
├── models/                       # starfall-wanderer.glb, outfit-v1/ (유지)
├── data/
│   ├── clothes/catalog.json      # 의류 5~10개 (M1)
│   ├── clothes/images/           # 상품 이미지 (gitignore)
│   └── garments_glb/             # 사전 생성 의류 .glb (gitignore)
├── docs/
├── .env.example
├── .gitignore
└── README.md
```

| 디렉터리 | 목적 | 주 담당 | 수정 시 주의 |
|---|---|---|---|
| `contracts/` | API·타입·가중치 단일 출처 | M1 | 변경 시 전원 합의, Backend 스키마 동기화 |
| `frontend/` | 단일 페이지 UI, 3D 뷰어 | M2 | 뷰어 Props 변경 시 M4와 합의 |
| `backend/` | API, 파일, Provider 교체 | M3 | 모듈 함수 시그니처 고정 |
| `integration/` | Outfit_Tool 호출 Adapter | M4, M5 | 출력은 `.glb` 경로+메타로 통일 |
| `tools/outfit-3d/`, `models/` | 기존 자산 | M4 | 이동·삭제·재작성 금지 |

### Git에 포함되지 않는 자산의 공유 (Req 13.5)

- 모델 가중치(MediaPipe 등)는 Outfit_Tool이 최초 실행 시 자동 다운로드한다. 다운로드 절차를 `docs/setup.md`에 적는다.
- 사전 생성 `.glb`와 상품 이미지는 공유 드라이브 폴더(또는 Git LFS, U4에서 택일)로 배포하고, 경로 규칙과 체크섬을 `docs/assets.md`에 적는다.
- `.gitignore`: `generated/`, `data/clothes/images/`, `data/garments_glb/`, `backend/storage/tmp/`, 가중치, `.env`.

## Components and Interfaces

### Module Function Interfaces

세 함수가 모듈 간 유일한 코드 결합점이다. Mock과 Real은 동일 시그니처·반환 형식을 가진다.

```python
# integration/body_adapter.py  (M4) — tools/outfit-3d를 호출, 생성 알고리즘 재작성 금지
def generate_body_model(person_image_path: str | None, height_m: float | None) -> BodyResult:
    """사람 사진(+키) -> Outfit_Tool generate.py 호출 -> body.glb + 치수.
    person_image_path 가 None 이면 표준 아바타(--person 생략).
    height_m 은 --height(미터, 1.45~2.05)로 전달, None 이면 도구 기본 1.75.
    BodyResult = {
      "model_path": str,            # 생성/사전생성 body.glb 경로
      "measurements": {             # 단위 cm (도구 출력 m를 cm 환산)
        "height": float, "shoulder_width": float,
        "chest": float, "torso_length": float
      },
      "source": "generated" | "prebaked",   # 폴백 여부
      "elapsed_ms": int,
      "is_mock": bool
    }
    키 범위 밖/사람 미검출/도구 실패 시 BodyError(code, message).
    """

# integration/garment_adapter.py  (M5) — tools/outfit-3d를 호출
def generate_garment_model(clothing_image_path: str, size_chart: dict | None) -> GarmentResult:
    """반팔 티셔츠 이미지(+사이즈표) -> tshirt.glb.
    size_chart = {"total_length","shoulder_width","chest_width","sleeve_length"}  # cm, optional
    total_length(cm)->--shirt-length(m, 0.48~0.80) 로 전달. 없으면 도구 기본 0.64m.
    GarmentResult = {
      "model_path": str,
      "size_source": "chart" | "default",
      "elapsed_ms": int,
      "is_mock": bool
    }
    반팔 티셔츠가 아니면 GarmentError('unsupported_category').
    총장 범위 밖이면 GarmentError('size_out_of_range').
    """

# ai/recommendation/__init__.py  (M1)
def recommend_clothes(preferences: dict, top_k: int = 5) -> list[dict]:
    """선호도(+선택적 키) -> 추천 목록 (Match_Score 내림차순, 최대 top_k).
    각 항목: {
      "id","name","category","image_path","rank",
      "match_score": float,                 # 0..100
      "component_scores": {...},             # 사용된 항목만, 각 0..100
      "reasons": [str, ...]
    }
    후보 없으면 [].
    """
```

좌표계·단위 통일 규칙: Outfit_Tool은 미터 단위 glTF를 출력한다. Adapter는 `measurements`를 cm로 환산해 Backend·추천과 단위를 맞추고, Viewer는 `.glb`를 미터 단위 그대로 로드한다(Req 2, 3, 4.4).

### Frontend Components

```mermaid
graph TD
  App --> ImageInputSection
  App --> TryOnButton
  App --> FittingResultSection
  App --> PreferenceForm
  App --> RecommendationSection
  ImageInputSection --> GarmentPicker
  ImageInputSection --> PhotoUploader
  FittingResultSection --> FittingViewer3D
  RecommendationSection --> RecommendationCard
```

- `ImageInputSection`: 왼쪽 의류(카탈로그 선택 또는 반팔 업로드), 오른쪽 사용자 사진. 미리보기·교체·삭제(Req 1).
- `FittingViewer3D`: React Three Fiber. `body.glb`+`tshirt.glb`를 같은 원점에서 로드, OrbitControls로 회전·줌·리셋(Req 4).
- `RecommendationSection`: 추천 카드, 착장 적용 버튼(Req 8).
- 모든 비동기 영역은 `status: idle|loading|success|empty|error` 상태 머신을 가진다(Req 12).
- `is_mock`이 참이면 결과 영역에 "데모 결과" 배지(Req 10.4).

### Backend API

| Method | Endpoint | 담당 | Request | Response |
|---|---|---|---|---|
| GET | `/api/health` | M3 | - | `{status, providers:{body,garment,recommend:"mock"|"real"}}` |
| GET | `/api/clothes?category=` | M3/M1 | query | `[Clothing]` |
| POST | `/api/body` | M3/M4 | multipart `photo?`, `side_photos?` (최대 2), `back_photo?`, `height?` | `BodyResponse` |
| POST | `/api/garment` | M3/M5 | `{catalog_id}` 또는 multipart `image` / `catalog_id`, `size_chart?`, `body_photo?`, `side_photos?`, `back_photo?`, `height?` | `GarmentResponse` |
| POST | `/api/recommend` | M3/M1 | `Preferences` | `{items:[Recommendation], is_mock}` |
| POST | `/api/reset` | M3 | `{client_id}` | `{deleted:true}` |
| GET | `/static/{path}` | M3 | - | `.glb` / 이미지 바이너리 |

Avatar 전용 API는 두지 않는다. Frontend가 `.glb`를 직접 렌더링한다(Req 9).

#### 예시 JSON

```jsonc
// POST /api/body  (multipart photo + height=1.75) -> 200
{
  "model_url": "/static/body/9f3.glb",
  "measurements": {"height":175.0,"shoulder_width":44.0,"chest":96.0,"torso_length":62.0},
  "source": "generated", "elapsed_ms": 42000, "is_mock": false
}

// POST /api/garment {"catalog_id":"ts_001"} -> 200
{ "model_url":"/static/garments/ts_001.glb",
  "size_source":"chart","is_mock":false,"source":"catalog","fallback_reason":null }

// POST /api/recommend  (preferences with height) -> 200
{ "items":[
    {"id":"ts_007","name":"Basic Cotton Tee","category":"short_sleeve_tee",
     "image_url":"/static/clothes/ts_007.jpg","rank":1,"match_score":87.4,
     "component_scores":{"style":90,"color":82,"fit":88,"occasion":85,"size_fit":84},
     "reasons":["선호 스타일 'casual' 일치","선호 색상 'white' 일치","키 175cm에 총장 적합"]}
  ], "is_mock": false }

// Error (any) -> 4xx/5xx
{ "code":"unsupported_category", "message":"반팔 티셔츠만 지원합니다." }
```

### 비동기 처리 방식

3시간 일정상 메시지 큐를 쓰지 않는다. `POST /api/body`와 맞춤 의류 요청은 동기 처리하며 Frontend가 경과 시간을 표시한다. 정면과 선택적인 양측면·후면으로 체형을 추정하고, 의류 요청에도 같은 인체 사진과 키를 전달해 동일한 메시 기반으로 착용시킨다. 인체/의류 사진 및 중간 분석 파일은 각 요청 뒤 삭제한다. 실제 의류 생성 실패 시 502 `garment_generation_failed`를 반환하며 명시적 데모 모드에서는 사전 생성 GLB를 사용한다. 인체 폴백은 `source`와 `fallback_reason`으로 표시한다.

## Data Models

### Clothing (catalog.json 항목)

```jsonc
{
  "id": "ts_001",
  "name": "Basic Cotton Tee",
  "category": "short_sleeve_tee",
  "color": "white",
  "style": "casual",
  "fit": "regular",
  "occasion": "daily",                  // 추가 필드 (Req 5.2)
  "image_path": "data/clothes/images/ts_001.jpg",
  "glb_path": "data/garments_glb/ts_001.glb",   // 사전 생성
  "size_chart": {"total_length":70,"shoulder_width":46,"chest_width":52,"sleeve_length":22}, // cm
  "embedding": [/* float[] 사전계산, optional */],
  "source_url": "https://...",
  "license_note": "demo-only, 출처 표기"
}
```

필수: `id,name,category,color,style,fit,occasion,image_path,source_url,license_note`. 선택: `glb_path,size_chart,embedding`. 초기 5~10개, `catalog.json`에 항목 추가로 확장(Req 5.1).

### Preferences

```jsonc
{ "category":"short_sleeve_tee", "color":"white", "style":"casual",
  "fit":"regular", "occasion":"daily", "height": 175 /* optional, cm */ }
```

### Body_Measurements / Size_Chart

위 함수 Interface 참조. 착장 정렬·크기 보정에만 쓰고 로그에 남기지 않는다(Req 11.6). 단위는 추천·API에서 cm, Outfit_Tool CLI에서 m.

## AI Recommendation Algorithm

`minus31/productRecommend`의 접근(이미지 Descriptor + 유사도)을 참고해, 사전학습 이미지 Embedding과 명시적 선호도 가중합을 쓴다. 학습은 하지 않는다(Req 7.10). 기존 선호도 기반 알고리즘을 유지하면서 사이즈 적합도 항을 선택적으로 더한다.

```
사용 가능한 항 집합 A ⊆ {style, color, fit, occasion, size_fit}
Match(u, c) = 100 * ( Σ_{k∈A} w_k * score_k(u, c) ) / ( Σ_{k∈A} w_k )
```

- `score_k ∈ [0,1]`. `style`은 선호 스타일·의류 임베딩 Cosine Similarity((cos+1)/2로 0~1), `color`는 색상 일치/유사도, `fit`·`occasion`은 선호값 일치(1)/불일치(0).
- `size_fit`는 사용자 키·치수와 의류 Size_Chart가 **모두 존재할 때만** 집합 A에 포함한다(Req 7.6). 총장·어깨·가슴 차이를 허용 오차 대비 1에서 선형 감소시킨 값.
- 기본 가중치(`contracts/weights.json`): style 0.30, color 0.25, fit 0.15, occasion 0.15, size_fit 0.15 (전체 합 1).
- 입력·정보가 부족한 항은 A에서 빼고 **사용된 가중치 합으로 재정규화**한다(Req 7.7). A가 공집합이면 입력 부족 오류로 처리한다.
- `component_scores`와 `reasons`는 **A에 포함된 항목만** 담는다(Req 7.9).

## 3D 생성·착장 파이프라인

```mermaid
sequenceDiagram
  participant U as User
  participant FE as Frontend
  participant BE as Backend
  participant BODY as Body_Adapter
  participant TOOL as tools/outfit-3d
  participant GAR as Garment(prebaked)
  U->>FE: 사진(+키) 업로드, 의류 선택
  U->>FE: 착장 확인해 보기
  FE->>BE: POST /api/body (photo, side_photos, back_photo, height)
  BE->>BODY: generate_body_model(path, height)
  BODY->>TOOL: generate.py --person --height --output
  TOOL-->>BODY: body.glb + 치수 (미터 glTF)
  BODY-->>BE: model_url + measurements(cm)
  BE-->>FE: model_url + measurements
  FE->>BE: POST /api/garment (image/catalog_id, 같은 인체 사진, height)
  BE->>GAR: 사진 기반 3D 의류 생성 및 인체 맞춤
  GAR-->>BE: model_url
  BE-->>FE: model_url
  FE->>FE: body.glb+tshirt.glb 같은 원점 로드·렌더링
```

### Recommendation Sequence

```mermaid
sequenceDiagram
  participant FE as Frontend
  participant BE as Backend
  participant REC as Recommendation_Module
  FE->>BE: POST /api/recommend (preferences + optional height)
  BE->>REC: recommend_clothes(preferences, 5)
  REC->>REC: 사용 항 집합 결정, 가중합, 재정규화
  REC-->>BE: 정렬된 items (<=5)
  BE-->>FE: items + is_mock
  FE->>FE: 카드 표시, 착장 적용 버튼
```

## Mock 구현 전략

- Provider 레지스트리가 `FITMIRROR_BODY`, `FITMIRROR_GARMENT`, `FITMIRROR_RECOMMEND` 환경변수로 **모듈별 독립** 교체(Req 10.1). 값은 `mock` 또는 `real`.
- Mock은 사전 생성 `models/outfit-v1/*.glb`와 고정 추천 목록을 반환하고 `is_mock:true`를 붙인다(Req 10.3).
- Frontend는 `is_mock`이 참이면 "데모 결과" 배지를 표시(Req 10.4).

## 개인정보 수명 주기

- 사용자 사진은 외부로 전송하지 않는다(Req 11.1). 업로드는 `backend/storage/tmp/{client_id}/`에만 저장.
- 인체 모델 생성 성공·실패 즉시 원본 사진 삭제(Req 11.3). `/api/reset`과 서버 시작 시 임시 파일 정리(Req 11.4~11.5).
- 로그에 사진 원본·치수 미기록(Req 11.6). 가중치·생성 GLB·상품 이미지·`.env`는 gitignore(Req 11.7).

## Error Handling

| 상황 | 모듈 | 응답 |
|---|---|---|
| 미지원 이미지 형식 | Frontend/Backend | 거부 + 메시지 (Req 1.2) |
| 키 범위 밖 | Body_Adapter | `height_out_of_range` 4xx (Req 2.5) |
| 사람 미검출/다수 | Body_Adapter | `BodyError('no_person'|'multiple_persons')` 4xx |
| Blender 없음/생성 실패 | Body_Adapter | 사전 생성 GLB 폴백, `source:"prebaked"` (Req 2.6) |
| 반팔 외 의류 | Garment_Adapter | `unsupported_category` 4xx (Req 3.6) |
| 총장 범위 밖 | Garment_Adapter | `size_out_of_range` 4xx (Req 3.3) |
| 모듈 예외 | Backend | 5xx + 사용자 메시지, 스택 비노출 (Req 9.9) |
| `.glb` 로드 실패 | Frontend | 오류 + 재시도 (Req 4.7) |

## Testing Strategy

3시간 일정이므로 테스트는 최소화한다(Req 13.1).

- **통합 테스트(주력, 1개)**: 사진→인체 생성/폴백→의류 조회→추천→착장 적용의 End-to-End 한 흐름.
- **스모크 테스트**: `/api/health`로 모듈별 Mock/Real 확인, 샘플 입력으로 Outfit_Tool 1회 실행 가능성(U1).
- **컴포넌트 테스트(소수)**: 업로드 미리보기/교체/삭제, 버튼 활성화, 상태 머신(Req 1, 4.1, 12).
- **Property-Based Test**: 아래 순수 함수(추천 점수·정렬·재정규화)에만 적용한다. 라이브러리는 Python `hypothesis`, 각 속성 최소 100회 반복. 그 외(UI 렌더링, 파일 삭제, Blender 실행, API 상태)는 부작용·통합 성격이라 예시·통합·스모크로만 검증한다.

## Correctness Properties

### Property 1: 추천 정렬 불변식
모든 유효한 `preferences`와 `top_k`에 대해, `recommend_clothes`가 반환한 목록은 `match_score` 내림차순이고, `rank`는 1부터 연속하며, 길이는 `min(top_k, 후보 수)` 이하이다.
**Validates: Requirements 7.1, 7.2, 7.3**

### Property 2: 점수 범위 불변식
모든 유효한 입력에 대해, 반환된 각 항목의 `match_score`와 모든 `component_scores` 값은 0 이상 100 이하이다.
**Validates: Requirements 7.8**

### Property 3: 가중치 재정규화 불변식
사용 가능한 항 집합 A가 비어 있지 않은 한, 임의의 선호·치수 항목이 누락되어도 Match_Score는 A에 든 항목만으로 계산되고, 분모는 A의 가중치 합이며, 결과는 0~100 범위를 유지한다. 모든 항이 존재할 때와 동일한 공식을 따른다.
**Validates: Requirements 7.5, 7.6, 7.7**

### Property 4: 추천 결정성(멱등) 불변식
동일한 `preferences`와 `top_k`로 여러 번 호출해도 반환되는 id 순서와 점수가 동일하다.
**Validates: Requirements 7.12**

### Property 5: 사이즈 보정 전달 불변식
Garment_Adapter에 넘어온 `size_chart.total_length`(cm)가 서로 다른 두 값은, 범위(48~80cm) 안에서 서로 다른 `--shirt-length`(m)로 매핑되어 CLI 인자에 전달된다(단조·단사 매핑). 범위를 벗어나면 `size_out_of_range`로 거부된다.
**Validates: Requirements 3.2, 3.3, 3.5**

나머지 수용 기준(UI, 파일, 외부 도구 실행, API 상태 코드)은 Property-Based Test 대상에서 제외하고 예시·통합·스모크 테스트로 검증한다.

## 과학·공학 융합 요소 매핑

| 분야 | 사용 위치 | 역할 |
|---|---|---|
| Computer Vision | Outfit_Tool(`analyze_images.py`) | MediaPipe 상체 비율 추정, 의류 영역 분할·원단 텍스처 |
| 이미지 Embedding | Recommendation_Module | 사전학습 특징으로 스타일 유사도 |
| 수학(선형대수) | 추천·좌표 | Cosine Similarity, 미터 단위 좌표 변환, 정규화, 가중 최적화 |
| 컴퓨터 그래픽스 | Outfit_Tool(`build_outfit.py`), Fitting_Viewer | 메시 변형, 충돌 보정, Texture Mapping, 렌더링 |
| 시스템 공학 | Backend, Adapter, 통합 | 모듈 Interface, subprocess 연동, 파일·세션 관리 |

실시간 Cloth Simulation·리깅은 구현하지 않으며, 착장은 Outfit_Tool의 공통 좌표계 정렬과 기하 보정으로 설명한다(Req 4.8). 미구현 물리 요소를 구현된 기술로 표시하지 않는다.

## 기술적 위험과 대안

| 위험 | 영향 | 대안 |
|---|---|---|
| Blender 5.0/CPU 생성이 Iris Xe 장비에서 느림 (U1) | 실시간 인체 생성 지연 | 사전 생성 GLB 폴백(Req 2.6), 개발 초반 1회 측정(Req 2.7) |
| Blender 미설치·버전 불일치 | 생성 실패 | `source:"prebaked"` 폴백, 셋업 문서화(Req 13.7) |
| 3시간 초과 | 미완성 | 사전 생성 중심, 모듈별 Mock로 병렬화, 마지막엔 Mock로라도 시연 |
| 상품 이미지·사이즈표 사용 범위 불명확 (U3) | 데이터 제약 | 5~10개 소량·출처 표기, 공개 배포 전 약관 확인 |
| 비(非)Git 자산 공유 혼선 (U4) | 팀 간 불일치 | 공유 드라이브 또는 LFS 택일, `docs/assets.md`에 경로·체크섬 |

## 5인 역할 분담

- **M1** Team Leader / Recommendation: contracts, catalog.json(5~10개), weights.json, `recommend_clothes`, 통합·리뷰.
- **M2** Frontend: 단일 페이지 UI, Three.js 뷰어(두 GLB 로딩), API client, 상태 머신, 데모 배지.
- **M3** Backend: FastAPI, 라우터, 모듈별 Provider 레지스트리, subprocess 실행, 파일·임시데이터 관리.
- **M4** Body_Adapter: `generate_body_model`, `tools/outfit-3d` CLI 매핑(키 보정·폴백), 기존 자산 관리.
- **M5** Garment_Adapter: `generate_garment_model`, 사전 생성 파이프라인, 사이즈 매핑, 뷰어 좌표 정렬 검토.
