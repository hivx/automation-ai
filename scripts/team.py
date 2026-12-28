#!/usr/bin/env python3
"""team.py — team state computed from the artifacts (standard library only). No stored pointer.

Subcommands:
  status [<ID>] [--brief] [--waiting]   stage table per feature + "Waiting on the human" lines
  next <ID>                             the next skill command
  wave                                  the features the team-leader can dispatch together now, one agent per
                                        feature, capped by limits.headcount[role] (max_parallel_dev for dev);
                                        items whose tasks.md `files:` overlap go one at a time; a direct-lane item
                                        with slices takes one dev; each build gets its share of the remaining
                                        team-wide dev and reviewer headcount
  docs [<ID>...]                        lean docs (ADJ-41): stray files in docs/team/features/<ID>/, artifacts over
                                        their KB budget (limits.doc_kb), criteria over limits.max_criteria, journal
                                        size, spec form (every AC with From and How to check, no TBD, Read-back
                                        and DoD in spec.md; K-118); with no ID, also research topics cached at
                                        several versions (K-116);
                                        exit 1 when any problem
  docs --path P [--bytes N]             may P be written with N bytes? prints the rule, exit 1 if not
  docs --hook                           the same for the PreToolUse Write/Edit JSON on stdin (protect.sh)
  read-back <ID>                        the Read-back block of a direct item (hook read-back.sh); exit 1 when none
  metrics                               aggregate docs/team/metrics/runs.jsonl by agent/skill/size
  scorecard                             write docs/team/metrics/scorecard.json
  log [<ID>...] [--since D] [--until D] [--days N]
                                        what the team did, by date: one line per item per day from the journals (the
                                        index; the journal is the detail); default the last 7 days; with IDs: when
                                        each started, all dates
Session lanes (several Claude sessions on one project; rules: handbook/sessions.md):
  claim <ID> [--stage S --agent A] [--task T<N> --files F...] [--wait SEC] [--take-over]
                                        record that this session works on <ID> (and holds these files or @resources);
                                        exit 3 CONFLICT = another live session holds <ID>; exit 4 BUSY = it holds a file
  release [<ID>] [--task T<N>] [--files [F...]] [--all]
                                        drop task files / named files / all files of <ID> / <ID> / everything
  sessions [--others] [--open --transcript P]   live sessions, their items and held files (--open registers this one)
  new-id <FEAT|BUG|CHG|...>             next free ID, created atomically and claimed for this session
  busy <path> [--claim]                 exit 4 when another live session holds <path> (hooks); --claim records a
                                        main-tree edit for 30 min
Common flags: --root DIR (default $CLAUDE_PROJECT_DIR or the current directory; inside an item worktree, the main tree), --json,
  --session SID (default $CLAUDE_CODE_SESSION_ID).

Stages (SPEC §4): intaken → specified → [researched] → [architected] → [designed] → planned
→ built → verified → released. An enabled gate without `Approved-by:` (G5: `Approved-by-prod:`) blocks
EVERY later stage, even when later artifacts already exist. Size S skips G1, G3 (ADJ-09); a direct-lane item
(intake `Lane: direct`, size S/M, ADJ-44) has no spec/plan artifacts and keeps only G4 and G5;
the refactor and data-migration playbooks always enable G2b (ADJ-16).
Intake labels are read in English (`Size:`, `Mode:`, `Verdict:`) and, for older projects, in Vietnamese.
"""
import datetime
import json
import os
import re
import statistics
import subprocess
import sys
import time

try:
    import fcntl
except ImportError:  # no flock on this platform: claims still work, without the cross-process lock
    fcntl = None

ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*-[A-Za-z0-9-]+$")
APPROVED = re.compile(r"^\s*(?:[-*]\s*)?\**Approved-by\**\s*:\s*\**\s*(\S.*?\d{4}-\d{2}-\d{2}.*)$", re.M)
APPROVED_PROD = re.compile(r"^\s*(?:[-*]\s*)?\**Approved-by-prod\**\s*:\s*\**\s*(\S.*?\d{4}-\d{2}-\d{2}.*)$", re.M)
TASK = re.compile(r"^\s*-\s*\[( |x|X)\]\s*[*_`]*(T\d+)\b(.*)$", re.M)
# Vietnamese labels of pre-English projects, still accepted when reading (escaped: scripts stay English).
LEGACY_INTAKE = "ti\u1ebfp nh\u1eadn"                            # title prefix "intake"
LEGACY_REQUEST = ("Y\u00eau c\u1ea7u", "Y\u00eau c\u1ea7u g\u1ed1c")      # "Request", "Original request"
LEGACY_SIZE, LEGACY_MODE = "c\u1ee1", "ch\u1ebf \u0111\u1ed9"          # "Size", "Mode"
VI_READ_BACK = "\u0110\u1ecdc l\u1ea1i y\u00eau c\u1ea7u"            # heading of the Vietnamese intake template
LEGACY_VERDICT = "ph\u00e1n quy\u1ebft"                          # "Verdict"


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def kit_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def config(root):
    cfg = load_json(os.path.join(root, ".team", "config.json"), None)
    if cfg is None:
        cfg = load_json(os.path.join(kit_dir(), "templates", "project", "team", "config.json"), {})
    return cfg


def header(text, n=20):
    return "\n".join((text or "").split("\n")[:n])


def approved(text, prod=False):
    return bool((APPROVED_PROD if prod else APPROVED).search(header(text)))


def field(text, *names):
    for name in names:
        m = re.search(rf"(?im)^\s*(?:[-*]\s*)?\**{name}\**\s*:\s*\**\s*([^\n]+)", text or "")
        if m:
            return m.group(1).strip().strip("*").strip()
    return ""


def title_of(fid, intake, spec):
    for text in (intake, spec):
        m = re.search(r"(?m)^#\s+(.+)$", text or "")
        if m:
            t = m.group(1).strip()
            t = re.sub(rf"(?i)^(intake|spec|{LEGACY_INTAKE})\s*[:\-—]?\s*", "", t)
            t = re.sub(rf"^{re.escape(fid)}\s*[—–:\-]?\s*", "", t).strip()
            if t and t != fid:
                return t
    req = field(intake, LEGACY_REQUEST[0], "Request", LEGACY_REQUEST[1])
    return req.strip('"“”') or "—"


GATES = [("specified", "G1_spec", "spec.md"), ("architected", "G2_arch", "arch-impact.md"),
         ("designed", "G2b_design", "design.md"), ("planned", "G3_plan", "plan.md"),
         ("verified", "G4_uat", "acceptance.md")]


# Lean docs (ADJ-41): a feature folder holds only these artifacts, each under a byte budget. Anything else is a copy
# of git, a ruling or a note: it belongs in a return message, a journal line or an in-place edit of its artifact.
DOC_FILES = {"intake.md": "intake", "questions.md": "questions", "spec.md": "spec", "research.md": "research",
             "arch-impact.md": "arch-impact", "design.md": "design", "plan.md": "plan", "tasks.md": "tasks",
             "acceptance.md": "acceptance", "asbuilt.md": "asbuilt", "pr-body.md": "pr-body",
             "test-lock.json": "test-lock"}
DOC_PATTERNS = [(re.compile(r"^review-\d+\.md$"), "review"), (re.compile(r"^source-[\w.-]+$"), "source")]
DOC_KB = {"intake": 8, "questions": 6, "spec": {"S": 6, "M": 15, "L": 25}, "research": 20, "arch-impact": 15,
          "design": {"S": 15, "M": 30, "L": 50}, "plan": 12, "tasks": 12, "review": 6, "acceptance": 15,
          "asbuilt": 10, "pr-body": 6, "source": None, "test-lock": None, "journal": 20}
MAX_CRITERIA = {"S": 5, "M": 12, "L": 24}
FOLD_INTO = [(r"\.(patch|diff)$", "git itself (`git diff`), never a file"),
             (r"^review-(pkg|raw)", "the reviewer handoff: pass the range, the reviewer runs git diff itself"),
             (r"^review", "one review-NN.md per review call, rounds appended"),
             (r"^journal", "docs/team/journal/<ID>.md"), (r"^spec", "spec.md (`## Amendment <n>`)"),
             (r"^(plan|tasks|preflight)", "plan.md / tasks.md"), (r"^acceptance", "acceptance.md"),
             (r"^research", "research.md"), (r"^(design|arch-ruling|ruling)|fix", "design.md, edited in place"),
             (r"^arch", "arch-impact.md, or the architect's return message"),
             (r"^dev", "the dev's return message and commit message"),
             (r"", "the return message, or an in-place edit of the artifact it belongs to")]
NO_SPEC_PLAYBOOKS = {"bug-fix", "hotfix", "refactor", "dependency-upgrade", "spike", "ci-fix", "docs-only", "quick"}
NO_PLAN_PLAYBOOKS = {"bug-fix", "hotfix", "refactor", "quick"}
# Right-sized chains (ADJ-36): quick = no review, done when its task is ticked; size S = acceptance inside build, no As-Built.
# Direct lane (ADJ-44): the main session builds size S/M itself (skill direct). Artifacts: intake.md (read-back, criteria,
# approach), tasks.md, acceptance.md. Gates: G4, G5. An intake without a `Lane:` line is an older item: the team chain.
DIRECT_PLAYBOOKS = {"new-feature", "change-request", "bug-fix", "hotfix", "quick"}
DIRECT_SIZES = {"S", "M"}


