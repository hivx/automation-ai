#!/usr/bin/env bash
# test_protect_branch.sh — protect-branch.sh against a fake gh: plan by default, never locks a branch, never edits a ruleset.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
pass=0; failn=0
ok() { if [[ $2 == 0 ]]; then pass=$((pass + 1)); echo "ok   $1"; else failn=$((failn + 1)); echo "FAIL $1 ${3:-}"; fi; }
mkdir -p "$T/bin" "$T/p/.team"; echo '{"base_branch": "develop"}' > "$T/p/.team/config.json"
cat > "$T/bin/gh" <<'G'
#!/usr/bin/env bash
echo "$*" >> "$FAKE/calls"
case "$*" in
  "repo view"*) echo "o/r" ;;
  "api -X POST"*) cat > "$FAKE/payload"; [[ -z ${REFUSE:-} ]] && echo 7 || exit 1 ;;
  *"rulesets?per_page"*) cat "$FAKE/rulesets" ;;
  *"/check-runs"*) cat "$FAKE/runs" ;;
  *"rulesets/7"*) echo "active: $(jq -r '[.rules[].type] | join(", ")' "$FAKE/payload")" ;;
  *) exit 1 ;;
esac
G
chmod +x "$T/bin/gh"
run() { rm -f "$T/calls" "$T/payload"; out="$(FAKE="$T" PATH="$T/bin:$PATH" bash "$KIT/scripts/protect-branch.sh" --root "$T/p" "$@" 2>&1)"; rc=$?; }
echo '[]' > "$T/rulesets"
echo '{"check_runs":[{"name":"check","app":{"id":15368}}]}' > "$T/runs"

run; [[ $rc == 0 && ! -e $T/payload && $out == *"plan only"* ]]; ok "no --apply: plan only, nothing sent" $? "$out"
grep -q 'commits/develop/check-runs' "$T/calls"; ok "branch comes from config.base_branch" $?
run --apply; [[ $rc == 0 && $out == *"ruleset 7 active"* ]]; ok "--apply creates and reads back the ruleset" $? "$out"
jq -e '.enforcement == "active" and .bypass_actors == [] and .conditions.ref_name.include == ["refs/heads/develop"]
  and ([.rules[].type] | sort) == ["deletion","non_fast_forward","pull_request","required_status_checks"]
  and (.rules[] | select(.type == "required_status_checks").parameters.required_status_checks) == [{context: "check", integration_id: 15368}]' "$T/payload" >/dev/null
ok "payload: active, no bypass, four rules, check bound to its app" $?
run --apply --no-pr; jq -e '[.rules[].type] | index("pull_request") == null' "$T/payload" >/dev/null; ok "--no-pr drops only the pull-request rule" $?
run --apply --check nope; [[ $rc == 3 && ! -e $T/payload ]]; ok "a check that never ran: exit 3, branch not locked" $? "$out"
REFUSE=1 run --apply; [[ $rc == 1 && $out == *"nothing changed"* ]]; ok "GitHub refuses: exit 1" $? "$out"
echo '[{"id":3,"name":"team-protect: develop","enforcement":"disabled"}]' > "$T/rulesets"
run --apply; [[ $rc == 0 && ! -e $T/payload && $out == *"enforcement disabled"* ]]; ok "existing ruleset reported, left alone" $? "$out"
run --bogus; [[ $rc == 1 ]]; ok "unknown argument: exit 1" $?
echo "test_protect_branch: $pass passed, $failn failed"
(( failn == 0 ))
