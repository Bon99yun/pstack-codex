# pstack for Codex CLI

[Lauren Tan의 pstack 0.15.51](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack)을 Codex CLI용으로 이식한 비공식 포크입니다. 원본 [MIT 라이선스](pstack/LICENSE)를 유지합니다. 상위 저장소의 `pstack/`은 원본이고, 이 브랜치의 [codex/pstack](pstack/)이 설치되는 플러그인입니다. [마켓플레이스](../.agents/plugins/marketplace.json)에는 이 플러그인만 등록했습니다.

**0.15.51-codex.4**는 역할 파일 7개와 선택형 로컬 실행기를 제공합니다. 이번 버전은 쓰기 경로의 심볼릭 링크를 실행 전에 검사하며, 통합 테스트는 로컬 합성 응답만 사용합니다. 평소에는 기존처럼 스킬만 사용해도 됩니다. 프로젝트 역할 설치, 위임, 작업 파일 쓰기, 결과 반영, 작업 폴더 정리는 각각 따로 선택합니다.

## 설치

`codex plugin`을 지원하는 CLI가 필요합니다. macOS의 Codex CLI 0.177.4에서 검증했습니다. **기본 브랜치와 다른 `pstack-codex` 브랜치를 지정**하세요.

```sh
codex plugin marketplace add Bon99yun/pstack-codex --ref pstack-codex
plugin_root=$(codex plugin add pstack@pstack-codex --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')
```

로컬 복제본을 사용한다면 위 명령 대신 다음을 실행하세요. 두 방법 중 하나만 사용합니다.

