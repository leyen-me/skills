---
name: create-long-running-prompt
description: Turn a one-line project goal into a complete long-running agent prompt pack — project spec, milestones, sprint contracts, verification plan, memory rules, and planner/generator/evaluator role prompts. Use whenever the user wants to migrate a codebase to another language, rewrite or reimplement a system, port a service, or kick off a multi-hour autonomous coding run, and whenever they ask for a "long-running prompt", "harness", "project spec", or "agent plan". Trigger this even when the user only gives one sentence, such as "rewrite V8 in Rust" or "port our API from Python to Go".
---

# Create Long-Running Prompt

Turn a short project wish into a prompt pack that an agent can actually run for hours without drifting.

The failure mode this prevents: the user writes "rewrite X in Y", the agent starts coding immediately, and six hours later there is a half-working pile with no definition of done. The fix is to make the project **plannable, contract-driven, and verifiable** before the first line of code.

## What to produce

Create a directory `long-run/<project-slug>/` containing:

```
long-run/<project-slug>/
├── PROMPT.md        # master prompt for the long-running session
├── PROJECT.md       # goal, scope, non-goals, assumptions, estimates, milestones
├── VERIFY.md        # how correctness is judged, tiered checks, thresholds
├── ROLES.md         # planner / generator / evaluator prompts
├── STATE.md         # living progress log (todo, decisions, blockers)
├── MEMORY.md        # durable rules learned during the run
├── DEVIATIONS.md    # accepted, intentional divergences
└── contracts/       # one CONTRACT-<milestone>.md per milestone
```

Templates are in `references/templates.md`. Read it before writing. Do not invent a different structure.

## Workflow

### 1. Classify the job

- **migration** — same behavior, new language/runtime (oracle = old system).
- **rewrite** — same product, new architecture (oracle = old behavior + specs).
- **greenfield / spec-oracle** — new system; the spec or a conformance suite is the oracle.

The class determines the verification plan. Decide it explicitly and write it in `PROJECT.md`.

### 2. Ask at most three questions

Only ask what changes the plan's shape:

1. **Scope boundary** — which surfaces are in scope?
2. **Compatibility contract** — what defines parity (spec, test suite, old system)?
3. **Budget / deadline** — agent-hours, tokens, or date.

If unanswered, use the defaults below and record every assumption as TBD.

If a required input is still unknown — the old repo path, commit, image digest, DB dump, or the OpenAPI source — do **not** produce a build milestone that depends on it. Make milestone 0 **"pin the inputs"**:

1. Record the exact path, commit SHA, image digest, dump checksum, or document URL.
2. Write them to `INPUTS.lock`.
3. Verify each with a command (`git rev-parse`, `docker inspect`, `sha256sum`).
4. Stop for a human gate.

Build milestones are blocked until `INPUTS.lock` is verified. A plan that says "path TBD" and still gates on it cannot start, and a checker should reject it.

| Unknown | Default |
|---|---|
| Scope | Smallest end-to-end slice that proves the architecture, then breadth |
| Compatibility | Behavioral parity with the existing system, including quirks |
| Performance | No regression worse than 10% until parity is complete |
| Cutover | Shadow first, then canary, then full |
| Budget | 20 agent-hours per milestone, stop and report at 2× |

### 3. Reality-check scope and effort

If the request is enormous (V8, a database engine), do not produce a fake "do it all" plan. Split it into stages and make stage 1 independently valuable. State plainly what one long run can and cannot deliver.

Then anchor the estimate. Pick a known reference implementation or a comparable project and record its size (LOC, engineer-months) in `PROJECT.md`:

```
Reference: QuickJS — ~50k LOC, single-engineer years, includes JIT-free ES2020 engine
Our estimate: 84 agent-hours for ES5.1 subset
Ratio: ~0.1x the reference effort → flag: optimistic, needs justification
```

If the estimate is more than 5× away from the reference, mark the milestone table **OPTIMISTIC** and either widen scope-time or cut scope. Never present an unanchored number as a plan.

### 4. Write the pack

Follow `references/templates.md` exactly. Required decisions before writing:

- **Definition of done** — every clause measurable by a command.
- **Milestones** — 3–6, each with a binary exit criterion; milestone 0 is a walking skeleton.
- **Verification tiers** — fast / contract / full / oracle, each with a real command.
- **Roles** — planner expands intent; generator builds one milestone; evaluator runs checks **in a separate context**.
- **Pass-rate policy** — define exactly what counts as a pass, a skip, and a fail. For conformance suites, say whether skips count and how the rate is computed.
- **Toolchain** — list every binary the commands need, including helpers like `jq`.
- **Human gates** — at minimum: after the walking skeleton, before any ABI/format freeze, before declaring parity or cutover.
- **Handoff** — the exact keys `STATE.md` must contain.

### 5. Run the checker

```bash
python <skill-dir>/scripts/check_pack.py long-run/<slug>
```

