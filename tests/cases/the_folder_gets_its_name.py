"""29 Dec 2026: the person's folder ~/Brain becomes ~/not-skynet-brain, with wiki and learning in it for pages and settings
(app/core/engine/run/moved.js, folder). In made-up homes: the whole of it, a start that is cut off at every single step, what may
hold it back, and what must be left alone. And the older copy of the brain's program goes only when no AI goes by it any more."""
import json, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUN = os.path.join(ROOT, "app", "core", "engine", "run")
QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# one start: cut (that many changes on the disk are made, then the process is gone), wait, open (a terminal, another one of him)
GO = r"""const fs=require('fs'),cp=require('child_process'),o=JSON.parse(process.argv[1]);let n=0;
if(o.quick){const real=cp.execFileSync;cp.execFileSync=(f,...a)=>/powershell/.test(f)?'':real(f,...a)}
for(const k of ['renameSync','writeFileSync','rmSync','rmdirSync']){const real=fs[k];fs[k]=(...a)=>{if(o.cut&&++n>o.cut)process.reallyExit(9);return real(...a)}}
const M=require(o.moved),env=o.env||{};const first=o.both?M.home(o.top,env).moved:undefined;
const r=M.folder(o.top,env,()=>o.running,()=>o.terminal,o.wait??300);console.log(JSON.stringify({...r,first,env:Object.keys(env)}))"""
LOCK = """import msvcrt, os, sys, time
f = open(sys.argv[1], 'a'); f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); print('on', flush=True)
end = time.time() + 40
while time.time() < end and not (sys.argv[2] == 'ends' and os.path.exists(os.path.join(os.path.dirname(sys.argv[1]), 'stop'))): time.sleep(0.05)
"""
HOLD = "import sys, time; f = open(sys.argv[1]) if len(sys.argv) > 1 else None; print('on', flush=True); time.sleep(40)"


def put(top, rel, text="x"):
    f = os.path.join(top, *rel.split("/")); os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="") as h:
        h.write(text)


def get(top, rel):
    try:
        with open(os.path.join(top, *rel.split("/")), encoding="utf-8", newline="") as h:
            return h.read()
    except OSError:
        return None


def tree(top):
    """every file with what is in it, but the notes of the move itself and the history of git"""
    out = {}
    for d, dirs, files in os.walk(top):
        dirs[:] = [n for n in dirs if n != ".git"]
        for n in files:
            rel = os.path.relpath(os.path.join(d, n), top).replace("\\", "/")
            if not rel.endswith("state/moved.json"):
                out[rel] = "" if n == "run.lock" else get(top, rel)       # (a program may hold it)
    return out


def home(base, name):
    top = os.path.join(base, name)
    os.makedirs(top)
    old = os.path.join(top, "Brain")
    put(top, "Brain/pages/me/a.md", "~/Brain/pages is what they said"); put(top, "Brain/settings/settings.json", '{"worker":"x"}'); put(top, "Brain/settings/run.lock", "")
    put(top, "Brain/self/settings/instance.json", "{}")
    put(top, "Brain/self/settings/settings.json", json.dumps({"brain": {"home": old.replace("\\", "/") + "/pages"}, "voice": os.path.join(old, "self", "settings", "voices", "a.wav")}))
    put(top, "Brain/self/instructions.md", "His folder is ~/Brain. Notes: ~/Brain/self/notes, $HOME/Brain/settings/x; never D:/made-up/Brain/state or ~/Brainstorm")
    put(top, "Brain/self/abilities/a/a.py", 'join(H, "Brain", "state"), H / "Brain" / "pages"')
    put(top, "Brain/self/raw/2026-01-01.jsonl", "~/Brain/state/x")
    put(top, "Brain/state/marks/plugged.json", json.dumps({"home": os.path.join(old, "pages")})); put(top, "Brain/state/work.json", json.dumps({"brief": "/c" + top.replace("\\", "/")[2:] + "/Brain/state/tmp"}))
    return top


