# Implementation Plan

## Overview

5명(M1~M5)이 3시간 이내에 병렬로 개발하도록 구성한다. 각 Task에 담당자, 관련 Requirement, 선행 Task를 표기한다. Mock을 먼저 만들어 서로의 완성을 기다리지 않고 통합한다. 옵션 Task는 `- [ ]*`로 표시한다.

- 담당자: M1(Leader/Recommendation), M2(Frontend), M3(Backend), M4(Body_Adapter), M5(Garment_Adapter)
- 기존 `tools/outfit-3d/`와 `models/`는 이동·수정·삭제하지 않는다.
- `.kiro/`는 Git 공유 대상이다. gitignore에서 제외하지 않는다.

## Tasks

### Wave 0 — 공통 기반 (선행, M1)

- [ ] 1. 저장소 구조와 공통 설정 준비
  - `KIROTON-E/.kiro/specs/fitmirror/`로 Spec 3종(requirements/design/tasks)을 이동하여 **Git에 커밋**한다. `.kiro/`는 gitignore 대상이 아니며 팀 공유 대상임을 README에 명시한다.
  - `.gitignore`에 `generated/`, `data/clothes/images/`, `data/garments_glb/`, `backend/storage/tmp/`, 모델 가중치, `.env`를 추가한다(`.kiro/`는 제외하지 않는다).
  - `frontend/`, `backend/`, `ai/recommendation/`, `integration/`, `contracts/`, `data/clothes/`, `docs/` 디렉터리 골격을 만든다.
  - `.env.example`에 `FITMIRROR_BODY`, `FITMIRROR_GARMENT`, `FITMIRROR_RECOMMEND`(각 mock|real)를 넣는다.
  - 완료 조건: 구조가 커밋되고 `.kiro/specs/fitmirror/` 3종이 Git에 포함된다.
  - _Requirements: 10.1, 11.7, 13.2, 13.3, 13.4_

- [ ] 2. 공통 Contract 확정
  - [ ] 2.1 API·데이터 Schema 작성 (M1)
    - `contracts/openapi.yaml`에 health, clothes, body, garment, recommend, reset 정의와 예시 JSON을 작성한다.
    - `contracts/types.md`에 Clothing, Preferences, BodyResult, GarmentResult, Recommendation, Error 공통 타입을 적는다.
    - `contracts/weights.json`에 추천 가중치 기본값(style 0.30, color 0.25, fit 0.15, occasion 0.15, size_fit 0.15)을 둔다.
    - 완료 조건: 5개 모듈 담당자가 이 Contract만으로 착수 가능.
    - _Requirements: 5.2, 7.5, 9.2, 10.2_
  - [ ] 2.2 Git·자산 공유·환경 설정 문서화 (M1)
    - `docs/setup.md`(Python 3.12, Blender 5.0, MediaPipe 자동 다운로드), `docs/assets.md`(비-Git 자산 공유 수단·경로·체크섬), 브랜치 전략(`feature/*` → PR → `main`)을 적는다.
    - 완료 조건: 신규 팀원이 문서만으로 환경 구성 가능.
    - _Requirements: 13.1, 13.3, 13.5, 13.6, 13.7_

### Wave 1 — 모듈별 Mock 병렬 개발 (Task 2 이후, M1~M5 동시)

- [ ] 3. Backend 스캐폴드와 Provider 레지스트리 (M3)
  - FastAPI 앱, 라우터(health, clothes, body, garment, recommend, reset), `/static` 정적 제공을 만든다.
  - 모듈별 독립 환경변수로 Mock/Real을 선택하는 Provider 레지스트리와 공통 Error 응답 형식을 구현한다.
  - `/api/health`가 모듈별 Mock/Real 상태를 반환한다.
  - 완료 조건: 모든 엔드포인트가 Mock Provider로 200/4xx 응답.
  - _Requirements: 9.1, 9.2, 9.6, 9.7, 9.8, 9.9, 9.10, 10.1, 10.3_

