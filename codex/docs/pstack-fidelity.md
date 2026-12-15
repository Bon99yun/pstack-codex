# pstack 원문과 Codex 이식본 비교

> 아래 표와 수치는 .13 당시의 기록이다. .15의 `arena`는 공유 문맥 노출을 확인하면 익명 심사를 보류한다. [현재 심사 절차와 확인 범위](arena.md)를 참조한다.

2026년 12월 15일 Mac에서 확인한 `0.15.51-codex.13`의 기록이다. 비교 기준은 [cursor/plugins의 고정 커밋](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack), [같은 커밋의 Team Kit deslop](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/cursor-team-kit/skills/deslop/SKILL.md), 이 브랜치의 `38d8123a861ac64ba4772dbefa5eb7c19a3f1123`이다. 공통 지시와 개별 차이를 현재 파일 및 Git 객체로 대조했다.

**선택한 스킬이 정한 역할과 순서로 진행한다.** `swarm`은 독립된 작업을 먼저 시작하고 전원의 결과를 회수한다. `arena`는 동일한 과제를 서로 보지 못하는 후보에게 맡기고 새 심사자에게 작성자를 가린 결과를 준다. `poteto-mode`는 원칙을 읽고 작업을 분해하며 허용된 범위에서 완료 조건까지 진행한다. 관리 실행기나 일괄적인 자체 심사가 이 과정을 대신하지 않는다.
실제 Codex CLI와 로컬 모의 응답으로 설치·호출·업그레이드·제거를 확인했다. Mac의 단위·도구 검사 **777건**과 CLI **3개 묶음**이 통과했다. 실제 모델의 판단이나 교차 공급자 심사 품질은 측정하지 않았다.

| 비교 항목 | .12 | .13 |
|---|---|---|
| 스킬의 기본 지시 | 모든 스킬에 직접 순차 실행과 사용자 개별 위임 요청 조건을 부여 | 적용되는 스킬과 상위 지침이 허용하는 위임을 수행. 사용자의 금지와 별도 승인 요건을 우선 |
| 명시 호출로 제한한 스킬 | 61개 | 공식 `disable-model-invocation: true`가 있는 59개. `setup-pstack`과 `deslop`은 암시 선택 가능 |
| 공통 부분을 제외한 뒤 원문과 동일한 스킬 본문 | 29/61개 | 37/61개. 호출명 변환만 있는 1개까지 포함하면 38개 |
| 원칙 본문 일치 | 20/24개 | 24/24개 |
| 플레이북 22개의 제목·번호·응답 형식 표식 수 | 114개 | 156개. 각 파일의 표식과 순서, 기록한 변환을 반영한 전문 일치 |
| 하위 에이전트 원문 | Comment Sicko 발췌, 별도 poteto-agent 본문 없음 | 두 역할의 지시 본문을 참조 파일로 배포. 작업 지시와 수용 기준은 `worker.md`에 유지 |
| 내장 정리와 검증 | 커밋 후보 보호·재검증 절차 | Team Kit 원문을 앞에 두고 기존 검사 유지. 검토 전용·기존 커밋 푸시 전용은 수정 금지 |

본문 비교에서 YAML, 각 버전 공통 머리말, 앞뒤 공백만 제외했다. `deslop`에 붙인 검증 절차와 도움말의 도구 찾기 절은 본문 차이에 포함한다. 원칙은 61개 안에 포함된다. 표식 수는 코드 블록 밖의 Markdown 제목, 줄 앞 단계 번호, `**Reply:**`의 총수다. 모델 판단의 품질과 정답률은 별도로 측정해야 한다. [대조 테스트](../test_fidelity.py)는 머리말과 별도 부록을 분리하고 호출명·링크와 명시한 대체 문구를 반영한 뒤 **61개 스킬, 22개 플레이북, 11개 Markdown 참조·워커**의 전체 문장을 비교한다.

## 권한과 도구가 허용하는 범위

