# 시연 문서: 실제 연동 기능과 데모 기능 (Req 10.5)

기준: `origin/main` 3345fc1 + Backend 검증. 상태가 바뀌면 이 표를 먼저 고친다. `/api/health`의 `providers`와 각 응답의 `is_mock`이 화면에 "데모 결과"로 표시되는 기준이다.

## 현재 상태

| 기능 | 모듈 | 상태 | 시연 시 표시 |
|---|---|---|---|
| 의류 목록 `/api/clothes` | `data/clothes/catalog.json` (M1) | 실제 데이터. 상품 이미지 파일은 Git 밖이라 공유 드라이브 배포 필요 | 실제 |
| 추천 `/api/recommend` | `ai/recommendation` (M1) | **실제 연동 확인** (`FITMIRROR_RECOMMEND=real`, `is_mock:false`, 최대 5개) | 실제 |
| 인체 모델 `/api/body` | `integration/body_adapter.py` (M4) | 어댑터 연동 확인. Blender 5.0과 `tools/outfit-3d/.venv`가 없으면 사전 생성 `body.glb`로 폴백 (`source:"prebaked"`, `fallback_reason` 채워짐) | Blender 있음: 실제 / 없음: 폴백 |
| 의류 모델 `/api/garment` | `integration/garment_adapter.py` (M5) | **어댑터 없음.** Mock이 `models/outfit-v1/tshirt.glb` 반환 | 데모 (`is_mock:true`) |
| 초기화 `/api/reset`, 시작 시 임시 파일 삭제 | Backend (M3) | 실제 | 실제 |
| 3D 뷰어 | Frontend (M2) | 실제 (GLB 직접 렌더링) | 실제 |

## 한계 (구현된 기능으로 표시하지 않는다)
- 어깨너비·가슴둘레·상체 길이: Outfit_Tool은 비율만 계산한다. 값은 키 기반 추정치이거나 `null`이다.
- 사진 속 사람이 여러 명인지 구분하지 않는다 (`multiple_persons` 미지원).
- 반팔 티셔츠 외 의류, 천 시뮬레이션, 리깅은 없다.
- 폴백(`source:"prebaked"`)일 때는 입력한 키와 사진이 모델에 반영되지 않는다.

## 시연 전 확인
1. `.env`의 `FITMIRROR_BODY|GARMENT|RECOMMEND` 값을 정하고 `GET /api/health`로 실제 적용된 값을 확인한다. `real`을 요청했어도 import에 실패하면 `mock`으로 표시된다.
2. Real body를 시연하려면 `tools/outfit-3d/.venv`(Python 3.12)와 Blender 5.0이 필요하다. 첫 `/api/body` 호출 시간을 시연 장비에서 먼저 측정한다 (U1).
3. 사전 생성 의류 GLB(`data/garments_glb/`)와 상품 이미지(`data/clothes/images/`)를 공유 드라이브에서 받아 둔다.

## 미측정
- Outfit_Tool 실행 시간: 개발 PC(Backend)에 Blender 5.0.1은 있으나 `tools/outfit-3d/.venv`(Python 3.12) 패키지 설치가 끝나지 않아 측정하지 못했다. 설치 완료 후 또는 시연 장비에서 측정해 기록한다.
