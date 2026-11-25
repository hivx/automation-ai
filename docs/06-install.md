# 06 — Installation

Requirements: Claude Code ≥ 2.1; `bash`, `python3`, `jq`, `git`; `gh` optional.

## Three ways to install
| Method | Command | Agents | Hooks | Command names |
|---|---|---|---|---|
| 1. Marketplace (recommended) | `/plugin marketplace add hivx/automation-ai` then `/plugin install team@automation-ai` | yes | yes | `/team:<name>` |
| 2. `npx skills` (optional) | `npx skills add hivx/automation-ai` | no | no | `/<name>` |
| 3. Local copy | `scripts/install-local.sh [--dry-run] [--force] <project>` | yes (unprefixed names) | yes (merged into `.claude/settings.json`) | `/team-<name>` |

- Method 1 also works from the shell: `claude plugin marketplace add hivx/automation-ai`, `claude plugin install team@automation-ai`.
- Method 2 has no machine rules (hooks); it is only good for trying out the skills.
- Method 3 copies `agents/` → `.claude/agents/`, `skills/` → `.claude/skills/`, the rest → `.claude/team-kit/`, and writes `.team/plugin_root`. Re-running is safe; files that differ from the target are skipped unless `--force` is given (exit code 1 when a file was skipped).
- Trying the kit unpackaged: from the project directory, `claude --plugin-dir /path/to/automation-ai`.

## After installing: takeover → onboard
1. Project already has code: `/team:takeover` → read `docs/team/` → approve `ai-readiness.md` (G0).
2. Empty repo: skip takeover and run `/team:onboard --new`.
3. `/team:onboard` creates `.team/profile.json`, `.team/config.json`, `CLAUDE.md` with two blocks — a project block (`<!-- project:start -->…<!-- project:end -->`: what the system is, commands, layout, domain terms, conventions, gotchas, written from the takeover reports; an old CLAUDE.md is adopted into it) and a short team block (`<!-- team:start -->…<!-- team:end -->`) — text outside both is never touched, `.claude/settings.json`, `.claude/rules/`, GitHub templates. It also sets `team-leader` as the main-session agent (ADJ-01). Set `output_language` in `.team/config.json` (`vi` default, or `en`) to choose the prose language of artifacts (`docs/04-profile.md`).

## Three settings scopes
| Scope | File | Used for |
|---|---|---|
| Project (committed) | `.claude/settings.json` | `enabledPlugins`; `agent`; `permissions.allow` from `cmd.*` + safe git; `permissions.deny`: pushing protected branches, force-push, `rm -rf`, editing `protected_paths`, reading `.env*`; project-specific hooks; `skillOverrides` to hide duplicate skills |
| Local (gitignored) | `.claude/settings.local.json` | Customizations for your machine only |
| User | `~/.claude/settings.json` | Personal habits across every project |

Permission mode per stage: `plan` during analysis/architecture; `acceptEdits` during build; `dontAsk` + a minimal allowlist for CI/headless. Set it in settings or with a CLI flag (plugin agents ignore `permissionMode`).

## Plugin and MCP policy
- The kit writes no MCP server and no other plugin.
- The profile declares `plugins.required` / `plugins.recommended`; onboard prints the install commands but does not install; SessionStart warns when something is missing (does not block).
- Recommended by default: the language's LSP plugin, security-guidance, github/gitlab.
- On demand: Playwright MCP (qa when `ui: true`), a library-docs MCP (researcher), Sentry/Slack (devops/team-leader), a tracker (intake).
- Do not enable plugins that route work like `team` (superpowers, agent-skills, commit-commands, pr-review-toolkit) in the same project: two process routers run in one session. SessionStart prints a WARNING naming them, and `/team:onboard` offers to switch them off for the project (`enabledPlugins: {"<plugin>": false}` in `.claude/settings.json`). One that must stay: hide its duplicate skills with `skillOverrides` (its SessionStart hook still runs).

## Updating
Each machine updates on its own: a marketplace install lives in that machine's plugin cache (`~/.claude/plugins/cache/automation-ai/team/<version>/`), not in the repo. A new version loads only in a new session.

| Method | Get the new version |
|---|---|
| 1. Marketplace | `claude plugin marketplace update automation-ai`, then `claude plugin update team@automation-ai`, from the project directory (the install scope is detected; force it with `--scope project\|user\|local`). Inside Claude Code, start each command with `!`. |
| 2. `npx skills` | Run `npx skills add hivx/automation-ai` again. |
| 3. Local copy | `git -C <kit> pull`; `<kit>/scripts/install-local.sh --dry-run <project>` lists what differs; the same command with `--force` overwrites it. |

Then, in each project:
1. **Restart every Claude Code session open on the project.** The SessionStart hook writes the running version's `${CLAUDE_PLUGIN_ROOT}` into `.team/plugin_root` on every start, resume and compaction, so a session left on the old version writes the old path back. Check: `claude plugin list` (version of `team@automation-ai`), `cat .team/plugin_root`.
2. **Read the `CHANGELOG.md` entries** between the old and the new version: new config keys, changed templates, removed files.
3. **Re-run `/team:onboard`** (local install: `/team-onboard`; a project started with `--new`: add `--new`). A re-run is a merge (`skills/onboard/references/files.md`):

   | Kept as is | Added or replaced |
   |---|---|
   | `.team/profile.json` (onboard asks before replacing it); the `CLAUDE.md` project block; existing `.claude/rules/*.md` and `.github/` files; every value already in `.team/config.json` and `.claude/settings*.json` | missing `.team/config.json` keys; the `CLAUDE.md` team block (replaced from the new template); missing entries in `.claude/settings.json` and `.claude/settings.local.json` (arrays are unioned); missing rules; missing `.gitignore` lines |

   To take a changed rule or CI template, delete the project's copy, re-run onboard and review the diff.