- [OpenAI의 하위 에이전트 안내](https://learn.chatgpt.com/docs/agent-configuration/subagents)와 확인한 CLI의 실행 지침을 기준으로 한다. 사용자와 상위 지침이 허용한 경우에만 선택한 스킬의 위임을 수행한다. 호스트가 사용자의 직접 요청을 요구하면 그 요청이 있어야 한다. 위임이 꺼져 있거나 금지되었을 때 다른 CLI나 외부 서비스로 우회하지 않는다.
- 독립 작업은 슬롯 범위에서 함께 시작한다. 부족한 슬롯은 다음 차례로 넘긴다. 쓰기는 소유자·경로·기준 SHA를 구분하고 이전 작성자의 종료와 남은 변경을 확인한다. 알림, 시간 초과, 취소 요청, 작업 완료, 실제 런타임 해제는 각각 구분한다.
- 원본의 전용 모델 ID와 클라우드 옵션을 임의로 재현하지 않는다. 현재 허용된 모델·추론 강도와 역할 설정을 확인하고, 지정할 수 없을 때는 허용 범위에서 상속한다. 독립 후보 부족, 비공개 조건 위반, 다른 공급자 심사 미실행은 명시한다. 같은 공급자의 독립 심사나 자기 검토를 다른 공급자의 판정으로 기록하지 않는다. 필수 근거가 없으면 해당 판정과 그에 의존하는 병합을 보류한다.
- 읽기 전용 지시와 실제 샌드박스를 구별한다. 개인 세션·인증 저장소를 훑지 않으며 공유 가능한 기록만 가려서 전달한다. 설치·설정 변경·커밋·푸시·PR·메시지·병합·배포·예약·파괴 작업은 승인 범위와 현재 호스트 권한을 확인한다. 불가능한 단계와 직접 의존하는 단계만 보류한다.
- [스킬 호출 정책](https://learn.chatgpt.com/docs/build-skills)에 맞춰 `agents/openai.yaml`의 `allow_implicit_invocation`으로 변환했다. 일반 요청에 두 설명이 보인다는 사실과 명시 호출 시 본문이 주입된다는 사실을 따로 검사했다. 자연어만으로 모델이 실제로 선택하는 빈도는 측정하지 않았다.
- [Codex용 플러그인 형식](https://developers.openai.com/codex/plugins/build/)과 기존 로컬 마켓플레이스 진입점을 유지했다. 이름·버전 접미사·설치 경로와 공개판 표시는 구분한다. 원본의 왕관과 노란색은 `poteto-mode` 머리말과 CLI 표시명·브랜드 색상에 반영했다. TS·TSX 경로 키는 보존하되 그 키만으로 Codex가 자동 선택한다고 가정하지 않는다.

## 재생성과 갱신

[고정 정보](../sources.json)는 공식 `0a7e681`과 [미러 upstream](https://github.com/backnotprop/pstack/tree/68ba1e138bb080c90dfc3b6dd2805e80ea559bdf), [미러 main](https://github.com/backnotprop/pstack/tree/dc4938dcef15a2b1417cc5457a2e3a5b1bdade37)을 각각 보관한다. [sources.py](../sources.py)에서 공식 pstack의 스킬·두 에이전트·패키지 선언·라이선스와 같은 커밋의 Team Kit 스킬·라이선스까지 611개 파일을 읽는다. 공식 입력의 SHA-256은 `d569a8d38d54c24826b1ebefcd79b6a1d52cbbcf6ae3afbaa5fd7828338414e3`이다. 해시는 정렬된 경로별 텍스트와 실행 비트를 [checksum](../sources.py)으로 계산했다.

1. 미러는 별도 비교한다. 포크 PR과 터미널 출력 안전성을 위한 `watch-pr` 두 파일과 연관 테스트 두 파일만 양쪽 해시가 일치할 때 적용한다. 미러의 스킬 본문과 정책 파일은 사용하지 않는다.
2. [port.py](../port.py)와 [guidance.py](../guidance.py)가 호출명, 경로, 원칙·플레이북 링크와 공통 보호 규칙을 적용한다. [compat.json](../compat.json)의 47개 파일별 218개 문구 쌍은 고정 원문이 한 번 나타날 때만 적용한다. 원문 문자열을 찾지 못하거나 중복되면 후보를 검토 대상으로 남긴다. 워커나 플레이북 전체를 별도 축약본으로 덮어쓰지 않는다.
3. [sync.py](../sync.py)는 변경된 공식·미러 파일과 플러그인 차이를 별도로 남긴다. 에이전트, Team Kit, 라이선스, 삭제·충돌, 지원하지 않는 지시, 검증 단계 누락은 검토를 요구한다. [설치본 갱신 입력](../pstack/scripts/update-inputs.json)에 변환기·문구 목록·검사와 후보 고정 정보의 해시를 기록한다. 검토 후보 생성만으로 설치본이나 고정 리비전을 바꾸지 않는다.
4. 공통 호출 표기는 `/이름`에서 `$pstack:이름`으로, 프로젝트 스킬은 `.agents/skills/`로 바꾼다. 명시 호출 전용인 관련 스킬과 원칙은 실제 로드된 파일에서 상대 경로로 읽는다. 실행 중 다른 모델 턴을 여는 우회 호출은 금지한다.

세션의 상태는 실제 도구로 확인한다. `clock.sleep`은 지정한 시간 동안 기다리며 새 프롬프트를 만들지 않는다. `send_message`는 유휴 작업자를 깨우지 않는다. 아직 같은 트리에 있고 보존할 상태가 있는 작업자는 `followup_task`로 이어간다. 회고와 심사에는 허용된 자료만 제공하고, 채팅 ID가 없을 때는 출처를 남긴다. 프로젝트와 플러그인에 같은 이름의 스킬을 두고 설치 전후의 호출 범위도 검사했다.

## 스킬별 대조

아래 링크는 `codex/pstack/skills/<이름>/SKILL.md`를 가리킨다. 각 폴더의 `agents/openai.yaml`은 위 정책을 따른다. ‘동일’은 공통 머리말을 제외한 본문 일치, ‘호출명’은 이름 표기만 다름, ‘변환’은 그 밖의 본문 차이가 있음을 뜻한다. 호출 표기와 안전 규칙 이외의 사항은 마지막 열에 적었다.

| 파일 | .12 | .13 | 보존한 지시와 차이의 이유 |
|---|---|---|---|
| [`architect`](../pstack/skills/architect/SKILL.md) | 동일 | 동일 | 설계의 경계와 스케치 제출 지점 유지 |
| [`arena`](../pstack/skills/arena/SKILL.md) | 변환 | 변환 | 동일 과제·후보별 격리·블라인드 교차 심사·선택·이식·재검증. 모델 거절 시 허용된 대체 또는 탈락을 공개하고 독립 후보가 2개 미만이면 경연 미완료 |
| [`automate-me`](../pstack/skills/automate-me/SKILL.md) | 변환 | 변환 | 병렬 기록 분석과 선택 질문, 모드 제작·검증 절차 복원. 공유가 허용된 기록, `skill-creator`, 프로젝트 경로와 승인한 쓰기·PR로 한정 |
| [`benchmark-checklist`](../pstack/skills/benchmark-checklist/SKILL.md) | 변환 | 변환 | 측정 설계와 재현 기준 유지. Mac 코어 수 명령 추가, 다른 프로세스의 중지는 권한 확인 후 진행 |
| [`blast-radius`](../pstack/skills/blast-radius/SKILL.md) | 변환 | 동일 | 근거를 추적하는 원래 조사와 영향 보고 방식 복원 |
| [`bro`](../pstack/skills/bro/SKILL.md) | 동일 | 동일 | 응답 말투와 길이 그대로 유지 |
| [`correct`](../pstack/skills/correct/SKILL.md) | 변환 | 동일 | 수정 판단과 응답 지침 복원 |
| [`create-formal-verification-skill`](../pstack/skills/create-formal-verification-skill/SKILL.md) | 변환 | 변환 | 프로젝트 검증 스킬 위치를 `.agents/skills`로 지정. 증명·실행·제출 기준 유지 |
| [`create-verification-skill`](../pstack/skills/create-verification-skill/SKILL.md) | 변환 | 변환 | 프로젝트 경로 변환. 자격증명 열람 없이 승인된 테스트 접근 여부로 실행 준비 확인 |
| [`deslop`](../pstack/skills/deslop/SKILL.md) | 변환 | 변환 | Team Kit의 다섯 정리 대상과 세 가지 보호 조건 복원. 기준 브랜치 확인, 승인된 범위로 한정, 커밋 후보 보호와 재검증 절차 추가 |
| [`figure-it-out`](../pstack/skills/figure-it-out/SKILL.md) | 변환 | 변환 | 체크리스트에 호스트의 `update_plan` 사용 가능. 원칙 읽기, 작업 절차 설계, 가설 검증과 종료 조건 유지 |
| [`how`](../pstack/skills/how/SKILL.md) | 변환 | 변환 | 읽기 전용 조사자 1명과 그 설명을 거의 그대로 전달하는 절차 복원. 위임 불가 시 같은 지시로 조사하고 차이를 알림 |
| [`in-your-own-words`](../pstack/skills/in-your-own-words/SKILL.md) | 동일 | 동일 | 사용자 의도를 자기 말로 확인하는 방식 유지 |
| [`interrogate`](../pstack/skills/interrogate/SKILL.md) | 변환 | 변환 | 독립 반대자와 분리된 재현 환경, 실제 실행으로 입증된 문제만 재실행. 검증 불가 항목은 제외 이유를 남기고 수정 금지 |
| [`ketchup`](../pstack/skills/ketchup/SKILL.md) | 변환 | 변환 | 원래 요약 형식 유지. 전용 시각화 호출을 사용 가능한 도구로 연결 |
| [`ketchup-video`](../pstack/skills/ketchup-video/SKILL.md) | 변환 | 변환 | 영상 제작 절차 유지. 작업 위치는 승인한 임시 공간 |
| [`maintain-formal-verification-skill`](../pstack/skills/maintain-formal-verification-skill/SKILL.md) | 호출명 | 호출명 | 형식 검증 스킬의 호출명만 변환 |
| [`maintain-verification-skill`](../pstack/skills/maintain-verification-skill/SKILL.md) | 변환 | 변환 | 실제 검증 대상의 프로젝트 경로와 호출명만 변환 |
| [`make-bot-ui`](../pstack/skills/make-bot-ui/SKILL.md) | 변환 | 변환 | 루틴·웹훅·서버·개인망·실패 복구 절차 복원. 루틴 생성과 네트워크 노출은 명시 승인, 기본 루프백, 키는 서버 비밀 저장소에만 유지 |
| [`no-comments`](../pstack/skills/no-comments/SKILL.md) | 변환 | 변환 | Comment Sicko의 삭제 우선 판단, 예외, 1회 재심과 2차 기각 시 실패, 후속 설계·근본 수정 복원. 읽기 전용이면 제안만 전달 |
| [`no-prose`](../pstack/skills/no-prose/SKILL.md) | 변환 | 변환 | 문서 감축 전 강제 수단과 대조 평가 복원. Codex 지침 경로 사용, 유료·위임 실행과 기록 열람에 대한 권한 구분 |
| [`poteto-help`](../pstack/skills/poteto-help/SKILL.md) | 변환 | 변환 | 설치·사용·문제 해결·레시피·원칙 색인 복원. 전용 모드 고정이나 외부 명령을 가정하지 않고 설치된 경로·호출법 안내 |
| [`poteto-mode`](../pstack/skills/poteto-mode/SKILL.md) | 변환 | 변환 | 원칙 24개와 플레이북 22개 연결. 직접 위임 지침, 새 작업자 우선, 재사용 예외, 업무별 추론 강도와 승인 범위 내 자율 진행 복원 |
| [`recall`](../pstack/skills/recall/SKILL.md) | 변환 | 변환 | 기본 7일, 자료별 병렬 조사·현재 상태 대조, 5개 이하 요점과 상태 태그 복원. 지정한 공유 자료만 제공하고 누락 명시 |
| [`reflect`](../pstack/skills/reflect/SKILL.md) | 변환 | 변환 | 승인 후 사본 수정. 선택한 기록만 읽고 캐시·기존 파일·명시 호출 정책 보호 |
| [`reframe`](../pstack/skills/reframe/SKILL.md) | 동일 | 동일 | 문제 재정의와 응답 계약 유지 |
| [`setup-pstack`](../pstack/skills/setup-pstack/SKILL.md) | 변환 | 변환 | 모델 탐지·예산 3종·역할별 설정·확인·두 검증 스킬 제안 복원. 세션 표 또는 백업 후 승인한 AGENTS.md 구역, 호스트 상속과 지원 범위 적용 |
| [`sharpen`](../pstack/skills/sharpen/SKILL.md) | 동일 | 동일 | 원문 질문 정제 방식과 응답 형식 유지 |
| [`show-me-your-work`](../pstack/skills/show-me-your-work/SKILL.md) | 변환 | 변환 | 단일 결정 기록, 원자료와 대조, 독립 검토와 Attention 절 복원. 승인된 로그에만 기록하고 검토자·공급자 미확인 시 명시 |
| [`statechart`](../pstack/skills/statechart/SKILL.md) | 변환 | 변환 | TLC·Lean 실행, 원래 표기·보고·출력 기준 유지. 설치 경로 인용, 새 출력 폴더와 의존성 설치 승인 |
| [`swarm`](../pstack/skills/swarm/SKILL.md) | 변환 | 변환 | 분할·경주·혼합, 시작 전 판정 규칙, 동시 시작·전원 회수·한 번 재시도·누락 공개 복원. 슬롯과 독립 출력·SHA 확인 |
| [`tdd`](../pstack/skills/tdd/SKILL.md) | 동일 | 동일 | 실패 재현부터 수정·검증까지 순서 유지 |
| [`teach`](../pstack/skills/teach/SKILL.md) | 변환 | 동일 | `how`와 `why`의 병렬 조사, 신뢰도 표현, 단계별 그림과 대화 속도, 원래 설명 방식 복원 |
| [`technical-writing`](../pstack/skills/technical-writing/SKILL.md) | 동일 | 동일 | 독자, 문장, 제목, 정보 순서와 강도 유지 |
| [`typescript-best-practices`](../pstack/skills/typescript-best-practices/SKILL.md) | 동일 | 동일 | TS·TSX 경로 메타데이터 보존. CLI의 경로 자동 필터링 여부는 미확인 |
| [`unslop`](../pstack/skills/unslop/SKILL.md) | 동일 | 동일 | 글의 군더더기 제거 기준과 전체 예문 유지 |
| [`why`](../pstack/skills/why/SKILL.md) | 변환 | 동일 | 커밋과 PR 대화에서 이유를 찾아 추론과 구분하는 지시 복원 |

### 원칙 24개

각 항목은 `principle-<이름>/SKILL.md`다. 원문 그대로 읽고 결정을 바꾼 원칙만 인용한다.

- **.13에서 본문을 복원한 4개**  [`build-the-lever`](../pstack/skills/principle-build-the-lever/SKILL.md), [`exhaust-the-design-space`](../pstack/skills/principle-exhaust-the-design-space/SKILL.md), [`never-block-on-the-human`](../pstack/skills/principle-never-block-on-the-human/SKILL.md), [`prove-it-works`](../pstack/skills/principle-prove-it-works/SKILL.md)
- **.12부터 원문과 같은 20개**  [`attack-the-premise`](../pstack/skills/principle-attack-the-premise/SKILL.md), [`boundary-discipline`](../pstack/skills/principle-boundary-discipline/SKILL.md), [`encode-lessons-in-structure`](../pstack/skills/principle-encode-lessons-in-structure/SKILL.md), [`experience-first`](../pstack/skills/principle-experience-first/SKILL.md), [`explain-the-number`](../pstack/skills/principle-explain-the-number/SKILL.md), [`fix-root-causes`](../pstack/skills/principle-fix-root-causes/SKILL.md), [`foundational-thinking`](../pstack/skills/principle-foundational-thinking/SKILL.md), [`guard-the-context-window`](../pstack/skills/principle-guard-the-context-window/SKILL.md), [`laziness-protocol`](../pstack/skills/principle-laziness-protocol/SKILL.md), [`make-operations-idempotent`](../pstack/skills/principle-make-operations-idempotent/SKILL.md), [`migrate-callers-then-delete-legacy-apis`](../pstack/skills/principle-migrate-callers-then-delete-legacy-apis/SKILL.md), [`minimize-reader-load`](../pstack/skills/principle-minimize-reader-load/SKILL.md), [`model-the-domain`](../pstack/skills/principle-model-the-domain/SKILL.md), [`outcome-oriented-execution`](../pstack/skills/principle-outcome-oriented-execution/SKILL.md), [`redesign-from-first-principles`](../pstack/skills/principle-redesign-from-first-principles/SKILL.md), [`separate-before-serializing-shared-state`](../pstack/skills/principle-separate-before-serializing-shared-state/SKILL.md), [`sequence-verifiable-units`](../pstack/skills/principle-sequence-verifiable-units/SKILL.md), [`subtract-before-you-add`](../pstack/skills/principle-subtract-before-you-add/SKILL.md), [`test-behavior-not-implementation`](../pstack/skills/principle-test-behavior-not-implementation/SKILL.md), [`type-system-discipline`](../pstack/skills/principle-type-system-discipline/SKILL.md)

## 플레이북 22개

각 파일은 `poteto-mode/playbooks/`에 있다. 상대 링크와 호스트 모델 표기를 바꾸고, 직접 커밋이나 후속 전송을 다루는 11개 경로에 내장 정리와 재검증을 명시했다. 그 밖의 경로도 새 커밋을 만들 때는 같은 규칙을 따른다.

| 파일 | .12 | .13 | 보존한 지시와 차이의 이유 |
|---|---|---|---|
| [`authoring-a-skill.md`](../pstack/skills/poteto-mode/playbooks/authoring-a-skill.md) | 변환 | 변환 | `skill-creator`와 `.agents/skills`로 경로를 바꾸고 설명·참조·실행 검증과 PR 단계 유지 |
| [`autonomous-run.md`](../pstack/skills/poteto-mode/playbooks/autonomous-run.md) | 변환 | 변환 | 감시자와 활성 대화의 `wait_agent`로 이벤트와 대기 만료를 구분한다. 반복마다 판단·기록하고 정체 시 접근을 바꾼다. 별도 예약을 만들지 않는다. |
| [`autopilot-full.md`](../pstack/skills/poteto-mode/playbooks/autopilot-full.md) | 변환 | 변환 | PR당 소유자 1명, 독립 검증자, 두 번째 승인, 병렬 처리와 시간별 점검 복원. 현재 트리의 작업명과 기록으로 중단을 확인하고 단절 시 쓰기 상태부터 대조한다. |
| [`autopilot-stack.md`](../pstack/skills/poteto-mode/playbooks/autopilot-stack.md) | 변환 | 변환 | 전체 절차를 상대 링크로 연결. 매번 깨어나거나 인계받을 때 병합 금지 지시를 다시 읽고 검증에서 멈춘다. |
| [`babysit.md`](../pstack/skills/poteto-mode/playbooks/babysit.md) | 변환 | 변환 | drive·threads-only·check, 헤드별 재검사, Bugbot 분류 복원. 승인된 스크립트 사본에서만 감시하며 답글·해결·푸시는 각각 권한 확인 |
| [`bug-fix.md`](../pstack/skills/poteto-mode/playbooks/bug-fix.md) | 변환 | 변환 | 직접 재현, 이분 탐색, 구현 위임, 동일 환경 재검증, 재현을 먼저 남기는 순서 유지. 승인 모델과 비밀값 가림 적용 |
| [`eval.md`](../pstack/skills/poteto-mode/playbooks/eval.md) | 변환 | 변환 | 반복수, 블라인드 심사, A/B 순서 교환과 오염·누락 처리 유지. 허용 모델과 선별한 실행 근거만 사용 |
| [`feature.md`](../pstack/skills/poteto-mode/playbooks/feature.md) | 변환 | 변환 | 설계 책임자와 구현자 분리, 네 가지 처리량 점검, 별도 검증 복원. 중첩 위임 제한 시 상위 세션이 조정하며 별도 심사가 불가능하면 판정을 보류한다. |
| [`hillclimb.md`](../pstack/skills/poteto-mode/playbooks/hillclimb.md) | 변환 | 변환 | 시도별 위임, 병렬 탐색, 측정 잡음 기준과 정체 돌파 복원. 가능한 모델과 승인된 커밋마다 재검증 |
| [`investigation.md`](../pstack/skills/poteto-mode/playbooks/investigation.md) | 변환 | 동일 | 조사 순서와 보고 형식 동일 |
| [`multi-phase-plan.md`](../pstack/skills/poteto-mode/playbooks/multi-phase-plan.md) | 변환 | 변환 | 다단계 계획과 실행 승인 경계 유지. 내부 플레이북을 상대 링크로 연결 |
| [`opening-a-pr.md`](../pstack/skills/poteto-mode/playbooks/opening-a-pr.md) | 변환 | 변환 | 원래 제목, 40줄 제한, 섹션 순서, 준비된 PR 지침 유지. 커밋마다 내장 정리, 권한이 없으면 PR 초안만 제시 |
| [`pause-safely.md`](../pstack/skills/poteto-mode/playbooks/pause-safely.md) | 변환 | 변환 | 작업 정지·취소 확인·인계 복원. 미승인 또는 검증 실패 시 작업을 보존하고 커밋 보류 |
| [`perf-issue.md`](../pstack/skills/poteto-mode/playbooks/perf-issue.md) | 변환 | 변환 | 추적·성능 가설·구현 위임·같은 조건의 검증 유지. 기본 모델을 허용한 역할 설정 또는 상속으로 매핑 |
| [`prototype.md`](../pstack/skills/poteto-mode/playbooks/prototype.md) | 변환 | 동일 | 실험 목적, 비교와 결정 전달 형식 동일 |
| [`refactoring.md`](../pstack/skills/poteto-mode/playbooks/refactoring.md) | 변환 | 변환 | 행동 고정과 소규모 변경·위임·정렬된 커밋 유지. 모델 상속과 커밋 전 안전 확인 |
| [`runtime-forensics.md`](../pstack/skills/poteto-mode/playbooks/runtime-forensics.md) | 변환 | 변환 | 실행 중 관측과 가설 반증 유지. 계측 및 임시 패치는 승인된 격리 재현 환경에서만 허용 |
| [`session-pickup.md`](../pstack/skills/poteto-mode/playbooks/session-pickup.md) | 변환 | 변환 | 인계 자료·완료분·미완료분 재구성과 실제 검증 복원. 사적 세션 탐색 금지, 관리 실행은 정확한 실행 ID로 확인 |
| [`shipping.md`](../pstack/skills/poteto-mode/playbooks/shipping.md) | 변환 | 변환 | 작성자가 아닌 검증자, 연속된 검증 구간, 패치 일치와 병합 상한 복원. 승인·원격 SHA·소유자·감시 도구 제약 적용 |
| [`trace-forensics.md`](../pstack/skills/poteto-mode/playbooks/trace-forensics.md) | 변환 | 동일 | 대용량 자료 가공과 조사 결과의 보고 방식 동일 |
| [`visual-parity.md`](../pstack/skills/poteto-mode/playbooks/visual-parity.md) | 변환 | 변환 | 구성 요소별 차이가 0이 될 때까지 비교. 세션·예산 종료 시 차이가 남으면 실패로 표시 |
| [`worktree-cleanup.md`](../pstack/skills/poteto-mode/playbooks/worktree-cleanup.md) | 변환 | 변환 | 현재 에이전트 목록만으로 사용 여부를 판정하지 않는다. 고정·진행 중인 작업, 변경·미추적 파일·불명확한 상태를 보존한다. 승인된 경로만 일반 제거한다. |

## 워커와 참조 자료

| 파일 | .12 | .13 | 보존한 지시와 차이의 이유 |
|---|---|---|---|
| [`create-verification-skill/references/feature-map-example/create-note.md`](../pstack/skills/create-verification-skill/references/feature-map-example/create-note.md) | 변환 | 변환 | 예시 명시. 셸 리디렉션으로 해석되는 입력 자리표시자를 인용한 변수로 변경 |
| [`create-verification-skill/references/feature-map-example/README.md`](../pstack/skills/create-verification-skill/references/feature-map-example/README.md) | 변환 | 변환 | Notes 예시임을 표시하고 실행별 별도 임시 디렉터리 사용 |
| [`create-verification-skill/references/feature-map-example/search.md`](../pstack/skills/create-verification-skill/references/feature-map-example/search.md) | 변환 | 변환 | 예시 명시. 검색어 자리표시자를 인용한 변수로 변경 |
| [`no-comments/references/comment-sicko.md`](../pstack/skills/no-comments/references/comment-sicko.md) | 변환 | 변환 | 공식 `agents/comment-sicko.md`의 첫 문구, 예외, `MUST KILL`과 출력 계약. 보호된 제약과 읽기 전용 권한 우선 |
| [`poteto-help/references/prompting.md`](../pstack/skills/poteto-help/references/prompting.md) | 변환 | 변환 | 권한 안에서 진행, 지정 인계 자료, 종료 기준이 있는 세션 내 반복으로 조정 |
| [`poteto-help/references/recipes.md`](../pstack/skills/poteto-help/references/recipes.md) | 변환 | 변환 | 검증 스킬 호출명과 세션 내 반복 지시 변환 |
| [`poteto-mode/references/bugbot-triage.md`](../pstack/skills/poteto-mode/references/bugbot-triage.md) | 변환 | 변환 | 스레드별 원래 분류 기준 보존. 승인 없는 답글과 해결 처리는 초안으로 한정 |
| [`poteto-mode/references/poteto-agent.md`](../pstack/skills/poteto-mode/references/poteto-agent.md) | 없음 | 변환 | 공식 `agents/poteto-agent.md`의 작업자 본문 복원. 반드시 절대 경로로 전체 모드와 원칙을 읽고 경로가 없으면 부모에게 보고 |
| [`poteto-mode/worker.md`](../pstack/skills/poteto-mode/worker.md) | 변환 | 변환 | 작업자 첫 줄, 목표와 수용 기준, 되돌릴 수 있는 판단, PR 양식 유지. 권한이 없으면 부모에게 전달 |
| [`statechart/references/render.md`](../pstack/skills/statechart/references/render.md) | 변환 | 변환 | Pele 버전과 렌더링 절차 유지. 설치 승인 불가 시 Mermaid 원문과 렌더링 누락 표시 |
| [`typescript-best-practices/references/patterns.md`](../pstack/skills/typescript-best-practices/references/patterns.md) | 동일 | 동일 | 모든 패턴과 예제 동일 |

결정 로그의 [decision-log-template.tsv](../pstack/skills/show-me-your-work/references/decision-log-template.tsv)는 원본 바이트와 일치한다. 두 에이전트 파일의 전용 frontmatter는 설치 역할로 자동 등록되지 않는다. poteto-agent의 백그라운드 실행·모델·새 작업자 조건은 호스트가 허용하는 병렬 실행과 역할별 지시로 옮겼다. Comment Sicko는 원래 말투와 판정 기준을 유지하며 읽기 전용 역할에서는 삭제 후보를 보고한다.

## Codex 전용 파일과 실행 경계

다음 경로는 [설치 폴더](../pstack/) 기준이다. 별도 관리 실행은 사용자의 요청과 계획·예산·위임 권한이 있을 때만 선택한다. 현재 대화의 네이티브 작업자와 관리 실행기에 같은 일을 중복 배정하지 않는다.

| 파일 | 차이와 이유 |
|---|---|
| [`.codex-plugin/plugin.json`](../pstack/.codex-plugin/plugin.json) | 원래 이름·설명·키워드·MIT 표기를 보존하고 비공식 이식과 저자를 명시했다. CLI 호환 선언, 로컬 버전과 스킬 경로를 유지한다. [마켓플레이스](../../.agents/plugins/marketplace.json)는 그대로다. |
| [CODEX.md](../pstack/CODEX.md) | 허용된 위임, 사용 가능한 모델·도구, 경로와 증거, 승인 조건, 중단·해제 확인. 사용자가 금지한 동작은 실행하지 않는다. |
| [RUNS.md](../pstack/RUNS.md) | 선택한 관리 실행의 역할 설치·진단·예산·복구·적용 절차. 원래 스킬의 진입 조건으로 요구하지 않는다. |
| [`agents/pstack-implementer.toml`](../pstack/agents/pstack-implementer.toml) | 모드 작업 시 제공된 워커·poteto-agent와 원칙을 먼저 읽고 배정된 구현·검증을 맡는다. |
| [`agents/pstack-comment-sicko.toml`](../pstack/agents/pstack-comment-sicko.toml) | 주석 삭제 후보·억제 지시·예외·대상 심벌을 원래 역할 지침으로 검토한다. 이 네이티브 역할은 읽기 전용이다. |
| [`agents/pstack-explorer.toml`](../pstack/agents/pstack-explorer.toml) | 읽기 전용 경로 추적. 근거와 공백을 보고한다. |
| [`agents/pstack-experimenter.toml`](../pstack/agents/pstack-experimenter.toml) | 기준선과 변수, 표본 수, 측정의 한계를 분리한다. |
| [`agents/pstack-reviewer.toml`](../pstack/agents/pstack-reviewer.toml) | 별도 읽기 전용 세션에서 실증 가능한 결함과 근거를 검토한다. |
| [`agents/pstack-verifier.toml`](../pstack/agents/pstack-verifier.toml) | 수용 조건을 독립적으로 확인하고 재현 근거를 남긴다. |
| [`agents/pstack-writer.toml`](../pstack/agents/pstack-writer.toml) | 지정한 문서만 작성·개정한다. |
| [예시](../pstack/examples/)와 [결과 스키마](../pstack/schemas/result.json) | `inspect.json`·`edit.json`·`pipeline.json`과 JSON 결과 규약은 선택형 관리 실행의 입력·출력 예시로 유지한다. |

일곱 역할 모두 배정한 작업에 한정한다. 재위임·설치·외부 작업·커밋·설정 변경 금지, 쓰기 권한이 없으면 읽기 전용, 민감정보 제외 조건을 유지했다. 네이티브에서는 스킬의 출력 양식을 우선하고 상태 보고가 필요할 때 `PASS`·`ISSUES`·`BLOCKED`를 쓴다. 관리 실행기는 구조화한 결과를 요구한다.

### 실행기와 보조 도구

| 파일 | 검토 결과와 예외 |
|---|---|
| [`scripts/pstack_codex.py`](../pstack/scripts/pstack_codex.py) | 별도 실행이 요청될 때만 CLI 인자를 연결하는 진입점이다. 새 모델 세션을 자동으로 시작하는 스킬 지시를 두지 않는다. |
| [`scripts/pstack_flow.py`](../pstack/scripts/pstack_flow.py) | 인계할 필드만 선별하고 민감 표시를 가린다. 원시 출력과 전체 대화 전달을 금지한다. |
| [`scripts/pstack_jobs.py`](../pstack/scripts/pstack_jobs.py) | `worker_prompt`가 역할·허용 경로·선행 증거·제한된 수정 피드백을 조합한다. 제출 전 승인·예산 검사를 유지하며 미지원 시 안내 문구의 순차 대체만 제거했다. |
| [`scripts/pstack_rpc.py`](../pstack/scripts/pstack_rpc.py) | 지정한 작업 폴더와 샌드박스를 확인하고 구조화한 결과 스키마와 함께 `turn/start`에 전달한다. |
| [`scripts/pstack_cli.py`](../pstack/scripts/pstack_cli.py)·[`pstack_protocol.py`](../pstack/scripts/pstack_protocol.py) | 실행 불가 진단에서 영향받는 실행을 중단하고 누락된 근거를 보고한다. CLI 기능·프로토콜 검사는 그대로다. |
| [`scripts/pstack_migration.py`](../pstack/scripts/pstack_migration.py) | 형식 2 허용 버전에 .13을 추가했다. .12 작업의 원래 생성 버전, 소유권과 복구 검사, 형식 1 변환을 유지한다. |
| [관리 실행기 모듈](../pstack/scripts/) | `pstack_*.py` 중 `agents`, `capacity`, `contract`, `git`, `guard`, `integration`, `runners`, `trace`, `update`, `usage`의 역할 소유권, 부하·예약량, 경로 격리, 종료 확인, 승인된 반영, 추적·과금 처리와 `locate.py`의 설치본 탐색은 기존 로직을 유지한다. |
| [`skills/deslop/scripts/candidate.py`](../pstack/skills/deslop/scripts/candidate.py)·[추가 절차](../deslop.md) | 새 커밋마다 현재 세션이 정확한 후보를 점검한다. 부분 스테이징·혼합 변경·검증 실패·검증 후 변경은 중단한다. 셸 전역 훅은 없다. |
| [`show-me-your-work/scripts/log.sh`](../pstack/skills/show-me-your-work/scripts/log.sh) | 기존 로그 형식·링크 대상·경로와 수식 문자를 보호한다. |
| [`poteto-mode/scripts/worktree-audit.sh`](../pstack/skills/poteto-mode/scripts/worktree-audit.sh) | 로컬 Git 상태만 읽는다. 원격 PR 상태·개인 대화·사용 중 여부는 자동 판정할 수 없으므로 근거가 불명확하면 보류한다. |
| [`poteto-mode/scripts/watch-pr/`](../pstack/skills/poteto-mode/scripts/watch-pr/) | `github.ts`는 다른 포크의 PR을 분리하고 `render.ts`는 터미널 제어문자를 제거한다. `cli.test.ts`와 `github.test.ts`는 검사에만 사용한다. `watch-pr`과 `start.ts`는 자동 설치 없이 준비된 Bun 사본으로 실행한다. |
| [`statechart/scripts/run.ts`](../pstack/skills/statechart/scripts/run.ts)·[`lean/run.ts`](../pstack/skills/statechart/scripts/lean/run.ts) | TLC·Java·Lean 자동 설치는 기본적으로 막고 승인한 한 번의 실행에서만 `PSTACK_ALLOW_INSTALL=1`을 사용한다. |
| [모드 도구](../pstack/skills/poteto-mode/scripts/)·[차트 도구](../pstack/skills/statechart/scripts/) | 두 `package.json`과 모드의 `bun.lock`은 배포 패키지 이름을 맞추고 개발용 스크립트를 제외했다. 테스트·컴파일 설정·자동 설치용 `bootstrap.ts`는 설치본에 싣지 않는다. |

공식 입력 중 설치본에서 경로가 같은 비 Markdown 파일은 64개다. 이 중 54개는 내용과 실행 비트가 같고, 나머지 10개의 이유는 위 표에 있다. 원본 테스트와 개발 전용 파일 451개는 배포에서 제외한다. 원본의 README·공개 가이드·브랜드 자산과 Benny 자동화는 CLI의 스킬 실행 입력에 포함하지 않았다. 응답·설치에 쓰이는 라이선스는 [pstack](../pstack/LICENSE)과 [Team Kit](../pstack/skills/deslop/LICENSE)에 각각 유지한다.

## 검증 결과와 한계

- **기준 보존** — 비교 기준은 `38d8123`이다. `pstack/`과 `cursor-team-kit/`을 `0a7e681`에 대조해 차이가 없음을 확인했다. 설치와 실행은 임시 작업 공간과 격리 프로필에서 검증했다.
- **재현성** — `port.py --check`와 별도 디렉터리 두 곳으로의 재생성을 검사했다. 총 255개 파일의 바이트와 모드가 같고, 오프라인 갱신의 `plugin.diff`는 비어 있으며 충돌은 없다. 배포물의 `sources.checksum`은 `1cca3094539fcc4bf2a29f7283b390a16e7cec2be41cd2cc49d4b68bd7d472a7`다.
- **갱신 비교** — 공개 저장소 읽기 전용 조회 시 [공식 커밋](https://github.com/cursor/plugins/commit/f15e96d3151566e00c8b23b9d1fc5b0a449015a3)과 [미러 커밋](https://github.com/backnotprop/pstack/commit/58ed5ba6de650f1388de151375a9ba0b98ffba94)이 고정본에서 이동해 `changed`였다. 세 출처의 선택 파일 변경 0건, 충돌 0건이었다. 후보 고정 정보를 임시 폴더에서 다시 적용해 같은 후보를 얻었고, 현재 설치 패키지와의 차이는 `scripts/update-inputs.json` 안의 고정 정보 해시 한 줄뿐이었다. 변경된 리비전을 채택하지 않았다.
- **테스트 교체** — [스킬별 사례](../fixtures/skills.tsv)와 [검증기](../verify.py)에서 병렬 시작 자체를 실패로 보거나 항상 직접 순차 실행을 요구하던 검사를 없앴다. 원문의 행동과 승인 조건을 확인하며, 보호 지시 삭제·권한 우회·독립성 허위 주장·자체 순차 대체를 삽입한 사례는 실패해야 한다. `principle-exhaust-the-design-space`의 프로토타입 2~3개 지시는 공식 설명란에만 있어 그 위치에서 별도로 검사한다.
- **재현 가능한 부하 검사** — 첫 전체 실행에서는 12초 안에 두 모의 요청이 만나지 못했고, 다음 실행에서는 별도 테스트의 0.45초 고정 지연 중 겹친 작업이 하나뿐이었다. 최초 부하 제한의 구체적 원인은 기록되지 않았다. [모의 실행기](../fixtures/fake_codex.py)는 두 프로세스가 실제로 시작될 때까지 제한 시간 안에서 기다린다. [동시 실행 검사](../test_workflow.py)는 두 작업이 겹치고 최대 2개, 종료 후 0개여야 하며 재위임 거부도 검사한다. [네이티브 테스트](../test_native.py)는 동시 실행 실패 시 허용된 슬롯과 제한 사유만 남긴다. 실제 실행기의 부하·예산·권한 제한은 변경하지 않았다.
- **Mac 검사 경로** — `bash codex/ci.sh local full`은 임시 `HOME`·`CODEX_HOME`·`TMPDIR`에서 적응형 스케줄러를 사용한다. `PSTACK_CI_JOBS=5`를 상한으로 두었다. 커밋 뒤 개인 포크에 게시할 때는 `bash codex/ci.sh plan`으로 범위를 확인하고 `bash codex/ci.sh push`로 깨끗한 복제본에서 검사한다.

| 최종 Mac 검사 | 결과 | 범위 |
|---|---|---|
| Python 단위 검사 | 197건 통과 | 원문 9, 원본 동기화 16, 승인·부하 6, 종료 16, 정리 9, 워크플로 70, 이전 버전 17, 실행 환경 9, 평가 도구 23, 품질 9, CI 13 |
| 도구 검사 | 580건 통과 | Statechart 524건과 PR 감시 56건. TLC·Lean 실제 실행, 한글 폴더 예시, TypeScript 검사 포함 |
| 실제 CLI | 3개 묶음 통과 | 새 설치, 네이티브 역할·관리 실행, 이전 버전 갱신. 모든 모델 응답을 로컬에서 합성 |
| 추가 점검 | 통과 | 원본 조회, Ruff, 배포 재현, `git diff --check`, 안내서·보고서 로컬 경로 |

단위 검사와 도구 검사를 합해 **777건**이다. CLI 세 묶음은 별도로 집계했다. 신뢰하지 않은 임시 프로젝트에서 해당 설정을 비활성화한다는 CLI 로그는 권한 경계 확인 과정에서 발생했다.

**실제 CLI 범위** — Mac Codex CLI `0.177.4`를 임시 프로필과 루프백 모의 응답으로 구동했다. `plugin/list`와 `skills/list`, 61개 명시 호출과 대조 요청 61개, 일반 목록의 두 스킬, 한글 복수 호출, 추가 대조 4건과 합성 실패를 확인했다. 본문 주입 122회와 별도 합성 작업 26회의 쌍 비교는 요청과 도구 연결을 점검한다. .7·.10·.11·.12의 로컬 보관본을 차례로 검사하고 .12에서 .13으로 갱신한 뒤 역할과 플러그인을 제거했다.

`swarm`과 `arena`에서는 CLI가 실제 두 자식 세션을 만들었다. 모의 응답 서버가 두 요청을 동시에 받아야만 각각 새 값을 반환한다. 별도 심사 세션은 채점 기준과 익명화한 두 결과를 받으며 부모 전용 표식과 후보 이름은 받지 않는다. 위임 비활성화에서는 두 스킬 모두 호출이 거부되고 자식 요청이 없었다. 읽기 전용 샌드박스, 계획 위임 승인, 취소·복구, 미지원 모델, 역할 7종, 패치 통합·재검증과 제거도 검사했다.

**확인하지 않은 범위** — 모의 응답이 도구 호출을 지정했다. 실제 모델의 자발적 위임·설명 품질·심사 정확도, 계정별 지원 모델, 서로 다른 공급자의 실제 판정, 실과금, 장시간 실서비스 감시, 실제 PR이나 배포 결과, Linux 호스트의 동작은 검증하지 않았다. 이전 `38d8123`의 정확 일치·의미 판정·작업 성공 비교 도구는 유지했고 유료 평가는 실행하지 않았다. 사용자 설치 환경은 변경하지 않았다.
