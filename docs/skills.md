# pstack for Codex CLI · 61 skills / 스킬 61개

[Bon99yun/pstack-codex](https://github.com/Bon99yun/pstack-codex) · [Install](https://bon99yun.github.io/pstack-codex/#install) · [설치](https://bon99yun.github.io/pstack-codex/ko/#install) · [English index](https://bon99yun.github.io/pstack-codex/skills/) · [한국어 색인](https://bon99yun.github.io/pstack-codex/ko/skills/)

Each link opens the corresponding `SKILL.md` in the Codex plugin. Use the exact name at a Codex prompt, followed by a task. The 61 skills include 24 principles. Only `setup-pstack` and `deslop` allow implicit selection.

각 링크는 Codex 플러그인의 `SKILL.md` 원문을 엽니다. Codex에서 호출명 뒤에 원하는 작업을 적으세요. 원칙 24개를 포함한 총 61개 중 `setup-pstack`과 `deslop`만 암시적 선택을 허용합니다.

## Getting started / 시작과 설정

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:poteto-help`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/poteto-help/SKILL.md) | Choose a skill or playbook for a task and learn how to call it. | 하려는 일에 알맞은 스킬이나 플레이북을 찾고 호출법을 확인합니다. |
| [`$pstack:setup-pstack`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/setup-pstack/SKILL.md) | Check available models and propose a reasoning budget for each role. Saving project rules needs approval. | 사용 가능한 모델과 역할별 추론 강도를 제안합니다. 승인을 받아야 프로젝트 규칙을 저장합니다. |
| [`$pstack:poteto-mode`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/poteto-mode/SKILL.md) | Take a task from a plan through implementation and verification using pstack’s playbooks. | 플레이북에 따라 계획을 세우고 구현한 뒤 완료 조건을 검증합니다. |
| [`$pstack:in-your-own-words`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/in-your-own-words/SKILL.md) | Restate the goal and the problem it solves before acting. | 작업을 시작하기 전에 요청의 목표와 해결할 문제를 다시 설명합니다. |
| [`$pstack:sharpen`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/sharpen/SKILL.md) | Rewrite a request with better evidence, a testable method and the same scope. | 요청 범위를 유지하면서 필요한 근거와 검증 방법이 드러나도록 질문을 다듬습니다. |

## Understand a codebase / 코드와 배경 파악

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:how`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/how/SKILL.md) | Trace a request through files and functions. Find where a login fails or which module owns a feature. | 파일과 함수를 따라 요청 흐름을 추적합니다. 로그인이 실패하는 지점이나 기능을 담당하는 모듈을 찾을 때 씁니다. |
| [`$pstack:why`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/why/SKILL.md) | Use commits and discussions to explain a design decision. Distinguish evidence from inference. | 커밋과 토론을 근거로 설계 결정을 설명하고 어디까지가 추론인지 밝힙니다. |
| [`$pstack:teach`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/teach/SKILL.md) | Combine a walkthrough with the reasons behind the implementation. | 코드가 작동하는 방식과 그렇게 구현한 이유를 한 흐름으로 설명합니다. |
| [`$pstack:recall`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/recall/SKILL.md) | Reconstruct where work stopped using the current tree and records you chose to share. | 현재 작업 트리와 공유한 기록을 바탕으로 마지막 진행 상황을 정리합니다. |
| [`$pstack:reframe`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/reframe/SKILL.md) | Find precise terms for an idea by comparing how other fields describe the same problem. | 다른 분야의 유사한 사례를 살펴보고 아이디어를 더 정확한 용어로 설명합니다. |

