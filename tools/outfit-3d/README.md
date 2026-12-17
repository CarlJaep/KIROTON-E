# Outfit 3D Model

사진과 치수 정보에서 3D 인체와 교체 가능한 기본 반팔 티셔츠를 생성하는 KIROTON-E의 모델링 도구다. Python에서 입력 사진을 분석하고 Blender에서 메시를 생성한 뒤, 웹에서 함께 불러올 수 있는 세 가지 GLB를 같은 좌표계로 저장한다.

## 필수 환경

- Python 3.12
- Blender 5.0
- CPU로 실행할 수 있으며 유료 API나 클라우드 GPU가 필요 없다.

최초 실행 시 인체 사진 분석에 사용하는 MediaPipe 공개 모델(약 5.8MB)을 무료로 내려받는다. 인체 사진 없이 표준 아바타를 생성할 때는 이 모델을 다운로드하지 않는다. 의류와 인체의 CC0 기반 메시 및 변형 데이터는 이 저장소에 포함되어 있다.

## 설치와 실행

저장소 루트에서 아래 명령을 실행한다. Windows PowerShell 기준이다.

```powershell
Set-Location tools/outfit-3d
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe generate.py --sample --output generated/sample --preview
```

`--sample`은 공개 인체 사진과 흰 티셔츠 기준 사진을 자동으로 다운로드한다. Blender가 PATH에 없으면 `--blender "C:/Program Files/Blender Foundation/Blender 5.0/blender.exe"`를 명령에 추가한다.

macOS 또는 Linux에서는 가상 환경의 Python 경로를 `.venv/bin/python`으로 바꾸고, 필요하면 `--blender`에 설치 경로를 전달한다.

## 직접 찍은 사진과 상품 이미지 사용

```powershell
& .\.venv\Scripts\python.exe generate.py --person "C:/photos/person.jpg" --shirt "C:/photos/tshirt.png" --height 1.75 --shirt-length 0.64 --output generated/custom
```

인체 사진은 머리와 발, 어깨와 골반이 잘 보이는 전신 정면 사진을 사용한다. 같은 사람의 측면 사진은 `--side`로 두 장까지 반복 전달하고, 후면 사진은 `--back`으로 전달할 수 있다. 정면과 후면은 폭·신체 관절 높이와 간격 추정, 측면은 앞뒤 두께 및 몸통 중심선 추정에 사용된다. 정면 사진만 있으면 두께는 폭을 기반으로 근사한다. 체형 윤곽 측정이 실패하면 다시 촬영할 수 있도록 오류를 반환한다. `--person`을 생략하면 표준 성인 남성 아바타를 사용한다. 티셔츠 사진은 정면으로 평평하게 펼친 기본 반팔 옷이나 투명 배경 PNG를 권장한다.

배경과 옷의 색상이 비슷하거나 상품 사진에 다른 물체가 포함되어 있다면, 원본 크기와 같은 흰색 전경·검은색 배경 이미지 경로를 `--mask`에 전달한다. `--height`는 실제 신장, `--shirt-length`는 상품 사이즈표의 총장(미터)이다. 생략하면 각각 1.75m와 0.64m를 가정한다.

## 출력

| 파일 | 용도 |
| --- | --- |
| `body.glb` | 인체의 독립 3D 메시 |
| `tshirt.glb` | 교체 착용 가능한 의류 메시. 목·소매·밑단이 열려 있다. |
| `outfit.glb` | 인체, 티셔츠, 기본 바지를 포함한 전체 착용 모델 |
| `fit-report.json` | 부위별 추정·모델 치수와 관절 비율, 착용 보정 결과, 잔여 면 교차 수 |
| `glb-verification.json` | 독립 GLB 재로딩, 좌표와 메시 일치, 인체 높이, 의류 입구 검증 |
| `analysis/` | 사진 마스크·원단 텍스처·추정 비율 데이터 |

모든 GLB는 미터 단위의 glTF 좌표계를 사용한다. 웹에서는 `body.glb`와 `tshirt.glb`를 같은 원점에서 불러오면 일치하는 위치에 놓인다. `outfit.glb`의 `Body`, `Tshirt`, `BaseTrousers`는 독립 노드다. 웹에서 교체 착용을 구현할 때 `Tshirt` 노드를 표시하거나 제거할 수 있다.

## 코드에서 담당하는 기능

- `generate.py` — 입력 검사와 전체 생성 순서를 실행하는 진입점
- `analyze_images.py` — MediaPipe 자세 추정, 의류 배경 분리, 몸통·목·소매 윤곽과 실제 색상의 원단 텍스처 추출
- `body_shape.py` — 사람의 분할 마스크에서 정면 폭과 측면 두께, 머리·목·팔·다리의 사용 가능한 비율 추정
- `build_outfit.py` — 인체 변형, 의류 메시 변형, 기하학적 여유와 충돌 보정, Blender GLB 내보내기
- `verify_outfit.py` — 결과 GLB의 구조와 의류 개구부, 좌표 일치 확인
- `assets.py` — 포함된 CC0 형상 데이터 준비, 무료 모델과 공개 참고 사진 캐시 및 해시 검증

## 현재 구현 범위

이 버전은 성인 남성 기반 아바타와 기본 반팔 티셔츠를 대상으로 한다. 사진에서 분석한 체형 비율로 아바타를 변형하며 얼굴과 손의 세부 형상은 기반 메시를 사용한다. 의류는 사진에서 관찰한 윤곽과 색상으로 근사한다. 실제 착용 중인 옷의 두께, 자세, 카메라 원근에 따라 측정 오차가 발생한다. 옷의 총장이 가정값이면 체형에 맞춰 의류 폭을 넓혀 시각적으로 착용 상태를 생성하며, 이 경우 `shirt_fit.visual_fit_enlarged_to_body`가 보고서에 기록된다. 실측 의류 사이즈와 물성에 따른 착용 가능 여부는 별도 검증이 필요하다.

착용 시 티셔츠와 인체 및 바지 사이의 면 교차를 검사하며, 남은 면 교차가 있는 경우 생성 결과와 함께 경고와 보고서를 제공한다. Windows, Python 3.12, Blender 5.0.1에서 아래 두 가지 실행을 검증했다.

| 입력 | 검증 결과 |
| --- | --- |
| 공개 인체 사진 및 공개 셔츠 사진, 신장 1.75m, 총장 0.64m | GLB 3개 재로딩, 의류 입구 4개, 좌표 일치, 잔여 면 교차 0건 |
| 투명 배경 셔츠 이미지, 표준 인체 신장 1.68m, 총장 0.60m | GLB 3개 재로딩, 의류 입구 4개, 좌표 일치, 잔여 면 교차 0건 |

## 출처

인체·의류 기반 데이터 및 공개 사진 출처는 [assets/README.md](assets/README.md)에 기록되어 있다.
