# Requirements Document

## Introduction

FitMirror(가칭)는 사용자의 전신 사진으로 개인화된 3D 인체 모델을 만들고, 반팔 티셔츠 상품 이미지와 사이즈 정보로 만든 3D 의류 모델을 입혀 브라우저에서 회전하며 확인하는 단일 페이지 웹 애플리케이션이다. 선호도 기반 추천 TOP 5를 제공하고, 추천 의류를 바로 3D 착장에 적용한다.

3D 모델 생성 자체는 이미 팀원이 저장소에 올린 도구(`tools/outfit-3d`)가 담당한다. 이 Spec은 **새로운 3D 생성 모델을 조사하거나 설계하지 않으며**, 기존 도구의 입력·출력 Interface와 웹 서비스 연동 방식만 정의한다.

개발 조건은 다음과 같다.

- 5명, **3시간 이내** 개발을 최우선 조건으로 한다. 불필요한 기능과 과도한 테스트를 최소화하고, 실제 작동하는 MVP와 모듈 간 통합을 우선한다.
- 저장소는 `KIROTON-E`(origin `CarlJaep/KIROTON-E`)이다. 공통 Spec은 이 저장소 내부 `.kiro/specs/fitmirror/`에 둔다.
- 유료 API와 유료 클라우드 GPU를 쓰지 않는다. 실행 장비는 CPU와 Intel Iris Xe 내장 GPU가 있는 로컬 PC 한 대이다.
- 결과는 3D 위주로 보여준다. MVP 의류는 반팔 티셔츠 한 종류이다.
- 상품 URL 크롤링 등 부가 기능은 제외한다.

### 기존 Repository 분석 결과 (확인된 사실)

최신 저장소(`git fetch` 후 `origin/codex/starfall-3d`, 최신 커밋 `08599f4`)를 읽기 전용으로 확인했다. 팀원이 **3D 생성 소스코드를 새로 업로드**했으므로 "생성 코드가 없다"는 이전 가정은 제거한다.

| 항목 | 확인 결과 |
|---|---|
| 생성 도구 | `tools/outfit-3d/`에 Python 코드가 있다: `generate.py`(진입점), `analyze_images.py`(MediaPipe 상체 비율·의류 윤곽·원단 텍스처 추출), `build_outfit.py`(Blender 메시 변형·충돌 보정·GLB 내보내기), `verify_outfit.py`(GLB 재검증), `assets.py`. |
| 실행 환경 | Python 3.12, Blender 5.0, CPU 실행. 유료 API·클라우드 GPU 불필요. MediaPipe 공개 모델(약 5.8MB)을 최초 실행 시 다운로드. |
| 의존성 | `mediapipe`, `numpy`, `opencv-contrib-python`, `Pillow`, `trimesh`, `networkx`. |
| CLI 입력 | `generate.py --person <사진> --shirt <티셔츠이미지> [--mask] [--height m] [--shirt-length m] --output <dir>`. `--sample`로 공개 샘플, `--person` 생략 시 표준 성인 남성 아바타. 높이 1.45~2.05m, 총장 0.48~0.80m 범위 검증. |
| 출력 (`--output` 디렉터리) | `body.glb`(인체), `tshirt.glb`(교체용 의류, 목·소매·밑단 열림), `outfit.glb`(Body/Tshirt/BaseTrousers 독립 노드), `fit-report.json`, `glb-verification.json`, `analysis/`(프로필 JSON·마스크·텍스처). |
| 좌표계·단위 | 모든 GLB가 **미터 단위 glTF 좌표계**. `body.glb`와 `tshirt.glb`를 같은 원점에서 불러오면 정렬됨. 인체 Y축 높이가 `--height`와 일치하도록 검증됨. |
| 사전 생성 GLB | `models/outfit-v1/body.glb`, `outfit.glb`, `tshirt.glb`가 저장소에 포함되어 즉시 사용 가능. |
| 라이선스 | 인체·의류 기반 메시는 MakeHuman·Elvaerwyn·MargaretToigo의 CC0 자산. 샘플 사진은 공개 도메인(`assets/README.md`). |
| 기존 자산 | `models/starfall-wanderer.glb`(약 35.5MB)는 `trellis.cpp` 참고용 예시이며 위치를 바꾸지 않는다. |