```sh
git clone --branch pstack-codex --single-branch https://github.com/Bon99yun/pstack-codex.git
cd pstack-codex
codex plugin marketplace add "$PWD"
plugin_root=$(codex plugin add pstack@pstack-codex --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')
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
- [실행 규칙](pstack/CODEX.md)에 따라 위임은 이번 작업에 대해 사용자가 직접 요청하고 세션 정책과 도구가 허용할 때만 가능합니다. 스킬 호출만으로는 위임하지 않습니다. 독립 조사와 쓰기 범위를 나누고 결과를 회수한 뒤 검토하고 종료합니다. 불가하면 직접 순차 수행하고 독립 검증을 생략한 사실을 밝힙니다. 이미 시작한 쓰기는 먼저 중단과 잔여 변경을 확인합니다.
- 작업 경로는 로드된 `SKILL.md` 기준입니다. 생성하는 프로젝트 스킬의 위치는 `.agents/skills/`입니다. 기록은 현재 대화, 사용자가 지정한 자료와 허용된 프로젝트 기록으로 한정합니다. 전역 대화 저장소를 훑지 않습니다.
- 설치나 호출로 감시 작업, 외부 전송, 커밋, PR, 병합, 배포를 시작하지 않습니다. 쓰기와 외부 작업은 요청과 현행 권한 안에서만 진행합니다. 이 규칙은 모델 지시입니다. 권한을 강제하는 경계는 호스트의 승인과 샌드박스입니다.
- 전용 클라우드 실행, 자동 예약, 공급자별 모델 배정, Benny 자동화 템플릿은 등록하지 않습니다. `make-bot-ui`는 사용자가 지정한 웹훅 또는 로컬 모의 서버로 작업합니다. 실제 네트워크, 모델, 화면 제어와 계정 권한에 따라 가능한 검증이 달라집니다.

## 실행기 찾기와 진단

프로젝트 루트에서 실행합니다. 관리 실행에는 POSIX, Git, Python 3.9 이상과 [실행기](pstack/scripts/pstack_codex.py) 상단에 명시한 패키지가 필요합니다. 아래 예시의 `uv`는 필요하면 의존성을 별도 환경에 내려받습니다. 사용자가 설치를 허용한 경우에만 사용하세요. 의존성을 이미 준비했다면 `uv run --no-project --script "$entry"`를 `python3 "$entry"`로 바꿔도 됩니다.

설치 직후에는 위에서 얻은 `plugin_root`로 [locate.py](pstack/scripts/locate.py)를 찾습니다. 나중에 쓰려면 **이 파일 하나만** 캐시 밖의 원하는 위치에 보관하고 `PSTACK_LOCATOR`를 그 경로로 지정하세요. 복제본에서는 `codex/pstack/scripts/locate.py`의 절대 경로를 쓸 수 있습니다. 각 호출에서 새 app-server의 `skills/list`로 현재 프로젝트에 활성화된 `pstack@pstack-codex`의 `pstack:swarm` 위치를 확인합니다. 비활성·누락·중복이면 중단합니다. 플러그인 캐시 경로나 버전을 추측하지 않습니다.

```sh
PSTACK_LOCATOR="$plugin_root/scripts/locate.py"
pstack_codex() {
  local entry
  entry=$(python3 "$PSTACK_LOCATOR") || return 2
  uv run --no-project --script "$entry" "$@"
}
pstack_codex doctor
```

`doctor`는 모델에 질문을 보내지 않습니다. CLI 경로·버전, 설치본 경로·버전, 실험적 프로토콜 스키마, 관리 실행 및 종료 도구 지원, 프로젝트 역할 파일, CLI 기본 모델·추론 강도·샌드박스와 `model/list` 조합을 출력합니다. 프로젝트 설정을 읽고 임시 스레드를 초기화하므로 승인된 프로젝트에서 사용하세요. 프로토콜 지원은 특정 채팅에 도구가 실제로 노출됐다는 보장이 아닙니다. 미지원 환경에서는 해당 기능을 중단하고 현재 세션에서 안전한 부분을 직접 순서대로 수행하세요.

## 1. 현재 Codex 세션에서 역할 사용

```sh
pstack_codex agents install
pstack_codex agents status
```

신뢰하는 Git 프로젝트의 `.codex/agents/`에 [TOML 7개](pstack/agents/)와 소유·해시 기록을 만듭니다. 프로젝트 신뢰, 설정, 위임 기능 자체는 변경하지 않습니다. 새 세션에서 실제 `spawn_agent`의 `agent_type` 목록에 역할이 있는지 확인하세요. 예를 들어 다음처럼 요청할 수 있습니다.

```text
$pstack:swarm pstack-explorer와 pstack-verifier에 로그인 경로와 테스트를 각각 읽기 전용으로 맡기고 결과를 회수해 줘. 도구가 없으면 직접 순서대로 조사해 줘.
```

| 계획의 role | 네이티브 이름 | 용도 |
|---|---|---|
| explorer | pstack-explorer | 실행 경로 조사 |
| implementer | pstack-implementer | poteto-mode 구현과 검증 |
| reviewer | pstack-reviewer | 결함 검토 |
| verifier | pstack-verifier | 독립 검증 |
| writer | pstack-writer | 문서 작성 |
| experimenter | pstack-experimenter | 조건을 고정한 실험 |
| comment-sicko | pstack-comment-sicko | 주석·억제 지시 검토 |

기본 템플릿은 모델·추론 강도·권한·샌드박스·공급자를 지정하지 않아 호스트의 상속 규칙이 적용됩니다. 같은 이름의 기존 파일이나 역할, 수정된 설치본을 덮어쓰지 않습니다. 특정 역할의 모델을 직접 지정하려면 아래 라우팅 형식으로 만든 파일을 `agents install --routes routes.json` 또는 `agents update --routes routes.json`에 전달하세요. 업데이트 때 옵션을 생략하면 기존 선택을 유지하고 빈 객체 `{}`를 지정하면 기본 상속으로 돌립니다.

## 2. 터미널에서 실행 수와 복구를 관리하는 작업

이 경로는 [RUNS.md](pstack/RUNS.md)의 별도 로컬 실행입니다. 같은 작업을 현재 채팅과 실행기에 동시에 맡기지 마세요. 현재 채팅의 위임 제한을 우회하는 용도로 사용할 수 없습니다. 일반 스킬 호출이나 역할 설치만으로 실행되지 않습니다.

### 읽기와 쓰기

```sh
launcher=$(python3 "$PSTACK_LOCATOR")
examples="$(dirname "$launcher")/../examples"
pstack_codex check "$examples/inspect.json"
pstack_codex run "$examples/inspect.json" --delegate
pstack_codex status inspect-demo
```

[읽기 예제](pstack/examples/inspect.json)는 README와 테스트를 조사합니다. `check`는 계획 형식과 경로를 검사합니다. `run`과 `resume`에서 `--delegate`는 이번 계획에 위임 요청과 권한이 모두 있음을 호출자가 확인하는 표시입니다. 도구가 자연어 동의 여부를 판독할 수는 없습니다. 쓰기에는 `--allow-write`도 필요합니다. 모델 사용량이 발생합니다. 같은 ID의 실행이 이미 있으면 상태를 먼저 조회하고, 새 작업은 예제를 복사해 고유한 ID와 실제 범위를 지정하세요.

```sh
pstack_codex check "$examples/edit.json"
pstack_codex run "$examples/edit.json" --delegate --allow-write
pstack_codex status docs-demo
pstack_codex diff docs-demo setup
```

쓰기 계획의 `check`는 커밋이 있는 Git 프로젝트 루트에서 실행합니다. 계획과 역할 템플릿을 읽고 현재 경로의 각 구성 요소, Git 인덱스와 기준 커밋의 경로·파일 유형을 검사합니다. 대상 파일 본문을 읽거나 링크의 목적지를 따라가지 않습니다. 예를 들어 `manual -> docs`라면 `manual/index.md` 하나만 지정해도 거부합니다. 실제 경로인 `docs/index.md`를 한 작업에만 맡기세요. `문서/사용 안내.md`처럼 한글과 공백이 있는 경로도 쓸 수 있습니다. `check`는 작업을 시작하거나 권한을 부여하지 않습니다.

[쓰기 예제](pstack/examples/edit.json)는 두 문서를 별도 worktree에 만듭니다. 결과를 검토하고 해당 파일의 반영과 정리를 각각 승인했을 때만 아래 명령을 실행하세요. 다른 작업 `checks`도 따로 검토합니다.

```sh
pstack_codex apply docs-demo setup --confirm
git diff -- docs/local-setup.md
git status --short -- docs/local-setup.md
pstack_codex cleanup docs-demo setup --confirm
```

### 계획과 권한

- 한 계획은 1~32개 작업을 받습니다. 실행 ID와 작업 ID는 영문 소문자로 시작하는 1~48자의 소문자·숫자·밑줄·하이픈입니다. `max_parallel`은 1~8, 기본 1입니다. 동일 Git 저장소의 연결된 worktree도 동시에 한 실행만 허용합니다. CLI 설정에 더 낮은 동시 한도가 있으면 요청을 거부합니다.
- `max_depth`의 기본값은 1입니다. 0은 실행을 막고 2 이상은 거부합니다. 관리 실행기는 각 작업마다 `codex app-server --stdio`로 임시 루트 스레드 하나를 엽니다. 작업자에서 `agents.enabled=false`를 적용하고 `config/read`로 확인합니다. `PSTACK_WORKER_DEPTH`로 실행기 재진입도 막습니다. 다른 세션의 `spawn_agent`, 별도로 띄운 프로그램, 환경을 지운 프로세스까지 제어하지는 않습니다.
- 관리 실행은 새 CLI 프로젝트의 유효 설정을 기준으로 합니다. 채팅 안에서만 변경한 설정은 전달되지 않습니다. 읽기는 읽기 전용으로 제한합니다. 쓰기는 기존 `workspace-write`에 추가 쓰기 루트가 없어야 하며 샌드박스·승인 정책·공급자가 달라지면 중단합니다. 별도 권한 프로필이나 대화형 승인 요청은 직접 검토해야 합니다.
- `write_paths`를 생략하면 읽기 전용입니다. implementer, writer, experimenter만 저장소 기준의 파일 또는 디렉터리를 소유할 수 있습니다. 절대 경로, 상위 경로, 패턴, 예약 경로, 대소문자와 유니코드 정규화를 고려한 중복·상하위 충돌을 거부합니다. 현재 쓰기 경로에 심볼릭 링크나 다중 하드 링크 파일이 있거나 인덱스·기준 커밋의 쓰기 범위에 심볼릭 링크나 서브모듈이 있으면 중단합니다. 로컬에서만 지운 링크도 새 worktree의 HEAD에 남습니다.
- `run`과 `resume`은 대기 작업의 경로를 다시 검사합니다. 실행기는 작업 폴더와 결과를 검사하고, `apply`는 Git 사전 확인 후 실제 반영 전에 대상 경로와 로컬 변경을 다시 확인합니다. 검증과 Git 실행 전체가 하나의 원자적 작업은 아니므로 반영 중에는 다른 프로그램으로 경로를 바꾸지 마세요. OS 샌드박스의 쓰기 단위는 worktree입니다. 범위 밖 편집이 생기면 실패로 기록하고 폴더를 보존합니다. 외부 서비스나 신뢰하지 않는 도구의 부작용까지 격리할 수 없습니다.

### 모델과 결과

계획의 `routes`는 역할별 객체입니다. 예를 들어 `{"reviewer":{"model":"선택한 모델 ID","effort":"선택한 강도"}}`에서 값을 `doctor`의 실제 목록에 맞춰 지정합니다. 프로젝트 역할의 `--routes` 파일에는 이 객체만 넣습니다. 관리 계획은 프로젝트 역할 파일의 재정의를 가져오지 않습니다. 작업별 `model`과 `effort`가 같은 필드의 역할 설정에 우선하며, 생략하면 CLI의 유효 기본값을 사용합니다. 요청한 조합은 app-server `model/list`의 `supportedReasoningEfforts`로 확인합니다. 지원되지 않는 조합, 임의 대체나 실제 선택 불일치는 중단합니다.

실행기는 `turn/start.outputSchema`에 [result.json](pstack/schemas/result.json)을 전달합니다. 완료된 동일 스레드·턴의 최종 메시지를 다시 JSON Schema로 검증하고 작업 ID, 근거, 실제 변경 경로를 대조합니다. `PASS`만 성공입니다. `ISSUES`와 `BLOCKED`는 인계로 남습니다. 결과 JSON에는 작업별 상태·시도·모델·스레드·턴·근거·경로와 합계가 있습니다. 정상 완료는 종료 코드 0, 미완료·실패가 포함된 보고서는 1, 거부·입력 오류는 2입니다.

### 취소, 재개, 반영과 복구

```sh
# 실행 중인 경우 다른 터미널에서 같은 프로젝트와 실행기를 사용합니다.
pstack_codex cancel inspect-demo
pstack_codex status inspect-demo
pstack_codex resume "$examples/inspect.json" --delegate
```

- `timeout_seconds`는 작업자 CLI 시도당 1~3600초, 기본 300초입니다. 사전 확인, Git 작업과 종료 확인 시간은 별도입니다. `cancel`은 요청입니다. `status`에서 종료와 잔여 상태를 확인하세요. 중단 시 `turn/interrupt`를 요청하고 실행기와 별개인 감시 프로세스가 해당 CLI 프로세스 그룹과 관측한 자식을 정리합니다. 강제 종료 직전에 독립해 추적되지 않은 프로세스나 외부 요청의 취소는 보장하지 않습니다. 정리를 확인할 수 없으면 수동 점검으로 넘깁니다.
- 기본 재시도는 0회입니다. `idempotent: true`인 읽기 작업만 `retries`를 최대 2로 정할 수 있습니다. 일시적인 턴 실패·시간 초과만 남은 예산으로 재시도합니다. 기본 재개는 대기 작업만 실행합니다. 중단·취소된 멱등 읽기는 `--retry-interrupted`를 별도로 지정해 남은 예산만 쓸 수 있습니다. 성공, 실패한 쓰기와 중단된 쓰기는 재실행하지 않습니다.
- 체크포인트와 패치는 `${XDG_STATE_HOME:-$HOME/.local/state}/pstack-codex/<실행 ID>/`에 남습니다. 폴더 0700, 파일 0600으로 저장하고 체크포인트는 원자적으로 교체합니다. 프롬프트나 전체 대화는 저장하지 않지만 결과 요약·근거·패치에 민감한 정보가 들어갈 수 있습니다. 손상이나 권한 오류가 나면 원본을 보존하고 직접 대조하세요. 체크섬은 손상 탐지용입니다. 같은 사용자에 의한 변조까지 인증하지 않습니다.
- 압축이나 재시작 후에는 정확한 실행 ID로 `status`를 조회합니다. 복구 대상은 작업별 진행 상황·요약·증거·인계와 대기열입니다. 임시 스레드의 대화 전체는 다시 열지 않습니다. 재개에는 같은 버전, 사용자, 프로젝트·브랜치·기준 커밋과 같은 내용의 원래 계획, 현재 권한이 필요합니다. 쓰기 계획에는 다시 `--allow-write`를 명시합니다. 실패·중단된 작업의 `worktree`를 찾아 미반영 결과를 검토하세요. 계획, 체크포인트나 폴더를 임의로 바꿔 재시도하지 마세요.
- 읽기는 현재 프로젝트를 봅니다. 쓰기는 커밋된 HEAD에서 시작하므로 사용자의 미커밋 변경을 복사하지 않습니다. `apply`는 보관한 패치와 현재 worktree를 대조하고 대상의 스테이징·미커밋·미추적·무시 파일과 충돌하면 멈춥니다. 통과하면 작업 파일에만 패치를 적용합니다. 자동 커밋·병합·푸시는 없습니다. 반영 도중 중단되면 `applying` 상태와 저장된 패치, 양쪽 파일을 먼저 대조합니다.
- `cleanup`은 소유권과 기준 커밋을 다시 확인합니다. 깨끗한 worktree 또는 반영본과 원본 패치가 모두 일치하는 worktree만 처리합니다. 후자는 해당 패치만 격리 폴더에서 역적용한 뒤 강제 옵션 없이 제거합니다. 잠금, 추가 편집, 충돌, 실패한 쓰기가 있으면 그대로 둡니다. 기록과 패치는 정리 후에도 남습니다.

## 하위 에이전트 종료 도구

호스트가 기본 `close_agent`를 제공하면 우선 사용합니다. 해당 도구가 없는 Codex CLI에서는 [실행기](pstack/scripts/pstack_codex.py)로 연 **새 세션**에서 `pstack.close_agent`를 사용할 수 있습니다. 플러그인 설치만으로 기존 Codex나 Orca 세션에 도구가 추가되지는 않습니다.

macOS의 Codex CLI 0.177.4와 Python 3.9에서 검증했습니다. 종료 세션만 직접 실행할 때는 Unix 소켓과 `websockets==15.0.1`이 필요합니다. 위에서 준비한 함수를 그대로 사용할 수 있습니다.

```sh
pstack_codex
```

실제 모델로 동작을 확인하려면 두 파일이 있는 테스트용 Git 저장소에서 다음처럼 한 번 실행합니다. 모델 사용량이 발생합니다. `--trace`는 CLI의 일반 오류 출력과 함께 수명 주기 이벤트를 표준 오류로 보냅니다. 로그에는 CLI가 출력한 프로젝트 정보가 포함될 수 있습니다.

```sh
pstack_codex --exec --trace \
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

