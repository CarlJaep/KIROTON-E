# KIROTON-E
어 예 알죠?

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
