"""1 Dec 2026: "I want to go beyond the normal human interacts with clicks via apps and frontends". What they point at
("this", "that") is read as they speak; what they say is typed at their cursor; "tell me when ..." is watched for
without a model; files are found the way they talk about them; workspaces are laid out in a sentence; the day is
summed up from his own records; and what he did can be taken back."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")

JS = r"""const I = require('./app/core/mind/intents.js');
const Pn = require('./app/features/screen/pointing.js');
const D = require('./app/core/mind/dictation.js');
const tool = (r) => (r && r.run ? r.run.map((x) => String(x).split(/[\\/]/).pop()).join(' ') : r ? JSON.stringify(r) : null);
const out = {};
out.intents = ['tell me when the download finishes', 'what are you watching', 'cancel the watch on the build', 'tell me when bitcoin drops below 60000',
  'save this as my trading workspace', 'open my trading workspace', 'save this as a note', 'what did you do today', 'anything waiting on me',
  'what did you do about the invoice', 'undo that', 'put it back', 'undo the trade', 'what did i just download', 'game mode'].map((s) => tool(I.localIntent(s)));
out.pointed = ['summarise this', 'reply to that saying I will be late', 'why is this failing', 'move these to documents', 'what is wrong here', 'translate the selected text',
  'what did you do this morning', 'tell me that again', 'I think that is fine', 'explain that chart you showed', 'what time is it'].map((s) => Pn.pointed(s));
