#!/usr/bin/env bash
# test_team_status.sh — builds a temporary project tree with artifacts and approval marks, checks where `team.py status` puts each feature.
set -uo pipefail
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/.team"; cp "$KIT/templates/project/team/config.json" "$T/.team/config.json"
pass=0; failn=0
F() { mkdir -p "$T/docs/team/features/$1"; printf '%b' "$3" > "$T/docs/team/features/$1/$2"; }
expect() { # expect <ID> <jq expression> <expected value> <description>
  local got; got="$(python3 -I "$KIT/scripts/team.py" status "$1" --json --root "$T" | jq -r ".[0] | $2")"
  if [[ $got == "$3" ]]; then pass=$((pass + 1)); echo "ok   $4 ($got)"; else failn=$((failn + 1)); echo "FAIL $4: want '$3' got '$got'"; fi
}
OK="Approved-by: Lan 2026-11-09\n"
INTAKE_M="# Intake FEAT-001 — Export CSV\n- Playbook: new-feature\n- Size: M\n- Mode: ask\n"
SPEC="# Spec\n\n## Definition of Done\n- x\n"
# Vietnamese labels of older projects, written as UTF-8 bytes so this file stays English: Size, Verdict.
VI_SIZE='C\xe1\xbb\xa1'; VI_VERDICT='Ph\xc3\xa1n quy\xe1\xba\xbft'

F FEAT-001 intake.md "$INTAKE_M"
expect FEAT-001 .stage intaken "intake only → intaken"
expect FEAT-001 .title "Export CSV" "title drops the 'Intake FEAT-001 —' prefix"
expect FEAT-001 .next "/team:analyze FEAT-001" "next after intake"

F FEAT-001 spec.md "$SPEC"
expect FEAT-001 '.status + " " + .gate' "WAITING_FOR_APPROVAL G1_spec" "unapproved spec → waiting on G1"
F FEAT-001 design.md "# Design\n"
expect FEAT-001 '.stage + " " + .status + " " + .gate' "specified WAITING_FOR_APPROVAL G1_spec" "unapproved spec with design.md → still blocked at G1"
expect FEAT-001 '.blocked_later | join(",")' "designed" "records the blocked later artifact"

F FEAT-001 spec.md "$OK$SPEC"
expect FEAT-001 '.stage + " " + .status' "designed READY" "G1 approved, G2b off → designed"
F FEAT-001 plan.md "# Plan\n"; F FEAT-001 tasks.md "- [x] T1 — a\n- [ ] T2 — b\n"
expect FEAT-001 '.status + " " + .gate' "WAITING_FOR_APPROVAL G3_plan" "unapproved plan → waiting on G3"
F FEAT-001 plan.md "$OK# Plan\n"
expect FEAT-001 '.stage + " " + .next' "planned /team:build FEAT-001" "plan approved, open tasks left → planned"
F FEAT-001 tasks.md "- [x] T1 — a\n- [ ] T2 — b BLOCKED: missing secret\n"
expect FEAT-001 .status BLOCKED "task marked BLOCKED → BLOCKED"
F FEAT-001 tasks.md "- [x] T1 — a\n- [x] **T2 — b** (bold)\n"
expect FEAT-001 .stage built "every task ticked (bold T included) → built"
F FEAT-001 acceptance.md "# Acceptance\n$VI_VERDICT: rework\n"
expect FEAT-001 '.stage + " " + .status' "built REWORK" "verdict rework (legacy Vietnamese label) → REWORK"
F FEAT-001 acceptance.md "# Acceptance\nVerdict: accepted\n"
expect FEAT-001 '.status + " " + .gate' "WAITING_FOR_APPROVAL G4_uat" "accepted but unapproved → waiting on G4"
F FEAT-001 acceptance.md "${OK}Verdict: accepted\n"
expect FEAT-001 .next "/team:asbuilt FEAT-001" "G4 approved → asbuilt"
F FEAT-001 asbuilt.md "# As-Built\n"
expect FEAT-001 '.stage' "verified" "asbuilt without Released → verified"
F FEAT-001 asbuilt.md "Approved-by-prod: Lan 2026-11-10\n# As-Built\nReleased: v1.0.0 2026-11-10\n"
expect FEAT-001 '.stage + " " + .status' "released RELEASED" "Released → released"

