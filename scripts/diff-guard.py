#!/usr/bin/env python3
"""diff-guard.py — facts about a diff that no model should have to grep for (standard library + git only).

Prints one line per fact: kind<TAB>path:line<TAB>detail. It reports, it does not judge and blocks nothing.
  skip-marker        an added line holds a string of profile test.skip_markers (docs are ignored)
  test-deleted       a test file was deleted, or renamed out of the test naming
  assertion-removed  an assertion-looking line left a test file and is not re-added in it (line = the old line)
  protected-path     a changed path matches profile protected_paths
  secret             an added line looks like a secret: location and pattern name, NEVER the value
  note               something the reader must know (no effect on the exit code)
A test file = its name matches naming.test_file, or it lies under structure.tests.

Usage: diff-guard.py (--range BASE..TIP | --staged) [--root DIR] [--include-untracked] [--json]
  --range BASE...TIP compares with the merge base; an empty TIP means HEAD. --staged reads the index.
  --include-untracked also reads untracked, not ignored files as added lines.
The profile is `.team/profile.json` of the repository's MAIN worktree.
Exit: 0 ran, nothing found · 1 ran, something found · 2 could not run (never a clean result).
"""
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teamlib  # noqa: E402  (glob matching, one implementation for hooks and guard)

# The only copy of the secret patterns; skills/commit/references/secret-patterns.md explains how to read a hit.
SECRETS = [
    ("password", re.compile(r"(?i)(password|passwd|pwd)\s*[:=]\s*['\"][^'\"]{4,}")),
    ("key-or-token", re.compile(r"(?i)(secret|token|api[_-]?key|access[_-]?key)\s*[:=]\s*['\"][^'\"]{8,}")),
    ("private-key", re.compile(r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github-token", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("slack-token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("password-in-url", re.compile(r"://[^/\s:@]+:[^/\s@]+@")),
]
ASSERTION = re.compile(r"\bassert\w*|\bASSERT_\w+|\bEXPECT_\w+|\bexpect\w*\s*\(|\.should\b|\brequire\.\w+\s*\(|\bverify\w*\s*\(|\bt\.(?:Error|Fatal)\w*\s*\(")
DOC = re.compile(r"(?i)\.(md|rst|adoc|txt)$")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
MAX_UNTRACKED = 2 * 1024 * 1024


class CannotRun(Exception):
    pass


def git(root, *args):
    try:
        p = subprocess.run(["git", "-C", root, "-c", "core.quotePath=false", *args], capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        raise CannotRun(f"git: {e}")
    if p.returncode:
        raise CannotRun(f"git {args[0]}: {p.stderr.decode('utf-8', 'replace').strip()[:200] or p.returncode}")
    return p.stdout.decode("utf-8", "replace")


def main_worktree(root):
    for line in git(root, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            return line[len("worktree "):]
    return root


def commit(root, rev):
    if rev.startswith("-"):
        raise CannotRun(f"bad revision '{rev}'")
    try:
        return git(root, "rev-parse", "--verify", "--quiet", "--end-of-options", rev + "^{commit}").strip()
    except CannotRun:
        raise CannotRun(f"unknown revision '{rev}'")


def resolve(root, rng):
    m = re.match(r"^(.+?)(\.{2,3})(.*)$", rng)
    if not m:
        raise CannotRun(f"bad range '{rng}' (expected BASE..TIP or BASE...TIP)")
    base, tip = commit(root, m.group(1)), commit(root, m.group(3) or "HEAD")
    if m.group(2) == "...":
        base = git(root, "merge-base", base, tip).strip()
    return base, tip


def unquote(path):
    """Undo git's C-style quoting of unusual paths in a diff header."""
    path = path.rstrip("\t")
    if len(path) >= 2 and path[0] == path[-1] == '"':
        path = path[1:-1].encode("utf-8").decode("unicode_escape").encode("latin-1", "replace").decode("utf-8", "replace")
    return path


def name_status(root, spec):
    """[(status letter, old path, new path)] of the diff."""
    parts = git(root, "diff", "--no-ext-diff", "--name-status", "-M", "-z", *spec).split("\0")
    out, i = [], 0
    while i < len(parts) and parts[i]:
        st = parts[i][0]
        if st in "RC":
            out.append((st, parts[i + 1], parts[i + 2]))
            i += 3
        else:
            out.append((st, parts[i + 1], parts[i + 1]))
            i += 2
    return out


def hunks(root, spec):
    """[(old path, new path, [(line, text) removed], [(line, text) added])] per file with text changes."""
    text = git(root, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--src-prefix=a/", "--dst-prefix=b/",
               "-M", "--unified=0", *spec)
    files, cur, old, minus, plus = [], None, "", 0, 0
    oline = nline = 0
    for line in text.split("\n"):
        if minus or plus:  # inside a hunk: content lines only, whatever they look like
            if line.startswith("-") and minus:
                cur[2].append((oline, line[1:]))
                oline, minus = oline + 1, minus - 1
                continue
            if line.startswith("+") and plus:
                cur[3].append((nline, line[1:]))
                nline, plus = nline + 1, plus - 1
                continue
            if line.startswith("\\"):
                continue
            minus = plus = 0
        if line.startswith("diff --git "):
            cur, old = None, ""
        elif line.startswith("--- "):
            old = unquote(line[4:])
        elif line.startswith("+++ "):
            new = unquote(line[4:])
            strip = lambda p: "" if p == "/dev/null" else p[2:]
            cur = (strip(old), strip(new), [], [])
            files.append(cur)
        else:
            m = HUNK.match(line)
            if m and cur is not None:
                oline, nline = int(m.group(1)), int(m.group(3))
                minus = 1 if m.group(2) is None else int(m.group(2))
                plus = 1 if m.group(4) is None else int(m.group(4))
    return files


def squash(s):
    return re.sub(r"\s+", " ", s).strip()


def load_profile(root):
    path = os.path.join(main_worktree(root), ".team", "profile.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            prof = json.load(fh)
    except (OSError, ValueError) as e:
        raise CannotRun(f"unreadable profile {path}: {e}")
    if not isinstance(prof, dict):
        raise CannotRun(f"unreadable profile {path}: not a JSON object")
    return prof


def guard(root, rng, staged, untracked):
    root = git(root, "rev-parse", "--show-toplevel").strip()
    found, notes = [], []
    prof = load_profile(root)
    if prof is None:
        notes.append("no .team/profile.json: skip markers and test naming are unknown; protected paths = the kit default")
    prof = prof or {}
    markers = [m for m in teamlib.get(prof, "test.skip_markers", []) or [] if m]
    naming = teamlib.get(prof, "naming.test_file", "") or ""
    globs = [g for g in (teamlib.test_glob(n) for n in ([naming] if isinstance(naming, str) else naming)) if g.strip("*")]
    folder = (teamlib.get(prof, "structure.tests", "") or "").strip().strip("/")
    folder = "" if folder in ("colocated", ".") else folder
    protected = list(teamlib.get(prof, "protected_paths", []) or []) if prof else list(teamlib.DEFAULT_PROTECTED)
    if prof and not (globs or folder):
        notes.append("profile names no test files (naming.test_file, structure.tests): deleted tests and assertions not checked")

    def is_test(p):
        return bool(p) and (any(teamlib.glob_match(p, g) for g in globs) or bool(folder and p.startswith(folder + "/")))

    if staged:
        spec, label = ["--cached"], "staged"
    else:
        base, tip = resolve(root, rng)
        spec, label = [base, tip], f"{rng} ({base[:8]}..{tip[:8]})"
        if tip == git(root, "rev-parse", "HEAD").strip():
            dirty = [l for l in git(root, "status", "--porcelain").splitlines() if not l.startswith("??")]
            if dirty:
                notes.append(f"{len(dirty)} uncommitted change(s) in this worktree are not in the range")

    changes, files = name_status(root, spec), hunks(root, spec)
    for st, old, new in changes:
        for p in dict.fromkeys((old, new)):
            hit = next((g for g in protected if teamlib.glob_match(p, g)), None)
            if hit:
                found.append(("protected-path", p, f"{st} matches '{hit}'"))
        if st == "D" and is_test(old):
            found.append(("test-deleted", old, "test file deleted"))
        elif st == "R" and is_test(old) and not is_test(new):
            found.append(("test-deleted", old, f"renamed to {new}, no longer a test file by the profile"))
    if untracked:
        for p in filter(None, git(root, "ls-files", "-o", "--exclude-standard", "-z").split("\0")):
            full = os.path.join(root, p)
            changes.append(("?", p, p))
            hit = next((g for g in protected if teamlib.glob_match(p, g)), None)
            if hit:
                found.append(("protected-path", p, f"untracked, matches '{hit}'"))
            try:
                if os.path.islink(full) or os.path.getsize(full) > MAX_UNTRACKED:
                    raise OSError("link or over 2 MB")
                with open(full, "rb") as fh:
                    raw = fh.read()
            except OSError as e:
                notes.append(f"untracked {p} not read: {e}")
                continue
            if b"\0" not in raw:
                files.append(("", p, [], list(enumerate(raw.decode("utf-8", "replace").split("\n"), 1))))

    readded = {}
    for _, new, _, added in files:
        if is_test(new):
            for _, t in added:
                readded.setdefault(squash(t), new)
    for old, new, removed, added in files:
        gone = {}
        for _, t in removed:
            gone[squash(t)] = gone.get(squash(t), 0) + 1
        for n, t in added:
            for name, rx in SECRETS:
                if rx.search(t):
                    found.append(("secret", f"{new}:{n}", name))
                    break
            hit = next((m for m in markers if m in t), None) if not DOC.search(new) else None
            if hit:
                if gone.get(squash(t)):  # the same line moved inside the file: not new
                    gone[squash(t)] -= 1
                else:
                    found.append(("skip-marker", f"{new}:{n}", f"'{hit}'" + ("" if is_test(new) else " (outside the test files)")))
        if is_test(old) and new:  # a deleted file is one test-deleted line, not one line per assertion
            back = {}
            for _, t in added:
                back[squash(t)] = back.get(squash(t), 0) + 1
            for n, t in removed:
                key = squash(t)
                if not ASSERTION.search(t):
                    continue
                if back.get(key):
                    back[key] -= 1
                    continue
                where = readded.get(key)
                found.append(("assertion-removed", f"{old}:{n}", key[:100] + (f" (now in {where})" if where and where != new else "")))
    return label, len(changes), found, notes


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__.strip())
        return 0
    opt = dict(root=os.getcwd(), rng="", staged=False, untracked=False, json=False)
    i = 0
    try:
        while i < len(argv):
            a = argv[i]
            if a in ("--root", "--range"):
                if i + 1 >= len(argv):
                    raise CannotRun(f"{a} needs a value")
                opt["root" if a == "--root" else "rng"] = argv[i + 1]
                i += 2
                continue
            if a not in ("--staged", "--include-untracked", "--json"):
                raise CannotRun(f"unknown argument '{a}' (see --help)")
            opt["untracked" if a == "--include-untracked" else a[2:]] = True
            i += 1
        if bool(opt["rng"]) == opt["staged"]:
            raise CannotRun("give exactly one of --range BASE..TIP or --staged")
        label, n, found, notes = guard(opt["root"], opt["rng"], opt["staged"], opt["untracked"])
    except CannotRun as e:
        print(f"diff-guard: COULD NOT RUN ({e}) — this is not a clean result", file=sys.stderr)
        return 2
    counts = {}
    for kind, _, _ in found:
        counts[kind] = counts.get(kind, 0) + 1
    if opt["json"]:
        print(json.dumps(dict(range=label, files=n, counts=counts, notes=notes,
                              findings=[dict(kind=k, at=p, detail=d) for k, p, d in found]), ensure_ascii=False, indent=1))
    else:
        for k, p, d in found:
            print(f"{k}\t{p}\t{d}")
        for t in notes:
            print(f"note\t-\t{t}")
        print(f"diff-guard: {label}: {n} file(s), {len(found)} finding(s)"
              + (" — " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) if counts else ""))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
