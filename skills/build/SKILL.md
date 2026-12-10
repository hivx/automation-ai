---
name: build
description: Use when team-lane work (size L, a playbook outside the direct lane, or an item with no lane) has an approved plan, or is a one-task fix, and devs must write tests and code, a reviewer must grade them, and the tasks must be merged into the feature branch.
argument-hint: "<ID> [--task T<N>] [--decide]"
context: fork
agent: team:tech-lead
background: false
allowed-tools: Bash(python3 *) Bash(cat *) Bash(git *) Bash(touch .team/active-build-*) Bash(rm .team/active-build-*) Bash(rm -f .team/active-build-*)
---

# The build loop: devs → merge → one checkpoint (test + review) per round → fix

## Overview
Runs a feature's build loop until every task in `tasks.md` is ticked and every merged line is reviewed: devs (own worktrees) write a failing test, then the code; after each round the tech-lead merges every finished task into `team/<ID>` and holds ONE checkpoint: the full `cmd.test` once, then one reviewer call (fresh context, read-only) over everything merged since the last review, sent beside the next round's devs; one dev fixes the blockers/majors. Tests and review are paid per round, never per task (ADJ-42). Runs in the `tech-lead` context (fork), which calls only `team:dev`, `team:reviewer` and Explore.

This is the TEAM lane: an intake with `Lane: direct` is built by the main session with `/team:direct`; `Lane: team`, or an older item with no `Lane:` line, comes here, and **size S here still gets 1 dev + 1 reviewer** (K-34). Nobody says "done" without the output of a real command. `.team/active-build-<ID>` (one per feature) is created at the start and removed on EVERY exit; `stop-check.sh` reads it.

`$ARGUMENTS`: the `<ID>`; `--task T<N>` to run a single task; `--decide`. `<kit>` = the content of `.team/plugin_root`.

## When to use (and when not)
Use when:
- A plan exists and G3 has passed (or does not apply, per `team.py`).
- Size S, bug-fix or hotfix in the team lane with a `spec.md` (or an intake describing the bug) but no `tasks.md` yet → create a one-task `tasks.md`, then run.
- qa returned `rework` → rerun exactly the failing task with `--task T<N>`.

Do not use when:
- `intake.md` says `Lane: direct` → `/team:direct <ID>`.
- A gate before build is still waiting for approval → stop and print the gate.
- The work is a cleanup that does not change behavior → `/team:clean`.
- The work is fixing CI → `/team:ci`.

## Discover the stack first
1. Read `.team/profile.json`: `cmd.test_one`, `cmd.test`, `cmd.lint`, `cmd.typecheck`, `naming.test_file`, `naming.branch`, `structure.allowed_new_file_roots`, `protected_paths`. `cmd.test_one` missing → stop and report (never guess the command).
2. Read `.team/config.json`: `base_branch`, `limits.headcount.dev` / `limits.max_parallel_dev`, `limits.headcount.reviewer`, `limits.max_rework`, `limits.max_attempts`, `limits.max_agents_per_feature`.
3. Resume from disk: if `.team/active-build-<ID>` already exists → read `tasks.md` and `git log --oneline <base_branch>..team/<ID>` BEFORE anything else; ticked tasks are never redone; production code after the last `reviewed:` sha gets its checkpoint first.

## Inputs and preconditions
- `python3 "<kit>/scripts/team.py" status <ID>`: no `WAITING_FOR_APPROVAL` for a gate before build.
- `tasks.md` with lines `- [ ] T<N> — … — files: … — test: … — depends: …`; size S without one → Write a single task from `spec.md` (files = the touchpoints in the spec/intake, for a bug-fix only a first guess; test = a file named per `naming.test_file`).
- `design.md` (or `plan.md` § Design) for the reviewer.
- Branch `team/<ID>` exists (create it from `base_branch` if missing).

