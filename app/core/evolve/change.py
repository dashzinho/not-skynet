"""Changing the product safely: every change to the product folder is made in a worktree (its own folder and branch),
tested there with the whole self-test, and only then merged into what runs (or kept as a proposal). The change gate
(app/core/engine/guard/changegate.py) refuses edits to the product in place, so this is the only way in.

  change.py start <name>              a worktree for the change; prints its folder (edit the same files there)
  change.py test <name>               the whole self-test, run on the worktree's code
  change.py finish <name> [-m TEXT]   commit, test, then merge into main (developer mode) or make it a proposal;
                                      the worktree is removed when it is done. A restart makes it live. Not for a fix
                                      that waits for their answer: that is kept, and merged with fixguard.py on a yes
  change.py keep <key> --say "what goes wrong, in one plain sentence" [--item OPEN-ITEM] [-m TEXT]
                                      commit and test a fix, and put it on the record of fixes (evolve/fixes.py): its
                                      branch waits for their yes or no, its folder is removed (the nightly self-review)
  change.py retest <key>              a fix main has overtaken: closes it when its own test passes on today's main and
                                      main changed every product file it mends, otherwise brings it up to date in its
                                      folder, to be kept again
  change.py drop <name> [--force]     throw the change away. A fix that waits for an answer keeps its branch: tidying up is
                                      not a no (that is fixes.py refuse), and only --force deletes it all the same. A copy of
                                      a fix on record that never was in main is kept (<state>/backups/fixes)
  change.py list                      changes in progress (one older than 7 days is marked "old": finish or drop it)
"""
import json, os, re, subprocess, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import fixes as F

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


# (26 Dec 2026: every night's fixes went on one branch called "nightly": two problems could only be answered together,
# a no to one had no name to be kept under, and the next night's clean-up deleted both)
NAMELESS = "one change per problem, named after the problem (its key in openitems.py), not after the night it was made in"


def off_branch(name, branch, w=None):
    """Why nothing can be committed in this folder as it stands, or ''. (A commit made on no branch is lost with the
    folder, and the record then names a branch called "HEAD".)"""
    if not str(branch or "").startswith("change/"):
        return f"its folder {P.fwd(folder(name))} is not on a branch of its own ({branch or 'none'}): put it back on one first (git switch)"
    if w and branch != w["branch"]:
        return f"its folder is on {branch}, and the fix that waits is on {w['branch']}: git -C {P.fwd(folder(name))} switch {w['branch']}"
    return ""


def start(name):
    if F.NO_KEY.match(name):
        return {"ok": False, "error": NAMELESS}
    d = folder(name)
    if os.path.isdir(d) and branch_of(name):
        w = F.waits(name)
        if w and branch_of(name) != w["branch"]:          # (left so by something that was cut off; edits come along, or git says why not)
            git("switch", "-q", w["branch"], cwd=d, check=False)
        off = off_branch(name, branch_of(name), w)
        if off:
            return {"ok": False, "error": off, "folder": d}
        furnish(d)
        return {"ok": True, "folder": d, "branch": branch_of(name), "note": "already started: carry on there"}
    no = F.blocked(name)
    if no:
        return {"ok": False, "error": no}
    os.makedirs(WORK, exist_ok=True)
    w = F.waits(name)                                 # (a fix on record is carried on where it is, not begun again)
    branch = w["branch"] if w else f"change/{time.strftime('%Y-%m-%d')}-{name}"
    git("worktree", "prune", check=False)
    exists = bool(git("branch", "--list", branch, check=False))
    git("worktree", "add", d, branch) if exists else git("worktree", "add", "-b", branch, d, "main")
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
    base = git("merge-base", "main", "HEAD", cwd=d)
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
        shutil.rmtree(d, onerror=lambda f, path, _: (os.chmod(path, stat.S_IWRITE), f(path)))
    git("worktree", "prune", check=False)


def is_link(p):
    """A symlink or a Windows junction (rmtree must never go through one)."""
    try:
        return os.path.islink(p) or (hasattr(os.path, "isjunction") and os.path.isjunction(p)) or             bool(getattr(os.lstat(p), "st_file_attributes", 0) & 0x400)          # FILE_ATTRIBUTE_REPARSE_POINT
    except OSError:
        return False