판단은 다음과 같다.

- **재사용 대상**: `tools/outfit-3d`의 CLI(`generate.py`)와 GLB 출력, 사전 생성된 `models/outfit-v1/*.glb`. 이 Spec은 이 도구를 Backend에서 subprocess로 호출하거나 사전 생성 GLB를 정적 제공하는 방식만 정의하고, 생성 알고리즘은 그대로 둔다.
- **기존 도구가 지원하지 않는 기능(미확정 TBD)**: 전신 실제 스캔, 얼굴 복원, 리깅·실시간 천 시뮬레이션, 반팔 외 의류, 쇼핑몰 자동 수집.
- 생성되는 GLB(`generated/`)와 모델 가중치, 상품 이미지는 Git에서 제외한다(도구의 `.gitignore`가 `generated/`를 이미 제외).

### 참고 자료 검토 결과 (추천 알고리즘용)

| 자료 | 확인 내용 | 이 Spec에서의 사용 |
|---|---|---|
| `dockyum/mymusinsa-dss` | 무신사 상품·사이즈표 크롤링 코드. 데이터 파일 미제공. | 사이즈표 필드 구조(총장, 어깨, 가슴, 소매) 참고 |
| `minus31/productRecommend` | ResNet50 이미지 Descriptor + 유사도 추천 | 사전학습 이미지 Embedding과 Cosine Similarity 참고 |

## Glossary

- **FitMirror_System**: 이 Spec이 정의하는 웹 애플리케이션 전체(가칭).
- **Frontend**: React + Vite 기반 단일 화면 웹 UI.
- **Backend**: Python + FastAPI 로컬 서버.
- **Outfit_Tool**: 기존 3D 생성 도구 `tools/outfit-3d`. `generate.py` CLI로 `body.glb`, `tshirt.glb`, `outfit.glb`를 미터 단위 glTF 좌표계로 생성한다.
- **Body_Adapter**: Backend가 Outfit_Tool을 호출해 인체 `.glb`와 Body_Measurements를 얻는 공개 Interface. 내부 구현(subprocess 호출, 사전 생성 GLB 반환)을 감춘다.
- **Garment_Adapter**: Backend가 Outfit_Tool을 호출해 의류 `.glb`를 얻는 공개 Interface.
- **Fitting_Viewer**: 브라우저에서 `body.glb`와 `tshirt.glb`를 같은 원점에서 렌더링하는 Three.js 기반 구성 요소.
- **Recommendation_Module**: `recommend_clothes` 함수를 제공하는 추천 모듈.
- **Clothing_Catalog**: `data/clothes/catalog.json`과 의류 이미지로 구성된 로컬 의류 데이터.
- **Size_Chart**: 의류 한 건의 실측 치수. `total_length`(총장), `shoulder_width`(어깨너비), `chest_width`(가슴단면), `sleeve_length`(소매길이). 단위 cm.
- **Body_Measurements**: Outfit_Tool이 추정한 치수. `height`(키, cm), `shoulder_width`, `chest`, `torso_length`.
- **Preferences**: 사용자가 입력한 의류 종류, 선호 색상, 선호 스타일, 선호 핏, 착용 목적(occasion), 선택적 키.
- **Match_Score**: 선호도와의 적합도를 나타내는 0~100 점수. 구매 만족 확률이나 외모 평가가 아니다.
- **Size_Fit_Score**: 사용자 키·치수와 의류 실측의 적합도 항목. 정보가 있을 때만 계산한다.
- **Mock_Result**: 실제 생성·추론 없이 만든 임시 결과. 응답에 `is_mock: true`를 포함한다.
- **Supported_Image**: JPG, JPEG, PNG, WEBP 형식의 이미지.

## Requirements

