#!/usr/bin/env bash
# explore-cache.sh — caches exploration results keyed by a directory hash.
# Hash = sha256 of the list (path + content sha256) of every file in `git ls-files <dir>`.
# Looks up docs/team/explore/<slug>.md (slug = dir, '/' → '-'): header line `hash: <h>` matches → HIT, differs/missing → MISS.
# Prints: `HIT <path>` | `MISS <path> <hash>`; --hash prints only the hash (for the header of a new cache file).
# On MISS the caller is about to write one more file, so the cache is kept under memory.explore_cache_max_files
# (default 50): the oldest other files (age = last commit; uncommitted = newest) are deleted, listed on stderr as
# `PRUNED …`. Git history keeps them; the next docs commit records the deletion.
# Usage: explore-cache.sh [--root DIR] [--hash] <dir> ; explore-cache.sh --help
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[[ ${1:-} == --help || ${1:-} == -h ]] && { show_help "$0"; exit 0; }
team_init "$@"
only_hash=0; dir=""
while (( $# )); do case "$1" in --root) shift 2 ;; --hash) only_hash=1; shift ;; *) dir="$1"; shift ;; esac; done
[[ -n $dir ]] || { echo "explore-cache.sh: missing <dir>" >&2; exit 64; }
cd "$TEAM_ROOT" || exit 1
dir="${dir%/}"
h="$(git ls-files -z -- "$dir" | sort -z | xargs -0 -r sha256sum | sha256sum | cut -c1-16)"
(( only_hash )) && { echo "$h"; exit 0; }
slug="$(tr '/' '-' <<<"$dir")"; [[ $slug == . ]] && slug=root
cache="docs/team/explore/$slug.md"
if [[ -f $cache ]] && grep -qx "hash: $h" <(head -n 10 "$cache"); then echo "HIT $cache"; exit 0; fi
echo "MISS $cache $h"

max="$(config_get '.memory.explore_cache_max_files')"; max="${max:-50}"
[[ $max =~ ^[0-9]+$ ]] && (( max > 0 )) || exit 0
others=()
for f in docs/team/explore/*.md; do [[ -f $f && $f != "$cache" ]] && others+=("$f"); done
(( ${#others[@]} >= max )) || exit 0
now="$(date +%s)"
# newest commit first: the first time a path appears is its last commit time
declare -A committed=()
while IFS= read -r line; do
  if [[ $line == @* ]]; then ts="${line#@}"; elif [[ -n $line && -z ${committed[$line]:-} ]]; then committed[$line]="$ts"; fi
done < <(git log --format='@%ct' --name-only -- docs/team/explore 2>/dev/null)
mapfile -t oldest < <(for f in "${others[@]}"; do printf '%s\t%s\n' "${committed[$f]:-$now}" "$f"; done \
  | sort -n | head -n $(( ${#others[@]} - max + 1 )) | cut -f2)
(( ${#oldest[@]} )) || exit 0
rm -f -- "${oldest[@]}"
echo "PRUNED ${#oldest[@]} oldest explore cache file(s) (memory.explore_cache_max_files=$max; git keeps them): ${oldest[*]}" >&2
exit 0
