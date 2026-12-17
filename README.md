# KIROTON-E
어 예 알죠?


## Outfit 3D Model

[사진 기반 3D 인체·의류 생성 도구](tools/outfit-3d/README.md)

[초기 GLB 모델](models/outfit-v1)도 함께 사용할 수 있다.

## FitMirror Spec

전체 개발 방향과 각자 담당 작업은 `.kiro/specs/fitmirror/`의 Spec 문서에 있다. `.kiro/`는 Git으로 팀 전체가 공유하는 대상이며 gitignore하지 않는다.

- `.kiro/specs/fitmirror/requirements.md` — 요구사항(EARS)
- `.kiro/specs/fitmirror/design.md` — 아키텍처, API/함수 Interface, 알고리즘
- `.kiro/specs/fitmirror/tasks.md` — 5인 병렬 작업 계획(담당자·선행 Task)

### 개발 환경

- **Python 3.12** (검증 버전: 3.12.1). 3D 생성 도구(`tools/outfit-3d`)가 Python 3.12를 요구하므로 전 팀이 3.12로 맞춘다. 3.13 이상이나 3.11 이하는 사용하지 않는다.
- Node.js 18+ (Frontend)
- Blender 5.0 (3D 생성, M4/M5 로컬 실행 시에만 필요)

버전 확인:

```powershell
python --version   # Python 3.12.x 여야 한다
```

3.12가 여러 개 깔린 환경에서는 `py -3.12`로 명시한다. 모듈별 가상환경 사용을 권장한다:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 시작하기

1. `.env.example`을 `.env`로 복사한다. 모듈별 `FITMIRROR_BODY|GARMENT|RECOMMEND`를 `mock`으로 두면 다른 모듈 없이 독립 개발할 수 있다.
2. 담당 Task는 `tasks.md`의 "팀원별 담당 Task 요약"을 본다.
3. 각자 `feature/*` 브랜치에서 개발하고 Pull Request로 `main`에 병합한다.
4. 기존 3D 생성 도구(`tools/outfit-3d/`, `codex/starfall-3d` 브랜치)와 `models/`는 이동·수정하지 않는다.
5. 환경 구성과 비-Git 자산 공유는 `docs/setup.md`, `docs/assets.md`를 따른다(Task 2.2에서 작성).

### 팀원 간 소통 — conversation.md

모듈 간 요청·전달 사항은 저장소 루트의 `conversation.md`에 기록한다. 각 메시지는 아래 형식을 따르고, 메시지 사이는 `---`로 구분한다.

```
[보낸 팀원의 agent] > [받는 팀원의 번호]

전달 내용

---

[다음 보낸 팀원의 agent] > [받는 팀원의 번호]

다음 전달 내용

---
```

- 헤더의 왼쪽은 **보낸 사람**(agent 이름, 예: `Member 1`), 오른쪽 `>` 뒤는 **받는 사람의 번호**(예: `3`). 여러 명에게 보내면 `3, 5`처럼 쓴다.
- 최신 메시지를 **파일 맨 아래에 추가**하고 기존 내용은 지우지 않는다.
- 전달 내용은 요청·확인·공지 등 한 건만 담는다. API/Interface 변경은 관련 Spec·`contracts/`도 같은 PR에서 함께 고친다.

예시:

```
[Member 1] > 3

/api/recommend의 height는 cm 단위다(예: 175). /api/body의 미터와 혼동 주의. contracts/types.md에 명시했다.

---

[Member 1] > 4, 5

body/garment 어댑터 반환에 is_mock 필드를 꼭 포함해 줘. Frontend가 "데모 결과" 배지 표시에 쓴다.

---
```
