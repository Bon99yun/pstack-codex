# 결정 기록을 TSV로 남기기

설치된 기록 도구로 한글과 공백이 있는 파일에 결정을 두 줄 남기고, 링크를 통한 쓰기가 기존 기록을 바꾸지 않는지 확인합니다.

## Sub-features

- `log-create` 처음 쓸 때 머리글과 한 줄을 만듭니다.
- `log-append` 기존 내용을 유지하면서 다음 줄을 추가합니다.
- `log-redirect` 다른 경로로 연결된 파일에 쓰기를 거부합니다.

## How to get to it (user POV)

- [결정 기록 안내](../../../../codex/pstack/skills/show-me-your-work/SKILL.md#logging-a-row)의 `scripts/log.sh`를 사용합니다. 설치 루트 아래 `skills/show-me-your-work/`에 있습니다.
- 기록 파일, 단계, 결정, 이유, 증거, 결과의 여섯 인자를 순서대로 넘깁니다. 같은 파일을 다시 지정하면 이어 씁니다. 기록은 일반 TSV로 다시 읽을 수 있습니다.

## Driving it with probe.py

Preconditions:

- [공통 준비](./README.md)를 마치고 설치된 `log.sh`가 실행 가능해야 합니다. 새 작업 폴더에 `결정 기록.tsv`나 `redirect`가 없어야 합니다.

- **전체 경로.** `pstack_proof=$(.agents/skills/verify-pstack-codex/scripts/probe.py log) && cat "$pstack_proof"`를 실행하세요.
- **처음 쓰기.** `Log absent` 뒤에 `결정 기록.tsv`를 만들고 `read`, `=no`, 탭으로 나뉜 `a`와 `b`, `proof`, `ok`를 기록합니다. 종료 코드 0과 재조회한 머리글 `ts phase decision why evidence result`를 확인하세요. 결정은 `'=no`가 되고 이유는 한 칸으로 이어진 `a b`가 됩니다.
- **이어 쓰기.** 같은 파일에 `check`, `next`, `why`, `proof`, `ok`를 추가합니다. 재조회하면 첫 두 줄이 그대로이고 머리글 한 줄과 결정 두 줄만 있어야 합니다.
- **링크 거부.** 같은 파일을 가리키는 `redirect`로 쓰면 종료 코드 1입니다. `Redirect rejected, original unchanged`와 `PASS log`를 확인하세요.

## Gotchas

- 한글 파일명이 한 인자로 전달돼야 합니다. 링크를 따라가서 쓰거나 거부 뒤 기존 내용이 바뀌면 실패입니다.
- 실제 프로젝트의 기록을 가져오지 마세요. 테스트용 TSV는 정리되고 재조회한 두 시점의 내용은 증거에 남습니다. 이 검사는 기록 도구만 다루며 `$pstack:show-me-your-work`의 전체 검토 절차는 실행하지 않습니다.