### Requirement 1: 사진과 의류 입력 (P0)

**User Story:** 사용자로서 나는 내 전신 사진과 입고 싶은 의류를 지정하고 싶다.

#### Acceptance Criteria

1. WHEN 사용자가 Supported_Image를 선택하거나 Drag & Drop하면, THE Frontend SHALL 해당 영역에 미리보기를 표시한다.
2. IF 사용자가 지원되지 않는 형식의 파일을 선택하면, THEN THE Frontend SHALL 업로드를 거부하고 오류 메시지를 표시한다.
3. WHEN 사용자가 이미 이미지가 있는 영역에서 새 이미지를 선택하면, THE Frontend SHALL 기존 미리보기를 교체한다.
4. WHEN 사용자가 이미지를 삭제하면, THE Frontend SHALL 해당 영역을 초기 상태로 되돌린다.
5. THE Frontend SHALL 의류 영역을 왼쪽에, 사용자 사진 영역을 오른쪽에 같은 크기로 배치한다.
6. THE Frontend SHALL 사용자 사진 영역에 "어깨와 골반이 보이는 정면 전신 사진, 한 명만" 안내를 표시한다.
7. THE Frontend SHALL 의류 영역에서 Clothing_Catalog의 의류를 선택하거나 반팔 티셔츠 이미지를 업로드할 수 있게 한다.

### Requirement 2: 개인화된 3D 인체 모델 생성 (P0)

**User Story:** 사용자로서 나는 내 사진으로 만든 3D 인체 모델을 보고 싶다.

#### Acceptance Criteria

1. WHEN `generate_body_model(person_image_path, height_m)`가 호출되면, THE Body_Adapter SHALL Outfit_Tool로 `body.glb` 경로와 Body_Measurements를 생성하여 반환한다.
2. THE Body_Adapter SHALL Outfit_Tool의 CLI(`generate.py`)를 호출하며 생성 알고리즘을 재작성하지 않는다.
3. WHERE 사용자가 키를 입력하면, THE Body_Adapter SHALL 이를 Outfit_Tool의 `--height`(미터)로 전달하여 모델의 실제 크기를 보정한다.
4. IF 사용자가 사진을 제공하지 않으면, THEN THE Body_Adapter SHALL Outfit_Tool의 표준 성인 남성 아바타(`--person` 생략)를 사용한다.
5. THE Body_Adapter SHALL `--height` 범위(1.45~2.05m)를 벗어나는 입력을 거부하고 사유를 반환한다.
6. IF Outfit_Tool 실행이 실패하거나 Blender가 없으면, THEN THE Body_Adapter SHALL 사전 생성된 `models/outfit-v1/body.glb`로 폴백하고 메타데이터에 `is_mock` 또는 폴백 사유를 표시한다.
7. THE FitMirror_System SHALL 개발 초반에 샘플 입력으로 시연 장비에서 Outfit_Tool의 실행 가능 여부와 처리 시간을 측정하고, 검증 전 성능 수치를 확정하지 않는다.

### Requirement 3: 3D 의류 모델 생성 (P0)

**User Story:** 사용자로서 나는 상품 색상과 사이즈를 반영한 3D 반팔 티셔츠를 보고 싶다.

#### Acceptance Criteria

1. WHEN `generate_garment_model(clothing_image_path, size_chart)`가 호출되면, THE Garment_Adapter SHALL Outfit_Tool로 `tshirt.glb` 경로와 정렬 메타데이터를 생성하여 반환한다.
2. WHERE Size_Chart의 `total_length`가 있으면, THE Garment_Adapter SHALL 이를 Outfit_Tool의 `--shirt-length`(미터)로 전달하여 실제 사이즈를 반영한다.
3. THE Garment_Adapter SHALL `--shirt-length` 범위(0.48~0.80m)를 벗어나는 입력을 거부하고 사유를 반환한다.
4. IF Size_Chart가 없으면, THEN THE Garment_Adapter SHALL Outfit_Tool 기본값(0.64m)을 사용하고 메타데이터에 `size_source: "default"`를 기록한다.
5. THE Garment_Adapter SHALL 서로 다른 Size_Chart가 서로 다른 크기의 `tshirt.glb`로 반영되도록 하여 의류 간 실제 사이즈 차이를 유지한다.
6. IF 의류 종류가 반팔 티셔츠가 아니면, THEN THE Garment_Adapter SHALL 지원 불가(`unsupported_category`) 오류를 반환한다.
7. THE Garment_Adapter SHALL Clothing_Catalog 의류의 `.glb`를 사전 생성하여 시연 중 재생성 없이 제공한다.
8. THE FitMirror_System SHALL Outfit_Tool이 지원하지 않는 의류 종류·뒷면 실측·소재 물성을 구현된 기능으로 표시하지 않는다.