def lane_of(intake, playbook, size):
    """`direct` when the intake says so and the work fits that lane (quick always does), else `team`."""
    if playbook == "quick":
        return "direct"
    m = re.search(r"(?im)^\s*(?:[-*]\s*)?\**Lane\**\s*:\**\s*`?(direct|team)\b", intake or "")
    ok = m and m.group(1).lower() == "direct" and playbook in DIRECT_PLAYBOOKS and size in DIRECT_SIZES
    return "direct" if ok else "team"


def delivered_in(root, fid):
    """The main tree's branch when an accepted feature's code is already in it (ADJ-43), else ''.
    team/<ID> still exists → it must be an ancestor of HEAD; deleted after its merge → a code commit
    `type(scope): … (<ID>)` must be reachable from HEAD. No git, or the main tree on a team/* branch → ''."""
    def git(*args):
        try:
            p = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=15)
            return p.returncode, p.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return 1, ""
    rc, head = git("rev-parse", "--abbrev-ref", "HEAD")
    if rc or not head or head == "HEAD" or head.startswith("team/"):
        return ""
    if git("rev-parse", "-q", "--verify", f"refs/heads/team/{fid}")[0] == 0:
        return head if git("merge-base", "--is-ancestor", f"team/{fid}", "HEAD")[0] == 0 else ""
    rc, out = git("log", "-1", "--format=%h", "-E", f"--grep=^(feat|fix|test|refactor|perf)(\\(.*\\))?!?: .*\\({fid}\\)$", "HEAD")
    return head if rc == 0 and out else ""


def feature_state(root, fid, cfg, held=None):
    d = os.path.join(root, "docs", "team", "features", fid)
    art = {n: read(os.path.join(d, n)) for n in ("intake.md", "spec.md", "research.md", "arch-impact.md",
                                                  "design.md", "plan.md", "tasks.md", "acceptance.md",
                                                  "asbuilt.md", "questions.md")}
    intake = art["intake.md"] or ""
    size_m = re.search(rf"(?i)(?:{LEGACY_SIZE}|size)\**\s*:\**\s*\**\s*([SML])\b", intake)
    size = size_m.group(1).upper() if size_m else ""
    pb_m = re.search(r"(?i)playbook\**\s*:\**\s*\[?`?([a-z][a-z-]*)", intake)
    playbook = pb_m.group(1).lower() if pb_m else ""
    mode_m = re.search(rf"(?i)(?:{LEGACY_MODE}|mode)\**\s*:\**\s*\**\s*(ask|decide)\b", intake)
    mode = mode_m.group(1).lower() if mode_m else ""
    gates_cfg = dict(cfg.get("gates") or {})
    if playbook in ("refactor", "data-migration"):
        gates_cfg["G2b_design"] = True
    if playbook == "quick":
        size = "S"
    if size == "S":
        gates_cfg["G1_spec"] = False
        gates_cfg["G3_plan"] = False
        gates_cfg["G2b_design"] = gates_cfg.get("G2b_design", False) and playbook in ("refactor", "data-migration")
    build_lane = lane_of(intake, playbook, size)
    direct = build_lane == "direct" and playbook != "quick"
    if direct:  # no spec, architecture, design or plan artifact to approve (ADJ-44)
        gates_cfg.update(G1_spec=False, G2_arch=False, G2b_design=False, G3_plan=False)

    tasks = TASK.findall(art["tasks.md"] or "")
    done = [t for t in tasks if t[0].lower() == "x"]
    blocked_task = next((t[1] for t in tasks if t[0] == " " and "BLOCKED" in t[2]), None)
    verdict_m = re.search(rf"(?i)(?:verdict|{LEGACY_VERDICT})\**\s*:\**\s*\**\s*(accepted|rework|design-defect)", art["acceptance.md"] or "")
    verdict = verdict_m.group(1).lower() if verdict_m else ""
    arch_ref = "architecture.md" in (intake + (art["spec.md"] or "") + (art["design.md"] or ""))
    cond = {
        "intaken": art["intake.md"] is not None,
        "specified": art["spec.md"] is not None and re.search(r"(?m)^##\s+Definition of Done", art["spec.md"]) is not None,
        "researched": art["research.md"] is not None,
        "architected": art["arch-impact.md"] is not None or (arch_ref and os.path.isfile(os.path.join(root, "docs", "team", "architecture.md"))),
        "designed": art["design.md"] is not None,
        "planned": art["plan.md"] is not None and art["tasks.md"] is not None,
        "built": bool(tasks) and len(done) == len(tasks),
        "verified": verdict == "accepted",
        "released": art["asbuilt.md"] is not None and re.search(r"(?m)^\s*(?:[-*]\s*)?\**Released\**\s*:\s*\S", art["asbuilt.md"]) is not None,
    }
    optional = {"researched", "architected", "designed"} | ({"planned"} if size == "S" else set())
    if playbook in NO_SPEC_PLAYBOOKS:  # the SPEC §5 chain has no analyze (K-47)
        optional.add("specified")
    if playbook in NO_PLAN_PLAYBOOKS:  # chain without plan: one-task build / clean writes tasks.md (K-47)
        optional.add("planned")
    if direct:
        optional |= {"specified", "planned"}
    order = ["intaken", "specified", "researched", "architected", "designed", "planned", "built", "verified", "released"]
    gate_of = {s: (g, f) for s, g, f in GATES}
    stage, status, gate, wfile = "", "READY", "", ""
    for i, s in enumerate(order):
        if not cond[s]:
            if s in optional:
                continue
            break
        stage = s
        if s in gate_of:
            g, f = gate_of[s]
            if gates_cfg.get(g, False) and not approved(art[f]):
                status, gate, wfile = "WAITING_FOR_APPROVAL", g, f
                break
    later = []
    if status == "WAITING_FOR_APPROVAL":
        idx = order.index(stage)
        later = [s for s in order[idx + 1:] if cond[s]]
    if not stage:
        status = "EMPTY"
    elif status == "READY":
        if art["questions.md"] is not None and (art["spec.md"] is None or
                                                os.path.getmtime(os.path.join(d, "questions.md")) > os.path.getmtime(os.path.join(d, "spec.md"))):
            status = "WAITING_FOR_ANSWER"
            wfile = "questions.md"
        elif blocked_task:
            status, wfile = "BLOCKED", f"tasks.md ({blocked_task})"
        elif verdict == "rework":
            status, wfile = "REWORK", "acceptance.md"
        elif verdict == "design-defect":
            status, wfile = "DESIGN_DEFECT", "acceptance.md"
        elif stage == "released":
            status = "RELEASED"
    done_here = (status == "READY" and (stage == "verified" or (playbook == "quick" and stage == "built"))
                 or direct and status == "WAITING_FOR_APPROVAL" and gate == "G4_uat")  # the human's merge is the G4 answer
    delivered = delivered_in(root, fid) if done_here else ""
    if delivered:  # the lead already has it (ADJ-43): not pending work
        status, gate, wfile = "DELIVERED", "", ""
    lane = (held or {}).get(fid) or {}
    st = dict(id=fid, title=title_of(fid, art["intake.md"], art["spec.md"]), playbook=playbook or "—",
              size=size or "—", lane=build_lane, mode=mode or "—", stage=stage or "—", status=status, gate=gate,
              waiting_file=f"docs/team/features/{fid}/{wfile}" if wfile else "",
              blocked_later=later, tasks_done=len(done), tasks_total=len(tasks), delivered_in=delivered,
              g5_approved=approved(art["asbuilt.md"], prod=True), has_asbuilt=art["asbuilt.md"] is not None,
              active=lane.get("session") == "this", held_by=lane.get("session", ""),
              gates=[g for g in ("G1_spec", "G2_arch", "G2b_design", "G3_plan", "G4_uat", "G5_prod") if gates_cfg.get(g)])
    st["next"] = next_cmd(st, cond)
    return st