def finish(name, message, keep=False, say="", item=""):
    if not os.path.isdir(folder(name)):
        return {"ok": False, "error": f"no change called {name}", "hint": "change.py list"}
    branch, w = branch_of(name), F.waits(name, branch_of(name))
    off = off_branch(name, branch, w)
    if off:
        return {"ok": False, "error": off}
    if w and not keep:
        # (their yes was to what was tested then, and is given to that: fixguard.py merge)
        return {"ok": False, "error": f"{w['key']!r} is a fix that waits for their answer, so it is not finished like another change",
                "hint": f"changed it? change.py keep {w['key']}. On their yes: fixguard.py merge {w['branch']}"}
    if not keep and P.settings().get("developer") and not F.attended() and F.record_of(name):
        return {"ok": False, "error": f"{F.slug(name)!r} is on the record of fixes, so putting it in needs their yes, and nobody attends this run", "hint": f"change.py keep {F.slug(name)}"}
    if keep:
        no = cannot_keep(name, say, item)
        if no:
            return {"ok": False, "error": no}
    n = commit(name, message)
    if not n:
        return {"ok": False, "error": "the change changes nothing yet"}
    # (their no is looked for before the five minutes of tests, by the files too: only now are they known)
    base = git("merge-base", "main", "HEAD", cwd=folder(name))
    files = git("-c", "core.quotepath=off", "diff", "--name-only", "--no-renames", base, "HEAD", cwd=folder(name)).splitlines()
    no = F.blocked(name, item, files, say, branch) if keep else F.blocked(name, branch=branch)
    if no:
        return {"ok": False, "error": no, "hint": "nothing was thrown away: the change is still in its folder"}
    at = git("rev-parse", "HEAD", cwd=folder(name))
    ok, summary, failed = selftest(name)
    if not ok:
        return {"ok": False, "error": f"the self-test failed on the change: {summary}", "failed": failed,
                "hint": f"fix it in {P.fwd(folder(name))} and run finish again (nothing was merged)"}
    if keep:
        old = F.waits(name) or {}
        F.put(name, item, problem=F.one_line(say) or old.get("problem"), branch=branch, commit=git("rev-parse", "HEAD", cwd=folder(name)),
              base=base, files=files, tests=summary)
        # its folder goes, its branch stays. (26 Dec 2026: the folder was left, the next night cleared it with drop,
        # and drop deleted the branch with the fix that waited for a yes)
        try:
            remove(name)
        except RuntimeError as e:
            return {"ok": True, "branch": branch, "tests": summary, "note": f"on record, it waits for an answer; its folder is still there ({e})"}
        return {"ok": True, "branch": branch, "tests": summary, "note": "on record: it waits for their yes or no (fixes.py waiting); nothing was merged"}
    fg = [P.PY, os.path.join(P.EVOLVE, "fixguard.py")]
    if P.settings().get("developer"):
        code, said = merge(branch, tested_tree(name, at))
        if code:
            return {"ok": False, "error": said or "the merge failed", "branch": branch,
                    "hint": "the branch is kept; nothing that runs was changed"}
        remove(name)
        git("branch", "-d", branch, check=False)
        left = gone(name, branch)
        return {"ok": True, "merged": branch, "tests": summary, "said": said, "next": "a restart makes it live (ask the person first)",
                **({"left": left} if left else {})}
    r = subprocess.run(fg + ["propose", branch], capture_output=True, text=True, encoding="utf-8", errors="replace")
    remove(name)
    return {"ok": r.returncode == 0, "proposed": (r.stdout or r.stderr).strip(), "tests": summary,
            "note": "product changes are proposals outside developer mode: fill in its WHY.md"}


def tested_tree(name, at):
    """What the self-test ran on, as git's name for the whole of it, or '' when the copy was changed meanwhile."""
    d = folder(name)
    if git("rev-parse", "HEAD", cwd=d) != at or git("status", "--porcelain", cwd=d):
        return ""
    return git("rev-parse", f"{at}^{{tree}}", cwd=d)


