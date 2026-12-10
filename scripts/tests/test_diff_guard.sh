#!/usr/bin/env bash
# test_diff_guard.sh — diff-guard.py on a temporary git repository: every kind of finding, the clean case, the moved
# assertion, staged and untracked input, a linked worktree, and the three ways it must refuse to report a clean result.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
R="$T/repo"; mkdir -p "$R/.team" "$R/src" "$R/tests"; cd "$R" || exit 1
git init -q -b main; git config user.email t@example.com; git config user.name t
jq -n '{naming:{test_file:"check_{name}.py"}, structure:{tests:"colocated"}, test:{skip_markers:["@skip_me"]},
  protected_paths:["*.pem","locked/**"]}' > .team/profile.json
printf 'def one():\n    return 1\n' > src/a.py
printf 'def check_one():\n    assert one() == 1\n    assert one() != 2\n\ndef check_two():\n    assert True\n' > tests/check_a.py
printf 'def check_b():\n    assert 1\n' > tests/check_b.py
git add -A; git commit -qm base; BASE="$(git rev-parse HEAD)"
pass=0; failn=0
G() { python3 -I "$KIT/scripts/diff-guard.py" "$@"; }
expect() { # expect <description> <want exit> <want substring> <command...>
  local d=$1 want=$2 sub=$3 out got; shift 3
  out="$("$@" 2>&1)"; got=$?
  if [[ $got == "$want" && $out == *"$sub"* ]]; then pass=$((pass + 1)); echo "ok   $d (exit $got)"
  else failn=$((failn + 1)); echo "FAIL $d: want exit $want with '$sub', got $got — ${out:0:300}"; fi
}
refuse() { # refuse <description> <forbidden substring> <command...>
  local d=$1 sub=$2 out; shift 2
  out="$("$@" 2>&1)"
  if [[ $out != *"$sub"* ]]; then pass=$((pass + 1)); echo "ok   $d"; else failn=$((failn + 1)); echo "FAIL $d: found '$sub' — ${out:0:300}"; fi
}
step() { git add -A; git commit -qm "$1"; }
back() { git reset -q --hard "$BASE"; }

printf 'def one():\n    return 1\n\ndef three():\n    return 3\n' > src/a.py; step clean
expect "clean diff → 0" 0 "0 finding(s)" G --range "$BASE..HEAD"
expect "an empty tip means HEAD" 0 "0 finding(s)" G --range "$BASE.."
back

printf '@skip_me\ndef check_c():\n    assert 1\n' > tests/check_c.py; step skip
expect "new skip marker → 1 with the line" 1 $'skip-marker\ttests/check_c.py:1' G --range "$BASE..HEAD"
expect "--json carries the finding" 1 '"kind": "skip-marker"' G --range "$BASE..HEAD" --json
back
printf 'Use @skip_me never.\n' > README.md; step doc
expect "a marker named in a document is not a finding" 0 "0 finding(s)" G --range "$BASE..HEAD"
back

git rm -q tests/check_b.py; step del
expect "deleted test file" 1 $'test-deleted\ttests/check_b.py' G --range "$BASE..HEAD"
refuse "a deleted test file is one line, not one per assertion" "assertion-removed" G --range "$BASE..HEAD"
back
git mv tests/check_b.py tests/old_b.txt; step ren
expect "a test renamed out of the naming" 1 "renamed to tests/old_b.txt" G --range "$BASE..HEAD"
back

sed -i '/one() != 2/d' tests/check_a.py; step weak
expect "removed assertion, with its old line" 1 $'assertion-removed\ttests/check_a.py:3' G --range "$BASE..HEAD"
back
printf 'def check_two():\n    assert True\n\ndef check_one():\n        assert one() == 1\n        assert one() != 2\n' > tests/check_a.py; step move
expect "assertions moved inside the file are not reported" 0 "0 finding(s)" G --range "$BASE..HEAD"
back

mkdir -p locked; echo x > locked/f; step prot
expect "protected path" 1 $'protected-path\tlocked/f' G --range "$BASE..HEAD"
back

printf 'api_key = "abcd1234efgh"\n' >> src/a.py; step sec
expect "secret: location and pattern name" 1 $'secret\tsrc/a.py:3\tkey-or-token' G --range "$BASE..HEAD"
refuse "the secret value is never printed" "abcd1234efgh" G --range "$BASE..HEAD"
back
printf '%s\n' '--- BEGIN is not a header' '+++ neither' > src/b.txt; step odd
printf '%s\n' 'kept' > src/b.txt; step odd2
expect "content that looks like a diff header" 0 "0 finding(s)" G --range "$BASE..HEAD"
back