def next_cmd(st, cond):
    fid, s, pb, size = st["id"], st["stage"], st["playbook"], st["size"]
    build = f"/team:direct {fid}" if st["lane"] == "direct" else f"/team:build {fid}"
    if st["status"] == "WAITING_FOR_APPROVAL" and st["lane"] == "direct":  # only G4 applies here; a merge on their word answers it
        return f"Try it ({st['waiting_file']}), then say merge; or add `Approved-by: <name> <YYYY-MM-DD>` there for /team:pr {fid}"
    if st["status"] == "WAITING_FOR_APPROVAL":
        return f"Approve {st['waiting_file']} ({st['gate']}): add `Approved-by: <name> <YYYY-MM-DD>`, then /team:run {fid}"
    if st["status"] == "WAITING_FOR_ANSWER":
        return f"Answer {st['waiting_file']}, then /team:run {fid}"
    if st["status"] == "BLOCKED":
        return f"Unblock {st['waiting_file']}, then {build}"
    if st["status"] == "REWORK":
        return build
    if st["status"] == "DESIGN_DEFECT" and st["lane"] == "direct":
        return build
    if st["status"] == "DESIGN_DEFECT":
        return f"/team:design {fid}"
    if st["status"] == "DELIVERED":
        return f"Delivered: in {st['delivered_in']}, nothing left for the team; prod is your call (/team:release {fid})"
    if s == "—":
        return f"/team:intake (no intake.md yet for {fid})"
    if pb == "quick":
        if s == "built":
            return f"Done: branch team/{fid} is ready — merge it, or /team:pr {fid}"
        return build
    if st["lane"] == "direct" and s in ("intaken", "specified", "researched", "architected", "designed", "planned", "built"):
        return build
    if s == "intaken":
        return {"bug-fix": f"/team:build {fid}", "hotfix": f"/team:build {fid}",
                "refactor": f"/team:design {fid} --short", "dependency-upgrade": f"/team:research {fid}",
                "integration": f"/team:research {fid}", "spike": f"/team:research {fid}",
                "ci-fix": "/team:ci fix",
                "docs-only": f"team-leader hands off to writer (playbook docs-only), then /team:pr {fid}"}.get(pb, f"/team:analyze {fid}")
    if s == "specified":
        if not cond["researched"] and pb in ("integration", "dependency-upgrade", "new-project"):
            return f"/team:research {fid}"
        if size == "S" or pb in ("bug-fix", "hotfix"):
            return f"/team:build {fid}"
        if size == "L" and not cond["architected"]:
            return f"/team:architect {fid}"
        if pb == "client-docs":
            return f"team-leader hands off to writer (playbook client-docs), then /team:pr {fid}"
        if size == "M" and pb in ("new-feature", "change-request"):  # ADJ-43/44: the plan carries the design at size M
            return f"/team:plan {fid}"
        return f"/team:design {fid}"
    if s == "researched":
        if pb == "spike":
            return "Spike done: read research.md; propose an ADR if needed"
        if pb == "dependency-upgrade":
            return f"/team:plan {fid}"
        if size == "L" or pb in ("integration", "new-project"):
            return f"/team:architect {fid}"
        if size == "M" and pb in ("new-feature", "change-request"):
            return f"/team:plan {fid}"
        return f"/team:design {fid}"
    if s == "architected":
        return f"/team:design {fid}"
    if s == "designed":
        return f"/team:clean <kind> (playbook refactor)" if pb == "refactor" else f"/team:plan {fid}"
    if s == "planned":
        return f"/team:build {fid}"
    if s == "built":
        return f"/team:verify {fid}"
    if s == "verified":
        if (size == "S" or st["lane"] == "direct") and not st["has_asbuilt"]:  # no As-Built: pr writes a short body itself
            return f"/team:pr {fid}, then /team:release {fid}"
        if not st["has_asbuilt"]:
            return f"/team:asbuilt {fid}"
        if not st["g5_approved"]:
            return f"/team:pr {fid}, then /team:release {fid} (staging); prod needs `Approved-by-prod:` in asbuilt.md"
        return f"/team:release {fid} prod"
    if s == "released":
        return "Released — nothing left to do."
    return f"/team:run {fid}"


HOLD = {"WAITING_FOR_APPROVAL", "WAITING_FOR_ANSWER", "BLOCKED", "DESIGN_DEFECT", "RELEASED", "DELIVERED"}
NEXT_CMD = re.compile(r"^/team:([a-z][a-z-]*)\s+(\S+)([^,]*)")
FILES = re.compile(r"files:\s*([^—\n]+)")


def headcount(cfg):
    """limits.headcount per role (default 1); dev falls back to limits.max_parallel_dev."""
    lim = cfg.get("limits") or {}
    hc = dict(lim.get("headcount") or {})
    hc.setdefault("dev", lim.get("max_parallel_dev", 1))
    hc.setdefault("reviewer", hc["dev"])
    return {k: v for k, v in hc.items() if isinstance(v, int) and v >= 1}


def skill_meta(name):
    """(role, human_only) of a kit skill, read from its frontmatter."""
    paths = [os.path.join(kit_dir(), "skills", name, "SKILL.md"),  # plugin
             os.path.join(os.path.dirname(kit_dir()), "skills", f"team-{name}", "SKILL.md")]  # local install: .claude/skills
    text = header(next((t for t in map(read, paths) if t), ""), 15)
    m = re.search(r"(?m)^agent:\s*(?:team:)?([a-z-]+)", text)
    return (m.group(1) if m else "team-leader"), bool(re.search(r"(?m)^disable-model-invocation:\s*true", text))


def task_files(root, fid):
    out = set()
    for m in FILES.finditer(read(os.path.join(root, "docs", "team", "features", fid, "tasks.md")) or ""):
        out |= {f.strip().strip("`") for f in m.group(1).split(",") if f.strip() and "<" not in f}
    return out


def wave(root, cfg, rows):
    """Pick what can run at the same time: per role up to headcount, builds with disjoint files."""
    hc, used, picked, held, busy = headcount(cfg), {}, [], [], set()
    for r in rows:
        m = NEXT_CMD.match(r["next"])
        if r.get("held_by") not in ("", "this"):  # session lanes: another live session works on it
            held.append(dict(id=r["id"], reason=f"held by session {r['held_by']}", next=r["next"]))
            continue
        if r["status"] in HOLD or not m or m.group(2) != r["id"] or "<" in r["next"]:
            reason = r["status"] if r["status"] in HOLD else ("team-leader step" if r["next"].startswith("team-leader")
                                                                else "done" if r["next"].startswith("Done") else "needs the human")
            held.append(dict(id=r["id"], reason=reason, next=r["next"]))
            continue
        skill = m.group(1)
        role, human_only = skill_meta(skill)
        if skill == "direct":  # ADJ-44: several direct items at once = one dev each, after the team-leader's read-back
            role = "dev"
            if not r["tasks_total"]:
                held.append(dict(id=r["id"], reason="no tasks.md yet (read-back first)", next=r["next"]))
                continue
            if r["stage"] == "built":
                held.append(dict(id=r["id"], reason="team-leader step (review, Try it, acceptance)", next=r["next"]))
                continue
        if human_only:
            held.append(dict(id=r["id"], reason="human-only skill", next=r["next"]))
            continue
        if used.get(role, 0) >= hc.get(role, 1):
            held.append(dict(id=r["id"], reason=f"headcount {role}={hc.get(role, 1)} in use", next=r["next"]))
            continue
        files = task_files(root, r["id"]) if skill in ("build", "direct") else set()
        if files & busy:
            held.append(dict(id=r["id"], reason="shares files with work in this wave: " + ", ".join(sorted(files & busy)[:3]),
                             next=r["next"]))
            continue
        busy |= files
        used[role] = used.get(role, 0) + 1
        picked.append(dict(id=r["id"], skill=skill, role=role, args=(r["id"] + m.group(3)).strip(), command=m.group(0).strip(),
                           files=sorted(files)))
    builds = [d for d in picked if d["role"] == "tech-lead" and d["skill"] == "build"]
    for d in builds:  # dev and reviewer headcount is team-wide: split what the direct items leave between the builds
        d["devs"] = max(1, (hc.get("dev", 1) - used.get("dev", 0)) // len(builds))
        d["reviewers"] = max(1, hc.get("reviewer", 1) // len(builds))
    return dict(dispatch=picked, held=held, headcount=hc)


def features(root):
    base = os.path.join(root, "docs", "team", "features")
    if not os.path.isdir(base):
        return []
    return sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d)) and ID_RE.match(d))


def intake_size(intake):
    m = re.search(rf"(?i)(?:{LEGACY_SIZE}|size)\**\s*:\**\s*\**\s*([SML])\b", intake or "")
    if re.search(r"(?i)playbook\**\s*:\**\s*\[?`?quick\b", intake or ""):
        return "S"
    return m.group(1).upper() if m else ""


def doc_kind(name):
    if name in DOC_FILES:
        return DOC_FILES[name]
    return next((kind for rx, kind in DOC_PATTERNS if rx.match(name)), None)


def doc_cap(cfg, kind, size):
    """KB budget of one artifact kind at a size; config limits.doc_kb overrides the kit default (ADJ-41)."""
    cap = ((cfg.get("limits") or {}).get("doc_kb") or {}).get(kind, DOC_KB.get(kind))
    if isinstance(cap, dict):
        cap = cap.get(size) or max(v for v in cap.values())
    return cap


def criteria_cap(cfg, size):
    return dict(MAX_CRITERIA, **((cfg.get("limits") or {}).get("max_criteria") or {})).get(size or "L")


def fold_hint(name):
    return next(hint for pat, hint in FOLD_INTO if re.search(pat, name))


def criteria_count(spec):
    return len(set(re.findall(r"(?m)^\s*(?:\||[-*])\s*[*`]*(AC-\d+)\b", spec or "")))


