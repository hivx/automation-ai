#!/usr/bin/env bash
# read-back.sh — PostToolUse hook (Edit|Write): when a direct item's intake.md is saved, shows its Read-back to the human
# (systemMessage), once per text (ADJ-44). The session is told to say it too, but two of two trial sessions did not, and the
# human sees neither files nor tool output. Never blocks; always exits 0.
# Usage: read-back.sh [--root DIR] < hook.json ; read-back.sh --help
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[[ ${1:-} == --help || ${1:-} == -h ]] && { show_help "$0"; exit 0; }
team_init "$@"
read_input
path="$(input_get '.tool_input.file_path // ""')"
rel="$(rel_path "${path//\\//}")"
[[ $rel =~ ^docs/team/features/([A-Za-z][A-Za-z0-9-]*)/intake\.md$ ]] || exit 0
id="${BASH_REMATCH[1]}"
text="$(python3 -I "$(dirname "${BASH_SOURCE[0]}")/team.py" read-back "$id" --root "$TEAM_ROOT" 2>/dev/null)" || exit 0
[[ -z $text ]] && exit 0
seen="$TEAM_ROOT/.team/session/read-back-$id.sha"
sha="$(printf '%s' "$text" | sha256sum | cut -c1-16)"
[[ -f $seen && $(<"$seen") == "$sha" ]] && exit 0
mkdir -p "${seen%/*}" && printf '%s' "$sha" > "$seen"
jq -nc --arg m "$id read-back (wrong? say so now):
$text" '{systemMessage:$m}'
exit 0