- [ ] 4. 모듈 Mock 구현 (각 담당, 병렬)
  - [ ] 4.1 Body_Adapter Mock (M4)
    - `generate_body_model`이 `models/outfit-v1/body.glb` 경로와 고정 Body_Measurements(cm), `source:"prebaked"`, `is_mock:true`를 반환한다.
    - _Requirements: 2.1, 2.6, 10.2_
  - [ ] 4.2 Garment_Adapter Mock (M5)
    - `generate_garment_model`이 `models/outfit-v1/tshirt.glb` 경로와 `size_source`, `is_mock:true`를 반환한다.
    - _Requirements: 3.1, 3.4, 10.2_
  - [ ] 4.3 Recommendation Mock + catalog (M1)
    - `data/clothes/catalog.json`에 반팔 티셔츠 5~10개(occasion 포함)를 만들고, `recommend_clothes`가 고정 정렬 목록을 반환한다.
    - _Requirements: 5.1, 5.2, 5.3, 7.1, 7.8, 10.2_

- [ ] 5. Frontend 단일 페이지 UI (M2, Task 2 이후)
  - [ ] 5.1 레이아웃과 이미지 입력
    - 이미지 입력(왼쪽 의류/오른쪽 사진), 착장 버튼, 결과 영역, 선호도 입력, 추천 영역을 한 화면에 세로 배치. 반응형.
    - 업로드·미리보기·교체·삭제, 미지원 형식 거부, 사진 안내 문구, 업로드 전 처리 목적 안내.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 11.8, 12.1, 12.2, 12.3_
  - [ ] 5.2 API Client와 상태 머신
    - health/clothes/body/garment/recommend/reset 호출 client, 각 영역 idle|loading|success|empty|error 상태, `is_mock` 시 "데모 결과" 배지.
    - _Requirements: 4.1, 4.2, 4.3, 4.7, 8.5, 8.6, 8.7, 10.4, 12.4_
  - [ ] 5.3 3D Fitting Viewer
    - React Three Fiber로 `body.glb`+`tshirt.glb`를 같은 원점(미터 glTF)에서 로드, OrbitControls 회전·줌·리셋, 의류만 교체 시 인체 유지.
    - _Requirements: 4.4, 4.5, 4.6, 4.8_
  - [ ] 5.4 선호도 폼과 추천 카드
    - 종류·색상·스타일·핏·occasion·선택적 키 입력(필수/선택 구분, 레이블, 키보드), 추천 카드(이미지·이름·종류·순위·점수·이유·착장 적용 버튼).
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 8.1, 8.2, 8.3, 8.4_

### Wave 2 — Real 구현 (해당 Mock 이후, 담당별 병렬)

- [ ] 6. Body_Adapter Real (M4, Task 4.1 이후)
  - `tools/outfit-3d/generate.py`를 subprocess로 호출: 사진→`--person`, 키(cm)→`--height`(m, 1.45~2.05), `--output`. 생성 알고리즘 재작성 금지.
  - 출력 `body.glb`와 치수(m→cm 환산) 반환. 사람 미검출/다수·키 범위 밖 오류. Blender 없음·실패 시 사전 생성 GLB로 폴백(`source:"prebaked"`).
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7_

- [ ] 7. Garment_Adapter Real + 사전 생성 (M5, Task 4.2 이후)
  - [ ] 7.1 generate_garment_model Real
    - 의류 이미지→`--shirt`, 총장(cm)→`--shirt-length`(m, 0.48~0.80), 범위 밖 `size_out_of_range`, 반팔 외 `unsupported_category`. 서로 다른 Size_Chart가 서로 다른 크기로 반영.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.8_
  - [ ] 7.2 카탈로그 의류 사전 생성
    - `catalog.json` 각 항목의 `.glb`를 사전 생성해 `data/garments_glb/`에 두고, `/api/garment {catalog_id}`가 즉시 반환.
    - _Requirements: 3.7, 9.4_

