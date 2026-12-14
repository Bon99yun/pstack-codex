# pstack for Codex CLI

[Lauren Tan의 pstack 0.15.51](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack)을 Codex CLI용으로 이식한 비공식 포크입니다. 원본 [MIT 라이선스](pstack/LICENSE)를 유지합니다. 상위 저장소의 `pstack/`은 원본이고, 이 브랜치의 [codex/pstack](pstack/)이 설치되는 플러그인입니다. [마켓플레이스](../.agents/plugins/marketplace.json)에는 이 플러그인만 등록했습니다.

## 설치

`codex plugin`을 지원하는 CLI가 필요합니다. macOS의 Codex CLI 0.177.4에서 검증했습니다. **기본 브랜치와 다른 `pstack-codex` 브랜치를 지정**하세요.

```sh
codex plugin marketplace add Bon99yun/pstack-codex --ref pstack-codex
codex plugin add pstack@pstack-codex
```

로컬 복제본을 사용한다면 위 명령 대신 다음을 실행하세요. 두 방법 중 하나만 사용합니다.

```sh
git clone --branch pstack-codex --single-branch https://github.com/Bon99yun/pstack-codex.git
cd pstack-codex
codex plugin marketplace add "$PWD"
codex plugin add pstack@pstack-codex
```

로컬 방식은 복제본을 유지해야 합니다. 같은 이름의 마켓플레이스가 이미 있으면 `codex plugin marketplace list`로 출처부터 확인하세요. 설치 후 새 Codex 세션을 열고 아래처럼 입력합니다. 셸에서 `codex exec`로 전달할 때는 달러 기호가 확장되지 않게 작은따옴표로 감쌉니다.

```text
$pstack:poteto-help 이 저장소에서 버그를 조사하려면 어떤 스킬을 쓰면 돼?
$pstack:how 로그인 요청이 검증되는 경로를 읽기 전용으로 설명해 줘.
$pstack:poteto-mode 검색 오류를 재현하고 최소 수정한 뒤 같은 조건에서 검증해 줘. 커밋은 하지 마.
$pstack:arena 두 설계를 직접 순서대로 비교하고 구현 없이 장단점만 알려 줘.
$pstack:swarm 하위 에이전트 2개로 프론트와 백엔드를 각각 읽기 전용으로 점검해 줘.
```

## 동작과 한계

- [스킬 60개](pstack/skills/)와 [플레이북 22개](pstack/skills/poteto-mode/playbooks/)를 제공합니다. 모든 스킬은 명시 호출 전용입니다. 원본의 모델 지정 및 자동 실행 설정은 가져오지 않습니다. `setup-pstack`은 현재 세션의 선호 설정을 점검합니다. 사용자 요청과 승인 없이 설정 파일을 쓰지 않습니다.
- [실행 규칙](pstack/CODEX.md)에 따라 위임은 이번 작업에 대해 사용자가 직접 요청하고 세션 정책과 도구가 허용할 때만 가능합니다. 스킬 호출만으로는 위임하지 않습니다. 독립 조사와 쓰기 범위를 나누고 결과를 회수한 뒤 검토하고 종료합니다. 불가하면 직접 순차 수행하고 독립 검증을 생략한 사실을 밝힙니다. 원본 에이전트 두 역할은 작업 지침과 댓글 점검표로 제공합니다.
- 작업 경로는 로드된 `SKILL.md` 기준입니다. 생성하는 프로젝트 스킬의 위치는 `.agents/skills/`입니다. 기록은 현재 대화, 사용자가 지정한 자료와 허용된 프로젝트 기록으로 한정합니다. 전역 대화 저장소를 훑지 않습니다.
- 설치나 호출로 감시 작업, 외부 전송, 커밋, PR, 병합, 배포를 시작하지 않습니다. 쓰기와 외부 작업은 요청과 현행 권한 안에서만 진행합니다. 이 규칙은 모델 지시입니다. 권한을 강제하는 경계는 호스트의 승인과 샌드박스입니다.
- 전용 클라우드 실행, 자동 예약, 공급자별 모델 배정, Benny 자동화 템플릿은 등록하지 않습니다. `make-bot-ui`는 사용자가 지정한 웹훅 또는 로컬 모의 서버로 작업합니다. 실제 네트워크, 모델, 화면 제어와 계정 권한에 따라 가능한 검증이 달라집니다.