def doc_path_problem(root, cfg, rel, nbytes=None):
    """One path about to be written (hook) or on disk: '' when fine, else the rule it breaks (ADJ-41)."""
    parts = rel.replace(os.sep, "/").split("/")
    if parts[:3] == ["docs", "team", "features"] and len(parts) >= 5 and ID_RE.match(parts[3]):
        fid, name = parts[3], parts[4]
        kind = doc_kind(name) if len(parts) == 5 else None
        if kind is None:
            return (f"BLOCKED (ADJ-41): docs/team/features/{fid}/ holds only the stage artifacts (intake, questions, spec, "
                    f"research, arch-impact, design, plan, tasks, review-NN, acceptance, asbuilt, pr-body, source-*, test-lock.json "
                    f"written by diff-guard.py --lock). "
                    f"Put '{'/'.join(parts[4:])}' in {fold_hint(name)}.")
        size = intake_size(read(os.path.join(root, "docs", "team", "features", fid, "intake.md"))) or "L"
    elif parts[:3] == ["docs", "team", "journal"] and len(parts) == 4:
        fid, name, kind, size = parts[3][:-3], parts[3], "journal", "L"
        if not (name.endswith(".md") and (ID_RE.match(fid) or fid == "takeover")):
            return f"BLOCKED (ADJ-41): one journal per item, docs/team/journal/<ID>.md; append '{name}' there."
    else:
        return ""
    cap = doc_cap(cfg, kind, size)
    if nbytes is None:
        p = os.path.join(root, rel)
        nbytes = os.path.getsize(p) if os.path.isfile(p) else 0
    if cap and nbytes > cap * 1024:
        return (f"BLOCKED (ADJ-41): {rel} would be {nbytes / 1024:.0f} KB, over its {cap} KB budget (size {size}). "
                f"Every later role reads it: cut copied text and prose, one line per decision, tables over paragraphs; "
                f"never split it into extra files.")
    return ""


# Spec form (K-118): checked by script before G1 or the first slice, so no second agent has to review the form.
AC_ROW = re.compile(r"^\s*\|\s*[*`]*(AC-\d+)\b[^|]*\|(.*)\|\s*$")
EMPTY_CELL = re.compile(r'^(?:|[-—–]|"?<[^<>]*>"?)$')       # blank, a dash, or still the template's <…>
TBD = re.compile(r"\bTBD\b|\?\?\?")
DOD_HEADING = re.compile(r"(?im)^##\s+(?:Definition of Done|\u0110\u1ecbnh ngh\u0129a ho\u00e0n th\u00e0nh|"
                         r"\u0110\u1ecbnh ngh\u0129a xong|Ti\u00eau ch\u00ed ho\u00e0n th\u00e0nh \(DoD\))\s*$")


def spec_form(text, name, full):
    """One problem line for a criteria table and its file, or '': an AC row with no quote in `From` (tables with a
    From column) or no `How to check`; TBD or ???; for spec.md (`full`) also no AC row, no Read-back, no DoD."""
    text = re.sub(r"(?s)<!--.*?-->", "", text or "")
    no_from, no_how, rows = [], [], 0
    for line in text.splitlines():
        m = AC_ROW.match(line)
        if not m:
            continue
        cells = [c.strip() for c in m.group(2).split("|")]
        if EMPTY_CELL.match(cells[0]):  # the template's untouched row (a team-lane intake keeps it)
            continue
        rows += 1
        if len(cells) >= 3 and EMPTY_CELL.match(cells[1]):
            no_from.append(m.group(1))
        if len(cells) < 2 or EMPTY_CELL.match(cells[-1]):
            no_how.append(m.group(1))
    out = []
    if no_from:
        out.append(f"no From quote in {', '.join(no_from)}")
    if no_how:
        out.append(f"no How to check in {', '.join(no_how)}")
    tbd = len(TBD.findall(text))
    if tbd:
        out.append(f"TBD/??? {tbd} time(s)")
    if full:
        if not rows:
            out.append("no AC row")
        if not re.search(rf"(?m)^##\s+(?:Read-back|{VI_READ_BACK})\s*$", text):
            out.append("no Read-back section")
        if not DOD_HEADING.search(text):
            out.append("no Definition of Done section")
    return f"{name}: " + "; ".join(out) if out else ""


def doc_problems(root, cfg, fid):
    """Every docs problem of one item: stray files, artifacts over budget, too many criteria (ADJ-41)."""
    d = os.path.join(root, "docs", "team", "features", fid)
    size = intake_size(read(os.path.join(d, "intake.md"))) or "L"
    def shown(names):
        return ", ".join(names[:3]) + (f", … (+{len(names) - 3})" if len(names) > 3 else "")

    out, stray, reviews = [], {}, []
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, name)
        kind = doc_kind(name) if os.path.isfile(p) else None
        if kind is None:
            stray.setdefault(fold_hint(name), []).append(name + ("/" if os.path.isdir(p) else ""))
            continue
        cap, kb = doc_cap(cfg, kind, size), os.path.getsize(p) / 1024
        if cap and kb > cap:
            if kind == "review":
                reviews.append(f"{name[:-3]} {kb:.1f}")
            else:
                out.append(("over", f"{name} {kb:.1f} KB > {cap} KB"))
    if reviews:
        out.append(("over", f"{len(reviews)} review file(s) > {doc_cap(cfg, 'review', size)} KB: {shown(reviews)}"))
    for hint, names in stray.items():
        out.append(("stray", f"{len(names)} file(s) {shown(names)} → {hint}; then `git rm` (git keeps them)"))
    intake, spec = read(os.path.join(d, "intake.md")), read(os.path.join(d, "spec.md"))
    n, cap, where = criteria_count(spec or intake), criteria_cap(cfg, size), "spec.md" if spec else "intake.md"
    if cap and n > cap:
        out.append(("criteria", f"{where} {n} criteria > {cap} → split into features (analyze: check the volume)"))
    accepted = re.search(rf"(?i)(?:verdict|{LEGACY_VERDICT})\**\s*:\**\s*\**\s*accepted",
                         read(os.path.join(d, "acceptance.md")) or "")
    if not accepted and (spec or intake):
        form = spec_form(spec, "spec.md", True) if spec else spec_form(intake, "intake.md", False)
        if form:
            out.append(("spec", form + " → fix it before G1 / the first slice"))
    jdir, extra = os.path.join(root, "docs", "team", "journal"), []
    for name in sorted(os.listdir(jdir)) if os.path.isdir(jdir) else []:
        if name == f"{fid}.md":
            kb, cap = os.path.getsize(os.path.join(jdir, name)) / 1024, doc_cap(cfg, "journal", size)
            if cap and kb > cap:
                out.append(("journal", f"{name} {kb:.1f} KB > {cap} KB → one line per round; older rounds live in git"))
        elif name.startswith((f"{fid}.", f"{fid}-")):
            extra.append(name)
    if extra:
        out.append(("journal", f"{len(extra)} extra file(s) {shown(extra)} → append to docs/team/journal/{fid}.md"))
    return size, out


def version_key(v):
    return tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"[.+_-]", v))


def cache_problems(root):
    """Project-wide memory hygiene (K-116): a research topic cached at several versions → its older files."""
    rdir, topics, out = os.path.join(root, "docs", "team", "research"), {}, []
    for name in sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []:
        m = re.match(r"^(.+)@(.+)\.md$", name)
        if m:
            topics.setdefault(m.group(1), []).append((version_key(m.group(2)), name))
    for topic, vs in sorted(topics.items()):
        if len(vs) > 1:
            vs.sort()
            out.append(("research", f"{topic}: {len(vs)} versions → keep {vs[-1][1]}; `git rm` "
                                    f"{', '.join(n for _, n in vs[:-1])} once no code uses that version"))
    return out


def docs_report(root, cfg, ids, as_json, project=False):
    rows = [(fid,) + doc_problems(root, cfg, fid) for fid in ids]
    if project:  # no ID given: the project-wide caches too
        rows.append(("(project)", "", cache_problems(root)))
    if as_json:
        print(json.dumps([{"id": f, "size": s, "problems": [{"kind": k, "text": t} for k, t in p]} for f, s, p in rows],
                         ensure_ascii=False, indent=2))
    else:
        for fid, size, probs in rows:
            if probs and fid == "(project)":
                print(f"docs cache: {len(probs)} problem(s) — superseded research (git history keeps it)")
            elif probs:
                print(f"docs {fid} (size {size}): {len(probs)} problem(s)")
            for kind, text in probs:
                print(f"  {kind:<9} {text}")
        print(f"docs: {len(ids)} item(s), {sum(len(p) for _, _, p in rows)} problem(s)")
    return 1 if any(p for _, _, p in rows) else 0


