#!/usr/bin/env bash
# test_explore_cache.sh — explore-cache.sh: HIT/MISS by directory hash, and the cap memory.explore_cache_max_files on MISS.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
pass=0; failn=0
ok() { pass=$((pass + 1)); echo "ok   $1"; }
bad() { failn=$((failn + 1)); echo "FAIL $1"; }
EC() { bash "$KIT/scripts/explore-cache.sh" --root "$T" "$@"; }

cd "$T" && git init -q && git config user.email t@t && git config user.name t
mkdir -p .team src/a docs/team/explore
jq '.memory.explore_cache_max_files = 3' "$KIT/templates/project/team/config.json" > .team/config.json
echo 'x = 1' > src/a/m.py; git add -A && git commit -qm init

out="$(EC src/a)"
[[ $out == "MISS docs/team/explore/src-a.md "* ]] && ok "no cache file → MISS with the path and hash" || bad "MISS: $out"
h="$(EC --hash src/a)"
printf '# Explore src/a\nhash: %s\n' "$h" > docs/team/explore/src-a.md
[[ "$(EC src/a)" == "HIT docs/team/explore/src-a.md" ]] && ok "hash line matches → HIT" || bad "HIT: $(EC src/a)"
echo 'x = 2' > src/a/m.py; git commit -qam change
[[ "$(EC src/a)" == MISS* ]] && ok "directory changed → MISS" || bad "stale hash: $(EC src/a)"

# Cap 3: two old committed files, one newer committed, one uncommitted; the looked-up slug's own file is never pruned.
for n in old1 old2; do echo "# $n" > "docs/team/explore/$n.md"; done
git add -A && GIT_COMMITTER_DATE='2026-01-01T00:00:00' git commit -qm old --date '2026-01-01T00:00:00'
echo "# mid" > docs/team/explore/mid.md; git add -A && git commit -qm mid
echo "# new" > docs/team/explore/new.md
err="$(EC src/a 2>&1 >/dev/null)"
left="$(cd docs/team/explore && ls | sort | paste -sd' ')"
[[ $left == "mid.md new.md src-a.md" ]] && ok "MISS at the cap deletes the oldest by last commit ($left)" || bad "prune left: $left"
[[ $err == "PRUNED 2 oldest explore cache file(s)"* ]] && ok "deletions listed on stderr" || bad "stderr: $err"
[[ "$(EC src/a 2>&1 >/dev/null)" == "" ]] && ok "under the cap → nothing deleted" || bad "second run pruned"
jq '.memory.explore_cache_max_files = 0' "$KIT/templates/project/team/config.json" > .team/config.json
echo "# extra" > docs/team/explore/extra.md
EC src/a >/dev/null 2>&1; [[ -f docs/team/explore/extra.md ]] && ok "cap 0 → no pruning" || bad "cap 0 pruned"

echo "test_explore_cache: $pass passed, $failn failed"
(( failn == 0 ))
