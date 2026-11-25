# Playbook: hotfix

## When it applies
- Production is broken and users are affected now.
- The human asks to fix first and do the full work later.

## Default size
S (always the direct lane, unless the human asks for the team).

## Chain
0. `/team:intake --type hotfix` → team-leader → `intake.md` with `Base:` = the branch or tag running in prod (ask when unknown).
1. `/team:direct` → team-leader: branch `team/<ID>` from `Base:`; the smallest fix; a reproducing test if one can be written in a few minutes, else a data-reading command before and after; one `team:reviewer`; the fix walked on the closest running instance (Try it).
2. `/team:pr` → tech-lead → PR with `--base` = the intake's `Base:`.
3. `/team:release` → devops → prod ONLY when `Approved-by-prod:` is present.
4. Open a full `bug-fix` right away (test, root cause, the same fix on `base_branch`) and record it in `defects.md`.

## Gates
G5 is always a human. Other gates follow config.

## Stop points
- `Approved-by-prod:` is not present yet.
- The fix needs more than one small change: stop, tell the human.

## Done criteria
- The prod smoke test is green; the follow-up `bug-fix` has been opened.

## Common mistakes
- Dropping the full bug-fix once prod is healthy again.
- Branching from `base_branch` when prod runs something else.
- Bundling other changes into the hotfix.

## Related playbooks
`bug-fix`, `release`, `ci-fix`.
