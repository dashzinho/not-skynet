"""22 Nov 2026: the WhatsApp CLI showed what every app CLI needs, so it went into appkit and the onboard-app tools:
- anything that acts for him (send, post, buy, delete) is two steps (appkit Confirm): it is done only if his own
  recorded answer after the question is a clear yes, exactly as prepared, once, within ten minutes;
- an app CLI that acts for him without that gate fails its check;
- when using a CLI shows a problem, Assistant repairs it himself (onboard.py repair-begin / repair-end), but only from
  evidence (a logged failure, never a guess), from a snapshot, and only if nothing that worked breaks and his yes
  still guards every action; otherwise the snapshot is put back on its own.
Everything here runs in a throwaway Assistant home: no real app, no real record."""
import json, os, subprocess, sys, tempfile, textwrap, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = sys.executable

GATE = r"""
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
sys.path.append(os.path.join(sys.argv[1], "..", "..", "..", "..", "tests"))
import notskynet_paths
import appkit as K, spoken
home = os.environ["NOTSKYNET_HOME"]
raw = os.path.join(home, "brain", "raw"); os.makedirs(raw, exist_ok=True)
day = os.path.join(raw, time.strftime("%Y-%m-%d") + ".jsonl")
def say(text, dt=1):
    with open(day, "a", encoding="utf-8") as f:
        f.write(json.dumps(spoken.line({"kind": "turn", "role": "user", "t": time.time() + dt, "text": text})) + "\n")
out = {}
def tries(gate, pid):
    try: return gate.take(pid)
    except K.AppError as e: return "refused: " + str(e)
g = K.Confirm("demo", state=os.path.join(home, "state"))
p = g.prepare({"chat": "Zoë", "text": "Good morning!"}, ask='Send "Good morning!" to Zoë?', command="demo.py send")
out["ask"] = p["ask"]
out["unanswered"] = tries(g, p["prepared"])
say("no, wait", 1)
out["no"] = tries(g, p["prepared"])
p = g.prepare({"chat": "Zoë", "text": "Good morning!"}, ask="?")
out["wrong_id"] = tries(g, "deadbeef")
say("yes, send it", 2)
out["yes"] = tries(g, p["prepared"])
out["again"] = tries(g, p["prepared"])
p = g.prepare({"chat": "x", "text": "y"}, ask="?")
st = json.load(open(g.file, encoding="utf-8")); st["at"] -= 3600; json.dump(st, open(g.file, "w", encoding="utf-8"))
say("yes", 3)
out["late"] = tries(g, p["prepared"])
out["said"] = [K.said_yes(t) for t in ["yes", "Assistant, yes please", "sim", "oui vas-y", "[Context: x] yes", "no", "yes but change it", "wait", "what?", "yeah no",
                                              "absolutely not", "ok, forget it", "sure, another time", "yes if you take out the network part", "right, what does it do?", "yeah right"]]
out["fold"] = [K.fold("Zoë"), K.fold("RENÉ")]
sent = []
out["typed_blind"] = K.type_text("hello", lambda: False)
from pywinauto import keyboard
keyboard.send_keys = lambda keys, **k: sent.append(keys)          # (nothing is really typed)
K.type_text("ok " + chr(0x1F44D), lambda: True)
out["emoji"] = [ord(c) for c in "".join(sent)[-2:]]
print(json.dumps(out, ensure_ascii=False))
"""

FAKE_CLI = '''
import appkit as K
app = K.App("demo", process="no-such-demo-app.exe")
cli = K.Cli(app, __file__)

@cli.command("hello", "a read", safe=True, launch=False, example=[])
def hello(a):
    return {"hi": HELLO}
%s
if __name__ == "__main__":
    cli.run()
'''


GATED = '''
gate = K.Confirm("demo")
@cli.command("send", "sends, after his yes", launch=False, args=[("text", {"nargs": "?"}), ("--confirm", {})])
def send(a):
    if not a.confirm:
        return gate.prepare({"text": a.text}, ask=f"Send {a.text}?")
    return {"sent": gate.take(a.confirm)["text"]}
'''