printf '@skip_me\n' >> tests/check_a.py; git add -A
expect "--staged reads the index" 1 $'skip-marker\ttests/check_a.py:7' G --staged
git reset -q --hard
printf 'password = "hunter2hunter"\n' > src/new.py
expect "untracked files are ignored by default" 0 "0 finding(s)" G --range "$BASE..HEAD"
expect "--include-untracked reads them" 1 $'secret\tsrc/new.py:1\tpassword' G --range "$BASE..HEAD" --include-untracked
rm src/new.py
printf '# x\n' >> src/a.py
expect "an uncommitted change is noted, not hidden" 0 "not in the range" G --range "$BASE..HEAD"
git checkout -q -- src/a.py

git switch -q -c side; printf '@skip_me\n' >> tests/check_b.py; step side; SIDE="$(git rev-parse HEAD)"
git switch -q main; printf 'x = 1\n' >> src/a.py; step main2
expect "BASE...TIP compares with the merge base" 1 "1 file(s)" G --range "main...side"
back
git worktree add -q "$T/wt" "$SIDE"; rm "$T/wt/.team/profile.json"
expect "a linked worktree uses the main worktree's profile" 1 "skip-marker" G --range "$BASE..HEAD" --root "$T/wt"
git worktree remove --force "$T/wt"