def run(check):
    if os.name != "nt":
        return
    base = os.path.realpath(tempfile.mkdtemp(prefix="assistant-named-"))
    procs = []
    # (a program folder of its own: git repairs its list of work copies, and that must not be this one's)
    product = os.path.join(base, "product"); moved = os.path.join(product, "app", "core", "engine", "run", "moved.js")
    os.makedirs(os.path.dirname(moved)); shutil.copyfile(os.path.join(RUN, "moved.js"), moved)
    git = lambda *a, cwd=product: subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", *a], cwd=cwd, capture_output=True, text=True, creationflags=QUIET)
    git("init", "-q"); git("add", "-A"); git("commit", "-qm", "x")

    def go(top, **more):
        r = subprocess.run(["node", "-e", GO, json.dumps({"top": top, "moved": moved, "quick": True, **more})], cwd=base, capture_output=True, text=True, encoding="utf-8", timeout=90, creationflags=QUIET)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout else {"cut": r.returncode} if r.returncode == 9 else {"broken": r.stderr[-600:]}

    def start(*args, cwd=base, exe=sys.executable, env=None):
        p = subprocess.Popen([exe, *args], cwd=cwd, stdout=subprocess.PIPE, text=True, env=env, creationflags=QUIET)
        procs.append(p); p.stdout.readline()
        return p

    def end(p):
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=QUIET); p.wait()
    try:
        # the whole of it
        top = home(base, "whole"); was, now = os.path.join(top, "Brain"), os.path.join(top, "not-skynet-brain")
        work = os.path.join(was, "state", "work", "copy")
        git("worktree", "add", "-q", work)
        env = {"NOTSKYNET_HOME": was, "NOTSKYNET_STATE": os.path.join(was, "state"), "BRAIN_HOME": os.path.join(was, "pages"), "PATH": "x"}
        o = go(top, env=env)
        set_ = json.loads(get(now, "self/settings/settings.json") or "{}")
        check("the folder has its new name, with wiki and learning in it, and nothing is left of the old one", o.get("moved") and not o["said"] and sorted(os.listdir(top)) == ["not-skynet-brain"]
              and sorted(os.listdir(now)) == ["learning", "self", "state", "wiki"], str(o) + str(os.listdir(top)))
        check("his settings say where the pages are now", set_ == {"brain": {"home": now.replace("\\", "/") + "/wiki"}, "voice": os.path.join(now, "self", "settings", "voices", "a.wav")} and json.loads(get(now, "state/marks/plugged.json")) == {"home": os.path.join(now, "wiki")}, str(set_))
        check("what he wrote names the new place, other folders called Brain, the pages and the record are untouched",
              get(now, "self/instructions.md") == "His folder is ~/not-skynet-brain. Notes: ~/not-skynet-brain/self/notes, $HOME/not-skynet-brain/learning/x; never D:/made-up/Brain/state or ~/Brainstorm"
              and get(now, "self/abilities/a/a.py") == 'join(H, "not-skynet-brain", "state"), H / "not-skynet-brain" / "wiki"' and get(now, "wiki/me/a.md") == "~/Brain/pages is what they said"
              and get(now, "self/raw/2026-01-01.jsonl") == "~/Brain/state/x" and (get(now, "state/work.json") or "").endswith('/not-skynet-brain/state/tmp"}'), str(tree(now)))
        check("nothing of this run says the old place any more", o.get("env") == ["PATH"], str(o))
        said = git("worktree", "list", "--porcelain").stdout
        check("git knows where the work copy is", "not-skynet-brain/state/work/copy" in said and "prunable" not in said, said)
        check("a second start has nothing to do", go(top).get("kept") == "there", "")

        # cut off after each change on the disk, one after the other: the next start makes the same of it
        want = {**tree(os.path.join(home(base, "like"), "Brain"))}
        like = os.path.join(base, "like"); whole = go(like); want = {k: v.replace(like.replace("\\", "/"), "TOP").replace(json.dumps(like)[1:-1], "TOP").replace(like.replace("\\", "/")[2:], "TOP") for k, v in tree(like).items()}

        def cut(n):
            t = home(base, f"cut{n}")
            first = go(t, cut=n)
            if "cut" not in first:
                return n, first, bool(first.get("moved"))
            again = go(t)
            got = {k: v.replace(t.replace("\\", "/"), "TOP").replace(json.dumps(t)[1:-1], "TOP").replace(t.replace("\\", "/")[2:], "TOP") for k, v in tree(t).items()}
            return n, {**again, "after": True}, got == want and go(t).get("kept") == "there"
        with ThreadPoolExecutor(6) as pool:
            got = list(pool.map(cut, range(1, 61)))
        cuts = [g for g in got if g[1].get("after")]          # (the last ones had fewer steps than that, and went through)
        check("cut off at any of its steps, the next start makes the same of it as one that was not", whole.get("moved") and all(g[2] for g in got) and 15 < len(cuts) < 60, str(len(cuts)) + str([g for g in got if not g[2]])[:1500])

        # what holds it back leaves all as it was, and the next start does it
        def held(name, args, cwd="", ends=False):
            t = home(base, name); put(t, "Brain/state/work/other/a")
            before = tree(t)
            p = start("-c", *[a.replace("TOP", t) for a in args], cwd=os.path.join(t, *cwd.split("/")) if cwd else base)
            o = go(t, wait=8000 if ends else 300)
            same = tree(t) == before
            end(p)
            return o, same, o if ends else go(t, wait=3000)
        for what, name, args, cwd, why in (("a file that is open", "open", (HOLD, "TOP/Brain/state/work.json"), "", ""), ("a program that stands in a work copy", "stands", (HOLD,), "Brain/state/work/other", ""),
                                           ("a reading that lasts", "reads", (LOCK, "TOP/Brain/settings/run.lock", "stays"), "", "reading")):
            o, same, later = held(name, args, cwd)
            check(f"{what} holds it back: all is as it was, and a later start does it", o.get("kept") == "held" and why in o["why"] and same and later.get("moved"), str((o, same, later)))
        o, _, _ = held("ending", (LOCK, "TOP/Brain/settings/run.lock", "ends"), ends=True)
        check("the brain's own program is asked to end, and waited for", o.get("moved") and get(base, "ending/not-skynet-brain/learning/stop") is None, str(o))
        t = home(base, "waits"); before = tree(t)
        got = [go(t, running=True), go(t, terminal=True), go(t, env={"NOTSKYNET_HOME": "D:/made-up/trial"}), go(t, env={"BRAIN_HOME": "D:/made-up/pages"})]
        check("nor is it begun under a running one, an open terminal, or a home of another name", [g.get("kept") for g in got] == ["running", "held", "given", "given"] and tree(t) == before, str(got))
        put(t, "not-skynet-brain/x")
        check("...nor over something that is there", go(t).get("kept") == "held" and get(t, "Brain/pages/me/a.md") and get(t, "not-skynet-brain/x") == "x", "")
        os.remove(os.path.join(t, "not-skynet-brain", "x"))
        check("...an empty folder is nothing", go(t).get("moved") is True, "")

        # the folder went, the pages could not
        t = home(base, "inner"); os.rename(os.path.join(t, "Brain"), os.path.join(t, "not-skynet-brain")); put(t, "not-skynet-brain/moving.json", "{}")
        p = start("-c", HOLD, os.path.join(t, "not-skynet-brain", "pages", "me", "a.md"))
        o = go(t); s = json.loads(get(t, "not-skynet-brain/self/settings/settings.json"))["brain"]["home"]
        end(p)
        later = go(t, wait=3000)
        check("pages that are held keep their name, he finds them so, and the next start goes on", o.get("moved") and "pages keeps its name" in str(o["said"]) and s.endswith("not-skynet-brain/pages") and later.get("moved") and not later["said"]
              and json.loads(get(t, "not-skynet-brain/self/settings/settings.json"))["brain"]["home"].endswith("not-skynet-brain/wiki") and get(t, "not-skynet-brain/wiki/me/a.md"), str((o, s, later)))

        # a stray folder of a new name beside the real one, and settings that are damaged as he starts
        t = home(base, "stray"); put(t, "Brain/wiki/note.txt", "mine"); put(t, "Brain/learning/note.txt", "too"); put(t, "Brain/settings/settings.json", '{"worker": "ollama"}')
        o = go(t); n = "not-skynet-brain/"
        check("a stray folder of the new name goes aside, whole, and the real one gets it", o.get("moved") and get(t, n + "wiki/me/a.md") and "ollama" in (get(t, n + "learning/settings.json") or "")
              and (get(t, n + "wiki-before-1/note.txt"), get(t, n + "learning-before-1/note.txt")) == ("mine", "too"), str((o, sorted(tree(t)))))
        t = home(base, "damaged"); put(t, "Brain/state/backups/settings.good.json", get(t, "Brain/self/settings/settings.json")); put(t, "Brain/self/settings/settings.json", "{")
        go(t)
        check("the last good copy of his settings names the new place too", json.loads(get(t, n + "state/backups/settings.good.json"))["brain"]["home"].endswith("not-skynet-brain/wiki"), "")

        # what is not to be moved
        t = os.path.join(base, "unrelated"); put(t, "Brain/pages/notes.txt"); put(t, "Brain/state/x"); before = tree(t)
        check("a folder called Brain that is none of his is left alone", go(t).get("kept") == "none" and tree(t) == before, "")
        t = home(base, "first"); put(t, "Brain/me/a.md"); before = tree(t)
        check("pages that lie in ~/Brain itself stay where they are", go(t).get("kept") == "pages" and tree(t) == before, "")
        # (his state is his own to write: nothing there begins a move, and what stands in the note says nothing of what goes where)
        t = home(base, "forged"); go(t); n = "not-skynet-brain/"
        for d in ("", "self/", "state/", "self/settings/"):
            if d:
                put(t, n + d + "moving.json", json.dumps({"begun": ["state"], "from": "state", "to": "wiki", "again": 0}))
        put(t, n + "state/pages/me/a.md", "forged"); before = tree(t)
        first = go(t).get("kept") == "there" and tree(t) == before
        put(t, n + "moving.json", json.dumps({"from": "state/pages", "to": "wiki", "names": [["state", "wiki"]]}))
        go(t)
        check("a note he could write himself moves nothing, and one that says other places is not listened to", first and tree(t) == before, str(tree(t)))

        t = os.path.join(base, "older"); put(t, ".notskynet/config/instance.json", "{}"); put(t, ".notskynet/config/settings.json", json.dumps({"brain": {"home": os.path.join(t, "Brain", "pages")}}))
        put(t, ".notskynet/brain/a.md", "~/.notskynet/state/x"); put(t, ".notskynet/state/x"); put(t, "Brain/pages/me/a.md"); put(t, "Brain/settings/x")
        o = go(t, both=True, env={"NOTSKYNET_HOME": os.path.join(t, ".notskynet")})
        check("a home of before that goes through both in one start", o.get("first") and o.get("moved") and o["env"] == [] and os.listdir(t) == ["not-skynet-brain"] and get(t, n + "self/a.md") == "~/not-skynet-brain/state/x"
              and json.loads(get(t, n + "self/settings/settings.json"))["brain"]["home"] == os.path.join(t, "not-skynet-brain", "wiki"), str(o) + str(tree(t)))
        put(t, ".notskynet/config/instance.json", "{}"); put(t, ".notskynet/state/y")
        o = go(t, both=True)
        check("...and what a stray program makes there again brings no second home", o.get("kept") == "there" and sorted(os.listdir(t)) == [".notskynet", "not-skynet-brain"], str(o) + str(os.listdir(t)))

        # the first lines of a start, as the app has them: he comes up in the new folder and finds the pages there
        t = home(base, "started")
        js = ("const fs=require('fs'),path=require('path'),f=path.join(process.argv[1],'main.js');const s=fs.readFileSync(f,'utf8').replace(/^\\uFEFF/,'');const m=new (require('module'))(f);m.filename=f;m.paths=[];"
              "m._compile(s.slice(0,s.indexOf('const bootLog'))+';console.log(JSON.stringify([P.INSTANCE,P.SHARED,P.KNOWLEDGE,P.brainSettings(),P.REAL,movedFolder.moved]))',f)")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_")) and k not in ("HOMEDRIVE", "HOMEPATH")}
        r = subprocess.run(["node", "-e", js, RUN], cwd=base, env={**env, "USERPROFILE": t, "HOME": t, "NOTSKYNET_HOME": os.path.join(t, "Brain")}, capture_output=True, text=True, encoding="utf-8", timeout=90, creationflags=QUIET)
        at = os.path.join(t, "not-skynet-brain")
        check("a start moves it before anything looks for it", r.stdout and json.loads(r.stdout) == [at, True, os.path.join(at, "wiki"), os.path.join(at, "learning"), True, True], r.stdout + r.stderr[-500:])

        the_old_program(check, base, go, start, end)
        without_an_assistant(check, base, start, end)
    finally:
        for p in procs:
            if p.poll() is None:
                end(p)
        shutil.rmtree(base, ignore_errors=True)