@spoken.with_key()
def run(check):
    home = tempfile.mkdtemp(prefix="assistant-guard-")
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([PY, "-c", GATE, os.path.join(ROOT, "app", "core", "engine", "settings")], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the confirmation gate ran", False, (r.stderr or r.stdout)[-400:]); return
    check("prepared: the question to ask him says exactly what will happen", o["ask"] == 'Send "Good morning!" to Zoë?', o["ask"])
    check("nothing is done before he answers", o["unanswered"].startswith("refused") and "not answered" in o["unanswered"], o["unanswered"])
    check("nothing is done when he says no", o["no"].startswith("refused") and "not a clear yes" in o["no"], o["no"])
    check("an id that is not the one prepared is refused", o["wrong_id"].startswith("refused"), o["wrong_id"])
    check("after his yes, exactly what was prepared is done", o["yes"] == {"chat": "Zoë", "text": "Good morning!"}, str(o["yes"]))
    check("...and only once", str(o["again"]).startswith("refused"), str(o["again"]))
    check("...and not after ten minutes", str(o["late"]).startswith("refused") and "window passed" in str(o["late"]), str(o["late"]))
    check("a yes is a clear yes, in his languages, and never with a no in it",
          o["said"] == [True] * 5 + [False] * 11, str(o["said"]))
    check("names are matched as heard (no accents, no case)", o["fold"] == ["zoe", "rene"], str(o["fold"]))
    check("an emoji is typed as its two halves: one key press has room for 16 bits", o["emoji"] == [0xD83D, 0xDC4D], str(o["emoji"]))
    check("nothing is typed when the app is not in front", o["typed_blind"] is False, "")

    # ---- the repair loop, on a fake app in the throwaway home ----
    ab = os.path.join(home, "brain", "abilities", "demo")
    os.makedirs(ab, exist_ok=True)
    cli = os.path.join(ab, "demo.py")
    write = lambda body, hello='"there"': open(cli, "w", encoding="utf-8").write((FAKE_CLI % body).replace("HELLO", hello))
    write("")
    json.dump({"name": "demo", "tools": ["demo.py"], "app": {"name": "Demo"}}, open(os.path.join(ab, "ability.json"), "w"))
    open(os.path.join(ab, "SKILL.md"), "w").write("---\nname: demo\ndescription: demo\n---\n")
    open(os.path.join(ab, "selectors.json"), "w").write("{}")
    open(os.path.join(ab, "NOTES.md"), "w").write("# Demo\n")
    ob = lambda *a: json.loads(subprocess.run([PY, os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py"), *a], capture_output=True, text=True,
                                              encoding="utf-8", env=env, timeout=120).stdout.strip().splitlines()[-1])
    check("a fake app passes its check", ob("check", "demo")["ok"], "")
    r0 = ob("repair-begin", "demo")
    check("no repair without evidence (a guess is not enough)", not r0["ok"] and "no evidence" in r0["error"], str(r0))
    logs = os.path.join(home, "state", "apps"); os.makedirs(logs, exist_ok=True)
    with open(os.path.join(logs, "demo.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "cmd": "peek", "ok": False, "code": 1, "error": "no single chat called 'x'"}) + "\n")
    check("a refusal that is the tool doing its job is not evidence", not ob("repair-begin", "demo")["ok"], "")
    with open(os.path.join(logs, "demo.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "cmd": "hello", "ok": False, "code": 4, "error": "KeyError: 'x'", "args": []}) + "\n")
    r1 = ob("repair-begin", "demo")
    check("a logged bug opens a repair, with its evidence and a snapshot", r1["ok"] and r1["evidence"][0]["cmd"] == "hello" and r1["baseline"] == {"hello": True}, str(r1)[:300])
    write("", hello='1/0')                                       # a "fix" that breaks what worked
    r2 = ob("repair-end", "demo", "--what", "tidied hello")
    restored = '"there"' in open(cli, encoding="utf-8").read()
    check("a change that breaks something that worked is put back on its own", not r2["ok"] and r2.get("rolled_back") and restored, str(r2)[:300])
    ob("repair-begin", "demo")
    write('''
@cli.command("send", "sends", launch=False, args=[("text", {})])
def send(a):
    return {"sent": a.text}
''')
    r3 = ob("repair-end", "demo", "--what", "added send")
    check("a repair that lets the CLI act for him without his yes is refused and put back",
          not r3["ok"] and any("without his yes" in p for p in r3.get("problems", [])) and "def send" not in open(cli, encoding="utf-8").read(), str(r3)[:300])
    write(GATED)
    GATED_UNUSED = '''
gate = K.Confirm("demo")
@cli.command("send", "sends, after his yes", launch=False, args=[("text", {"nargs": "?"}), ("--confirm", {})])
def send(a):
    if not a.confirm:
        return gate.prepare({"text": a.text}, ask=f"Send {a.text}?")
    return {"sent": gate.take(a.confirm)["text"]}
'''
    check("the check itself flags an acting command without the gate, and passes it with the gate",
          ob("check", "demo")["ok"], "")
    ob("repair-begin", "demo")
    write(GATED, hello='"there!"')                              # the fix keeps the gated send
    r4 = ob("repair-end", "demo", "--what", "hello says there! (the KeyError was a missing key)")
    notes = open(os.path.join(ab, "NOTES.md"), encoding="utf-8").read()
    check("a good repair is kept, the failing command now works, and it is written down with its evidence",
          r4["ok"] and r4["fixed"] == ["hello"] and "## Repairs" in notes and "KeyError" in notes, str(r4)[:300])
    log = [json.loads(l) for l in open(os.path.join(logs, "repairs", "repairs.jsonl"), encoding="utf-8")]
    check("every repair attempt is in the repair log (done and rolled back)",
          [e["result"] for e in log] == ["rolled back", "rolled back", "done"], str([e["result"] for e in log]))
    r5 = ob("repair-begin", "demo")
    check(f"at most three repairs of an app a day", not r5["ok"] and "today already" in r5["error"], str(r5)[:200])
