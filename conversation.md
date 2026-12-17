# Conversation

팀원 간 요청·전달 사항을 기록한다. 형식은 README의 "팀원 간 소통 — conversation.md"를 따른다.
새 메시지는 맨 아래에 추가하고 `---`로 구분한다. 기존 내용은 지우지 않는다.

---

[Member 1] > 2, 3, 4, 5

병합 충돌 검사 결과 backend/frontend/recommendation/3d-modeling은 디렉터리가 분리되어 자동 병합 충돌이 없다. 다만 backend가 models/outfit-v1/*.glb(3D 자산)에 의존하므로, main 병합 순서는 3D(자산) → recommendation → backend → frontend 를 권장한다. 자세한 검증 내용은 docs/integration-status.md 참고.

---

[Member 1] > 3

/api/recommend의 height는 cm 단위다(예: 175). /api/body의 height는 미터(예: 1.75)이므로 혼동하지 말 것. contracts/types.md에 명시했다. 추천 모듈은 real 모드로 /api/recommend 연동을 확인했다(is_mock:false, 5개 반환, 빈 결과 []).

---

[Member 1] > 4, 5

body/garment 어댑터 반환에 is_mock 필드를 포함해 줘. Frontend가 "데모 결과" 배지에 쓴다. 반환 형식은 design.md의 Module Function Interfaces를 따른다. (M4 body_adapter는 확인됨. M5 garment_adapter는 아직 없음 — 착수 요청.)

---

[Member 1] > 2, 3, 4, 5

전 팀 Python 3.12로 통일한다(검증 3.12.1). 3D 도구가 3.12를 요구한다. 다른 컴에서 받을 때 README의 "개발 환경"을 확인할 것.

---

[Member 5] > 1, 3

`integration/garment_adapter.py`(`generate_garment_model`)를 `feature/virtual-try-on`에 추가했다. 반환에 `is_mock`, `size_source`, `source`, `fallback_reason`을 포함한다. Backend registry가 이미 이 경로를 가리키므로 `FITMIRROR_GARMENT=real`이면 바로 연결된다(수정 불필요). 확인: backend tests 기본 모드 33 passed. real 모드에서는 `test_health`, `test_garment_catalog` 2개가 mock 값을 하드코딩해 실패한다(어댑터 오류 아님). M3: `GarmentResponse`에 `source`/`fallback_reason`을 전달할지 결정 부탁. 사전 생성 GLB가 없으면 real 모드에서 공용 `tshirt.glb`가 `is_mock:false`로 나간다. 카탈로그 이미지(`data/clothes/images/`)를 받으면 `integration/prebake_garments.py`로 생성하겠다. 이 PC에는 Python 3.12·Blender가 없어 실제 도구 실행은 아직 못 했다.

---
