"""22 Nov 2026: change.py drop said {"ok": true} while the worktree's folder and its branch were still there (git could
not delete the folder on Windows: "Invalid argument", the worktree's own venv; and a branch still checked out in a
worktree cannot be deleted). A self-improvement tool must never report what did not happen. Now it deletes the folder
itself when git cannot, but never through a link (nothing real is deleted through one), and says ok only when the
folder and the branch are really gone."""
import importlib, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-drop-")
    os.environ["NOTSKYNET_HOME"] = os.path.join(tmp, "home")
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import notskynet_paths
    importlib.reload(notskynet_paths)
    import change as C
    importlib.reload(C)
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    g = lambda *a, cwd=repo: subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True)
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@example.com"); g("config", "user.name", "t")
    open(os.path.join(repo, "a.txt"), "w").write("a")
    g("add", "-A"); g("commit", "-q", "-m", "a")
    C.MAIN, C.WORK = repo, os.path.join(tmp, "work")
    real_git = C.git
    # never the real product: every git call here must land in the throwaway repository
    if os.path.realpath(real_git("rev-parse", "--show-toplevel")) != os.path.realpath(repo):
        check("the test runs on a throwaway repository only", False, "it would have touched the real one: stopped")
        return

    def make(name):
        d = C.folder(name)
        os.makedirs(C.WORK, exist_ok=True)
        real_git("worktree", "add", "-q", "-b", f"change/{name}", d, "main")
        os.makedirs(os.path.join(d, "venv", "Scripts"), exist_ok=True)
        open(os.path.join(d, "venv", "pyvenv.cfg"), "w").write("home = x")
        return d

    # git cannot delete the folder (as on 22 Nov): drop deletes it itself, then the branch, and says so truthfully
    d = make("one")
    C.git = lambda *a, cwd=None, check=True: "" if a[:2] == ("worktree", "remove") else real_git(*a, cwd=cwd, check=check)
    r = C.drop("one")
    C.git = real_git
    check("when git cannot delete the worktree, drop deletes it, then the branch", not os.path.isdir(d)
          and not real_git("branch", "--list", "change/one", check=False), str(r))
    check("and only then says ok", r.get("ok") is True, str(r))

    # a link left inside: nothing is deleted through it, the folder stays, and it says it failed
    if os.name == "nt":
        d = make("two")
        target = os.path.join(tmp, "precious")
        os.makedirs(target)
        open(os.path.join(target, "keep.txt"), "w").write("x")
        subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(d, "sneaky"), target], capture_output=True)
        C.git = lambda *a, cwd=None, check=True: "" if a[:2] == ("worktree", "remove") else real_git(*a, cwd=cwd, check=check)
        try:
            r = C.drop("two")
            refused = False
        except RuntimeError as e:
            r, refused = {"error": str(e)}, True
        C.git = real_git
        check("a link inside the worktree: nothing is deleted through it", os.path.exists(os.path.join(target, "keep.txt")), str(r))
        check("and it never says ok with things left behind", refused or r.get("ok") is False, str(r))
        subprocess.run(["cmd", "/c", "rmdir", os.path.join(d, "sneaky")], capture_output=True)
