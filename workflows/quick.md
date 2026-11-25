# Playbook: quick

## When it applies
- A trivial change: a text or label, a config value, one obvious line; the diff fits in one sentence.
- At most 2 files; no schema, API, contract, migration, security or `protected_paths` change; production is not broken.
- Not for a question: a question is answered by team-leader directly, with no intake and no agent.

## Default size
S (always); always the direct lane.

## Chain
0. `/team:intake` → team-leader → `intake.md` (`Playbook: quick`).
1. `/team:direct` → team-leader, in this session, no agent: a one-line `tasks.md`, the item's worktree, a failing test first when behavior changes, `cmd.test_one` and the tests of the touched module, one commit on `team/<ID>`, T1 ticked. No reviewer, no `acceptance.md`.
2. The human merges it, or says so (skill `direct`, step 11), or asks for `/team:pr`.

## Gates
None (G5 only if it is released to prod).

## Stop points
- The change is bigger than the limits above (more files, a contract, a migration) → re-run intake as `bug-fix` or `new-feature`; it stays in the direct lane and gets its reviewer.

## Done criteria
- T1 ticked; the commit is on `team/<ID>`; the test output is pasted in the report.

## Common mistakes
- Calling any role for a one-line change.
- Using quick for a change that touches a contract or data, to skip review.
- Opening intake for a question.

## Related playbooks
`bug-fix`, `docs-only`, `new-feature`.