F BUG-002 intake.md "# Intake BUG-002 — Accent bug\n- Playbook: bug-fix\n- $VI_SIZE: S\n"
expect BUG-002 .next "/team:build BUG-002" "bug-fix after intake (legacy size label) → build"
F BUG-002 spec.md "$SPEC"
expect BUG-002 '.stage + " " + .status' "specified READY" "size S: G1 does not apply"
expect BUG-002 '.gates | join(",")' "G2_arch,G4_uat,G5_prod" "size S: applicable gates exclude G1, G3"
F BUG-002 tasks.md "- [x] T1 — fix\n"
expect BUG-002 .stage built "size S needs no plan.md → built"

F CHG-003 intake.md "# Intake CHG-003 — Cleanup\n- Playbook: refactor\n- Size: M\n"
F CHG-003 spec.md "$OK$SPEC"; F CHG-003 design.md "# Design\n"
expect CHG-003 '.status + " " + .gate' "WAITING_FOR_APPROVAL G2b_design" "refactor always enables G2b"

F REF-005 intake.md "# Intake REF-005 — Remove dead code\n- Playbook: refactor\n- Size: M\n"
expect REF-005 .next "/team:design REF-005 --short" "refactor without spec → design --short"
F REF-005 design.md "$OK# Design\n"
expect REF-005 '.stage + " " + .status' "designed READY" "refactor needs no spec.md (K-47)"
expect REF-005 .next "/team:clean <kind> (playbook refactor)" "refactor designed → clean"
F REF-005 tasks.md "- [x] T1 — clean dead-code\n"
expect REF-005 .stage built "refactor: clean writes tasks.md, no plan.md needed (K-47)"
expect REF-005 .next "/team:verify REF-005" "refactor built → verify"
# right-sized chains (ADJ-36, ADJ-44): quick = the main session, size S = no qa, no As-Built
F BUG-101 intake.md "# Intake BUG-101 — Typo in label\n- Playbook: quick\n- Size: S\n- Mode: decide\n"
expect BUG-101 .next "/team:direct BUG-101" "quick after intake → the main session does it (ADJ-44)"
F BUG-101 tasks.md "- [x] T1 — fix label — files: src/a.py — test: tests/test_a.py — depends: —\n"
expect BUG-101 '.stage + " " + .next' "built Done: branch team/BUG-101 is ready — merge it, or /team:pr BUG-101" "quick ticked → done, no verify/asbuilt"
F BUG-102 intake.md "# Intake BUG-102 — Off by one\n- Playbook: bug-fix\n- Size: S\n- Mode: decide\n"
F BUG-102 tasks.md "- [x] T1 — fix — files: src/a.py — test: tests/test_a.py — depends: —\n"
F BUG-102 acceptance.md "${OK}Verdict: accepted\n"
expect BUG-102 .next "/team:pr BUG-102, then /team:release BUG-102" "size S accepted → pr, no As-Built"
F BUG-006 intake.md "# Intake BUG-006 — Bug\n- Playbook: bug-fix\n- Size: M\n"
F BUG-006 tasks.md "- [x] T1 — reproduction test + fix\n"
expect BUG-006 .stage built "bug-fix size M needs no spec/plan (K-47)"