It verifies required files, state keys, criterion/command pairing, crate/package consistency, undeclared command dependencies, report-schema field consistency, suite manifest tables, runner flag definitions, initial-state handling, estimate anchoring, human gates, and evaluator independence. Fix every ERROR. Warnings are judgment calls, but read them.

### 6. Keep one source of truth

Most remaining defects are duplication, not bad prose. Enforce these:

- **Report schema** is defined once, in `PROMPT.md`, and every `jq` field must exist there.
- **Suites** are defined once, in `VERIFY.md`'s suite table, with manifest path, case count, provenance, and skip cap. Every `--suite` must be in that table.
- **Runner flags** are defined once, in `VERIFY.md`'s Runner/CLI contract. Every custom flag must be there.
- **Human gates** are listed once in `PROMPT.md`; each contract names the gate it exits through.
- **Toolchain** is defined once, and probes use `command -v`, not `--version` on BSD tools.
- **Initial state** is stated explicitly: empty repo vs existing repo, and what the first action creates.

If two files state the same number, name, or command, one of them will drift. Reference it instead of restating it.

Additional consistency rules:

- **Thresholds** are stated once per suite/milestone. A later contract may raise a threshold only by referencing the table and saying "raises to X"; it must not silently restate a different number.
- **Bootstrap**: any external artifact (submodule, lock file, corpus, golden set) needs explicit commands that create it and a criterion that verifies it. "It will appear later" is not a plan.
- **Producers**: every path a gate depends on must either be committed with a hash or produced by an earlier criterion. A gate must never depend on a TBD artifact.
- **CLI contract** covers positional arguments and short flags (`-e`, script path), not only `--long` flags.
- **Flake checks** must be able to fail: the command must compare per-run results (jq/diff), not merely repeat a run with `--min-pass 0`.
- **Build targets**: every `make <target>` used by a gate must be created by a named criterion in an earlier contract.

### 7. Independent evaluation

Do not grade the pack you just wrote. Spawn a fresh-context agent and give it only:

- the pack path,
- `references/evaluator.md`,
- the checker output.

It must not see the generation transcript. A pack that fails the evaluator's threshold is not done.

### 8. Emit the launch message

End with a block the user can paste into a new session:

```
Read long-run/<slug>/PROMPT.md and follow it exactly.
Start with milestone 0. Do not write code until STATE.md and
contracts/CONTRACT-0.md exist. Report after the walking skeleton works.
```

## Migration-specific rules

Put these in `PROMPT.md` and `VERIFY.md`:

- **Port behavior, not intentions.** Preserve quirks and bugs; list intentional deviations in `DEVIATIONS.md` with a reason.
- **The old system is the oracle.** Run it once, replay output to the new system, compare stage by stage.
- **Never log user content** if privacy matters; record the shape of a difference and group by fingerprint.
- **Verification beats generation.** If a difference cannot be checked, improve the checker or escalate — do not guess.
- **No performance work before parity.**
- **Cutover is its own milestone** with a tested rollback command.

## Spec-oracle rules (greenfield / conformance)

- Name the oracle and pin its version/commit.
- Define pass, skip, and fail in `VERIFY.md`; include negative tests and expected error types.
- State the pass-rate formula explicitly, e.g. `pass / (total - skip)`.
- Calibrate the runner against a small hand-checked set before trusting any number.

## Guardrails

- **Self-evaluation is unreliable.** The evaluator must run in a fresh context with only the contract and commands. Never let the same context generate and grade.
- **Do not weaken assertions, skip tests, or special-case test names** to pass.
- **The verifier judges "matches", not "good".** Keep a human gate for design decisions.
- **Every command must be declared.** If a command uses `jq`, the toolchain section installs it or the command is rejected.
- **Keep injected memory small.** Load an index, not the whole history.
- **No unanchored estimates.** A milestone plan without a reference point is a wish.

## Quality bar

- [ ] `check_pack.py` reports 0 errors.
- [ ] An independent evaluator scores the pack ≥ 8/10 with no P0 issues.
- [ ] `PROMPT.md` is readable by a fresh agent with no other context.
- [ ] No gate depends on a TBD input; `INPUTS.lock` is verified before build milestones.
- [ ] Every "done" claim maps to a command or a binary rubric.
- [ ] Milestone 0 is a walking skeleton.
- [ ] Non-goals would stop scope creep.
- [ ] `VERIFY.md` has commands, not descriptions of commands.
- [ ] `STATE.md` covers MILESTONE / NEXT / DONE / OPEN / DECISIONS / LAST COMMANDS.
- [ ] At least one stop condition exists (attempts, budget, no new signal).
- [ ] Assumptions are listed and marked TBD.
- [ ] Human gates exist at skeleton, freeze, and cutover/parity.
- [ ] Launch message is ≤10 lines.

## Tone

Write for an engineer joining the project. Explain *why* a rule exists when it prevents a known failure. Prefer pseudocode for loops and tables for criteria. Skip motivational filler.
