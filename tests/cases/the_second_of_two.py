"""16 Dec 2026: a page with two "Save" buttons, one for each part of it. "Press the Save button of the Billing section"
was handed back to the conversation every time (ten seconds instead of three), because a name that two things have
names neither. The planner chooses by the list's number as ever; the step now carries which of the same-named things
that is (press @2 'Save'), and the tool counts them the same way. The name is judged as before. Nothing real is pressed."""
import contextlib, io, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for d in (os.path.join(ROOT, "app", "features", "abilities", "pc"), os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.dirname(os.path.abspath(__file__))):
        if d not in sys.path:
            sys.path.insert(0, d)
    import batch, elements as E
    import screenrisk as R
    import several_steps_in_one_call as S
    st, err = R.parse_steps("press @2 'Save'; focus @3 \"Name\"; press 'Save'")
    check("a step says which of the same-named things", not err and [(s["verb"], s["arg"], s.get("nth")) for s in st] == [("press", "Save", 2), ("focus", "Name", 3), ("press", "Save", None)], f"{err} {st}")
    check("...and only so written: a figure from 1 to 9 before a quoted name", R.parse_steps("press @0 'Save'")[0][0].get("nth") is None and R.parse_steps("press @2 Save")[0][0].get("nth") is None)
    keepH = R._hints
    R._hints = lambda now=None: []
    try:
        check("its name is judged as any name", [x[:2] for x in R.risks(R.parse_steps("press @2 'Send'")[0])] == [(0, "press")] and R.risks(R.parse_steps("press @2 'Save'")[0]) == [])
    finally:
        R._hints = keepH
    keep = E.save, E.load, E.noted, R.grant, R.hint, R._hints
    E.save, E.load, E.noted, R.grant, R.hint, R._hints = (lambda *a: None), (lambda: None), (lambda *a: None), (lambda *a, **k: None), (lambda *a, **k: None), (lambda now=None: [])

    def world(third_off=False):
        return S.World(S.N(50032, "Form", pats=set(), kids=[S.N(50000, "Save"), S.N(50000, "Import"), S.N(50000, "Save", pats={"toggle"}, toggle=0), S.N(50000, "Save", pats={"expand"}, expand=0, offscreen=third_off)]), "form.exe", "Form")

    def go(w, steps):
        out = io.StringIO()
        o, _ = E.options([])
        with contextlib.redirect_stdout(out):
            code = batch.run(E, w, o, steps)
        return code, out.getvalue()
    try:
        w = world(); code, t = go(w, "press @2 'Save'")
        check("the second of them is pressed, and only it", code == 0 and [a[0] for a in w.acted] == ["toggle"], f"{code} {w.acted} {t[:200]}")
        w = world(True); code, t = go(w, "press @2 'Save'")
        check("...counted among those that can be seen", code == 0 and [a[0] for a in w.acted] == ["toggle"], f"{code} {w.acted} {t[:200]}")
        w = world(True); code, t = go(w, "press @3 'Save'")
        check("a place that is not there presses nothing", code != 0 and w.acted == [], f"{code} {w.acted}")
        w = world(); code, t = go(w, "press 'Save'")
        check("and without a place, a name that several have still presses nothing", code != 0 and w.acted == [] and "things are named" in t, f"{code} {t[:200]}")
    finally:
        E.save, E.load, E.noted, R.grant, R.hint, R._hints = keep
    js = r"""const p=require(process.argv[1]);
const t=p.readTable('Form - Form\n1 edit "Name" = ""\n2 button "Save"\n3 button "Import"\n4 button "Save"\n5 link "Help"\n6 button "Help"\n7 button "Save" off-screen');
const tools={py:'C:/v/python.exe',elements:'C:/j/app/features/abilities/pc/elements.py',pcctl:'C:/x/pcctl.py'};
const a=p.parse('press #4 "Save"',t),b=p.parse('press #2 "Save"',t),c=p.parse('press #5 "Help"',t),d=p.parse('press #7 "Save"',t),e=p.parse('press #3 "Import"',t);
const cmd=p.compile([a],t,tools);console.log(JSON.stringify({a:a.nth,b:b.nth,c:!!c.rejected,d:!!d.rejected,e:e.nth===undefined&&e.name,cmd:cmd&&cmd.command}));"""
    try:
        out = subprocess.run(["node", "-e", js, os.path.join(ROOT, "app", "core", "mind", "pilot.js")], capture_output=True, text=True, timeout=30)
        o = json.loads(out.stdout)
        check("the planner's number becomes the place among its namesakes", o["a"] == 2 and o["b"] == 1 and o["e"] == "Import", out.stdout)
        check("...and is written into the step", "press @2 'Save'" in (o["cmd"] or "") or 'press @2 "Save"' in (o["cmd"] or ""), str(o["cmd"])[-200:])
        check("a link and a button of one name, or one out of sight, are handed back as before", o["c"] and o["d"], out.stdout)
    except Exception as e:
        check("the planner's number becomes the place among its namesakes", False, repr(e) + (out.stderr[-300:] if 'out' in dir() else ''))
