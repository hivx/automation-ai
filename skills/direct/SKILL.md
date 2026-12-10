---
name: direct
description: Use when an item is in the direct lane (size S or M, or a trivial change) and the session that heard the request builds it itself instead of handing it to the team.
argument-hint: "<ID> [--decide]"
allowed-tools: Bash(python3 *) Bash(cat *) Bash(ls *) Bash(git *)
---

# Build it here: one session, one review, one try

## Overview
The main session takes one size S or M item from the request to something the human can try. It reads the request back, builds it in vertical slices (failing test, code, commit), runs the full suite once, gets ONE independent review of the whole branch, walks the main flow on a running instance and reports in three lines. It calls one agent, the reviewer; there is no analyst, tech-lead, dev, qa or writer (ADJ-44). The person who spoke with the human writes the code, so nothing is lost between roles.

The bar does not drop: red before green, a review in a fresh context, evidence pasted, nothing claimed without output. What goes away is the handing over. Artifacts: `intake.md`, `tasks.md`, `acceptance.md` and the journal; no spec, plan, design, review or as-built file.

`$ARGUMENTS`: the `<ID>`; `--decide`. `<kit>` = the content of `.team/plugin_root`. `team.py` = `python3 "<kit>/scripts/team.py"`.

## When to use (and when not)
Use when:
- `team.py next <ID>` prints `/team:direct <ID>` (intake has `Lane: direct`, or the playbook is quick).
- A direct item was stopped or came back as `rework`: the skill resumes from `tasks.md` and `git log`.

Do not use when:
- Size L, a playbook outside new-feature, change-request, bug-fix, hotfix and quick, or the human asked for the team → `/team:analyze` and the team chain.
- The human asked a question → answer it.
- Several direct items are waiting and share no file → step 2 and 3 for each, then `/team:run --all` (one dev per item, at the same time).

## Discover the stack first
1. Read `.team/profile.json`: `cmd.test_one`, `cmd.test`, `cmd.lint`, `cmd.typecheck`, `cmd.run`, `cmd.migrate`, `naming.*`, `structure.allowed_new_file_roots`, `test.shared_state`, `protected_paths`, `ui`, `notes`. A missing command → ask or stop, never guess.
2. Read `.team/config.json`: `base_branch`, `protected_branches`, `output_language`, `limits.max_criteria`, `limits.max_attempts`, `limits.max_rework`.
3. Resume from disk: `tasks.md`, the journal's last lines and `git log --oneline <base>..team/<ID>`. A ticked slice is never redone.
4. From the kit you need only the `intake.md` and `acceptance.md` templates (the folder of `output_language`) and `try-it.md`. Do not read other playbooks, skills, scripts or the STD to look for more rules: this page is the process.

## Inputs and preconditions
- `docs/team/features/<ID>/intake.md` with `Lane: direct` (or playbook quick), and the human's own words.
- `team.py claim <ID> --stage direct --agent team-leader` exits 0. `CONFLICT` → ask the human (`<kit>/handbook/sessions.md`).
- STD-short is loaded once per session; do not read it again.

## Process
1. **Look before you ask.** Find the code the request touches (Grep, then read ranges; Explore calls in one message only when it spans several areas) and explain to yourself how it works today. A bug → reproduce it the way the reporter met it first; not reproducible → ask for the missing data, do not guess.
2. **Read back, out loud.** Fill three sections of `intake.md` from its template (headings and prose in `output_language`):
   - `## Read-back`, ≤ 5 lines in the human's words: you asked / you will see / switched on / not included / team additions (never built unless picked).
   - `## Criteria`: `AC-n | criterion | from | how to check`, at most 5 at S and 12 at M, each quoting the words it serves; a change to existing behavior adds a `must not change` row.
   - `## Approach`, ≤ 10 lines: touchpoints, contract or schema changes with exact names, the way chosen and the one rejected. A bug: `Cause: file:line — why`; the touchpoints follow the cause.
   `team.py docs <ID>` prints no `spec` line (every criterion has From and How to check, no TBD). Saving `intake.md` shows the block to the human (hook `read-back.sh`); still say it in one or two lines of your own before the first test, so a wrong guess is easy to answer.
   Ask (AskUserQuestion, at most 2 questions) only when the answer changes what gets built and a wrong guess is expensive to undo; with `--decide` record the choice instead. Otherwise keep going; the human corrects you while you work.
   **Too big?** More than 6 slices, several modules with new NFRs, or a new ADR → set `Size: L`, `Lane: team`, say why in one line, `/team:analyze <ID>`. Parts that can be accepted separately → `team.py new-id` per part, dependencies first.
