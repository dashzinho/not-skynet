"""Changing the product safely, for the person who works on it: every change is made in a worktree (its own folder and branch),
tested there with the whole self-test, and only then merged into what runs. The assistant himself never does: in his own
sessions this tool refuses, and so does the guard (app/core/engine/guard/changegate.py). An installation whose product has
commits of its own no longer takes the next version.

  change.py start <name>              a worktree for the change; prints its folder (edit the same files there)
  change.py test <name>               the whole self-test, run on the worktree's code
  change.py finish <name> [-m TEXT]   commit, test, then merge into main; the worktree is removed when it is done. A restart
                                      makes it live
  change.py drop <name>               throw the change away
  change.py list                      changes in progress (one older than 7 days is marked "old": finish or drop it)
"""
import json, os, re, subprocess, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import fixguard as G

MAIN = P.ROOT
WORK = os.path.join(P.STATE, "work")
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
LINKED = (os.path.join("app", "node_modules"), os.path.join("downloads", "model"))   # not in git, only read: the worktree links to the real ones


def git(*a, cwd=None, check=True):
    r = subprocess.run(["git", "-C", cwd or MAIN, *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a[:3])}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def folder(name):
    return os.path.join(WORK, name)


def branch_of(name):
    try:
        return git("rev-parse", "--abbrev-ref", "HEAD", cwd=folder(name))
    except RuntimeError:
        return None


def off_branch(name, branch):
    """Why nothing can be committed in this folder as it stands, or ''. (A commit made on no branch is lost with the folder.)"""
    return "" if str(branch or "").startswith("change/") else f"its folder {P.fwd(folder(name))} is not on a branch of its own ({branch or 'none'}): put it back on one first (git switch)"


def start(name):
    if G.his():
        return {"ok": False, "error": G.NOT_HIS}
    d = folder(name)
    if os.path.isdir(d) and branch_of(name):
        off = off_branch(name, branch_of(name))
        if off:
            return {"ok": False, "error": off, "folder": d}
        furnish(d)
        return {"ok": True, "folder": d, "branch": branch_of(name), "note": "already started: carry on there"}
    os.makedirs(WORK, exist_ok=True)
    branch = f"change/{time.strftime('%Y-%m-%d')}-{name}"
    git("worktree", "prune", check=False)
    exists = bool(git("branch", "--list", branch, check=False))
    git("worktree", "add", d, branch) if exists else git("worktree", "add", "-b", branch, d, G.trunk())
    furnish(d)
    return {"ok": True, "folder": d, "branch": branch,
            "next": f"edit the files under {P.fwd(d)} (same layout as the product folder), then change.py finish {name}"}


def furnish(d):
    """What a worktree needs to run its tests and git does not hold."""
    for x in (*LINKED, "model"):                      # (the last: only where a copy from before 29 Dec 2026 has it, and it leads nowhere now)
        src, dst = P.MODEL if x.endswith("model") else os.path.join(MAIN, x), os.path.join(d, x)
        if os.path.lexists(dst) and not os.path.exists(dst):
            os.rmdir(dst)                             # (a link to a folder that has moved: the link alone)
        elif x == "model":
            continue
        if os.path.isdir(src) and not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            subprocess.run(["cmd", "/c", "mklink", "/J", dst, src], capture_output=True)
    own_venv(d)


def own_venv(d):
    """A small venv of the worktree's own that borrows the real one's packages (read only). Never a link to the real
    venv: code in the worktree (older code, a change being tried) may write into its venv, and must not reach the one
    that runs Assistant."""
    v = os.path.join(d, "venv")
    if os.path.exists(os.path.join(v, "Scripts", "python.exe")):
        return
    home = ""
    try:
        with open(os.path.join(MAIN, "venv", "pyvenv.cfg"), encoding="utf-8") as f:
            home = next((l.split("=", 1)[1].strip() for l in f if l.strip().lower().startswith("home")), "")
    except OSError:
        pass
    base = os.path.join(home, "python.exe") if home else sys.executable
    subprocess.run([base, "-m", "venv", "--without-pip", v], capture_output=True, timeout=180)
    sp = os.path.join(v, "Lib", "site-packages")
    os.makedirs(sp, exist_ok=True)
    real = os.path.join(MAIN, "venv", "Lib", "site-packages")
    # (named to be read last: the product's own venv has a path file that leads to ITS app/core, and read first it put
    # the product's modules in front of the workspace's: a change to one of them was tested against the old copy)
    with open(os.path.join(sp, "zz_borrow_notskynet_packages.pth"), "w", encoding="utf-8") as f:
        f.write(f"import site; site.addsitedir({real!r})" + chr(10))