# ADJ-44: the direct lane — the main session builds size S/M itself; artifacts: intake.md, tasks.md, acceptance.md
D() { F "$1" intake.md "# Intake $1 — Direct\n- Playbook: $2\n- Size: $3\n- Lane: $4\n- Mode: ask\n"; }
D FEAT-060 new-feature M direct
expect FEAT-060 '.lane + " " + .next' "direct /team:direct FEAT-060" "direct lane after intake → /team:direct, no analyze"
expect FEAT-060 '.gates | join(",")' "G4_uat,G5_prod" "direct lane: no spec/arch/design/plan gates"
F FEAT-060 tasks.md "- [x] T1 — a\n- [ ] T2 — b\n"
expect FEAT-060 '.stage + " " + .next' "intaken /team:direct FEAT-060" "direct lane, open slices → /team:direct again"
F FEAT-060 tasks.md "- [x] T1 — a\n- [x] T2 — b\n"
expect FEAT-060 '.stage + " " + .next' "built /team:direct FEAT-060" "direct lane, all slices ticked → review and Try it in /team:direct, no verify"
F FEAT-060 acceptance.md "# Acceptance\nVerdict: rework\n"
expect FEAT-060 '.status + " " + .next' "REWORK /team:direct FEAT-060" "direct lane rework → /team:direct"
F FEAT-060 acceptance.md "# Acceptance\nVerdict: design-defect\n"
expect FEAT-060 '.status + " " + .next' "DESIGN_DEFECT /team:direct FEAT-060" "direct lane: a wrong approach is redone in the same lane"
F FEAT-060 acceptance.md "# Acceptance\nVerdict: accepted\n"
expect FEAT-060 '.status + " " + .gate' "WAITING_FOR_APPROVAL G4_uat" "direct lane still waits on G4 when it is enabled"
expect FEAT-060 .next "Try it (docs/team/features/FEAT-060/acceptance.md), then say merge; or add \`Approved-by: <name> <YYYY-MM-DD>\` there for /team:pr FEAT-060" "direct lane G4: one answer is enough, the word or the line"
F FEAT-060 acceptance.md "${OK}Verdict: accepted\n"
expect FEAT-060 .next "/team:pr FEAT-060, then /team:release FEAT-060" "direct lane accepted → pr, no As-Built even at size M"
F FEAT-060 tasks.md "- [ ] T1 — a BLOCKED: no key\n"; rm -f "$T/docs/team/features/FEAT-060/acceptance.md"
expect FEAT-060 .next "Unblock docs/team/features/FEAT-060/tasks.md (T1), then /team:direct FEAT-060" "direct lane blocked → resume with /team:direct"
D CHG-061 change-request M direct; expect CHG-061 .next "/team:direct CHG-061" "direct change request → /team:direct"
D BUG-062 bug-fix S direct; expect BUG-062 .next "/team:direct BUG-062" "direct bug-fix → /team:direct"
D BUG-063 hotfix S direct; expect BUG-063 .next "/team:direct BUG-063" "direct hotfix → /team:direct"
D FEAT-064 new-feature L direct; expect FEAT-064 '.lane + " " + .next' "team /team:analyze FEAT-064" "size L never goes direct"
D FEAT-065 data-migration M direct; expect FEAT-065 .lane "team" "a playbook outside the direct list stays with the team"
D FEAT-066 new-feature M team; expect FEAT-066 '.lane + " " + .next' "team /team:analyze FEAT-066" "Lane: team → the team chain"
expect BUG-102 '.lane' "team" "no Lane line (older item) → the team chain"
# ADJ-44: a change request in the team lane has its own delta spec and, at size M, no design stage
D CHG-067 change-request M team; expect CHG-067 .next "/team:analyze CHG-067" "team change request → analyze its delta spec"
F CHG-067 spec.md "$OK$SPEC"; expect CHG-067 .next "/team:plan CHG-067" "team change request M: spec → plan"

jq '.gates.G1_spec=false' "$T/.team/config.json" > "$T/c" && mv "$T/c" "$T/.team/config.json"
F FEAT-004 intake.md "$INTAKE_M"; F FEAT-004 spec.md "$SPEC"
expect FEAT-004 '.stage + " " + .status' "specified READY" "gate disabled in config does not block"
F FEAT-005 intake.md "$INTAKE_M"; F FEAT-005 questions.md "1. ?\n"
expect FEAT-005 .status WAITING_FOR_ANSWER "questions.md without spec → waiting for an answer"

out="$(python3 -I "$KIT/scripts/team.py" status --root "$T")"
if grep -q "Waiting on the human: approve G2b_design" <<<"$out"; then pass=$((pass + 1)); echo "ok   table has a 'Waiting on the human' line"; else failn=$((failn + 1)); echo "FAIL table lacks the waiting line"; fi
# wave: parallel dispatch across features, capped by limits.headcount; overlapping builds wait
W="$(mktemp -d)"; mkdir -p "$W/.team"
jq '.limits.headcount={"analyst":2,"tech-lead":2,"dev":5,"reviewer":4}' "$KIT/templates/project/team/config.json" > "$W/.team/config.json"
G() { mkdir -p "$W/docs/team/features/$1"; printf '%b' "$3" > "$W/docs/team/features/$1/$2"; }
for i in 1 2 3; do G FEAT-01$i intake.md "$INTAKE_M"; done
for i in 4 5 6; do G FEAT-01$i intake.md "$INTAKE_M"; G FEAT-01$i spec.md "$OK$SPEC"; G FEAT-01$i design.md "$OK# d\n"; G FEAT-01$i plan.md "$OK# p\n"; done
G FEAT-014 tasks.md "- [ ] T1 — a — files: src/a.py, src/b.py — test: t — depends: —\n"
G FEAT-015 tasks.md "- [ ] T1 — a — files: src/b.py — test: t — depends: —\n"
G FEAT-016 tasks.md "- [ ] T1 — a — files: src/c.py — test: t — depends: —\n"
G FEAT-017 intake.md "$INTAKE_M"; G FEAT-017 spec.md "$SPEC"
wj="$(python3 -I "$KIT/scripts/team.py" wave --json --root "$W")"; rm -rf "$W"
wexp() { local got; got="$(jq -r "$1" <<<"$wj")"
  if [[ $got == "$2" ]]; then pass=$((pass + 1)); echo "ok   $3 ($got)"; else failn=$((failn + 1)); echo "FAIL $3: want '$2' got '$got'"; fi; }
