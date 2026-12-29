"""22 Nov 2026: Assistant updates himself by voice ("update yourself"): app/core/engine/run/update.py check says what is new;
apply brings it in only after the person's yes to that (checked in the record), fast-forward only (local changes are
never overwritten), and puts the exact previous version back if the self-test fails. Tested on throwaway repositories."""
import json, os, subprocess, sys, tempfile, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UPD = os.path.join(ROOT, "app", "core", "engine", "run", "update.py")


@spoken.with_key()
def run(check):
    t = tempfile.mkdtemp(prefix="assistant-upd-")
    home = os.path.join(t, "home")
    os.makedirs(os.path.join(home, "brain", "raw"))
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    g = lambda cwd, *a: subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, env=env)
    origin, assistant, dev = os.path.join(t, "origin.git"), os.path.join(t, "assistant"), os.path.join(t, "dev")
    g(t, "init", "--bare", "-q", "-b", "main", origin)
    g(t, "clone", "-q", origin, dev)
    open(os.path.join(dev, "a.txt"), "w").write("v1\n"); g(dev, "add", "."); g(dev, "commit", "-qm", "v1"); g(dev, "push", "-q", "origin", "main")
    g(t, "clone", "-q", origin, assistant)
    upd = lambda *a: json.loads(subprocess.run([sys.executable, UPD, *a, "--repo", assistant], capture_output=True, text=True, env=env, encoding="utf-8").stdout.strip().splitlines()[-1])
    say = lambda text, ahead=True: open(os.path.join(home, "brain", "raw", time.strftime("%Y-%m-%d") + ".jsonl"), "a", encoding="utf-8").write(
        json.dumps(spoken.line({"kind": "turn", "role": "user", "t": time.time() + 1 if ahead else time.time(), "text": text})) + "\n")
    head = lambda: g(assistant, "rev-parse", "--short", "HEAD").stdout.strip()

    check("nothing new: says so", upd("check").get("say") == "already up to date", "")
    open(os.path.join(dev, "a.txt"), "w").write("v2\n"); g(dev, "commit", "-qam", "Better floaters"); g(dev, "push", "-q", "origin", "main")
    c = upd("check")
    check("it says what is new, with the headlines", c.get("new") == 1 and c.get("headlines") == ["Better floaters"] and c.get("can_apply"), str(c))
    before = head()
    a0 = upd("apply", "--test", "exit 0")
    check("no update without his yes to it", not a0["ok"] and "not said yes" in a0["why"] and head() == before, str(a0))
    upd("check"); say("yes, update")
    pub = env.pop("NOTSKYNET_SIGN_PUB")
    alone = upd("apply", "--test", "exit 0")
    env["NOTSKYNET_SIGN_PUB"] = pub
    check("run outside the app it takes no yes, and says why", not alone["ok"] and "only take his yes while the app is running me" in alone["why"] and head() == before, str(alone))
    a1 = upd("apply", "--test", "exit 0")
    check("after his yes it comes in, the self-test is run", a1["ok"] and head() != before and open(os.path.join(assistant, "a.txt")).read() == "v2\n", str(a1))

    open(os.path.join(dev, "a.txt"), "w").write("v3 broken\n"); g(dev, "commit", "-qam", "Broken change"); g(dev, "push", "-q", "origin", "main")
    upd("check"); say("go ahead")
    good = head()
    a2 = upd("apply", "--test", "exit 1")
    check("a failing self-test puts the exact previous version back", not a2["ok"] and a2.get("rolled_back") and head() == good
          and open(os.path.join(assistant, "a.txt")).read() == "v2\n", str(a2))

    time.sleep(1.1); upd("check")                          # (the words before this one were written a second ahead)
    ask = "import sys, notskynet_paths, consent; consent.note_ask('guard', key='git push')"
    subprocess.run([sys.executable, "-c", ask], env={**env, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")})
    time.sleep(0.05); say("yes, push it", ahead=False)
    a4 = upd("apply", "--test", "exit 1")
    time.sleep(0.05); say("yes, update", ahead=False)
    a5 = upd("apply", "--test", "exit 1")
    check("a yes to something asked since the check is none to the update, and the next one is", "another question" in a4["why"] and a5.get("rolled_back"), str([a4, a5]))

    # 23 Dec 2026: only the app's packages were followed. (uv is a stand-in here: it writes down what it was asked.)
    fake, asked = os.path.join(t, "fake"), os.path.join(t, "asked.txt")
    os.makedirs(fake); os.makedirs(os.path.join(assistant, "venv", "Scripts")); open(os.path.join(assistant, "venv", "Scripts", "python.exe"), "w").close()

    def uv(dry="Would install 1 package", rc=0):
        open(os.path.join(fake, "uv.cmd"), "w").write(f'@echo %*>>"{asked}"\n@echo %* | findstr dry-run >nul && (echo {dry}>&2 & exit /b 0)\n@exit /b {rc}\n')
        open(asked, "w").close()
    lines = lambda: open(asked).read().splitlines()
    env["PATH"] = fake + os.pathsep + env["PATH"]
    n = 0

    def release(test="exit 0"):
        nonlocal n
        n += 1
        open(os.path.join(dev, "uv.lock"), "w").write(f"{n}\n"); g(dev, "add", "."); g(dev, "commit", "-qm", f"packages {n}"); g(dev, "push", "-q", "origin", "main")
        time.sleep(1.1); upd("check"); time.sleep(0.05); say("yes, update", ahead=False)
        return upd("apply", "--test", test)
    uv()
    r = release()
    check("new Python packages come with the update", r["ok"] and any("Python packages re-synced" in s for s in r["steps"]) and len(lines()) == 2 and lines()[1].strip() == "sync --frozen --inexact", str([r, lines()]))
    uv(dry="Would uninstall 1 package")
    r = release()
    check("a package he runs from is not pulled from under him: only what is missing is added", r["ok"] and len(lines()) == 2 and lines()[1].startswith("pip install"), str([r, lines()]))
    uv()
    r = release("exit 1")
    check("going back looks at them again", r.get("rolled_back") and len(lines()) == 4, str([r, lines()]))
    uv(rc=1)
    good = head()
    r = release()
    check("packages that do not install put the previous version back", r.get("rolled_back") and "Python packages" in r["why"] and head() == good, str(r))
    uv()
    r = upd("packages")
    check("the app can ask for the missing ones alone", r == {"ok": True, "why": ""} and len(lines()) == 2, str([r, lines()]))

    open(os.path.join(assistant, "b.txt"), "w").write("mine\n"); g(assistant, "add", "b.txt"); g(assistant, "commit", "-qm", "my own change")
    c3 = upd("check")
    check("his own changes are never mixed in automatically", c3.get("can_apply") is False and c3.get("local_commits") == 1, str(c3))
