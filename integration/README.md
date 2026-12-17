# integration/ — 3D 연동 (M4)

`tools/outfit-3d`(기존 생성 도구)와 `models/outfit-v1/`(사전 생성 GLB)을 웹에 연결하는 코드다. 기존 도구는 수정하지 않고 호출만 한다.

| 파일 | 내용 |
| --- | --- |
| `body_adapter.py` | `generate_body_model()` — Spec Task 4.1(Mock), 6(Real) |
| `viewer/fitting-viewer.js` | Three.js Fitting_Viewer 참조 구현 (body + 의류 같은 원점 로드, 회전·줌·시점 복귀, 의류 교체·숨기기) |
| `viewer/index.html` | Viewer 단독 실행 페이지 |

## 모델 좌표계 (확인 결과)

- glTF 2.0 바이너리, 압축 확장 없음(Draco·meshopt 디코더 불필요), 노드 변환 없음.
- 미터 단위, Y-up, 발바닥이 y=0. `body.glb` 높이 = `--height`(기본 1.75m).
- `body.glb`(노드 `Body`)와 `tshirt.glb`(노드 `Tshirt`)를 같은 원점에 두면 정렬된다. 별도 정렬 코드가 필요 없다.

## Viewer 단독 실행

저장소 루트에서 정적 서버를 띄운다(GLB는 `file://`로 로드할 수 없다).

```powershell
python -m http.server 8000
```

`http://localhost:8000/integration/viewer/`를 연다. 다른 모델은 `?body=<url>&garment=<url>`로 지정한다. three.js는 CDN(jsdelivr, three@0.170.0)에서 불러온다.

## M2 (Frontend) — Viewer 연결

```js
import { createFittingViewer } from './fitting-viewer.js';
const viewer = createFittingViewer(containerElement);   // 크기가 있는 div
await viewer.load({ bodyUrl, garmentUrl });             // 실패 시 reject → 오류 + 재시도
await viewer.setGarment(otherGarmentUrl);               // 인체 유지, 의류만 교체 (null = 제거)
viewer.toggleGarment();  viewer.resetView();  viewer.dispose();
```

- 입력: `/api/body`의 `model_url`, `/api/garment`의 `model_url`.
- React Three Fiber로 옮길 때: `<Canvas camera={{fov:35}}>` + `useGLTF(bodyUrl)`, `useGLTF(garmentUrl)`를 변환 없이 `<primitive>`로 같은 그룹에 추가, `<OrbitControls makeDefault enablePan={false} target={[0,0.9,0]} />`. 카메라 기본 위치 약 `[0, 1.0, 4.2]`.
- 기본 리소스: `models/outfit-v1/body.glb`, `models/outfit-v1/tshirt.glb`.

## M3 (Backend) — Adapter 호출

Backend는 3D 렌더링을 하지 않는다. `.glb` 파일을 `/static`으로 제공만 한다.

```python
from integration.body_adapter import generate_body_model, BodyError

try:
    result = generate_body_model(photo_path_or_None, height_cm / 100 if height_cm else None,
                                 output_dir=f"backend/storage/tmp/{client_id}")
except BodyError as error:
    return JSONResponse(error.to_dict(), status_code=error.status)
# result["model_path"] -> /static URL로 변환해 model_url 로 응답
```

반환값:

```jsonc
{ "model_path": ".../body.glb",
  "measurements": {"height": 175.0, "shoulder_width": 43.8, "chest": 94.5, "torso_length": 52.5},
  "measurements_estimated": true,   // 키 외 3개는 키 기반 추정치
  "source": "generated" | "prebaked",
  "elapsed_ms": 412,
  "is_mock": true,
  "fallback_reason": null | "tool_python_missing" | "blender_not_found" | "tool_timeout" | "tool_failed: ..." }
```

- 모드: `FITMIRROR_BODY=mock|real`(기본 mock). Real에서 도구·Blender가 없거나 실패하면 사전 생성 GLB로 폴백하고 `fallback_reason`을 채운다.
- `BodyError` 코드: `height_out_of_range`(400), `invalid_image`(400), `no_person`(422, 어깨·골반이 안 보이는 사진 포함). Backend `CLIENT_ERROR_STATUS`에 모두 등록되어 있다(2e5f901).
- `output_dir` 아래에 실행마다 새 하위 폴더가 생긴다. 폴더 안 `analysis/`에 사진 마스크·랜드마크가 저장되므로 Backend가 `/api/reset` 때 함께 지운다. 원본 사진 삭제도 Backend 담당이다.
- 도구 출력(stdout/stderr)은 Adapter가 캡처하고 로그에 남기지 않는다.

### Real 모드 준비

```powershell
Set-Location tools/outfit-3d
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Blender 5.0이 PATH 또는 `C:\Program Files\Blender Foundation\Blender 5.0\`에 있어야 한다(또는 `BLENDER_EXECUTABLE`). 다른 Python을 쓰려면 `OUTFIT3D_PYTHON`을 지정한다. 제한 시간은 `FITMIRROR_BODY_TIMEOUT`(초, 기본 600).

## 테스트

Blender·MediaPipe 없이 실행된다. 도구 subprocess를 가짜로 바꿔 생성·폴백·사용자 오류 분기를 모두 확인한다. 저장소 루트에서:

```powershell
python -m pytest integration/tests -q
```

Blender가 설치된 PC에서 실제 생성을 확인하는 절차(Spec Task 11 스모크, 실행 시간 측정)는 `conversation.md`의 M4 → M3 메시지에 있다.

## 지원하지 않는 기능

- 어깨너비·가슴둘레·상체 길이의 실측값: 도구가 비율만 계산하므로 키 × 표준 비율(0.25, 0.54, 0.30)로 추정한다. 사진 체형은 반영되지 않는다. 화면에 표시할 때는 "추정치"로 표기해야 한다(`measurements_estimated: true`). Backend `BodyResponse`는 이 플래그를 아직 전달하지 않는다. 현재 Frontend는 키만 표시한다.
- 여러 사람 검출(`multiple_persons`): 도구가 한 명만 검출하도록 설정되어 있어 구분할 수 없다.
- 인체만 단독 생성: 도구가 항상 티셔츠도 함께 만든다. 셔츠 이미지가 없으면 도구의 공개 참고 셔츠 사진을 사용한다.
- 리깅, 실시간 천 시뮬레이션, 반팔 티셔츠 외 의류.
