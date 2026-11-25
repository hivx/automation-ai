# Plan self-review (5 points) and the interface block template

## The 5 points — do them before returning
| # | Point | How to check | If it fails |
|---|---|---|---|
| 1 | Spec coverage | Every `AC-n` in spec.md appears in at least one task | Add a task, or add the criterion to the owning task |
| 2 | No vague words | Search plan/tasks for "TBD", "handle edge cases", "as needed", "etc." | Replace with a file name, a test name, a value |
| 3 | Consistent names | The function/field/route names in the `Returns:` of an earlier task match the `Receives:` of the later task | Fix it in one place and record it under Shared constraints |
| 4 | Review focus | ≤ 5 edge inputs/failure modes, each with a test | Add the test to the owning task |
| 5 | Proportion | plan.md + tasks.md are shorter than the expected code | Remove pasted code, keep the decisions |

## Template of one complete task
```
- [ ] T3 — Reject expired, reused and over-tried OTP codes — files: src/auth/otp.py, src/auth/store.py, tests/auth/test_otp.py — test: tests/auth/test_otp.py — depends: T2 [risk]
  - AC-2 (older than 5 minutes → 401), AC-3 (used code → 401), AC-4 (6th try in 5 minutes → 429) · Expect: the three answers at POST /otp/verify
  - Receives: `verify_code(user_id: str, code: str, now: datetime) -> bool` (from T2) · Returns: `OtpRejected` (used in T4)
  - Pattern: src/auth/token.py:40-88
```
Four lines at most. Three criteria in one task: they share the files, the endpoint and the test file; one task per criterion would pay three dev start-ups for one behavior. Leave out `Receives:`/`Returns:`/`Pattern:` when there is nothing to name.

## The one-file-one-owner table (plan.md)
| File | Owning task | Other tasks touching it | Order |
|---|---|---|---|
| src/auth/otp.py | T2 | T3 | T2 → T3 |
