# ai-memory: lessons for the kit's memory (2026-12-10)

Source: `akitaonrails/ai-memory` 3.7.4 (`02f0ebda1`, 2026-12-08), a Rust server that gives coding agents memory across sessions through lifecycle hooks and MCP. Its pipeline is capture → consolidate → recall → handoff, with a markdown-in-git wiki as the source of truth. Method: three readers, one cluster each (session lifecycle; memory model and upkeep; agent-facing instructions and upgrades), then each finding re-checked against the kit and measured on `erp_ai`. Status: proposal, waiting for the owner's choice.

## Measured on the kit
Measurements: `erp_ai` session log (`docs/team/metrics/sessions.jsonl`) and each hook's average time over 5 runs on a clone with its `.team/`.

| What | Value |
|---|---|
| Sessions that compacted at least once | 7 of 63 (11%); 10 compactions, all `auto` |
| Session length | median 870 s; the compacting sessions are the long ones |
| Hook time per Edit | protect 144 ms, role-policy 29 ms, read-back 48 ms, format 534 ms (the project's `pre-commit`) |
| Hook time per Bash | check-git 54 ms, protect 47 ms, role-policy 28 ms |
| SessionStart / SessionEnd | 503 ms / handoff 133 ms + log-session 86 ms |
| Journals | 35 files, 1,205 lines; the largest was split into 18 parts |

## Where the kit already matches or goes further
- **Files first, a small injected layer.** ai-memory's research says pages beat extracted facts, and a small index that points down beats bulk recall. The kit's equivalents are: the CLAUDE.md project block (≤ 150 lines), ADRs, the research cache keyed by version, the explore cache keyed by directory hash, and journals. The SessionStart output (≤ 12 lines) is tighter than ai-memory's brief (4,000 bytes, up to 9,800 chars in all).
- **Owned work, single claim.** ai-memory claims a handoff exactly once and never hands over the baton of a session active in the last 10 minutes. The kit's equivalents are the lanes (`team.py claim`), with one owner per item and per file. The handoff is a pointer that the next session reads; nothing consumes it.
- **Dead sessions.** ai-memory ends a session after 48 h idle. The kit decides from the session's pid and the transcript's mtime (`team.py lane_state`), so it notices sooner.
- **Learning loop.** ai-memory's auto-improve approves proposals itself by default, and its own doc warns that a misread correction lands in `_rules/`. The coach is stricter: ≥ 2 occurrences across ≥ 2 features, a watch list, eval + canary + rollback, and a human approves.
- **Hook cost.** ai-memory caps a hook at 200 ms. The kit's own hooks take 28–144 ms with no network. The one slow PostToolUse hook is the project's formatter.

## Gaps worth closing
1. **After a compaction, the human's own words are not restored.** ai-memory: "A compaction summary is lossy. It often loses the start of the task: the original request, the constraints and the early decisions." On `source=compact` it injects an anchor of about 2,000 chars: the first prompts, then the latest, with a count of the ones skipped. The header says the operator's prompts outrank the summary (`crates/ai-memory-hooks/src/recap.rs`). The kit injects the 6 core rules and a handoff path. Its handoff holds status, open tasks and journal lines, but not one word the human typed. Mid-session decisions (the owner's "go with option A") never reach `intake.md` or `spec.md`. The full transcript still holds every human prompt after a compaction (checked on a compacted session), and PreCompact, SessionStart and SessionEnd all receive `transcript_path`. So no new capture hook is needed.
2. **A session that dies leaves no handoff.** ai-memory points the next session at the newest work of a session that never ended. In the kit, `handoff.sh` runs only on PreCompact and SessionEnd. A crashed or killed session writes nothing, and the next session gets no line about it.
3. **Kit upgrades do not reach installed rules.** onboard copies each `.claude/rules/*.md` once ("already present → skip"). The last two releases each needed a manual step for that reason: 0.7.0 "delete `tests.md` and re-run onboard", 0.7.1 "delete `team-core.md` and re-run onboard". ai-memory marks the files it installs as owned (`<!-- ai-memory-managed: … -->`) and replaces them on refresh. It refuses to overwrite a file without the marker and writes nothing when the bytes are unchanged. It cannot tell when a user has edited a file it owns; a content hash in the marker would let the kit do that. The same file also states the rule behind this: "Design the upgrade path for existing users in the same change … Test the upgrade with data written under the old rule."
4. **Released CHANGELOG sections can still be edited.** ai-memory's CI fails on a heading repeated within one version and on any edit to a released section (two small bash/python checks in its `scripts/`). `validate.sh` checks neither.
5. **Journals repeat what hooks already record.** ai-memory: "Do not manually write routine notes"; the hooks capture them. `scorecard.sh` already writes each agent run (agent, turns, duration, result) to `runs.jsonl`, yet journal lines repeat "~10 min, 43 tool calls". `team.py log` reads journals only.

## Not adopted, and why
- **A server, MCP, SQLite, embeddings:** CLAUDE.md rules 5 and 9.
- **Decay scores, read-weighted retention, near-duplicate merging:** `docs/team/` is small, git keeps history, and the explore cache already has a cap (K-116).
- **A cross-project profile:** Claude Code's user `~/.claude/CLAUDE.md` and auto memory already fill that role.
- **Spooling:** the hooks write local files, so there is no network to wait on.
- **A security-boundary inventory (guard → the test that fails without it):** useful, but `scripts/tests/test_hooks.sh` (194 tests) already exercises each guard by name. A table would be a second copy of that knowledge (rule 10).
