Feature: <ID>
Stage: verify
Author-agent: qa
Date: <YYYY-MM-DD>
Approved-by:
<!-- Gate: the approver fills in the line above as `Approved-by: <name> <YYYY-MM-DD>`. Leave it empty when there is no gate. -->

# Acceptance <ID>

Verdict: <accepted | rework | design-defect>
Commit: <git rev-parse HEAD of team/<ID>>

## Criteria
| criterion | command | output excerpt | verdict |
|---|---|---|---|
| AC-1 | `<command>` | `<real output>` | pass / fail |

## Try it
<!-- Done first, on a running instance, the way the requester will do it (skills/verify/references/try-it.md). A broken walk is rework. -->
- Instance: <site / URL / command>, commit <sha>, proof of what runs: <code path, processes started at …>, feature switched on: <yes / how>
- Walk-through: <what was done → what happened (output, record created, screenshot path)>
- For you (≤ 3 steps): 1. <…> 2. <…> 3. <…>

## Common checks
- `cmd.test`: <summary line>
- `cmd.lint`: <output>
- `cmd.typecheck`: <output>
- Diff guard: <output | nothing found>
- Migration up/down: <output | not applicable>

## Review
<!-- Direct lane only: /team:direct keeps no review-NN.md. Delete the section otherwise. -->
- Range: <sha>..<sha>; verdict: <approve | request-changes>
- <finding> → <fix commit | not a defect: evidence | deferred>

## Acceptance checklist (6)
<!-- Team lane (qa). Direct lane: delete this section and DoD. -->
<1–6: pass / fail (STD code)>

## DoD
- Build part (tests, code, docs changed within tasks): <done | missing: …>
- As-Built, CHANGELOG, user docs: <owner writer, after G4>
