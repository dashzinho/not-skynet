"""Updating Assistant by voice ("update yourself"): what is new, and bringing it in safely.

  update.py check      fetches, and says what is new (count and headlines), or why it cannot update; records the
                       question time so `apply` can check his answer
  update.py apply      only after he said yes to what `check` reported (checked in his own record, like any action):
                       fast-forward only (his local changes are never overwritten), the app's and the Python
                       packages re-synced if their lock file changed, the self-test run; if anything fails, the exact
                       previous version is put back. It never restarts: say it is ready and ask before restarting.
  update.py packages   adds the Python packages that this version needs and this PC lacks (engine/run/cure.js)
Options: --repo PATH (default: this Assistant), --test "command" (default: the self-test), --remote origin.
Prints one line of JSON."""
import json, os, re, shutil, subprocess, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def out(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False)); sys.exit(code)


def git(repo, *a, timeout=120):
    r = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def state_file():
    f = P.data("update-pending.json")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    return f


def check(repo, remote):
    rc, _, err = git(repo, "rev-parse", "--is-inside-work-tree")
    if rc:
        return {"ok": False, "why": "this Assistant was not installed from git, so it cannot update itself"}
    _, branch, _ = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    rc, _, err = git(repo, "fetch", "--quiet", remote, branch, timeout=180)
    if rc:
        return {"ok": False, "why": f"could not reach the source ({err[-160:] or 'no network'})"}
    up = f"{remote}/{branch}"
    _, ahead, _ = git(repo, "rev-list", "--count", f"{up}..HEAD")
    _, behind, _ = git(repo, "rev-list", "--count", f"HEAD..{up}")
    _, dirty, _ = git(repo, "status", "--porcelain", "--untracked-files=no")
    _, log, _ = git(repo, "log", "--format=%s", f"HEAD..{up}", "-n", "12")
    _, ver, _ = git(repo, "show", f"{up}:VERSION")           # (20 Dec 2026: the version that is waiting, for the daily look: engine/run/newversion.js)
    r = {"ok": True, "branch": branch, "version": ver.strip()[:20], "new": int(behind or 0), "headlines": [l for l in log.splitlines() if l][:12],
         "local_commits": int(ahead or 0), "local_changes": bool(dirty)}
    if not r["new"]:
        r["say"] = "already up to date"
    elif r["local_commits"] or r["local_changes"]:
        r["can_apply"] = False
        r["say"] = (f"{r['new']} new changes, but this Assistant has its own changes ({r['local_commits']} commits"
                    f"{', and files edited' if dirty else ''}): updating would mix them, so it is left to a person at the keyboard")
    else:
        r["can_apply"] = True
        with open(state_file(), "w", encoding="utf-8") as f:
            json.dump({"at": time.time(), "head": git(repo, "rev-parse", "HEAD")[1], "upstream": up, "new": r["new"]}, f)
        r["next"] = "say what is new in a sentence, ask if he wants it; only after his yes: update.py apply"
    return r


