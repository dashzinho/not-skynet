"""15 Dec 2026: "in the background, in the Calculator app, press 7": done in a window that stays behind theirs, while they go
on working (elements.py do ... --back). Only what an app can be asked for directly: a press through its own pattern, a
field given its content. No mouse, no key, no window put in front; what sends or deletes still waits for their yes.
Also here: scrolling by amounts and "more", the notes of how they like things in one app, and letters that only look
like ours. Nothing real is pressed or typed."""
import contextlib, io, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for d in (os.path.join(ROOT, "app", "features", "abilities", "pc"), os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.dirname(os.path.abspath(__file__))):
        if d not in sys.path:
            sys.path.insert(0, d)
    import batch, elements as E
    import screenrisk as R
    import several_steps_in_one_call as S
    keep = E.save, E.load, E.noted, R.grant, R.hint, R._hints
    E.save, E.load, E.noted, R.grant, R.hint, R._hints = (lambda *a: None), (lambda: None), (lambda *a: None), (lambda *a, **k: None), (lambda *a, **k: None), (lambda now=None: [])

    class W(S.World):
        def __init__(self):
            super().__init__(S.N(50032, "Form", pats=set(), kids=[S.N(50000, "Tidy"), S.N(50000, "Send"), S.N(50000, "Odd", pats=set()), S.N(50004, "City", pats={"value"}), S.N(50004, "Pin", pats={"value"}, password=True)]), "form.exe", "Form")
            self.fg, self.puts = 999, []                         # (another window is in front all along)
        def window(self, part):
            return (self.hwnd, self.app, self.title, "") if part == "Form" else (999, "other.exe", "Theirs", "")
        def put(self, it, text):
            self.puts.append((it["name"], text))
            return 0, "filled"

    def go(w, steps, *more):
        out = io.StringIO()
        o, _ = E.options(["--window", "Form", *more])
        with contextlib.redirect_stdout(out):
            code = batch.run(E, w, o, steps)
        return code, out.getvalue()
    try:
        w = W(); code, t = go(w, "put 'City' = 'Rome'; press 'Tidy'", "--back")
        check("pressed and filled with another window in front all the while", code == 0 and w.puts == [("City", "Rome")] and [x[1] for x in w.acted] == ["Tidy"] and not w.clicked and w.fg == 999, t)
        check("...and it is that window's list that comes back, not theirs", "Form - Form" in t and "Theirs" not in t, t[-200:])
        for bad in ("key enter", "type 'x'", "focus 'City'", "click 1,2 'x'", "scroll down"):
            w = W(); code, t = go(w, "press 'Tidy'; " + bad, "--back")
            check(f"refused whole in the background: {bad}", code == 2 and not w.acted and not w.typed and not w.keyed, t)
        w = W(); code, t = go(w, "press 'Odd'", "--back")
        check("what can only be pressed with the mouse is not", code != 0 and not w.clicked, t)
        w = W(); code, t = go(w, "press 'Send'", "--back")
        check("what sends waits for a spoken yes there too", code == 2 and not w.acted, t)
        w = W(); code, t = go(w, "put 'Pin' = '1234'", "--back")
        check("a password field is never filled", code == 2 and not w.puts, t)
        w = W(); w.fg = w.hwnd; code, t = go(w, "put 'City' = 'Rome'")
        check("with the window in front, text is typed and not put", code == 2 and not w.puts, t)
        check("what is put in is not written down", "Rome" not in R.redact("py elements.py do \"put 'City' = 'Rome'; press 'Tidy'\" --back"))
        check("letters that only look like ours are read as ours", R.consequential("\u0405end") == "send" and R.consequential("Se\u200bnd") == "send" and R.consequential("D\u0435lete") == "delete" and not R.consequential("Design"))
    finally:
        E.save, E.load, E.noted, R.grant, R.hint, R._hints = keep

    home = tempfile.mkdtemp(prefix="assistant-notes-")
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("NOTSKYNET_")}, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "PYTHONIOENCODING": "utf-8"}
    note = lambda *a, **k: subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "abilities", "pc", "appnotes.py"), *a], capture_output=True, text=True, encoding="utf-8", env={**env, **k})
    note("add", "Notepad", "sign with A")
    for i in range(6):
        last = note("add", "notepad.exe", f"note {i}")
    check("notes of an app are kept, five at most", note("list", "Notepad").stdout.count(". ") == 5 and last.returncode == 1, note("list").stdout)
    check("not by a run nobody attends", note("add", "Word", "x", NOTSKYNET_UNATTENDED="1").returncode == 1 and "word" not in note("list").stdout)
    js = r"""const p = require(process.argv[1]), seen = [];
const L = (app, t) => `${app} - ${t} (2 of 2)\\n1 button "Seven"\\n2 edit "City"`;
(async () => { const out = {};
  const task = async (goal, answers, o = {}) => { const c = { ran: [], prompts: [] }; const t = new p.Task(goal, { model: { ask: async (x) => { c.prompts.push(x.text || x); return { text: answers.shift() || 'defer "no"', why: '' }; }, interrupt() {} }, tools: { py: 'py', elements: 'elements.py', pcctl: 'pcctl.py' }, clock() {}, log() {}, ask() {}, notes: () => ({ notepad: ['sign with A'], word: ['never'] }), judge: async () => ({ ok: true }), list: async () => L('Notepad', 'Untitled'), run: async (a, on) => { on({ kill() {} }); c.ran.push(a.slice(1)); return { code: 0, out: a[1] === 'do' ? a[2].split('; ').map((_, i) => `${i + 1} done: x`).join('\\n') + '\\n\\n' + L('Calculator', 'Calculator') : L('Calculator', 'Calculator') }; }, ...o }); c.r = await t.go(); return c; };
  out.back = await task('In the Calculator app, press 7 in the background', ['press #1 "Seven"\\ndone "Seven."']);
  out.key = await task('In the background, in the Calculator app, press enter', ['key enter']);
  out.notes = await task('press the Seven button', ['press #1 "Seven"\\ndone "Ok."']);
  out.wheel = await task('In the Calculator app, scroll down a lot', []);
  console.log(JSON.stringify(out)); })();"""
    r = subprocess.run(["node", "-e", js.replace("\\\\n", "\\n"), os.path.join(ROOT, "app", "core", "mind", "pilot.js")], capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except ValueError:
        check("the pilot runs", False, r.stdout[-300:] + r.stderr[-600:])
        return
    b = o["back"]
    check("the pilot: its window is listed where it is, and every command says it is in the background", b["ran"][0][0] == "list" and b["ran"][1][1] == "press 'Seven'" and "--back" in b["ran"][1] and b["r"]["how"] == "done", str(b["ran"]))
    check("...a key is not sent: handed back, with the reason", [x[0] for x in o["key"]["ran"]] == ["list"] and o["key"]["r"]["how"] == "handback" and "background" in o["key"]["r"]["why"], str(o["key"]))
    check("the notes of the app at hand are given, and of no other", "sign with A" in o["notes"]["prompts"][0] and "never" not in o["notes"]["prompts"][0].split("How they like")[1][:80] and "sign with A" not in b["prompts"][0], o["notes"]["prompts"][0][:400])
    check("scrolling by an amount asks no model", o["wheel"]["prompts"] == [] and o["wheel"]["ran"][-1][1] == "scroll down 10", str(o["wheel"]["ran"]))
