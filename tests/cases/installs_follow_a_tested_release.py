"""19 Dec 2026: the one line in the README installed `main`: whatever was pushed last, tested or not. A release is
cut by the checks now (the `stable` branch moves, and the version is tagged, only when the self-test, the lint and a
fresh install on a clean machine passed), and the one line installs `stable`. A repository with no `stable` yet (a
fork, or this one before its first release) is fetched as it is."""
import json, os, re, shutil, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    test, inst, get, readme = src(".github", "workflows", "test.yml"), src(".github", "workflows", "install.yml"), src("get.ps1"), src("README.md")
    rel = test[test.index("\n  release:"):test.index("\n  lint-js:")]
    check("a release waits for the self-test, the lint and the fresh install", "needs: [selftest, lint-js, install]" in rel, "")
    check("only a push to main cuts one, never a pull request", rel.count("github.event_name == 'push' && github.ref == 'refs/heads/main'") == 1, "")
    check("it moves stable forward only (no force), and tags a version once", '"$GITHUB_SHA:refs/heads/stable"' in rel and "--force" not in rel and "+$GITHUB_SHA" not in rel and "ls-remote --exit-code --tags" in rel, "")
    check("writing to the repository is allowed to that one job only", test.count("contents: write") == 1 and "contents: write" in rel and re.search(r"^permissions:\n  contents: read", test, re.M) is not None, "")
    check("the fresh install can be called by the release's workflow", "workflow_call:" in inst and "uses: ./.github/workflows/install.yml" in test, "")
    line = "irm https://raw.githubusercontent.com/dashzinho/not-skynet/stable/get.ps1 | iex"
    check("the one line, in the README and in the script itself, is the tested release's", line in readme and line in get and "/main/get.ps1" not in readme + get, "")

    # for real, against two small repositories on this PC: one with a tested release, one without
    git = shutil.which("git")
    if not git or os.name != "nt":
        return
    d = tempfile.mkdtemp(prefix="rel-")
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "none", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "none"}
    g = lambda cwd, *a: subprocess.run([git, *a], cwd=cwd, env=env, capture_output=True, text=True)

    def repo(name, stable):
        r = os.path.join(d, name)
        os.makedirs(r)
        g(r, "init", "-q", "-b", "main")
        open(os.path.join(r, "what.txt"), "w").write("tested\n")
        g(r, "add", "-A"), g(r, "commit", "-q", "-m", "one")
        if stable:
            g(r, "branch", "stable")
        open(os.path.join(r, "what.txt"), "w").write("pushed last\n")
        g(r, "add", "-A"), g(r, "commit", "-q", "-m", "two")
        return r

    def fetched(name, stable):
        to = os.path.join(d, name + "-got")
        r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(ROOT, "get.ps1")], capture_output=True, text=True, timeout=120,
                           env={**env, "NOTSKYNET_REPO": "file:///" + repo(name, stable).replace("\\", "/"), "NOTSKYNET_DIR": to, "NOTSKYNET_GET_ONLY": "1"})
        try:
            return open(os.path.join(to, "what.txt")).read().strip(), g(to, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        except OSError:
            return (r.stdout + r.stderr)[-300:], ""

    # the same through the door for people who have Node.js (npx github:...#stable runs bin/get.js)
    pk = json.load(open(os.path.join(ROOT, "package.json"), encoding="utf-8"))
    check("the npx door is one small file that runs the same script, and npm installs nothing itself", pk.get("bin") == {"not-skynet": "bin/get.js"} and not pk.get("dependencies") and not pk.get("scripts") and pk.get("private") is True and "get.ps1" in pk.get("files", []) and "get.ps1" in src("bin", "get.js"), str(pk.get("bin")))
    check("the README gives that command, on the tested release", "npx github:dashzinho/not-skynet#stable" in readme, "")
    to = os.path.join(d, "door-got")
    r = subprocess.run(["node", os.path.join(ROOT, "bin", "get.js")], capture_output=True, text=True, timeout=120, env={**env, "NOTSKYNET_REPO": "file:///" + repo("door", True).replace("\\", "/"), "NOTSKYNET_DIR": to, "NOTSKYNET_GET_ONLY": "1"})
    check("through that door the tested release is fetched too", r.returncode == 0 and os.path.isfile(os.path.join(to, "what.txt")) and open(os.path.join(to, "what.txt")).read().strip() == "tested", (r.stdout + r.stderr)[-200:])
    check("where there is a tested release, that is what is fetched, not what was pushed last", fetched("a", True) == ("tested", "stable"), str(fetched("a2", True)))
    check("where there is none yet, the repository is fetched as it is", fetched("b", False) == ("pushed last", "main"), str(fetched("b2", False)))
    shutil.rmtree(d, ignore_errors=True)
