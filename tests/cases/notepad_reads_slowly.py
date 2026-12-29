"""15 Dec 2026, the first screen benchmark in real windows: a sentence typed into Windows 11's Notepad came out as
"The quick brown pppppppps ......" and was reported as typed. Notepad reads characters sent as text one at a time, and
sent faster they are all read as the last. It is typed into at the pace it was measured to keep up with; every other
app as before. Nothing is typed here: what would be sent is counted."""
import os, sys, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "abilities", "pc"))
    import typing_keys as K
    import pointed as T
    sent, naps, front = [], [], [7]
    keep = {n: getattr(K, n) for n in ("_send", "time", "u32", "password_focused", "_mine")}
    proc = T.proc_of
    try:
        K._send = lambda b: sent.append(len(b) // 2)
        K.time = types.SimpleNamespace(sleep=naps.append)
        K.u32 = types.SimpleNamespace(GetForegroundWindow=lambda: front[0])
        K.password_focused = lambda: False
        K._mine = lambda: None
        text = "The quick brown fox jumps over the lazy dog."
        T.proc_of = lambda h: "Notepad.exe"
        n = K.type_text(text, 7)
        check("Notepad is given one character at a time, at least 8 ms apart", n == 44 and sent == [1] * 44 and min(naps) >= 0.008, str([n, sent[:4], naps[:2]]))
        sent.clear(); naps.clear()
        T.proc_of = lambda h: "chrome.exe"
        n = K.type_text(text, 7)
        check("any other app is typed into as fast as before", n == 44 and sent == [24, 20] and naps == [0.012, 0.012], str([sent, naps]))
        sent.clear()
        T.proc_of = lambda h: "notepad.exe"
        K._send = lambda b: (sent.append(1), front.__setitem__(0, 8) if len(sent) == 5 else None)
        n = K.type_text(text, 7)
        check("...and a slow text stops at the very character at which another window came up", n == 5 and "changed" in K.STOPPED, str([n, K.STOPPED]))
    finally:
        T.proc_of = proc
        for k, v in keep.items():
            setattr(K, k, v)