- [ ] 8. Recommendation Real (M1, Task 4.3 이후)
  - 사전학습 이미지 Embedding Cosine Similarity + 선호도(style/color/fit/occasion) 가중합. 키·치수와 Size_Chart가 모두 있을 때만 size_fit 포함.
  - 누락 항 제외 후 사용 가중치 합으로 재정규화, 0~100, 항목별 점수·실제 사용 항목 기반 이유, 결정적 정렬, 최대 top_k.
  - _Requirements: 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.9, 7.10, 7.11, 7.12_

- [ ] 9. Backend 파일·개인정보 관리 (M3, Task 3 이후)
  - 업로드·인체 모델을 `backend/storage/tmp/{client_id}/`에만 저장, 생성 완료/실패 시 원본 사진 삭제, `/api/reset`·서버 시작 시 정리, 로그에 원본·치수 미기록, 외부 전송 금지.
  - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6_

### Wave 3 — Property-Based Test (Real 이후, 병렬)

- [ ] 10. 추천·사이즈 매핑 Property 테스트 (hypothesis, 100회+)
  - [ ] 10.1 Property 1 — 추천 정렬 불변식 (M1, Task 8 이후)
    - _Requirements: 7.1, 7.2, 7.3_
  - [ ] 10.2 Property 2 — 점수 범위 불변식 (M1, Task 8 이후)
    - _Requirements: 7.8_
  - [ ] 10.3 Property 3 — 가중치 재정규화 불변식 (M1, Task 8 이후)
    - _Requirements: 7.5, 7.6, 7.7_
  - [ ] 10.4 Property 4 — 추천 결정성 불변식 (M1, Task 8 이후)
    - _Requirements: 7.12_
  - [ ] 10.5 Property 5 — 사이즈 보정 전달 불변식 (M5, Task 7.1 이후)
    - _Requirements: 3.2, 3.3, 3.5_

### Wave 4 — 통합과 검증 (M3 주도, 전원)

- [ ] 11. Real 연동 전환과 스모크
  - 모듈별 환경변수를 real로 전환, `/api/health`로 상태 확인, 샘플 입력으로 Outfit_Tool 1회 실행 시간 측정(U1)하고 느리면 사전 생성 폴백 유지.
  - _Requirements: 2.7, 9.1, 10.1, 10.5_

- [ ] 12. End-to-End 통합 테스트와 마무리 (checkpoint)
  - 사진→인체 생성/폴백→의류 조회→추천→추천 의류 착장 적용 한 흐름을 통과시킨다.
  - 실제 연동 기능과 데모 기능을 `docs/demo.md`에 구분 기록. 마지막 단계에서는 신규 기능 추가를 중단한다.
  - Spec·문서 변경을 `.kiro/` 포함하여 커밋하고 PR로 `main`에 병합.
  - _Requirements: 4.7, 8.4, 10.5, 13.1, 13.6_

## Notes

### 팀원별 담당 Task 요약

| 담당 | Task |
|---|---|
| M1 | 1, 2.1, 2.2, 4.3, 8, 10.1~10.4 |
| M2 | 5.1, 5.2, 5.3, 5.4 |
| M3 | 3, 9, 11, 12 |
| M4 | 4.1, 6 |
| M5 | 4.2, 7.1, 7.2, 10.5 |

### 병렬 / 순차 정리

- 병렬 가능: Wave 1의 3, 4.1, 4.2, 4.3, 5.x는 Task 2 확정 후 동시 진행. Wave 2의 6, 7, 8, 9도 각자 Mock 이후 병렬.
- 순차 필수: 1 → 2 → (Mock) → (Real) → 11 → 12. 각 Real은 같은 모듈 Mock 이후.
- 통합 시점: Task 11에서 real 전환, Task 12에서 End-to-End 확정.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "2.2"] },
    { "id": 2, "tasks": ["3", "4.1", "4.2", "4.3", "5.1"] },
    { "id": 3, "tasks": ["5.2", "5.3", "5.4", "6", "7.1", "8", "9"] },
    { "id": 4, "tasks": ["7.2", "10.1", "10.2", "10.3", "10.4", "10.5", "11"] },
    { "id": 5, "tasks": ["12"] }
  ]
}
```
