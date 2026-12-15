---
name: verify-pstack-codex
description: "이 저장소의 pstack-codex 변경을 실제 Codex CLI로 검증할 때 사용합니다. 격리한 로컬 마켓 설치·제거, 스킬 호출, 경로 조회, 결정 기록을 확인합니다."
---

# pstack for Codex CLI 검증

[기능 지도](features/README.md)에서 검증할 사용자 동작을 고르세요. 대상은 [로컬 마켓](../../plugins/marketplace.json)이 배포하는 `codex/pstack/`입니다. 원본 `pstack/`, 평소 쓰는 설치본, 다른 프로젝트는 그대로 두세요.

## Launch

검토한 이 체크아웃의 Git 루트에서 실행하세요. Git, Python 3.9 이상, Bash, `codex plugin`과 `codex app-server`를 지원하는 CLI가 필요합니다. 별도 빌드, 계정, API 키, 데이터 준비는 필요 없습니다. 먼저 아래 명령으로 설치부터 제거까지 확인합니다.

```sh
pstack_proof=$(.agents/skills/verify-pstack-codex/scripts/probe.py install) &&
  test -s "$pstack_proof" && cat "$pstack_proof"
```

각 실행은 [저장소의 설치 절차](../../../README.md#install-and-verify)를 빈 임시 프로젝트에서 시작합니다. 환경은 실행 파일 검색 경로만 이어받고 `HOME`, `CODEX_HOME`, `TMPDIR`를 실행별로 분리합니다. 현재 Git 루트를 로컬 마켓으로 등록하고 `codex plugin add pstack@pstack-codex --json`이 돌려준 설치 위치와 버전을 확인합니다.

`installed, enabled`, 새 stdio app-server의 `plugin/list`와 `skills/list`, 설치 파일 대조를 모두 통과해야 `Ready install`이 나옵니다. 이 버전의 기준은 스킬 61개와 파일 258개입니다. 명령마다 기동과 정리가 끝나므로 상주 서버나 공유 터미널이 필요 없습니다.

## Doctor

이상이 있으면 먼저 다음 읽기 전용 검사를 실행하세요.

```sh
.agents/skills/verify-pstack-codex/scripts/probe.py doctor
```

Git과 Codex 실행 파일, 마켓의 로컬 출처, [배포물](../../../codex/port.py)의 내용·실행 비트, [스킬 계약과 링크](../../../codex/verify.py)를 확인합니다. 종료 코드 0과 `Doctor OK 0.15.51-codex.15`를 확인하세요. 버전은 체크아웃의 플러그인 버전입니다. 별도 프로필을 만들거나 Codex를 시작하지 않습니다. 실제 CLI 버전과 활성 여부는 각 Launch에서 확인하고 같은 Doctor를 설치본에 다시 적용합니다. 실패한 상태에서 재생성이나 재설치로 통과시키지 마세요.

## Drive

아래 명령 중 필요한 것만 실행하고 매번 증거 경로를 기록하세요. 각 명령은 Launch를 포함합니다. 기능별 문서의 모든 진입점과 거부 사례를 대조하세요.

```sh
.agents/skills/verify-pstack-codex/scripts/probe.py prompts
.agents/skills/verify-pstack-codex/scripts/probe.py locate
.agents/skills/verify-pstack-codex/scripts/probe.py log
```

`prompts`만 [verify.invoke](../../../codex/verify.py)를 통해 실제 `codex exec --ephemeral --skip-git-repo-check --sandbox read-only`를 호출합니다. 외부 모델 응답만 `127.0.0.1`의 자동 할당 포트에서 합성합니다. 일반 `codex exec`, 실모델 평가, 위임, 역할 설치, 원격 마켓 갱신은 실행하지 마세요. 전체 `verify.py`와 `test_native.py`에는 임시 Git 커밋 등 별도 작업이 포함됩니다.

## Evidence

표준 출력의 `/tmp/pstack-proof-*.txt` 한 파일이 해당 실행의 증거입니다. 실행별 경로를 사용하세요. `$ROOT`와 `$RUN`은 기록에서만 쓰는 체크아웃과 임시 경로 표시입니다. 명령, 종료 코드, 표준 출력·오류, 전후 목록, 캐시와 파일의 변화를 함께 확인하세요. 호출 검사는 요청 원문 대신 고정 질문, 주입된 이름과 본문·경로 대조 결과를 남깁니다. 프로필, 로그인 정보, 전체 요청은 첨부하지 마세요.

두 `Git refs + status SHA256` 값이 같아야 합니다. 이는 Git 참조와 상태 목록의 비교입니다. 이미 수정된 파일의 내용까지 보장하지 않습니다. Git 전송은 로컬로 제한하며 HTTP 프록시는 루프백으로 지정합니다. 모든 네트워크 트래픽을 측정하는 검사는 아닙니다. 실모델 답변, 대화형 UI, 에이전트 수행 결과를 검증했다고 보고하지 마세요.

## Cleanup

정상 경로에서는 플러그인 제거 후 캐시 부재와 미설치 상태를 확인하고 마켓을 제거합니다. 실패해도 실행이 만든 임시 디렉터리만 정리합니다. [네이티브 검사](../../../codex/verify.py)가 시작한 stdio 프로세스와 루프백 서버는 각 검사 종료 시 닫힙니다. 프로세스 이름으로 종료하거나 전역 설치를 제거하지 마세요.

Launch 직후 같은 셸에서 증거 생존을 확인하세요.

```sh
test -s "$pstack_proof" &&
  grep -Fx 'Cleanup scratch absent = True' "$pstack_proof" &&
  grep -Fx 'PASS install' "$pstack_proof"
```

명령 실패, 필수 관찰 누락, 정리 실패는 모두 실패입니다. 해당 증거와 실패한 진입점을 보존하고 원인을 해결한 뒤 Doctor부터 새 환경에서 반복하세요.

## Helpers

[probe.py](scripts/probe.py)는 `doctor`, `install`, `prompts`, `locate`, `log` 중 하나만 받습니다. `env -S`를 지원하지 않는 환경에서는 `python3 -IB .agents/skills/verify-pstack-codex/scripts/probe.py doctor`처럼 실행하세요. 검사 단언을 끄는 `-O`는 사용할 수 없습니다. 기능이나 진입점이 바뀌면 `$pstack:maintain-verification-skill`로 지도를 점검하세요.