## Process
1. **Switch the build on.** `touch .team/active-build-<ID>`; `team.py claim <ID> --stage build --agent tech-lead` (`CONFLICT` → stop, return it). Merges run in the feature worktree (`git worktree add .claude/worktrees/<ID> team/<ID>`, once); the main tree never switches (`<kit>/handbook/sessions.md`). First run of this feature (no `baseline:` line in `tasks.md`): run `cmd.test` on `team/<ID>` and write one line `baseline: <counts> — red: <test names>` under the task list. "Green" from here on means no red test outside that list; never fix or skip a baseline failure inside a task.
2. **Preflight, before calling anyone.** Tabulate every pair of tasks sharing a file or interface; tasks whose test does not match their touchpoints; tasks that require what the Review checklist treats as a defect. A problem you cannot decide under step 6 → `DESIGN_CONFLICT` to the team-leader, no dev called yet.
3. **Pick what can start.** A task is ready when every `depends:` is ticked, it shares no file or interface (the preflight table) with any task in flight (in dev, review or rework), and `team.py claim <ID> --task T<N> --files <its files>` exits 0 (exit 4 `BUSY` → the task waits for a later round). Take ready tasks up to your free dev share. Migrations and shared state go alone. Devs run `cmd.test_one` only; the round's `cmd.test` holds `@shared-state` when `test.shared_state` is true. One journal line per round (`round N: dev T4, T5; checkpoint T1–T3`). Shares: `${CLAUDE_SKILL_DIR}/references/handoffs.md` § Shares.
4. **No bookkeeping.** REVIEWED = the sha of the last `reviewed:` journal line, else the fork point from `base_branch`; TIP = `git rev-parse team/<ID>` when the reviewer is dispatched; a review range is `REVIEWED..TIP`, two shas, never a branch name (it moves) or `HEAD~1`. Never re-Read `tasks.md`, the journal or kit files during the loop (after a compaction: handoffs.md § State after a compaction); `tasks.md` holds only task lines, ticks and `baseline:`.
5. **Dispatch round — ONE message.** Every call that can start now goes into one message: one Agent `team:dev` call per ready task (step 3) and per rework (step 10), each in its own worktree, plus the `team:reviewer` call when due (step 8). Never hold one back. Each call gets a handoff ≤ 10 lines from the templates in `${CLAUDE_SKILL_DIR}/references/handoffs.md` (≤ 2 design headings, never "read design.md"; the task's `Pattern:` line), with the **recurring findings**: blocker/major STD codes flagged by ≥ 2 reviews of this feature, ≤ 3 lines with the fix.
6. **Read each dev's status** (the first line; a stop in one task does not cancel the others; decision point):
   - `DONE`: check a RED for the right reason (missing behavior, not an import/syntax error), then a GREEN: the summary line (N > 0, 0 failures) decides, never the exit code alone; a RED that exited 0 goes into your return message, for `notes` in the profile. A missing RED → back to the dev (one attempt), a missing GREEN comes from the round's `cmd.test`.
   - `DONE_WITH_CONCERNS`: about correctness or scope → resolve it before review; other → note it for the review.
   - `NEEDS_CONTEXT`: add it and call again; never resend the old message.
   - `BLOCKED`: change one thing (context, split, plan is wrong); after `limits.max_attempts` → stop.
   - `DESIGN_CONFLICT`: decide it yourself when it changes no criterion, no contract used outside the feature, no schema, no ADR and no file outside the touchpoints (helper or test names, internal signatures, fixtures): one journal line, then call the dev again. Otherwise collect the round's open conflicts into ONE report to the team-leader, so one designer call answers them all. Playbook bug-fix: the touchpoints follow the proven `Cause: <file:line> — <why>`; a file outside them is fine when no contract, schema or ADR changes and `team.py claim` exits 0.
7. **Review package — in the handoff, not a file.** The range `REVIEWED..TIP` (the reviewer runs git itself; it has no worktree and the main tree holds another branch), each task's criteria, RED and GREEN lines verbatim (≤ 4 lines per task), the diff-guard lines (step 8), the last checkpoint's open findings with any `not a defect` answer. Never copy the diff into `docs/`.
8. **One checkpoint per round: test, then review.** After the round's merges (step 12) run the full `cmd.test` once, and beside it `python3 "<kit>/scripts/diff-guard.py" --range <REVIEWED>..<TIP> --item <ID>` (facts only: exit 1 = lines to judge, 2 = could not run, not clean). Green → a review is due when ≥ 3 merged tasks are unreviewed, a merged `[risk]` task is unreviewed, or nothing is left to dispatch. ONE reviewer call covers the whole range, `[risk]` tasks included, beside the next round's devs: the package, the design headings, "grade against the Review checklist (10)". No dev explanations; never "don't flag X". When it returns: journal line `reviewed: <TIP> (T…) <verdict>`, the TIP you dispatched. Never review a task alone; never test between merges.
9. **Read the verdict** — `approve` / `request-changes` / `design-defect`, with a list of "cannot verify from the diff":
   - `design-defect` → stop and report to the team-leader.
   - "Cannot verify" items → you resolve them; a real gap → a failed review.
10. **Rework** (`request-changes`): ONE dev in a new worktree (K-14) on `team/<ID>-fix-K`, from `team/<ID>`, gets every blocker/major verbatim + the review path, in the next round; the fix merges like a task. Fix report: finding → change → covering test → command + output, or `not a defect: <file:line, or criterion + green test>`, which the reviewer marks `WITHDRAWN` or `NOT ADDRESSED` at the next checkpoint. A tests-only fix: the new test red on the old code, green now, closes its findings. A production fix: the next checkpoint covers it; no separate re-review; new notes → `deferred`.
11. **Break the loop.** Count the rounds; > `limits.max_rework`, or the same defect in two rounds → stop; write a ruling for each open finding (reviewer wrong / real but deferred / blocking) and escalate to the team-leader.
12. **Merge, test once, tick.** Merge every task or fix whose `DONE` evidence checks out, `[risk]` included, serially in task order in the feature worktree, no test in between; then the single `cmd.test` (step 8; journal `tested: <sha> <summary>`). Green → tick the merged tasks (`- [x] T<N>`), one journal line; a `[risk]` task only when a checkpoint leaves no blocker/major on it, so its dependents wait. Red → find the merge that broke it (handoffs.md § Tests in the loop). After each review call, Write `review-NN.md` from `<kit>/templates/artifacts/review.md` (tasks covered, verdict, findings per round, diff command, `deferred`; ≤ 6 KB) — ONE file per review call, rounds appended. Clean up: `team.py release <ID> --task T<N>`; `git worktree remove <dev worktree>` (never `--force`; dirty → keep it, note it), `git branch -d team/<ID>-task-N` (never `-D`). Prose in `output_language` (handbook: Artifact language).
13. **Loop.** Back to step 3 at once. Done when every task is ticked or stopped, no blocker/major is open, and no production code was merged after the last `reviewed:` sha.
14. **All tasks done.** Size S (ADJ-36): acceptance here, no `/team:verify`, no As-Built — Write `acceptance.md` from `<kit>/templates/artifacts/acceptance.md` (criterion → covering test → green; `cmd.test` output; the Try it row: the main flow run once on the running app as the requester would, `/team:verify` § Try it; `Verdict: accepted` only when all pass, else `rework`); a CHANGELOG line if the project keeps one. Append the devs' "Seen but not touched" lines to `docs/team/debt.md` (wrong behavior: `defects.md`). Commit `docs/team/**` once, now or at a stop, never per tick.
15. **Every exit** (done, stopped, error): `rm -f .team/active-build-<ID>`; `team.py release <ID> --files`.

## Outputs
- Commits on `team/<ID>`; `docs/team/features/<ID>/tasks.md` ticked; a `review-NN.md` per review call; `acceptance.md` (size S). No other file in the feature folder (`team.py docs <ID>`).
- One journal line per round, prose in `output_language`.
- Return message to the team-leader, ≤ 10 lines:
  ```
  tech-lead -> team-leader | FEAT-012 | DONE
  Tasks ticked: T1..T4; review-01 T1–T3 (T2 [risk]) request-changes, review-02 T4 + F1 approve. Roles: dev, reviewer (cap M: 6)
  Rounds: 3, one cmd.test each; rework: F1 (2 findings), one round
  cmd.test on team/FEAT-012: "Ran 42 tests … OK"; diff-guard: 0 facts
  Seen but not touched: 2 → debt.md; deferred: review-02 STD-NAME-2
  Files: docs/team/features/FEAT-012/{tasks,review-01..02}
  Next: /team:verify FEAT-012
  ```

## Common rationalizations
| Thought | Correct action |
|---|---|
| "Size S, a one-line fix, no reviewer needed" | Still call `team:reviewer` (K-34); small work goes to the direct lane, chosen at intake. |
| "The dev says the tests are green" | You need the pasted red-then-green output; missing → send it back. |
| "Red because of an import error is still red" | Red must come from missing behavior; back to the dev. |
| "A flaky red test, unrelated, merge anyway" | Reproduce it, record it in `debt.md` (STD-TEST-7); do not merge. |
| "Three lines to fix, I will do it myself" | Send it to the dev. |
| "A local naming question, ask the designer" | Decide it, one journal line; the rest goes up in one report. |
| "One more rework round and it is done" | Over `max_rework`, or the same defect twice: stop and escalate. |
| "The reviewer is nitpicking, drop that finding" | The dev may answer `not a defect` with evidence and the reviewer decides; you rule only at the cap. |
| "Run the task's tests after each merge, to be safe" | The dev ran them; one `cmd.test` after the round's merges covers all, a red one is traced to its merge. |
| "The suite was red before we started" | Only the `baseline:` tests may stay red; any other red blocks the tick. |
| "Dev already got this finding" | Each dev starts fresh: recurring findings go in every handoff. |

## Red flags
- A test is green on its first run, or there is no red output.
- The dev's return message has no command, or "should work".
- The diff touches files outside the touchpoints, or `.team/profile.json`/`config.json`.
- Two running tasks touch the same file, across sessions too; `git switch` in the main tree.
- One Agent call in a message while other tasks were ready, in rework or waiting for review.
- A task reviewed alone, or outside a checkpoint; one designer call per open point.
- A `review-NN.md` says approve without a diff command or a tier-1 verdict; a `reviewed:` sha that is not the dispatched TIP.
- A task ticked without a merge on `team/<ID>`; `.team/active-build-<ID>` left after stopping.
- Size S has only a dev call and no reviewer.
- `review-pkg-*` or `*.diff` files under `docs/team/`; a task started while a `[risk]` task it depends on is unreviewed.
- Merged task branches still listed after their tick; two `cmd.test` runs in one round, or at once with `test.shared_state`; a test run between merges; a dev called only to rerun tests.

## Verification
- [ ] Each task: the red output (name of the failing assertion) and the green output of `cmd.test_one` are pasted.
- [ ] `cmd.test` on `team/<ID>` after the last merge: summary line pasted, N > 0, 0 failures (or red exactly the `baseline:` list); diff-guard output pasted.
- [ ] `git log --oneline <base_branch>..team/<ID>` is pasted; each commit has the form `type(scope): description (<ID>)`.
- [ ] Size S: `acceptance.md` maps every criterion to a green test; no qa or writer was called.
- [ ] `git diff --name-only` of each task is a subset of its touchpoints.
- [ ] Every ticked task is named in a `review-NN.md`; no blocker/major open; `git diff --stat <last reviewed: sha>..team/<ID>` lists no production file.
- [ ] One journal line per round; `tasks.md` has no progress lines.
- [ ] `ls .team/active-build-<ID>` reports no such file; `team.py docs <ID>` reports 0 problems.
- [ ] `git branch --list 'team/<ID>-task-*' --merged team/<ID>` prints nothing; the `baseline:` line is in `tasks.md`.

## See also
- `${CLAUDE_SKILL_DIR}/references/handoffs.md` — handoff templates, status table, tests in the loop.
- Agents `tech-lead`, `dev`, `reviewer`; `<kit>/templates/artifacts/review.md`, `tasks.md`.
- `/team:plan` (before), `/team:verify` (after), `/team:direct` (the direct lane).
- `handbook/STD.md`: Review checklist (10), STD-TEST-1/4/5, STD-DESIGN-1, STD-GIT-3/4.
