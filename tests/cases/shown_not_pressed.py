"""15 Dec 2026: "show me where the History tab is": boxes over the window and a sentence, and nothing pressed
(app/core/mind/pilot.js guides, app/features/abilities/pc/elements.py show, marks.pyw). What must hold: no verb that does something is
taken while he shows, whatever the planner writes; a place is taken by its number and name, or a point of a picture;
what is not on the screen is not shown; a question about the world is not taken for one about the window."""
import contextlib, importlib.machinery, importlib.util, io, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const p = require(process.argv[1]), out = {};
const L = 'Chrome - Page (3 of 3)\n1 tab "History"\n2 button "Delete"\n3 button "Old" disabled';
(async () => {
  const task = async (goal, answers) => { const c = { ran: [], asked: 0 }; const t = new p.Task(goal, { model: { ask: async () => { c.asked++; return { text: answers.shift() || 'defer "no"', why: '' }; }, interrupt() {} }, tools: { py: 'py', elements: 'elements.py', pcctl: 'pcctl.py' }, clock() {}, log() {}, ask() {}, judge: async (x) => { c.judged = x; return { ok: true }; }, list: async () => L, run: async (a, on) => { on({ kill() {} }); c.ran.push(a.slice(1)); return { code: 0, out: 'shown: 1 in Chrome' }; } }); c.r = await t.go(); return c; };
  out.show = await task('show me where the History tab is', ['mark #1 "History" "click here"\nmark #2 "Delete" "then this; it\'s red"\nsay "It is at the top."']);
  out.acts = await task('show me where the Delete button is', ['press #2 "Delete"\ndone "Deleted."', 'key enter']);
  out.wrong = await task('show me where the History tab is', ['mark #2 "History" "here"', 'mark #2 "History" "here"']);
  out.fits = ['show me where the History tab is', 'where is the save button?', 'In the browser, show me how to clear the samples', 'where do I click to zoom in?'].map((x) => p.fits(x) && p.guides(x));
  out.not = ['where is the nearest pharmacy', 'show me how to make pasta', 'show me the budget', 'where is my passport', 'press the History tab', 'where are the attachments in my inbox'].map((x) => p.guides(x) && p.fits(x));
  console.log(JSON.stringify(out));
})();"""


def run(check):
    for d in (os.path.join(ROOT, "app", "features", "abilities", "pc"), os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.dirname(os.path.abspath(__file__))):
        if d not in sys.path:
            sys.path.insert(0, d)
    r = subprocess.run(["node", "-e", JS, os.path.join(ROOT, "app", "core", "mind", "pilot.js")], capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except ValueError:
        check("it runs", False, r.stdout[-300:] + r.stderr[-700:])
        return
    s = o["show"]
    check("places are shown by name, with a few words, and the way is said", s["ran"] == [["show", "'History' = 'click here'; 'Delete' = 'then this it s red'", "--window", "Page", "--app", "Chrome"]] and s["r"]["how"] == "said" and s["r"]["text"] == "It is at the top.", str(s))
    check("the guard is asked about that command too", "show" in s["judged"], str(s.get("judged")))
    check("a press, a key or anything else that acts is never carried out while he shows", o["acts"]["ran"] == [] and o["acts"]["r"]["how"] == "handback", str(o["acts"]))
    check("a number with another thing's name shows nothing", o["wrong"]["ran"] == [], str(o["wrong"]))
    check("what asks to be shown in a window is taken", all(o["fits"]), str(o["fits"]))
    check("...and a question about the world, a page of his or their mail is not", not any(o["not"]), str(o["not"]))
    import screenrisk as R
    check("showing Delete is not pressing it", not R.command_reason("py elements.py show \"'Delete' = 'this one'\" --window X"))

    import elements as E
    import several_steps_in_one_call as S
    started, keep = [], (subprocess.Popen, E.collect)
    w = S.World()
    w.u32 = type("U", (), {"GetSystemMetrics": lambda self, n: 1000, "GetDpiForWindow": lambda self, h: 96})()
    subprocess.Popen = lambda a, **k: started.append(a)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            c1 = E.show(w, 4242, "editor.exe", "'Save' = 'press this'; 'file 20.txt' = 'x'")
            c2 = E.show(w, 4242, "editor.exe", "'Nowhere' = 'x'")
            c3 = E.show(w, 4242, "editor.exe", "Save now")
    finally:
        subprocess.Popen, E.collect = keep
    check("only what is on the screen is shown, and it is said what is not", c1 == 0 and len(started) == 1 and "file 20.txt" in out.getvalue() and c2 == 1 and c3 == 1 and not w.acted, out.getvalue())
    spec = json.load(open(started[0][2], encoding="utf-8"))
    os.remove(started[0][2])
    L = importlib.machinery.SourceFileLoader("marks_", os.path.join(ROOT, "app", "features", "abilities", "pc", "marks.pyw"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("marks_", L))
    L.exec_module(m)
    im, x, y = m.draw({**spec, "screen": [0, 0, 1920, 1080], "marks": [{"rect": [100, 100, 200, 130], "text": "one"}, {"rect": [100, 140, 200, 170], "text": "two"}]})
    check("what lies between the boxes stays clear, so it can be seen and clicked through", im.getpixel((50, 20))[3] == 0 and im.getpixel((50, 1))[3] == 255 and (x, y) == (94, 94), str((im.size, x, y)))
    # 16 Dec 2026, the first tries in real apps: a twin scrolled out of sight is no rival of the one they can see
    import batch as B
    a = {"name": "System", "enabled": True, "offscreen": False}
    b = {"name": "System", "enabled": True, "offscreen": True}
    check("of two with one name, the one on the screen is meant; two on the screen are still two", B.exact([a, b], "System", E) == ("one", a) and B.exact([a, dict(a)], "System", E)[0] == "many" and E.find([a, b], "Sys")[0] == "many" and E.find([a, b], "system") == ("one", a))
