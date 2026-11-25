Feature: <ID>
Stage: intake
Author-agent: team-leader
Date: <YYYY-MM-DD>
Approved-by:
<!-- Gate: the approver fills in the line above as `Approved-by: <name> <YYYY-MM-DD>`. Leave it empty when there is no gate. -->

# Intake <ID> — <short title>

- Original request: "<verbatim>"
- Source: <conversation | issue #N>
- Work type: <feature | bug | hotfix | change | refactor | ...>
- Playbook: <playbook name>
- Size: <S | M | L>
- Lane: <direct | team>
- Base: <branch, only when it is not base_branch (hotfix: the branch running in prod)>
- Mode: <ask | decide>
- Reason for playbook/size: <one sentence>
- Temp skill: <not needed | name + step that needs it>
- Budget: max_agents_per_feature = <n>; feature_budget_usd = <n | unlimited>

## Read-back
<!-- Direct lane only (skill direct, step 2); the team lane has it in spec.md. ≤ 5 lines in the human's words, shown in chat. -->
- You asked: "<the request, quoted>"
- You will see: <where you work → what you do → what happens>
- Switched on: <yes / off because …>
- Not included: <the biggest non-goal>
- Team additions (not built unless you pick them): <… or none>

## Criteria
<!-- Direct lane only. S ≤ 5, M ≤ 12; a change to existing behavior adds a "must not change" row. -->
| ID | Criterion (measurable) | From | How to check |
|---|---|---|---|
| AC-1 | <...> | "<request words>" | <command or step with output> |

## Approach
<!-- Direct lane only, ≤ 10 lines. -->
- Touchpoints: <file — what changes>
- Contract or schema changes: <exact names, or none>
- Chosen / rejected: <one line each>
- Cause: <file:line — why> (bug only)

## Size or lane changes (if any)
- <YYYY-MM-DD>: <old> → <new> — <reason>
