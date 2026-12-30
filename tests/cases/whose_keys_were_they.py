"""30 Dec 2026: Windows counts the keys a program sends as input, so a WhatsApp note typed while the person was out made them "at
the PC": for five minutes everything was said to an empty room and kept off their phone. His own keys are marked now
(features/presence/ownkeys.py) and left out. Made-up moments; no key is pressed here."""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "presence"))
    import ownkeys as O
    keep = O.FILE, O.last_input, O.cursor, O.time
    clock, last, at = [10000.0], [9000.0], [(5, 5)]           # (they left a thousand seconds ago)

    class Time:
        time = staticmethod(lambda: clock[0])
    idle = lambda: round(O.person_idle(), 1)

    def key(own=True, after=0.5):                             # a key, his or theirs, half a second later
        clock[0] += after; last[0] = clock[0]
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            O.FILE, O.last_input, O.cursor, O.time = os.path.join(tmp, "own-keys.json"), lambda: last[0], lambda: at[0], Time
            check("nothing marked: the last input is theirs", idle() == 1000, str(idle()))
            got = []
            press = O.marked(lambda: (key(), got.append(idle())))
            press(); clock[0] += 5; got.append(idle()); press(); clock[0] += 60; got.append(idle())
            check("his own keys do not make them present: not while he types, nor between two bursts, nor after", got == [1000.5, 1005.5, 1006.0, 1066.0], str(got))
            clock[0] += 3600; press(); check("...and a note every hour does not cut a day out into pieces", idle() > 4600, str(idle()))
            key(after=1); a = idle(); clock[0] += 10
            check("a touch of theirs just after his keys counts at once", a == 0 and idle() == 10, str((a, idle())))
            press(); key(after=2); b = idle(); press()
            check("...and one between two bursts, which the next burst then leaves as theirs", b == 0 and idle() == 0.5, str((b, idle())))
            clock[0] += 900
            O.marked(lambda: (key(), at.__setitem__(0, (90, 5))))()
            check("a mouse that moved while he typed is theirs", idle() == 0, str(idle()))
            clock[0] += 900
            t = O.typing(); t.__enter__(); key(); clock[0] += 30; c = idle(); clock[0] += 40; key(after=0)
            check("a tool stopped in the middle: its keys are still his, and a minute on every input is theirs again", c == 930.5 and idle() == 0, str((c, idle())))
            last[0], clock[0] = 5e5 - 3, 5e5
            check("a mark from before a restart of the PC says nothing about today", idle() == 3, str(idle()))
            O.FILE = os.path.join(tmp, "own-keys.json", "no", "such")
            check("a mark that cannot be written never stops the typing, and what it returns comes back", O.marked(lambda x: x + 1)(1) == 2, "")
            try:
                O.marked(lambda: 1 / 0)(); fell = False
            except ZeroDivisionError:
                fell = True
            check("...nor hides that it failed", fell, "")
    finally:
        O.FILE, O.last_input, O.cursor, O.time = keep
    rd = lambda *p: open(os.path.join(ROOT, "app", "features", *p), encoding="utf-8").read()
    w, act = rd("abilities", "whatsapp", "whatsapp.py"), rd("presence", "activity.py")
    lines = w.splitlines()
    bare = [i + 1 for i, l in enumerate(lines) if "keyboard.send_keys(" in l and "ownkeys.typing()" not in lines[i - 1]]
    check("every key WhatsApp's tool sends is marked, those its kit sends for it too", not bare and w.count("keyboard.send_keys(") == 3 and '("give_focus", "type_text", "click_in_front")' in w, str(bare))
    check("...and the watcher that says how long they have been away asks for theirs only", "secs = person_idle()" in act and "GetLastInputInfo" not in act, "")