### Requirement 4: 3D 가상 착장 표시 (P0)

**User Story:** 사용자로서 나는 내 3D 모델에 의류를 입혀 여러 각도에서 보고 싶다.

#### Acceptance Criteria

1. WHILE 사용자 사진 또는 의류 중 하나라도 없으면, THE Frontend SHALL '착장 확인해 보기' 버튼을 비활성화한다.
2. WHEN 사용자가 '착장 확인해 보기'를 누르면, THE Frontend SHALL 인체 모델과 의류 모델을 요청하고 처리 중 상태와 경과 시간을 표시한다.
3. WHILE 요청이 처리 중이면, THE Frontend SHALL 버튼을 비활성화하여 중복 요청을 막는다.
4. WHEN 두 모델이 준비되면, THE Fitting_Viewer SHALL `body.glb`와 `tshirt.glb`를 같은 원점(미터 단위 glTF 좌표계)에서 불러와 정렬된 위치에 렌더링한다.
5. THE Fitting_Viewer SHALL 마우스 드래그 회전, 확대 및 축소, 기본 시점 복귀를 지원한다.
6. WHEN 사용자가 의류만 교체하면, THE Fitting_Viewer SHALL 인체 모델을 다시 생성하지 않고 의류 `.glb`만 교체한다.
7. IF 모델 생성 또는 로딩이 실패하면, THEN THE Frontend SHALL 오류 메시지와 재시도 버튼을 표시한다.
8. THE FitMirror_System SHALL 착장을 Outfit_Tool의 공통 좌표계 정렬로 구현하며, 이를 실시간 Cloth Simulation으로 설명하지 않는다.

### Requirement 5: 의류 데이터 (P0)

**User Story:** 사용자로서 나는 준비된 반팔 티셔츠 중에서 추천을 받고 싶다.

#### Acceptance Criteria

1. THE Clothing_Catalog SHALL 초기에 반팔 티셔츠 **5~10개** 항목을 포함하고, 이후 확장할 수 있는 구조를 유지한다.
2. THE Clothing_Catalog SHALL 각 항목에 `id`, `name`, `category`, `color`, `style`, `fit`, `occasion`, `image_path`, `size_chart`, `source_url`, `license_note`를 둔다.
3. THE Clothing_Catalog SHALL Size_Chart에 `total_length`, `shoulder_width`, `chest_width`, `sleeve_length`(cm)를 둔다.
4. THE FitMirror_System SHALL 상품 이미지를 로컬 시연 용도로만 사용하고 Git에 커밋하지 않으며 항목별 `source_url`을 기록한다.
5. WHEN `GET /api/clothes`가 호출되면, THE Backend SHALL 종류 필터를 적용한 의류 목록을 반환한다.

### Requirement 6: 선호도 입력 (P0)

**User Story:** 사용자로서 나는 취향과 필요한 정보만 입력하고 싶다.

#### Acceptance Criteria

1. THE Frontend SHALL 의류 종류, 선호 색상, 선호 스타일, 선호 핏, 착용 목적(occasion), 선택적 키 입력 항목을 제공한다.
2. THE Frontend SHALL 필수 항목과 선택 항목을 구분하여 표시한다.
3. IF 필수 항목이 비어 있으면, THEN THE Frontend SHALL 추천 요청 전에 누락 항목을 안내한다.
4. THE FitMirror_System SHALL 추천과 착장에 쓰지 않는 개인정보를 수집하지 않는다.
5. THE Frontend SHALL 모든 입력 항목에 레이블을 제공하고 키보드로 조작할 수 있게 한다.

