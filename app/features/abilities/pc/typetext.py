"""Writing into their app, at the cursor: dictation ("type this: ...") and text Assistant writes for them there.

    typetext.py type "TEXT"            types it where the cursor is (any language; \n is Enter)
    typetext.py replace N "TEXT"       takes back the last N characters (what was typed before) and types TEXT instead
    typetext.py back N                 N backspaces
    typetext.py key enter|tab|escape   one key
    typetext.py where                  the window and field the cursor is in (nothing typed)

Refused, with the reason on one line and exit code 2: a password field, a private window, Assistant's own screen, a
key held down. What is typed is noted for "undo that" (undo.py).

Stopped, with "stopped: ..." on one line and exit code 3 (hands.py): they took the mouse or the keyboard back since
his last action, they pressed Escape twice, or another window came in front while the text was being typed (it is
looked at before every 24 characters, so nothing goes into a window the typing did not start in)."""
import json, os, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import pointed as T
import typing_keys as K
import undo
import hands as H
import notskynet_paths  # noqa: F401  (it finds the next two)
from screenrisk import newlines as _newlines      # (a written \\n is a new line, but not inside a path)
from msys import typed_args  # (app/core)


def refusal():
    hwnd = K.u32.GetForegroundWindow()
    app, title = T.proc_of(hwnd), T.title_of(hwnd)
    if not hwnd:
        return hwnd, app, title, "no window is in front to type into"
    if T.is_private(app, title):
        return hwnd, app, title, "that is a private window: I do not type there"
    if title == T.STAGE:
        return hwnd, app, title, "my own screen is in front, not one of their apps: they need to click where the text should go"
    if K.password_focused():
        return hwnd, app, title, "the cursor is in a password field: I never type into those"
    if K.held_modifiers():
        return hwnd, app, title, "a Ctrl, Alt or Windows key is held down"
    return hwnd, app, title, ""


def forward(title):
    """How the mind gets their app in front when his own screen is there (25 Dec 2026: he was told no, and not how to
    go on). Not part of the reason itself: dictation says that one aloud."""
    if title != T.STAGE:
        return ""
    on = T.docked()
    return f". elements.py front \"{on[0]['name'] if on else 'NAME OF THE APP'}\" brings it forward, then type"


def nice(app, title):
    name = (app or "the app").replace(".exe", "").replace(".root", "")
    return name[:1].upper() + name[1:]


def main(a, clocks=True):
    # typing at their cursor is the conversation's: a run nobody attends has no business with their screen
    # (clocks=False: called by a batch of steps, which writes the step's times itself: batch.py)
    import os as _os
    began = time.time()
    if _os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        print("Not from a run that nobody attends.")
        return 1
    as_json = "--json" in a[-1:]                     # (only as the last word: a text may hold "--json" itself)
    if as_json:
        a = a[:-1]
    if not a:
        print(__doc__); return 1
    cmd = a[0]
    hwnd, app, title, why = refusal()
    if cmd == "where":
        print(f"{app} - {title}" + (f" (REFUSED: {why})" if why else "")); return 0
    if why:
        print(f"REFUSED: {why}" + ("" if as_json else forward(title))); return 2
    # 15 Dec 2026: he typed on after they had clicked into another window. Is the keyboard still his? (with --json
    # it is the app's dictation: their own words as they speak, each a fresh instruction, so only Escape stops it)
    try:
        H.check(his=as_json)
    except H.Stopped as e:
        print(json.dumps({"typed": 0, "into": nice(app, title), "all": False, "stopped": str(e)}) if as_json else str(e))
        return 0 if as_json else H.CODE
    if cmd == "key" and len(a) > 1 and a[1] in K.VK:
        K.press(a[1]); H.done(); print(f"pressed {a[1]}"); return 0
    if cmd == "back" and len(a) > 1 and a[1].isdigit():
        K.backspace(int(a[1])); undo.shrink_typed(hwnd, int(a[1])); H.done(); print(f"removed {a[1]} characters"); return 0
    if cmd in ("type", "replace"):
        rest = a[1:]
        n_back = 0
        if cmd == "replace":
            if not rest or not rest[0].isdigit():
                print("replace needs the number of characters to take back"); return 1
            n_back, rest = int(rest[0]), rest[1:]
        text = _newlines(" ".join(rest))
        if not text and not n_back:
            return 1
        if n_back:
            K.backspace(n_back); undo.shrink_typed(hwnd, n_back); time.sleep(0.05)
        at = H.cursor()
        n = K.type_text(text, hwnd, stop=lambda: H.during(at, his=as_json))
        whole = len(K.units(text)) and n >= len(text.replace("\r\n", "\n"))
        undo.note("typed", f"the {n} characters I typed into {nice(app, title)}", hwnd=int(hwnd or 0), n=n)
        H.done()
        if clocks and not as_json:
            # (15 Dec 2026: when it began and ended, as numbers: never a character of what was typed)
            try:
                import steplog
                steplog.note("type", "type", began, time.time(), ok=not K.STOPPED)
            except Exception:
                pass
        if as_json:
            print(json.dumps({"typed": n, "into": nice(app, title), "all": bool(whole)}))
            return 0
        if K.STOPPED:
            # (15 Dec 2026: it said "(stopped: the window changed)" and ended with 0, so the mind went on as if all
            # of it were there)
            why = K.STOPPED if K.STOPPED.startswith("stopped:") else f"stopped: {K.STOPPED}."
            print(f"{why} {n} of the characters were typed into {nice(app, title)} before that; the rest was not typed anywhere.")
            return H.CODE
        print(f"typed {n} characters into {nice(app, title)}")
        return 0
    print(__doc__); return 1


if __name__ == "__main__":
    sys.exit(main(typed_args(sys.argv[1:])))
