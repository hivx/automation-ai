#!/usr/bin/env bash
# test_sessions.sh — session lanes (ADJ-38): two fake sessions on one project; checks claim / release / new-id / busy,
# the CONFLICT and BUSY exit codes, take-over notices, `status` and `wave` seeing the other session's items.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/.team" "$T/docs/team/features"; cp "$KIT/templates/project/team/config.json" "$T/.team/config.json"
pass=0; failn=0
tp() { python3 -I "$KIT/scripts/team.py" "$@" --root "$T"; }
expect() { # expect <description> <want exit> <want substring> <command...>
  local d=$1 want=$2 sub=$3 out got; shift 3
  out="$("$@" 2>&1)"; got=$?
  if [[ $got == "$want" && $out == *"$sub"* ]]; then pass=$((pass + 1)); echo "ok   $d (exit $got)";
  else failn=$((failn + 1)); echo "FAIL $d: want exit $want with '$sub', got $got — ${out:0:240}"; fi
}

expect "new-id gives A the first ID"            0 "FEAT-001" tp new-id FEAT --session A
expect "new-id never repeats an ID"             0 "FEAT-002" tp new-id FEAT --session B
printf '# Intake FEAT-001 — Export CSV\n- Playbook: new-feature\n- Size: M\n- Mode: ask\n' > "$T/docs/team/features/FEAT-001/intake.md"
expect "same item from another session → CONFLICT" 3 "CONFLICT FEAT-001" tp claim FEAT-001 --stage analyze --session B
expect "A holds task files"                      0 "claimed FEAT-001 T1" tp claim FEAT-001 --task T1 --files src/a.py src/b.py --session A
expect "B on a file A holds → BUSY"              4 "BUSY FEAT-002 T3: src/a.py" tp claim FEAT-002 --task T3 --files src/a.py,src/c.py --session B
expect "BUSY claims nothing (all or nothing)"    0 "" test "$(jq -r '.files | has("src/c.py")' "$T/.team/session/B.json")" = false
expect "B on other files runs in parallel"       0 "claimed FEAT-002 T4" tp claim FEAT-002 --task T4 --files src/c.py --session B
expect "sessions lists the other lane"           0 "src/a.py (FEAT-001 T1)" tp sessions --session B
expect "status shows who holds what"             0 "FEAT-001" env CLAUDE_CODE_SESSION_ID=B python3 -I "$KIT/scripts/team.py" status --json --root "$T"
got="$(CLAUDE_CODE_SESSION_ID=B python3 -I "$KIT/scripts/team.py" status --json --root "$T" | jq -r '[.[] | .held_by] | join(",")')"
expect "status held_by from B's view ($got)"     0 "" test "$got" = "A,this"
expect "wave holds the other session's item"     0 "held by session A" env CLAUDE_CODE_SESSION_ID=B python3 -I "$KIT/scripts/team.py" wave --root "$T"
expect "A releases T1"                           0 "released FEAT-001 T1" tp release FEAT-001 --task T1 --session A
expect "B's task now gets the file"              0 "claimed FEAT-002 T3" tp claim FEAT-002 --task T3 --files src/a.py --session B
expect "--wait gives up with BUSY"               4 "BUSY" tp claim FEAT-001 --task T5 --files src/a.py --wait 1 --session A
expect "hook check: busy file"                   4 "being changed by session B" tp busy "$T/src/a.py" --session A
expect "hook check: worktree path maps to repo"  4 "src/a.py" tp busy "$T/.claude/worktrees/agent-1/src/a.py" --session A
expect "hook check: docs/team never held"        0 "" tp busy "$T/docs/team/features/FEAT-001/spec.md" --session A
expect "take-over moves the item"                0 "took over FEAT-001" tp claim FEAT-001 --stage build --agent tech-lead --take-over --session B
expect "the old holder is told"                  3 "NOTICE: FEAT-001 was taken over" tp claim FEAT-001 --stage plan --session A
expect "next follows this session's position"    0 "FEAT-001" env CLAUDE_CODE_SESSION_ID=B python3 -I "$KIT/scripts/team.py" next --root "$T"
# run from inside a worktree: the state is the main tree's, never a second .team/ in the worktree
mkdir -p "$T/.claude/worktrees/FEAT-001/src"
got="$(cd "$T/.claude/worktrees/FEAT-001/src" && env -u CLAUDE_PROJECT_DIR python3 -I "$KIT/scripts/team.py" sessions --session Z)"
expect "from a worktree: sees the main tree's lanes" 0 "" test "$([[ $got == *FEAT-00* ]] && echo yes)" = yes
(cd "$T/.claude/worktrees/FEAT-001" && env -u CLAUDE_PROJECT_DIR python3 -I "$KIT/scripts/team.py" claim FEAT-010 --stage direct --session Z >/dev/null)
expect "from a worktree: claims land in the main tree" 0 "" test -f "$T/.team/session/Z.json" -a ! -e "$T/.claude/worktrees/FEAT-001/.team"
tp release --all --session Z >/dev/null
# ADJ-44: the first file claim of a direct item hands the Read-back to the session, to say it in the chat
dir="$T/docs/team/features/FEAT-009"; mkdir -p "$dir"
printf -- '# Intake FEAT-009 — X\n- Playbook: new-feature\n- Size: S\n- Lane: direct\n\n## Read-back\n<!-- hint -->\n- You asked: "a total"\n- You will see: a number\n\n## Criteria\n- AC-1 x\n' > "$dir/intake.md"
expect "direct claim without files: no reminder"  0 "claimed FEAT-009 stage direct" tp claim FEAT-009 --stage direct --session C
expect "direct file claim: say it, not shown yet" 0 "Read-back NOT shown" tp claim FEAT-009 --task T1 --files src/z.py --session C
expect "read-back prints the block"               0 'You asked: "a total"' tp read-back FEAT-009
got="$(tp read-back FEAT-009 | grep -cE 'AC-1|hint')"
expect "…the block only, no hint, no criteria"    0 "" test "$got" = 0
printf -- '# Intake FEAT-009 — X\n- Playbook: new-feature\n- Size: S\n- Lane: direct\n\n## \xc4\x90\xe1\xbb\x8dc l\xe1\xba\xa1i y\xc3\xaau c\xe1\xba\xa7u\n- vi line\n' > "$dir/intake.md"
expect "Vietnamese heading works too"             0 "- vi line" tp read-back FEAT-009
printf -- '# Intake FEAT-009 — X\n- Playbook: new-feature\n- Size: S\n- Lane: direct\n' > "$dir/intake.md"
expect "no Read-back yet → told to write it"      0 "no Read-back in intake.md" tp claim FEAT-009 --task T1 --files src/z.py --session C
tp release FEAT-009 --session C >/dev/null
expect "release --all ends B's lane"             0 "released everything" tp release --all --session B
expect "an ended lane holds nothing"             0 "claimed FEAT-001" tp claim FEAT-001 --stage plan --session A
jq '.seen = 0 | .transcript = "" | .pid = null' "$T/.team/session/A.json" > "$T/a.tmp" && mv "$T/a.tmp" "$T/.team/session/A.json"
expect "a day of silence ends a lane without pid" 0 "claimed FEAT-001" tp claim FEAT-001 --stage verify --session C
echo "test_sessions: $pass passed, $failn failed"
(( failn == 0 ))
