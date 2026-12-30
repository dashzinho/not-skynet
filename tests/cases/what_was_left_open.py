"""16 Dec 2026: five things the review and the harder benchmark had found and that were written down as not fixed.
- a slider was in no list and was set by one click on its track ("about 70"): it has a line, and is given its number
- a click at a point of a picture was judged by the name the planner gave it, and a double-click runs a file
- a picture "of one window" held whatever lay over that window
- a batch stopped from outside had printed nothing of what it had already pressed
- a display gone dark gave black pictures and empty lists, and was not woken
All on made-up windows: nothing real is looked at, pressed, typed or moved."""
import contextlib, io, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for d in (os.path.join(ROOT, "app", "features", "abilities", "pc"), os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.dirname(os.path.abspath(__file__))):
        if d not in sys.path:
            sys.path.insert(0, d)
    import tempfile
    import awake, batch, elements as E, look
    import screenrisk as R
    import several_steps_in_one_call as S
    from PIL import Image, ImageDraw
    home = tempfile.mkdtemp(prefix="assistant-open-")
    keep = look.FILE, R.grant, R.hint, R._hints, E.save, E.load, E.noted, E.Real.values
    look.FILE = os.path.join(home, "look.json")
    hints = []
    R.grant, R.hint, R._hints = (lambda *a, **k: None), (lambda n, d, now=None: hints.append((n, d))), (lambda now=None: [])
    E.save, E.load, E.noted, E.Real.values = (lambda *a: None), (lambda: None), (lambda *a: None), False

    def go(w, steps, fresh=False, opts=()):
        if fresh:
            os.remove(look.take(w, w.hwnd).split("\n")[0].split(" ")[1])
        out = io.StringIO()
        o, _ = E.options(list(opts))
        with contextlib.redirect_stdout(out):
            code = batch.run(E, w, o, steps)
        return code, out.getvalue()

    try:
        # ---- a slider ----
        st, err = R.parse_steps("slide 'Volume' = 70; slide \"Zoom\" = -1.5")
        check("slide is a step: a name, = and a number", not err and [(s["verb"], s["arg"], s["to"]) for s in st] == [("slide", "Volume", 70.0), ("slide", "Zoom", -1.5)], f"{err} {st}")
        for bad in ("slide 'Volume'", "slide 'Volume' = loud", "slide Volume = 70", "slide 'Volume' = 70 'Send'"):
            check(f"refused as it is written: {bad}", bool(R.parse_steps(bad)[1]))
        check("a slide needs no yes, whatever stands beside it", R.risks(R.parse_steps("slide 'Volume' = 70")[0]) == [])

        class Sl(S.World):
            def __init__(self):
                super().__init__(S.N(50032, "Mixer", pats=set(), kids=[S.N(50015, "Volume", pats=set(), value="40 (0 to 100)", rect=(0, 0, 200, 20)), S.N(50000, "Bass"), S.N(50000, "Mute")]), "mixer.exe", "Mixer")
                self.slid = []
            def slide(self, it, to):
                self.slid.append((it["name"], to))
                return (0, f"set slider \"{it['name']}\" to {to:g}") if 0 <= to <= 100 else (1, "outside")
        w = Sl()
        items, _ = E.collect(w.root(w.hwnd), w.children, clock=w.clock)
        vol = next(it for it in items if it["name"] == "Volume")
        check("a slider has a line of its own, with where it is and how far it goes", E.line(1, vol) == '1 slider "Volume" = "40 (0 to 100)"', E.line(1, vol))
        check("...and is never clicked at its middle (which would set it to its middle)", E.plan(vol) == "focus")
        code, t = go(w, "slide 'Volume' = 70")
        check("it is given its number through the app", code == 0 and w.slid == [("Volume", 70.0)] and "1 done: set slider" in t, f"{code} {w.slid} {t[:200]}")
        w = Sl(); code, t = go(w, "slide 'Bass' = 3")
        check("only a slider is slid: a button of that name is not", code == 1 and w.slid == [] and w.acted == [], f"{code} {t[:200]}")
        w = Sl(); code, t = go(w, "slide 'Volume' = 500; press 'Mute'")
        check("a number it does not take fails the step, and nothing after it runs", code == 1 and w.acted == [] and "2 not run" in t, f"{code} {t[:200]}")
        w = Sl(); code, t = go(w, "slide 'Volume' = 70", opts=["--dry"])
        check("--dry moves nothing", code == 0 and w.slid == [] and "would set slider" in t, t[:200])

        # ---- a click at a point: what the window itself tells is there ----
        class W(S.World):
            def __init__(self, kids=(), app="game.exe", there=()):
                super().__init__(S.N(50032, "Game", pats=set(), kids=list(kids)), app, "Game")
                self.im, self.rect, self.did, self.over, self.there, self.lying = Image.new("RGB", (800, 600), "#336"), (100, 100, 900, 700), [], None, list(there), []
                ImageDraw.Draw(self.im).rectangle((200, 200, 300, 240), fill="#c80")
            def picture(self, hwnd):
                return self.im.copy(), self.rect
            def window_at(self, x, y):
                return self.over or self.hwnd
            def at(self, x, y):
                return list(self.there)
            def above(self, hwnd, rect):
                return list(self.lying)
            def point(self, verb, x, y, to=None, by=0):
                self.did.append((verb, x, y, to))
                ImageDraw.Draw(self.im).rectangle((x - 150, y - 150, x - 50, y - 50), fill="white")
                return 0, ""
        w = W(there=[{"name": "Send", "kind": None, "type": 50020, "password": False}]); code, t = go(w, "click 250,220 'round blob'", True)
        check("words the list does not have but the point does: \"Send\" is held, whatever the planner called it", code == 2 and not w.did and ("round blob", "send") in hints, f"{code} {w.did} {hints} {t[:200]}")
        w = W(there=[{"name": "", "kind": None, "type": 50033, "password": False}, {"name": "Delete all", "kind": "button", "type": 50000, "password": False}]); code, t = go(w, "click 250,220 'red cross'", True)
        check("...and so is the button the point stands in", code == 2 and not w.did, f"{code} {w.did}")
        w = W(there=[{"name": "Play", "kind": "button", "type": 50000, "password": False}]); code, t = go(w, "click 250,220 'triangle'", True)
        check("what is harmless there is clicked as before", code == 0 and len(w.did) == 1, f"{code} {t[:200]}")
        w = W(there=[{"name": "", "kind": "edit", "type": 50004, "password": True}]); code, t = go(w, "click 250,220 'box'", True)
        check("a password field the list did not have is still never clicked", code == 2 and not w.did and "password" in t, f"{code} {t[:200]}")
        w = W(there=[{"name": "A long paragraph that happens to hold the word delete somewhere in the middle of its many words", "kind": None, "type": 50020, "password": False}]); code, t = go(w, "click 250,220 'the text'", True)
        check("a paragraph that merely holds such a word is no button", code == 0, f"{code} {t[:200]}")
        hints.clear()
        w = W([S.N(50008, "Items", pats=set(), kids=[S.N(50007, "holiday", pats={"select"}, rect=(300, 300, 400, 340))])], app="explorer.exe"); code, t = go(w, "double 250,220 'holiday'", True)
        check("a double-click on something of a folder opens it with no question", code == 0 and len(w.did) == 1, f"{code} {w.did} {hints} {t[:200]}")
        w = W([S.N(50008, "Items", pats=set(), kids=[S.N(50007, "holiday", pats={"select"}, rect=(300, 300, 400, 340))])], app="explorer.exe"); code, t = go(w, "click 250,220 'holiday'", True)
        check("...one click only chooses it, and is not held", code == 0 and len(w.did) == 1, f"{code} {t[:200]}")
        w = W(there=[{"name": "setup.exe", "kind": None, "type": 50020, "password": False}]); code, t = go(w, "double 250,220 'installer'", True)
        check("a double-click on a thing named as a program is, in any window", code == 2 and not w.did, f"{code} {w.did}")
        w = W(there=[{"name": "Level 3", "kind": "item", "type": 50007, "password": False}]); code, t = go(w, "double 250,220 'level three'", True)
        check("a double-click in a game or a drawing is not held", code == 0 and len(w.did) == 1, f"{code} {t[:200]}")
        check("opens(): a program by its name, or what may be one among what was downloaded", batch.opens("Explorer.EXE", [{"name": "setup", "kind": "item"}], "Downloads") and not batch.opens("Explorer.EXE", [{"name": "tickets.pdf", "kind": "item"}], "Downloads")
              and not batch.opens("Explorer.EXE", [{"name": "x", "kind": "item"}], "Pictures") and batch.opens("a", [{"name": "run me.BAT", "kind": None}]) and not batch.opens("explorer.exe", [{"name": "Start", "kind": "button"}]) and not batch.opens("explorer.exe", []))

        # ---- a picture holds nothing of a window lying over this one ----
        im = look.blank(Image.new("RGB", (800, 600), "white"), (100, 100, 900, 700), [(500, 300, 700, 500)])
        check("where another window lies the picture is grey, and nowhere else", im.getpixel((500, 300)) == look.GREY and im.getpixel((400, 200)) == look.GREY and im.getpixel((599, 399)) == look.GREY and im.getpixel((399, 300)) == (255, 255, 255) and im.getpixel((600, 300)) == (255, 255, 255) and im.getpixel((500, 199)) == (255, 255, 255), str(im.getpixel((500, 300))))
        w = W(); w.lying = [(500, 300, 700, 500)]
        ImageDraw.Draw(w.im).rectangle((400, 200, 600, 400), fill="#f00")          # (what the other window showed)
        line = look.take(w, w.hwnd)
        path = line.split("\n")[0].split(" ")[1]
        got = Image.open(path).convert("RGB").getpixel((500, 300))
        os.remove(path)
        check("the picture that is handed out has it grey", all(abs(a - b) < 12 for a, b in zip(got, look.GREY)), str(got))
        check("...and says so, on a line of its own after the picture's", line.split("\n")[0].startswith("picture: ") and line.split("\n")[0].endswith(" 800x600") and "grey" in line.split("\n")[1], line)
        w = W(); line = look.take(w, w.hwnd); os.remove(line.split(" ")[1])
        check("nothing lies over it: the line is as it was", "\n" not in line, line)
        w = W(); w.lying = [(500, 300, 700, 500)]; code, t = go(w, "click 250,220 'Play'", True)
        check("a click beside the covered part still lands", code == 0 and len(w.did) == 1, f"{code} {t[:200]}")

        # ---- every step is told as it ends ----
        w = S.World()
        heard = {}
        buf = io.StringIO()
        w.after["Save as"] = lambda world: heard.setdefault("then", buf.getvalue())
        o, _ = E.options([])
        with contextlib.redirect_stdout(buf):
            code = batch.run(E, w, o, "press 'Save'; press 'Save as'; press 'Close'")
        check("when the second step runs, the first one's line is out already", "1 done:" in heard.get("then", "") and "2 done" not in heard.get("then", ""), repr(heard.get("then", ""))[:200])
        lines = [l for l in buf.getvalue().split("\n\n")[0].split("\n")]
        check("...and the whole of it reads as before: one line a step, in order, then the list", [l[:6] for l in lines[:2]] == ["1 done", "2 done"] and buf.getvalue().count("1 done:") == 1 and "\n\nEditor - " in buf.getvalue(), buf.getvalue()[:300])

        # ---- the display ----
        check("dark: nobody touched anything for as long as the plan waits", awake.dark(18000, 18000) and awake.dark(20000.5, 600) and not awake.dark(17999, 18000))
        check("...never when the plan never switches it off, or Windows does not say", not awake.dark(99999, 0) and not awake.dark(99999, None) and not awake.dark(None, 600))
        did = []
        woke = awake.ensure(sleep=lambda s: did.append(("sleep", s)), idle=lambda: 700, off=lambda: 600, nudge=lambda: did.append("nudge"), note=lambda: did.append("mine"))
        check("a dark display is woken by one nudge of the mouse, waited for, and noted as his own input", woke and did == ["nudge", ("sleep", awake.SETTLE), "mine"], str(did))
        did = []
        woke = awake.ensure(sleep=lambda s: did.append("sleep"), idle=lambda: 30, off=lambda: 600, nudge=lambda: did.append("nudge"), note=lambda: did.append("mine"))
        check("a display that is on is left alone: no nudge, no wait", not woke and did == [], str(did))
        w = W(); w.im = Image.new("RGB", (800, 600), "black"); w.wake = lambda: None
        keepA = awake.again
        def bright(sleep=None, *a, **k):
            w.im = Image.new("RGB", (800, 600), "#336")
            did.append("again")
        awake.again = bright
        try:
            line = look.take(w, w.hwnd); os.remove(line.split(" ")[1])
            check("a picture that came out black: woken, and taken once more", did == ["again"] and line.startswith("picture: "), f"{did} {line}")
        finally:
            awake.again = keepA
    finally:
        look.FILE, R.grant, R.hint, R._hints, E.save, E.load, E.noted, E.Real.values = keep

    js = r"""const p=require(process.argv[1]);
const t=p.readTable('Mixer - Mixer\n1 slider "Volume" = "40 (0 to 100)"\n2 button "Mute"','set the volume to 70');
const tools={py:'C:/v/python.exe',elements:'C:/j/app/features/abilities/pc/elements.py',pcctl:'C:/x/pcctl.py'};
const a=p.parse('slide #1 "Volume" = 70',t),b=p.parse('press #1 "Volume"',t),c=p.parse('slide #2 "Mute" = 1',t),d=p.parse('slide #1 "Volume" = loud',t);
const cmd=p.compile([a],t,tools);
const pic=p.readTable('Game - Game\npicture: C:/tmp/x.jpg 800x600\nThe grey in it is where another window lies over this one: nothing of that window is shown.','x'),plain=p.readTable('Game - Game\npicture: C:/tmp/x.jpg 800x600','x');
(async()=>{
  const io={model:{interrupt(){}},tools,judge:async()=>({ok:true}),run:async()=>({code:-1,out:"1 done: pressed button \"Mute\" in Mixer\n"}),clock(){},log(){},ask(){}};
  const k=new p.Task('press Mute and then Solo',io);
  const r=await k.act([{verb:'press',name:'Mute',kind:'button'},{verb:'press',name:'Solo',kind:'button'}],t);
  const form='Form - Form\n1 check "Newsletter" checked\n2 button "Save"';
  const once=async(goal,text)=>{const k2=new p.Task(goal,{...io,model:{interrupt(){},ask:async()=>({text})},list:async()=>form});const r2=await k2.go();return {how:r2.how,text:r2.text||'',why:r2.why||''};};
  const so=await once('tick the Newsletter box','done "It is already ticked."'),claim=await once('press the Save button','done "Saved."');
  console.log(JSON.stringify({so,claim,a,b:b.rejected||'',c:c.rejected||'',d:d.rejected||'',cmd:cmd&&cmd.command,kind:t.rows.get(1).kind,value:t.rows.get(1).value,grey:pic.pic.grey,plain:plain.pic.grey,size:[pic.pic.w,pic.pic.h],
    killed:{ok:r.ok,how:k.over&&k.over.how,why:k.over&&k.over.why,did:k.did}}));
})();"""
    out = None
    try:
        out = subprocess.run(["node", "-e", js, os.path.join(ROOT, "app", "core", "mind", "pilot.js")], capture_output=True, text=True, timeout=30)
        o = json.loads(out.stdout)
        check("the planner reads a slider's line", o["kind"] == "slider" and o["value"] == "40 (0 to 100)", out.stdout[:300])
        check("...sets it with slide, written into the step by its name", o["a"].get("verb") == "slide" and o["a"].get("to") == 70 and "slide 'Volume' = 70" in (o["cmd"] or ""), str(o["cmd"])[-200:])
        check("...and never presses one, nor slides a button, nor to a word", "slider" in o["b"] and "not a slider" in o["c"] and bool(o["d"]), out.stdout[:400])
        check("the planner is told when a picture has grey in it, and the picture is still read", o["grey"] is True and o["plain"] is False and o["size"] == [800, 600], out.stdout[:400])
        check("a tool stopped from outside: what it had reported is kept, and the task goes back to the conversation", o["killed"]["ok"] is False and o["killed"]["how"] == "handback" and len(o["killed"]["did"]) == 1 and "Mute" in o["killed"]["did"][0] and "stopped" in o["killed"]["why"], json.dumps(o["killed"]))
        check("\"done: it is already so\", with nothing pressed, is an answer and not a hand-back", o["so"]["how"] == "said" and "already" in o["so"]["text"], json.dumps(o["so"]))
        check("...while a done that claims a press nobody made is still not passed on", o["claim"]["how"] == "handback", json.dumps(o["claim"]))
    except Exception as e:
        check("the planner's side of what was left open", False, repr(e) + (out.stderr[-400:] if out is not None else ""))
