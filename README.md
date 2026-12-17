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

### 시작하기

1. `.env.example`을 `.env`로 복사한다. 모듈별 `FITMIRROR_BODY|GARMENT|RECOMMEND`를 `mock`으로 두면 다른 모듈 없이 독립 개발할 수 있다.
2. 담당 Task는 `tasks.md`의 "팀원별 담당 Task 요약"을 본다.
3. 각자 `feature/*` 브랜치에서 개발하고 Pull Request로 `main`에 병합한다.
4. 기존 3D 생성 도구(`tools/outfit-3d/`, `codex/starfall-3d` 브랜치)와 `models/`는 이동·수정하지 않는다.
5. 환경 구성과 비-Git 자산 공유는 `docs/setup.md`, `docs/assets.md`를 따른다(Task 2.2에서 작성).
