#!/usr/bin/env python3
"""diff-guard.py — facts about a diff that no model should have to grep for (standard library + git only).

Prints one line per fact: kind<TAB>path:line<TAB>detail. It reports, it does not judge and blocks nothing.
  skip-marker        an added line holds a string of profile test.skip_markers (docs are ignored)
  test-deleted       a test file was deleted, or renamed out of the test naming
  assertion-removed  an assertion-looking line left a test file and is not re-added in it (line = the old line)
  lock-broken        an assertion recorded by --lock is missing at the tip, or the locked file is gone
  protected-path     a changed path matches profile protected_paths
  secret             an added line looks like a secret: location and pattern name, NEVER the value
  note               something the reader must know (no effect on the exit code)
A test file = its name matches naming.test_file, or it lies under structure.tests.

Usage: diff-guard.py (--range BASE..TIP | --staged) [--item ID] [--root DIR] [--include-untracked] [--json]
       diff-guard.py --lock ID TEST_FILE... [--reason "<why>"] [--root DIR]
  --range BASE...TIP compares with the merge base; an empty TIP means HEAD. --staged reads the index.
  --include-untracked also reads untracked, not ignored files as added lines.
  --item ID checks that item's test lock; default: the TIP ref, else the current branch, when named team/<ID>,
    team/<ID>-task-<N> or team/<ID>-fix-<N>. No item or no lock file: no lock check.
  --lock records the assertion lines of new red tests, read from disk, in docs/team/features/<ID>/test-lock.json
    of the main worktree; a file may lie in any worktree of the repository (paths are stored repo-relative).
    A re-lock that drops a locked assertion needs --reason; each such change shows as a note.
The profile is `.team/profile.json` of the repository's MAIN worktree.
Exit: 0 ran, nothing found · 1 ran, something found (--lock: a drop without --reason, nothing written)
      · 2 could not run (never a clean result).
"""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter

try:
    import fcntl
except ImportError:  # no flock on this platform: the lock file is written without the cross-process lock
    fcntl = None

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
ITEM_ID = re.compile(r"^[A-Za-z][A-Za-z0-9]*-[A-Za-z0-9-]+$")  # the same rule as team.py ID_RE
TEAM_BRANCH = re.compile(r"^(?:refs/heads/)?team/(.+?)(?:-(?:task|fix)-\d+)?$")
LOCK_CUT = 160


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


def assertion_lines(text):
    """The assertion-looking lines of a file, squashed and cut: a multiset (a list, duplicates kept)."""
    return [squash(t)[:LOCK_CUT] for t in text.split("\n") if ASSERTION.search(t)]


def lock_file(root, item):
    return os.path.join(main_worktree(root), "docs", "team", "features", item, "test-lock.json")


def parse_lock(text, item):
    """The content of a test-lock.json; ValueError when it is not a lock of this item."""
    data = json.loads(text)
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict) or data.get("item") != item:
        raise ValueError(f"not a test lock of {item}")
    strs = lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)
    for p, e in files.items():
        if not (isinstance(e, dict) and isinstance(e.get("locked"), str) and strs(e.get("assertions"))
                and isinstance(e.setdefault("changes", []), list)
                and all(isinstance(c, dict) and isinstance(c.get("at"), str) and isinstance(c.get("reason"), str)
                        and strs(c.get("dropped")) for c in e["changes"])):
            raise ValueError(f"bad entry for {p}")
    return data


def item_of(root, rng, item):
    """The item whose test lock applies: --item, else a TIP ref, else the current branch, named team/<ID>[-task-N|-fix-N]."""
    if item:
        return item
    m = re.match(r"^(.+?)(\.{2,3})(.*)$", rng or "")
    refs = [m.group(3)] if m and m.group(3) else []
    try:
        refs.append(git(root, "symbolic-ref", "--short", "-q", "HEAD").strip())
    except CannotRun:  # detached HEAD: no branch name
        pass
    for ref in refs:
        b = TEAM_BRANCH.match(ref)
        if b and ITEM_ID.match(b.group(1)):
            return b.group(1)
    return ""


def lock_check(root, item, rev):
    """(findings, notes) of the item's test lock against a commit, or against the index when rev is ''."""
    path = lock_file(root, item)
    if not os.path.exists(path):
        return [], []
    shown = f"docs/team/features/{item}/test-lock.json"
    try:
        with open(path, encoding="utf-8") as fh:
            if fcntl:
                fcntl.flock(fh, fcntl.LOCK_SH)  # never read a half-written lock
            data = parse_lock(fh.read(), item)
    except (OSError, ValueError) as e:
        return [], [f"test lock {shown} unreadable ({e}): locked tests not checked"]
    found, notes = [], []
    for p, e in data["files"].items():
        try:
            text = git(root, "show", f"{rev}:{p}")
        except CannotRun:
            found.append(("lock-broken", p, "locked test file is gone at the tip"))
            continue
        have = Counter(assertion_lines(text))
        for a in e["assertions"]:
            if have[a]:
                have[a] -= 1
            else:
                found.append(("lock-broken", p, f"{a[:100]} (locked {e['locked'][:10]})"))
        for c in e["changes"]:
            notes.append(f"lock of {p} changed {c['at'][:10]}: {c['reason']} ({len(c['dropped'])} assertion(s) dropped)")
    return found, notes


def common_dir(top):
    """The repository a worktree belongs to (its shared .git directory), as a real path."""
    try:
        return os.path.realpath(os.path.join(top, git(top, "rev-parse", "--git-common-dir").strip()))
    except CannotRun:
        return ""