def the_old_program(check, base, go, start, end):
    """An AI that is open has the old copy running; the copy goes when no AI is set to it any more."""
    t = home(base, "engine"); engine = os.path.join(t, "Brain", "engine")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", os.path.join(engine, "venv")], capture_output=True, timeout=120, creationflags=QUIET)
    plug = "import time; print('on', flush=True); time.sleep(60)"
    for at in ("engine/Brain/engine", "elsewhere"):
        put(base, at + "/brain/__init__.py", ""); put(base, at + "/brain/__main__.py", plug)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    old = start("-m", "brain", "mcp", "--as", "claude-code", exe=os.path.join(engine, "venv", "Scripts", "python.exe"), env={**env, "PYTHONPATH": engine})
    other = start("-m", "brain", "mcp", "--as", "claude-code", env={**env, "PYTHONPATH": os.path.join(base, "elsewhere")})
    o = go(t, quick=False, terminal=False)
    late = time.time() + 10
    while old.poll() is None and time.time() < late:
        time.sleep(0.1)
    now = os.path.join(t, "not-skynet-brain")
    check("an AI's way in through the old copy does not hold the move, and is ended after it; another one is not", o.get("moved") and old.poll() is not None and other.poll() is None, str(o))
    end(other)
    check("the old copy is named to be cleared, but not under an open terminal", o.get("spare") == os.path.join(now, "engine") and go(t, terminal=True).get("spare") == "", str(o))
    # clearing it: a stand-in for the program that connects the AIs anew
    js = ("const I=require(process.argv[1]),said=[];const P={SHARED:true,REAL:true,WIKI:process.argv[2],SHARED_CODE:process.argv[2],KNOWLEDGE:'D:/made-up/wiki',PY:process.argv[3]};"
          "I.clearOld(P,(m)=>said.push(m),process.argv[4]);process.on('exit',()=>console.log(JSON.stringify(said)))")
    prog = os.path.join(base, "stand-in"); put(prog, "brain/__init__.py", "")

    def clear(code):
        put(prog, "brain/__main__.py", f"import sys; print('claude-code was asked'); sys.exit({code} if sys.argv[1:] == ['replug', '--as', 'app'] else 9)")
        r = subprocess.run(["node", "-e", js, os.path.join(RUN, "instance.js"), prog, sys.executable, os.path.join(now, "engine")], cwd=prog, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=QUIET)
        return r.stdout + r.stderr[-300:]
    said = clear(3)
    check("it stays while an AI still goes by it", "stays" in said and "was asked" in said and os.path.isdir(os.path.join(now, "engine", "brain")), said)
    p = start("-c", HOLD, exe=os.path.join(now, "engine", "venv", "Scripts", "python.exe"), env=env)
    said = clear(0)
    end(p)
    check("what is held stays for the next start", "tries again" in said, said)
    o = go(t)
    said = clear(0)
    check("...which clears the rest, and nothing beside it", o.get("spare") and "is gone" in said and sorted(os.listdir(now)) == ["learning", "self", "state", "wiki"], said + str(o))
    put(now, "engine/mine.txt")
    check("a folder of that name with something else in it is not touched", go(t).get("spare") == "", "")