실행 중인 작업을 먼저 마치고 잔여 결과를 점검하세요. 버전이 다른 체크포인트는 재개할 수 없습니다. Git 마켓플레이스는 다음과 같이 갱신합니다. 로컬 복제본이라면 첫 줄 대신 복제본에서 `git pull --ff-only origin pstack-codex`를 실행하세요.

```sh
codex plugin marketplace upgrade pstack-codex
codex plugin remove pstack@pstack-codex
plugin_root=$(codex plugin add pstack@pstack-codex --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')
PSTACK_LOCATOR="$plugin_root/scripts/locate.py"
pstack_codex doctor
```

프로젝트 역할도 갱신하려면 해당 Git 루트에서 `pstack_codex agents update`를 실행하고 새 세션을 엽니다. 제거 시에는 역할을 설치한 프로젝트에서 먼저 `pstack_codex agents remove`를 실행합니다. 수정된 파일이 있으면 덮어쓰거나 삭제하지 않고 중단합니다. 플러그인은 다음 명령으로 제거합니다. 별도 프로젝트 스킬, 체크포인트, 패치, 남긴 worktree와 로그는 보존됩니다.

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
uv run --no-project --script codex/test_workflow.py -v
python3 codex/verify.py
uv run --no-project --script codex/test_native.py
python3 codex/verify.py --source Bon99yun/pstack-codex --ref pstack-codex
uv run --no-project --script codex/test_native.py --source Bon99yun/pstack-codex --ref pstack-codex
```

`--output`을 생략한 `python3 codex/port.py`는 이식본을 다시 씁니다.

- `test_close_agent.py`는 종료 조건, 소유권·실행 중 거부, 이벤트 누락과 도구 등록을 검사합니다. `test_workflow.py`는 가짜 CLI와 실제 Git으로 충돌, 중단, 강제 종료, 권한, 재개, 재시도 및 불량 응답을 재현합니다.
- `verify.py`는 설치된 파일, app-server의 `plugin/list`와 `skills/list`, 명시 호출·순차 대체, 스크립트와 제거를 확인합니다. `test_native.py`는 역할 등록·사용·해제, 병렬 실행과 복구, 링크 경로 거부, 실제 CLI 패치 도구를 통한 한글 파일 쓰기·반영·정리를 확인합니다.
- 두 통합 테스트는 별도 임시 HOME·CODEX_HOME과 테스트용 설정을 만들고, 실제 CLI의 모델 요청에는 로컬 서버가 합성 응답을 보냅니다. 사용자 설정·인증 파일 경로를 받거나 복사하지 않습니다. 실모델의 응답 품질이나 계정별 모델 권한은 검증하지 않습니다.

원본 도구 테스트는 네트워크와 Bun, Node, npm을 사용할 수 있을 때 `bash codex/test-tools.sh`로 실행합니다. 외부 테스트 의존성을 임시 디렉터리에 설치합니다. 실제 TLC와 Lean 검사는 각각 `TLA2TOOLS`와 `LEAN_SYSROOT`가 없으면 건너뜁니다.

관련 공식 문서는 [플러그인 패키징](https://developers.openai.com/plugins/build/plugins), [스킬 호출 정책](https://developers.openai.com/codex/skills/), [Codex 하위 에이전트](https://learn.chatgpt.com/docs/agent-configuration/subagents), [비대화형 실행](https://learn.chatgpt.com/docs/non-interactive-mode), [app-server](https://developers.openai.com/codex/app-server/)에서 확인할 수 있습니다.
