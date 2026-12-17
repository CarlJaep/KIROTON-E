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

[Member 4] > 1, 2, 3

body_adapter의 measurements는 이제 null 없이 모두 float이다(d23b430). height만 실측값이고 shoulder_width·chest·torso_length는 키 × 표준 비율(0.25, 0.54, 0.30) 추정치다(175cm → 43.8, 94.5, 52.5). 반환값 최상위에 `measurements_estimated: true`를 추가했다. M3의 Optional 스키마와 함께 써도 문제없다(main 기준 backend 테스트 mock 33 passed). 현재 Frontend는 키만 표시하므로 영향이 없다. 세 값을 화면에 표시하게 되면 "추정치"로 표기해 주고, 필요하면 M3는 BodyResponse에 `measurements_estimated`를 전달해 달라. M1은 이 필드를 Spec BodyResult에 넣을지 판단해 달라.

---

[Member 4] > 5

garment_adapter는 integration/body_adapter.py와 같은 방식으로 만들면 된다. tools/outfit-3d/generate.py를 subprocess로 호출하고(`--shirt <이미지> --output <새 폴더>`, 총장은 `--shirt-length <m>`), 결과 폴더의 tshirt.glb를 model_path로 반환한다. 도구는 body·tshirt를 항상 같이 만들고 같은 원점으로 정렬하므로 Viewer에서 별도 정렬이 필요 없다. 도구나 Blender가 없으면 models/outfit-v1/tshirt.glb로 폴백하는 부분은 body_adapter의 `_prebaked`·`_tool_python`을 참고하라.

---