def merge(branch, tested):
    """fixguard.py's merge, in this process: only so can it be told what was tested. -> (its exit code, what it said)"""
    import contextlib, io
    import fixguard
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = fixguard.merge(branch, tested)
    except Exception as e:
        return 1, f"{out.getvalue().strip()} the merge failed ({type(e).__name__}: {e})".strip()
    return code, out.getvalue().strip()


def cannot_keep(name, say, item=""):
    """Why this fix cannot go on record as it is given, or ''. Asked before the tests run."""
    if F.NO_KEY.match(name):
        return NAMELESS
    if not F.one_line(say) and not F.waits(name):
        return 'say what goes wrong without this fix, in one plain sentence they will hear: keep KEY --say "..."'
    if F.STATE_WORDS.search(say):
        return "--say is about the problem only. Whether the fix is tested, waiting or merged is looked up when it is offered"
    return F.blocked(name, item)


def retest(name):
    """A fix main has overtaken since its test. Its own test alone, on today's main without the fix: when that passes
    the problem is gone, whoever solved it and under whatever name. Otherwise main is merged into the branch, and the
    fix is kept again (which tests it whole). (26 Dec 2026: a fix was offered that had been live for two days.)
    One test may cover only a part of what a fix mends: with a product file in it that main has not changed since, it
    is not closed here, and that file is named."""
    w = F.waits(name)
    if not w:
        return {"ok": False, "error": f"no fix {name!r} waits for an answer", "hint": "fixes.py list"}
    r = start(name)
    if not r["ok"]:
        return r
    d, branch = folder(name), w["branch"]
    if git("status", "--porcelain", cwd=d):
        return {"ok": False, "error": "its folder has edits that are not committed: carry on there, then keep it", "folder": d}
    # only the cases the fix brought with it: one it changed may be passing on main for what it said before
    # (as it was kept, not as the branch is now: main may have been merged into it since, with tests of its own, and one
    # of those passes on main whatever became of the problem)
    own = [f for f in git("diff", "--name-only", "--diff-filter=A", "--no-renames", w["base"], w["commit"], "--", "tests/cases", cwd=d).splitlines()
           if f.endswith(".py")]
    left = []
    ok, summary = passes_on_main(name, w["commit"], own) if own else (False, "")
    if ok:
        moved = set(git("-c", "core.quotepath=off", "diff", "--name-only", "--no-renames", w["base"], "main").splitlines())
        left = [f for f in F.product_files(w.get("files")) if f not in moved]
        if not left:
            F.over(w["key"], "closed", f"main does it already: its own test passes there without it ({summary})")
            return {**drop(name), "solved": True, "tests": summary}
    m = subprocess.run(["git", "-C", d, "merge", "-q", "--no-edit", "main"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if m.returncode:
        git("merge", "--abort", cwd=d, check=False)
        return {"ok": False, "error": "main and this fix change the same lines: put them together by hand", "folder": d,
                "hint": f"git -C {P.fwd(d)} merge main, settle it, then change.py keep {name}"}
    if left:
        return {"ok": True, "solved": False, "folder": d, "branch": branch, "own_test_passes_on_main": True, "not_changed_on_main": left,
                "next": f"up to date with main, which does part of it already. Is what it does in {', '.join(left[:4])} still needed? Then write a test for that part, which fails "
                        f"on main, and change.py keep {name} --say \"what still goes wrong\". If not: fixes.py solved {name} \"why\""}
    return {"ok": True, "solved": False, "folder": d, "branch": branch, "next": f"up to date with main: change.py keep {name} tests it whole"}


def passes_on_main(name, commit, own):
    """(whether these cases of that commit pass on today's main without the fix, the summary). In a folder of its own
    beside the fix's: its folder never leaves its branch, so a run that is cut off here leaves nothing half way."""
    tmp = f".on-main-{name}"                              # (no name a change can have; listing leaves it out)
    if os.path.isdir(folder(tmp)):
        remove(tmp)
    git("worktree", "prune", check=False)
    git("worktree", "add", "-q", "--detach", folder(tmp), "main")
    try:
        furnish(folder(tmp))
        git("checkout", "-q", commit, "--", *own, cwd=folder(tmp))
        ok, summary, _ = selftest(tmp, own)
        return ok, summary
    finally:
        try:
            remove(tmp)
        except (RuntimeError, OSError):                   # (the next one clears it)
            pass


def keep_copy(rec, branch):
    """What a fix changed, as a patch in the backups, before its branch goes: its path, or '' when there is nothing to keep."""
    if not git("branch", "--list", branch, check=False) or not git("rev-list", f"main..{branch}", check=False):
        return ""
    patch = subprocess.run(["git", "-C", MAIN, "diff", "--binary", f"main...{branch}"], capture_output=True)
    if patch.returncode:
        raise RuntimeError(f"no copy of {branch} could be made, so it was not deleted")
    d = os.path.join(P.STATE, "backups", "fixes")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{branch.split('/')[-1]}-{git('rev-parse', '--short', branch)}.patch")
    with open(p, "wb") as f:
        f.write(patch.stdout)
    F.over(rec["key"], rec["state"], rec.get("why"), copy=P.fwd(p))
    return P.fwd(p)


def drop(name, force=False):
    branch = branch_of(name)
    w = F.waits(name, branch)
    if w and not force:
        had = os.path.isdir(folder(name))
        if had:
            remove(name)
        return {"ok": False, "kept": w["branch"], "error": f"this fix waits for an answer, so its branch {w['branch']} was kept" + (" (its folder was removed)" if had else ""),
                "hint": f"a no from them: fixes.py refuse {w['key']} \"their words\". No longer needed: fixes.py solved {w['key']} \"why\". Then drop it"}
    if w and not F.attended():
        return {"ok": False, "kept": w["branch"], "error": "a fix that waits for an answer is not thrown away by a run nobody attends"}
    if w:
        F.over(w["key"], "closed", "thrown away with change.py drop --force (not their no)")
    # (a fix on record that is over has no folder any more, only its branch)
    rec = F.record_of(name)
    branch = branch or (rec or {}).get("branch")
    copy = ""
    if branch and branch.startswith("change/"):
        if rec and rec.get("branch") == branch and rec["state"] != "refused":
            copy = keep_copy(rec, branch)
        remove(name)
        git("branch", "-D", branch, check=False)
    else:
        remove(name)
    left = gone(name, branch if branch != "HEAD" else None)
    if left:                         # 22 Nov 2026: it said ok while the folder and the branch were still there
        return {"ok": False, "error": "not everything was removed: " + ", ".join(left)}
    return {"ok": True, "dropped": name, **({"copy": copy} if copy else {})}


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
    # a run nobody attends changes the product only when it was started for that (mind/workers.js --self, the
    # nightly review): NOTSKYNET_SELF is set by the app, with the web taken away
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1" and os.environ.get("NOTSKYNET_SELF") != "1":
        print("Not from this run: nobody attends it and it was not started for a change to yourself.")
        return 1
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return 0
    cmd, rest = a[0], a[1:]
    msg, said, force = "", {"--say": "", "--item": ""}, False
    if "-m" in rest:
        i = rest.index("-m"); msg = " ".join(rest[i + 1:]); rest = rest[:i]
    for o in said:
        if o in rest:
            i = rest.index(o); said[o] = (rest[i + 1:i + 2] or [""])[0]; del rest[i:i + 2]
    if "--force" in rest:
        rest.remove("--force"); force = True
    if cmd == "list":
        r = listing()
    else:
        if not rest or not NAME.match(rest[0]):
            r = {"ok": False, "error": "give a short name: lowercase letters, digits and dashes"}
        else:
            name = rest[0]
            r = {"start": lambda: start(name), "test": lambda: dict(zip(("ok", "tests", "failed"), selftest(name))),
                 "finish": lambda: finish(name, msg), "keep": lambda: finish(name, msg, keep=True, say=said["--say"], item=said["--item"]),
                 "retest": lambda: retest(name), "drop": lambda: drop(name, force)}.get(cmd, lambda: {"ok": False, "error": f"unknown command {cmd}"})()
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, F.Unreadable) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        sys.exit(1)