# The by-date index of the journals (`team.py log`): computed on every call, never stored. Entry format
# (templates/artifacts/journal-entry.md): `- <date> <stage> → <agent/skill> | <what> | <result> | … | <idea>`.
JOURNAL_LINE = re.compile(r"^\s*[-*]\s*(\d{4}-\d{2}-\d{2})\b\s*(.*)$")
JOURNAL_BULLET = re.compile(r"^\s*[-*]\s+\S")
LABEL_CUT = re.compile(r"→|:(?=\s|$)|(?<=\S)\s*\(")      # the first of: arrow, `word:`, ` (`
LABEL_TIME = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?\s+")   # `- 2026-11-16 15:41 intake → …`
MAX_LABELS, LABEL_WORDS, LABEL_CHARS, LOG_TITLE = 6, 3, 24, 40


def event_label(text):
    """What a journal line is about, in ≤ 3 words: the text before the first `|`, cut at its first `→`, `word:` or
    ` (`; backticks, asterisks, a leading time and a leading `/team:` dropped."""
    head = LABEL_TIME.sub("", text.split("|", 1)[0].strip())
    m = LABEL_CUT.search(head)
    head = head[:m.start()] if m and m.start() else head
    head = re.sub(r"^/team[:-]", "", head.replace("`", "").replace("*", "").strip())
    label = " ".join(head.split()[:LABEL_WORDS])
    if len(label) > LABEL_CHARS:
        cut = label[:LABEL_CHARS]
        label = cut.rsplit(" ", 1)[0] if " " in cut and label[LABEL_CHARS] != " " else cut
    return label.strip().rstrip(",;:.-—–").strip()


def journal_lines(root):
    """{item: [(date, label), …]} from docs/team/journal/<ID>.md and takeover.md (other files there are ignored).
    A bullet without a date counts under the dated line above it, with no label of its own."""
    jdir, out = os.path.join(root, "docs", "team", "journal"), {}
    for name in sorted(os.listdir(jdir)) if os.path.isdir(jdir) else []:
        item, ext = os.path.splitext(name)
        if ext != ".md" or not (item == "takeover" or ID_RE.match(item)):
            continue
        path = os.path.join(jdir, name)
        try:
            text = read(path) or ""
        except ValueError:  # not UTF-8: still count what can be read
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        rows, last = [], ""
        for line in text.splitlines():
            m = JOURNAL_LINE.match(line)
            if m:
                last = m.group(1)
                rows.append((last, event_label(m.group(2))))
            elif last and JOURNAL_BULLET.match(line):
                rows.append((last, ""))
        if rows:
            out[item] = rows
    return out


def log_window(opt, flags, with_ids):
    """(since, until) as ISO strings or None (open end), or an error text. No ID and no --since/--days → the last
    7 days; --days N → the last N days, ending --until (default today); with IDs and no date flag → every date."""
    for f in ("--since", "--until", "--days"):
        if f in flags:
            return None, None, f"team.py log: {f} needs a value"
    if "--since" in opt and "--days" in opt:
        return None, None, "team.py log: give --since or --days, not both"
    dates = {}
    for f in ("--since", "--until"):
        if f in opt:
            v = opt[f]
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                    raise ValueError(v)
                dates[f] = datetime.date.fromisoformat(v)
            except ValueError:
                return None, None, f"team.py log: {f} {v}: not a date (YYYY-MM-DD)"
    n = 7 if not with_ids and "--since" not in opt else None
    if "--days" in opt:
        if not opt["--days"].isdigit() or int(opt["--days"]) < 1:
            return None, None, f"team.py log: --days {opt['--days']}: not a whole number ≥ 1"
        n = int(opt["--days"])
    until = dates.get("--until") or (datetime.date.today() if n or not with_ids else None)
    since = dates.get("--since") or (until - datetime.timedelta(days=n - 1) if n else None)
    return since and since.isoformat(), until and until.isoformat(), ""


def log_report(root, cfg, ids, opt, flags, as_json):
    since, until, err = log_window(opt, flags, bool(ids))
    if err:
        print(err, file=sys.stderr)
        return 64
    lines = journal_lines(root)
    wanted = list(dict.fromkeys(ids)) if ids else sorted(lines)
    per_day = {}  # (date, item) → [count, labels in first-seen order]
    for item in wanted:
        for date, label in lines.get(item, []):
            if (since and date < since) or (until and date > until):
                continue
            cell = per_day.setdefault((date, item), [0, []])
            cell[0] += 1
            if label and label not in cell[1]:
                cell[1].append(label)
    shown = wanted if ids else sorted({item for _, item in per_day})
    items = []
    for item in shown:  # title and current status once per item
        d = os.path.join(root, "docs", "team", "features", item)
        if item == "takeover":
            title, status = "takeover", None
        else:
            title = title_of(item, read(os.path.join(d, "intake.md")), read(os.path.join(d, "spec.md")))
            title = title if len(title) <= LOG_TITLE else title[:LOG_TITLE - 1].rstrip() + "…"
            status = feature_state(root, item, cfg)["status"] if os.path.isdir(d) else "—"
        dates = sorted({date for date, _ in lines.get(item, [])})
        items.append(dict(id=item, title=title, status=status, started=dates[0] if dates else None,
                          last=dates[-1] if dates else None, days=len(dates)))
    by_id = {it["id"]: it for it in items}
    keys = sorted(sorted(per_day, key=lambda k: k[1]), key=lambda k: k[0], reverse=True)  # newest day, then ID order
    days = [dict(date=date, id=item, lines=per_day[(date, item)][0], events=per_day[(date, item)][1]) for date, item in keys]
    if as_json:
        print(json.dumps({"since": since, "until": until, "items": items, "days": days}, ensure_ascii=False, indent=2))
        return 0
    for it in items if ids else []:
        now = f" · now {it['status']}" if it["status"] else ""
        print(f"{it['id']}  started {it['started'] or '—'} · last {it['last'] or '—'} · {it['days']} active day(s){now}")
    for d in days:
        it, ev = by_id[d["id"]], d["events"]
        labels = ", ".join(ev[:MAX_LABELS]) + (f", +{len(ev) - MAX_LABELS}" if len(ev) > MAX_LABELS else "")
        now = f" · now {it['status']}" if it["status"] else ""
        print(f"{d['date']}  {d['id']}  {it['title']}  · {d['lines']} line(s){': ' + labels if labels else ''}{now}")
    if not days:
        print(f"log: no journal lines between {since or 'the first line'} and {until or 'the last line'}")
        return 0
    print(f"log: {days[-1]['date']}..{days[0]['date']}, {len({d['date'] for d in days})} day(s), "
          f"{len({d['id'] for d in days})} item(s), {sum(d['lines'] for d in days)} line(s); "
          f"detail: docs/team/journal/<ID>.md (lines that start with the date)")
    return 0


def waiting_lines(st):
    if st["status"] == "WAITING_FOR_APPROVAL":
        extra = f" (later artifacts exist but are blocked: {', '.join(st['blocked_later'])})" if st["blocked_later"] else ""
        return [f"Waiting on the human: approve {st['gate']} — {st['waiting_file']}{extra}"]
    if st["status"] in ("WAITING_FOR_ANSWER", "BLOCKED", "DESIGN_DEFECT", "REWORK"):
        return [f"Waiting on the human: {st['status']} — {st['waiting_file']}"]
    return []


def table(rows):
    head = ["ID", "Title", "Playbook", "Size", "Applicable gates", "Stage", "Tasks", "Status", "Session", "Next"]
    body = [[r["id"], r["title"][:40], r["playbook"], r["size"], ",".join(g.split("_")[0] for g in r["gates"]) or "—", r["stage"],
             f"{r.get('tasks_done', 0)}/{r['tasks_total']}" if r.get("tasks_total") else "—",
             r["status"] + (f" {r['gate']}" if r["gate"] else ""), r.get("held_by") or "—", r["next"]] for r in rows]
    widths = [max(len(str(x)) for x in col) for col in zip(head, *body)] if body else [len(h) for h in head]
    fmt = "  ".join("{:<%d}" % w for w in widths[:-1]) + "  {}"
    return "\n".join([fmt.format(*head), fmt.format(*["-" * w for w in widths])] + [fmt.format(*b) for b in body])


def runs(root):
    out = []
    path = os.path.join(root, "docs", "team", "metrics", "runs.jsonl")
    for line in (read(path) or "").split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return last_per_agent(out)


def last_per_agent(rows):
    """SubagentStop can fire many times for one agent (each time an agent it called stops); its rows repeat with a
    growing duration. Keep the last row per agent_id, in order; rows without agent_id are kept."""
    last = {r["agent_id"]: i for i, r in enumerate(rows) if isinstance(r, dict) and r.get("agent_id")}
    return [r for i, r in enumerate(rows) if not (isinstance(r, dict) and r.get("agent_id")) or last[r["agent_id"]] == i]


