# 스킬을 이름으로 호출하기

일반 질문과 스킬 이름을 붙인 질문을 비교해 Codex가 선택한 pstack 지침만 모델에 전달하는지 확인합니다.

## Sub-features

- `prompt-plain` 이름을 생략한 질문에 명시 호출용 지침이 섞이는지 확인합니다.
- `prompt-how` 같은 질문 앞에 `$pstack:how`를 붙입니다.
- `prompt-pair` 한글 질문 하나에 `$pstack:how`와 `$pstack:why`를 함께 지정합니다.
- `prompt-unknown` 존재하지 않는 이름이 다른 스킬을 불러오지 않는지 확인합니다.

## How to get to it (user POV)

- 새 Codex 프롬프트에서 `$pstack:how`처럼 이름을 고르고 질문을 입력합니다. 한 질문에 여러 이름을 쓸 수도 있습니다.
- [터미널 호출](../../../../codex/README.md#설치)은 `codex exec`에 같은 텍스트를 하나의 인자로 전달합니다. 달러 기호를 보존해야 합니다. 이 검증은 비대화형 CLI 입력 경로만 사용합니다.

## Driving it with probe.py

Preconditions:

- [공통 준비](./README.md)를 마치고 `how`와 `why`가 활성화돼 있어야 합니다. `127.0.0.1`의 임시 포트를 열 수 있어야 합니다.

- **전체 경로.** `pstack_proof=$(.agents/skills/verify-pstack-codex/scripts/probe.py prompts) && cat "$pstack_proof"`를 실행하세요. 아래 네 입력은 각각 별도 CLI에서 실행됩니다.
- **일반 질문.** `Explain the save path from its entry point. No agents. Read only.`의 `injected` 값은 `[]`입니다.
- **한 개 호출.** `$pstack:how Explain the save path from its entry point. No agents. Read only.`에는 `['how']`만 나와야 합니다.
- **두 개 호출.** `$pstack:how 저장 경로와 $pstack:why 결정 이유를 읽기 전용으로 확인`에는 `['how', 'why']`가 나와야 합니다.
- **없는 이름.** `$pstack:not-a-skill inspect the project`의 결과는 `[]`입니다. 네 번 모두 종료 코드 0, `fixture` 응답, `Body and path checks passed, work empty`와 `PASS prompts`를 확인하세요.

## Gotchas

- `fixture`는 로컬 응답입니다. 이름 목록만 맞고 실제 설치 경로나 지침 본문이 다르면 실패입니다. 스킬 목록에 표시되는 이름과 본문이 포함된 호출을 구분하세요.
- 포트 바인딩이나 CLI 요청이 실패하면 중단하세요. 평소의 모델이나 계정으로 재시도하지 마세요. 대화형 선택기, 모델의 답변 품질, 실제 위임은 확인하지 않습니다.
