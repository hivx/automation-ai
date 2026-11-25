# Playbook: bug-fix

## When it applies
- Behavior differs from the spec or the docs; it is reproducible.
- It is not urgent enough to fix directly on prod.

## Default size
S.

## Chain
0. `/team:intake --type bug` → team-leader → `intake.md`, a new entry in `docs/team/defects.md`.
1. Direct lane (default): `/team:direct` → team-leader. Reproduce it the way the reporter met it → a failing test of that path, red pasted → find where the value first goes wrong (read the path backwards, change one thing at a time) → `Cause: file:line — why` in `## Approach` → fix there → green → one `team:reviewer` → Try it → `acceptance.md`.
2. Team lane: `/team:build` → tech-lead → dev (1 task, the same order) → reviewer; size S: acceptance inside build; size M: `/team:verify` → qa.
3. `/team:pr` → PR (no As-Built at size S and in the direct lane).

## Gates
G4 if enabled; G5 when releasing to prod.

## Stop points
- Not reproducible: before asking for data, split it. Timing (add delays, run it twice at once) · environment (versions, settings, data of the reporter) · state (what ran before it). Then ask for exactly the missing piece.
- The fix needs a contract, schema or ADR change: switch to `change-request`.

## Done criteria
- The reproducing test has red output before and green after; `cmd.test` is green; the cause is named in one line; `defects.md` is updated.

## Common mistakes
- Fixing the file named at intake instead of the file the cause is in: touchpoints follow the cause.
- Fixing first, writing the test afterwards.
- A test that checks the symptom, not the cause.
- Fixing other things "while I'm here".

## Related playbooks
`hotfix`, `change-request`.