wexp '[.dispatch[] | select(.role=="analyst") | .id] | join(",")' "FEAT-011,FEAT-012" "wave: 2 analysts take 2 features at once"
wexp '[.held[] | select(.id=="FEAT-013") | .reason] | join("")' "headcount analyst=2 in use" "wave: 3rd analyze waits for a free analyst"
wexp '[.dispatch[] | select(.skill=="build") | .id] | join(",")' "FEAT-014,FEAT-016" "wave: file-disjoint builds run together"
wexp '[.dispatch[] | select(.id=="FEAT-014") | .files[]] | join(",") | contains("src/b.py")' true "wave: --json names the files of a build (team-runner)"
wexp '[.held[] | select(.id=="FEAT-015") | .reason] | join("")' "shares files with work in this wave: src/b.py" "wave: build sharing a file waits"
wexp '[.dispatch[] | select(.skill=="build") | .devs] | join(",")' "2,2" "wave: team-wide 5 devs split between 2 builds"
wexp '[.held[] | select(.id=="FEAT-017") | .reason] | join("")' "WAITING_FOR_APPROVAL" "wave: a feature at a gate is not dispatched"
wexp '.headcount.designer // "default"' "default" "wave: roles without headcount default to 1"
# wave: direct items go to one dev each; they share the dev headcount and the file rule with builds
W="$(mktemp -d)"; mkdir -p "$W/.team"; jq '.limits.headcount={"dev":3,"tech-lead":2}' "$KIT/templates/project/team/config.json" > "$W/.team/config.json"
dd() { G "$1" intake.md "# Intake $1 — x\n- Playbook: new-feature\n- Size: S\n- Lane: direct\n"; [[ -z ${2:-} ]] || G "$1" tasks.md "- [ ] T1 — a — files: $2 — test: t — depends: —\n"; }
dd FEAT-071 src/a.py; dd FEAT-072 src/a.py; dd FEAT-073 src/b.py; dd FEAT-074
G FEAT-075 intake.md "$INTAKE_M"; G FEAT-075 spec.md "$OK$SPEC"; G FEAT-075 plan.md "$OK# p\n"; G FEAT-075 tasks.md "- [ ] T1 — a — files: src/z.py — test: t — depends: —\n"
wj="$(python3 -I "$KIT/scripts/team.py" wave --json --root "$W")"; rm -rf "$W"
wexp '[.dispatch[] | select(.skill=="direct") | .id + ":" + .role] | join(",")' "FEAT-071:dev,FEAT-073:dev" "wave: direct items with disjoint files go to one dev each"
wexp '[.held[] | select(.id=="FEAT-072") | .reason] | join("")' "shares files with work in this wave: src/a.py" "wave: a direct item sharing a file waits"
wexp '[.held[] | select(.id=="FEAT-074") | .reason] | join("")' "no tasks.md yet (read-back first)" "wave: a direct item without slices is a team-leader step"
wexp '[.dispatch[] | select(.skill=="build") | .devs] | join(",")' "1" "wave: builds get the devs the direct items leave"

