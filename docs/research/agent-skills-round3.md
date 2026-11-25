# agent-skills, round 3 (2026-11-22)

Source: `addyosmani/agent-skills` 0.6.17 (`8c99fa3`), 59 commits after the `301b02b` studied in rounds 1–2. Method: four readers, one cluster each (build loop; define and plan; ship and quality; kit engineering), comparing every source file with its kit counterpart. The findings below were re-checked against the kit files unless marked *not re-checked*. Status: the owner chose the direct lane plus the fixes; done in v0.7.0 (ADJ-44, ADJ-45, SPEC-OVERRIDES entry 13).

## What the field data says
`erp_ai`, session logs and git history. Production lines = growth of non-test code on `develop`. A rough measure: the first row is new features, the second smaller changes on existing code, and `develop` lags the branches.

| Period | Way of working | Agent calls | Turns | Production lines | Calls per 100 lines | Turns per 100 lines | Doc lines added |
|---|---|---|---|---|---|---|---|
| 12–15/11 | kit 0.6.x, full chain | 1,250 | 26,051 | 10,930 | 11.4 | 238 | 220,700 |
| 17/11 | no kit, main session + one-off agents | 40 | 2,614 | 3,093 | 1.3 | 85 | 1,600 |

- 16/11: the owner told the session to do the work without the team (11:11, 11:33) and removed the plugin (16:47; `erp_ai` commit `37a02dd`). Kit 0.6.9 was installed the same morning, so the 0.6.7–0.6.9 fixes have almost no field evidence.
- Same day, two shapes without the kit: one session implemented CHG-011, 014, 015, 018 and BUG-009 itself with one review agent per item (about 845 turns in total); CHG-010, split into 7 tasks with one agent per task and per review, took 20 agent calls from 00:21 to 06:12.
- Of the subagent turns on 11–15/11: dev 44%, reviewer 19%, tech-lead 13%.

## Findings

### 1. Orchestration depth
`references/orchestration-patterns.md:284-339` names four anti-patterns: a router persona, a persona that calls a persona, a sequential orchestrator that paraphrases, deep persona trees; depth at most 1, the merge happens in the main agent. `commands/build.md` ("auto") keeps plan + build in one session with one approval. The kit at size S is team-leader → tech-lead → dev + reviewer; at size M it adds analyst, qa and writer. It has no path where the session that heard the request also builds it.

### 2. Acceptance must prove the running product
| # | Gap | Change |
|---|---|---|
| 2.1 | `verify` step 11 asks for "a running instance of the pinned commit" with no proof. `erp_ai` CHG-005 is `accepted` while its own file says web and workers still run the old code. Source: `code-review-and-quality/SKILL.md:209`. | Prove code path and sha, and that web, worker and scheduler started after the commit; else `NEEDS_ANSWER` with the restart command. |
| 2.2 | The walk-through is step 11 of 16. Source: `constraint-driven-development/SKILL.md:225-231`. | Walk first; a broken walk is `rework` at once. |
| 2.3 | "Exit code 0" is evidence (`verify/references/evidence.md:6`), but `bench run-tests` exits 0 on FAILED (qa memory, 2026-11-12). Source: `:170,189`, `ef3d549`. | The dev's red run is the control; red with exit 0 → the summary line decides. |
| 2.4 | No console or network check in a browser walk. Source: `browser-testing-with-devtools/SKILL.md:144-164`. | Error, 4xx/5xx or a missing request = fail; check the record or job for background effects. |
| 2.5 | `release` step 6 prints every criterion as UAT. | Print the ≤ 3 Try-it steps. |

