"""30 Dec 2026: the assistant could change the framework itself, on every installation. One commit of his there, and "git pull" no longer
went through: updates only go forward where nobody added anything. Now he changes what is in the person's own folder and nothing
else; what the framework needs goes on a list for a person; and what they want always or never has a file of its own that no update
touches. All in throwaway homes and a throwaway repository."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAIL = "robin.example" + "@" + "corp-mail.net"          # (in two parts: this file may hold none itself)
EVOLVE = os.path.join(ROOT, "app", "core", "evolve")
# change.py on a throwaway repository, its self-test a stand-in that passes
CHANGE = "import sys, notskynet_paths, change as C; C.furnish = lambda d: None; C.selftest = lambda n, only=(): (True, '3 passed, 0 failed', []); sys.exit(C.main(sys.argv[1:]))"
PROMPT = r"""const J = require('./app/core/engine/run/context').create(); require('./app/core/mind/prompt')(J);
const t = J.composePrompt('x'); console.log(JSON.stringify({ has: t.includes('Never call before ten.'), after: t.indexOf('THEIR RULES') > t.indexOf('SAFETY'), empty: t.includes('None yet.') })); process.exit(0);"""


def run(check):
    top = tempfile.mkdtemp(prefix="assistant-framework-")
    repo, home = os.path.join(top, "repo"), os.path.join(top, "home")
    os.makedirs(repo)
    for d in ("config", "state", "brain"):
        os.makedirs(os.path.join(home, d))
    paths = os.pathsep.join(os.path.join(ROOT, "app", "core", *p) for p in (("engine", "settings"), ("engine", "guard"), ("evolve",)))
    env = {k: v for k, v in os.environ.items() if k not in ("ASSISTANT", "NOTSKYNET_STATE", "NOTSKYNET_CONFIG") and not k.startswith("NOTSKYNET_UN")}
    env |= {"NOTSKYNET_HOME": home, "NOTSKYNET_ROOT": repo, "PYTHONPATH": paths, "PYTHONUTF8": "1", "NOTSKYNET_LAYOUT": os.path.join(ROOT, "app", "core", "engine", "settings", "layout.json")}
    git = lambda *a, cwd=repo: subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    git("init", "-q", "-b", "stable")                     # (as the installer brings it: no "main")
    for k, v in (("user.name", "t"), ("user.email", "nobody"), ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
        git("config", k, v)
    open(os.path.join(repo, "lamp.py"), "w").write("lamp = 'dim'\n")
    git("add", "-A"); git("commit", "-q", "-m", "base")

    def change(*a, **more):
        r = subprocess.run([sys.executable, "-c", CHANGE, *a], capture_output=True, text=True, encoding="utf-8", env=env | more, timeout=120)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"error": (r.stdout + r.stderr)[-400:]}

    # ---- in his own sessions the tools refuse, however they were reached ----
    base = git("rev-parse", "HEAD")
    s = change("start", "lamp-dim", ASSISTANT="1")
    w = change("start", "lamp-dim", ASSISTANT="1", NOTSKYNET_UNATTENDED="1", NOTSKYNET_SELF="1", NOTSKYNET_WORKER="7")
    check("he cannot begin a change to the framework, nor can a run of his started for a change to himself, and he is told where it goes",
          all(x.get("ok") is False and "--framework" in x.get("error", "") for x in (s, w)) and git("branch", "--list", "change/*") == "", str([s, w])[:500])
    d = change("start", "lamp-dim").get("folder", top)
    open(os.path.join(d, "lamp.py"), "w").write("lamp = 'mended'\n")
    f = change("finish", "lamp-dim", ASSISTANT="1")
    m = subprocess.run([sys.executable, os.path.join(EVOLVE, "fixguard.py"), "merge", git("rev-parse", "--abbrev-ref", "HEAD", cwd=d)], capture_output=True, text=True, encoding="utf-8", env=env | {"ASSISTANT": "1"}, timeout=60)
    check("...nor put in one that a person has begun", f.get("ok") is False and "Not merged" in m.stdout and git("rev-parse", "HEAD") == base, str(f) + m.stdout[-300:])

    # ---- a person can, also where there is no "main", and nothing personal gets into the history ----
    git("commit", "-qam", f"asked by {MAIL}", cwd=d)
    f1 = change("finish", "lamp-dim")
    git("commit", "-q", "--amend", "-m", "lamp", cwd=d)
    open(os.path.join(d, "lamp.py"), "w").write(f"lamp = '{MAIL}'\n"); git("commit", "-qam", "two", cwd=d)
    open(os.path.join(d, "lamp.py"), "w").write("lamp = 'mended'\n"); git("commit", "-qam", "three", cwd=d)
    f2 = change("finish", "lamp-dim")
    git("reset", "-q", "--soft", base, cwd=d); git("commit", "-qm", "lamp", cwd=d)
    f3 = change("finish", "lamp-dim")
    check("a person's change goes in once its history holds nothing personal", "commit message has an e-mail" in f1.get("error", "") and "earlier commit" in f2.get("error", "")
          and f3.get("ok") is True and "mended" in git("show", "stable:lamp.py"), str([f1, f2, f3])[:900])

    # ---- the guard: the shipped instructions are not his to edit, his rules are ----
    genv = env | {"ASSISTANT": "1", "NOTSKYNET_ROOT": ROOT}
    open(os.path.join(home, "brain", "instructions.md"), "w").write("SAFETY\n")

    def gate(path):
        pl = {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}, "tool_use_id": "t1"}
        return subprocess.run([sys.executable, "-c", "import sys, json, notskynet_paths, changegate as G; d = json.load(sys.stdin); print(json.dumps(G.pre(d['tool_name'], d['tool_input'], 't1')))"],
                              input=json.dumps(pl), capture_output=True, text=True, encoding="utf-8", env=genv, timeout=60).stdout
    told, rules, code = gate(os.path.join(home, "brain", "instructions.md")), gate(os.path.join(home, "brain", "rules.md")), gate(os.path.join(ROOT, "app", "core", "mind", "prompt.js"))
    check("an edit of the shipped instructions is sent to rules.md, one of the framework to the list, and rules.md is his to write",
          "rules.md" in told and "deny" in told and "--framework" in code and rules.strip() == "null", str([told[:200], rules[:200], code[:200]]))

    # ---- what they want always or never is in every session, after the instructions ----
    def prompt():
        r = subprocess.run(["node", "-e", PROMPT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=genv, timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"error": r.stderr[-300:]}
    none = prompt()
    open(os.path.join(home, "brain", "rules.md"), "w", encoding="utf-8").write("- Never call before ten.\n")
    some = prompt()
    check("their rules are read in every session, after the instructions that ship", none.get("empty") is True and some == {"has": True, "after": True, "empty": False}, str([none, some]))

    # ---- the list ----
    def items(*a):
        r = subprocess.run([sys.executable, os.path.join(EVOLVE, "openitems.py"), *a], capture_output=True, text=True, encoding="utf-8", env=genv, timeout=60)
        return json.loads(r.stdout.strip().splitlines()[-1])
    a = items("seen", "slow-start", "It starts slowly", "--evidence", "4 of 5 days, app/x.js:12", "--framework")
    items("seen", "tide-tool", "The tide tool prints nothing")
    f, whole = items("framework"), items("list")
    check("what the framework needs stands on its own list with the evidence, and he does not promise when", a.get("ok") is True and "do not promise" in a.get("say", "")
          and [x["key"] for x in f["framework"]] == ["slow-start"] and "app/x.js:12" in f["framework"][0]["evidence"][0] and len(whole["open"]) == 2, str([a, f]))
    raw = os.path.join(home, "brain", "tracking", "open-items.json")
    rows = json.load(open(raw, encoding="utf-8"))
    for x in rows:
        x["nights"] = ["2026-12-01", "2026-12-02", "2026-12-03"]
    json.dump(rows, open(raw, "w", encoding="utf-8"))
    check("...and it is never due for him, nor asked of them in the morning; a problem of his own is", [x["key"] for x in items("due")["due"]] == ["tide-tool"], str(items("due")))
    items("close", "tide-tool", "--how", "refused", "leave it")
    no = items("seen", "tide-tool", "The tide tool prints nothing")
    back = items("reopen", "tide-tool")
    check("a no stays a no until they take it back", "refused" in no and back.get("ok") is True and "tide-tool" in [x["key"] for x in items("list")["open"]], str([no, back]))

    text = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    told = {n: text("starter", "brain", *n.split("/")) for n in ("instructions.md", "skills/self-improve/SKILL.md", "skills/arrival-briefing/SKILL.md", "BRAIN.md")}
    check("no text of his still sends him into the framework", not [n for n, t in told.items() if any(x in t for x in ("change.py", "fixguard", "fixes.py", "developer mode", "proposals/"))], str([n for n in told]))