# metrics: SubagentStop repeats one agent's row each time an agent it called stops; only the last row counts
M="$(mktemp -d)"; mkdir -p "$M/docs/team/metrics"
for d in 10 20 30; do printf '{"agent":"team:tech-lead","agent_id":"a1","size":"M","duration_s":%s,"result":"done"}\n' "$d"; done > "$M/docs/team/metrics/runs.jsonl"
printf '{"agent":"team:dev","agent_id":"a2","size":"M","duration_s":5,"result":"done"}\n' >> "$M/docs/team/metrics/runs.jsonl"
wj="$(python3 -I "$KIT/scripts/team.py" metrics --json --root "$M")"; rm -rf "$M"
wexp '.[] | select(.subject=="agent:team:tech-lead") | "\(.calls) \(.median_duration_s)"' "1 30" "metrics: repeated rows of one agent_id count once, last row kept"

# ADJ-43: a size-M new-feature goes from the spec straight to the plan (the plan carries the design)
F FEAT-031 intake.md "# Intake FEAT-031 — Small change\n- Playbook: new-feature\n- Size: M\n"; F FEAT-031 spec.md "$OK$SPEC"
expect FEAT-031 .next "/team:plan FEAT-031" "size M new-feature: spec → plan, no design stage (ADJ-43)"
F FEAT-032 intake.md "# Intake FEAT-032 — Migration\n- Playbook: data-migration\n- Size: M\n"; F FEAT-032 spec.md "$OK$SPEC"
expect FEAT-032 .next "/team:design FEAT-032" "size M data-migration keeps its design step"

# ADJ-43: an accepted feature whose code is already in the main tree's branch is DELIVERED, not pending
G="$(mktemp -d)"; mkdir -p "$G/.team"; cp "$KIT/templates/project/team/config.json" "$G/.team/config.json"
gf() { mkdir -p "$G/docs/team/features/$1"; printf '%b' "$3" > "$G/docs/team/features/$1/$2"; }
gx() { local got; got="$(python3 -I "$KIT/scripts/team.py" status "$1" --json --root "$G" | jq -r ".[0] | $2")"
  if [[ $got == "$3" ]]; then pass=$((pass + 1)); echo "ok   $4 ($got)"; else failn=$((failn + 1)); echo "FAIL $4: want '$3' got '$got'"; fi; }
for id in FEAT-040 FEAT-041 FEAT-042; do
  gf $id intake.md "# Intake $id — Done\n- Playbook: new-feature\n- Size: M\n"; gf $id spec.md "$OK$SPEC"; gf $id plan.md "$OK# Plan\n"
  gf $id tasks.md "- [x] T1 — a\n"; gf $id acceptance.md "$OK# Acceptance\nVerdict: accepted\n"
done
gc() { git -C "$G" -c user.name=t -c user.email=t@t "$@" >/dev/null 2>&1; }
gc init -q -b main; gc add -A; gc commit -q -m "docs(team): artifacts"
gc commit -q --allow-empty -m "feat(export): write the CSV (FEAT-040)"
gc switch -q -c team/FEAT-041; gc commit -q --allow-empty -m "feat(export): add a column (FEAT-041)"; gc switch -q main
gx FEAT-040 '.status + " " + .delivered_in' "DELIVERED main" "accepted, branch gone, its code commit in main → DELIVERED"
gx FEAT-041 .status READY "accepted, team/FEAT-041 not merged into main → still READY (pr/release)"
gc merge -q --no-ff -m "merge: team/FEAT-041 into main" team/FEAT-041
gx FEAT-041 .status DELIVERED "team/FEAT-041 merged into main → DELIVERED"
gx FEAT-042 .status READY "accepted, no code commit anywhere → not DELIVERED"
gf FEAT-043 intake.md "# Intake FEAT-043 — D\n- Playbook: new-feature\n- Size: S\n- Lane: direct\n"; gf FEAT-043 tasks.md "- [x] T1 — a\n"; gf FEAT-043 acceptance.md "# A\nVerdict: accepted\n"
gx FEAT-043 '.status + " " + .gate' "WAITING_FOR_APPROVAL G4_uat" "direct, accepted, not merged → waits on G4"
gc commit -q --allow-empty -m "feat(x): y (FEAT-043)"
gx FEAT-043 .status DELIVERED "direct: the human merged it, that is the G4 approval → DELIVERED"
gf BUG-044 intake.md "# Intake BUG-044 — Q\n- Playbook: quick\n- Size: S\n"; gf BUG-044 tasks.md "- [x] T1 — a\n"
gc commit -q --allow-empty -m "fix(x): y (BUG-044)"
gx BUG-044 .status DELIVERED "quick, ticked and merged → DELIVERED"
bj="$(python3 -I "$KIT/scripts/team.py" status --brief --root "$G")"; rm -rf "$G"
if grep -q "^team: delivered 4: BUG-044, FEAT-040, FEAT-041, FEAT-043$" <<<"$bj" && ! grep -q "FEAT-040 ·" <<<"$bj"; then pass=$((pass + 1)); echo "ok   --brief folds delivered items into one line"
else failn=$((failn + 1)); echo "FAIL --brief folds delivered items: $bj"; fi