### 하위 에이전트 종료 도구

호스트가 기본 `close_agent`를 제공하면 우선 사용합니다. 해당 도구가 없는 Codex CLI에서는 [실행기](pstack/scripts/pstack_codex.py)로 연 **새 세션**에서 `pstack.close_agent`를 사용할 수 있습니다. 플러그인 설치만으로 기존 Codex나 Orca 세션에 도구가 추가되지는 않습니다.

macOS의 Codex CLI 0.177.4와 Python 3.9에서 검증했습니다. Unix 소켓, Python 3.9 이상과 `websockets==15.0.1`이 필요합니다. 아래 예시는 `uv`가 의존성을 별도 캐시에 준비합니다. 설치 시 `codex plugin add pstack@pstack-codex --json`에서 확인한 `installedPath`에 맞게 경로를 지정하세요. 다음은 기본 캐시를 사용한 예입니다.

```sh
launcher="${CODEX_HOME:-$HOME/.codex}/plugins/cache/pstack-codex/pstack/0.15.51-codex.2/scripts/pstack_codex.py"
uv run --no-project --script "$launcher"
```

실제 모델로 동작을 확인하려면 두 파일이 있는 테스트용 Git 저장소에서 다음처럼 한 번 실행합니다. 모델 사용량이 발생합니다. `--trace`는 CLI의 일반 오류 출력과 함께 수명 주기 이벤트를 표준 오류로 보냅니다. 로그에는 CLI가 출력한 프로젝트 정보가 포함될 수 있습니다.

```sh
uv run --no-project --script "$launcher" --exec --trace \
  '$pstack:swarm 하위 에이전트 두 개에 left.txt와 right.txt를 각각 읽기 전용으로 맡겨 줘. 두 결과를 회수하고 각각 종료한 뒤 파일 값과 종료 결과를 알려 줘.'
```