def selftest(name, only=()):
    """The whole self-test on the worktree's code (not on what runs). only: these cases of it."""
    d = folder(name)
    env = {**os.environ, "NOTSKYNET_ROOT": d, "PYTHONPATH": os.pathsep.join((os.path.join(d, "app", "core", "engine", "settings"), os.path.join(d, "app", "features", "abilities", "apps"), os.path.join(d, "app", "core", "memory"))), "NOTSKYNET_MAIN": MAIN}
    try:
        # below normal priority (the tests it starts inherit it): a thousand checks and their processes must never make
        # his screen stutter or his voice wait (24 Nov 2026: the stage slowed down while a change was being tested)
        low = 0x00004000 | 0x08000000 if os.name == "nt" else 0
        r = subprocess.run([P.PY, os.path.join(d, "tests", "selftest.py"), *(["--only", *only] if only else [])], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", cwd=d, env=env, timeout=1500, creationflags=low)
    except subprocess.TimeoutExpired:
        return False, "the self-test did not finish in 25 minutes", []
    lines = (r.stdout or "").strip().splitlines()
    if only:                                           # (cases by themselves answer in one line, and always exit 0)
        try:
            o = json.loads(next(l for l in reversed(lines) if l.startswith("RESULT "))[7:])
        except (StopIteration, ValueError):
            return False, "its test gave no result", []
        return bool(o["passed"]) and not o["fails"], f"{o['passed']} passed, {len(o['fails'])} failed", o["fails"][:10]
    summary = next((l for l in reversed(lines) if re.search(r"\d+ passed", l)), (r.stderr or "no result").strip().splitlines()[-1:][0] if (r.stderr or "").strip() else "no result")
    failed = [l.strip() for l in lines if l.strip().startswith(("FAIL", "✗", "x "))][:10]
    return r.returncode == 0, summary, failed


def commit(name, message):
    d = folder(name)
    git("add", "-A", cwd=d)
    if git("status", "--porcelain", cwd=d):
        git("commit", "-q", "-m", message or f"{name}", cwd=d)
    base = git("merge-base", G.trunk(), "HEAD", cwd=d)
    return int(git("rev-list", "--count", f"{base}..HEAD", cwd=d) or 0)


def remove(name):
    d = folder(name)
    for x in (*LINKED, "model"):                       # (the last: a copy from before 29 Dec 2026) unlink the borrowed folders first: never delete through them
        p = os.path.join(d, x)
        if os.path.isdir(p) or is_link(p):
            subprocess.run(["cmd", "/c", "rmdir", p], capture_output=True)
        if os.path.lexists(p):
            raise RuntimeError(f"could not unlink {p}; the worktree was left in place so nothing real is deleted through it")
    git("worktree", "remove", "--force", d, check=False)
    if os.path.isdir(d):
        # git can fail to delete it on Windows (22 Nov 2026: "Invalid argument", the worktree's own venv): delete it
        # here, but only once nothing inside is a link, so nothing real is ever deleted through one
        links = [os.path.join(r, n) for r, ds, fs in os.walk(d) for n in ds + fs if is_link(os.path.join(r, n))]
        if links:
            raise RuntimeError(f"{len(links)} links are still inside {d} (e.g. {links[0]}); it was left in place")
        import shutil, stat
        try:
            shutil.rmtree(d, onerror=lambda f, path, _: (os.chmod(path, stat.S_IWRITE), f(path)))
        except OSError:                      # (a program has a file of it open: what is merged is merged, and "left" says what stands there)
            pass
    git("worktree", "prune", check=False)


def is_link(p):
    """A symlink or a Windows junction (rmtree must never go through one)."""
    try:
        return os.path.islink(p) or (hasattr(os.path, "isjunction") and os.path.isjunction(p)) or             bool(getattr(os.lstat(p), "st_file_attributes", 0) & 0x400)          # FILE_ATTRIBUTE_REPARSE_POINT
    except OSError:
        return False


def finish(name, message):
    if G.his():
        return {"ok": False, "error": G.NOT_HIS}
    if not os.path.isdir(folder(name)):
        return {"ok": False, "error": f"no change called {name}", "hint": "change.py list"}
    branch = branch_of(name)
    off = off_branch(name, branch)
    if off:
        return {"ok": False, "error": off}
    if not commit(name, message):
        return {"ok": False, "error": "the change changes nothing yet"}
    base = git("merge-base", G.trunk(), "HEAD", cwd=folder(name))
    no = not_for_everyone(base, folder(name))
    if no:
        return {"ok": False, "error": no, "hint": "everything in the product can be read by anybody. Make the example up, then put the commits together "
                f"(git reset --soft {base[:10]}) and run this again"}
    at = git("rev-parse", "HEAD", cwd=folder(name))
    ok, summary, failed = selftest(name)
    if not ok:
        return {"ok": False, "error": f"the self-test failed on the change: {summary}", "failed": failed,
                "hint": f"fix it in {P.fwd(folder(name))} and run finish again (nothing was merged)"}
    code, said = merge(branch, tested_tree(name, at))
    if code:
        return {"ok": False, "error": said or "the merge failed", "branch": branch, "hint": "the branch is kept; nothing that runs was changed"}
    remove(name)
    git("branch", "-d", branch, check=False)
    left = gone(name, branch)
    ahead = git("rev-list", "--count", "--first-parent", f"origin/{G.trunk()}..{G.trunk()}", check=False)
    return {"ok": True, "merged": branch, "tests": summary, "said": said, "next": "a restart makes it live",
            **({"published": f"no: {ahead} change{'s' if ahead != '1' else ''} here not on GitHub yet"} if ahead.isdigit() and ahead != "0" else {}),
            **({"left": left} if left else {})}


def not_for_everyone(base, d):
    """Something personal in what a push would make public and the self-test does not read, or '': the commit messages, and lines
    that one commit brought and a later one took out again."""
    sys.path.insert(0, os.path.join(P.ROOT, "app", "core", "engine", "guard"))
    import scrub
    added = lambda t: {x[1:] for x in t.splitlines() if x.startswith("+") and not x.startswith("+++")}
    between = added(git("log", "-p", "--format=", f"{base}..HEAD", cwd=d)) - added(git("diff", base, "HEAD", cwd=d))
    found = [f"a commit message has {x}" for x in scrub.findings(git("log", "--format=%B", f"{base}..HEAD", cwd=d))]
    found += [f"an earlier commit of it has {x.split(' (line')[0]}" for x in scrub.findings("\n".join(sorted(between)))]
    return "; ".join(sorted(set(found))[:4])


def tested_tree(name, at):
    """What the self-test ran on, as git's name for the whole of it, or '' when the copy was changed meanwhile."""
    d = folder(name)
    if git("rev-parse", "HEAD", cwd=d) != at or git("status", "--porcelain", cwd=d):
        return ""
    return git("rev-parse", f"{at}^{{tree}}", cwd=d)


def merge(branch, tested):
    """fixguard.py's merge, in this process: only so can it be told what was tested. -> (its exit code, what it said)"""
    import contextlib, io
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = G.merge(branch, tested)
    except Exception as e:
        return 1, f"{out.getvalue().strip()} the merge failed ({type(e).__name__}: {e})".strip()
    return code, out.getvalue().strip()


def drop(name):
    branch = branch_of(name)
    remove(name)
    if branch and branch.startswith("change/"):
        git("branch", "-D", branch, check=False)
    left = gone(name, branch if branch != "HEAD" else None)
    if left:                         # 22 Nov 2026: it said ok while the folder and the branch were still there
        return {"ok": False, "error": "not everything was removed: " + ", ".join(left)}
    return {"ok": True, "dropped": name}


def gone(name, branch):
    """What is still there of a change that was removed (empty: all of it went)."""
    left = []
    if os.path.isdir(folder(name)):
        left.append(f"its folder {P.fwd(folder(name))}")
    if branch and git("branch", "--list", branch, check=False):
        left.append(f"its branch {branch}")
    return left


OLD_DAYS = 7


def age_days(name, now=None):
    """How many days ago a change was started: when its folder was made (on Windows; elsewhere the oldest time kept)."""
    try:
        st = os.stat(folder(name))
        made = getattr(st, "st_birthtime", None) or min(st.st_ctime, st.st_mtime)
        return max(0, int(((now or time.time()) - made) // 86400))
    except OSError:
        return 0


def listing(now=None):
    # (15 Dec 2026: changes that were started and never finished stayed for weeks, each with a venv and a branch that
    # drifts from main; nothing said so. One older than a week is marked, and counted in a note)
    out = []
    if os.path.isdir(WORK):
        for n in sorted(x for x in os.listdir(WORK) if not x.startswith(".")):
            b = branch_of(n)
            if b:
                dirty = bool(git("status", "--porcelain", cwd=folder(n), check=False))
                days = age_days(n, now)
                out.append({"name": n, "branch": b, "uncommitted": dirty, "days": days, **({"old": True} if days > OLD_DAYS else {})})
    old = [c["name"] for c in out if c.get("old")]
    return {"ok": True, "changes": out,
            **({"note": f"{len(old)} older than {OLD_DAYS} days ({', '.join(old)}): finish or drop each (change.py finish|drop <name>)"} if old else {})}


def main(a):
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return 0
    cmd, rest, msg = a[0], a[1:], ""
    if "-m" in rest:
        i = rest.index("-m"); msg = " ".join(rest[i + 1:]); rest = rest[:i]
    if cmd == "list":
        r = listing()
    elif G.his():
        r = {"ok": False, "error": G.NOT_HIS}
    elif not rest or not NAME.match(rest[0]):
        r = {"ok": False, "error": "give a short name: lowercase letters, digits and dashes"}
    else:
        name = rest[0]
        msg = msg or " ".join(rest[1:])                   # (said without -m, it was thrown away: commits with a bare name)
        r = {"start": lambda: start(name), "test": lambda: dict(zip(("ok", "tests", "failed"), selftest(name))),
             "finish": lambda: finish(name, msg), "drop": lambda: drop(name)}.get(cmd, lambda: {"ok": False, "error": f"unknown command {cmd}"})()
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        sys.exit(main(sys.argv[1:]))
    except RuntimeError as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        sys.exit(1)
