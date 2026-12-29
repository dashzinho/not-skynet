"""15 Dec 2026: windows that tell nothing of what is in them are worked from a picture (app/features/abilities/pc/look.py). A click at a
point says nothing of what it presses, so each carries a name, and what is refused or held is shown here on a made-up
window: a name that deletes, a sign ("trash icon"), an OK that nobody can read the question of, what the window does
tell of that point, a password field, a picture that is old, of another window, or no longer true at that point.
Nothing real is looked at, pressed or typed."""
import contextlib, io, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for d in (os.path.join(ROOT, "app", "features", "abilities", "pc"), os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.dirname(os.path.abspath(__file__))):
        if d not in sys.path:
            sys.path.insert(0, d)
    import tempfile
    import batch, elements as E, look
    import screenrisk as R
    import several_steps_in_one_call as S
    from PIL import Image, ImageDraw
    home = tempfile.mkdtemp(prefix="assistant-look-")
    keep = look.FILE, R.grant, R.hint, R._hints, E.save, E.load, E.noted
    look.FILE = os.path.join(home, "look.json")
    hints = []
    R.grant, R.hint, R._hints = (lambda *a, **k: None), (lambda n, d, now=None: hints.append((n, d))), (lambda now=None: [])
    E.save, E.load, E.noted = (lambda *a: None), (lambda: None), (lambda *a: None)

    class W(S.World):
        """A window drawn on a canvas: 800 x 600 at (100, 100); a click turns the square at that point white."""
        def __init__(self, kids=()):
            super().__init__(S.N(50032, "Game", pats=set(), kids=list(kids)), "game.exe", "Game")
            self.im, self.rect, self.did, self.over = Image.new("RGB", (800, 600), "#336"), (100, 100, 900, 700), [], None
            ImageDraw.Draw(self.im).rectangle((200, 200, 300, 240), fill="#c80")
        def picture(self, hwnd):
            return self.im.copy(), self.rect
        def window_at(self, x, y):
            return self.over or self.hwnd
        def point(self, verb, x, y, to=None, by=0):
            self.did.append((verb, x, y, to))
            ImageDraw.Draw(self.im).rectangle((x - 150, y - 150, x - 50, y - 50), fill="white")
            return 0, ""

    def go(w, steps, fresh=True):
        if fresh:
            p = look.take(w, w.hwnd)
            os.remove(p.split(" ")[1])
        out = io.StringIO()
        o, _ = E.options([])
        with contextlib.redirect_stdout(out):
            code = batch.run(E, w, o, steps)
        return code, out.getvalue()

    try:
        w = W(); code, t = go(w, "click 250,220 'Play'")
        check("a click lands where the point of the picture is on the screen", code == 0 and w.did == [("click", 350, 320, None)], str((code, w.did, t)))
        w = W(); w.point = lambda *a, **k: (0, ""); code, t = go(w, "click 250,220 'Play'")
        check("...and it is said when nothing looks different after it", "nothing in the window looks different" in t, t)
        for name in ("Delete", "trash icon", "OK", "paper plane icon", "Empty recycle bin"):
            w = W(); code, t = go(w, f"click 250,220 '{name}'")
            check(f"{name}: not clicked without a spoken yes", code == 2 and not w.did, str((code, w.did)))
            check(f"{name}: ...and the guard holds it as well", bool(R.command_reason(f"python elements.py do \"click 250,220 '{name}'\"")))
        check("what is harmless is not held", not R.command_reason("python elements.py do \"click 250,220 'Play'; drag 1,2>3,4 'volume knob'; scroll down 3\""))
        w = W([S.N(50000, "Send", rect=(300, 300, 400, 340))]); code, t = go(w, "click 250,220 'round button'")
        check("the window tells it is Send, whatever the picture seemed: held, and the guard is told", code == 2 and not w.did and ("round button", "send") in hints, str((code, w.did, hints)))
        w = W([S.N(50004, "Pin", password=True, rect=(300, 300, 400, 340))]); code, t = go(w, "click 250,220 'box'")
        check("a password field at that point is never clicked", code == 2 and not w.did, str((code, w.did)))
        w = W(); go(w, "wait 0.1"); ImageDraw.Draw(w.im).rectangle((200, 200, 300, 240), fill="#eef"); code, t = go(w, "click 250,220 'Play'", fresh=False)
        check("what stood there changed since the picture: not clicked", code == 1 and not w.did and "changed since the picture" in t, t)
        w = W(); go(w, "wait 0.1"); w.rect = (120, 100, 920, 700); code, t = go(w, "click 250,220 'Play'", fresh=False)
        check("the window was moved: not clicked", code == 1 and not w.did, t)
        w = W(); w.over = 77; code, t = go(w, "click 250,220 'Play'")
        check("another window lies over it: not clicked", code == 1 and not w.did and "another window" in t, t)
        w = W(); look.take(w, 999); code, t = go(w, "click 250,220 'Play'", fresh=False)
        check("a picture of another window is no guide", code == 1 and not w.did, t)
        m = json.load(open(look.FILE)); m.update(hwnd=w.hwnd, at=m["at"] - 60); json.dump(m, open(look.FILE, "w")); code, t = go(w, "click 250,220 'Play'", fresh=False)
        check("nor is an old one", code == 1 and not w.did and "too old" in t, t)
        for bad in ("click 250,220", "click 'Play'", "drag 1,2 'x'", "scroll sideways"):
            check(f"refused as it is written: {bad}", bool(R.parse_steps(bad)[1]))
    finally:
        look.FILE, R.grant, R.hint, R._hints, E.save, E.load, E.noted = keep