3. **Slices.** `tasks.md`: one line per vertical slice, `- [ ] T1 — … — files: … — test: … — depends: —`, at most 6; `[risk]` on authorization, secrets, migration, schema, money, deletion, shared state. quick: one line. Claim them all: `team.py claim <ID> --task T1 --files <files>`; `BUSY` → do another item first, or wait.
4. **Worktree.** `git worktree add .claude/worktrees/<ID> -b team/<ID> <base>` (`<base>` = the intake's `Base:`, else `base_branch`). Product code, tests and docs are edited and committed there. `docs/team/**` is written and committed in the main tree, where `team.py` reads and writes it from wherever you run it. Never switch the main tree's branch. Check once which tree `cmd.test_one` loads (profile `notes`); when it loads the main checkout, follow rule 7 of `<kit>/handbook/sessions.md`.
5. **Each slice, in order:**
   1. A failing test that enters through what the criterion names (endpoint, document event, job, screen handler) with real objects; a double only for what lives outside the project. Red because the behavior is missing, not because of an import; paste it, then lock it: `python3 "<kit>/scripts/diff-guard.py" --lock <ID> <test files>` (STD-TEST-5).
   2. The smallest code that makes it green; `cmd.test_one` again.
   3. `git add <paths>` and one commit `type(scope): description (<ID>)`; tick the slice.
   Nothing outside the touchpoints; a defect seen elsewhere → one line `- <date> (seen in <ID>, not fixed) <file:line> — <what happens>` in `docs/team/debt.md` (wrong behavior: `docs/team/defects.md`).
   **Stuck:** the same error twice → write the hypotheses, change one thing at a time, find where the value first goes wrong. After `limits.max_attempts` → `BLOCKED: <reason>` on the slice line, stop.
   **The human speaks while you work:** a change to this item → edit its criteria in place and go on; a question → answer it; other work → its own intake.
6. **Full check, once.** The base moved → merge it in first. Then `cmd.lint`, `cmd.typecheck` (if present) and `cmd.test` once (`@shared-state` when `test.shared_state`). Green = the summary line: tests run > 0, no failure; some runners exit 0 on red. A red test → fix it in its slice; a test already red on `<base>` is named, not fixed. Journal `tested: <sha> <summary>`. `python3 "<kit>/scripts/diff-guard.py" --range <base>...team/<ID>`: settle every line it prints. quick stops here: go to step 10.
7. **One review.** `TIP=$(git rev-parse team/<ID>)`. One Agent call, `team:reviewer`, ≤ 15 lines: the range `<merge-base>..TIP`, the criteria, each slice's RED and GREEN line, the `cmd.test` summary, the diff-guard output, the `## Approach` section, "grade against the Review checklist (10)". No explanation of why you did it, no "don't flag X". Never review your own diff instead.
8. **Findings.** Fix each blocker and major yourself, test first, one commit per finding; a fix that drops a locked assertion re-locks with `--reason "<finding>"`. A finding you can disprove → record `not a defect: <file:line or green test>`, never just drop it. Minor → fix it when it is one line, else leave it. Production code changed for a blocker, or inside a `[risk]` slice → one more review over `TIP..<new tip>` only. After `limits.max_rework` rounds → stop and show the human the open findings. Any code change → step 6 again before step 9.
9. **Try it.** Follow `<kit>/skills/verify/references/try-it.md` on the tip. Broken → fix it as a slice; do not write `accepted`.
10. **Close.** quick: the ticked line and the `tested:` journal line are enough. Otherwise: CHANGELOG and the docs that describe the changed behavior, in the branch; the CLAUDE.md project block when commands or layout changed or the item taught a trap or convention the next session needs (one line, in the section that covers it); then `acceptance.md` from `<kit>/templates/artifacts/acceptance.md`: criteria with command and output, Try it, common checks, Review (range, verdict, finding → fix), `Verdict: accepted` only when everything passes; its checklist and DoD sections are the team lane's, leave them out. Commit `docs/team/**` once, in the main tree: `docs(team): … (<ID>)`. `team.py release <ID> --files`.
11. **Report** in `output_language`, ≤ 3 lines plus the ≤ 3 try-it steps: what works now, what is left, what you need. Then wait. **Merge only on the human's word:** that word is also the G4 approval, so never ask for an `Approved-by:` line as well. When they ask for it, quote their line in the journal, hold `@main-tree`, `git merge --no-ff team/<ID>` into `base_branch` when it is not protected, rerun `cmd.test` if the base had moved, `team.py release <ID>`; protected → `/team:pr <ID>`. Never push, tag or deploy on your own.

## Outputs
- Commits on `team/<ID>`; `intake.md` (with the three sections), `tasks.md` ticked, `acceptance.md`; journal lines `tested:` and `reviewed:`.
- The report, for example:
  ```
  FEAT-031 works on dev.local: Invoices → Export CSV downloads the month (3/3 criteria).
  Left: nothing. Reviewed once (1 major fixed in 4f2a9c1), 214 tests green.
  Need you: try it — 1. open Invoices 2. pick November 3. Export CSV — then say "merge".
  ```

## Common rationalizations
| Thought | Correct action |
|---|---|
| "I wrote it, I know it is right, skip the review" | One reviewer, fresh context, whole branch. Only quick has none. |
| "Call a reviewer after every slice, to be safe" | One review at the end; slices are not reviewed alone (ADJ-42). |
| "Send it to a dev, my context is precious" | You hold the conversation; a handoff loses it. Only several items at once get devs. |
| "It grew, I will finish it here anyway" | Over 6 slices or a new ADR → `Lane: team`, say so in one line. |
| "Write the spec file too, for the record" | The record is `intake.md`, the commits and `acceptance.md`. |
| "Code first, the test is obvious" | Red first; paste it. |
| "Tests are green, so it works" | Walk the flow on a running instance, on this commit. |
| "The human asked for one small extra, it fits here" | A change to this item: edit its criteria. Other work: its own ID. |
| "They said looks good, merge it" | Merge only when they ask for the merge, quoted in the journal. |

## Red flags
- Code before the Read-back was saved and said, or criteria that quote nothing the human said.
- A slice with no red output; several slices in one commit.
- An edit in the main tree, or `git switch` there.
- More than one agent running for one item; a second full review; the suite run after every slice.
- `accepted` with a walk-through in a separate process while the site still runs the old code.
- A finding neither fixed nor answered with evidence.
- A report longer than three lines plus the try-it steps.

## Verification
- [ ] `intake.md` has Read-back, Criteria (within the cap) and Approach; the read-back was shown in chat.
- [ ] Each slice: red line, green line, one commit `type(scope): … (<ID>)`; `git diff --name-only <base>...team/<ID>` is inside the touchpoints.
- [ ] One `cmd.test` summary on the tip, pasted; `tested: <sha>` names the tip; the diff-guard output is settled.
- [ ] Exactly one reviewer call (two when step 8 asks for it); every blocker and major has a fix commit or evidence in `## Review`.
- [ ] `## Try it` proves what ran; `team.py status <ID>` agrees with the verdict.
- [ ] `team.py docs <ID>` reports 0 problems; no file claims left (`team.py sessions`).

## See also
- `/team:intake` (chooses the lane), `/team:run --all` (several direct items at once), `/team:pr`, `/team:release`.
- `<kit>/skills/verify/references/try-it.md`; `<kit>/handbook/sessions.md`; agent `reviewer`.
- `<kit>/workflows/` new-feature, change-request, bug-fix, hotfix, quick: what each kind of work adds.
