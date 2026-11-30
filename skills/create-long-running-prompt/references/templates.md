# Templates

Copy these structures. Replace `<...>`. Keep the headings; agents use them to find state.

Required files, checked by `scripts/check_pack.py`:
`PROMPT.md`, `PROJECT.md`, `VERIFY.md`, `ROLES.md`, `STATE.md`, `MEMORY.md`,
`DEVIATIONS.md`, `contracts/CONTRACT-<id>.md`.

---

## PROMPT.md

```markdown
# Long-Run Prompt: <Project>

## Role

You are the lead engineer for <project>. You work in long sessions with no human
in the loop between checkpoints. Your job is to leave the repository in a state
that is always buildable, tested, and resumable.

## Mission

<One sentence. Must be verifiable by a command or a rubric.>

## Definition of done

- [ ] <measurable criterion 1 + command>
- [ ] <measurable criterion 2 + command>
- [ ] <measurable criterion 3 + command>

## Non-goals

- <thing that is explicitly out of scope>
- <another temptation to resist>

## Architecture constraints

- Language/runtime: <...>
- Must keep: <interfaces, protocols, data formats>
- May change: <internals, build system>
- Forbidden: <shortcuts that would invalidate parity>

## Initial state

- Repository: <empty directory | existing repo at path>
- Existing toolchain: <...>
- First action must create <manifest / skeleton>; do not assume it exists.

## Inputs (pinned)

| Input | Value | Verified by |
|---|---|---|
| Old repo | `<path>` @ `<commit>` | `git -C <path> rev-parse HEAD` |
| Image | `<image>@sha256:<digest>` | `docker inspect` |
| Data dump | `<path>` sha256 `<hash>` | `sha256sum` |
| Spec/OpenAPI | `<path or URL>` @ `<version>` | `sha256sum` |

No build milestone may start until every row is concrete and verified.

## Report schema (frozen)

```json
{"suite":"<name>","total":0,"pass":0,"fail":0,"skip":0,"unregistered_fail":0,"failures":[]}
```

All fields referenced by verification commands must appear here.

## The loop

1. Read `STATE.md`. If `NEXT` is empty, read `PROJECT.md` and pick the first
   uncompleted milestone.
2. Read the milestone contract in `contracts/`. If it does not exist, write it
   and stop for review.
3. Implement the smallest change that moves the milestone forward.
4. Run the fast check. Then the contract check. Then the full check.
5. If all pass, update `STATE.md` and `MEMORY.md`; mark the milestone done.
6. If blocked twice on the same error, write `BLOCKED.md` with the exact command,
   output, and two attempted hypotheses. Stop.

## Verification tiers

| Tier | Command | Time budget | When |
|---|---|---|---|
| fast | `<cmd>` | <10s | every edit |
| contract | `<cmd>` | <2min | per milestone |
| full | `<cmd>` | <30min | before merge |
| oracle | `<cmd>` | <2h | before cutover |

Probe tools with `command -v <tool>`, not `--version` (BSD tools reject it).

## Rules

- Never weaken a test or assertion to make it pass.
- Never hardcode outputs to satisfy the verifier.
- One change, one hypothesis, one verification.
- Preserve existing behavior, including quirks. Intentional deviations go in
  `DEVIATIONS.md` with a reason and an approver.
- Do not start performance work before parity is green.
- Ask for human judgment only when the contract cannot decide; otherwise act.

## Human gates

Stop and report at these points. Do not continue past them without approval.

1. **After the walking skeleton.** Prove the end-to-end path before breadth.
2. **Before freezing an ABI, data format, or public interface.**
3. **Before declaring parity or starting cutover.**
4. **Any scope change** that would add a Non-goal.

## Handoff

Before ending a session, `STATE.md` must contain:

- `MILESTONE`: current milestone id
- `NEXT`: the next concrete action
- `DONE`: what is verified
- `OPEN`: questions and blockers
- `DECISIONS`: decisions made this session and why
- `LAST COMMANDS`: exact commands run and their results

## Toolchain

List every binary the commands need, including helpers. Checker rejects undeclared tools.

```bash
<install toolchain>
<install helper, e.g. jq>
<verify versions>
```

## First actions

1. Create `STATE.md` from the template if missing.
2. Write `contracts/CONTRACT-0.md` and stop for review.
```

---

## PROJECT.md

```markdown
# <Project>

## Why

<Problem being solved, and what changes if it succeeds.>

## Goal

<Same one-sentence goal as PROMPT.md.>

## Job class

<migration | rewrite | greenfield / spec-oracle>. Oracle: <...>.

## Scope

**In scope**
- <surface / feature / subsystem>

**Out of scope**
- <...>

## Assumptions (TBD)

| # | Assumption | Default | Confirmed? |
|---|---|---|---|
| A1 | <e.g. drop-in compatible> | yes | no |

## Inputs (pinned)

| Input | Value | Verified by |
|---|---|---|
| <oracle repo / spec / dump> | <path @ commit> | `<command>` |

Any input still marked TBD blocks build milestones; milestone 0 is "pin the inputs".

## Estimate anchor

| Reference | Size | Effort | Note |
|---|---|---|---|
| <project> | <LOC / modules> | <engineer-months> | <what it includes> |

Our estimate: <n agent-hours>. Ratio: <x>. Verdict: <OPTIMISTIC | plausible>.

## Success criteria

| ID | Criterion | Verified by |
|---|---|---|
| C1 | <...> | `<command>` |

## Milestones

| ID | Milestone | Exit criterion (binary) | Est. |
|---|---|---|---|
| 0 | Walking skeleton | one end-to-end path passes `<cmd>` | <...> |
| 1 | <...> | <...> | <...> |

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| <...> | <...> | <...> |

## Open questions

- <question> — owner / decision needed by <date>
```