- 실행기는 현재 인증·승인·샌드박스 설정을 사용하는 로컬 [Codex app-server](https://developers.openai.com/codex/app-server/)와 CLI를 임시 Unix 소켓으로 연결하고, 실험적 `thread/start.dynamicTools`로 도구를 등록합니다. 서버 프로세스에만 `thread_unload_delay_secs=0`을 적용합니다. 실행기를 닫으면 서버도 종료되므로 CLI가 표시하는 임시 소켓 주소로 재접속할 수 없습니다.
- 모델은 결과를 회수한 뒤 자식별로 `pstack.close_agent`를 호출합니다. 인수 예시는 `{"target":"/root/left"}`입니다. 정확한 경로 또는 스레드 ID와 직접 생성한 자식인지 확인하고, 종료 상태를 관측한 유휴 자식만 구독 해제합니다. 실행 중이면 거부합니다. 취소할 때는 먼저 `interrupt_agent`로 중단을 확인합니다.
- 자식별로 `close_agent` → `thread/closed` → `unloaded`가 기록되고 마지막에 `parent_loaded=true`, `child_loaded=false`여야 합니다. 이벤트와 `thread/loaded/list` 양쪽에서 확인되지 않으면 성공을 반환하지 않습니다. [런타임 해제](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/core/src/agent/control/residency.rs) 후에도 대화 기록은 보존되어 추후 다시 로드될 수 있습니다. 별도 OS 프로세스의 종료까지 보장하지 않습니다.
- 이 경로는 모델의 도구 호출과 CLI 버전에 의존합니다. 도구를 사용할 수 없거나 호출이 거절되면 종료가 확인되지 않았다고 보고합니다. 실행기는 자식을 자동으로 생성하거나 강제 종료하지 않습니다.

### 선택 도구

- `show-me-your-work/scripts/log.sh`는 허용된 위치에 결정 기록을 추가합니다. `poteto-mode/scripts/worktree-audit.sh -b HEAD`는 로컬 Git 참조만 검사합니다. 원격 PR과 세션 사용 여부는 별도로 확인하세요.
- [PR 상태 점검](pstack/skills/poteto-mode/playbooks/babysit.md)에는 인증된 `gh`와 Bun이 필요합니다. 필요할 때만 `poteto-mode/scripts` 전체를 쓰기 가능한 임시 폴더에 복사하고 그 안에서 `bun install --frozen-lockfile --ignore-scripts`를 실행합니다. 대상 프로젝트에서 복사한 `watch-pr/watch-pr`의 절대 경로와 `--pr 번호 --status-only`를 사용합니다.
- [statechart](pstack/skills/statechart/SKILL.md)는 Node 22.18 이상 22.x 또는 23.6 이상, Bun 1.1.5 이상, Deno 2 이상 중 하나가 필요합니다. TLA+는 `TLA2TOOLS`에 TLC 1.7.4 JAR 경로, `JAVA`에 Java 실행 파일 경로를 지정할 수 있습니다. Lean은 4.34.1이 필요합니다. 기본적으로 mise 설치를 시도하지 않습니다. 사용자가 설치를 허용할 때만 해당 명령에 `PSTACK_ALLOW_INSTALL=1`을 붙입니다. 신뢰하는 모델과 뷰만 실행하고 출력은 새 디렉터리에 저장하세요.

## 업데이트 및 제거

Git 마켓플레이스는 다음과 같이 갱신합니다. 로컬 복제본이라면 첫 줄 대신 복제본에서 `git pull --ff-only origin pstack-codex`를 실행하세요. 변경 사항을 확인하고 플러그인 캐시를 다시 설치한 뒤 새 세션을 엽니다.

```sh
codex plugin marketplace upgrade pstack-codex
codex plugin remove pstack@pstack-codex
codex plugin add pstack@pstack-codex
```

제거하려면 다음 두 줄을 실행하세요. 별도로 생성한 프로젝트 스킬과 로그는 남습니다.

```sh
codex plugin remove pstack@pstack-codex
codex plugin marketplace remove pstack-codex
```

## 유지보수와 검증

저장소 루트에서 Python 3.9 이상으로 실행합니다. [port.py](port.py)는 Git이 추적하는 원본 스킬과 리소스를 변환하며 테스트 자료와 자동 설치 코드는 제외합니다. 호스트 전용 파일은 `NATIVE`와 `NATIVE_BOOKS`에 열거된 배포본 파일을 직접 편집합니다. 나머지는 변환기를 고친 뒤 재생성하세요. 원본 버전을 바꿀 때는 새 구문과 권한 요구를 검토하고 출처 및 플러그인 버전을 함께 갱신합니다.

```sh
python3 codex/port.py --check
python3 codex/port.py --output "$(mktemp -d)"
python3 codex/test_close_agent.py
python3 codex/verify.py
python3 codex/verify.py --source Bon99yun/pstack-codex --ref pstack-codex
```

`--output`을 생략한 `python3 codex/port.py`는 이식본을 다시 씁니다. `test_close_agent.py`는 종료 조건, 다른 부모의 자식과 실행 중인 자식에 대한 거부, 이벤트 누락 및 도구 등록을 오프라인으로 검사합니다. `verify.py`는 임시 HOME과 CODEX_HOME에서 설치된 파일, app-server의 `plugin/list`와 `skills/list`, 스크립트 실행, 제거를 확인합니다. Codex CLI가 명시한 스킬과 순차 대체 지시를 실제 요청에 넣는지 로컬 모의 응답 서버에서 검사합니다. 실제 모델의 위임·종료 검사는 위 실행기 예시로 별도 실행하세요.

원본 도구 테스트는 네트워크와 Bun, Node, npm을 사용할 수 있을 때 `bash codex/test-tools.sh`로 실행합니다. 외부 테스트 의존성을 임시 디렉터리에 설치합니다. 실제 TLC와 Lean 검사는 각각 `TLA2TOOLS`와 `LEAN_SYSROOT`가 없으면 건너뜁니다.

관련 공식 문서는 [플러그인 패키징](https://developers.openai.com/plugins/build/plugins), [스킬 호출 정책](https://developers.openai.com/codex/skills/), [Codex 하위 에이전트](https://learn.chatgpt.com/docs/agent-configuration/subagents)에서 확인할 수 있습니다.
