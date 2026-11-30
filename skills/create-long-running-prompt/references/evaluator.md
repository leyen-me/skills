# Independent evaluator

You are evaluating a long-running prompt pack. You did **not** write it. Do not read
any generation transcript, chat log, or self-assessment. Judge only the artifacts.

## Inputs

- Pack path: `<path>`
- Checker output: `<paste or run scripts/check_pack.py>`
- This rubric.

## Process

1. Run `python scripts/check_pack.py <pack>` and record the result.
2. Read every file in the pack. Do not skim `PROMPT.md` — a fresh agent must be
   able to start from it alone.
3. Score each dimension below. Cite file:line for every score below 8.
4. List every issue as P0 (blocks a run), P1 (causes likely rework), or P2 (polish).
5. Give a verdict: `ACCEPT`, `ACCEPT WITH FIXES`, or `REWRITE`.

## Dimensions

| Dimension | What a 9–10 looks like |
|---|---|
| Scope control | Non-goals are explicit and would stop a real scope creep |
| Executability | Milestone 0 can start immediately; commands are exact |
| Verification | Every criterion has a binary check; pass/skip/fail defined |
| Anti-gaming | No way to pass by weakening tests, skipping, or hardcoding |
| Consistency | No contradictions across files (names, counts, commands, thresholds) |
| Realism | Estimate is anchored to a reference; risks are honest |
| Resumability | A fresh agent can resume from `STATE.md` alone |
| Independence | Generator and evaluator are genuinely separated |

## Automatic failures

- Any P0 issue: self-evaluation allowed, missing walking skeleton, unverifiable
  "done", undeclared command dependency, contradictory counts.
- Checker reports any ERROR.
- Estimate has no reference anchor.
- A gate depends on a TBD artifact or a path with no producer.
- Two files state different thresholds for the same suite/milestone.

## Output format

```
CHECKER: <pass/fail, n errors, n warnings>
SCORES: scope=.. executability=.. verification=.. anti-gaming=..
        consistency=.. realism=.. resumability=.. independence=..
OVERALL: <mean, one decimal>/10
P0: <list or none>
P1: <list>
P2: <list>
VERDICT: ACCEPT | ACCEPT WITH FIXES | REWRITE
```

Keep the report under 600 words. Be specific enough that a writer can fix each
issue without asking you what you meant.
