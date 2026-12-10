#!/usr/bin/env bash
# test_team_log.sh — builds a temporary project with journals and intake files, checks the by-date index `team.py log`.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/.team" "$T/docs/team/journal"; cp "$KIT/templates/project/team/config.json" "$T/.team/config.json"
pass=0; failn=0
F() { mkdir -p "$T/docs/team/features/$1"; printf '%b' "$3" > "$T/docs/team/features/$1/$2"; }
J() { printf '%b' "$2" > "$T/docs/team/journal/$1"; }
LOG() { python3 -I "$KIT/scripts/team.py" log "$@" --root "$T"; }
check() { # check <got> <want> <description>
  if [[ $1 == "$2" ]]; then pass=$((pass + 1)); echo "ok   $3"; else failn=$((failn + 1)); echo "FAIL $3: want '$2' got '$1'"; fi
}
has() { # has <output> <line> <description>: the output contains this exact line
  if grep -qxF -- "$2" <<<"$1"; then pass=$((pass + 1)); echo "ok   $3"; else failn=$((failn + 1)); echo "FAIL $3: no line '$2' in:"; echo "$1"; fi
}
lacks() { # lacks <output> <text> <description>
  if ! grep -qF -- "$2" <<<"$1"; then pass=$((pass + 1)); echo "ok   $3"; else failn=$((failn + 1)); echo "FAIL $3: '$2' found in:"; echo "$1"; fi
}
TODAY="$(python3 -c 'import datetime; print(datetime.date.today())')"
OLD="$(python3 -c 'import datetime; print(datetime.date.today() - datetime.timedelta(days=30))')"
DETAIL="detail: docs/team/journal/<ID>.md (lines that start with the date)"
# Vietnamese journal prose, written as UTF-8 bytes so this file stays English: "merge develop blocked", "goes with".
VI_MERGE='g\xe1\xbb\x99p `develop` b\xe1\xbb\x8b ch\xe1\xba\xb7n'; VI_WITH='\xc4\x91i c\xc3\xb9ng CHG-009'
VI_MERGE_LABEL=$'g\xe1\xbb\x99p develop b\xe1\xbb\x8b'; VI_WITH_LABEL=$'\xc4\x91i c\xc3\xb9ng CHG-009'
HEAD_BLOCK='Feature: X\nStage: any\nDate: 2026-11-10\nApproved-by:\n\n'

F FEAT-001 intake.md "# Intake FEAT-001 — Export CSV\n- Playbook: new-feature\n- Size: M\n"
F BUG-004 intake.md "# Intake BUG-004 — The classify answer is cut at the 600 token cap\n- Playbook: bug-fix\n- Size: S\n"
J FEAT-001.md "$HEAD_BLOCK# Journal FEAT-001\n\n- Feature: header-style bullet before any dated line (skipped)\n- $OLD analyze → analyst | spec.md | SPECIFIED | 1 round | good | —\n- $TODAY intake → team-leader | new-feature, M, ask | intake.md | — | good | —\n"
J BUG-004.md "$HEAD_BLOCK# Journal BUG-004\n\n"\
'- 2026-11-15 intake → team-leader | change-request, S, decide | `docs/team/features/CHG-004/intake.md` | — | good | x\n'\
'- 2026-11-17 reviewed: `4a5eaa9` (T1) approve | review-01.md: 0 blocker/major\n'\
'- 2026-11-17 tested: `4a5eaa9` `Ran 3101 tests in 1138.022s` `FAILED (failures=1)` (01:37–01:56) → tick T1 | x\n'\
'- 2026-11-17 dev F1 → DONE | `26f9ae1` (RED first)\n'\
'  - undated sub-bullet: counts under 2026-11-17\n'\
'- 2026-11-17 T6 → team-leader | `pre-commit run --all-files`: Passed\n'\
"- 2026-11-17 $VI_MERGE | main tree has unfinished edits\n"\
"- 2026-11-17 $VI_WITH: \`develop\` @ \`af1019a\`, site migrate\n"\
'- 2026-11-17 16:36 build (tech-lead, skill `/team:build`) | again\n'
J BUG-004.pending.md "- $TODAY stray → nobody | a copy that must not count\n- 2026-11-16 stray → nobody | x\n"
J CHG-077.md "- 2026-11-16 intake → team-leader | an item whose folder is gone\n"
J takeover.md "$HEAD_BLOCK# Journal takeover\n\n- 2026-11-10 G0 → team-leader/takeover | scan | 5 reports\n- $TODAY onboard → team-leader/onboard | profile | ok\n"

