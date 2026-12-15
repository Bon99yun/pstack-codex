# 로컬 마켓에서 설치하고 제거하기

현재 복제본의 pstack을 설치하고 새 Codex 세션에서 사용할 수 있는지 확인한 다음 플러그인과 마켓을 각각 제거합니다.

## Sub-features

- `install-source` 로컬 마켓에 있는 미설치 플러그인을 찾습니다.
- `install-enable` 설치 경로와 버전을 확인하고 같은 출처에서 다시 설치합니다.
- `install-list` 활성 상태와 새 세션에서 사용할 수 있는 스킬을 조회합니다.
- `install-remove` 플러그인만 제거한 상태와 마켓까지 제거한 상태를 구분합니다.

## How to get to it (user POV)

- [로컬 설치 안내](../../../../README.md#workflows-and-launcher)의 `codex plugin marketplace add`에 현재 체크아웃 루트를 지정합니다.
- `codex plugin add pstack@pstack-codex`로 설치합니다. 설치 위치가 필요하면 같은 명령에 `--json`을 붙입니다.
- `codex plugin list --marketplace pstack-codex`로 상태를 봅니다. `--available --json`으로 미설치 항목까지 확인할 수 있습니다.
- `codex plugin remove pstack@pstack-codex`와 `codex plugin marketplace remove pstack-codex`로 각각 제거합니다. 마켓 목록은 `codex plugin marketplace list --json`으로 봅니다.

## Driving it with probe.py

Preconditions:

- [공통 준비](./README.md)를 마치고 빈 프로필에서 시작합니다. 마켓이 가리키는 `codex/pstack/`이 현재 체크아웃에 있어야 합니다.

- **전체 경로.** `pstack_proof=$(.agents/skills/verify-pstack-codex/scripts/probe.py install) && cat "$pstack_proof"`를 실행하세요.
- **등록.** 첫 목록은 `marketplaces`가 비어 있습니다. 등록 후 `available`의 유일한 항목은 로컬 `codex/pstack`의 `pstack@pstack-codex`이고 `installed`와 `enabled`는 모두 `false`입니다.
- **설치와 재설치.** JSON 방식으로 얻은 `installedPath`가 이번 임시 프로필 안에 있고 버전은 `0.15.51-codex.15`입니다. 기본 형식으로 다시 설치해도 `installed` 목록에 활성 항목이 한 개만 있어야 합니다.
- **사용 가능 여부.** 표의 `installed, enabled`와 `skills/list 61 enabled`를 확인하세요. 설치 파일 대조까지 끝나면 `Ready install`이 나옵니다.
- **제거.** `Cache absent`와 미설치 항목 복귀를 확인하세요. 마켓까지 제거한 후에는 다시 빈 목록이고 마지막 줄은 `PASS install`입니다.

## Gotchas

- 마켓 등록만으로는 스킬이 설치되지 않습니다. CLI가 정상 종료해도 출처·버전·스킬 수가 다르면 실패입니다.
- 같은 복제본에서 재설치하는 경로입니다. GitHub 설치, 원격 갱신, 이전 버전에서의 마이그레이션은 별도 검증 대상입니다.
