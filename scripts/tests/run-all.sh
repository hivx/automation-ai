#!/usr/bin/env bash
# run-all.sh — runs every kit test: hooks, team.py status, team.py log, explore cache, session lanes, diff-guard, eval scoring, branch protection, CI templates, measure.py. Exits non-zero when a test fails.
# Usage: scripts/tests/run-all.sh ; validate.sh --strict and CI call this script.
set -uo pipefail
[[ ${1:-} == --help || ${1:-} == -h ]] && { sed -n '2,3p' "$0" | sed 's/^# \{0,1\}//'; exit 0; }
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
rc=0
for t in test_hooks.sh test_team_status.sh test_team_log.sh test_explore_cache.sh test_sessions.sh test_diff_guard.sh test_run_eval.sh test_install_local.sh test_protect_branch.sh; do
  echo "== $t"
  bash "$HERE/$t" | tail -n 1 || rc=1
  [[ ${PIPESTATUS[0]} == 0 ]] || rc=1
done
echo "== python tests"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s "$HERE" -p 'test_*.py' 2>&1 | tail -n 3 || rc=1
[[ ${PIPESTATUS[0]} == 0 ]] || rc=1
echo "run-all: $([[ $rc == 0 ]] && echo PASS || echo FAIL)"
exit $rc