def without_an_assistant(check, base, start, end):
    """The brain alone never starts him: its installer does the same."""
    ps = ("$t = [IO.File]::ReadAllText($env:CASE_FILE); $a = $t.IndexOf('function BringBrain'); $b = $t.IndexOf(\"`n}\", $a); function Say($s) { Write-Output $s }; "
          "Invoke-Expression $t.Substring($a, $b + 2 - $a); BringBrain 1")

    def bring(t, **more):
        env = {**{k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_"))}, "USERPROFILE": t, "CASE_FILE": os.path.join(ROOT, "install.ps1"), **more}
        r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env, capture_output=True, text=True, timeout=60, creationflags=QUIET)
        return r.stdout + r.stderr

    def alone(name):
        t = os.path.join(base, name)
        put(t, "Brain/pages/me/a.md"); put(t, "Brain/settings/run.lock", ""); put(t, "Brain/settings/settings.json", "{}")
        return t
    new = ["not-skynet-brain/learning/run.lock", "not-skynet-brain/learning/settings.json", "not-skynet-brain/wiki/me/a.md"]
    t = alone("alone"); said = bring(t)
    check("a brain without an assistant gets its names from its installer", sorted(tree(t)) == new, said + str(sorted(tree(t))))
    check("...once", not bring(t).strip() and sorted(tree(t)) == new, "")
    t = alone("alone-cut"); os.rename(os.path.join(t, "Brain"), os.path.join(t, "not-skynet-brain")); os.rename(os.path.join(t, "not-skynet-brain", "pages"), os.path.join(t, "not-skynet-brain", "wiki"))
    said = bring(t)
    check("...and goes on where it was cut off", sorted(tree(t)) == new, said + str(sorted(tree(t))))
    t = alone("alone-reads"); before = tree(t)
    p = start("-c", LOCK, os.path.join(t, "Brain", "settings", "run.lock"), "stays")
    said = bring(t); end(p)
    check("...not while it reads", "reading just now" in said and tree(t) == before, said)
    t = alone("alone-not"); put(t, "Brain/self/settings/instance.json"); before = tree(t)
    t2 = alone("alone-earlier"); put(t2, ".notskynet/config/instance.json"); before2 = tree(t2); bring(t2)
    check("...nor under an assistant who still lives in the place of before", tree(t2) == before2, str(sorted(tree(t2))))
    t3 = alone("alone-stray"); put(t3, "Brain/learning/note.txt", "mine"); bring(t3)
    check("...and a stray folder of a new name goes aside there too", set(new) <= set(tree(t3)) and len(tree(t3)) == 4, str(sorted(tree(t3))))
    said = bring(t) + bring(alone("alone-given"), BRAIN_HOME="D:/made-up/pages")
    check("...and leaves one that has an assistant to him, and one that is named elsewhere", tree(t) == before and os.path.isdir(os.path.join(base, "alone-given", "Brain")), said)
