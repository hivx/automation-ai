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

expect "unknown revision → 2, not a clean result" 2 "not a clean result" G --range "nope..HEAD"
expect "no range → 2" 2 "not a clean result" G
expect "not a repository → 2" 2 "not a clean result" G --range a..b --root /
echo '{' > .team/profile.json
expect "unreadable profile → 2" 2 "unreadable profile" G --range "$BASE..HEAD"
rm .team/profile.json
expect "no profile → the other checks run, with a note" 0 "no .team/profile.json" G --range "$BASE..$BASE"

echo "diff-guard tests: $pass pass, $failn fail"
[[ $failn == 0 ]]
