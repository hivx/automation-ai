#!/usr/bin/env bash
# test_run_eval.sh — evals/run-eval.sh with a stub `claude` (no model call): a successful run is scored, a failed run is
# INVALID and never scored, max_cost / max_agents, permission denials printed, a result without the fields fails.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/evals/demo" "$T/project/.team"
cp "$KIT/evals/run-eval.sh" "$KIT/evals/config.json" "$T/evals/"
printf '#!/usr/bin/env bash\ncat "$STUB_RESULT"\n' > "$T/bin/claude"; chmod +x "$T/bin/claude"
cat > "$T/evals/demo/scenarios.md" <<'EOF'
# Eval: demo

## Scenario 1 — scored
- Input: `run the demo`
- Checks:
  - grep: `done` in `OUTPUT`
  - absent: `never` in `OUTPUT`
  - max_cost: 1.5
  - max_agents: `2`
EOF
pass=0; failn=0
run() { # run <result JSON> → output of run-eval.sh
  printf '%s' "$1" > "$T/stub.json"
  PATH="$T/bin:$PATH" STUB_RESULT="$T/stub.json" EVAL_WORK_ROOT="$T/work" EVAL_KIT="$T" \
    bash "$T/evals/run-eval.sh" demo 1 --mode with-skill --project "$T/project" 2>&1
}
expect() { # expect <description> <want exit> <want substring> <result JSON>
  local out got; out="$(run "$4")"; got=$?
  if [[ $got == "$2" && $out == *"$3"* ]]; then pass=$((pass + 1)); echo "ok   $1 (exit $got)"
  else failn=$((failn + 1)); echo "FAIL $1: want exit $2 with '$3', got $got — ${out:0:400}"; fi
}
OK='{"subtype":"success","is_error":false,"result":"all done","total_cost_usd":1.2,"subagent_stats":{"spawned":2},"permission_denials":[{},{},{}]}'
expect "a successful run is scored" 0 "result: 4 pass, 0 fail, agents 2, denials 3, cost \$1.2" "$OK"
expect "over max_cost fails" 0 "FAIL max_cost 1.5 (cost \$1.9)" "${OK/1.2/1.9}"
expect "over max_agents fails" 0 "FAIL max_agents 2 (agents 3)" "${OK/:2\}/:3\}}"
expect "no subagent_stats → max_agents cannot pass" 0 "FAIL max_agents 2 (agents ?)" '{"subtype":"success","is_error":false,"result":"all done","total_cost_usd":1.2}'
expect "a run out of turns is INVALID" 2 "INVALID, not scored" "${OK/\"success\"/\"error_max_turns\"}"
expect "is_error is INVALID" 2 "is_error true" "${OK/false/true}"
expect "no JSON result is INVALID" 2 "no JSON result" "crash"
out="$(run "${OK/\"success\"/\"error_max_turns\"}")"
if [[ $out != *PASS* && $out != *"result:"* ]]; then pass=$((pass + 1)); echo "ok   an INVALID run prints no score"
else failn=$((failn + 1)); echo "FAIL an INVALID run was scored: ${out:0:300}"; fi

echo "run-eval tests: $pass pass, $failn fail"
[[ $failn == 0 ]]