### Requirement 7: AI 추천 (P0)

**User Story:** 사용자로서 나는 내 취향과 체형에 맞는 의류를 점수와 이유와 함께 추천받고 싶다.

#### Acceptance Criteria

1. WHEN `recommend_clothes(preferences, top_k=5)`가 호출되면, THE Recommendation_Module SHALL Match_Score 내림차순으로 정렬된 목록을 반환한다.
2. THE Recommendation_Module SHALL 반환 개수를 `top_k` 이하로 제한한다.
3. IF 후보가 `top_k`개 미만이면, THEN THE Recommendation_Module SHALL 실제 후보 수만 반환한다.
4. IF 후보가 없으면, THEN THE Recommendation_Module SHALL 빈 목록을 반환하고 임의의 결과를 만들지 않는다.
5. THE Recommendation_Module SHALL 선호도 기반 항목(스타일, 색상, 핏, 착용 목적)의 가중합으로 Match_Score를 계산하며, 기존 선호도 기반 알고리즘을 유지한다.
6. WHERE 사용자 키 또는 신체 치수와 의류 Size_Chart가 모두 존재하면, THE Recommendation_Module SHALL Size_Fit_Score 항목을 점수에 포함한다.
7. IF Size_Fit_Score 또는 다른 선호 항목의 입력 정보가 부족하면, THEN THE Recommendation_Module SHALL 해당 항목을 제외하고 사용된 가중치의 합으로 재정규화한다.
8. THE Recommendation_Module SHALL 각 결과에 의류 ID, 이미지 경로, 순위, 0 이상 100 이하의 Match_Score, 항목별 점수, 추천 이유를 포함한다.
9. THE Recommendation_Module SHALL 추천 이유를 실제 계산에 사용된 항목에서만 생성한다.
10. THE Recommendation_Module SHALL 모델을 처음부터 학습하지 않는다.
11. THE Recommendation_Module SHALL 신체 특징을 평가하거나 사용자의 외모를 채점하지 않는다.
12. THE Recommendation_Module SHALL 동일한 입력에 동일한 순위를 반환한다.

### Requirement 8: 추천 결과 표시와 착장 연계 (P0)

**User Story:** 사용자로서 나는 추천받은 의류를 바로 내 3D 모델에 입혀 보고 싶다.

#### Acceptance Criteria

1. WHEN 사용자가 AI 추천 버튼을 누르면, THE Frontend SHALL `POST /api/recommend`로 Preferences를 전송한다.
2. WHEN 추천 결과를 받으면, THE Frontend SHALL 이미지, 이름, 종류, 순위, Match_Score, 추천 이유, 착장 적용 버튼이 있는 카드를 순위대로 표시한다.
3. WHEN 사용자가 카드의 착장 적용 버튼을 누르면, THE Frontend SHALL 해당 의류를 의류 입력 영역에 반영한다.
4. WHEN 인체 모델이 이미 있는 상태에서 착장 적용 버튼을 누르면, THE Fitting_Viewer SHALL 해당 의류의 사전 생성 `.glb`로 의류를 교체한다.
5. WHILE 추천 요청이 처리 중이면, THE Frontend SHALL 로딩 상태를 표시한다.
6. IF 추천 결과가 비어 있으면, THEN THE Frontend SHALL Empty 상태와 안내 문구를 표시한다.
7. IF 추천 요청이 실패하면, THEN THE Frontend SHALL 오류 메시지와 재시도 수단을 표시한다.

### Requirement 9: Backend API와 통합 (P0)

**User Story:** 개발자로서 나는 합의된 API만으로 각자 독립적으로 개발하고 싶다.

#### Acceptance Criteria