4. **Review `git diff`, then commit.** In `CLAUDE.md` only the team block changes. `.claude/settings.local.json` is per machine and is not committed.

Notes:
- **Stale kit path (marketplace).** `.claude/settings.local.json` allows `Read(//<kit>/**)` and the kit's scripts by absolute path, and that path contains the version. Until it is refreshed, agents get permission prompts when they read the kit's handbook or run its scripts. Onboard's re-run refreshes it; to refresh only that file, from the project directory after the restart:
  ```
  kit="$(cat .team/plugin_root)"
  python3 "$kit/scripts/render.py" --json --template "$kit/templates/project/claude/settings.local.json.tmpl" --merge-into .claude/settings.local.json
  ```
  A merge never removes anything: the old version's entries stay until you delete them by hand.
- **Local copy.** `--force` overwrites every kit file that differs, including one edited by hand in `.claude/agents/`, `.claude/skills/` or `.claude/team-kit/`. A file the new version removed stays behind; delete it (CHANGELOG, "Removed"). The hooks are merged into `.claude/settings.json` again, and a merge only adds: when a hook group changed, the old group stays beside the new one and both run. Compare the `hooks` block with the kit's `hooks/hooks.json` and delete the old groups.

## Uninstalling
- Marketplace: `/plugin uninstall team@automation-ai`, then `/plugin marketplace remove automation-ai` if you no longer use it.
- Local: delete the `.claude/agents/` and `.claude/skills/` entries the kit copied (see the install-local log), `.claude/team-kit/`, `.team/plugin_root`.
- The team's data (`docs/team/`, `.team/profile.json`, `.team/config.json`) belongs to the project: keep or delete it as you like. The `team` block in `CLAUDE.md` sits between the `team:start`/`team:end` markers; delete the whole block. The project block describes your project: keep it (drop only its two marker lines).

## Installed hooks (machine rules)
By default (`enforcement: "warn"` in `.team/config.json`) every hook below only reminds: it hands the broken rule to Claude as context and the tool still runs, and `stop-check.sh` skips its lint/test pass. Set `"enforcement": "block"` to make the checks stop the tool (exit 2) — "Blocks" in the table means that mode.

The plugin's `hooks/hooks.json`; in a local install, `install-local.sh` merges the same content into `.claude/settings.json` with the path `${CLAUDE_PROJECT_DIR}/.claude/team-kit/scripts/`.

| Event | Script | What it does |
|---|---|---|
| PreToolUse `Edit\|Write\|NotebookEdit` | `protect.sh`, `role-policy.sh` | Blocks `protected_paths`, `.git/`, `.claude/settings*.json`, new files outside `allowed_new_file_roots`; per-role write limits; reminds when the file is held by another session (session lanes) and records main-tree edits for 30 minutes |
| PreToolUse `Bash` | `check-git.sh`, `protect.sh`, `role-policy.sh` | Only `team/*` (and tags) may be pushed; blocks force-push, `--delete`, `--no-verify`, `reset --hard`/`rebase -i` on protected branches; warns on a malformed message; shell commands that write/delete in forbidden areas (redirection, `tee`, `rm`, `mv`, `cp`, `sed -i`, … — writes inside another script are not visible); per-role commands |
| PreToolUse `Agent` | `role-policy.sh` | Who may call whom (`handbook/who-calls-whom.md`) |
| PostToolUse `Edit\|Write\|NotebookEdit` | `format.sh` | Formatter per `formatters_by_ext` |
| PostToolUse `Edit\|Write\|NotebookEdit` | `read-back.sh` | Saving a direct item's `intake.md` shows its Read-back to the human (systemMessage), once per text (ADJ-44) |
| Stop; SubagentStop `team:dev\|maintainer\|researcher` | `stop-check.sh` | When a build is active (`.team/active-build-<ID>`, or the older `.team/active-build`): lint, typecheck, tests of changed files, structure; for a researcher (its feature read from its transcript): `## Sources` with URLs is mandatory |
| SubagentStop (every agent) | `scorecard.sh` | Writes one line to `docs/team/metrics/runs.jsonl` |
| SessionStart | `session-start.sh` | Writes `.team/plugin_root`, loads the status summary, registers the session's lane and lists the other live sessions (`handbook/sessions.md`) |
| PreCompact, SessionEnd | `handoff.sh` | Session handoff; at SessionEnd it also releases the session's claims |
| PostCompact, SessionEnd | `log-session.sh` | Session metrics |

Per-role limits live in `hooks/role-policy.json`; a session with no agent (the human working directly) has no per-role limits, only the other hooks.

## Notes on settings
- `skillOverrides` in `.claude/settings.json` is empty by default. Use it to hide another plugin's duplicate skills: `{"<plugin>:<skill>": "off"}` or `"user-invocable-only"`. JSON does not allow comments, so the note lives here.
- `Read(//<kit>/**)` sits in `.claude/settings.local.json` (per machine) so that agents can read the kit's `handbook/STD-short.md`.
- `.claude/settings*.json` changes through `/team:onboard` or by hand; an Edit/Write by the team is flagged (blocked with `enforcement: "block"`).