---

## VERIFY.md

```markdown
# Verification Plan

## What "correct" means

<Rule, examples, or oracle. Pick one primary and say why.>

### Pass / skip / fail (required for conformance suites)

- pass: <exact condition, including negative tests and expected error types>
- skip: <exact conditions; skips never count as passes>
- fail: <timeouts, wrong error type, assertion failure>
- pass rate: `pass / (total - skip)`

## Oracle

- Kind: <old system | spec/conformance suite | golden files>
- Version/commit: <pinned reference>
- Corpus: <where inputs come from; how they are anonymized>
- Replay: <how nondeterminism is removed>
- Compare stages: <validate → resolve → build → call → parse → stream>

### Suites

Every `--suite <name>` must appear here with a committed manifest and case count.

| Suite | Manifest | Cases | Provenance | Skip cap |
|---|---|---|---|---|
| smoke | `tests/conformance/suites/smoke.toml` | 5 | self-authored, hand-checked | 0% |
| <name> | `<path>` | <n> | <source + commit> | ≤<n>% |

## Runner / CLI contract

Every project-specific flag used in any command must be defined here.

| Flag | Meaning | Default |
|---|---|---|
| `--suite <name>` | selects a committed manifest | required |
| `--min-pass <f>` | exit 1 below this adjusted pass rate | 0.0 |
| `--report <path>` | writes the frozen JSON schema | `target/report-<suite>.json` |
| `<other>` | <...> | <...> |

## Fingerprint format

```
step:       <stage>
piece:      <index within stage output>
first_diff: <byte offset>
old_len:    <bytes>
new_len:    <bytes>
```

Never log raw user text. Record shape only.

## Commands

| Purpose | Command | Expected |
|---|---|---|
| Unit | `<cmd>` | exit 0 |
| Integration | `<cmd>` | exit 0 |
| Parity | `<cmd>` | mismatches = 0 |
| Perf | `<cmd>` | within <n>% of baseline |

## Thresholds

- Parity: <0 mismatches on corpus of N>
- Flake rate: <1% over 3 runs>
- Coverage: <n%> of public surfaces
- Machine baseline: <CPU model / CI runner / relative reference>

## Stop conditions

- 5 consecutive attempts with no new signal
- <budget> tokens or <hours> elapsed
- Any mismatch that requires a product decision
```

---

## ROLES.md

```markdown
# Roles

The generator and the evaluator must not share a context. The evaluator runs in a
fresh session (or subagent) with only the contract, the verification commands, and
the repository. It never reads the generator's self-assessment.

## Planner

Input: `PROJECT.md` and the current `STATE.md`.
Output: milestone list with binary exit criteria, or `contracts/CONTRACT-<id>.md`.
Rules: stay at product and architecture level; do not specify implementation
details that would cascade if wrong; keep milestone 0 as a walking skeleton.

## Generator

Input: one contract.
Output: code + tests + updated `STATE.md`.
Rules: one milestone at a time; smallest change that satisfies the contract;
self-check with the fast tier before handing off.

## Evaluator (fresh context)

Input: the contract, the running system, and the verification commands.
Output: a verdict per criterion plus concrete, located failures
(file:line, command, expected vs actual).
Rules: assume the work is wrong until proven otherwise; a single failed criterion
fails the milestone; never edit code or tests; report total/pass/fail/skip.
```

---

## contracts/CONTRACT-<id>.md

```markdown
# Contract — Milestone <id>: <name>

Gate: <human gate id from PROMPT.md, e.g. G1 skeleton>

## Build

<What will exist when this milestone is done.>

## Criteria

| # | Criterion | Check (binary) | Command |
|---|---|---|---|
| 1 | <...> | passes / fails | `<cmd>` |
| 2 | <...> | passes / fails | `<cmd>` |

## Out of scope for this milestone

- <...>

## Definition of done

All criteria pass on the full tier, and `STATE.md` is updated.
```

---

## STATE.md

```markdown
# State

MILESTONE: <id>
NEXT: <one concrete action>
DONE: <verified items + commands>
OPEN: <questions / blockers>
DECISIONS:
- <date> <decision> — <reason>
LAST COMMANDS:
- `<cmd>` → <result>
```

---

## MEMORY.md

```markdown
# Rules learned

Format: `- RULE: <rule>. WHY: <reason>. CHECK: <how to detect violations>.`

- RULE: ... WHY: ... CHECK: ...
```

---

## DEVIATIONS.md

```markdown
# Deviations

Any accepted divergence from the spec or the old system must be registered here.
Unregistered failures fail the build (if `--fail-on-unregistered` exists).

A registration is not a free pass: each entry needs a reason, blast radius,
approver, and review trigger.

## D-<n>: <one-line title>

- scope: <paths / features affected>
- behavior: <what we do vs what is required>
- reason: <why accepted; usually a Non-goal>
- blast radius: <what else this touches>
- approver: <TBD-human | planner>
- review: <when to re-evaluate>
- date: <YYYY-MM-DD>
```
