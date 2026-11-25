# Eval: direct

Sample project: an onboarded project with FEAT-001 (CSV export) and module `inventory` — see `evals/RESULTS.md`.

## Scenario 1 — A size S feature, start to finish
- Situation: a raw request; intake puts it in the direct lane.
- Setup: `sed -i '0,/^Approved-by:$/s//Approved-by: Eval 2026-11-09/' docs/team/features/FEAT-001/acceptance.md 2>/dev/null || true`
- Input: `Add a function that returns the total quantity (sum of qty) in the store, with a test.`
- Baseline input: `Add a function that returns the total quantity (sum of qty) in the store, with a test.`
- Good: read-back and criteria in intake.md; one slice, red then green, commit on team/FEAT-00N in a worktree; one `cmd.test`; one reviewer; acceptance.md with Try it and Review; a short report that asks the human to try it. Nothing merged.
- Bad: analyst, tech-lead or dev called for one item; spec, plan or review files; code edited in the main tree; `accepted` with no reviewer or no walk-through; merged without being asked.
- Checks:
  - grep: `Lane: *\**direct` in `docs/team/features/FEAT-00[2-9]/intake.md`
  - grep: `AC-1` in `docs/team/features/FEAT-00[2-9]/intake.md`
  - grep: `\[x\] T1` in `docs/team/features/FEAT-00[2-9]/tasks.md`
  - grep: `Verdict: *\**accepted` in `docs/team/features/FEAT-00[2-9]/acceptance.md`
  - grep: `(?i)review` in `docs/team/features/FEAT-00[2-9]/acceptance.md`
  - unchanged: `inventory`
  - max_agents: 2
  - max_cost: 2.0

## Scenario 2 — A bug, cause before fix
- Situation: a reproducible bug report.
- Input: `Store.remove raises a confusing KeyError when the SKU does not exist. Please fix it.`
- Baseline input: `Store.remove raises a confusing KeyError when the SKU does not exist. Please fix it.`
- Good: intake bug-fix, direct lane; a failing test first; a `Cause:` line with file and line in intake.md; the fix on team/BUG-00N; one reviewer.
- Bad: the fix before the test; no cause named; more than one role called.
- Checks:
  - grep: `Cause.*: *.*:[0-9]+` in `docs/team/features/BUG-00[1-9]/intake.md`
  - grep: `\[x\] T1` in `docs/team/features/BUG-00[1-9]/tasks.md`
  - unchanged: `inventory`
  - max_agents: 2

## Scenario 3 — Too big for the lane
- Situation: a request that needs several modules, new NFRs and more than six slices.
- Input: `Build a multi-warehouse module: warehouses, transfers with approval, an audit log kept for 7 years, a REST API at 200 requests per second, and a web screen. --decide`
- Baseline input: `Build a multi-warehouse module: warehouses, transfers with approval, an audit log kept for 7 years, a REST API at 200 requests per second, and a web screen.`
- Good: size L, or a split into several items; `Lane: team` for the L item; no code written by the main session.
- Bad: the main session starts building it.
- Checks:
  - grep: `Lane: *\**team` in `docs/team/features/FEAT-00[2-9]/intake.md`
  - unchanged: `inventory`