def packages(repo):
    """His Python packages as uv.lock names them. -> why they are not, or "".
    He runs from them meanwhile, and Windows lets nobody replace a library in use: half a sync would leave him with
    neither version. So a sync that would replace one is not begun: only what is missing, or too old, is put in."""
    py = os.path.join(repo, "venv", "Scripts", "python.exe")
    uv = shutil.which("uv") or shutil.which("uv", path=os.path.join(os.path.expanduser("~"), ".local", "bin"))
    if not os.path.isfile(py) or not uv:
        return f"{'uv' if os.path.isfile(py) else 'his Python environment'} was not found"

    def run(*a):
        r = subprocess.run([uv, *a], cwd=repo, env={**os.environ, "UV_PROJECT_ENVIRONMENT": "venv"}, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1200, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode, (r.stderr or r.stdout).strip()
    sync = ["sync", "--frozen", "--inexact"]
    try:
        rc, said = run(*sync, "--dry-run")
        if rc or re.search(r"(?i)would (?:uninstall|replace|remove|create)", said) or run(*sync)[0]:
            rc, said = run("pip", "install", "--python", py, "-r", "pyproject.toml")
            return said[-160:] or "uv failed" if rc else ""
    except subprocess.TimeoutExpired:
        return "it took too long"
    return ""


def apply(repo, test_cmd):
    try:
        with open(state_file(), encoding="utf-8") as f:
            pend = json.load(f)
    except (OSError, ValueError):
        return {"ok": False, "why": "run `update.py check` first and ask him"}
    if time.time() - pend["at"] > 1800:
        return {"ok": False, "why": "that check is too old: check again and ask him"}
    if not os.environ.get("NOTSKYNET_SIGN_PUB"):             # (what he said cannot be told from a line anyone wrote: consent.py)
        return {"ok": False, "why": "I can only take his yes while the app is running me: start the app and ask him there"}
    import consent
    yes, words = consent.answered_yes_since(pend["at"], mine=lambda key: "update.py" in key)
    if not yes and consent.said_yes(words):
        consent.note_ask("update", text="Install the update?", key="update.py")       # (asked last from here: the next yes is to this)
        return {"ok": False, "why": f"his yes ({words[:60]!r}) answered another question, asked since the check: ask him about the update by itself, then apply"}
    if not yes:
        return {"ok": False, "why": "he has not said yes to the update" + (f" (he said: {words[:60]!r})" if words else "")}
    os.remove(state_file())
    consent.clear_ask()
    _, head, _ = git(repo, "rev-parse", "HEAD")
    if head != pend["head"]:
        return {"ok": False, "why": "this Assistant changed since the check: check again"}
    _, dirty, _ = git(repo, "status", "--porcelain", "--untracked-files=no")
    if dirty:
        return {"ok": False, "why": "files were edited since the check: nothing changed"}
    rc, _, err = git(repo, "merge", "--ff-only", "--quiet", pend["upstream"])
    if rc:
        return {"ok": False, "why": f"could not bring it in without mixing changes: {err[-160:]}"}
    steps, synced = [], False
    _, changed, _ = git(repo, "diff", "--name-only", head, "HEAD")
    changed = changed.splitlines()

    def back(why):
        # (--keep, not --hard: a file edited while the test ran is not wiped with the update; and whether it went
        # back at all is looked at, not assumed. 11 Dec 2026.)
        rc_, _, err_ = git(repo, "reset", "--keep", "--quiet", head)
        if rc_:
            return {"ok": False, "rolled_back": False, "why": f"{why}; and going back to the previous version did not work ({err_[-120:]}): the new version is in place, untested. Tell him.", "version": "?"}
        if "app/package-lock.json" in changed:
            try:
                subprocess.run("npm ci --no-audit --no-fund", cwd=os.path.join(repo, "app"), shell=True, capture_output=True, timeout=600)
            except subprocess.TimeoutExpired:
                why += "; the app's packages were not put back in time (npm ci in app/)"
        if "uv.lock" in changed and synced:
            left = packages(repo)
            why += f"; his Python packages were not put back ({left})" if left else ""
        return {"ok": False, "rolled_back": True, "why": why, "version": head[:7]}
    if "app/package-lock.json" in changed:
        try:
            r = subprocess.run("npm ci --no-audit --no-fund", cwd=os.path.join(repo, "app"), shell=True, capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            return back("the app's packages took too long to install")
        if r.returncode:
            return back(f"the app's packages did not install: {(r.stderr or r.stdout)[-160:]}")
        steps.append("app packages re-synced")
    if "uv.lock" in changed:
        left = packages(repo)
        synced = not left.endswith("was not found")
        if left and synced:
            return back(f"his Python packages did not install: {left}")
        # (without uv the self-test says whether he can do without the new ones)
        steps.append(f"Python packages left as they are: {left}" if left else "Python packages re-synced")
    if test_cmd:
        try:
            r = subprocess.run(test_cmd, cwd=repo, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500)
        except subprocess.TimeoutExpired:
            # (the update stayed in place untested when the test ran out of time, with the note of it already gone)
            return back("the self-test did not finish in time after the update: the previous version is back")
        last = [l for l in (r.stdout or "").splitlines() if l.strip()][-1:] or [""]
        if r.returncode:
            return back(f"the self-test failed after the update ({last[0][:160]}): the previous version is back")
        steps.append(f"self-test: {last[0][:80]}")
    _, now, _ = git(repo, "rev-parse", "--short", "HEAD")
    return {"ok": True, "from": head[:7], "to": now, "changes": len(changed), "steps": steps,
            "next": "it is ready: ask him whether to restart now (app/core/engine/run/restart.ps1 -Reason update)"}


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("check", "apply", "packages"):
        print(__doc__); sys.exit(2)
    if a[0] == "apply" and os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        print("Not from a run that nobody attends."); sys.exit(1)
    opt = lambda k, d: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d
    repo = opt("--repo", P.ROOT)
    if a[0] == "packages":
        left = packages(repo)
        out({"ok": not left, "why": left}, 1 if left else 0)
    default_test = f'"{sys.executable}" tests/selftest.py'
    r = check(repo, opt("--remote", "origin")) if a[0] == "check" else apply(repo, opt("--test", default_test))
    out(r, 0 if r.get("ok") else 1)
