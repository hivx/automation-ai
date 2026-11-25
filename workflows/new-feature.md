# Playbook: new-feature

## When it applies
- New behavior in a running system; not a bug fix, not a change to delivered behavior.

## Default size
From intake (S, M or L).

## Chain
0. `/team:intake` → team-leader → `intake.md` (already run).

**Direct lane (S and M by default, ADJ-44):** `/team:direct` → team-leader, one `team:reviewer`; then `/team:pr` or the human's merge, `/team:release`.

**Team lane (L, or on request):**
1. `/team:analyze` → analyst → `spec.md` (size S: short version, no G1).
2. [`/team:research` → researcher → `research.md`: when the spec still has technical questions; one call per feature, all questions at once.]
3. [`/team:architect` → architect → `arch-impact.md`: size L only.]
4. `/team:design` → designer → `design.md` (size L only; size M: the plan's `## Design` section, ADJ-43).
5. `/team:plan` → tech-lead → `plan.md`, `tasks.md` (skipped at size S).
6. `/team:build` → tech-lead → dev, reviewer (size S: 1 dev, writes `acceptance.md`).
7. `/team:verify` → qa → `acceptance.md` (not at size S).
8. `/team:asbuilt` → writer → `asbuilt.md` (skipped at size S).
9. `/team:pr` → tech-lead → PR.
10. `/team:release` → devops.

## Gates
Direct lane: G4. Team lane: G1, G3, G4 (+ G2 at size L); size S skips G1 and G3. G5 when going to prod.

## Stop points
- An enabled gate is not approved; analyst returns `NEEDS_ANSWER`; reviewer reports design-defect.

## Done criteria
- `acceptance.md` is accepted; CHANGELOG (and, in the team lane above size S, As-Built) exists; the PR is open or the branch merged.

## Common mistakes
- Sizing a schema/API change as S.
- Giving an S or M item to the team to be safe.
- Skipping As-Built in the team lane because "it matches the design".

## Related playbooks
`change-request` (change to an approved spec), `integration`, `bug-fix`.