## Plan and delegate / 설계와 위임

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:architect`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/architect/SKILL.md) | Sketch types, interfaces and module boundaries before filling in the code. | 코드를 작성하기 전에 타입과 인터페이스, 모듈 경계를 설계합니다. |
| [`$pstack:figure-it-out`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/figure-it-out/SKILL.md) | Plan a migration or unusual task, test competing explanations and record the decisions. | 마이그레이션처럼 여러 단계가 필요한 작업의 계획을 세우고 가설과 판단 근거를 기록합니다. |
| [`$pstack:swarm`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/swarm/SKILL.md) | Split independent checks among available subagents and collect their results in one report. | 독립적인 검사를 허용된 하위 에이전트에 나눠 맡기고 결과를 모읍니다. |
| [`$pstack:arena`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/arena/SKILL.md) | Compare independent attempts at one task. Report a missing blind review if isolation or provider separation is uncertain. | 같은 과제의 독립적인 후보안을 비교합니다. 문맥 격리나 공급자 분리가 불확실하면 익명 심사가 빠졌다고 밝힙니다. |
| [`$pstack:show-me-your-work`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/show-me-your-work/SKILL.md) | Keep a local decision log with the reason, evidence and outcome for each choice. | 주요 결정과 이유, 근거, 결과를 로컬 기록에 남깁니다. |

## Fix and review / 수정과 리뷰

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:tdd`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/tdd/SKILL.md) | When a bug has a small, practical test, reproduce it before the fix and rerun the test afterward. | 작은 회귀 테스트로 재현할 수 있는 버그라면 수정 전에 실패를 확인하고 수정 후 다시 검사합니다. |
| [`$pstack:blast-radius`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/blast-radius/SKILL.md) | Follow dependencies beyond the diff and test an assumption that could break a caller. | 변경 범위 밖의 의존 관계를 따라가며 호출부가 의존하는 가정이 여전히 맞는지 검사합니다. |
| [`$pstack:interrogate`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/interrogate/SKILL.md) | Challenge a change or design and report only problems demonstrated by a run. | 코드나 설계의 허점을 찾고 실제 실행으로 재현한 문제만 보고합니다. |
| [`$pstack:deslop`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/deslop/SKILL.md) | Review an approved diff for unnecessary code and comments. Recheck the staged patch before an authorized commit. | 허용된 변경에서 불필요한 코드와 주석을 찾습니다. 커밋을 승인하면 스테이징한 최종 변경을 다시 검사합니다. |
| [`$pstack:no-comments`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/no-comments/SKILL.md) | Audit comments and suppression directives. Identify constraints that code or tests could enforce. | 주석과 경고 억제 지시를 검토하고 코드나 테스트로 강제할 수 있는 조건을 찾습니다. |
| [`$pstack:typescript-best-practices`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/typescript-best-practices/SKILL.md) | Check TypeScript and TSX changes against the project’s types and coding conventions. | TypeScript와 TSX 변경을 살펴보고 타입 사용법과 코딩 관례를 점검합니다. |
| [`$pstack:benchmark-checklist`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/benchmark-checklist/SKILL.md) | Check the bottleneck, repeatability and errors behind a performance claim. | 성능 측정값을 해석하기 전에 병목과 오차, 재현성을 확인합니다. |
| [`$pstack:correct`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/correct/SKILL.md) | Turn a recurring mistake into a structural check and prove it catches the old failure. | 반복 실수를 막을 장치를 만들고 과거의 실패를 실제로 잡는지 확인합니다. |

## Verification tools / 검증 도구

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:create-verification-skill`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/create-verification-skill/SKILL.md) | Build a project skill that drives a UI, CLI or service as a user would. | 사용자처럼 화면이나 CLI, 서비스를 조작하며 동작을 확인하는 프로젝트 스킬을 만듭니다. |
| [`$pstack:maintain-verification-skill`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/maintain-verification-skill/SKILL.md) | Exercise the current features and update stale verification steps with evidence. | 현재 기능을 직접 사용해 보고 낡은 검증 절차를 근거에 맞게 갱신합니다. |
| [`$pstack:create-formal-verification-skill`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/create-formal-verification-skill/SKILL.md) | Create a project skill to check an invariant or concurrency risk with a suitable formal method. | 불변 조건이나 동시성 문제를 정형 기법으로 확인하는 프로젝트 스킬을 만듭니다. |
| [`$pstack:maintain-formal-verification-skill`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/maintain-formal-verification-skill/SKILL.md) | Reconcile a model or proof with changed code and distinguish stale assumptions from defects. | 변경된 코드에 맞춰 모델이나 증명을 다시 검사하고 가정의 변화와 결함을 구분합니다. |
| [`$pstack:statechart`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/statechart/SKILL.md) | Check a TLA+ model with TLC or a Lean 4 proof and visualize the result with Mermaid. | TLC로 TLA+ 모델을 검사하거나 Lean 4 증명을 확인하고 결과를 Mermaid로 그립니다. |

## Writing and handoffs / 문서와 인계

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:technical-writing`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/technical-writing/SKILL.md) | Organize a README, RFC or technical guide around what a reader needs to do. | 독자가 수행할 작업을 중심으로 README와 설계 제안서, 기술 문서를 구성합니다. |
| [`$pstack:unslop`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/unslop/SKILL.md) | Edit prose for specificity and remove formulaic phrasing. | 상투적인 표현을 덜어 내고 글의 의미를 구체적으로 다듬습니다. |
| [`$pstack:bro`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/bro/SKILL.md) | Explain the last message in everyday language. | 직전 메시지를 쉬운 말로 풀어 설명합니다. |
| [`$pstack:ketchup`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/ketchup/SKILL.md) | Summarize changes since the last update and list decisions that still need an answer. | 마지막 보고 이후의 변화와 아직 결정이 필요한 사항을 정리합니다. |
| [`$pstack:ketchup-video`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/ketchup-video/SKILL.md) | Prepare a short, captioned slide recap and list open decisions in text. | 자막이 있는 짧은 슬라이드 영상으로 진행 상황을 정리하고 남은 결정을 글로 적습니다. |
| [`$pstack:no-prose`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/no-prose/SKILL.md) | Audit agent instructions and move enforceable rules into types, tests or tooling. | 에이전트 지침을 검토해 강제할 수 있는 규칙을 타입이나 테스트, 도구로 옮깁니다. |