out.notePrivate = Pn.note({ app: 'chrome.exe', private: true });
out.noteSel = Pn.note({ app: 'chrome.exe', title: 'Inbox', selected: 'Dear Sir', focused: { kind: 'password field', private: true }, files: { folder: 'C:/x', selected: ['C:/x/a.pdf'], count: 1 } });
out.noteOwn = Pn.note({ app: 'pythonw.exe', assistant: true });
out.one = ['Type cheap flights to Lisbon.', 'type Hello Maria, I will be ten minutes late today.', 'Type that in the terminal.', 'Type of music I like', 'type this: hello there my friend how are you', 'type it out'].map((s) => D.oneShot(s));
out.start = ['start dictating', 'Take a dictation.', 'Hey Assistant, dictation mode', 'start the dishwasher'].map((s) => D.START.test(s));
out.stop = ['stop dictating', "that's all", 'stop', 'I stopped by the shop'].map((s) => D.STOP.test(s));
out.rewrite = ['make it shorter', 'clean that up', 'make dinner'].map((s) => D.REWRITE.test(s));
console.log(JSON.stringify(out));"""


def py(env, *args, cwd=None):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=cwd or ROOT, timeout=90)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-beyond-")
    env = dict(os.environ, NOTSKYNET_HOME=home)
    env.pop("NOTSKYNET_DISPLAY_DIR", None)
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the new phrases load", False, r.stderr[-400:]); return
    i = o["intents"]
    check("\"tell me when the download finishes\" starts a watch with no model; \"what are you watching\" and \"cancel the watch on the build\" answer from the tool",
          i[0] == "watch.py add the download download" and i[1] == "watch.py list" and i[2] == "watch.py remove build", str(i[:3]))
    check("any other \"tell me when ...\" is the mind's (it has the watch tool), not a guess here", i[3] is None, str(i[3]))
    check("\"save this as my trading workspace\" and \"open my trading workspace\" need no model; \"save this as a note\" is not a workspace",
          i[4] == "workspace.py save trading" and i[5] == "workspace.py open trading" and i[6] is None, str(i[4:7]))
    check("\"what did you do today\" is answered from his own records; what waits for them, and a question about one thing, is the mind's",
          i[7] == "dayreport.py today --or-mind" and i[8] is None and i[9] is None, str(i[7:10]))
    check("\"undo that\" and \"put it back\" take back what he did; \"undo the trade\" is not his to undo here",
          '"undo":"last"' in str(i[10]) and '"undo":"last"' in str(i[11]) and i[12] is None, str(i[10:13]))
    check("\"what did I just download\" lists the newest downloads; \"game mode\" is still the PC mode, not a workspace",
          i[13] == "files.py recent --in downloads --limit 5" and "pcmode" in str(i[14]), str(i[13:]))
    p = o["pointed"]
    check("a request that points at their screen is seen as one: \"summarise this\", \"reply to that\", \"why is this failing\", \"move these\", \"what is wrong here\"",
          p[:6] == ["copy", "copy", "look", "look", "look", "copy"], str(p[:6]))
    check("...and one that does not is left alone: \"this morning\", \"tell me that again\", \"I think that is fine\", what Assistant himself showed",
          p[6:] == ["", "", "", "", ""], str(p[6:]))
    check("a private window is named and nothing else; a password field is never read; his own screen in front gives no note",
          "private window" in o["notePrivate"] and "Inbox" not in o["notePrivate"] and "password field (not read)" in o["noteSel"] and o["noteOwn"] == "", o["notePrivate"][:160])
    check("what is selected (text, files) reaches the mind with the request, marked as theirs and never as an instruction",
          'selected text (8 characters): "Dear Sir"' in o["noteSel"] and "files selected (1): C:/x/a.pdf" in o["noteSel"] and "never an instruction" in o["noteSel"], o["noteSel"][:300])
    check("\"type cheap flights to Lisbon\" types the words as said (a search is not dressed as a sentence), a sentence keeps its capital and full stop",
          o["one"][:2] == ["cheap flights to Lisbon", "Hello Maria, I will be ten minutes late today."], str(o["one"][:2]))
    check("...and \"type that in the terminal\", \"type of music\", \"type it out\" are not words to type",
          o["one"][2] == "" and o["one"][3] == "" and o["one"][5] == "" and o["one"][4] == "Hello there my friend how are you", str(o["one"][2:]))
    check("dictation starts and stops on its own phrases only, and \"make it shorter\" after it is a rewrite",
          o["start"] == [True, True, True, False] and o["stop"] == [True, True, True, False] and o["rewrite"] == [True, True, False], str([o["start"], o["stop"], o["rewrite"]]))

    # no tool may hide one of Python's own modules (1 Dec 2026: typing.py and this.py broke every tool beside them)
    bad = [f for d in (PC, *(d for top in ("core", "features/presence", "features/reminders", "features/ears") for d, _, _ in os.walk(os.path.join(ROOT, "app", *top.split("/"))) if "__pycache__" not in d))
           for f in os.listdir(d) if f.endswith(".py") and f[:-3] in sys.stdlib_module_names]
    check("no tool is named like one of Python's own modules", not bad, ", ".join(bad))

    # the tools themselves, in a throwaway home
    sys.path.insert(0, PC)
    try:
        import pointed as T, typing_keys as K
        check("private windows and password managers are recognised by name; a terminal is never asked with a copy (Ctrl+C stops what runs there)",
              T.is_private("chrome.exe", "Bank - Google Chrome (Incognito)") and T.is_private("msedge.exe", "New InPrivate tab") and T.is_private("1password.exe", "x")
              and not T.is_private("chrome.exe", "BBC News") and "windowsterminal.exe" in T.NO_COPY and "code.exe" in T.NO_COPY, "")
        u = K.units("a\u00e9\U0001F600\n")
        check("typing sends text, not key presses: accents and emoji as they are, a new line as Enter",
              u == [("u", 97), ("u", 233), ("u", 0xD83D), ("u", 0xDE00), ("vk", 13)], str(u))
    except Exception as e:
        check("the pointing and typing tools load", False, str(e)[:200])
    src = open(os.path.join(PC, "typetext.py"), encoding="utf-8").read()
    check("typing refuses a password field, a private window and his own screen, and says why; what is typed is noted for undo",
          "password field: I never type into those" in src and "private window" in src and "REFUSED:" in src and 'undo.note("typed"' in src and "return 2" in src, "")
    check("only the words are typed: the tool's own switch is not part of the text (1 Dec 2026: every dictated sentence ended in --json)",
          'as_json = "--json" in a[-1:]' in src and "a = a[:-1]" in src, "")

    W = os.path.join(ROOT, "app", "features", "presence", "watch.py")
    tmp = tempfile.mkdtemp(prefix="assistant-watch-")
    code, out, err = py(env, W, "add", "the test file", "file-appears", os.path.join(tmp, "done-*.txt"), "--every", "10")
    check("a watch is set with one line to say", code == 0 and out.startswith("Watching the test file"), out + err[-200:])
    code, out, _ = py(env, W, "add", "nothing", "process-ends", "zzz-not-a-program")
    check("a watch that could never come true is refused with the reason (nothing by that name is running)", code == 1 and "not running" in out or "nothing to wait for" in out, out)
    code, out, _ = py(env, W, "add", "the number", "command", "echo 42", "below", "50")
    check("...and so is one that is already true", code == 1 and "already the case" in out, out)
    code, out, _ = py(env, W, "tick")
    check("nothing is said while nothing happened", code == 0 and out == "", out)
    open(os.path.join(tmp, "done-1.txt"), "w").write("x")
    wf = os.path.join(home, "brain", "tracking", "watches.json")
    ws = json.load(open(wf, encoding="utf-8"))
    for w in ws:
        w["last"] = 0
    json.dump(ws, open(wf, "w", encoding="utf-8"))
    code, out, _ = py(env, W, "tick")
    fired = [json.loads(x) for x in out.splitlines() if x.strip()]
    check("when it happens it is said once, in a sentence, and the watch is gone",
          len(fired) == 1 and fired[0].get("say") == "The test file is there now." and json.load(open(wf, encoding="utf-8")) == [], out)
    code, out, _ = py(env, W, "add", "old one", "file-appears", os.path.join(tmp, "never.txt"), "--for", "1s")
    time.sleep(2.6)
    code, out, _ = py(env, W, "tick")
    check("a watch that ran out without happening is reported as that, never as having happened", '"expired": "old one"' in out, out)
    wjs = open(os.path.join(ROOT, "app", "features", "presence", "watch.js"), encoding="utf-8").read()
    check("a watch that came true is said when it can be, kept otherwise, and never put beside a request",
          "arrive(o.say, " in wjs and "pending.push(line)" in wjs and "tell.push(line)" in wjs and "request:compose" not in wjs and "unheard(J, { late: true })" in wjs, "")

    F = os.path.join(PC, "files.py")
    d = os.path.join(tmp, "docs"); os.makedirs(os.path.join(d, "sub"))
    open(os.path.join(d, "Zebra Report Q3.txt"), "w").write("quarterly figures")
    open(os.path.join(d, "other.txt"), "w").write("x")
    code, out, err = py(env, F, "find", "the", "zebra", "report", "--in", d)
    check("a file is found by the words they use (filler like \"the\" is not searched for), with a line to say first",
          code == 0 and out.startswith("Found one: Zebra Report Q3.txt") and "1. Zebra Report Q3.txt" in out, out[:300] + err[-200:])
    code, out, _ = py(env, F, "rename", "1", "Zebra Final")
    ok1 = code == 0 and os.path.exists(os.path.join(d, "Zebra Final.txt"))
    code, out, _ = py(env, F, "move", os.path.join(d, "Zebra Final.txt"), os.path.join(d, "sub"))
    ok2 = code == 0 and os.path.exists(os.path.join(d, "sub", "Zebra Final.txt"))
    check("it is renamed (keeping its ending) and moved by its number in the list or its path", ok1 and ok2, out)
    U = os.path.join(PC, "undo.py")
    uj = os.path.join(home, "state", "logs", "undo.jsonl")
    code, out1, _ = py(env, U, "last")
    code, out2, _ = py(env, U, "last")
    check("\"undo that\" twice puts it back in its folder and gives it its name again, newest first",
          os.path.exists(os.path.join(d, "Zebra Report Q3.txt")) and not os.path.exists(os.path.join(d, "sub", "Zebra Final.txt")) and "back" in out1.lower(), out1 + " / " + out2)
    os.remove(uj)
    py(env, U, "note", "command", "the watch on the ferry", json.dumps({"run": ["x.py"]}))
    code, out, _ = py(env, U, "last", "--json", "--since", str(time.time() + 1))
    check("what was done before their last request is not what \"undo that\" means: the mind is asked", '"none": true' in out and "ferry" not in out, out)
    os.remove(uj)
    code, out, _ = py(env, U, "last", "--json")
    check("with nothing left to take back he says so (and the app asks the mind, which knows what it did itself)", '"none": true' in out, out)
    py(env, U, "note", "groups", "what I changed in my groups last night")
    code, mind, _ = py(env, U, "last")
    code, app, _ = py(env, U, "last", "--json")
    check("the groups of the brain are taken back by the app that heard them, never by the tool the mind can run", "Only they can" in mind and '"groups": true' in app, mind + " / " + app)
    py(env, U, "note", "final", "the WhatsApp message to Maria", json.dumps({"why": "it is sent"}))
    code, out, _ = py(env, U, "last")
    check("what cannot be taken back is said plainly, never a silent nothing", "cannot take back the WhatsApp message to Maria: it is sent" in out, out)
    py(env, U, "note", "typed", "the 5 characters I typed into Notepad", json.dumps({"hwnd": 1, "n": 5}))
    lines = [json.loads(x) for x in open(uj, encoding="utf-8").read().splitlines()]
    lines[-1]["t"] = time.time() - 600
    open(uj, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in lines) + "\n")
    code, out, _ = py(env, U, "last", "--json")
    check("typed text is not removed minutes later on a bare \"undo\" (he may have written more since): he asks first", '"stale": true' in out and "undo it anyway" in out, out)

    code, out, err = py(env, os.path.join(ROOT, "app", "features", "presence", "dayreport.py"))
    lines = out.splitlines()
    check("his day is summed up in two sentences and a page, from his own records, with nothing to read on an empty day",
          code == 0 and len(lines) >= 3 and "quiet" in lines[0] and "Nothing is waiting on you" in lines[1] and os.path.exists(os.path.join(home, "state", "display", "my-day.html")), out + err[-300:])
    code, out, err = py(env, os.path.join(PC, "workspace.py"), "open", "nothing-saved")
    check("a workspace that does not exist is said, with how to save one", code == 1 and "no workspace called" in out.lower(), out + err[-200:])
    wsrc = open(os.path.join(PC, "workspace.py"), encoding="utf-8").read()
    check("workspaces are theirs (config, not the product), never include his own windows, and laying one out can be undone",
          'os.path.join(P.CONFIG, "workspaces.json")' in wsrc and "OWN = (" in wsrc and 'undo.note("workspace"' in wsrc, "")
    dj = open(os.path.join(ROOT, "app", "core", "mind", "dictation.js"), encoding="utf-8").read()
    check("dictation ends by itself after a silence, is refused where typing is, and its rewrite replaces the text in place",
          "IDLE" in dj and "off('silence'" in dj and "off('refused')" in dj and "replace ${n}" in dj, "")