# default: the last 7 days, today included; items in ID order within a day; stray X.pending.md ignored
out="$(LOG)"; rc=$?
check "$rc" 0 "default window exits 0"
has "$out" "$TODAY  FEAT-001  Export CSV  · 1 line(s): intake · now READY" "default: today's line, title and current status"
has "$out" "$TODAY  takeover  takeover  · 1 line(s): onboard" "default: takeover has no status"
check "$(head -n 1 <<<"$out" | cut -d' ' -f3)" "FEAT-001" "default: items in ID order within a day (FEAT-001 before takeover)"
lacks "$out" "$OLD" "default: a line dated 30 days ago is outside the window"
lacks "$out" "stray" "default: X.pending.md is not a journal"
has "$out" "log: $TODAY..$TODAY, 1 day(s), 2 item(s), 2 line(s); $DETAIL" "default: closing summary line"
out="$(LOG --days 31)"
has "$out" "$OLD  FEAT-001  Export CSV  · 1 line(s): analyze · now READY" "--days 31 reaches the line dated 30 days ago"

# --since/--until: newest day first; labels; undated bullet; 6 labels then +N; title cut to 40; missing folder → —
out="$(LOG --since 2026-11-15 --until 2026-11-17)"
has "$out" "2026-11-17  BUG-004  The classify answer is cut at the 600 t…  · 8 line(s): reviewed, tested, dev F1, T6, $VI_MERGE_LABEL, $VI_WITH_LABEL, +1 · now READY" "range: labels, undated bullet counted, +N, title cut"
has "$out" "2026-11-16  CHG-077  —  · 1 line(s): intake · now —" "range: an item without a feature folder shows — as status"
has "$out" "2026-11-15  BUG-004  The classify answer is cut at the 600 t…  · 1 line(s): intake · now READY" "range: first day of BUG-004"
check "$(cut -c1-10 <<<"$out" | head -n 3 | paste -sd,)" "2026-11-17,2026-11-16,2026-11-15" "range: newest day first"
has "$out" "log: 2026-11-15..2026-11-17, 3 day(s), 2 item(s), 10 line(s); $DETAIL" "range: closing summary line"
lacks "$out" "takeover" "range: takeover's 2026-11-10 line is before --since"

# with IDs: when each started (all dates), then the per-day lines filtered by the date flags
out="$(LOG BUG-004 takeover)"
has "$out" "BUG-004  started 2026-11-15 · last 2026-11-17 · 2 active day(s) · now READY" "ID: started/last/active days/status"
has "$out" "takeover  started 2026-11-10 · last $TODAY · 2 active day(s)" "ID: takeover summary without status"
has "$out" "2026-11-10  takeover  takeover  · 1 line(s): G0" "ID without date flag: every date"
out="$(LOG BUG-004 --since 2026-11-16)"
has "$out" "BUG-004  started 2026-11-15 · last 2026-11-17 · 2 active day(s) · now READY" "ID + --since: the summary still covers all dates"
lacks "$out" "2026-11-15  BUG-004" "ID + --since: per-day lines are filtered"
has "$out" "log: 2026-11-17..2026-11-17, 1 day(s), 1 item(s), 8 line(s); $DETAIL" "ID + --since: summary of the filtered lines"

# --json: parses; event labels of the real journal lines
js="$(LOG BUG-004 --json)"
if python3 -c 'import json,sys; json.load(sys.stdin)' <<<"$js"; then pass=$((pass + 1)); echo "ok   --json parses"; else failn=$((failn + 1)); echo "FAIL --json does not parse: $js"; fi
check "$(jq -r '.days[] | select(.date=="2026-11-15") | .events | join(",")' <<<"$js")" "intake" "label: 'intake → team-leader | …' → intake"
check "$(jq -r '.days[] | select(.date=="2026-11-17") | .events | join(",")' <<<"$js")" \
  "reviewed,tested,dev F1,T6,$VI_MERGE_LABEL,$VI_WITH_LABEL,build" "labels: reviewed, tested (colon before arrow), dev F1, T6, Vietnamese, timed build (…)"
check "$(jq -r '.days[] | select(.date=="2026-11-17") | .lines' <<<"$js")" 8 "json: undated bullet counted under the previous date"
check "$(jq -r '.items[0] | "\(.id) \(.started) \(.last) \(.days) \(.status)"' <<<"$js")" "BUG-004 2026-11-15 2026-11-17 2 READY" "json: item summary (stray pending dates not counted)"
check "$(jq -r '"\(.since) \(.until)"' <<<"$js")" "null null" "json: IDs without a date flag → open window"

# nothing in range; malformed dates → exit 64
out="$(LOG --since 2020-01-01 --until 2020-01-02)"; rc=$?
check "$rc $out" "0 log: no journal lines between 2020-01-01 and 2020-01-02" "empty range → message, exit 0"
for bad in "--since 2026-13-01" "--until yesterday" "--days 0" "--since 2026-11-01 --days 3" "--since"; do
  # shellcheck disable=SC2086
  LOG $bad >/dev/null 2>"$T/err"; rc=$?
  check "$rc $(grep -c 'team.py log' "$T/err")" "64 1" "bad flag '$bad' → stderr message, exit 64"
done

echo "test_team_log: $pass passed, $failn failed"
(( failn == 0 ))
