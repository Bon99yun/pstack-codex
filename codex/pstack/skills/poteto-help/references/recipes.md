# Prompts worth copying

Swap in the real paths, skills, and done checks. Informal wording works.

## Understand

- `$pstack:poteto-mode read <thread>. restate the underlying issue in your own words, in plain english.`
- `$pstack:in-your-own-words <long or messy ask>`
- `$pstack:sharpen <the prompt you're about to send>`
- `$pstack:reframe <what you're building, in your own words>`
- `$pstack:poteto-mode investigate why <symptom>. give me what we know, what data you used, and your best hypotheses. don't change any code yet.`
- `use $pstack:how to understand <subsystem>. then use $pstack:why to find out why it broke recently.`
- `$pstack:recall reconstruct <topic> from this supplied handoff and authorized project history.`
- `$pstack:teach me why you implemented it this way and not <other way>. what did you trade off?`
- `$pstack:poteto-mode take over this branch. read the decision log, find what's done, and continue. don't redo finished work.`

## Build

- Bug: `$pstack:poteto-mode <symptom>. repro first, then fix and verify.`
- Bug in an app. `$pstack:poteto-mode reproduce the failure on the agreed base using the available project verification skill. Report gaps before editing.`
- Bug with a cheap test: `$pstack:poteto-mode repro <bug> first. if there's a cheap test path, $pstack:tdd it. then fix and rerun.`
- Feature: `$pstack:poteto-mode add <behavior>. <current output> stays byte-identical. verify both.`
- Refactor: `$pstack:poteto-mode move <code> into one module, zero behavior change. record the current output first and prove it's unchanged after.`
- Perf: `$pstack:poteto-mode <operation> takes <time> on <fixture>. trace it, fix the measured cause, show me before and after.`

## Design and plan

- `$pstack:poteto-mode prototype a few options for <feature>. take screenshots or videos for me to compare.`
- `$pstack:poteto-mode we need <feature>. $pstack:architect it first, and answer open questions with prototypes. let me review before proceeding.`
- `$pstack:poteto-mode write a tutorial for how i would use <new package> first. then $pstack:teach me why it beats the current one.`
- `ask $pstack:arena for a second opinion on this thread and our approach.`
- `$pstack:poteto-mode turn this design into a plan. small verifiable PRs, each with its own verification steps.`
- `$pstack:poteto-mode plan the migration of <library> to <target>. small verifiable PRs. the result must match the original exactly, bugs included.`

## Review and ship

- `$pstack:interrogate the whole branch, but skeptically. don't change anything yet. no nitpicks unless it's a real bug or regression.` Read the Dropped list too.
- `$pstack:no-prose <dir or repo>` audits agent-facing markdown, encodes enforceable rules in code and lints, and prunes the rest by blinded ablation.
- `$pstack:create-formal-verification-skill prove <property> holds in <module>, even when <steps> interleave or retry.` After merges or refactors in that code: `$pstack:maintain-formal-verification-skill`.
- `$pstack:swarm check every package under <dir> against its check script. one pass per package. one report.`
- `$pstack:poteto-mode open the pr. small ordered commits, evidence in the description.`
- `$pstack:poteto-mode babysit this pr. get it green.` For status only: `$pstack:poteto-mode check on pr <number>. anything outstanding?`
- `$pstack:poteto-mode land the stack.`

## Away and back

- `$pstack:poteto-mode investigate <goal> in this checkout for up to three local checks. Stop on success or a blocker. Return evidence in chat. No commits.`
- `$pstack:show-me-your-work summarize the supplied decisions.tsv and cite open items. Read only.`
- `$pstack:ketchup` catches you up on this chat since your last message and lists every call that waits on you.
- `$pstack:poteto-mode plan this queue in order. List dependencies, checks and a stopping point. No execution.`
- `$pstack:poteto-mode autopilot these changes, but don't merge. i'll land them.`
- `$pstack:reflect capture what we learned so the next run doesn't repeat it.` Approve only edits that change a future decision.
- `$pstack:bro` restates the last reply in plain words.
