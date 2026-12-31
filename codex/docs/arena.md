# Arena 심사를 분리해서 실행하기

[설치 안내](../README.md#설치)로 `0.15.51-codex.19` 이상을 확인한다. [Arena](../pstack/skills/arena/SKILL.md)는 독립 후보를 모으고, 부모가 각 후보를 직접 검토한 뒤 최종안을 검증한다. 다른 공급자의 판정이 빠졌으면 그 사실을 결과에 남긴다.

## 일반 개발 과제

새 자식과 읽기 전용 권한만으로는 작성자를 숨길 수 없다. Codex CLI 0.177.4에서 `fork_turns: "none"`인 자식도 프로젝트 지침·경로를 받고 `list_agents`로 형제 이름과 완료 답변을 보거나 프로젝트 파일을 읽을 수 있었다. .15부터는 이 경우 심사를 요청하지 않도록 지시한다. 플러그인이 호스트 도구를 제거하지는 않는다.

- 후보를 부르기 전에 과제, 3~6개 채점 기준과 필수 통과 기준을 정한다. 후보에게는 같은 과제만 주고 독립된 세션에서 결과를 받는다.
- 승인된 `arena cross-judge pool`에서 부모와 다른 공급자를 선택한다. 모델 별칭이나 자기소개로 추정하지 않는다. 부모와 후보의 실제 실행 기록, 심사자의 독립성, 접근 가능한 문맥을 확인한다. 해당 공급자나 격리가 확인되지 않으면 심사를 보류한다. 자기 평가나 같은 공급자의 의견은 별도로 표기한다.
- 작성자·계정·모델 단서, 파일명, 주석, 제목, 로그, 이전 점수, 새 라벨이나 지시가 섞인 자료는 보류한다. 코드를 임의로 고쳐 보내지 않는다. 비공개 자료나 출처가 불명확한 자료는 전송하지 않는다.
- 부모가 직접 채점한 뒤 잠긴 심사 결과와 대조한다. 의견이 다르면 근거를 모두 읽는다. 동률이면 경계가 명확하거나 API가 작은 쪽을 우선한다. 같은 해법으로 수렴하면 불필한 변경 없이 합의안을 검증한다. 동일한 답 중 앞쪽 답이 선택될 수 있으므로 순서만으로 우열을 정하지 않는다.

## 공개 Python 과제의 선택 절차

관리형 실행기나 일반 스킬 호출은 아래 명령을 실행하지 않는다. 사용자가 별도 터미널에서 직접 실행한다. 사용자·조직의 허가와 심사 가능 모델이 있어야 한다. 모델 사용량과 외부 전송이 발생할 수 있다. 위임이 금지된 작업에서 이 명령을 대신 실행하지 않는다.

| 요구 사항 | 지원 범위 |
|---|---|
| 실행 환경 | Python 3.9 이상, macOS의 `sandbox-exec` 및 `codesign`. macOS 27.2.1 arm64에서 확인. Linux는 Ubuntu x86-64, bubblewrap 0.9.0, Landlock과 시스템 C 컴파일러·커널 헤더, noexec인 /run/lock 필요 |
| OpenAI 심사 | macOS는 공식 서명된 Codex CLI 0.177.4 또는 0.180.0, Linux는 아래 표의 버전, 기존 ChatGPT 로그인. macOS는 CLI가 만든 설치 식별 파일도 필요. 확인한 모델은 `gpt-6.2-sol` |
| Anthropic 심사 | macOS는 공식 서명된 Claude Code 2.1.347 또는 2.1.358, Linux는 아래 표의 버전, 기존 Claude.ai 직접 로그인. 확인한 모델은 `claude-sonnet-5-5` |
| 입력 | 공개 정수식 또는 단일 Python 함수. 부모와 같은 공급자에서 독립적으로 작성한 후보 2개 이상. 두 공급자가 섞인 제출, 자유형 산문, 여러 파일, 패치와 임의 코드는 이 명령에서 지원하지 않음 |

여러 공급자의 후보를 모으는 일반 Arena의 역할 선택은 유지한다. 이 명령은 모든 작성자와 심사자의 공급자를 분리할 수 있는 경우만 받는다. 관리 정책이나 후크가 문맥을 추가할 수 있는 환경, 네이티브 자식, CI, 우회 접속, 지원하지 않는 서명·버전·로그인에서는 사용하지 않는다. 환경 변수나 보안 설정을 바꿔 거부를 피하지 않는다.

### macOS와 Linux에서 로그인 없이 확인

저장소의 `.19` 루트에서 실행한다. 설치본을 검사할 때는 `judge`를 `$plugin_root/skills/arena/scripts/judge.py`로 지정한다. 두 명령은 PATH에서 선택된 실제 CLI의 출처·버전과 빈 임시 프로필의 비로그인 상태를 확인한다. 이때 네트워크를 차단하고 기존 로그인은 연결하지 않는다. 성공 시 정확한 버전과 `login: empty profile`, `network: isolated`가 나온다. `--send-to`나 `--model`과 함께 사용할 수 없다.

```sh
judge="$PWD/codex/pstack/skills/arena/scripts/judge.py"
python3 -I -B "$judge" --check-client openai
python3 -I -B "$judge" --check-client anthropic
```

### macOS 서명과 무인 회귀

[허용 목록](../pstack/skills/arena/scripts/isolate.py)은 버전 문자열 전체와 Apple 서명 식별자·팀을 함께 대조한다. Codex는 `codex`와 `2DC432GLL2`, Claude Code는 `com.anthropic.claude-code`와 `Q6L2SF6YDW`를 요구한다. 앱 번들과 단일 실행 파일은 각각 PATH에서 실제 서명된 실행 파일이 선택되어야 한다. Claude Code 2.1.347은 `cc-plugin-privacy`만, 2.1.358은 여기에 `cc-plugin-flag-gate`와 `cc-plugin-flag`까지 허용한다. 각 항목의 `path`는 `builtin`, `source`는 정확히 `이름@builtin`이어야 한다. 도구와 MCP 목록은 모두 비어 있어야 한다.

두 CLI를 PATH에 준비하고 저장소 루트에서 아래 명령을 실행한다. 다른 설치본이나 구버전은 해당 실행 파일이 든 디렉터리를 PATH 앞에 두고 같은 검사를 반복한다.

```sh
python3 -I -B codex/arena_macos_test.py -v
```

[회귀 스크립트](../arena_macos_test.py)는 사용자 홈과 Keychain 접근 권한 없이 임시 프로필을 만든다. 실제 서명 검사와 비로그인 확인 후 테스트 프로세스에서만 `127.0.0.1`의 임의 포트 하나로 연결을 허용한다. 실제 CLI가 보낸 익명 입력과 모델을 [로컬 서버](../fixtures/arena_http.py)가 확인하고 합성 점수를 반환한다. 가상 터미널에서 전송 승인, 판정 기록의 버전·모델·요청 해시, 최종 확인과 매핑을 검사한다. 잘못된 서명, 승인, 점수 형식 또는 확인값은 거부해야 한다. 이 검사는 실제 로그인·계정별 모델 권한·외부 심사 결과를 검증하지 않는다.

### Ubuntu x86-64 바이너리와 무인 회귀

저장소에서 `bash codex/ci.sh arena-linux`로 전체 Linux 합성 회귀를 실행한다. Linux는 아래 여섯 ELF의 플랫폼·크기·SHA-256·버전을 대조한다. Claude Code 2.1.354와 2.1.358에서는 별도 승인한 정확한 모델 ID `claude-opus-5-6`을 지정할 수 있다.

| Ubuntu x86-64 클라이언트 | ELF SHA-256의 독립 출처 |
|---|---|
| Codex 0.177.4 musl | `3a06dba71debee8e224a2456767df20081b94478eae5341af05a8ba5f132885f`. [공식 릴리스](https://github.com/openai/codex/releases/tag/rust-v0.177.4)의 tar.gz SHA-256은 `ce7f935d57c42f85e579062da33705e99bd1f88dd174d2abd866db077e63d22c`이며 내부 ELF를 대조했다. |
| Claude Code 2.1.347 glibc | `4e4eea994ca6eb684ac161b897e1871aa286d900b57cd7a0a813c96cdc394fb9`. [공식 manifest의 platforms.linux-x64.checksum](https://downloads.claude.ai/claude-code-releases/2.1.347/manifest.json)을 대조했다. |
| Codex 0.179.0 musl | 313966136바이트, `edfc602904a8b44824d8741ee1c38574ba880734157e17181de72aa56deac316`. [공식 릴리스](https://github.com/openai/codex/releases/tag/rust-v0.179.0) |
| Claude Code 2.1.354 glibc | 326361776바이트, `90de4f327e39b750d9592f5c5254b398f43b5dbc6faa91dc688b7006966ed7e5`. [공식 manifest](https://downloads.claude.ai/claude-code-releases/2.1.354/manifest.json) |
| Codex 0.180.0 musl | 317412152바이트, `046cfe6da4cb02263537141873d63f8a7b457062aabc4a47d99a08c37ccec51b`. [공식 릴리스](https://github.com/openai/codex/releases/tag/rust-v0.180.0)의 tar.gz SHA-256은 `5e71d014a798f154f0bf569f7b3b580b6506ddc3981fadbe8c7947c9bb8ea008`이며 내부 ELF와 [Rekor 해시](https://github.com/openai/codex/releases/download/rust-v0.180.0/codex-x86_64-unknown-linux-musl.sigstore)를 대조했다. |
| Claude Code 2.1.358 glibc | 326460080바이트, `b4867406bbf4053e627d466a46dde08b509962e4f0cd240deefc08ed440617d5`. [공식 manifest](https://downloads.claude.ai/claude-code-releases/2.1.358/manifest.json)의 `linux-x64` 항목과 일치한다. |

실행할 때마다 PATH에서 찾은 파일을 비공개 임시 폴더에 복사하고 그 파일의 해시를 검사한 뒤 같은 inode를 읽기 전용으로 마운트한다. 네임스페이스에는 빈 작업 폴더, noexec 임시 프로필, 시스템 라이브러리·CA·DNS 설정과 선택한 CLI만 제공한다. 컴파일한 Landlock 실행기는 프로젝트, 프로세스 기록과 마운트 정보 읽기를 차단한다. seccomp는 호스트 Unix 소켓 연결과 메모리 파일 생성 등을 제한한다. CLI가 사용할 수 있는 IP 네트워크는 승인 후 심사 단계에서만 열린다. 목적지별 방화벽은 적용하지 않으며 검증한 공식 클라이언트의 공급자 처리를 신뢰한다.

OpenAI는 `CODEX_HOME/auth.json`(기본 `~/.codex/auth.json`), Anthropic은 `~/.claude/.credentials.json`의 기존 일반 파일 하나만 읽기 전용으로 연결한다. 인증 파일은 심사 스크립트가 내용을 읽거나 복사하지 않는다. 읽기 전용 로그인을 갱신해야 하거나 다른 자격 증명 저장소가 필요하면 심사를 보류한다. 관리자 권한이나 격리 완화 없이 위 두 검사를 통과해야 한다.

### 1. 로컬에서 입력 확인

설치 명령이 돌려준 `plugin_root`를 사용한다. 이미 설치했다면 [활성 설치 경로 찾기](../README.md#실행기-찾기와-진단)를 따른다. 캐시 경로를 추정하지 않는다.

```sh
judge="$plugin_root/skills/arena/scripts/judge.py"
python3 -I -B "$judge"
```

프롬프트가 표시되지 않아도 다음처럼 JSON 한 줄을 표준 입력에 넣는다. 아래는 형식 확인용 가상 자료다. 실제 심사나 공급자 증명에 사용하지 않는다.

```json
{"task":"Write def keep(items): with item, result and append to filter falsy values.","signature":"def keep(items):","tokens":["keep","items","item","result","append"],"rubric":["Retain exactly truthy values","Preserve order and duplicates","Return a new list"],"parent":"openai","judge":"anthropic","entries":[{"artifact":"def keep(items):\n    result = []\n    for item in items:\n        if item:\n            result.append(item)\n    return result","private":{"vendor":"openai","session":"demo-one","markers":["AUTHOR_X"]}},{"artifact":"def keep(items):\n    result = []\n    for item in items:\n        if not item:\n            continue\n        result.append(item)\n    return result","private":{"vendor":"openai","session":"demo-two","markers":["AUTHOR_Y"]}}]}
```

첫 명령은 `packet`만 출력하고 끝난다. 모델을 실행하지 않는다. [입력 검사기](../pstack/skills/arena/scripts/ballot.py)는 다음 조건을 적용한다.

- `task`와 `rubric`은 직접 검토한 공개 문장이다. `tokens`는 사전에 정한 식별자와 한 자리 숫자 문자열이다. 식별자는 과제에도 나와야 한다. `signature`를 생략하면 한 줄 산술식만 받는다. 식은 한 글자 변수, `int`, `abs`를 쓸 수 있다.
- 함수는 과제에 명시한 `def 이름(인수):`로 시작한다. 소문자 ASCII 이름, 숫자, 밑줄, 공백 4개 들여쓰기, 단순 대입·조건·반복·목록·튜플·일부 내장 함수와 메서드만 지원한다. 문자열, 주석, 장식자, 임포트, 추가 정의, 미등록 이름 등은 통째로 거부한다. 허용한 코드도 실행하지 않는다.
- `entries`에는 원문 `artifact`와 비공개 `private`만 둔다. `vendor`는 확인한 공급자, `session`은 각 독립 실행에 대응하는 서로 다른 로컬 가명이다. `markers`에 혼입을 검사할 고유 표식을 넣을 수 있다. 실제 로그인 정보나 비밀을 넣지 않는다. 별도 실험용 오답에는 `"private":{"control":true}`를 사용한다. 대조는 독립 작성자 수에 포함되지 않는다. 전체 32개, JSON 한 줄 64 KiB 이내다.

### 2. 한 번의 심사 승인

실제 후보를 확보하고 출처를 대조한 경우에만 아래에서 해당하는 한 명령을 선택한다. 승인된 실제 모델명을 지정한다. 선택한 공급자가 `judge`와 일치해야 한다.

```sh
# OpenAI 후보를 Anthropic에서 심사
python3 -I -B "$judge" --send-to anthropic --model claude-sonnet-5-5

# Anthropic 후보를 OpenAI에서 심사
python3 -I -B "$judge" --send-to openai --model gpt-6.2-sol
```

1. 실제 입력 JSON을 한 줄로 넣는다. 터미널의 줄 길이 제한을 넘는다면 비공개 로컬 입력 파일을 사용한다. Linux에서는 파일 경로를 `frame`으로 지정하고 위 명령 뒤에 `< "$frame"`을 붙인다. 미리보기, 승인 입력, 봉인 결과와 마지막 확인은 같은 제어 터미널을 사용하고 매핑은 표준 출력으로 나온다. macOS에서는 줄바꿈으로 끝나는 JSON 한 줄을 담은 파일의 경로를 `frame`으로 지정하고 위 명령 앞에 `{ cat "$frame" && cat; } |`를 붙인다. 이때 마지막 확인 후에는 Ctrl+D로 입력을 닫는다. 매번 순서와 라벨이 바뀐다. 해당 실행이 표시한 `vendor`, `model`, `packet`의 **모든 내용**과 허용 비용을 확인한다. 노출 가능성이 있으면 여기서 중단한다.
2. 전송을 승인하면 `{"approve":"표시된 approve_sha256 값"}`을 같은 프로세스에 한 줄로 넣는다. 공개 과제·루브릭·임의 라벨의 원문·채점 지시만 사용자 메시지로 보낸다. 새 세션에서 지정한 공급자와 모델의 결과를 확인한다. 실패 시 다른 모델로 재전송하지 않는다.
3. 심사 프로세스 종료 후에만 `verdict`, 공급자, 실제 CLI 버전, 모델, 입력과 요청의 길이·해시, `sha256`을 받는다. 모든 라벨의 기준별 0·1 점수, 근거, 선택, 선택 이유가 있어야 한다. `sha256`은 키를 정렬하고 기본 ASCII 이스케이프와 공백 없는 구분자로 직렬화한 `verdict`의 SHA-256이다. 이 값을 포함해 결과를 먼저 보존한다.
4. `{"sha256":"방금 받은 sha256 값"}`을 같은 프로세스에 넣어 `indices`를 받는다. 값은 처음 넣은 `entries`의 0부터 시작하는 위치다. 대조표는 심사자에게 보내지 않는다. 승인·결과·확인값 오류 시 대조표가 나오지 않는다.

### 확인할 수 있는 범위

[실행 명령](../pstack/skills/arena/scripts/judge.py)과 [격리 설정](../pstack/skills/arena/scripts/isolate.py)은 새 임시 작업 폴더와 제한된 환경을 사용한다. 허용 파일 읽기와 비공개 파일 차단을 먼저 시험한다. 사용자 프로젝트·기록과 임의 실행 파일 접근을 제한한다. 공식 CLI만 기존 로그인을 사용한다. macOS의 Codex는 기존 설치 식별 파일에 대한 읽기·쓰기 열기가 필요해 전후 상태를 대조한다.

Codex는 [app-server](https://developers.openai.com/codex/app-server/)에서 작업 환경 없는 일회성 스레드, 읽기 전용, 공급자 고정, 도구 정책과 종료 후 스레드 정보를 확인한다. 일부 내장 도구 선언과 날짜·시간대 문맥은 남을 수 있다. Claude Code는 [CLI 제한 옵션](https://code.claude.com/docs/en/cli-reference)과 [임시 경로·트래픽 설정](https://code.claude.com/docs/en/env-vars)을 적용하고 초기 도구·MCP 목록, 응답 모델과 사용량의 모델을 대조한다. 양쪽 모두 사용자 입력 재표시가 다르거나 도구 사용이 관측되면 판정을 채택하지 않는다.

입력 해시는 CLI에 넘긴 사용자 메시지, 요청 해시는 CLI의 표준 입력 한 줄에 해당한다. 공급자 내부 메시지, 암호화된 본문, 계정 연결, 문체·공백 등으로 출처를 추론할 가능성까지 확인할 수 없다. 작성자의 실제 출처는 운영자가 별도로 확인한다. 오프라인 검사기만으로도 점수 형식을 고정할 수 있으나 공급자 확인이나 실제 심사 증거가 되지 않는다. 해시는 서명이나 정답 증명이 아니다. 원래 과제의 검증을 따로 수행한다.