1. WHEN `GET /api/health`가 호출되면, THE Backend SHALL 서버 상태와 각 모듈(body, garment, recommend)의 Mock 또는 Real 여부를 반환한다.
2. THE Backend SHALL `GET /api/clothes`, `POST /api/body`, `POST /api/garment`, `POST /api/recommend`의 입력과 출력 Schema를 예시 JSON과 함께 정의한다.
3. WHEN `POST /api/body`가 사진(multipart)과 선택적 키를 받으면, THE Backend SHALL Body_Adapter를 호출해 인체 모델 URL과 Body_Measurements를 반환한다.
4. WHEN `POST /api/garment`가 Catalog 의류 ID를 받으면, THE Backend SHALL 사전 생성된 의류 모델 URL을 반환한다.
5. WHEN `POST /api/garment`가 의류 이미지와 선택적 Size_Chart를 받으면, THE Backend SHALL Garment_Adapter로 의류 모델을 생성하여 URL을 반환한다.
6. THE Backend SHALL 생성된 `.glb` 파일을 정적 파일 경로로 제공한다.
7. THE Backend SHALL 각 모듈을 정해진 함수 Interface(`generate_body_model`, `generate_garment_model`, `recommend_clothes`)로만 호출한다.
8. IF 요청 입력이 유효하지 않으면, THEN THE Backend SHALL HTTP 4xx와 `code`, `message`를 담은 JSON을 반환한다.
9. IF 모듈 실행 중 예외가 발생하면, THEN THE Backend SHALL HTTP 5xx와 사용자 표시용 메시지를 반환하고 스택 트레이스를 노출하지 않는다.
10. THE FitMirror_System SHALL Database, 로그인, Docker, 메시지 큐를 사용하지 않는다.

### Requirement 10: Mock과 실제 결과 구분 (P0)

**User Story:** 개발자로서 나는 다른 모듈이 완성되기 전에도 Mock으로 독립적으로 개발하고 싶다.

#### Acceptance Criteria

1. THE Backend SHALL body, garment, recommend 각 모듈의 Mock 또는 Real 설정을 **모듈별로 독립적인 환경변수**로 관리한다.
2. THE Backend SHALL Mock 구현과 실제 구현에 같은 함수 시그니처와 반환 형식을 사용한다.
3. WHERE Mock_Result를 반환하면, THE Backend SHALL 응답에 `is_mock: true`를 포함한다.
4. WHEN 응답의 `is_mock`이 참이면, THE Frontend SHALL 결과 영역에 "데모 결과" 표시를 나타낸다.
5. THE FitMirror_System SHALL 시연 문서에 실제 연동 기능과 데모 기능을 구분하여 기록한다.

### Requirement 11: 개인정보와 임시 파일 (P0)

**User Story:** 사용자로서 나는 내 사진과 3D 인체 모델이 임시로만 처리되기를 원한다.

#### Acceptance Criteria

1. THE FitMirror_System SHALL 사용자 사진을 외부 서버로 전송하지 않는다.
2. THE Backend SHALL 업로드 사진과 생성된 인체 모델을 임시 디렉터리에만 저장한다.
3. WHEN 인체 모델 생성이 끝나거나 실패하면, THE Backend SHALL 업로드 원본 사진을 삭제한다.
4. WHEN 사용자가 초기화 버튼을 누르면, THE Backend SHALL 해당 사용자의 인체 모델 파일을 삭제한다.
5. WHEN 서버가 시작되면, THE Backend SHALL 이전 실행에서 남은 임시 파일을 삭제한다.
6. THE Backend SHALL 로그에 사진 원본과 Body_Measurements를 기록하지 않는다.
7. THE FitMirror_System SHALL 사용자 사진, 모델 가중치, 생성된 `.glb`, 상품 이미지를 Git에 포함하지 않는다.
8. THE Frontend SHALL 사진 업로드 전에 처리 목적과 로컬 임시 처리 방식을 안내한다.

### Requirement 12: 화면 구성 (P0)

