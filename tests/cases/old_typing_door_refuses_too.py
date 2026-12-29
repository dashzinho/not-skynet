"""16 Dec 2026, the clean-up: screen.py type is the old way to type, from before typetext.py. It asked whether the
keyboard is still theirs, but not what typetext.py asks: it typed into a password field, into a private window and
onto Assistant's own screen. The same refusals now stand at this door (typetext.refusal, asked after the hands)."""
import contextlib, io, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    d = os.path.join(ROOT, "app", "features", "abilities", "pc")
    sys.path.insert(0, d)
    try:
        import screen as S, typetext as TT, hands as H

        class Gui:
            FAILSAFE = PAUSE = None
            def __init__(self): self.did = []
            def write(self, *a, **k): self.did.append("write")
            def hotkey(self, *a): self.did.append("hotkey")
        kept = (TT.refusal, H.check, H.done, sys.modules.get("pyautogui"))
        try:
            H.check = H.done = lambda *a, **k: None
            out = {}
            for name, why in (("password", "the cursor is in a password field: I never type into those"), ("private", "that is a private window: I do not type there"), ("ok", "")):
                gui = Gui(); sys.modules["pyautogui"] = gui; TT.refusal = lambda why=why: (1, "app", "title", why)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    code = S.main(["type", "hello"])
                out[name] = (code, gui.did, buf.getvalue().strip())
        finally:
            TT.refusal, H.check, H.done = kept[:3]
            if kept[3] is None: sys.modules.pop("pyautogui", None)
            else: sys.modules["pyautogui"] = kept[3]
        check("a password field: nothing typed, the reason on one line, a code that is not 0", out["password"][0] == 2 and out["password"][1] == [] and out["password"][2].startswith("Not typed: the cursor is in a password field"), str(out["password"]))
        check("a private window: nothing typed", out["private"][0] == 2 and out["private"][1] == [] and "private window" in out["private"][2], str(out["private"]))
        check("anywhere else it types as before", out["ok"][1] == ["write"] and out["ok"][2] == "typed" and not out["ok"][0], str(out["ok"]))
    finally:
        sys.path.remove(d)