## Custom workflows / 작업 방식 맞춤 설정

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:automate-me`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/automate-me/SKILL.md) | Draft or revise a personal mode skill from working preferences you share. | 공유한 작업 방식을 바탕으로 개인용 모드 스킬을 작성하거나 갱신합니다. |
| [`$pstack:reflect`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/reflect/SKILL.md) | Use lessons from the current conversation to propose specific changes to existing skills. | 현재 대화에서 얻은 교훈을 기존 스킬에 반영할 구체적인 변경으로 정리합니다. |
| [`$pstack:make-bot-ui`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/make-bot-ui/SKILL.md) | Build a web interface for an approved bot webhook or a local simulation. | 승인된 봇 웹훅이나 로컬 모의 서버에 연결하는 웹 화면을 만듭니다. |

## Design principles / 설계 원칙

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:principle-foundational-thinking`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-foundational-thinking/SKILL.md) | Decide which data structures and shared resources the design needs first. | 설계에 필요한 자료 구조와 작업 간에 공유하는 자원을 먼저 결정합니다. |
| [`$pstack:principle-model-the-domain`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-model-the-domain/SKILL.md) | Express the states of a domain in data instead of repeating assumptions across branches. | 여러 분기에서 되풀이하는 가정을 찾아 도메인의 상태를 데이터로 표현합니다. |
| [`$pstack:principle-boundary-discipline`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-boundary-discipline/SKILL.md) | Validate external input at the boundary and keep business rules independent of adapters. | 입력 경계에서 외부 데이터를 검증하고 비즈니스 규칙과 연결 코드를 분리합니다. |
| [`$pstack:principle-type-system-discipline`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-type-system-discipline/SKILL.md) | Use precise types to rule out invalid combinations of values. | 잘못된 값의 조합을 표현할 수 없도록 타입을 설계합니다. |
| [`$pstack:principle-experience-first`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-experience-first/SKILL.md) | Decide which parts of a feature matter most to the person using it. | 기능 범위를 결정할 때 사용자가 얻는 가치를 먼저 살핍니다. |
| [`$pstack:principle-exhaust-the-design-space`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-exhaust-the-design-space/SKILL.md) | Compare small prototypes when a design choice has no clear precedent. | 선례가 없는 설계 문제에서 작은 시제품 여러 개를 만들어 비교합니다. |
| [`$pstack:principle-redesign-from-first-principles`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-redesign-from-first-principles/SKILL.md) | Revisit the original requirements when a new feature strains an existing design. | 새 기능을 넣기 어려울 때 처음 요구 사항부터 다시 짚고 구조를 검토합니다. |
| [`$pstack:principle-minimize-reader-load`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-minimize-reader-load/SKILL.md) | Reduce layers and hidden state a reader must track to understand a change. | 변경을 이해하기 위해 따라가야 하는 계층과 숨은 상태를 줄입니다. |