def lock(root, item, names, reason):
    """Record the assertion lines of the given test files, read from disk, in the item's test-lock.json."""
    if not ITEM_ID.match(item):
        raise CannotRun(f"bad item ID '{item}' (expected like FEAT-001)")
    top = git(root, "rev-parse", "--show-toplevel").strip()
    real_top = os.path.realpath(top)
    folder = os.path.dirname(lock_file(top, item))
    if not os.path.isdir(folder):
        raise CannotRun(f"no item folder docs/team/features/{item}/ in the main worktree; "
                        f"run it for an item created by team.py new-id")
    new = {}
    for n in names:
        full = os.path.abspath(n)
        full = os.path.join(os.path.realpath(os.path.dirname(full)), os.path.basename(full))
        if not os.path.isfile(full):
            raise CannotRun(f"{n}: no such file")
        try:
            own = os.path.realpath(git(os.path.dirname(full), "rev-parse", "--show-toplevel").strip())
        except CannotRun:
            own = ""
        if own != real_top and not (own and common_dir(own) == common_dir(real_top)):
            raise CannotRun(f"{n} is not in the worktree {top}" + (f" (it is in {own}: give --root {own})" if own else ""))
        # another worktree of the same repository (the item's worktree under .claude/worktrees/): paths are
        # repo-relative, so they are taken from the file's own worktree
        try:
            with open(full, "rb") as fh:
                raw = fh.read()
        except OSError as e:
            raise CannotRun(f"{n}: {e}")
        new[os.path.relpath(full, own).replace(os.sep, "/")] = assertion_lines(raw.decode("utf-8", "replace"))
    reason = squash(reason or "")
    path, out, refused = os.path.join(folder, "test-lock.json"), [], []
    try:
        with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT, 0o644), "r+", encoding="utf-8") as fh:
            if fcntl:
                fcntl.flock(fh, fcntl.LOCK_EX)  # several devs lock tasks of one item at once
            text = fh.read()
            try:
                data = parse_lock(text, item) if text.strip() else {"item": item, "files": {}}
            except ValueError as e:
                raise CannotRun(f"unreadable test lock {path}: {e}")
            now = time.strftime("%Y-%m-%dT%H:%M:%S")
            for p, lines in new.items():
                e = data["files"].get(p)
                dropped = list((Counter(e["assertions"]) - Counter(lines)).elements()) if e else []
                if dropped and not reason:
                    refused.append(f"lock-change\t{p}\t{len(dropped)} locked assertion(s) would be dropped; "
                                   f"re-run with --reason \"<why>\"")
                    continue
                if e is None:
                    data["files"][p] = e = {"locked": now, "assertions": lines, "changes": []}
                e["assertions"] = lines
                if dropped:
                    e["changes"].append({"at": now, "reason": reason, "dropped": dropped})
                    out.append(f"relocked\t{p}\t{len(lines)} assertion(s), dropped {len(dropped)}: {reason}")
                else:
                    out.append(f"locked\t{p}\t{len(lines)} assertion(s)")
                if not lines:
                    out.append(f"note\t{p}\tno assertion-looking line: the lock only sees the file disappear")
            if refused:
                print("\n".join(refused))
                print(f"diff-guard: lock {item}: nothing written")
                return 1
            fh.seek(0)
            fh.truncate()
            json.dump(data, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
    except OSError as e:
        raise CannotRun(f"test lock {path}: {e}")
    print("\n".join(out))
    print(f"diff-guard: lock {item}: {len(new)} file(s)")
    return 0


def guard(root, rng, staged, untracked, item=""):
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
        spec, label, tip = ["--cached"], "staged", ""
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
    item = item_of(root, rng, item)
    if item:
        more, extra = lock_check(root, item, tip)
        found += more
        notes += extra
    return label, len(changes), found, notes


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__.strip())
        return 0
    opt = dict(root=os.getcwd(), rng="", staged=False, untracked=False, json=False, item="", lock=None, reason=None)
    valued = {"--root": "root", "--range": "rng", "--item": "item", "--lock": "lock", "--reason": "reason"}
    files, i = [], 0
    try:
        while i < len(argv):
            a = argv[i]
            if a in valued:
                if i + 1 >= len(argv):
                    raise CannotRun(f"{a} needs a value")
                opt[valued[a]] = argv[i + 1]
                i += 2
                continue
            if a in ("--staged", "--include-untracked", "--json"):
                opt["untracked" if a == "--include-untracked" else a[2:]] = True
            elif opt["lock"] is not None and not a.startswith("-"):
                files.append(a)
            else:
                raise CannotRun(f"unknown argument '{a}' (see --help)")
            i += 1
        if opt["lock"] is not None:
            bad = [f for f, on in (("--range", opt["rng"]), ("--staged", opt["staged"]), ("--item", opt["item"]),
                                   ("--include-untracked", opt["untracked"]), ("--json", opt["json"])) if on]
            if bad:
                raise CannotRun(f"--lock cannot be combined with {', '.join(bad)}")
            if not files:
                raise CannotRun("--lock needs an item ID and at least one test file")
            return lock(opt["root"], opt["lock"], files, opt["reason"])
        if opt["reason"] is not None:
            raise CannotRun("--reason goes with --lock only")
        if opt["item"] and not ITEM_ID.match(opt["item"]):
            raise CannotRun(f"bad item ID '{opt['item']}' (expected like FEAT-001)")
        if bool(opt["rng"]) == opt["staged"]:
            raise CannotRun("give exactly one of --range BASE..TIP or --staged")
        label, n, found, notes = guard(opt["root"], opt["rng"], opt["staged"], opt["untracked"], opt["item"])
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