# Test lock: a test added in the branch, locked while red, then weakened before the tip.
LOCK="$R/docs/team/features/FEAT-1/test-lock.json"; mkdir -p "$R/docs/team/features/FEAT-1"
git worktree add -q -b team/FEAT-1 "$T/lw" "$BASE"
GW() { (cd "$T/lw" && G "$@"); }
W() { git -C "$T/lw" "$@"; }
printf 'def check_new():\n    assert new() == 5\n    assert new() > 0\n' > "$T/lw/tests/check_new.py"
expect "--lock records a red test, read from disk" 0 $'locked\ttests/check_new.py\t2 assertion(s)' GW --lock FEAT-1 tests/check_new.py
expect "the lock lives in the MAIN worktree" 0 "" test -f "$LOCK"
expect "… not in the linked one" 1 "" test -e "$T/lw/docs/team/features/FEAT-1/test-lock.json"
W add -A; W commit -qm red
expect "an intact locked test → no lock line" 0 "0 finding(s)" GW --range "$BASE..HEAD"
sed -i 's/new() == 5/new() is not None/' "$T/lw/tests/check_new.py"; W add -A
expect "--staged sees a weakened staged test" 1 $'lock-broken\ttests/check_new.py\tassert new() == 5 (locked ' GW --staged
W commit -qm weak
expect "weakened after the lock → one lock-broken (item from the TIP ref)" 1 "1 finding(s) — lock-broken 1" G --range "$BASE...team/FEAT-1"
expect "--json carries lock-broken" 1 '"kind": "lock-broken"' G --range "$BASE...team/FEAT-1" --json
expect "item from the current branch of --root" 1 "lock-broken 1" GW --range "$BASE..HEAD"
git branch team/FEAT-1-task-2 team/FEAT-1
expect "team/<ID>-task-<N> names the item" 1 "lock-broken 1" G --range "$BASE...team/FEAT-1-task-2"
TIPSHA="$(git rev-parse team/FEAT-1)"
refuse "a TIP that names no item → no lock check" "lock-broken" G --range "$BASE...$TIPSHA"
expect "--item gives the item" 1 "lock-broken 1" G --range "$BASE...$TIPSHA" --item FEAT-1
refuse "--item overrides the branch name" "lock-broken" G --range "$BASE...team/FEAT-1" --item FEAT-9
expect "bad --item → 2" 2 "bad item ID" G --range "$BASE...team/FEAT-1" --item 9-x
mv "$LOCK" "$T/lock.json"
expect "no lock file → nothing about locks" 0 "0 finding(s)" G --range "$BASE...team/FEAT-1"
refuse "… not one lock line" "lock" G --range "$BASE...team/FEAT-1"
mv "$T/lock.json" "$LOCK"; cp "$LOCK" "$T/before.json"
expect "a re-lock that drops an assertion needs --reason" 1 $'lock-change\ttests/check_new.py\t1 locked assertion(s) would be dropped' GW --lock FEAT-1 tests/check_new.py
expect "… and writes nothing" 0 "" cmp -s "$LOCK" "$T/before.json"
expect "with --reason it re-locks" 0 $'relocked\ttests/check_new.py\t2 assertion(s), dropped 1: spec amendment 2' GW --lock FEAT-1 tests/check_new.py --reason "spec amendment 2"
expect "a later run shows the change as a note" 0 $'note\t-\tlock of tests/check_new.py changed ' G --range "$BASE...team/FEAT-1"
expect "… with its reason and count" 0 ": spec amendment 2 (1 assertion(s) dropped)" G --range "$BASE...team/FEAT-1"
refuse "… and no lock-broken for the re-locked line" "lock-broken" G --range "$BASE...team/FEAT-1"
printf '    assert new() < 10\n' >> "$T/lw/tests/check_new.py"
expect "adding assertions needs no reason" 0 $'locked\ttests/check_new.py\t3 assertion(s)' GW --lock FEAT-1 tests/check_new.py
expect "… and records no change" 0 "1" jq '.files["tests/check_new.py"].changes | length' "$LOCK"
W checkout -q -- tests/check_new.py
W rm -q tests/check_new.py; W commit -qm gone
expect "deleted locked file → lock-broken … gone" 1 $'lock-broken\ttests/check_new.py\tlocked test file is gone at the tip' G --range "$BASE...team/FEAT-1"
expect "bad ID → 2" 2 "bad item ID" G --lock bad_id tests/check_a.py
expect "missing item folder → 2" 2 "no item folder docs/team/features/FEAT-404/" G --lock FEAT-404 tests/check_a.py
expect "missing file → 2" 2 "no such file" G --lock FEAT-1 tests/nope.py
printf 'x\n' > "$T/outside.py"
expect "a file outside the repository → 2" 2 "is not in the worktree" G --lock FEAT-1 "$T/outside.py"
printf 'def check_side():\n    assert side() == 1\n' > "$T/lw/tests/check_side.py"
expect "a test in another worktree of the repo locks from the main tree, repo-relative" 0 $'locked\ttests/check_side.py\t1 assertion(s)' G --lock FEAT-1 "$T/lw/tests/check_side.py"
rm -f "$T/lw/tests/check_side.py"; jq 'del(.files["tests/check_side.py"])' "$LOCK" > "$T/l.json" && mv "$T/l.json" "$LOCK"
expect "--lock with --range → 2" 2 "cannot be combined with --range" G --lock FEAT-1 tests/check_a.py --range "$BASE.."
expect "--reason without --lock → 2" 2 "--reason goes with --lock only" G --staged --reason x
mkdir -p docs/team/features/FEAT-2
expect "a file with no assertion line still locks, with a note" 0 $'note\tsrc/a.py\tno assertion-looking line' G --lock FEAT-2 src/a.py
rm docs/team/features/FEAT-2/test-lock.json
printf 'def check_dup():\n    assert ok()\n    assert ok()\n' > tests/check_dup.py
expect "duplicate assertions are both locked" 0 "2 assertion(s)" G --lock FEAT-2 tests/check_dup.py
printf 'def check_dup():\n    assert ok()\n' > tests/check_dup.py; git add -A
expect "dropping one of two equal lines → lock-broken" 1 $'lock-broken\ttests/check_dup.py\tassert ok() (locked ' G --staged --item FEAT-2
echo '{' > docs/team/features/FEAT-2/test-lock.json
expect "unreadable lock file → a note, not 2" 0 "unreadable (" G --staged --item FEAT-2
git reset -q --hard; rm -rf tests/check_dup.py docs "$T/before.json" "$T/outside.py"
git worktree remove --force "$T/lw"

expect "unknown revision → 2, not a clean result" 2 "not a clean result" G --range "nope..HEAD"
expect "no range → 2" 2 "not a clean result" G
expect "not a repository → 2" 2 "not a clean result" G --range a..b --root /
echo '{' > .team/profile.json
expect "unreadable profile → 2" 2 "unreadable profile" G --range "$BASE..HEAD"
rm .team/profile.json
expect "no profile → the other checks run, with a note" 0 "no .team/profile.json" G --range "$BASE..$BASE"

echo "diff-guard tests: $pass pass, $failn fail"
[[ $failn == 0 ]]