## Change principles / 변경 관리 원칙

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:principle-laziness-protocol`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-laziness-protocol/SKILL.md) | Look for the smallest change that solves the problem and removes unnecessary work. | 불필요한 작업을 덜어 내면서 문제를 푸는 가장 작은 변경을 찾습니다. |
| [`$pstack:principle-subtract-before-you-add`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-subtract-before-you-add/SKILL.md) | Remove dead paths and duplicate checks before extending the code. | 새 기능을 넣기 전에 쓰지 않는 경로와 중복 검사를 정리합니다. |
| [`$pstack:principle-migrate-callers-then-delete-legacy-apis`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-migrate-callers-then-delete-legacy-apis/SKILL.md) | Move internal callers to the new API before retiring the old one in the same change. | 같은 변경 안에서 내부 호출부를 새 API로 옮긴 뒤 기존 API를 제거합니다. |
| [`$pstack:principle-build-the-lever`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-build-the-lever/SKILL.md) | Create a reusable tool to perform a change or verify its outcome. | 변경을 실행하거나 결과를 검증하는 도구를 만들어 다시 쓸 수 있게 합니다. |
| [`$pstack:principle-encode-lessons-in-structure`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-encode-lessons-in-structure/SKILL.md) | Turn repeated guidance into a lint rule, test or runtime check. | 반복해서 전달하는 지침을 린트 규칙이나 테스트, 실행 중 검사로 옮깁니다. |
| [`$pstack:principle-make-operations-idempotent`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-make-operations-idempotent/SKILL.md) | Design retries to reach the same final state after an interruption. | 도중에 멈췄다가 재시도해도 같은 상태에 도달하도록 작업을 설계합니다. |
| [`$pstack:principle-separate-before-serializing-shared-state`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-separate-before-serializing-shared-state/SKILL.md) | Separate concurrent writers where possible, then serialize the writes that still share state. | 동시에 쓰는 작업을 먼저 분리하고 꼭 공유해야 하는 상태만 순서대로 갱신합니다. |
| [`$pstack:principle-sequence-verifiable-units`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-sequence-verifiable-units/SKILL.md) | Divide a migration into steps that can each be tested on their own. | 마이그레이션을 단계마다 따로 검증할 수 있는 단위로 나눕니다. |

## Execution and evidence / 실행과 검증 원칙

| Skill / 호출명 | Task | 용도 |
|---|---|---|
| [`$pstack:principle-attack-the-premise`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-attack-the-premise/SKILL.md) | Test the assumption that several unsuccessful fixes have in common. | 여러 수정 시도가 잇달아 실패했을 때 공통으로 깔린 가정을 시험합니다. |
| [`$pstack:principle-fix-root-causes`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-fix-root-causes/SKILL.md) | Trace symptoms to the first incorrect state and fix the source of the problem. | 증상에서 출발해 처음으로 상태가 잘못된 지점을 찾아 고칩니다. |
| [`$pstack:principle-test-behavior-not-implementation`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-test-behavior-not-implementation/SKILL.md) | Assert what a user observes so tests survive internal refactors. | 내부 구조가 바뀌어도 유효하도록 사용자가 관찰하는 동작을 검사합니다. |
| [`$pstack:principle-prove-it-works`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-prove-it-works/SKILL.md) | Check the actual output or feature before reporting completion. | 완료를 알리기 전에 실제 결과물이나 기능을 확인합니다. |
| [`$pstack:principle-explain-the-number`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-explain-the-number/SKILL.md) | Identify what a metric measures and what limits the result before trusting it. | 수치를 해석하기 전에 무엇을 측정했고 어떤 요인이 결과를 제한했는지 확인합니다. |
| [`$pstack:principle-guard-the-context-window`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-guard-the-context-window/SKILL.md) | Summarize long outputs and keep only the evidence needed for the next decision in context. | 긴 출력을 요약하고 다음 판단에 필요한 근거만 대화 문맥에 남깁니다. |
| [`$pstack:principle-never-block-on-the-human`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-never-block-on-the-human/SKILL.md) | Proceed with reversible decisions within the approved scope and flag choices that need permission. | 승인 범위 안에서 되돌릴 수 있는 일은 진행하고 추가 허가가 필요한 결정을 구분합니다. |
| [`$pstack:principle-outcome-oriented-execution`](https://raw.githubusercontent.com/Bon99yun/pstack-codex/main/codex/pstack/skills/principle-outcome-oriented-execution/SKILL.md) | Plan a rewrite around its target design and explicit phase boundaries. | 최종 설계와 단계별 완료 조건을 기준으로 재작성 계획을 세웁니다. |

[Permissions / 권한](https://github.com/Bon99yun/pstack-codex/blob/main/codex/pstack/CODEX.md) · [Arena limits / 심사 제약](https://github.com/Bon99yun/pstack-codex/blob/main/codex/docs/arena.md) · [Sources and licenses / 출처와 라이선스](https://bon99yun.github.io/pstack-codex/#sources)
