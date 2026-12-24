#!/usr/bin/env bash
# protect-branch.sh — GitHub ruleset for one branch: the required checks must pass, no force-push, no deletion and
#   (unless --no-pr) changes only through a pull request. It applies to admins too. Only the server can enforce this:
#   the kit's hooks remind (STD-CI-2, STD-GIT-3, STD-GIT-4). Called by /team:ci protect.
# Without --apply it only prints the plan. It adds the ruleset "team-protect: <branch>" beside any existing rule and
#   never edits or removes one: a ruleset of that name already there is reported and left as it is.
# Usage: protect-branch.sh [--root DIR] [--branch B] [--check NAME]... [--no-pr] [--apply]
#   --branch  default: base_branch of .team/config.json     --check  default: check (the job of team-ci.yml)
# Exit: 0 planned, applied or already there; 1 error; 3 a required check never ran on the branch (push the workflow first).
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
die() { echo "protect-branch: $2" >&2; exit "$1"; }

branch="" root=() checks=() pr=1 apply=0
while (( $# )); do
  case "$1" in
    --help|-h) show_help "$0"; exit 0 ;;
    --root|--branch|--check)
      [[ -n ${2:-} ]] || die 1 "$1 needs a value"
      case "$1" in --root) root=(--root "$2") ;; --branch) branch="$2" ;; --check) checks+=("$2") ;; esac
      shift 2 ;;
    --no-pr) pr=0; shift ;;
    --apply) apply=1; shift ;;
    *) die 1 "unknown argument: $1 (see --help)" ;;
  esac
done
team_init ${root[@]+"${root[@]}"}
cd "$TEAM_ROOT" || die 1 "no such directory: $TEAM_ROOT"
[[ -n $branch ]] || branch="$(config_get '.base_branch')"
[[ -n $branch ]] || die 1 "no branch: set base_branch in .team/config.json or pass --branch"
(( ${#checks[@]} )) || checks=(check)
name="team-protect: $branch"

repo="$(gh repo view --json nameWithOwner --jq .nameWithOwner)" || die 1 "gh cannot read the GitHub repo of this directory"
rulesets="$(gh api "repos/$repo/rulesets?per_page=100")" \
  || die 1 "cannot read rulesets (a private repo needs a paid GitHub plan for them); set the protection by hand in Settings"
existing="$(jq -r --arg n "$name" '.[] | select(.name == $n) | "id \(.id), enforcement \(.enforcement)"' <<<"$rulesets")"
if [[ -n $existing ]]; then
  echo "protect-branch: ruleset \"$name\" already exists on $repo ($existing); left as it is"
  exit 0
fi

# A required check that never reports locks the branch for everyone, so each one must have run on the branch head.
# The app id is kept with it: a status of the same name from another source does not count.
runs="$(gh api "repos/$repo/commits/$(jq -rn --arg b "$branch" '$b|@uri')/check-runs?per_page=100")" \
  || die 1 "cannot read the check runs of $branch on $repo (is the branch pushed?)"
required='[]'
for c in "${checks[@]}"; do
  app="$(jq -r --arg c "$c" '[.check_runs[] | select(.name == $c) | .app.id][0] // empty' <<<"$runs")"
  [[ -n $app ]] || die 3 "check \"$c\" has not run on the head of $branch; push the CI workflow to $branch, let it finish, then run this again. Checks seen: $(jq -r '[.check_runs[].name] | unique | join(", ")' <<<"$runs")"
  required="$(jq -c --arg c "$c" --argjson a "$app" '. + [{context: $c, integration_id: $a}]' <<<"$required")"
done

payload="$(jq -n --arg n "$name" --arg ref "refs/heads/$branch" --argjson checks "$required" --argjson pr "$pr" '{
  name: $n, target: "branch", enforcement: "active", bypass_actors: [],
  conditions: {ref_name: {include: [$ref], exclude: []}},
  rules: ([{type: "deletion"}, {type: "non_fast_forward"},
    {type: "required_status_checks", parameters: {strict_required_status_checks_policy: false, required_status_checks: $checks}}]
    + (if $pr == 1 then [{type: "pull_request", parameters: {required_approving_review_count: 0,
        dismiss_stale_reviews_on_push: false, require_code_owner_review: false, require_last_push_approval: false,
        required_review_thread_resolution: false}}] else [] end))}')"

echo "$repo, branch $branch: required checks: $(IFS=,; echo "${checks[*]}"); no force-push; no deletion; $( ((pr)) && echo "changes only through a pull request" || echo "direct push allowed once the checks passed on that commit"); admins included"
if (( ! apply )); then echo "protect-branch: plan only, nothing changed; add --apply to switch it on"; exit 0; fi
id="$(gh api -X POST "repos/$repo/rulesets" --input - --jq .id <<<"$payload")" || die 1 "GitHub refused the ruleset; nothing changed"
state="$(gh api "repos/$repo/rulesets/$id" --jq '"\(.enforcement): \([.rules[].type] | join(", "))"')" || die 1 "ruleset $id created but cannot be read back"
[[ $state == active:* ]] || die 1 "ruleset $id is not active ($state)"
echo "protect-branch: ruleset $id $state"
echo "undo: gh api -X DELETE repos/$repo/rulesets/$id"
