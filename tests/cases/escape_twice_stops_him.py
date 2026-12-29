"""15 Dec 2026: while he clicked through a window the only way to stop him was to say so, and a voice is slow while a
mouse is moving. Now Escape pressed twice within 0.6 s stops him, as a spoken "stop" does: what he is saying, the
turn he is working on, and the tool that is clicking or typing.

A program that watches the keyboard must be shown to do no harm, so this case holds it to its word:
- only Escape counts, and no other key changes anything it holds
- a held Escape is one press; an Escape sent by a program (his own included) is none
- it is no hook and no hot key, so it cannot hold a key back: Escape still reaches the app they are in
- the app acts on it only while he is saying or doing something, and only its own watcher can ask (the key of the run)
- "escapeStop": false turns it off before anything is asked of Windows
The key events here are made up: no key is pressed and nothing is registered with Windows."""
import ctypes, os, re, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ESC, A, ENTER = 0x1B, 0x41, 0x0D


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "presence"))
    try:
        import escstop as E
    except Exception as e:
        check("the app's own watcher knows Escape twice (app/features/presence/escstop.py)", False, repr(e)[:200])
        return

    def fired(events, **k):
        """events: (key, down, seconds, real keyboard?) -> how many stops"""
        tw, n = E.Twice(**k), 0
        for vk, down, t, *real in events:
            n += bool(tw.key(vk, down, t, *(real or [True])))
        return n

    tap = lambda vk, t, real=True: [(vk, True, t, real), (vk, False, t + 0.05, real)]
    check("Escape twice within 0.6 s stops him", fired(tap(ESC, 1.0) + tap(ESC, 1.4)) == 1, "")
    check("...twice with a second between is two single Escapes: nothing", fired(tap(ESC, 1.0) + tap(ESC, 2.0)) == 0, "")
    check("...and one Escape is just Escape", fired(tap(ESC, 1.0)) == 0, "")
    check("three quick ones are one stop, not two", fired(tap(ESC, 1.0) + tap(ESC, 1.2) + tap(ESC, 1.4)) == 1, "")
    check("a held Escape (it repeats while down) is one press, however long", fired([(ESC, True, 1.0 + i * 0.03) for i in range(40)] + [(ESC, False, 2.3)]) == 0, "")
    check("an Escape sent by a program, his own typing tool included, is not theirs", fired(tap(ESC, 1.0, False) + tap(ESC, 1.2, False)) == 0 and fired(tap(ESC, 1.0) + tap(ESC, 1.2, False)) == 0, "")
    tw = E.Twice()
    before = dict(vars(tw))
    for i, vk in enumerate([A, ENTER, 0x10, 0x20, 0x08] * 20):
        tw.key(vk, True, 5.0 + i * 0.01); tw.key(vk, False, 5.0 + i * 0.01)
    check("no other key changes anything it holds: not counted, not timed, not kept", dict(vars(tw)) == before and set(before) == {"within", "last", "down"}, str(vars(tw)))
    check("...and other keys never make a stop, however fast", fired([e for i in range(30) for e in tap(A, 1.0 + i * 0.02)]) == 0, "")

    # ---- the watcher, fed by a made-up keyboard ----
    stops = []
    now = [0.0]

    def keyboard():
        for vk, down, t, real in tap(A, 0.1) + tap(ESC, 1.0) + tap(A, 1.1) + tap(ESC, 1.3) + tap(ESC, 5.0) + tap(ESC, 9.0):
            now[0] = t
            yield vk, down, real
    E.watch(keyboard(), lambda: stops.append(now[0]), clock=lambda: now[0])
    check("the watcher fires once for the double press and not for the single ones after it", stops == [1.3], str(stops))

    def boom():
        raise RuntimeError("the app is not there")
    try:
        E.watch(iter([(ESC, True, True), (ESC, False, True), (ESC, True, True)]), boom, clock=lambda: 1.0)
        ok = True
    except Exception:
        ok = False
    check("...and goes on watching when the stop could not be delivered", ok, "")

    # ---- what a stop does ----
    home = tempfile.mkdtemp(prefix="assistant-esc-")

    class P:
        calls, conf = [], {}

        @staticmethod
        def data(*parts):
            return os.path.join(home, *parts)

        @staticmethod
        def settings():
            return P.conf

        @staticmethod
        def call_app(path, params=None, **k):
            P.calls.append((path, dict(params or {})))
    E.stop(P)
    check("the app is told through its own keyed door, as the talk key is", P.calls == [("/orbcmd", {"c": "stop", "s": "esc"})], str(P.calls))
    check("...with no tool of his at work no mark is left behind (a later click must not find an old stop)", not os.path.exists(P.data("hands.stop")), "")
    open(P.data("hands.json"), "w").write("{}")
    E.stop(P)
    check("...while a tool of his is clicking or typing, it is left the mark it stops at", os.path.exists(P.data("hands.stop")), "")
    P.conf = {"escapeStop": False}
    made = []
    check("\"escapeStop\": false: nothing is started and nothing is asked of Windows", E.start(P, source=lambda: made.append(1) or iter(())) is False and made == [], str(made))
    P.conf = {}; P.calls.clear(); done = threading.Event()

    def source():
        yield from [(ESC, True, True), (ESC, False, True), (ESC, True, True)]
        done.set()
    on = E.start(P, source=source)
    done.wait(3); time.sleep(0.1)
    check("on unless set false: it watches on a thread of its own", on is True and P.calls == [("/orbcmd", {"c": "stop", "s": "esc"})], str(P.calls))

    # ---- held to its word ----
    src = open(os.path.join(ROOT, "app", "features", "presence", "escstop.py"), encoding="utf-8").read()
    code = "\n".join(ln.split("#")[0] for ln in re.sub(r'"""[\s\S]*?"""', "", src).splitlines())      # (without its words and its comments)
    check("it is no keyboard hook and no hot key: nothing that could hold a key back or stand between a key and their app",
          not any(x in code for x in ("SetWindowsHookEx", "RegisterHotKey", "BlockInput", "keybd_event", "SendInput", "GetAsyncKeyState", "GetKeyboardState")), "")
    check("nothing but Escape leaves the reader, the copy is wiped, and no key is written or logged anywhere",
          "raw.keyboard.VKey == VK_ESCAPE" in code and "memset" in code and code.count("yield") == 1 and "yield VK_ESCAPE" in code
          and not any(x in code for x in ("print(", ".log(", "logging", "append(")) and code.count("open(") == 1, "")
    check("the shapes Windows fills are the size Windows says (a wrong one would read the wrong field)",
          ctypes.sizeof(E.RAWINPUTHEADER) == (24 if ctypes.sizeof(ctypes.c_void_p) == 8 else 16) and ctypes.sizeof(E.RAWKEYBOARD) == 16
          and ctypes.sizeof(E.RAWINPUTDEVICE) == (16 if ctypes.sizeof(ctypes.c_void_p) == 8 else 12), f"{ctypes.sizeof(E.RAWINPUTHEADER)} {ctypes.sizeof(E.RAWKEYBOARD)} {ctypes.sizeof(E.RAWINPUTDEVICE)}")
    act = open(os.path.join(ROOT, "app", "features", "presence", "activity.py"), encoding="utf-8").read()
    check("it lives in the app's own watcher, which has the key of the run (no tool has)", "escstop.start(P)" in act and "esc_stop()" in act, "")
    js = open(os.path.join(ROOT, "app", "features", "screen", "desktop.js"), encoding="utf-8").read()
    part = js[js.index("else if (c === 'stop')"):js.index("else if (c === 'mute')")]
    check("the app stops as for a spoken stop, and only while he is saying or doing something (two Escapes with nothing of his going on end no old work)",
          "J.cancelJob()" in part and "J.isSpeaking()" in part and "J.s.thinking" in part and "J.s.turnOpen" in part and "hands.json" in part and "nothing of his to stop" in part, part[:300])
    srv = open(os.path.join(ROOT, "app", "core", "engine", "run", "server.js"), encoding="utf-8").read()
    looks = srv[srv.index("LOOKS"):srv.index("LOOKS") + 400]
    check("...and that door asks for the key of the run", "/orbcmd" not in looks.split(";")[0], looks[:200])
    det = open(os.path.join(ROOT, "docs", "DETAILS.md"), encoding="utf-8").read()
    check("the setting and what the watcher sees are written down", '"escapeStop"' in det and "Escape twice" in det, "")