def median(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return statistics.median(xs) if xs else None


REJECT = {"request-changes", "rework", "design-defect", "rejected", "DESIGN_CONFLICT", "BLOCKED"}


def aggregate(rs):
    groups = {}
    for r in rs:
        for kind in ("agent", "skill"):
            name = r.get(kind)
            if not name:
                continue
            key = (f"{kind}:{name}", r.get("size") or "?")
            groups.setdefault(key, []).append(r)
    out = []
    for (subject, size), items in sorted(groups.items()):
        out.append(dict(subject=subject, size=size, calls=len(items),
                        median_turns=median([i.get("turns") for i in items]),
                        median_duration_s=median([i.get("duration_s") for i in items]),
                        rework=sum(1 for i in items if (i.get("rework_round") or 0) > 0),
                        rejections=sum(1 for i in items if i.get("result") in REJECT),
                        std_violations=sum(int(i.get("std_violations") or 0) for i in items),
                        human_interventions=sum(int(i.get("human_interventions") or 0) for i in items)))
    return out


# ---- Session lanes (ADJ-38): several Claude sessions on one project, each in its own lane --------------------------
# One file per session: .team/session/<session_id>.json = {session, pid, transcript, opened, seen, current, items,
# files, notices[, ended]}. A session is live while its Claude process runs (pid) — or, when the pid is unknown, until a day of
# silence. It is idle after limits.session_idle_min (default 120) without activity: an idle session still holds its
# items (a new claim on one asks the human) but its file claims no longer make other sessions wait.
EDIT_CLAIM_S = 30 * 60      # a main-tree edit (hook `busy --claim`) holds the file for 30 min after the last edit
RESOURCE_CLAIM_S = 30 * 60  # an @resource claim expires after 30 min unless released earlier
UNKNOWN_PID_END_S = 24 * 3600
NOT_CLAIMED = ("docs/team/", ".team/", ".claude/", ".git/")  # per-ID artifacts and runtime state: never a file claim
WORKTREE = re.compile(r"^\.claude/worktrees/[^/]+/")


def session_dir(root):
    return os.path.join(root, ".team", "session")


def session_path(root, sid):
    return os.path.join(session_dir(root), re.sub(r"[^A-Za-z0-9_.-]", "_", sid) + ".json")


def short(sid):
    return sid if sid == "this" else sid[:8]


def clock(ts):
    return time.strftime("%H:%M", time.localtime(ts))


class Lock:
    """Exclusive flock on .team/session/.lock around every read-modify-write of the session files."""
    def __init__(self, root):
        os.makedirs(session_dir(root), exist_ok=True)
        self.path = os.path.join(session_dir(root), ".lock")

    def __enter__(self):
        self.fh = open(self.path, "a+", encoding="utf-8")
        if fcntl:
            fcntl.flock(self.fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        if fcntl:
            fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def claude_pid():
    """The Claude Code process of this session: $CLAUDE_PID (Bash tool), else the first `claude` ancestor (hooks)."""
    v = os.environ.get("CLAUDE_PID", "")
    if v.isdigit():
        return int(v)
    pid = os.getppid()
    for _ in range(8):
        comm = read(f"/proc/{pid}/comm")
        if comm is None:
            return None
        if "claude" in comm:
            return pid
        try:
            pid = int((read(f"/proc/{pid}/stat") or "").rsplit(")", 1)[1].split()[1])
        except (IndexError, ValueError):
            return None
        if pid <= 1:
            return None
    return None


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    comm = read(f"/proc/{pid}/comm")  # a reused pid is another program; no /proc (macOS) → trust kill
    return comm is None or "claude" in comm or "node" in comm


def last_seen(s):
    ts = [s.get("seen") or 0]
    tp = s.get("transcript") or ""
    for p in (tp, tp[:-6] + "/subagents" if tp.endswith(".jsonl") else ""):
        try:
            if p:
                ts.append(os.path.getmtime(p))
        except OSError:
            pass
    return max(ts)


def lane_state(s, idle_min):
    pid, age = s.get("pid"), time.time() - last_seen(s)
    if s.get("ended") or (pid and not pid_alive(pid)) or (not pid and age > UNKNOWN_PID_END_S):
        return "ended"
    return "idle" if age > idle_min * 60 else "active"


def idle_min(cfg):
    v = (cfg.get("limits") or {}).get("session_idle_min", 120)
    return v if isinstance(v, (int, float)) and v > 0 else 120


def new_lane(sid):
    return dict(session=sid, pid=claude_pid(), transcript="", opened=time.time(), seen=time.time(), current={},
                items={}, files={}, notices=[])


def load_lanes(root, cfg, prune=False):
    """{sid: (lane, state)} of the live sessions; with prune (under the lock) the files of ended sessions are deleted."""
    out = {}
    try:
        names = [n for n in os.listdir(session_dir(root)) if n.endswith(".json")]
    except OSError:
        return out
    for n in names:
        path = os.path.join(session_dir(root), n)
        s = load_json(path, None)
        if not isinstance(s, dict) or not s.get("session"):
            continue
        st = lane_state(s, idle_min(cfg))
        if st == "ended":
            if prune:
                try:
                    os.remove(path)
                except OSError:
                    pass
            continue
        for k, v in (("items", {}), ("files", {}), ("notices", []), ("current", {})):
            s.setdefault(k, v)
        out[s["session"]] = (s, st)
    return out


def save_lane(root, s):
    s["seen"] = time.time()
    path = session_path(root, s["session"])
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(s, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, path)


def held_map(root, cfg, sid):
    """{item: {session: 'this' | <sid8>, state}} for status/wave (read-only snapshot, no lock)."""
    out = {}
    for osid, (s, st) in load_lanes(root, cfg).items():
        for item in s["items"]:
            if item not in out or osid == sid:
                out[item] = dict(session="this" if osid == sid else short(osid), state=st)
    return out


def norm_path(root, p):
    """Repo-relative path ('' when outside the project); a path inside .claude/worktrees/<n>/ maps to the repo path."""
    p = (p or "").strip().strip("`").replace("\\", "/")
    if not p or p.startswith("@"):
        return p
    if os.path.isabs(p):
        p = os.path.relpath(p, root).replace("\\", "/")
        if p.startswith(".."):
            return ""
    p = os.path.normpath(p).replace("\\", "/")
    return WORKTREE.sub("", p)


def overlaps(a, b):
    a, b = a.rstrip("/"), b.rstrip("/")
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def live_claim(c, now):
    return not c.get("until") or c["until"] > now


def holders(lanes, sid, paths, now):
    """[(path, other sid, claim)] for paths another ACTIVE session holds (idle sessions never make anyone wait)."""
    out = []
    for osid, (s, st) in lanes.items():
        if osid == sid or st != "active":
            continue
        for f, c in s["files"].items():
            if live_claim(c, now):
                out += [(p, osid, dict(c, path=f)) for p in paths if overlaps(p, f)]
    return out


def describe(item, s, st):
    it = s["items"].get(item, {})
    ago = int((time.time() - last_seen(s)) // 60)
    return (f"session {short(s['session'])} holds it (stage {it.get('stage') or '—'}, agent {it.get('agent') or '—'}, "
            f"since {clock(it.get('since') or s.get('opened') or 0)}, last activity {ago} min ago{', IDLE' if st == 'idle' else ''})")


def claim(root, cfg, sid, item, opt):
    files = [f for f in (norm_path(root, f) for f in opt.get("files") or []) if f and not f.startswith(NOT_CLAIMED)]
    deadline = time.time() + float(opt.get("wait") or 0)
    while True:
        with Lock(root):
            lanes = load_lanes(root, cfg, prune=True)
            me = lanes[sid][0] if sid in lanes else new_lane(sid)
            me["pid"] = me.get("pid") or claude_pid()
            for n in me["notices"]:
                print(f"NOTICE: {n}")
            me["notices"] = []
            for osid, (s, st) in lanes.items():
                if osid == sid or item not in s["items"]:
                    continue
                if not opt.get("take_over"):
                    save_lane(root, me)
                    print(f"CONFLICT {item}: {describe(item, s, st)}.\n"
                          f"Ask the human: leave {item} to that session / take it over here (claim {item} --take-over) / "
                          "work on something else. Never work on it from two sessions.")
                    return 3
                del s["items"][item]
                s["files"] = {f: c for f, c in s["files"].items() if c.get("item") != item}
                s["notices"].append(f"{item} was taken over by session {short(sid)} at {clock(time.time())} — stop working on it")
                if s.get("current", {}).get("feature") == item:
                    s["current"] = {}
                save_lane(root, s)
                print(f"took over {item} from session {short(osid)}")
            now = time.time()
            busy = holders(lanes, sid, files, now)
            if not busy:
                it = me["items"].setdefault(item, {"since": now})
                for k in ("stage", "agent"):
                    if opt.get(k):
                        it[k] = opt[k]
                if opt.get("stage"):
                    me["current"] = dict(feature=item, stage=opt["stage"], agent=opt.get("agent") or "",
                                         started_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
                for f in files:
                    me["files"][f] = dict(item=item, task=opt.get("task") or "", since=now,
                                          **({"until": now + RESOURCE_CLAIM_S} if f.startswith("@") else {}))
                save_lane(root, me)
                what = f" {opt['task']}" if opt.get("task") else ""
                print(f"claimed {item}{what}" + (f" stage {opt['stage']}" if opt.get("stage") else "")
                      + (f": {', '.join(files)}" if files else "") + f" (session {short(sid)})")
                direct, block = read_back(root, item) if opt.get("task") and files else (False, "")
                if direct and not block:
                    print(f"no Read-back in intake.md of {item}: write it and say it to the human before the first edit.")
                elif direct:
                    print("Read-back NOT shown by this command: type it as your next message before the first edit "
                          "(the human sees neither files nor tool output).")
                return 0
            save_lane(root, me)
        if time.time() >= deadline:
            for p, osid, c in busy:
                print(f"BUSY {item}{(' ' + opt['task']) if opt.get('task') else ''}: {p} — session {short(osid)} holds "
                      f"{c['path']} ({c.get('item')} {c.get('task') or 'edit'}, since {clock(c.get('since') or 0)}).")
            print("Same file → one at a time: start another ready task now; retry this one next round (or --wait SEC).")
            return 4
        time.sleep(min(5.0, max(0.5, deadline - time.time())))


def read_back(root, item):
    """(is direct, Read-back block) of an item; the block is '' while it is missing or still the template (ADJ-44)."""
    intake = read(os.path.join(root, "docs", "team", "features", item, "intake.md")) or ""
    pb = re.search(r"(?i)playbook\**\s*:\**\s*\[?`?([a-z][a-z-]*)", intake)
    if lane_of(intake, pb.group(1).lower() if pb else "", intake_size(intake)) != "direct":
        return False, ""
    m = re.search(rf"(?ms)^##\s+(?:Read-back|{VI_READ_BACK})\s*$(.*?)(?=^##\s|\Z)", intake)
    body = re.sub(r"(?s)<!--.*?-->", "", m.group(1)).strip() if m else ""
    return True, "" if re.search(r":\s*\"?<[^>]*>", body) else body


def release(root, cfg, sid, item, opt):
    with Lock(root):
        lanes = load_lanes(root, cfg, prune=True)
        path = session_path(root, sid)
        if opt.get("all"):  # SessionEnd: keep `current` for the other SessionEnd hooks, drop every claim; pruned later
            s = load_json(path, None)
            if isinstance(s, dict):
                s.update(items={}, files={}, ended=time.time())
                save_lane(root, s)
            print(f"released everything of session {short(sid)}")
            return 0
        if sid not in lanes:
            print(f"session {short(sid)} holds nothing")
            return 0
        me = lanes[sid][0]
        files = [norm_path(root, f) for f in opt.get("files") or []]
        if opt.get("task"):
            drop = lambda f, c: c.get("item") == item and c.get("task") == opt["task"]
        elif opt.get("files_flag"):
            drop = (lambda f, c: f in files) if files else (lambda f, c: c.get("item") == item)
        else:
            drop = lambda f, c: c.get("item") == item
            me["items"].pop(item, None)
            if me["current"].get("feature") == item:
                me["current"] = {}
        gone = [f for f, c in me["files"].items() if drop(f, c)]
        for f in gone:
            del me["files"][f]
        save_lane(root, me)
        print(f"released {item or ''}{(' ' + opt['task']) if opt.get('task') else ''}"
              + (f": {', '.join(gone)}" if gone else "") + f" (session {short(sid)})")
    return 0


def sessions(root, cfg, sid, opt, as_json):
    if opt.get("open"):
        with Lock(root):
            lanes = load_lanes(root, cfg, prune=True)
            me = lanes[sid][0] if sid in lanes else new_lane(sid)
            me["pid"] = opt.get("pid") or me.get("pid") or claude_pid()
            if opt.get("transcript"):
                me["transcript"] = opt["transcript"]
            save_lane(root, me)
    lanes = load_lanes(root, cfg)
    rows = []
    for osid, (s, st) in sorted(lanes.items(), key=lambda kv: kv[0] != sid):
        if opt.get("others") and osid == sid:
            continue
        items = []
        for item, it in s["items"].items():
            st_ = feature_state(root, item, cfg) if ID_RE.match(item) and os.path.isdir(
                os.path.join(root, "docs", "team", "features", item)) else None
            items.append(f"{item} {it.get('stage') or '—'}" + (f" «{st_['title'][:50]}»" if st_ and st_["title"] != "—" else ""))
        files = [f"{f} ({c.get('item')} {c.get('task') or 'edit'})" for f, c in s["files"].items() if live_claim(c, time.time())]
        rows.append(dict(session="this" if osid == sid else short(osid), state=st, items=items, files=files,
                         last_activity_min=int((time.time() - last_seen(s)) // 60)))
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if opt.get("open"):  # SessionStart: one short line per other session, for additionalContext
        others = [r for r in rows if r["session"] != "this"]
        if others:
            print(f"Other live sessions on this project ({len(others)}): " + "; ".join(
                f"{r['session']} ({r['state']}): {', '.join(r['items']) or 'no item'}"
                + (f", holds {len(r['files'])} file(s)" if r["files"] else "") for r in others[:3]))
            print(f"This session: {short(sid)}. Claim before working (team.py claim); same item → ask the human; "
                  "same file → one at a time; never switch the main tree's branch.")
        return 0
    if not rows:
        print("sessions: no live session holds anything")
        return 0
    for r in rows:
        print(f"{r['session']:<8}  {r['state']:<6}  {r['last_activity_min']} min ago  items: {', '.join(r['items']) or '—'}")
        for f in r["files"]:
            print(f"{'':<8}  holds   {f}")
    return 0


def new_id(root, cfg, sid, prefix):
    if not re.match(r"^[A-Z][A-Z0-9]*$", prefix or ""):
        print("team.py new-id: prefix like FEAT, BUG, CHG", file=sys.stderr)
        return 64
    base = os.path.join(root, "docs", "team", "features")
    os.makedirs(base, exist_ok=True)
    with Lock(root):
        nums = [int(m.group(1)) for n in os.listdir(base) for m in [re.match(rf"^{prefix}-(\d+)$", n)] if m]
        n = max(nums, default=0) + 1
        while True:
            fid = f"{prefix}-{n:03d}"
            if os.path.exists(os.path.join(root, "docs", "team", "journal", f"{fid}.md")):
                n += 1
                continue
            try:
                os.mkdir(os.path.join(base, fid))  # atomic: two sessions never get the same ID
                break
            except FileExistsError:
                n += 1
        lanes = load_lanes(root, cfg, prune=True)
        me = lanes[sid][0] if sid in lanes else new_lane(sid)
        me["items"][fid] = dict(stage="intake", agent="team-leader", since=time.time())
        me["current"] = dict(feature=fid, stage="intake", agent="team-leader", started_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
        save_lane(root, me)
    print(fid)
    return 0


def busy(root, cfg, sid, path, do_claim):
    """Hook check: another active session holds this file → message, exit 4. --claim records a main-tree edit."""
    raw = (path or "").replace("\\", "/")
    rel = norm_path(root, raw)
    if not rel or rel.startswith(NOT_CLAIMED):
        return 0
    in_worktree = bool(WORKTREE.match(os.path.relpath(raw, root).replace("\\", "/") if os.path.isabs(raw) else raw))
    if not os.path.isdir(session_dir(root)):
        return 0
    with Lock(root):
        lanes = load_lanes(root, cfg)
        now = time.time()
        hit = holders(lanes, sid, [rel], now)
        if hit:
            _, osid, c = hit[0]
            print(f"BLOCKED (sessions): {rel} is being changed by session {short(osid)} ({c.get('item')} "
                  f"{c.get('task') or 'edit'}, since {clock(c.get('since') or 0)}). Same file → one at a time: do another "
                  "task first, or wait until it is released (team.py sessions).")
            return 4
        if do_claim and not in_worktree and sid in lanes:
            me = lanes[sid][0]
            item = me["current"].get("feature") or "adhoc"
            old = me["files"].get(rel) or {}
            if old.get("task") and not old.get("until"):
                return 0  # already held for a task
            me["files"][rel] = dict(item=item, task="edit", since=old.get("since") or now, until=now + EDIT_CLAIM_S)
            save_lane(root, me)
    return 0


def lane_args(rest):
    """Options of the session-lane subcommands: values for --stage/--agent/--task/--wait/--session/--transcript/--pid,
    a list for --files, switches for the rest."""
    opt, pos, i = {"files": []}, [], 0
    valued = {"--stage", "--agent", "--task", "--wait", "--session", "--transcript", "--pid", "--root"}
    while i < len(rest):
        a = rest[i]
        if a in valued and i + 1 < len(rest):
            opt[a[2:]] = rest[i + 1]
            i += 2
        elif a == "--files":
            opt["files_flag"] = True
            i += 1
            while i < len(rest) and not rest[i].startswith("--"):
                opt["files"] += [f for f in rest[i].split(",") if f.strip()]
                i += 1
        elif a.startswith("--"):
            opt[a[2:].replace("-", "_")] = True
            i += 1
        else:
            pos.append(a)
            i += 1
    if opt.get("pid") and not str(opt["pid"]).isdigit():
        opt["pid"] = None
    elif opt.get("pid"):
        opt["pid"] = int(opt["pid"])
    return opt, pos


LANE_SUBS = ("claim", "release", "sessions", "new-id", "busy")


def project_root(given=None):
    """--root, else $CLAUDE_PROJECT_DIR or the current directory; run from inside an item worktree → the main tree,
    where docs/team and .team live (a session in the direct lane works from its worktree, ADJ-44)."""
    if given:
        return os.path.abspath(given)
    root = os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    m = re.match(r"(.+?)/\.claude/worktrees/[^/]+(?:/|$)", root.replace(os.sep, "/"))
    return m.group(1) if m and os.path.isdir(os.path.join(m.group(1), ".team")) else root


def lane_main(sub, rest):
    opt, pos = lane_args(rest)
    root = project_root(opt.get("root"))
    cfg = config(root)
    sid = opt.get("session") or os.environ.get("CLAUDE_CODE_SESSION_ID") or "manual"
    if sub == "sessions":
        return sessions(root, cfg, sid, opt, bool(opt.get("json")))
    if sub == "new-id":
        return new_id(root, cfg, sid, pos[0] if pos else "")
    if sub == "busy":
        return busy(root, cfg, sid, pos[0] if pos else "", bool(opt.get("claim")))
    if sub == "release":
        if not pos and not opt.get("all"):
            print("team.py release: <ID> or --all", file=sys.stderr)
            return 64
        return release(root, cfg, sid, pos[0] if pos else "", opt)
    if not pos:
        print("team.py claim: <ID> required", file=sys.stderr)
        return 64
    return claim(root, cfg, sid, pos[0], opt)


def this_lane(root, cfg):
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID") or "manual"
    return sid, (load_lanes(root, cfg).get(sid) or ({}, ""))[0]


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    sub, rest = argv[0], argv[1:]
    if sub in LANE_SUBS:
        return lane_main(sub, rest)
    if sub == "read-back":  # read-back.sh (hook): prints the block of a direct item, exit 1 when there is none
        opt, pos = lane_args(rest)
        block = read_back(project_root(opt.get("root")), pos[0])[1] if pos else ""
        print(block, end="\n" if block else "")
        return 0 if block else 1
    flags, pos, opt, i = set(), [], {}, 0
    while i < len(rest):
        if rest[i] in ("--root", "--path", "--bytes") and i + 1 < len(rest):
            opt[rest[i]], i = rest[i + 1], i + 2
            continue
        if rest[i] in ("--since", "--until", "--days") and i + 1 < len(rest) and not rest[i + 1].startswith("--"):
            opt[rest[i]], i = rest[i + 1], i + 2  # log: a missing value stays a bare flag, reported by log_window
            continue
        (flags.add if rest[i].startswith("--") else pos.append)(rest[i])
        i += 1
    root = project_root(opt.get("--root"))
    as_json = "--json" in flags
    cfg = config(root)
    if sub == "docs":
        if "--hook" in flags:  # PreToolUse Write/Edit JSON on stdin (protect.sh): size after the write
            data = json.loads(sys.stdin.read() or "{}")
            ti = data.get("tool_input") or {}
            p = ti.get("file_path") or ""
            if not p:
                return 0
            ap = p if os.path.isabs(p) else os.path.join(root, p)
            if "content" in ti:
                nbytes = len((ti.get("content") or "").encode("utf-8"))
            else:
                cur = read(ap) or ""
                old, new = ti.get("old_string") or "", ti.get("new_string") or ""
                count = (cur.count(old) if ti.get("replace_all") else 1) if old else 0
                nbytes = len(cur.encode("utf-8")) + count * (len(new.encode("utf-8")) - len(old.encode("utf-8")))
            opt["--path"], opt["--bytes"] = os.path.relpath(ap, root), str(max(nbytes, 0))
            if ("content" in ti and opt["--path"].replace(os.sep, "/").startswith("docs/team/journal/")
                    and os.path.isfile(ap) and os.path.getsize(ap) > 2048):
                print(f"BLOCKED (ADJ-41): {opt['--path']} exists; append your lines with Edit. A Write resends and "
                      f"rewrites the whole journal on every handoff.")
                return 1
        if "--path" in opt:  # one path about to be written, with its size after the write
            p = opt["--path"]
            rel = os.path.relpath(p, root) if os.path.isabs(p) else p
            msg = doc_path_problem(root, cfg, rel, int(opt["--bytes"]) if opt.get("--bytes", "").isdigit() else None)
            if msg:
                print(msg)
            return 1 if msg else 0
        return docs_report(root, cfg, pos or features(root), as_json, project=not pos)
    if sub == "log":  # read-only index of the journals; needs no session
        return log_report(root, cfg, pos, opt, flags, as_json)
    sid, lane = this_lane(root, cfg)
    held = held_map(root, cfg, sid)
    if sub == "wave":
        w = wave(root, cfg, [feature_state(root, f, cfg, held) for f in (pos or features(root))])
        if as_json:
            print(json.dumps(w, ensure_ascii=False, indent=2))
            return 0
        for d in w["dispatch"]:
            share = f"  devs={d['devs']} reviewers={d['reviewers']}" if "devs" in d else ""
            print(f"dispatch  {d['id']}  {d['role']}  {d['command']}{share}")
        for h in w["held"]:
            print(f"hold      {h['id']}  {h['reason']}  ({h['next']})")
        if not w["dispatch"]:
            print("wave: nothing to dispatch")
        return 0
    if sub in ("status", "next"):
        ids = pos or features(root)
        if sub == "next" and not pos:  # this session's position (session lanes), never another session's
            cur = lane.get("current") or {}
            ids = [cur["feature"]] if cur.get("feature") and ID_RE.match(cur["feature"]) else []
        rows = [feature_state(root, f, cfg, held) for f in ids]
        if sub == "next":
            if not rows:
                print("/team:intake \"<request>\"")
                return 0
            print(json.dumps({"id": rows[0]["id"], "next": rows[0]["next"]}, ensure_ascii=False) if as_json else rows[0]["next"])
            return 0
        for r in rows:  # lean docs (ADJ-41): every status read shows the items whose folder broke the budget
            r["docs_problems"] = len(doc_problems(root, cfg, r["id"])[1])
        if as_json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        if "--waiting" in flags:
            for r in rows:
                for l in waiting_lines(r):
                    print(l)
            return 0
        if not rows:
            print("team: no features yet — start with /team:intake \"<request>\".")
            return 0
        if "--brief" in flags:
            done = [r["id"] for r in rows if r["status"] in ("DELIVERED", "RELEASED")]
            for r in [r for r in rows if r["status"] not in ("DELIVERED", "RELEASED")][:5]:
                print(f"team: {r['id']} · {r['stage']} · {r['status']}{(' ' + r['gate']) if r['gate'] else ''} · applicable gates {','.join(g.split('_')[0] for g in r['gates']) or '—'}{(' · held by session ' + r['held_by']) if r['held_by'] not in ('', 'this') else ''}{(' · docs: ' + str(r['docs_problems']) + ' problem(s)') if r['docs_problems'] else ''} → {r['next']}")
            if done:
                print(f"team: delivered {len(done)}: {', '.join(done)}")
            return 0
        print(table(rows))
        lines = [l for r in rows for l in waiting_lines(r)]
        bad = [f"{r['id']} ({r['docs_problems']})" for r in rows if r["docs_problems"]]
        if bad:
            lines.append(f"Docs problems (ADJ-41, K-118): {', '.join(bad)} → `team.py docs <ID>` lists them")
        stale = cache_problems(root)
        if stale:
            lines.append(f"Superseded research: {len(stale)} topic(s) cached at several versions → `team.py docs`")
        if lines:
            print()
            print("\n".join(lines))
        return 0
    if sub in ("metrics", "scorecard"):
        agg = aggregate(runs(root))
        if sub == "scorecard":
            rs = runs(root)
            card = {"generated_from": max((r.get("ts", "") for r in rs), default=""), "rows": agg}
            path = os.path.join(root, "docs", "team", "metrics", "scorecard.json")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(card, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            print(json.dumps(card, ensure_ascii=False, indent=2) if as_json else f"wrote {os.path.relpath(path, root)} ({len(agg)} rows)")
            return 0
        if as_json:
            print(json.dumps(agg, ensure_ascii=False, indent=2))
            return 0
        print("| Subject | Size | Calls | Turns (median) | Duration s (median) | Rework | Rejected |")
        print("|---|---|---|---|---|---|---|")
        for a in agg:
            print(f"| {a['subject']} | {a['size']} | {a['calls']} | {a['median_turns']} | {a['median_duration_s']} | {a['rework']} | {a['rejections']} |")
        return 0
    print(f"team.py: unknown subcommand {sub}", file=sys.stderr)
    return 64


class _LocalPrefix:
    """Local install (kit inside .claude/team-kit): commands are /team-<name> instead of /team:<name>."""
    def __init__(self, stream):
        self.stream = stream

    def write(self, s):
        return self.stream.write(s.replace("/team:", "/team-"))

    def flush(self):
        return self.stream.flush()


if __name__ == "__main__":
    if kit_dir().replace(os.sep, "/").endswith("/.claude/team-kit"):
        sys.stdout = _LocalPrefix(sys.stdout)
    sys.exit(main(sys.argv[1:]))
