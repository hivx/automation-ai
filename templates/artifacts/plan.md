Feature: <ID>
Stage: plan
Author-agent: tech-lead
Date: <YYYY-MM-DD>
Approved-by:
<!-- Gate: the approver fills in the line above as `Approved-by: <name> <YYYY-MM-DD>`. Leave it empty when there is no gate. -->

# Plan <ID>

- Feature branch: `team/<ID>` from `<base_branch>`
- Tasks: <n>; max parallel: <limits.max_parallel_dev>

## Design (size M, no design.md; ≤ 40 lines)
- Contracts and schema changes: <endpoint / field / migration, exact names>
- Touchpoints: <file — what changes>
- Test per criterion: <AC-n → test file>

## Shared constraints
- <field names, formats, limits, versions copied verbatim from the spec/design; every task inherits them>

## Order
1. <task group, reason for the order>

## One file, one owner
| File | Owning task | Other tasks touching it | Order |
|---|---|---|---|

## Parallel groups
- <T2, T3> (no shared files)

## Checkpoints
- Round 1 (<T1>): <what works end to end>; `cmd.test` once, then one review

## Review focus
- <≤ 5 inputs or failure modes the spec implies → test in T<N>>

## Risks
| Risk | Signal | Response |
|---|---|---|

## Walking skeleton (size L)
<what T1 runs end to end>
