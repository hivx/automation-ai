#!/usr/bin/env bash
# test_install_local.sh — a local install (no marketplace) must carry every kit file its skills and agents point to.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
pass=0; failn=0
ok() { if [[ $2 == 0 ]]; then pass=$((pass + 1)); echo "ok   $1"; else failn=$((failn + 1)); echo "FAIL $1 ${3:-}"; fi; }
git -C "$T" init -q -b main
bash "$KIT/scripts/install-local.sh" "$T" >/dev/null 2>&1; ok "install-local exits 0" $?
TK="$T/.claude/team-kit"
test -f "$TK/workflows/README.md" -a -f "$TK/workflows/batch/build-all-tasks.md"; ok "playbooks are copied" $?
left="$(grep -rlE '<kit>/skills/[a-z<]' "$T/.claude/skills" "$T/.claude/agents" | head -3)"
test -z "$left"; ok "no <kit>/skills/<name> path is left (skills live in .claude/skills/team-<name>)" $? "$left"
grep -q '<kit>/../skills/team-verify/references/try-it.md' "$T/.claude/skills/team-direct/SKILL.md"; ok "direct points to the renamed verify skill" $?
missing=""
while IFS= read -r p; do [[ -e $TK/$p ]] || missing+=" $p"; done < <(grep -rhoE '<kit>/[A-Za-z0-9_./-]+' "$T/.claude/skills" "$T/.claude/agents" | sed -E 's#^<kit>/##; s#[.,:;)]+$##' | grep -E '\.(md|py|sh|json|tmpl)$' | grep -vE '^(docs/kit-issues\.md|\.claude-plugin/)' | sort -u)  # those two exist only in the kit repo
test -z "$missing"; ok "every <kit>/ file named in skills and agents exists" $? "$missing"
mkdir -p "$T/docs/team/features/FEAT-001"; cp "$KIT/templates/project/team/config.json" "$T/.team/config.json"
printf '# Intake FEAT-001 — X\n- Playbook: new-feature\n- Size: L\n- Lane: team\n' > "$T/docs/team/features/FEAT-001/intake.md"
got="$(python3 -I "$TK/scripts/team.py" wave --json --root "$T" | jq -r '.dispatch[0].role')"
test "$got" = analyst; ok "wave reads the role of a renamed skill" $? "(got $got)"
echo "test_install_local: $pass passed, $failn failed"
(( failn == 0 ))