**User Story:** 사용자로서 나는 한 화면에서 모든 기능을 쓰고 싶다.

#### Acceptance Criteria

1. THE Frontend SHALL 이미지 입력, 착장 버튼, 3D 결과 영역, 선호도 입력, AI 추천 영역을 페이지 이동 없이 위에서 아래 순서로 배치한다.
2. THE Frontend SHALL 3D 결과 영역을 입력 영역보다 넓게 표시한다.
3. WHILE 화면이 모바일 폭이면, THE Frontend SHALL 두 입력 영역을 세로로 배치한다.
4. THE Frontend SHALL 각 비동기 영역에 Loading, Empty, Error, Success 상태를 제공한다.

### Requirement 13: 테스트와 협업 규칙 (P0)

**User Story:** 팀원으로서 나는 서로의 코드를 건드리지 않고 3시간 안에 통합하고 싶다.

#### Acceptance Criteria

1. THE FitMirror_System SHALL 사진 업로드, 인체 모델 조회, 의류 모델 조회, 추천, 추천 의류 착장 적용을 잇는 End-to-End 시나리오 한 개와 각 모듈의 핵심 단위 점검만 수행하고, 과도한 테스트는 만들지 않는다.
2. THE FitMirror_System SHALL 팀원별 담당 디렉터리를 분리하고 기존 `tools/outfit-3d`와 `models/` 파일의 위치를 바꾸지 않는다.
3. THE FitMirror_System SHALL 각 팀원이 `feature/*` 브랜치에서 개발하고 Pull Request로 `main`에 병합하도록 한다.
4. THE FitMirror_System SHALL 공통 Spec을 `KIROTON-E/.kiro/specs/fitmirror/`에 둔다.
5. THE FitMirror_System SHALL Git에 포함되지 않는 모델 가중치·생성 GLB·상품 이미지의 팀원 간 공유 방법을 문서화한다.
6. THE FitMirror_System SHALL 기존 팀원의 코드를 임의로 수정하거나 삭제하지 않는다.
7. THE FitMirror_System SHALL 모델 다운로드와 환경 설정(Blender, Python 3.12) 방법을 문서화한다.

## 우선순위와 제외 범위

- P0: Requirement 1~13 (전부)
- 제외: 상품 URL 크롤링과 자동 수집, 2D 이미지 합성 방식 Virtual Try-On, 반팔 외 의류의 3D 착장, 실시간 Cloth Simulation, CUDA 전용 모델, 유료 API·클라우드 GPU, 회원가입, Database, 자체 모델 학습, Docker, 과도한 테스트 프레임워크

## 현재 가정 및 미확정 사항

### Assumptions

- A1. 기술 스택은 React + Vite + Three.js(React Three Fiber), Python + FastAPI로 한다.
- A2. Spec은 `KIROTON-E/.kiro/specs/fitmirror/`에 둔다. 현재 Kiro 워크스페이스 루트의 Spec은 승인 후 저장소로 옮긴다.
- A3. 착장은 Outfit_Tool이 보장하는 공통 좌표계·단위 정렬을 그대로 사용한다. 잔여 면 교차는 `fit-report.json`으로 확인하고 한계로 기록한다.
- A4. 3시간 일정상 무거운 생성은 사전 생성 GLB로 대체하고, 사용자 인체 모델만 실시간 생성한다. Blender 실행이 느리면 사전 생성 GLB로 폴백한다.
- A5. 의류 데이터는 5~10개로 시작하고 `catalog.json`에 항목을 추가해 확장한다.

### Unknown / TBD

- U1. 시연 장비에서 Outfit_Tool(Blender 5.0, CPU)의 1회 생성 시간
- U2. Outfit_Tool이 미지원하는 반팔 외 의류·리깅·실시간 천 시뮬레이션 (후속 범위)
- U3. 무신사 등 상품 이미지와 사이즈표의 시연용 사용 범위(이용약관 확인 필요)
- U4. 모델 가중치·생성 GLB의 팀 공유 수단(공유 드라이브 또는 Git LFS) 선택
