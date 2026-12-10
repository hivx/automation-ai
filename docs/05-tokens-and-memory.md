# 05 — Tokens and memory

Source of truth: `SPEC.md` §9 (Memory). This page explains the reasoning.

## Five tiers
| Tier | What it is | Where it lives | Who writes it |
|---|---|---|---|
| 0 Context budget | Lazy loading: path-scoped rules, skills on demand, handbook preloaded; exploration through `Explore`; one feature per session; a warning when `context_warn_pct` is exceeded | — | `/team:session plan` sets the compaction points per stage (level 1: no hook can read the context %); the SessionStart hook restates the rules after compaction |
| 1 Session state | A handoff of ≤ 40 lines, only what differs from the artifacts | `.team/session/<id>.md` (gitignored) | PreCompact, SessionEnd hooks; loaded at SessionStart |
| 2 Feature artifacts | spec, design, plan, review, acceptance... | `docs/team/features/<ID>/` | the roles |
| 3 Project knowledge | Shared, in git: the project block of `CLAUDE.md` (facts an agent needs before editing: commands, layout, terms, conventions, traps) and `docs/team/` (ADRs, versioned research cache, As-Built, glossary, hashed explore cache, journals). Machine-local: Claude Code's auto memory (habits, quirks of this machine), never project facts | `CLAUDE.md`, `docs/team/`, `~/.claude/projects/...` | the roles, following the rule "Where to remember" in `.claude/rules/team-core.md` |
| 4 Agent memory | `memory: project` for reviewer, qa, coach; small, dated | the agent's memory directory | that agent itself |

## The "is it worth keeping?" test
Keep it when: it is reused ≥ 2 times OR it is expensive to recreate. When keeping it:
- Keep the conclusion, not the process.
- Record a date or version so you know when it expires.
- Add to the file and section that already cover the topic and replace a line that became false; create a file only when none covers it.
- Have a cap on size and number of files: `CLAUDE.md` project block 150 lines, artifacts `limits.doc_kb`, explore cache `memory.explore_cache_max_files` (pruned automatically), handoff `memory.handoff_max_lines`.
- Superseded research versions are listed by `team.py docs` (and pointed to by `team.py status`); coach drops its own expired memory entries at each retro.

## Keeping the prompt cache
- The start of the prompt stays stable; do not inject changing data at the top.
- Do not switch models mid-session.
- When splitting work in parallel: same model, same tool set. Cost grows with `limits.headcount` (agents running at once).
- Compact proactively at stage boundaries; do not wait until the context is full.

## Tips for users
- One feature per session. After finishing a stage you may run `/team:session` and open a new session: the state is on disk.
- What was done on a day, or since when an item started: `/team:status log` (an index computed from the journals; no daily note to write).
- Context full: see `docs/guides/incidents.md`.

## Scripts and hooks that do this
| Job | Where |
|---|---|
| Write a handoff of ≤ `memory.handoff_max_lines` lines before compaction and at session end | `scripts/handoff.sh` (PreCompact, SessionEnd hooks) → `.team/session/<session_id>.md` |
| Reload: status summary, latest handoff, restating the 6 rules after compaction | `scripts/session-start.sh` (SessionStart hook, `additionalContext`) |
| Count compactions per session/feature | `scripts/log-session.sh` (PostCompact, SessionEnd hooks) → `docs/team/metrics/sessions.jsonl` |
| Explore cache keyed by directory hash | `scripts/explore-cache.sh <dir>` → `HIT`/`MISS` with `docs/team/explore/<slug>.md` (`hash:` line); on `MISS` it deletes the oldest files beyond `memory.explore_cache_max_files` |
| What was done, by date (the index of the journals) | `scripts/team.py log [<ID>...] [--since D \| --days N]` |
| Status computed from artifacts (no pointer) | `scripts/team.py status` |