### 3. Right code, less rework
| # | Gap | Change |
|---|---|---|
| 3.1 | The reviewer reads the main tree (no worktree) and the range end moves after dispatch (`build` step 9). Source: `code-review-and-quality:209`. | Pin `TIP` at dispatch; read with `git show TIP:path`. |
| 3.2 | `bug-fix` has no diagnosis step and guesses touchpoints at intake. Source: `debugging-and-error-recovery:40-136`. | Red test → `Cause: file:line — why` → touchpoints follow the cause. |
| 3.3 | Nothing says where a test enters. Source: `test-driven-development:234-248`. | Enter through what the criterion names; real objects; double only what is outside the project. |
| 3.4 | `suspected` findings can force a rework; a wrong finding has no exit before the cap. Source: `code-review-and-quality:181`, `doubt-driven-development:170`. | Rule out against callers and guards, or "not verifiable"; the dev may answer "not a defect" with evidence, the reviewer decides. |
| 3.5 | A size-M change request still goes analyze `--amend` → architect → design (`team.py:277-302`; ADJ-43 covers only new-feature). Amendments never delete text. Source: `spec-driven-development:238-265`. | Delta spec (now → new → must not change); design only at size L; amend in place. |
| 3.6 | Only independent parts of a request are split. Source: `spec-driven-development:34-65`. | Split whatever can be accepted separately, dependencies first. |
| 3.7 | The dev looks for a pattern to copy. Source: `context-engineering:90-96`. | `Pattern: <file:lines>` in the task line. |
| 3.8 | "Seen but not touched" notes are dropped. | Append to `debt.md` at the end of build. |

### 4. Kit plumbing
| # | Gap | Change |
|---|---|---|
| 4.1 | 8 frontmatter descriptions are invalid YAML (unquoted `: `): agents designer, maintainer; skills audit-kit, clean, feedback, handbook, session, using-team. `npx skills add --list` finds 20 of 26 skills. Source: `scripts/lib/skill-lint.js:214`. | Reword; add the rule to `validate.sh`. |
| 4.2 | Every subagent carries a 30,000-character skill listing because its role has the `Skill` tool. Runs that used it: reviewer 1 of 542, qa 0 of 27, writer 0 of 9, researcher 1 of 16, analyst 1 of 36. Estimated saving about 10% of cache reads (*not re-checked*). | Drop `Skill` from those roles, after one run proves `skills:` preload still works. |
| 4.3 | `run-eval.sh` scores failed runs; 5 of 25 scenarios pass when nothing happens (*not re-checked*). No eval since 0.4.0. Source: `scripts/lib/execution-status.js`. | `INVALID` on a non-success run; checks `max_agents`, `max_cost`. |
| 4.4 | superpowers and team both route the same session (*not re-checked*). | One SessionStart warning; onboard offers to disable the other. |
| 4.5 | `design`, `designer` and `plan` descriptions fire on any approved spec, against SPEC-OVERRIDES 12. | Reword three lines. |
| 4.6 | Four LLM steps repeat the same diff greps. Source: `constraint-driven-development/references/floor-guard.md`. | One diff-guard script (python stdlib): facts only, never blocks. |

### 5. Contradictions found on the way
- `workflows/hotfix.md` cannot run: prod branch against `base_branch` in build and pr; `/team:verify` at size S, which verify refuses.
- `templates/project/claude/rules/tests.md.tmpl:10,14` and `skills/plan` step 8 still carry pre-ADJ-42 rules; `agents/tech-lead.md:39` reruns tests and rebases always, `pr` only when needed.
- `templates/artifacts/plan.md` has no `## Shared constraints` heading; `plan` step 3 and `handoffs.md:23` point to it.
- `agents/qa.md:51` and the verify example list a missing CHANGELOG under `rework`; the rules above them forbid it. `acceptance.md` puts `Verdict:` first, verify says last.
- `verify` and `qa` discover commands without `cmd.run`, which Try it needs.
- `validate.sh` JSON scan also reads the gitignored `agent-skills/`.

## Rejected
CONSTRAINTS.md with an interview, coverage or mutation thresholds, a doubt cycle per decision, three-persona `/ship` fan-out, accessibility and web-performance roles, TF-IDF trigger evals, `sdd-cache` and `simplify-ignore` hooks, question rounds until 95% confidence: each adds calls, files, tests or dependencies against SPEC-OVERRIDES 5, 8–12.
