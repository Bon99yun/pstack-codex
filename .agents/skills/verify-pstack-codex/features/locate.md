# 활성 실행기와 스킬 찾기

설치 캐시의 구조를 추측하지 않고 현재 프로젝트에서 사용할 수 있는 실행기, 플러그인 루트, 스킬 폴더를 찾습니다.

## Sub-features

- `locate-launcher` 실행기 파일을 찾습니다.
- `locate-root` 활성 플러그인의 루트를 찾습니다.
- `locate-skill` 이름으로 스킬 폴더를 찾고 잘못된 이름은 거부합니다.

## How to get to it (user POV)

- [실행기 찾기](../../../../codex/README.md#실행기-찾기와-진단)에서 복제본 `codex/pstack/scripts/locate.py` 또는 설치본 `scripts/locate.py`를 사용합니다. 설치본에서 이 파일 하나를 따로 보관할 수도 있습니다.
- 인수가 없으면 실행기, `--root`는 플러그인 루트, `--skill statechart`는 해당 스킬 디렉터리를 출력합니다.

## Driving it with probe.py

Preconditions:

- [공통 준비](./README.md)를 마치고 `swarm`과 `statechart`가 활성화돼 있어야 합니다. 설치 응답의 `installedPath`를 기준으로 비교하세요.

- **전체 경로.** `pstack_proof=$(.agents/skills/verify-pstack-codex/scripts/probe.py locate) && cat "$pstack_proof"`를 실행하세요. 복제본과 설치본, 설치본에서 따로 복사한 도구로 아래 조회를 각각 수행합니다.
- **실행기.** 인수 없는 조회는 종료 코드 0과 설치 루트 아래 `scripts/pstack_codex.py`의 절대 경로를 반환합니다.
- **루트.** `--root`의 결과는 설치 응답의 `installedPath`와 같아야 합니다.
- **스킬.** `--skill statechart`는 그 루트 아래 `skills/statechart`를 반환합니다. 경로를 조회할 때 실행기나 모델 검사기를 시작하지 않습니다.
- **거부.** `--skill missing`, `--skill pstack:statechart`, `--skill ../statechart`는 각각 종료 코드 1과 빈 표준 출력이어야 합니다.
- **제거 후 재조회.** 플러그인을 제거한 뒤에는 따로 저장한 도구의 `--root`도 종료 코드 1과 빈 표준 출력을 반환해야 합니다. 마지막 줄은 `PASS locate`입니다.

## Gotchas

- `--skill`은 접두사가 없는 이름을 받습니다. 요청한 이름이 비활성·누락·중복이면 캐시를 검색해 다른 설치본으로 대체하지 마세요.
- 별도로 저장해 둔 과거 버전의 도구는 이 실행에서 검증하지 않습니다. 실행기를 찾았다는 사실만으로 관리 실행의 의존성이 준비됐다고 판단하지 마세요.