# Superseded research (K-116): a topic cached at several versions is listed by `docs` with no ID and pointed to by status.
mkdir -p "$T/docs/team/research"
for f in lib-x@1.9.0 lib-x@1.10.2 lib-y@2.0.0; do echo "# $f" > "$T/docs/team/research/$f.md"; done
dj="$(python3 -I "$KIT/scripts/team.py" docs --root "$T")"
if grep -q 'lib-x: 2 versions → keep lib-x@1.10.2.md; `git rm` lib-x@1.9.0.md' <<<"$dj" && ! grep -q "lib-y" <<<"$dj"; then
  pass=$((pass + 1)); echo "ok   docs: superseded research version listed (numeric version order)"
else failn=$((failn + 1)); echo "FAIL docs superseded research: $dj"; fi
if python3 -I "$KIT/scripts/team.py" status --root "$T" | grep -q "^Superseded research: 1 topic(s)"; then
  pass=$((pass + 1)); echo "ok   status points to superseded research"
else failn=$((failn + 1)); echo "FAIL status superseded research line"; fi
if ! python3 -I "$KIT/scripts/team.py" docs FEAT-001 --root "$T" | grep -q "lib-x"; then
  pass=$((pass + 1)); echo "ok   docs <ID> stays per item (no project cache lines)"
else failn=$((failn + 1)); echo "FAIL docs <ID> showed project cache lines"; fi

# Spec form (K-118): checked by script, before G1 or the first slice.
dk() { # dk <ID> <expected grep pattern | !pattern> <description>
  local got; got="$(python3 -I "$KIT/scripts/team.py" docs "$1" --root "$T")"
  if [[ $2 == !* ]]; then ! grep -q -- "${2#!}" <<<"$got"; else grep -q -- "$2" <<<"$got"; fi \
    && { pass=$((pass + 1)); echo "ok   $3"; } || { failn=$((failn + 1)); echo "FAIL $3: $got"; }
}
F FEAT-090 intake.md "$(cat "$KIT/templates/artifacts/intake.md")"
dk FEAT-090 '!spec ' "spec form: a team-lane intake with the template's criteria row is not flagged"
F FEAT-091 intake.md "# Intake FEAT-091\n- Playbook: new-feature\n- Size: S\n- Lane: direct\n\n## Criteria\n| ID | Criterion | From | How to check |\n|---|---|---|---|\n| AC-1 | total shown | \"show the total\" | test_total |\n| AC-2 | rounding TBD | | — |\n"
dk FEAT-091 'intake.md: no From quote in AC-2; no How to check in AC-2; TBD/??? 1 time(s)' "spec form: direct intake row without From, How to check, with TBD"
F FEAT-092 spec.md "# Spec\n\n## Read-back\n- You asked: x\n\n| ID | Criterion | How to check |\n|---|---|---|\n| AC-1 | a | test_a |\n\n## Definition of Done\n- x\n"
dk FEAT-092 '!spec ' "spec form: a 3-column table (older specs) needs no From"
F FEAT-093 spec.md "# Spec\n\n| ID | Criterion | From | How to check |\n|---|---|---|---|\n| AC-1 | a | \"x\" | test_a |\n"
dk FEAT-093 'spec.md: no Read-back section; no Definition of Done section' "spec form: spec.md without Read-back and DoD"
F FEAT-093 acceptance.md "Verdict: accepted\n"
dk FEAT-093 '!spec ' "spec form: not checked once the item is accepted"
F FEAT-094 test-lock.json '{"item": "FEAT-094", "files": {}}'
dk FEAT-094 '!stray' "lean docs: test-lock.json (diff-guard --lock) is an allowed artifact"

echo "test_team_status: $pass passed, $failn failed"
(( failn == 0 ))
