# 02 — The team

Source of truth: `SPEC.md` §3 and the `agents/*.md` files. Adjustments: ADJ-01, ADJ-02, ADJ-04, ADJ-07, ADJ-10 in `docs/00-overview.md`.

## Thirteen roles
The table below is GENERATED from the frontmatter of `agents/*.md` by `scripts/gen-team-table.py`; do not edit it by hand. What each role does and does not do, its inputs and its outputs live in the agent file itself.

<!-- team-table:start -->
| Role | Delegate when | Tools | Model | Effort | maxTurns | Memory | Isolation | Preloaded skills |
|---|---|---|---|---|---|---|---|---|
| [team-leader](../agents/team-leader.md) | the user brings a new request, asks about progress or approves a gate, or when work must be sized, built in the direct lane or handed to the other roles. Runs as the main-session agent. | Read, Grep, Glob, Bash, Agent, AskUserQuestion, Edit, Write, Skill | opus | medium | 300 | — | — | handbook, using-team |
| [tech-lead](../agents/tech-lead.md) | a feature has an approved spec/design and needs a plan, a task breakdown, coordination of dev and reviewer, branch merging or a PR. | Read, Grep, Glob, Bash, Agent, Edit, Write, Skill | fable | medium | 60 | — | — | handbook, using-team |
| [coach](../agents/coach.md) | a retro is due, the scorecard shows an anomaly, feedback crosses its threshold, or the kit needs an audit and evidence-backed proposals to fix an agent or skill. | Read, Grep, Glob, Bash, Write | sonnet | high | 40 | project | — | handbook |
| [analyst](../agents/analyst.md) | a team-lane request must become a spec with a Definition of Done (a delta spec for a change request), or when the spec of an item that is not accepted yet must be amended (--amend mode). | Read, Grep, Glob, Bash, Agent, Write | sonnet | high | 40 | — | — | handbook |
| [researcher](../agents/researcher.md) | a spec still has technical questions that need official docs, when options must be compared, a dependency upgraded, an external API integrated, or a POC built. | Read, Grep, Glob, Bash, WebFetch, WebSearch, Agent, Write | sonnet | high | 50 | — | — | handbook |
| [architect](../agents/architect.md) | size-L work needs an architecture, when a change touches several modules or NFRs, when an ADR decision is needed, or when design.md needs the three-sentence review. | Read, Grep, Glob, Bash, Agent, Write | opus | high | 40 | — | — | handbook |
| [designer](../agents/designer.md) | size-L work, or a data-migration, integration or refactor playbook, needs a detailed design before planning (data, API, flows, permissions, migrations, touchpoints, test plan), or a build reports open design conflicts. | Read, Grep, Glob, Bash, Agent, Write | opus | high | 40 | — | — | handbook |
| [dev](../agents/dev.md) | tech-lead has one concrete task with touchpoints and criteria, or team-leader has one direct-lane item with its tasks, that needs tests and code written in a separate worktree. | Read, Edit, Write, Grep, Glob, Bash | opus | medium | 150 | — | worktree | handbook |
| [reviewer](../agents/reviewer.md) | a build round's checkpoint, or a finished direct-lane item, needs an independent review of a pinned commit range in a clean context, scored against the Review checklist (10). | Read, Grep, Glob, Bash | opus | high | 25 | project | — | handbook |
| [qa](../agents/qa.md) | every task of a feature is ticked and each criterion needs independent acceptance with real commands, following the Acceptance checklist (6). | Read, Grep, Glob, Bash, Write, mcp__claude-in-chrome__*, mcp__playwright__*, mcp__plugin_playwright_playwright__* | opus | high | 40 | project | — | handbook |
| [writer](../agents/writer.md) | a feature is accepted and needs As-Built, release notes, a CHANGELOG entry, a README or CLAUDE.md update or the PR body; or when the work is documentation only (docs-only, client-docs). | Read, Grep, Glob, Bash, Write | sonnet | medium | 30 | — | — | handbook |
| [maintainer](../agents/maintainer.md) | cleanup must happen WITHOUT changing behavior (dead code, renames, structure, unused dependencies, orphan tests, simplification, deprecating old APIs, adding observability). | Read, Edit, Write, Grep, Glob, Bash, Skill | opus | medium | 60 | — | worktree | handbook |
| [devops](../agents/devops.md) | the CI pipeline is red, when CI/CD must be set up or fixed, deploy, rollback or smoke scripts written, or when releasing to staging or to prod with G5 approved. | Read, Edit, Write, Grep, Glob, Bash, Skill | opus | medium | 60 | — | — | handbook |
<!-- team-table:end -->

Temporary agents: `.claude/agents/<name>.md` in the project, created only when team-leader sees the need (`/team:make-agent`).

The `tools` field lists tool names only: the docs do not allow path/command limits there (experiment: `Bash(git status *)` still grants all of Bash). Each role's limits (for example, team-leader writes only `docs/team/**`) are written in the agent body and enforced by the role-policy hook (ADJ-02).

## Who calls whom
```
human <-> main session = team-leader       (the only place with AskUserQuestion)
          ├─► analyst, researcher, architect, designer, writer, maintainer, devops, coach, qa
          ├─► dev                            (size S single-task work only)
          └─► tech-lead ─► dev, reviewer
team-leader, tech-lead, analyst, researcher, architect, designer ─► Explore   (code reading only)
```
- Only team-leader and tech-lead call other roles. analyst, researcher, architect, designer may call only `Explore`; the remaining roles call no one.
- Maximum depth is 3 levels below the main session (ADJ-04).
- A handoff = ONE FILE + a self-contained message of ≤ 10 lines; the receiver does not see the sender's conversation.
- tech-lead → dev: task ID, acceptance criteria, touchpoints, `cmd.test_one`, branch, "edit only inside the touchpoints".
- dev → tech-lead: files changed, tests run with their real output, what is still missing.

Details: `handbook/who-calls-whom.md`.

## Model routing
- By the shape of the work (owner decision, `SPEC-OVERRIDES.md` entry 2): fable for the roles that coordinate many tasks; opus for a role that carries out one concrete job alone and whose mistakes are expensive (building, cleanup, CI/CD, architecture, design, review, acceptance); sonnet for reading, analysis and documentation; haiku for classification and mechanical work.
- fable: tech-lead. opus: team-leader (it builds direct-lane items, ADJ-44), dev, maintainer, devops, architect, designer, reviewer, qa. sonnet: analyst, researcher, coach, writer.
- Do not switch models mid-session. Override in `.team/config.json → models`.
