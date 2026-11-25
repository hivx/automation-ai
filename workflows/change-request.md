# Playbook: change-request

## When it applies
- The human wants different behavior from what an accepted item delivers, or from what its approved spec says.
- The item is not accepted yet → no new item: amend it in place (direct lane: its `## Criteria`; team lane: `/team:analyze <ID> --amend`, then `/team:plan <ID> --insert`).

## Default size
M.

## Chain
0. `/team:intake` → team-leader → `intake.md`, pointing to the item it changes.
1. Direct lane (default): `/team:direct` → team-leader. The Criteria name what changes and what must NOT change; everything else stays as the original item says.
2. Team lane: `/team:analyze` → analyst → `spec.md`, a delta spec (current → new, criteria with a `must not change` row, DoD; every other section inherits) → [`/team:architect` only when an ADR, a cross-module contract or an NFR changes] → `/team:plan` (size L: `/team:design` first) → `/team:build` → `/team:verify` → `/team:asbuilt`.
3. `/team:pr`, `/team:release` as in new-feature.

## Gates
Direct lane: G4. Team lane: G1, G3, G4 (+ G2 when architect runs). G5 when going to prod.

## Stop points
- The change contradicts the approved architecture.
- A merged task is invalidated by the change.

## Done criteria
- The changed criteria and the `must not change` row pass in `acceptance.md`; the original spec, when there is one, describes the new behavior after delivery.

## Common mistakes
- Copying the whole original spec into the change.
- Opening a new item for a correction to an item still being built.
- Forgetting to check what must not change.

## Related playbooks
`new-feature`, `refactor`.
