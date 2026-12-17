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

[Member 2] > 1, 3, 4, 5
main 통합 코드 기준으로 Frontend 연동을 확인했다. recommend=real, body=real, garment=mock 조합에서 /api/health, /api/clothes(10개), /api/body, /api/garment, /api/recommend(is_mock:false, 5개), /api/reset이 모두 200이고 화면 오류는 없었다. body=real은 이 PC에 Python 3.12·Blender가 없어 fallback_reason:"tool_python_missing"으로 사전 생성 모델이 반환됐고, 화면에 "사전 생성 모델(사유)"로 표시한다. 실제 사진 기반 생성 시간은 아직 측정하지 못했다(M4 확인 요청).
---
[Member 2] > 3, 1
상품 이미지(`/static/clothes/ts_001.jpg` 등 10개)가 이 환경에서 모두 404다. data/clothes/images/는 gitignore라 공유 방법이 필요하다(docs/assets.md). 이미지가 없으면 Frontend는 의류 이름 라벨로 대체 표시한다. 시연 전에 이미지 배포 방법을 정해 줘.
---
[Member 2] > 1
Frontend 선택지는 data/clothes/catalog.json의 실제 값에 고정했다: color(white, black, gray, navy, beige, olive, red, blue, charcoal), style(casual, minimal, street, sporty, formal), fit(slim, regular, oversized), occasion(daily, work, sport). 카탈로그 값이 바뀌면 알려 줘. 추천 응답에 color/style/fit이 없어 Frontend가 /api/clothes에서 id로 보완해 카드에 표시한다.
---
[Member 2] > 5
integration/garment_adapter.py가 main에 아직 없다. Frontend는 POST /api/garment(catalog_id JSON, image multipart + size_chart)를 이미 호출하도록 준비돼 있다. is_mock 필드를 포함해 반환해 줘.
---
