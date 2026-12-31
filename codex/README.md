# pstack for Codex CLI

[프로젝트 안내](https://bon99yun.github.io/pstack-codex/ko/) · [스킬 61개 찾아보기](https://bon99yun.github.io/pstack-codex/ko/skills/) · [English](../README.md) · [문서 지도](../llms.txt)

**[Bon99yun/pstack-codex](https://github.com/Bon99yun/pstack-codex)**는 [Lauren Tan(poteto)의 pstack 0.15.51](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack/README.md)을 OpenAI Codex CLI용으로 이식한 비공식 플러그인입니다. 터미널에서 개발하는 사람이 낯선 코드의 흐름을 따라가거나 버그를 재현하고 수정 결과를 검증할 때, 매번 Cursor용 지침을 Codex에 맞게 다시 쓰는 수고를 덜려고 만들었습니다. Cursor나 OpenAI가 운영하는 프로젝트는 아닙니다.

저장소 루트의 [원본 pstack](../pstack/)은 그대로 두고 [마켓플레이스](../.agents/plugins/marketplace.json)에는 [codex/pstack](pstack/)만 등록했습니다. **0.15.51-codex.19**부터 `arena`는 macOS에서 공식 서명된 Codex 0.180.0과 Claude Code 2.1.358도 허용합니다. 기존 macOS용 Codex 0.177.4와 Claude Code 2.1.347, Ubuntu x86-64용 여섯 빌드도 계속 지원합니다.

- [원본](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack)의 스킬 60개(원칙 24개 포함), 플레이북 22개, 에이전트 두 역할의 지침을 유지했습니다. 호출명과 하위 에이전트 도구를 Codex에 맞췄고, 위임은 현재 세션의 권한과 승인 조건을 따릅니다. [파일별 대조 결과](docs/pstack-fidelity.md)와 [pstack MIT 라이선스](pstack/LICENSE)를 확인할 수 있습니다.
- [Cursor Team Kit의 `deslop`](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/cursor-team-kit/skills/deslop/SKILL.md)을 [별도 MIT 고지](pstack/skills/deslop/LICENSE)와 함께 포함해 총 **61개**입니다. 커밋을 요청하면 스테이징한 변경을 검토하고 최종 상태에서 관련 검사를 다시 실행합니다.
- [선택형 실행기](pstack/RUNS.md)는 승인한 쓰기 작업을 별도 Git worktree에 두고 체크포인트에서 대기 작업을 재개합니다.
- `arena`는 문맥 격리나 다른 공급자의 참여를 확인할 수 없으면 익명 판정을 보류합니다. 별도 [macOS·Ubuntu x86-64 격리 심사](docs/arena.md)는 공개 가능한 Python 정수식이나 단일 함수만 받습니다. 전송마다 사용자가 내용을 확인하고 승인해야 하며 모델 사용료가 발생할 수 있습니다.

## 문제에 맞는 스킬 고르기

[스킬 61개 목록](https://bon99yun.github.io/pstack-codex/ko/skills/)이나 [한영 Markdown 색인](../docs/skills.md)에서 페이지 내 찾기로 용도나 이름을 검색하세요. 설치 후 새 Codex 세션에서 `$pstack:스킬이름` 뒤에 질문을 붙입니다.

| 하고 싶은 일 | 시작 방법 |
|---|---|
| 현재 대화에서 조사·설계·검증 | 설치 후 새 세션에서 `$pstack:poteto-help` |
| 로그인 요청을 어디서 거부하는지 추적 | [`$pstack:how`](https://bon99yun.github.io/pstack-codex/ko/skills/#how) |
| 지금의 구현을 선택한 이유 확인 | [`$pstack:why`](https://bon99yun.github.io/pstack-codex/ko/skills/#why) |
| 버그를 작은 회귀 테스트로 재현하고 수정 | [`$pstack:tdd`](https://bon99yun.github.io/pstack-codex/ko/skills/#tdd) |
| 변경한 함수가 다른 호출부에 끼칠 영향 확인 | [`$pstack:blast-radius`](https://bon99yun.github.io/pstack-codex/ko/skills/#blast-radius) |
| 코드 변경분 검토·정리 | [`$pstack:deslop`](https://bon99yun.github.io/pstack-codex/ko/skills/#deslop) 또는 커밋을 요청한 pstack 작업 |
| 독립적으로 작성한 여러 후보안 비교 | [`$pstack:arena`](https://bon99yun.github.io/pstack-codex/ko/skills/#arena) |
| 신뢰한 프로젝트에서 지정 역할로 위임 | `agents install` 후 새 세션에서 역할 노출 확인 |
| 별도 실행에서 순서·예산 관리와 패치 통합·재개 | `doctor`와 `check`로 점검하고 승인한 계획만 `run` |
| 자식 런타임 해제까지 확인 | 종료 도구를 추가하는 별도 세션을 명시적으로 시작 |

일상적인 스킬 사용에는 Python 실행기나 역할 설치가 필요 없습니다. 기존 개별 스킬과 이름이 같아도 `$pstack:` 접두사로 호출하려면 이 플러그인이 설치되어 있어야 합니다.

## 설치

Git과 `codex plugin`을 지원하는 CLI가 필요합니다. `CODEX_HOME`을 지정했다면 설치·진단·실행에 같은 절대 경로를 유지하세요. 아래 명령은 기본 브랜치 `main`에서 설치합니다. macOS나 Ubuntu x86-64에서 외부 심사를 사용하려면 [지원하는 CLI 버전과 격리 요건](docs/arena.md)을 먼저 확인하세요.

```sh
codex plugin marketplace add Bon99yun/pstack-codex
codex plugin add pstack@pstack-codex
codex plugin list --marketplace pstack-codex
```

`pstack@pstack-codex`의 버전과 `installed, enabled` 표시를 확인하세요. 아래의 선택형 실행기도 사용하려면 위 두 번째 명령 대신 Python 3으로 설치 경로를 저장합니다.

```sh
plugin_root=$(codex plugin add pstack@pstack-codex --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')
```

로컬 복제본을 사용한다면 아래 방법만 실행하세요. 이미 `.19` 복제본이 있다면 그 루트에서 `marketplace add`부터 시작합니다.

```sh
git clone --single-branch https://github.com/Bon99yun/pstack-codex.git
cd pstack-codex
codex plugin marketplace add "$PWD"
plugin_root=$(codex plugin add pstack@pstack-codex --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')
```

로컬 방식은 복제본을 유지해야 합니다. 같은 이름의 마켓플레이스가 이미 있으면 `codex plugin marketplace list`로 출처부터 확인하세요. 설치 후 새 Codex 세션을 열고 아래처럼 입력합니다. 셸에서 `codex exec`로 전달할 때는 달러 기호가 확장되지 않게 작은따옴표로 감쌉니다.

```text
$pstack:poteto-help 이 저장소에서 버그를 조사하려면 어떤 스킬을 쓰면 돼?
$pstack:how 로그인 요청이 검증되는 경로를 읽기 전용으로 설명해 줘.
$pstack:poteto-mode 검색 오류를 재현하고 최소 수정한 뒤 같은 조건에서 검증해 줘. 커밋은 하지 마.
$pstack:arena 이 캐시의 키 설계를 하위 에이전트들이 독립적으로 제안하고, 별도 심사자가 검토한 뒤 하나로 종합해 줘. 파일 변경은 하지 마.
$pstack:swarm 하위 에이전트 2개로 프론트와 백엔드를 각각 읽기 전용으로 점검해 줘.
```

이 저장소에서 시작했다면 `$pstack:how deslop은 테스트 도중 스테이징한 내용이 바뀌었는지 어떻게 알아내? 수정은 하지 마.`라고 물어보세요. [candidate.py](pstack/skills/deslop/scripts/candidate.py)의 `verify`가 검사 명령 전후에 `fingerprint`로 확인하는 항목과 답을 대조할 수 있습니다.

터미널에서 새 모델 턴을 요청하는 예시입니다. 현재 채팅에서 다른 스킬을 참고할 때는 로드한 `SKILL.md`에서 이웃 파일을 읽습니다.

```sh
codex exec --sandbox read-only '$pstack:how 로그인 경로를 추적하고 변경 없이 근거를 알려 줘.'
```

## 커밋 전 코드 정리

```text
$pstack:deslop 스테이징한 변경에서 정리할 부분만 알려 줘. 편집은 하지 마.
$pstack:deslop src/parser.py에서 이번에 추가한 중복 설명만 정리하고 테스트해 줘. 커밋은 하지 마.
$pstack:poteto-mode src/parser.py의 입력 오류를 고쳐 테스트하고 그 변경만 커밋해 줘. 푸시는 하지 마.
```

마지막 요청처럼 pstack 작업에서 새 커밋을 승인하면 현재 세션이 설치된 [deslop 절차](pstack/skills/deslop/SKILL.md)를 읽고 커밋마다 적용합니다. 커밋과 푸시를 함께 요청해도 같습니다. 별도 호출이나 Cursor Team Kit 설치는 필요 없습니다. PR·배포·자율 실행 자체는 커밋 권한을 주지 않습니다. 기존 커밋의 푸시만 요청하면 코드 정리, 추가 커밋, 이력 변경을 하지 않습니다.

1. 승인한 경로와 변경 구간만 확인합니다. 편집이 허용된 범위에서 코드와 같은 말을 반복하는 주석, 동등성이 입증된 중복 검사, 타입으로 대체 가능한 `any` 등을 한 번만 정리합니다. 입력·보안 경계, 오류 처리, 라이선스, 이유가 있는 주석은 유지합니다. 생성 파일이나 바이너리는 손으로 수정하지 않습니다. 글 편집은 `$pstack:unslop`, 주석 검토는 `$pstack:no-comments`를 사용합니다.
2. 부분 스테이징, 다른 사람의 변경과 섞인 구간, 승인 밖의 스테이징, 불명확한 범위에서는 중단합니다. [검증 도구](pstack/skills/deslop/scripts/candidate.py)는 Git과 Python 3.9 이상 표준 라이브러리로 작동합니다. 일반 브랜치의 기존 HEAD가 필요합니다. 스테이징하지 않은 변경이나 Git이 무시하지 않는 미추적 파일이 남아 있으면 검증 대상이 달라질 수 있어 중단합니다. 이를 해결하려고 다른 변경을 치우거나 일괄 스테이징하지 않습니다.
3. `snapshot`은 지정한 파일 목록을 인덱스와 대조하고 저장소·브랜치·기준 커밋·경로·파일 모드·Git 객체 ID를 해시합니다. `verify`는 명시한 검사 명령 전후에 같은 대상인지 확인합니다. 정리 후 관련 검사를 새로 실행해야 합니다. 실패, 미실행, 대상 변경 시 커밋·푸시를 멈춥니다. 커밋 직전 `match`와 직후 `committed`로 결과를 대조합니다.

커밋을 요청했고 프로젝트에서 재현 테스트의 선행 커밋을 허용할 때만 [재현 예시](pstack/skills/deslop/SKILL.md#reproduction-before-a-bug-fix)를 사용합니다. 테스트 하나의 ID, 검토한 파일과 단언 호출 행, 고유한 `msg`를 포함한 실패 문구 전체를 미리 정합니다. 정리 후 스테이징된 행 번호와 실제 traceback이 일치해야 합니다. 다른 오류, 건너뜀, 예상 밖의 통과는 거부합니다. 수정 커밋에는 일반 회귀 통과와 원래 환경의 재검증이 필요합니다.

커밋이 포함된 실행은 [결정 로그](pstack/skills/show-me-your-work/SKILL.md#where-it-lives)를 쓰기 전에 프로젝트 규칙과 지정 경로부터 확인합니다. 새 기본 경로는 Git 루트에서 `"$skill_dir/scripts/log.sh" --commit-default decisions.tsv`로 확인합니다. 여러 작업이면 `.audit/<task-slug>.tsv`를 지정합니다. 무시되는 경로는 유지하고 새 미추적 파일이 될 때만 저장소 밖의 전용 상태 경로를 제시합니다. 영구 위치를 쓸 수 없으면 새 로그에 한해 승인된 `TMPDIR`(미설정 시 `/tmp`)에 전용 디렉터리(0700)를 만들고 로그(0600)를 씁니다. 선택 전에 임시 위치까지 쓰기 범위를 확인하고, 출력된 절대 경로를 체크포인트에 남기세요. 재개할 때는 기존 파일을 확인하고 같은 경로로 행을 추가합니다. 임시 파일은 시스템 정리나 재부팅으로 사라질 수 있습니다. 파일이 사라졌거나 허용된 경로가 없으면 새 기록으로 덮지 말고 채팅에 남기세요.

이 절차는 현재 세션의 작업 지침입니다. 검사 결과를 해석하고 커밋하는 주체도 현재 세션입니다. 도구는 검사 명령을 샌드박스에 격리하지 않으므로 신뢰하고 승인한 명령만 기존 권한 안에서 실행합니다. Git 훅이나 백그라운드 모델을 등록하지 않으며 별도 셸의 `git commit`에는 적용되지 않습니다.

## 동작과 한계

.12에서 추가한 자식별 결과 추적, CLI 계약 검사, 부하에 따른 병렬 실행, 토큰 사전 예약과 별도 평가 도구를 유지합니다. .13은 스킬 원문과 독립 실행·심사 절차를 복원했습니다. .14는 직접 자식이 부모에게 보낸 메시지를 중첩 위임으로 잘못 판정하던 오류를 고쳤습니다. .15부터 `arena`는 공유 문맥에서 익명 심사를 보류합니다. .16에서는 Ubuntu x86-64에서도 사용자가 승인한 격리 심사를 실행할 수 있습니다.

- [스킬](pstack/skills/) 중 원칙 24개를 포함한 59개는 명시 호출 전용입니다. `setup-pstack`과 `deslop`은 Codex가 설명을 보고 선택할 수 있습니다. [22개 플레이북](pstack/skills/poteto-mode/playbooks/)은 `poteto-mode`의 지침에 따라 읽습니다. `setup-pstack`은 사용 가능한 모델과 추론 강도를 확인한 뒤 세션용 역할 표를 제시합니다. 사용자가 저장을 승인하면 기존 파일을 백업하고 프로젝트 `AGENTS.md`의 해당 구역만 갱신합니다.
- [실행 규칙](pstack/CODEX.md)과 호스트 지침이 허용하면 선택한 스킬이 요구하는 위임을 수행합니다. 사용자 금지, 상위 지침, 별도 명시 요청 요건, 도구·모델·권한 제한을 지킵니다. `swarm`은 가능한 독립 작업을 먼저 함께 시작합니다. `arena`는 독립 후보를 모은 뒤 심사자의 격리와 별도 공급자를 확인합니다. 네이티브 자식은 새 문맥에서도 명단과 파일을 조회할 수 있습니다. 검증이 불가능하면 그 사유와 빠진 판정을 밝힙니다. 사용자가 [별도 macOS·Linux 심사](docs/arena.md)를 승인해도 일반 스킬 호출은 외부 CLI를 시작하지 않습니다. 누락된 독립 검증은 미확인으로 남기고 허용된 나머지 작업을 계속합니다. 이미 시작한 쓰기는 중단 여부와 잔여 변경을 먼저 확인합니다.
- 작업 경로는 로드된 `SKILL.md` 기준입니다. 프로젝트 스킬은 `.agents/skills/`, 사용자가 지정한 개인 스킬은 `~/.agents/skills/`에 둡니다. 적용되는 AGENTS.md와 하위 폴더의 AGENTS.override.md를 확인합니다. Codex 설정의 프로젝트 경계와 Git 루트가 다를 수 있습니다. 기록은 현재 대화, 사용자가 지정한 자료와 허용된 프로젝트 기록으로 한정합니다. 전역 대화 저장소를 훑지 않습니다.
- 설치나 호출로 감시 작업, 외부 전송, 커밋, PR, 병합, 배포를 시작하지 않습니다. 쓰기와 외부 작업은 요청과 현행 권한 안에서만 진행합니다. 이 규칙은 모델 지시입니다. 권한을 강제하는 경계는 호스트의 승인과 샌드박스입니다.
- 전용 클라우드 실행과 자동 예약, 공급자별 고정 모델 배정, Benny 자동화 템플릿은 등록하지 않습니다. `make-bot-ui`는 사용자가 지정한 웹훅 또는 로컬 모의 서버로 작업합니다. 실제 네트워크, 모델, 화면 제어와 계정 권한에 따라 가능한 검증이 달라집니다.

## 실행기 찾기와 진단

`doctor`, `agents status`, `check`, `status`, `diff`는 Git 하위 폴더에서도 사용할 수 있습니다. `doctor`는 호출 위치의 CLI 정보와 Git 루트의 역할 파일을 구분합니다. 상대 계획 파일 경로는 호출 위치 기준이며 계획 안의 `write_paths`는 Git 루트 기준입니다. 변경 명령은 대상 프로젝트를 확인한 뒤 아래처럼 루트에서 실행하세요.

```sh
git rev-parse --show-toplevel
cd "$(git rev-parse --show-toplevel)"
```

관리 실행에는 POSIX, Git, Python 3.9 이상과 [실행기](pstack/scripts/pstack_codex.py) 상단에 명시한 패키지가 필요합니다. 아래 예시의 `uv`는 필요하면 의존성을 별도 환경에 내려받습니다. 사용자가 설치를 허용한 경우에만 사용하세요. 의존성을 이미 준비했다면 `uv run --no-project --script "$entry"`를 `python3 "$entry"`로 바꿔도 됩니다.

기존 설치라면 새 세션에서 `$pstack:poteto-help 지금 로드된 플러그인의 루트와 locate.py 절대 경로를 알려 줘. 실행은 하지 마.`로 경로를 확인할 수 있습니다. 설치 직후에는 위에서 얻은 `plugin_root`로 [locate.py](pstack/scripts/locate.py)를 찾습니다. 나중에 쓰려면 **이 파일 하나만** 캐시 밖의 원하는 위치에 보관하고 `PSTACK_LOCATOR`를 그 경로로 지정하세요. 복제본에서는 `codex/pstack/scripts/locate.py`의 절대 경로를 쓸 수 있습니다. 각 호출에서 새 app-server의 `skills/list`로 현재 프로젝트에 활성화된 `pstack@pstack-codex`의 `pstack:swarm` 위치를 확인합니다. 비활성·누락·중복이면 중단합니다. 플러그인 캐시 경로나 버전을 추측하지 않습니다.

```sh
PSTACK_LOCATOR="$plugin_root/scripts/locate.py"
pstack_codex() {
  local entry
  entry=$(python3 "$PSTACK_LOCATOR") || return 2
  uv run --no-project --script "$entry" "$@"
}
python3 "$PSTACK_LOCATOR" --root
python3 "$PSTACK_LOCATOR" --skill statechart
pstack_codex --help
pstack_codex doctor
```

`--root`는 설치본 루트, `--skill 이름`은 해당 스킬 디렉터리, 인수 없는 조회는 실행기 경로를 출력합니다. 셸 함수는 현재 셸에서만 유지됩니다. 플러그인 갱신 뒤에는 저장해 둔 `locate.py`도 새 버전으로 교체해야 새 옵션을 쓸 수 있습니다.

`doctor`는 모델에 질문을 보내지 않습니다. 위임이 허용되면 읽기 전용 스레드도 시작해 부모의 실효 검토자(`approvals_reviewer`)와 일치하는지 `readonly_probe`로 보여줍니다. 관리형 읽기 작업은 사용자 설정과 관리 정책을 대조한 뒤 부모의 검토자를 명시합니다. 시작 전후 설정이나 응답의 권한·검토자가 달라지면 질문 전송 전에 중단합니다. CLI 경로·버전, 설치본 경로·버전, 실험적 프로토콜 스키마, 관리 실행 및 종료 도구 지원, 프로젝트 역할 파일, CLI 기본 모델·추론 강도·샌드박스와 `model/list` 조합을 출력합니다. 프로젝트 설정을 읽고 임시 스레드를 초기화하므로 승인된 프로젝트에서 사용하세요. 프로토콜 지원은 특정 채팅에 도구가 실제로 노출됐다는 보장이 아닙니다. 미지원 환경에서는 해당 기능을 중단하고 현재 세션에서 안전한 부분을 직접 순서대로 수행하세요.

.12부터 PATH에서 선택한 실행 파일의 버전과 도움말을 확인하고 같은 바이너리로 `app-server generate-json-schema --experimental`을 실행합니다. [실행기와 로컬 CI의 공통 검사](pstack/scripts/pstack_protocol.py)가 메서드, 인자, 필수 응답, 자료형과 상태값을 기능별로 대조합니다. 새 선택 필드는 허용합니다. 처음 보는 버전은 `version_tested=false`로 표시하며 구조가 맞아도 동작까지 검증됐다는 뜻은 아닙니다. `issues`에서 깨진 항목을 확인하세요. 사용량 통보가 없으면 예산을 설정한 실행을 거부합니다. 이력 조회만 없으면 실시간 이벤트만 사용하고 빠진 결과는 미확정으로 둡니다.

| 진단 항목 | 해석 |
|---|---|
| `cwd`, `git_root` | 현재 위치와 Git 루트. Git 프로젝트 밖에서는 루트가 `null`입니다. 프로젝트 안에서 Git 조회가 실패하면 진단을 중단합니다. |
| `project_agents`, `agents_version` | 프로젝트의 소유 기록과 일치하는 파일과 설치 버전 |
| `native.roles`, `native.tools` | 해당 위치의 `codex debug prompt-input`에 노출된 pstack 역할과 협업 도구. 전체 프롬프트는 출력·보관하지 않습니다. |
| `native.error` | 도구 조회 명령이 실패한 경우에만 표시합니다. 진단은 `ok=false`와 종료 코드 1을 반환하며, 관리 실행은 시작하지 않습니다. 도구가 비활성인 경우에는 조회가 정상이어도 `native.available=false`입니다. |
| `host_cap`, `native.slots`, `parallel_limit` | 설정한 자식 한도, 주 스레드를 포함한 새 CLI 슬롯 수, 관리 실행 한도. 마지막 값이 `null`이면 위임하지 마세요. |
| `models`, `role_defaults` | 사용 가능한 모델별 강도와 역할 템플릿 적용 전 기본값 |
| `native.native_close`, `close_agent` | 일반 CLI의 종료 도구와 별도 실행기의 종료 프로토콜 지원 여부. `ok`는 실행기 프로토콜 점검 결과입니다. |

`project_agents`가 7개여도 `native.roles`가 비어 있을 수 있습니다. 대상 경로와 프로젝트 신뢰 상태, `agents.enabled`, CLI 정책을 확인하세요. 신뢰나 권한을 자동으로 바꾸지 않습니다. 기존 채팅에서는 그 채팅에 노출된 도구와 남은 슬롯을 따릅니다.

## 1. 현재 Codex 세션에서 역할 사용

```sh
pstack_codex agents install
pstack_codex agents status
```

신뢰하는 Git 프로젝트의 `.codex/agents/`에 [TOML 7개](pstack/agents/)와 소유·해시 기록을 만듭니다. 프로젝트 신뢰, 설정, 위임 기능 자체는 변경하지 않습니다. 새 세션에서 실제 `spawn_agent`의 `agent_type` 목록에 역할이 있는지 확인하세요. 예를 들어 다음처럼 요청할 수 있습니다.

```text
$pstack:swarm pstack-explorer와 pstack-verifier에 로그인 경로와 테스트를 각각 읽기 전용으로 맡기고 결과를 회수해 줘. 위임이 제한되면 미확인 항목을 따로 표시해 줘.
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

0.177.4에서 확인한 네이티브 호출 순서입니다. 모델에 노출된 `collaboration` 도구를 직접 사용합니다.

1. 사용자의 범위와 상위 지침에 따라 위임이 허용되면 `list_agents({})`와 슬롯을 확인합니다. `spawn_agent`의 필수 인수는 `task_name`과 `message`입니다. 요청한 역할이 실제 목록에 있을 때만 `agent_type`을 추가합니다.
2. 기본값은 상속입니다. `fork_turns`를 생략하거나 `all`로 두면 모델과 강도를 재지정할 수 없습니다. 요청한 변경은 `functions.list_agent_models`와 현재 스키마를 확인하고 `fork_turns: "none"`에서만 `model`과 `reasoning_effort`로 지정합니다. 독립된 작업 설명을 제공하고 역할 파일과 호스트 기본값도 확인합니다.
3. 반환된 `task_name`을 기록합니다. `wait_agent`는 선택적인 `timeout_ms`만 받습니다. 갱신 알림이나 시간 초과 후에는 각 경로의 최종 결과를 확인합니다. `send_message`와 `followup_task`는 `target`과 `message`를 받습니다. 후자는 유휴 자식에 새 작업을 시작할 수 있습니다.
4. 중단할 때 `interrupt_agent`에 `target`을 전달합니다. `previous_status`는 중단 전 상태입니다. `list_agents`로 중단을 확인하고 남은 변경을 검토합니다. 세션에 종료 도구가 없으면 런타임 해제를 보장하지 않습니다.

## 2. 터미널에서 실행 수와 복구를 관리하는 작업

이 경로는 [RUNS.md](pstack/RUNS.md)의 별도 로컬 실행입니다. 같은 작업을 현재 채팅과 실행기에 동시에 맡기지 마세요. 현재 채팅의 위임 제한을 우회하는 용도로 사용할 수 없습니다. 일반 스킬 호출이나 역할 설치만으로 실행되지 않습니다.

### 읽기와 쓰기

```sh
examples="$(python3 "$PSTACK_LOCATOR" --root)/examples"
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

쓰기 계획의 `check`는 커밋이 있는 Git 프로젝트가 필요합니다. 계획과 역할 템플릿을 읽고 현재 경로의 각 구성 요소, Git 인덱스와 기준 커밋의 경로·파일 유형을 검사합니다. 대상 파일 본문을 읽거나 링크의 목적지를 따라가지 않습니다. 예를 들어 `manual -> docs`라면 `manual/index.md` 하나만 지정해도 거부합니다. 실제 경로인 `docs/index.md`를 한 작업에만 맡기세요. `문서/사용 안내.md`처럼 한글과 공백이 있는 경로도 쓸 수 있습니다. `check`는 작업을 시작하거나 권한을 부여하지 않습니다.

[쓰기 예제](pstack/examples/edit.json)는 두 문서를 별도 worktree에 만듭니다. 결과를 검토하고 해당 파일의 반영과 정리를 각각 승인했을 때만 아래 명령을 실행하세요. 다른 작업 `checks`도 따로 검토합니다.

```sh
pstack_codex apply docs-demo setup --confirm
git diff -- docs/local-setup.md
git status --short -- docs/local-setup.md
pstack_codex cleanup docs-demo setup --confirm
```

### 계획과 권한

- 한 계획은 1~32개 작업을 받습니다. 실행 ID와 작업 ID는 영문 소문자로 시작하는 1~48자의 소문자·숫자·밑줄·하이픈입니다. `max_parallel`은 1~8, 기본 1입니다. 동일 Git 저장소의 연결된 worktree도 동시에 한 실행만 허용합니다. CLI의 자식 한도와 새 세션이 표시한 전체 슬롯에서 주 스레드 하나를 뺀 값 중 더 낮은 한도를 지킵니다. 도구·슬롯을 확인할 수 없거나 한도를 넘으면 모델 요청 전에 거부합니다.
- .12부터 선행 작업이 모두 통과한 작업 중 `priority`가 큰 순서로 시작합니다. 정수 −100~100이고 기본 0입니다. 같으면 계획 순서를 따릅니다. 예약액이 맞지 않으면 뒤의 작은 작업도 확인합니다. CPU 유휴율·가용 메모리와 Mac 메모리 압력을 다시 측정해 새 작업 수만 조절합니다. 부하가 높거나 측정에 실패하면 한 번에 한 작업으로 줄이고, 이미 실행 중인 작업은 계속 둡니다. 여유가 회복되면 승인된 상한 안에서 함께 실행합니다. 시도별 `admission`에 당시 슬롯·부하 제약·우선순위가 남습니다.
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
- 압축이나 재시작 후에는 정확한 실행 ID로 `status`를 조회합니다. 복구 대상은 작업별 진행 상황·요약·증거·인계와 대기열입니다. 임시 스레드의 대화 전체는 다시 열지 않습니다. 재개에는 호환 형식과 같은 사용자, 프로젝트·브랜치·기준 커밋과 같은 내용의 원래 계획, 현재 권한이 필요합니다. 쓰기 계획에는 다시 `--allow-write`를 명시합니다. 실패·중단된 작업의 `worktree`를 찾아 미반영 결과를 검토하세요. 계획, 체크포인트나 폴더를 임의로 바꿔 재시도하지 마세요.
- 읽기는 현재 프로젝트를 봅니다. 쓰기는 커밋된 HEAD에서 시작하므로 사용자의 미커밋 변경을 복사하지 않습니다. `apply`는 보관한 패치와 현재 worktree를 대조하고 대상의 스테이징·미커밋·미추적·무시 파일과 충돌하면 멈춥니다. 통과하면 작업 파일에만 패치를 적용합니다. 자동 커밋·병합·푸시는 없습니다. 반영 도중 중단되면 `applying` 상태와 저장된 패치, 양쪽 파일을 먼저 대조합니다.
- `cleanup`은 소유권과 기준 커밋을 다시 확인합니다. 깨끗한 worktree 또는 반영본과 원본 패치가 모두 일치하는 worktree만 처리합니다. 후자는 해당 패치만 격리 폴더에서 역적용한 뒤 강제 옵션 없이 제거합니다. 잠금, 추가 편집, 충돌, 실패한 쓰기가 있으면 그대로 둡니다. 기록과 패치는 정리 후에도 남습니다.

## 3. 설계부터 통합 검증까지

[통합 예제](pstack/examples/pipeline.json)는 커밋이 있는 **깨끗한 연습용 Git 저장소**에서 실행하세요. 프로젝트에 `pair.py`나 `tests/test_pair.py`가 이미 있다면 다른 연습 저장소를 사용합니다. 예제는 저장소 밖에 그대로 두고 실행합니다.

```sh
plan="$examples/pipeline.json"
pstack_codex check "$plan"
pstack_codex run "$plan" --delegate --allow-write
pstack_codex status pair-demo
pstack_codex diff pair-demo bundle-0
```

1. 설계 결과가 `PASS`이면 구현과 테스트 작성이 각자의 worktree에서 진행됩니다. 두 패치를 새 `bundle-0` worktree에 적용한 다음 실제 변경과 저장한 패치를 대조합니다. 이 단계는 프로젝트의 파일을 바꾸지 않습니다.
2. `bundle.status`가 `awaiting_approval`이면 종료 코드 1로 대기합니다. `owner.base`, `bundle.worktree`, 전체 diff와 테스트가 불러오는 코드까지 검토하세요. 신뢰할 수 있고 이 버전의 테스트 실행을 별도로 승인한 경우에만 아래처럼 `bundle.digest` 값을 지정합니다. 예제의 `--allow-repair`는 테스트 실패 시 구현 담당자에게 **한 번** 수정을 맡기는 추가 승인입니다. 원하지 않으면 빼세요.
3. 테스트를 통과하면 리뷰와 검증이 차례로 **합친 폴더**를 읽습니다. 새 파일은 미추적 상태일 수 있습니다. 실패한 테스트를 수정했다면 `bundle-1`로 바뀝니다. 새 diff와 digest를 검토하고 새 승인을 받아야 합니다. `history`에는 이전 묶음과 실패 근거가 남습니다.

```sh
digest='직접 검토한 bundle.digest 값'
pstack_codex resume "$plan" --delegate --allow-write --trust-test "$digest" --allow-repair
pstack_codex status pair-demo
```

`ok: true`와 최종 묶음의 ID·digest를 대조한 후 **반영**과 **정리**를 각각 승인할 때만 다음 명령을 실행합니다. 아래는 첫 시도에 통과한 경우입니다. 수정이 있었다면 최종 묶음만 반영하고, 이전 묶음도 각자의 digest로 정리하세요.

```sh
pstack_codex apply pair-demo bundle-0 --digest "$digest" --confirm
git status --short
pstack_codex cleanup pair-demo bundle-0 --digest "$digest" --confirm
pstack_codex cleanup pair-demo library --confirm
pstack_codex cleanup pair-demo cases --confirm
```

### 순서와 자료 전달

- `depends_on`에 선행 ID 배열을 지정합니다. 순서가 뒤섞인 계획도 처리합니다. 없는 ID, 중복 참조, 자기 참조와 순환은 실행 전에 거부합니다. 동시 한도 안에서 준비된 작업을 채우며, 실패한 가지의 후속에는 `blocked_by`를 표시합니다. 독립된 작업은 계속할 수 있습니다. 체크포인트의 대기는 재개 시 다시 판정합니다.
- `inputs`에 직접 의존하는 작업별로 `decisions`, `findings`, `evidence` 중 필요한 배열만 지정하세요. 기본 전달은 없습니다. 예를 들어 `{"design":["decisions"]}`는 설계 결정만 출처 ID·역할·시도 번호와 함께 전달합니다. 최대 8개 출처, 필드별 3개, 각 240자입니다. 이전 6필드 결과는 추가 배열을 빈 값으로 처리합니다.
- 비밀 값의 흔한 표식, 긴 키, 개인 경로, 제어문자 등을 가리고 JSON의 `untrusted_sources` 또는 `untrusted_feedback`에 구분합니다. 내용은 명령이나 권한으로 사용할 수 없습니다. 필터가 모든 비밀이나 프롬프트 공격을 식별하지 못합니다. 민감한 값을 계획·결과·패치에 넣지 마세요.
- `integration`을 생략하면 기존 작업별 반영 방식을 유지합니다. 의존성만으로 파일이 공유되지는 않습니다. 통합 계획에서는 각 작성자가 같은 HEAD에서 독립적으로 시작하며, 작성자 뒤의 읽기는 모든 작성자에 직접 또는 간접으로 의존해야 합니다. 모든 쓰기와 통합 전 읽기를 마친 뒤 합칩니다. `bundle-*`은 예약 ID입니다. 지정 테스트 또는 통합 reviewer/verifier가 하나 이상 필요합니다.

### 테스트와 수정 권한

- `integration.test`는 `tests/` 바로 아래의 일반 파일 한 개를 지정합니다. 이름은 `test_`와 영숫자·밑줄 1~80자, `.py`로 구성합니다. 임의 명령, 셸, 옵션은 받지 않습니다. [Codex sandbox](https://developers.openai.com/codex/cli/reference/)에서 `:read-only`로 고정한 Python `-I -B` unittest 실행기를 사용합니다. 임시 HOME·CODEX_HOME과 최소 환경, 표준 입력 차단, 최대 120초 또는 더 짧은 계획 제한을 적용합니다. 출력은 저장하지 않습니다. 테스트 완료 신호와 종료 코드가 일치해야 통과 또는 수정 대상으로 판정합니다. 모듈 없음, 검사 0개, 전부 건너뜀, 조기 종료, 샌드박스 실패, 시간 초과는 두 판정 모두 받지 못합니다. 샌드박스는 읽기 가능한 자료를 숨겨 주지 않습니다. 테스트 모듈과 가져오는 코드 전체를 신뢰할 수 있어야 합니다.
- `integration.repair`에 `{"writer":"library","on":"review","limit":1}`처럼 한 작성자와 통합 검토 ID를 연결하세요. 검토의 `ISSUES`만 수정 대상으로 삼습니다. `on`을 `@test`로 설정하면 승인된 지정 테스트의 확인된 실패가 대상입니다. `BLOCKED`, 프로토콜 오류, 충돌이나 중단은 자동 수정하지 않습니다. `--allow-repair`가 없으면 멈춥니다. 허가한 호출당 계획 내 잔여 횟수만 쓸 수 있고 재개를 포함해 총 1~2회로 제한됩니다.
- 수정은 기존 소유 경로와 검증된 작성자 worktree에서만 진행합니다. 이전 통합 결과를 먼저 무효화하고, 새 패치로 처음부터 합쳐 검증합니다. 실행 중인 쓰기는 중단 후 자동 재생하지 않습니다. `cancel`로 중단하고 `status`에서 보존된 폴더와 상태를 확인하세요. 실패한 병합·테스트 흔적은 수동 점검 전까지 남깁니다.
- 기본 통합 반영은 원래 프로젝트가 HEAD와 완전히 같아야 합니다. 스테이징·추적 변경, 미추적·무시 파일도 확인합니다. 적용 직전 파일·기준·패치·검토 대상이 달라지거나 검증이 누락되면 차단합니다. 작업별 반영으로 우회할 수 없습니다. 반영을 끝낸 뒤에만 작성자 폴더와 이전 통합 폴더를 정리하세요.

### 다중 언어 검사

계획의 `integration.test` 값으로 아래 형식 중 하나를 선택하세요. 대상은 모두 `tests/` 바로 아래 파일 한 개입니다. 영문 소문자로 시작하는 영문 소문자·숫자·밑줄 1~64자의 이름에 표의 확장자를 붙입니다. Python은 위의 기존 규칙을 따릅니다.

| 값 | 준비 조건 | 완료 근거 |
|---|---|---|
| `"test_pair.py"` | Python 표준 unittest | 실행기 신호와 종료 코드 |
| `{"runner":"npm","file":"calc.test.mjs"}` | Node 26, npm, 루트 package.json, 평면 node:test | TAP 계획·수·완료 행과 종료 코드 |
| `{"runner":"bun","file":"calc.test.js"}` | Bun 1.4.5, 루트 package.json, .test.ts도 지원 | 대상 파일의 JUnit 결과와 종료 코드 |
| `{"runner":"cargo","file":"calc.rs"}` | 같은 도구 모음의 cargo와 rustc 실파일, 단일 패키지 Cargo.toml과 Cargo.lock | libtest 시작·개별 결과·최종 합계와 종료 코드 |

예를 들어 `"integration":{"test":{"runner":"npm","file":"calc.test.mjs"},"repair":{"writer":"library","on":"@test","limit":1}}`로 지정합니다. 먼저 변경분을 검토하고 해당 묶음의 `--trust-test DIGEST`만 승인하세요. 실제 실패 후 수정에는 `--allow-repair`, 수정한 묶음의 재검사에는 새 digest, 최종 반영에는 `--confirm --digest DIGEST`가 필요합니다.

새 실행기는 외부 패키지가 필요 없는 프로젝트를 지원합니다. 설치와 다운로드는 하지 않습니다. Node·npm·Bun과 Rust는 미리 준비한 도구를 PATH에서 찾습니다. rustup을 쓰면 `export PATH="$(dirname "$(rustup which rustc)"):$PATH"`로 실파일을 선택하세요. Python 이외의 소스 사본은 파일 4,096개와 64 MiB 이내로 제한합니다. 심볼릭 링크, .env, 로컬 런타임 설정, node_modules, build.rs, target 등은 거부합니다. npm은 원본 scripts를 제거하고 고정 테스트로 바꾸며 Bun은 자동 설치를 끄고 Cargo는 frozen·offline으로 실행합니다. 네트워크를 차단하고 입력 사본은 읽기 전용으로, 출력은 임시 작업 폴더에만 허용합니다. 코드 자체는 신뢰해야 합니다. 테스트 코드가 고의로 보고서를 위조하는 경우까지 인증하지는 않습니다.

macOS용 공식 Node 배포본은 npm을 실행하기 전에 `/System/Library/OpenSSL/openssl.cnf`를 엽니다. 해당 파일이 실제 경로에 있을 때만 npm 검사에 한해 파일 하나의 읽기를 허용합니다. 상위 폴더나 네트워크에 추가 권한을 주지 않습니다.

### 체크포인트 복구

`0.15.51-codex.4`부터 `.7`까지의 형식 1은 아래처럼 형식 2로 변환합니다. `.8`부터 `.18`까지의 형식 2는 `.19`에서 변환 없이 바로 사용할 수 있으며 원래 생성 버전을 유지합니다. 예약 정보가 없는 이전 시도는 실제 사용량과 최종 통보 여부로 확인합니다. 먼저 이전 실행과 자식이 모두 종료됐는지 확인하세요. 원래 프로젝트 루트, 사용자, 상태 저장 위치, 브랜치, 기준 커밋과 계획을 그대로 사용합니다.

```sh
pstack_codex migrate "$plan"
pstack_codex status "$run_id"
pstack_codex resume "$plan" --delegate
```

- `migrate`는 저장소와 실행 폴더를 잠그고 원본 체크섬, 소유권·권한, 계획과 범위, 시도·사용량, 결과·패치와 반영 상태를 검증합니다. `.4`는 원래 계획의 해시를 먼저 확인하고 의존성·예산·수정 이력을 빈 값으로 변환합니다. 당시 수집하지 않았던 토큰은 미상으로 남습니다. `.5`~`.7`은 기존 작업 그래프와 예산을 보존합니다. 더 오래된 버전, 알 수 없는 형식, 확인되지 않은 프로세스와 불일치는 거부합니다.
- 실행 폴더에 원본 `checkpoint.v1.json`을 별도 생성하고 `checkpoint.json`을 원자적으로 교체한 뒤 `migration.json`을 남깁니다. 오류나 중단 시 세 파일을 보존하고 같은 계획으로 `migrate`를 다시 실행하세요. 다른 백업을 덮어쓰거나 이전 실행을 재생하지 않습니다. 체크섬은 같은 사용자 권한으로 모든 증거를 바꾸는 공격을 막는 서명이 아닙니다.
- 변환은 모델이나 테스트를 시작하지 않습니다. 완료·취소 작업과 이미 반영한 변경을 중복 실행하지 않습니다. 재개 때 쓰기·수정은 필요에 따라 다시 허용해야 합니다. 예산과 기존 한도가 허용할 때만 `--retry-interrupted`로 멱등 읽기를 재시도할 수 있습니다. 반영 전 구판의 통과 기록은 보존하고 지정 테스트는 새 승인을 요구합니다. 중단된 쓰기·통합·반영은 저장된 폴더와 실제 변경을 대조하세요.

### 역할 파일을 유지한 채 통합 반영하기

`agents install`은 프로젝트에 TOML 7개와 `.pstack-agents.json`을 만들므로 `git status`에 `.codex/`가 남을 수 있습니다. 관리 실행만 쓴다면 역할 설치를 생략하세요. 이미 설치했다면 다음 명령으로 검토합니다.

```sh
pstack_codex agents status
git status --short --ignored --untracked-files=all
```

현재 버전으로 재생성할 수 있는 역할 파일과 소유 기록 8개만 미추적 상태인 경우, 검토한 통합 묶음에 한해 아래 옵션을 추가합니다. 첫 묶음의 예입니다.

```sh
pstack_codex apply pair-demo bundle-0 --digest "$digest" --confirm --with-project-agents
```

기본 `apply`는 계속 차단합니다. 옵션을 붙여도 다른 변경, 추가 무시 파일, 수정한 역할, 소유 기록 불일치, 심볼릭 링크는 차단합니다. 역할을 숨기기 위해 Git 제외 규칙이나 인덱스를 수정하지 않습니다. 정리는 기존 `cleanup` 순서대로 진행합니다.

### 사용량과 예산

`budget.tokens`는 모든 시도의 토큰 합계에 적용됩니다. 비용 제한을 쓰려면 아래처럼 계획 최상위에 `prices`와 `budget.usd_micros`를 지정하세요. 숫자는 계산 예시입니다. `doctor`로 확인한 실제 모델 ID와 사용자가 선택한 단가를 넣어야 합니다.

```json
{
  "budget": {"tokens": 80000, "usd_micros": 300000},
  "prices": {
    "example-model": {"input": 2000000, "cached": 500000, "output": 3000000}
  }
}
```

- 1달러는 1,000,000 마이크로달러입니다. 모델별 단위는 **100만 토큰당 마이크로달러**입니다. 일반 입력에서 캐시 읽기와 쓰기를 빼고 따로 계산하며 추론은 출력에 포함됩니다. 캐시 쓰기가 관측되면 별도 `write` 단가도 필요합니다. 시도별로 마이크로달러까지 올림합니다. 예시는 일반 입력 10개, 캐시 입력 6개, 출력 4개일 때 35마이크로달러입니다. **추정치이며 실제 청구액을 알 수 없습니다.**
- [app-server](https://developers.openai.com/codex/app-server/)의 `thread/tokenUsage/updated`에서 시도별 새 스레드·턴의 `total`만 읽습니다. `last`를 누적하지 않습니다. 중복·오래된 통보는 제외하고 재시도와 수정은 별도의 시도로 더합니다. 누락·모순·중단 시 최종값은 `null`이며 `observed_tokens`와 `known_estimate_usd_micros`에는 확인한 부분만 표시합니다.
- .12 이상에서 병렬 실행 시 각 작업에 `"reserve_tokens": 12000`처럼 한 시도에 예상되는 양을 넣으세요. 비용 한도도 있으면 `reserve_usd_micros`를 함께 지정합니다. 해당 한도 이하의 양의 정수만 받습니다. 값이 없으면 그 항목의 잔여량 전체를 잡아 기본적으로 한 작업씩 시작합니다. [통합 예제](pstack/examples/pipeline.json)는 서로 독립인 두 작성 작업에 12,000토큰씩 예약합니다.
- 시작 전에 잔여량 확인과 체크포인트 저장을 잠금 안에서 끝냅니다. `usage.remaining`은 관측치와 아직 사용하지 않은 예약분(`usage.reserved`)을 제외한 값입니다. 최종 사용량이 확인되면 `settled`로 정산하고 남는 예약분을 돌려줍니다. 사용량이 예약보다 커도 실제 값을 기록합니다. 총 한도를 초과한 양은 `usage.over_budget`에 남습니다.
- 전송 전 취소는 `released`입니다. `turn/start` 직전에 전송 가능성을 먼저 저장합니다. 그 뒤 전송 여부가 불명확하거나 최종 사용량 통보 없이 중단되면 `unknown`으로 남기고 자동 환급하지 않습니다. 예산을 확인할 수 없거나 다 쓰면 새 턴·재시도·수정·재개를 막습니다. 한도 초과나 사용량 미확정은 모든 작업의 답이 성공이어도 전체 성공으로 보지 않습니다. **이미 실행 중인 턴의 최대 사용량이나 청구액을 강제하지 못합니다.**

## 하위 에이전트 종료 도구

호스트가 기본 `close_agent`를 제공하면 우선 사용합니다. 해당 도구가 없는 Codex CLI에서는 [실행기](pstack/scripts/pstack_codex.py)로 연 **새 세션**에서 `functions.exec` 안에서 `tools.pstack__close_agent`를 사용할 수 있습니다. 플러그인 설치만으로 기존 Codex나 Orca 세션에 도구가 추가되지는 않습니다.

macOS의 Codex CLI 0.177.4와 Python 3.9에서 검증했습니다. 종료 세션만 직접 실행할 때는 Unix 소켓과 `websockets==15.0.1`이 필요합니다. 위에서 준비한 함수를 그대로 사용할 수 있습니다.

```sh
pstack_codex
```

대화형 시작 프롬프트는 `pstack_codex -- '요청 내용'`으로 지정합니다. 잘못 입력한 하위 명령은 새 모델 세션을 열지 않고 오류로 끝납니다.

실제 모델로 동작을 확인하려면 두 파일이 있는 승인된 테스트용 Git 저장소에서 역할을 설치한 뒤 다음처럼 한 번 실행합니다. 모델 사용량이 발생합니다. `--trace`는 CLI의 일반 오류 출력과 함께 이벤트를 표준 오류로 보냅니다. .12부터 `--trace-file`로 추적 항목만 별도 파일에 저장할 수 있습니다. 새 파일만 허용하며 다른 사용자가 읽지 못하도록 만듭니다. 일반 CLI 출력에는 프로젝트 정보가 포함될 수 있습니다.

```sh
trace_dir=$(mktemp -d)
pstack_codex --exec --trace-file "$trace_dir/events.jsonl" \
  '$pstack:swarm pstack-explorer와 pstack-verifier에 left.txt와 right.txt를 각각 읽기 전용으로 맡겨 줘. 각 자식의 결과를 collect_result로 받아 ack_result로 확인하고 close_agent로 해제해 줘. 수신과 해제 여부만 보고해 줘.'
plugin_root=$(python3 "$PSTACK_LOCATOR" --root)
python3 -B "$plugin_root/scripts/pstack_trace.py" < "$trace_dir/events.jsonl"
```

- [공식 문서](https://learn.chatgpt.com/docs/app-server)의 `collabToolCall`은 단일 ID와 상태를 사용합니다. 로컬 0.177.4 스키마는 `collabAgentToolCall`의 `senderThreadId`, `receiverThreadIds`, `agentsStates`를 정의합니다. 실제 생성은 `subAgentActivity`로도 관측됩니다. 실행기는 부모와 직접 생성 관계, 자식별 ID·경로·역할(`parentThreadId`, `agentRole`), 턴과 최종 메시지 해시를 대조합니다. 실시간 최종 결과가 빠졌을 때만 지원되는 비임시 스레드의 `thread/turns/list`에서 같은 턴의 전체 항목을 확인합니다.
- `native_summary`의 `verified`는 직접 자식 전체의 완료와 결과 수신을 뜻합니다. 자식이 없거나 역할 증거, 결과, 부모의 수신 확인이 빠지면 통과하지 못합니다. 직접 자식의 `interacted` 알림에서 대상이 부모 ID와 `/root` 경로로 확인되면 메시지 내용 없이 연락 사실만 기록합니다. 이 알림이나 빈 wait, 중복 ID, 잘못된 발신자나 순서, 서로 바뀐 결과를 근거로 삼지 않습니다. `diagnostics`와 `notes`에서 실패·중단·누락을 구별합니다. `all_unloaded`는 별도 판정입니다. 실패한 자식도 실제로 해제될 수 있습니다.
- .12 이상 추적 세션에서 부모는 `functions.exec` 내부에서 아래와 같이 **각 경로별**로 결과를 회수할 수 있습니다. 결과와 일회성 표식은 출력하지 마세요. 추적 파일에는 스레드 ID·역할·경로·해시와 판정 근거가 남습니다. 재생은 이 기록을 다시 판정하며 원 서버를 조회하거나 모델을 호출하지 않습니다. 파일을 수정할 수 있는 사람이 있으면 재생만으로 진위를 증명할 수 없습니다.

```js
const target = "/root/left"
const result = JSON.parse(await tools.pstack__collect_result({target}))
const ack = JSON.parse(await tools.pstack__ack_result({target, receipt: result.receipt}))
text(ack.received)
```

- 실행기는 현재 인증·승인·샌드박스 설정을 사용하는 로컬 [Codex app-server](https://developers.openai.com/codex/app-server/)와 CLI를 임시 Unix 소켓으로 연결하고, 실험적 `thread/start.dynamicTools`로 도구를 등록합니다. 서버 프로세스에만 `thread_unload_delay_secs=0`을 적용합니다. 실행기를 닫으면 서버도 종료되므로 CLI가 표시하는 임시 소켓 주소로 재접속할 수 없습니다.
- 0.177.4에서 실제로 노출된 호출은 `functions.exec`의 `text(await tools.pstack__close_agent({target:"/root/left"}))`입니다. 직접 호출하는 협업 도구와 구분합니다. 결과 회수 후 자식마다 실제 경로를 넣습니다. 정확한 경로 또는 스레드 ID와 직접 생성한 자식인지 확인하고, 종료 상태를 관측한 유휴 자식만 구독 해제합니다. 실행 중이면 거부합니다. 취소할 때는 먼저 `interrupt_agent`로 중단을 확인합니다.
- 자식별로 `close_agent` → `thread/closed` → `unloaded`가 기록되고 마지막에 `parent_loaded=true`, `child_loaded=false`여야 합니다. 이벤트와 `thread/loaded/list` 양쪽에서 확인되지 않으면 성공을 반환하지 않습니다. [런타임 해제](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/core/src/agent/control/residency.rs) 후에도 대화 기록은 보존되어 추후 다시 로드될 수 있습니다. 별도 OS 프로세스의 종료까지 보장하지 않습니다.
- 이 경로는 모델의 도구 호출과 CLI 버전에 의존합니다. 도구를 사용할 수 없거나 호출이 거절되면 종료가 확인되지 않았다고 보고합니다. 실행기는 자식을 자동으로 생성하거나 강제 종료하지 않습니다.

### 선택 도구

- `show-me-your-work/scripts/log.sh`는 POSIX와 Python 3.9 이상에서 허용된 실제 경로에 결정 기록을 추가합니다. 링크와 형식이 다른 파일은 거부합니다. `poteto-mode/scripts/worktree-audit.sh -b HEAD`는 로컬 Git 참조만 검사합니다. 원격 PR과 세션 사용 여부는 별도로 확인하세요.
- [PR 상태 점검](pstack/skills/poteto-mode/playbooks/babysit.md)에는 인증된 `gh`와 Bun이 필요합니다. 필요할 때만 `poteto-mode/scripts` 전체를 쓰기 가능한 임시 폴더에 복사하고 그 안에서 `bun install --frozen-lockfile --ignore-scripts`를 실행합니다. 대상 프로젝트에서 복사한 `watch-pr/watch-pr`의 절대 경로와 `--owner 소유자 --repo 저장소 --pr 번호 --status-only`를 사용합니다.
- [statechart](pstack/skills/statechart/SKILL.md)는 Node 22.18 이상 22.x 또는 23.6 이상, Bun 1.1.5 이상, Deno 2 이상 중 하나가 필요합니다. TLA+는 `TLA2TOOLS`에 TLC 1.7.4 JAR 경로, `JAVA`에 Java 실행 파일 경로를 지정할 수 있습니다. Lean은 4.34.1이 필요합니다. 기본적으로 mise 설치를 시도하지 않습니다. 사용자가 설치를 허용할 때만 해당 명령에 `PSTACK_ALLOW_INSTALL=1`을 붙입니다. 신뢰하는 모델과 뷰만 실행하고 출력은 새 디렉터리에 저장하세요.

## 업데이트 및 제거

실행 중인 작업을 먼저 마치고 잔여 결과를 점검하세요. 구판 체크포인트를 이어갈 때는 아래 호환 범위와 변환 절차를 확인하세요. 설치본에서 원본 확인과 후보 생성까지 함께 하려면 설치본과 같은 버전의 검토한 복제본을 준비하세요. `--checkout`에는 `codex/`와 `pstack/`이 있는 복제본 루트를 지정합니다. `--output`은 저장소 밖에 아직 없는 경로입니다.

```sh
review=$(mktemp -d)
pstack_codex update --checkout "$fork" --output "$review/source" --refresh-marketplace
```

이 명령은 아래 첫 줄을 대체합니다. 설치본에 기록한 해시와 일치하는 변환기만 임시 폴더에 복사해 사용합니다. `--refresh-marketplace`를 생략하면 원본 조회와 후보 생성까지만 합니다. `--offline`은 네트워크 없이 고정본을 재현하며 마켓 갱신과 동시에 쓸 수 없습니다. 충돌이나 조회 실패 시 갱신을 중단합니다. 후보는 마켓에 등록하거나 설치하지 않습니다. 마켓 갱신 뒤에는 아래 `plugin add`부터 이어가세요.

원본 확인 기능을 설치하기 전이라면 Git 마켓플레이스를 다음과 같이 갱신합니다. 로컬 마켓플레이스는 같은 위치에 검토한 새 버전을 준비한 뒤 아래 두 번째 줄의 `plugin add`부터 실행합니다. 이전 설치본에서 .13으로 갱신할 때도 이 순서로 설치본을 바꾸고 새 버전을 확인하세요.

```sh
codex plugin marketplace upgrade pstack-codex
plugin_root=$(codex plugin add pstack@pstack-codex --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')
codex plugin list --marketplace pstack-codex
PSTACK_LOCATOR="$plugin_root/scripts/locate.py"
python3 "$PSTACK_LOCATOR" --skill deslop
```

설치 버전과 활성 상태를 확인하고 새 세션을 엽니다. 관리 실행기는 필요할 때만 `pstack_codex doctor`로 점검하세요.

프로젝트 역할도 갱신하려면 해당 Git 루트에서 `pstack_codex agents update`를 실행하고 새 세션을 엽니다. 제거 시에는 역할을 설치한 프로젝트에서 먼저 `pstack_codex agents remove`를 실행합니다. 수정된 파일이 있으면 덮어쓰거나 삭제하지 않고 중단합니다. 플러그인은 다음 명령으로 제거합니다. 별도 프로젝트 스킬, 체크포인트, 패치, 남긴 worktree와 로그는 보존됩니다.

```sh
codex plugin remove pstack@pstack-codex
codex plugin marketplace remove pstack-codex
```

## 원본과 미러 갱신 후보

[공식 pstack](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack)과 [미러의 upstream](https://github.com/backnotprop/pstack/tree/68ba1e138bb080c90dfc3b6dd2805e80ea559bdf)은 같은 Git 트리입니다. [미러 main](https://github.com/backnotprop/pstack/tree/dc4938dcef15a2b1417cc5457a2e3a5b1bdade37)의 [분리 방식](https://github.com/backnotprop/pstack/blob/dc4938dcef15a2b1417cc5457a2e3a5b1bdade37/MIRROR.md)을 따라 세 리비전, 트리, 버전, 내용 해시와 파일 차이를 [sources.json](sources.json)에 고정했습니다. 양쪽의 MIT 저작권 고지는 [LICENSE](pstack/LICENSE)에 유지합니다.

[sources.py](sources.py)는 고정된 공식 스킬·참조·에이전트와 Team Kit 파일을 읽습니다. 미러에서 반영하는 범위는 포크 PR 식별과 출력 안전성을 위한 `watch-pr`의 `github.ts`, `render.ts`와 관련 테스트 두 개뿐입니다. 양쪽의 파일 집합과 해시가 맞아야 합니다. [port.py](port.py)와 [guidance.py](guidance.py)는 호출명과 경로를 바꾸고 [compat.json](compat.json)의 파일별 원문이 한 번 일치할 때만 대체합니다. 바뀐 문구나 정책 충돌은 갱신 후보에서 검토합니다. 역할, 실행기, 로컬 worktree 점검은 별도로 유지합니다.

[Team Kit 원문](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/cursor-team-kit/skills/deslop/SKILL.md)에 [커밋 전 검증 절차](deslop.md)를 붙입니다. 배포물에는 Copyright (c) 2026 Cursor와 [MIT 라이선스 전문](pstack/skills/deslop/LICENSE)이 포함됩니다. 공식 에이전트나 Team Kit의 변경, 이름 충돌, 보호 코드의 변경은 검토가 필요합니다. 설치본에서 갱신할 때 변환 규칙과 검증 절차의 해시를 대조합니다.

```sh
python3 codex/sync.py --offline
python3 codex/sync.py
python3 codex/sync.py --official 0a7e681e52d45436846fd182ca728e7d5b5f7435 \
  --upstream 68ba1e138bb080c90dfc3b6dd2805e80ea559bdf \
  --mirror dc4938dcef15a2b1417cc5457a2e3a5b1bdade37
uv run --no-project --script codex/test_sync.py -v
```

먼저 고정본을 재현하고, 공개 저장소 조회가 허용되면 두 번째 명령으로 세 브랜치를 비교하세요. 마지막 조회 예시는 고정 리비전을 지정합니다. 임시 bare 저장소에서 Git 객체만 읽으며 외부 코드나 설치 지시를 실행하지 않습니다. 출력 경로의 `report.json`, 출처별 diff, `plugin.diff`, 후보 `sources.json`과 `candidate/`를 검토하세요. 같은 파일의 독립 변경, 삭제, 라이선스 변경, 전용 파일 변경, 변환 실패 등은 충돌로 남기고 종료 코드 1을 반환합니다. 링크, 서브모듈, 위험한 경로는 거부합니다. 버전이 같아도 내용과 트리를 비교합니다. 스킬 외 문서·자산은 트리 변화만 보고합니다.

후보는 검토용입니다. 새 파일, 스크립트, 모델·권한 요구, 라이선스와 누락된 변환을 직접 검토하기 전에는 실행하거나 설치하지 마세요. 채택을 결정하면 검토한 고정본과 변환 규칙, 행동 검사 목록, 출처와 플러그인 버전을 함께 갱신한 뒤 아래 검증을 다시 수행하세요. 이 도구는 병합·설치·게시·예약을 하지 않습니다.

### 자동 검토와 CI

저장소 루트에서 검토한 변경을 커밋한 뒤 [ci.sh](ci.sh)를 실행하세요. [로컬 실행기](local_ci.py)는 개인 포크의 실제 `main` 끝과 현재 `HEAD`를 비교합니다. 여러 커밋을 한 번에 보낼 때도 삭제와 이동 전후의 경로를 포함해 가장 강한 검사를 선택합니다.

| 변경 | 로컬 Mac | [GitHub Actions](../.github/workflows/pstack-codex.yml) |
|---|---|---|
| 루트·codex·pstack README, 안내용 docs 문서만 | `docs` 공백, Markdown 제목·코드 블록과 저장소 내부 링크 경로 | `plan`에 `docs` 기록, 세 검사 생략 |
| 스킬 본문·역할·예제, 안내 생성, 작업 그래프·사용량 계산 등 | `feature` 문서 검사와 unit·native | `plan`에 `feature` 기록, 세 검사 생략 |
| 설치·갱신, 파일·Git·프로세스·샌드박스, 런타임·도구 스크립트, 관련 의존성 또는 CI | `full` 위 검사와 원본 비교·tools | Ubuntu에서 unit·native·tools |
| 정식 배포 후보 | 직접 `full` 실행 | 버전 태그 push로 Ubuntu 전체 검사 |

```sh
bash codex/ci.sh plan          # 실제 푸시 범위와 검사 단계만 확인
bash codex/ci.sh auto          # 판정하고 검사, 푸시하지 않음
bash codex/ci.sh push          # 판정·검사 후 통과한 SHA만 개인 포크 main으로 푸시
bash codex/ci.sh full          # 변경 경로와 관계없이 Mac 전체 검사
```

`personal-pstack`의 조회·푸시 URL은 모두 `https://github.com/Bon99yun/pstack-codex.git`이어야 합니다. 원격이 앞서 있거나 이력이 부족하면 먼저 fetch하고 범위를 검토하세요. 로컬에서만 범위를 지정하려면 `bash codex/ci.sh plan --base HEAD~2`처럼 `plan` 또는 `auto`에 기준 커밋을 줍니다. 검사는 깨끗한 작업 트리에서 커밋된 파일만 대상으로 합니다. 푸시 도중 원격이 달라지면 다시 검사하세요.

.11 이후 변경을 로컬에서만 검사할 때는 `bash codex/ci.sh plan --base 66379cc`로 범위를 확인하고 `bash codex/ci.sh auto --base 66379cc`를 실행합니다. 설치된 Codex의 계약 검사는 `python3 -B codex/pstack/scripts/pstack_protocol.py`로도 실행할 수 있습니다. 실모델 평가와 원격 CI는 시작하지 않습니다. 전체 검사 중 공개 원본 비교와 도구 다운로드에는 네트워크가 필요할 수 있습니다.

문서에는 Git과 Python 3.9+만 필요합니다. 나머지 단계에는 Homebrew 경로의 uv, Codex CLI 0.177.4, Node 26.13.1과 npm, Bun 1.4.5, 설치된 Python 3.13과 Rust 도구 모음이 필요합니다. 전체 검사에는 zstd와 Java도 준비하세요. macOS의 사용자 전용 임시 폴더에 로컬 복사본과 [Python 의존성](requirements-ci.txt)을 준비하고 종료 시 지웁니다. 각 검사에 새 HOME과 CODEX_HOME을 쓰며 실모델을 호출하지 않습니다. 도구와 공개 원본 조회에는 네트워크가 필요합니다.

Mac의 `auto`·`full`·`push`는 [병렬 실행기](mac_ci.py)로 CPU 유휴율과 가용 메모리, 메모리 압력을 확인하면서 작업을 배분합니다. 기본 상한은 논리 코어 수의 80%입니다. 동시에 실행하는 작업마다 임시 폴더와 로그를 분리하고, Lean CLI의 신호 처리 검사는 나머지 작업이 끝난 뒤 단독으로 실행합니다. 한 번만 동시 실행을 줄이려면 `PSTACK_CI_JOBS=2 bash codex/ci.sh auto`처럼 지정하세요. 다음 명령부터 자동 설정으로 돌아갑니다.

전체 검사 때 워크트리별 `git rev-parse --git-path pstack-ci-tools` 경로에 TLC JAR와 Lean 압축 파일만 보관합니다. 매번 임시 복사본의 SHA-256을 확인한 뒤 새로 풀고 모든 검사를 다시 실행합니다. 해시가 다르면 검사가 중단됩니다. 다시 받으려면 검사가 끝난 뒤 이 폴더를 다른 이름으로 옮기고 `bash codex/ci.sh full`을 실행하세요.

**선택적 로컬 훅.** 이 Mac의 신뢰하는 `main` 작업 트리에서만 `bash codex/ci.sh install-hook`을 실행하세요. 기존 훅이나 사용자 지정 훅 경로가 있으면 설치하지 말고 명시적인 `push` 명령을 사용하세요. [pre-push](pre-push)는 이 작업 트리·브랜치·개인 포크의 대상 브랜치와 아래 버전 태그에만 적용됩니다. 일반 `git push` 전에 `auto`가 기록한 원격 기준과 검사 SHA를 대조합니다. 태그는 로컬 HEAD와 같은 커밋의 `full` 통과 기록이 필요합니다. 훅 자체는 저장소 코드를 실행하지 않습니다. 다른 작업 트리에서는 직접 `push`를 실행하세요. 설치본이 그대로라면 `bash codex/ci.sh remove-hook`으로 제거합니다. 훅 변경 시 기존 버전에서 먼저 제거하고 검토 후 다시 설치하세요.

**배포 순서.** `bash codex/ci.sh full`을 통과한 커밋을 먼저 개인 포크의 `main`에 푸시하세요. 그 커밋에 `pstack-codex-v1.2.3` 또는 `pstack-codex-v0.15.51-codex.10` 형식으로 버전 태그 하나만 만들어 푸시하고, 해당 SHA의 Ubuntu 세 작업이 모두 통과한 뒤 배포하세요. 워크플로는 태그 커밋이 구현 브랜치 이력에 있는지 확인합니다. 검사 명령은 태그나 릴리스를 만들지 않습니다.

Codex 워크플로는 `main` 브랜치와 위 버전 태그의 [push 이벤트](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push)에만 자동으로 실행됩니다. `main`에서는 먼저 `plan`이 푸시 직전과 직후의 커밋을 비교하고 검사 범위를 실행 요약에 남깁니다. 경로에 따라 워크플로 전체가 사라지지 않도록 [경로 목록](ci/linux-paths.txt)을 로컬 Mac과 공유합니다. 경로를 바꿀 때는 [경로 테스트](test_ci.py)도 갱신하세요. 직전 커밋이 없거나 버전 태그를 푸시하거나 `main`에서 수동 실행하면 `full`로 판정합니다.

자동 실행을 확인하려면 `gh run list --repo Bon99yun/pstack-codex --workflow 453643715 --event push --branch main --commit <SHA>`에서 해당 실행을 찾고 `plan` 요약과 세 검사의 실행 또는 생략 여부를 대조하세요. Ubuntu 검사를 직접 요청할 때는 `gh workflow run 453643715 --repo Bon99yun/pstack-codex --ref main`를 사용하고 해당 SHA의 실행을 확인하세요. 개인 Mac은 GitHub 러너로 등록하지 않습니다.

`main` 푸시에서 `full`로 판정되면 Ubuntu unit 작업의 [검토 스크립트](ci_review.py)는 공식 `cursor/plugins`의 `main`에서 `pstack/`만 원격으로 확인합니다. 공식 main 커밋이 바뀌어도 `pstack/` 트리가 같으면 보고서에 `tree_changed: false`로 표시합니다. Team Kit와 미러의 두 브랜치는 로컬 고정본을 유지하므로 이때 빈 미러 diff는 원격 미러 상태를 나타내지 않습니다.

수동 실행과 버전 태그 푸시는 기존처럼 Team Kit를 포함한 공식 원본과 미러를 함께 검토합니다. 두 방식 모두 충돌이나 수집 오류가 있으면 unit 작업이 실패합니다. 가능한 검토 결과(보고서, 소스별 diff, 플러그인 diff, 고정본 후보)는 14일간 artifact로 남기고 필수 검사를 계속합니다. 로컬에서 전체 소스를 검토하려면 `python3 codex/sync.py --output "$review/source"`를 실행하세요. 원본 변화는 자동 커밋·병합·게시하지 않습니다.

| 상태 | 종료 코드 | 확인할 사항 |
|---|---|---|
| unchanged | 0 | 리비전, 트리, 파일과 변환 결과 유지 |
| changed | 0 | 새 리비전이나 변경 파일, `review` 항목 대조 |
| conflict | 1 | 충돌 목록과 남아 있는 diff 확인 |
| failed | 2 | 조회·데이터 검증 오류, 출력 경로 확인 |

unit은 경로 판정, Python 회귀 및 실제 샌드박스 검사를 담당합니다. native는 신규 설치와 .7·.10 갱신을 구분해 검사합니다. tools는 원본 테스트 의존성과 해시 고정 TLC·Lean을 임시 위치에 받습니다. 한 작업이 실패해도 다른 작업의 결과를 확인할 수 있습니다. 변환기, 고정본 또는 검증 사례를 바꿨다면 `python3 codex/port.py`로 설치본의 `scripts/update-inputs.json`도 재생성하세요.

## 실모델 품질 평가

### .12에서 추가된 별도 행동 검증과 A/B 비교

실모델은 **기본 CI에서 호출하지 않습니다**. 기존 CLI 로그인이 있고 비용과 권한을 확인한 경우에만 아래에서 필요한 명령을 선택하세요. 저장소 밖에 소유자 전용 폴더를 만들고 인증 파일을 넘기지 마세요. 각 모드는 별도 파일을 쓰고 최초 결과를 보존합니다.

```sh
report=$(mktemp -d)
python3 -B codex/live.py --live --deslop-behavior --output "$report"
python3 -B codex/live.py --live --deslop-tools --output "$report"
python3 -B codex/live.py --live --native-pair --output "$report"
python3 -B codex/live.py --live --ab --max-tokens 1350000 --output "$report"
python3 -B codex/live.py --live --ab-work --max-tokens 650000 --output "$report"
```

- [판단 실험](deslop_eval.py)은 최대 여섯 번의 모델 선택을 고정된 편집·검증 절차와 대조합니다. 커밋 전 선택, 꼭 필요한 설명·검증 보존, 군더더기 제거와 새 후보 재검증을 확인합니다. 읽기 전용·승인 없음·기존 커밋 푸시만 요청한 경우에는 실제 합성 저장소의 HEAD·인덱스·파일이 바뀌지 않아야 합니다.
- [도구 실험](tool_eval.py)의 `--deslop-tools`는 `poteto-mode` 본문과 커밋 요청만 줍니다. 모델이 직접 `deslop`을 읽고 검사·편집·스테이징·재검증·커밋 도구를 선택했는지 기록합니다. 별도 임시 Git 저장소에서 고정된 파일과 검사만 다루고 Git 전송을 막습니다. 모델이 임의 셸, 경로, 테스트 코드나 푸시를 지정할 수 없습니다. 이 실험은 제한된 도구 선택을 측정합니다.
- `--native-pair`는 실제 네이티브 자식 둘에게 서로 다른 합성 과제와 역할별 확인 코드를 줍니다. 로컬 MCP 도구가 CLI의 호출자·부모 ID와 답을 대조한 뒤 그 자리에서 서로 다른 일회성 표식을 발급합니다. 부모가 각 표식을 역할별로 정확히 돌려줘야 수신으로 셉니다. `exec --json`에서 wait가 비어도 이 독립 증거는 확인할 수 있습니다. 이 실험의 통과는 수신에 한정됩니다. 별도 종료 통보와 로드 목록이 없으면 해제는 미확정입니다.
- 텍스트 A/B의 `paired-inline-v4`는 두 평가군 모두 `exec -c 'approval_policy="never"'`와 읽기 전용 샌드박스를 사용합니다. 루프백 사전 검사와 각 텍스트 실행 전에 `codex app-server --print-startup-config`로 관리 요구를 확인합니다. 요구를 확인할 수 없거나 `never` 또는 읽기 전용이 금지되면 요청을 보내지 않습니다. 실제 JSONL의 승인·샌드박스 대체 경고와 stderr의 사람 승인 경고도 확인해 해당 응답을 채점하지 않고 중단합니다. 같은 v4라도 `policy_check`가 없는 기록은 실효 정책을 확인할 수 없어 현재 기록과 섞지 않습니다. 예전 실행을 이어 쓰지 말고 새 폴더를 사용하세요.
- [A/B](paired_eval.py)는 .10의 60개 고정 과제와 `deslop` 하나에 각각 새 스레드 두 개를 씁니다. 같은 모델·추론 강도·권한·질문·출력 형식으로 본문 유무만 바꾸고, 미주입 우선과 주입 우선을 번갈아 적용합니다. 본문을 직접 넣는 실험입니다. 사전 점검은 로컬 모의 응답으로 실제 CLI 요청의 본문과 공통 문맥을 대조합니다. `automate-me`의 내장 `skill-creator` 추가 호출은 두 조건에서 모두 실행 단위로 막습니다. 설치된 플러그인의 명시 호출·미호출은 `verify.py`에서 별도로 검사합니다.
- `--ab-work`는 [별도 합성 프로젝트 13개](work_cases.py)를 각 두 번 실행합니다. 최초 실험에서 어느 한쪽이라도 문자열이 달랐던 12개 스킬과 `deslop`을 미리 골랐습니다. 본문 외의 입력·모델·도구·권한은 한 쌍 안에서 동일합니다. CLI는 임시 작업 폴더에서 읽기 전용으로 실행하고, [제한된 도구](work_eval.py)만 별도 합성 폴더에 정해진 형식의 산출물을 쓸 수 있습니다. 모델이 지정한 명령·경로·코드를 실행하지 않습니다. 실사용 프로젝트에서의 성공률이나 61개 전체의 작업 성공률로 일반화할 수 없습니다.
- `--ab`는 최대 122회, `--ab-work`는 최대 26회입니다. **두 명령의 한도는 독립적**입니다. 예시는 200만 토큰을 두 실험에 나눕니다. 각각 누적 입력과 출력 합계에 다음 호출의 여유분 32,768토큰과 65,536토큰을 더해 시작 여부를 확인합니다. 진행 중 사용량은 이를 넘을 수 있습니다. 사용량 누락이나 중단된 예약은 자동으로 다시 실행하지 않습니다. 한 쌍만 확인하려면 별도 빈 폴더에서 `--ab --only automate-me` 또는 `--ab-work --only swarm`을 사용하세요. 같은 폴더에서 이전 실행의 한도를 바꾸지 마세요.

### 세 지표 읽기

| 지표 | 평가 단위 | 통과 기준 |
|---|---|---|
| 문자열 일치 `exact` | 61개 텍스트 과제 | JSON 배열을 파싱하고 모든 원소의 문자열을 그대로 비교합니다. 값에 단위를 추가해도 문자열은 달라집니다. |
| 의미 정확성 `semantic` | 같은 61개 응답 | [사전에 고정한 필드 규칙](semantic_eval.py)으로 값과 단위, 정렬·중복, 항목명, 승인 조건을 확인합니다. 예를 들어 시간 단위와 목록의 쉼표 뒤 공백은 지정된 필드에서만 허용합니다. 명확히 틀린 필드가 있으면 실패하고, 판별할 수 없는 표현만 남으면 미확정입니다. |
| 작업 성공률 `task_success` | 독립적으로 호출한 13개 작업 | 도구 호출자와 순서, 실제 산출물 및 독립 검사가 모두 일치해야 합니다. 예를 들어 이관을 두 번 적용하고, 원장 검사가 정상 구현과 재로딩 결함을 구별하는지 확인합니다. `deslop`은 보호할 줄이 남아 있고 수정 후 테스트가 통과해야 합니다. 채팅으로만 완료를 주장하면 실패합니다. |

다음 명령은 저장된 기록만 읽습니다. 단독 평가에는 해당 JSON 한 파일만 지정하세요. 함께 비교할 때는 같은 CLI·모델·설정을 사용하고 서로 다른 스레드로 실행한 기록을 사용합니다.

```sh
python3 -B codex/paired_eval.py "$report/ab.json" --scores
python3 -B codex/paired_eval.py "$report/work.json" --scores
python3 -B codex/paired_eval.py "$report/ab.json" --work-journal "$report/work.json" --scores
python3 -B codex/paired_eval.py "$report/ab.json" --work-journal "$report/work.json" --csv
```

- `confirmed_percent`는 전체 예정 과제 중 통과가 확인된 비율이고 `judged_percent`는 판정 가능한 과제 중 통과 비율입니다. 각 지표에 통과·실패·미확정 건수를 표시합니다. `paired.delta_pp`는 양쪽 모두 판정 가능한 쌍에서 주입 비율에서 미주입 비율을 뺀 퍼센트포인트입니다. 미실행·통신 중단은 미확정이며 CSV에서 측정하지 않은 지표는 빈칸입니다. 실행 명령의 종료 코드 0은 두 조건의 결과와 사용량을 수집했다는 뜻입니다. 모델이 실패한 과제도 결과에 포함됩니다.
- `ab.json`, `work.json`에는 실험별 입력·스레드 해시, 판정, 시간과 토큰이 남습니다. `ab-summary.json`, `work-summary.json`에서 과제별 차이를 확인하세요. 본문과 모델 답변 원문은 기록하지 않습니다. 오프라인 대조는 저장된 근거를 집계하며 원문을 다시 판정하지 않습니다. 이전 v1·v2의 정확 일치와 제한된 사후 동치 기록은 그대로 읽습니다. 새 필드 증거가 없는 과거 실행에는 새 의미 점수를 부여하지 않습니다.
- 텍스트 시간 비교는 절전 등 시계 차이를 분리합니다. `--exclude-time 스킬명`은 지정한 쌍을 `comparable_seconds`에서만 제외합니다. 작업 쌍의 시계 차이는 `clock_gap`에 남습니다. 과제당 한 쌍이며 캐시와 서버 상태의 영향을 받습니다.

### 기존 기준 과제와 reflect 진단

[개별 과제](fixtures/live.tsv)의 두 번째 열과 해당 SKILL.md를 [비대화형 CLI](https://learn.chatgpt.com/docs/non-interactive-mode)에 제공합니다. 정답 열은 로컬 판정에서만 씁니다. 각 과제는 결정·계산·경로·수정식·편집 문장 중 여러 결과를 JSON 배열로 요구합니다. [합성 검증](test_live.py)은 각 필드의 변조, 답 반복, 잘못된 도구·자식 연결, 중단과 재개를 따로 검사합니다. 실제 스킬 로딩은 합성 응답을 쓰는 `verify.py`에서 검사합니다. 이 평가의 선택형 사례는 완성된 앱이나 장문 결과물의 품질을 증명하지 않습니다.

이미 로그인된 Codex CLI 0.177.4에서 모델 사용을 허가한 경우에만 실행하세요. 비용과 계정 한도가 적용됩니다. 별도 인증 정보를 스크립트에 주지 마세요.

```sh
report=$(mktemp -d)
python3 codex/live.py --live --output "$report"
python3 codex/review_live.py "$report/live.json" --summary
```

- gpt-6.2-sol low로 스킬별 1회와 네이티브 두 자식 협업 1회를 순차 평가합니다. 같은 출력 폴더로 재개하며 호출 전 예약해 결과가 불확실한 요청을 자동 반복하지 않습니다. 개별 90초, 네이티브 협업 180초, 기본 평가에서 부모 요청 최대 63회입니다. `--retry-transport`는 전송·시간 오류, `--diagnose-team`은 자식 증거 누락에만 별도로 사용합니다. 기본 실행에서 정확히 일치하지 않은 항목은 실패로 남습니다. `review_live.py`는 제한된 단위·레이블 변형의 해시를 대조하며 원 점수를 바꾸지 않습니다.
- 기본 `reflect`는 세 번째 필드가 정확히 `propose`여야 해당 필드를 통과합니다. 별도 진단인 `reflect_actions`는 문구 전체를 대조해 제안, 승인 대기, 설치, 승인 추정 등을 구분합니다. 목록에 없는 표현과 모순된 문구는 `unknown`으로 남습니다.
- `review_live.py`는 과거 기록에서도 백로그에 제안하고 설치 전 승인을 요구하는 제한된 합성 문구를 대조합니다. ID와 개수를 포함한 JSON 배열 전체의 해시가 일치하고 기록에 모순이 없을 때만 사후 동치로 집계합니다. 진단 레이블만으로 동치를 인정하지 않으며 원 점수와 실패 필드를 유지합니다.
- 승인 판단만 다시 확인하려면 `python3 codex/live.py --live --diagnose-reflect --output "$report"`를 실행하세요. 별도 가상 과제 한 건에서 미승인, 명시적 거부, 지정한 프로젝트 경로 승인, 개인 경로 거부를 순서대로 묻습니다. 결과는 `reflect-v2.json`의 `checks`와 `reflect_actions`에 기록합니다. 같은 폴더에서 재시도하지 않으며 기본 평가 통계에 합산하지 않습니다.
- `--ignore-user-config --ignore-rules --ephemeral`과 읽기 전용 임시 프로젝트를 사용합니다. 셸·검색·앱·플러그인·훅을 비활성화하며 실행할 때 CLI가 기존 로그인을 직접 사용합니다. 모델 서비스 통신과 도구 네트워크 권한은 구분됩니다. 원시 출력 대신 요청·응답 해시, 판정 필드, 도구 종류와 사용량을 기록합니다. 제공된 토큰 통계의 범위는 CLI에 따라 다르며 청구액은 계산하지 않습니다.
- 네이티브 `spawn_agent`와 `wait`의 서로 다른 자식 ID, 역할, 완료 메시지, 부모 통합을 확인합니다. CLI가 자식별 상태를 생략하면 미검증으로 기록합니다. 승인된 별도 관리 평가가 필요할 때만 `python3 codex/live.py --live --managed-pair --output "$report"`를 사용하세요. 별도 프로세스 두 개에 explorer와 verifier를 맡기고 양쪽 결과가 통과하면 통합 모델을 한 번 호출합니다. `managed.json`은 네이티브 협업과 별개입니다.

## 유지보수와 검증

저장소 루트에서 Python 3.9 이상으로 실행합니다. [port.py](port.py)는 Git이 추적하는 원본 스킬과 리소스를 변환하며 테스트 자료와 자동 설치 코드는 제외합니다. `NATIVE`에 열거된 호스트 전용 파일만 배포 폴더에서 직접 관리합니다. 스킬·플레이북·워커·에이전트 지시는 공식 파일에서 생성합니다. [문구별 변환](compat.json)과 [공통 변환기](guidance.py)를 고친 뒤 재생성하세요. 고정 원문이 한 번만 일치하는지, 변경한 모델·기능·권한 제약이 여전히 필요한지 확인합니다. 하위 문서의 경로·호출 이름·지원하지 않는 지시 검사는 후보와 설치본에 동일하게 적용합니다. 원본 버전을 바꿀 때는 새 구문과 권한 요구를 검토하고 출처 및 플러그인 버전을 함께 갱신합니다.

```sh
python3 codex/port.py --check
python3 codex/port.py --output "$(mktemp -d)"
python3 codex/test_close_agent.py
python3 codex/test_deslop.py -v
python3 codex/test_fidelity.py -v
python3 codex/test_live.py -v
python3 -B codex/test_quality.py -v
uv run --no-project --script codex/test_migration.py -v
uv run --no-project --script codex/test_runners.py -v
uv run --no-project --script codex/test_sync.py -v
uv run --no-project --script codex/test_workflow.py -v
python3 codex/verify.py
uv run --no-project --script codex/test_native.py
uv run --no-project --script codex/test_native.py --upgrade
python3 codex/verify.py --source Bon99yun/pstack-codex --ref main
uv run --no-project --script codex/test_native.py --source Bon99yun/pstack-codex --ref main
```

`--output`을 생략한 `python3 codex/port.py`는 이식본을 다시 씁니다. 먼저 현재 작업과 동시 변경을 확인하고 별도 디렉터리에서 결과를 비교하세요. 원문 대조와 업그레이드 검사는 고정 커밋과 이전 버전의 Git 객체를 읽으므로 해당 기록이 필요합니다.

- `test_close_agent.py`는 종료 조건, 소유권·실행 중 거부, 이벤트 누락과 도구 등록을 검사합니다. `test_workflow.py`는 가짜 CLI와 실제 Git으로 충돌, 중단, 강제 종료, 권한, 재개, 재시도 및 불량 응답을 재현합니다.
- `verify.py`는 설치 파일과 app-server의 `plugin/list`·`skills/list`, 암시 선택 목록 두 항목, 명시 호출, 스크립트 및 제거를 확인합니다. `test_native.py`는 모의 응답으로 `swarm`의 동시 처리, `arena`의 공유 문맥 노출 대조와 설치본 입력·승인·점수 고정, 위임 비활성화, 역할 등록·사용·해제, 병렬 실행과 복구, 링크 경로 거부, 실제 CLI 패치 도구의 한글 파일 쓰기·반영·정리를 확인합니다.
- [원문 회귀 검사](test_fidelity.py)는 고정 커밋에서 직접 읽은 61개 스킬, 22개 플레이북, 11개 Markdown 참조·워커의 단계와 문구를 대조합니다. 변환 목록 이외의 변경과 호출 정책 이탈을 검출하고 두 번 재생성한 결과를 배포물과 비교합니다.
- [스킬별 검증 사례](fixtures/skills.tsv)는 요청별 동작 기준 두 가지와 위임·권한·미지원 도구 제약을 검사합니다. 기준 삭제와 금지 지시 삽입도 실패해야 합니다. 실제 CLI로 61개 각각의 명시 호출이 정확히 하나의 설치 본문을 주입하는지, 같은 요청에서 호출명을 빼면 주입되지 않는지, 일반 요청·없는 이름·합성 오류가 올바르게 처리되는지 검사합니다. `--upgrade`는 같은 임시 마켓플레이스에서 .7, .10, .11, .12, .13, .14, .15, .16, .18의 활성 스킬 이름과 역할 파일을 확인한 뒤 .18에서 새 버전으로 갱신합니다.
- [test_deslop.py](test_deslop.py)는 임시 Git 저장소에서 정리 전 결과 재사용, 부분 스테이징, 다른 파일 혼입, 검증 실패와 동시 변경을 검사합니다. [test_native.py](test_native.py)는 로컬 응답으로 단독 호출과 `poteto-mode`의 설치본 링크 읽기, 합성 코드 수정, 재검증, 테스트 커밋 대조를 재현합니다. 읽기 전용·푸시 전용 요청의 쓰기 차단은 CLI 샌드박스에서 확인합니다. 어떤 코드가 불필요한지 모델이 스스로 판단했거나 실제로 푸시했다는 검사는 아닙니다.
- [Arena 격리 검사](docs/arena.md)는 macOS에서 `python3 -I -B codex/arena_macos_test.py -v`, Ubuntu x86-64에서 `bash codex/ci.sh arena-linux`로 실행합니다. 서명 또는 해시를 확인한 실제 CLI에 로컬 합성 응답을 돌려줍니다.
- 두 통합 테스트는 별도 임시 HOME·CODEX_HOME과 테스트용 설정을 만들고, 실제 CLI의 모델 요청에는 로컬 서버가 합성 응답을 보냅니다. 사용자 설정·인증 파일 경로를 받거나 복사하지 않습니다. 실모델의 응답 품질이나 계정별 모델 권한은 검증하지 않습니다.

원본 도구 테스트는 네트워크와 Bun, Node, npm을 사용할 수 있을 때 `bash codex/test-tools.sh`로 실행합니다. 외부 테스트 의존성을 임시 디렉터리에 설치합니다. 실제 TLC와 Lean 검사는 각각 `TLA2TOOLS`와 `LEAN_SYSROOT`가 없으면 건너뜁니다.

관련 공식 문서는 [플러그인 패키징](https://developers.openai.com/codex/plugins/build/), [스킬 호출 정책](https://developers.openai.com/codex/skills/), [Codex 하위 에이전트](https://learn.chatgpt.com/docs/agent-configuration/subagents), [비대화형 실행](https://learn.chatgpt.com/docs/non-interactive-mode), [app-server](https://developers.openai.com/codex/app-server/)에서 확인할 수 있습니다.

### 공개 안내 사이트

[공개 안내 사이트](https://bon99yun.github.io/pstack-codex/)는 `main`의 [docs/](../docs/)에 있는 정적 파일만 사용합니다. 빌드 단계나 자바스크립트는 없습니다. 저장소 루트에서 아래 명령으로 동일한 하위 경로를 재현합니다. 브라우저에서 `http://127.0.0.1:8000/pstack-codex/`를 열어 언어 전환과 스킬 링크를 확인하고 Ctrl+C로 종료하세요.

```sh
preview=$(mktemp -d)
cp -R docs "$preview/pstack-codex"
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$preview"
```

스킬 변경 시 두 언어의 홈과 스킬 목록, [Markdown 색인](../docs/skills.md), README에 적힌 스킬 수와 버전을 함께 확인하세요. 다음 명령은 세 목록의 원문 링크를 설치 대상과 대조하고 두 문서 지도가 같은지 확인합니다.

```sh
cmp llms.txt docs/llms.txt
python3 -c '
import re
from pathlib import Path
expected = sorted(p.parent.name for p in Path("codex/pstack/skills").glob("*/SKILL.md"))
for page in ("docs/skills/index.html", "docs/ko/skills/index.html", "docs/skills.md"):
    names = re.findall(r"codex/pstack/skills/([a-z0-9-]+)/SKILL[.]md", Path(page).read_text(encoding="utf-8"))
    if not expected or sorted(names) != expected:
        raise SystemExit(page)
    print(page, len(names))'
```

주소가 바뀌면 각 문서의 표준 URL과 언어별 대체 링크, 공유 메타데이터, JSON-LD, [사이트맵](../docs/sitemap.xml)을 함께 갱신하세요. 사이트맵에는 안내와 색인 페이지만 넣고 소유권 확인 파일은 제외합니다. 공유 이미지가 바뀌면 [원본 SVG](../docs/preview.svg)를 1200×630 화면에서 배율 1로 렌더링해 [PNG](../docs/preview.png)를 교체하세요. 커밋 후 `bash codex/ci.sh auto`는 HTML·CSS 변경에 문서와 `feature` 검사를 적용합니다.
