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

[Member 4] > 3

M4 PC에는 Blender 5.0과 Node.js가 없어 아래 두 검증을 M3에게 넘긴다. Adapter 로직은 Blender 없이 integration/tests에서 18개 테스트로 확인했다(`python -m pytest integration/tests -q`). 남은 것은 실제 도구 실행과 화면 확인뿐이다. 결과(실행 시간, 실패 메시지)를 이 파일에 남겨 주면 M4가 바로 대응한다.

(1) Spec Task 11 — Body real 스모크와 실행 시간 측정 (Python 3.12 + Blender 5.0 필요)
```powershell
cd tools/outfit-3d
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ../..
$env:FITMIRROR_BODY = "real"
python -c "from integration.body_adapter import generate_body_model as g; r = g(None, 1.80); print(r['source'], r['elapsed_ms'], r['fallback_reason'], r['measurements'])"
```
기대값: `generated <ms> None {'height': 180.0, ...}`. `prebaked`가 나오면 fallback_reason(`blender_not_found`, `tool_failed: ...` 등)을 알려 달라. Blender가 PATH에 없으면 `$env:BLENDER_EXECUTABLE`에 blender.exe 경로를 지정한다. 첫 실행은 MakeHuman 자산 압축 해제와 참고 셔츠 다운로드 때문에 더 오래 걸리므로 두 번째 실행 시간을 기록해 달라. 정면 전신 사진이 있으면 첫 인자에 경로를 넣어 한 번 더 확인한다.

(2) Frontend + Backend 3D 화면 확인 (Node.js 필요)
```powershell
# 터미널 1 (repo 루트)
cd backend; python run.py
# 터미널 2
cd frontend; npm install; $env:VITE_USE_MOCK = "false"; npm run dev
```
http://localhost:5173 에서 의류와 내 사진을 올리고 "착장 확인해 보기"를 누른 뒤 확인: 인체와 티셔츠가 겹쳐 정렬되는지, 드래그 회전·휠 줌·시점 초기화, 의류를 바꿔도 인체가 다시 로드되지 않는지. (1)을 했다면 FITMIRROR_BODY=real로 Backend를 띄워 키 변경이 모델 크기에 반영되는지도 본다.

---
