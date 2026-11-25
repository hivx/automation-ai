# Try it like the requester

Read by `/team:verify` (qa) and `/team:direct` (the main session). Green tests on a branch are not the product working. Broken walk → `rework` at once, before grading anything else.

1. **Prove what runs.** The instance's code path and sha equal the pinned commit (print both). Every process that executes the changed code (web, worker, scheduler) started after that code was in place: compare its start time, or restart it. Apply `cmd.migrate`; start with `cmd.run`, or use the running site the profile or intake names.
   - The instance loads another tree (a shared site on the base branch): run the pinned worktree when the runtime allows it (a path variable, another port). Otherwise the walk waits for the human: give the exact merge or restart command and ask (qa: `NEEDS_ANSWER`; direct lane: AskUserQuestion). Until then the verdict is not `accepted`; a walk in a separate process is not evidence for the screen.
2. **Switch it on** as the read-back says, then walk the main flow end to end where the requester works (the `You will see:` line: screen, ticket, command), with real data and settings, never a test fixture.
3. **Browser** (`ui: true`, or the read-back names a screen): any browser MCP (Playwright, Claude in Chrome), in your own tab, instance URLs only, never reading cookies or tokens. After each step read the console and the network: an error, a 4xx/5xx or a request that was never sent is a failure even when the screen looks right. No browser → that row is `NOT VERIFIABLE`; ask the human for screenshots (same channels as step 1).
4. **Background effects** (a job, a notification, an assignment): check the record, job or log, not only the screen.
5. **Write `## Try it`** in `acceptance.md`: the instance and sha, what you did → what happened, and ≤ 3 steps the human can follow to see it.
