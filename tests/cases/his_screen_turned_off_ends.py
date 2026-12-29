"""23 Dec 2026: turning his screen off in the settings only hid it: its window and its browser stayed in memory beside
the pop-ups that replaced them, until the app was next restarted. Now it is told to quit, is not brought back as if it
had failed, and turning it on starts it. "Give me the screen back" still only hides it, so it is back at once."""
import ast, ctypes, json, os, subprocess, sys, tempfile, types
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402
JS = r"""
const ROOT = process.argv[1], cp = require('child_process'), started = [], timers = [], real = setTimeout;
cp.spawn = (exe, args) => { started.push(String(args[0]).split(/[\\/]/).pop()); return { unref() {} }; };
cp.execFile = () => {};
global.setInterval = (f, ms) => { timers.push([ms, f]); return { unref() {} }; };
let clock = 1e12; Date.now = () => clock;
const roles = new Set(['stage']), sent = [], incidents = [], connect = [], settings = { stage: true, popups: true };
const J = new Proxy({ settings, L: { recentActivity: () => [], isQuiet: () => false }, P: { DESKTOP: 'd', PRESENCE: 'r', REMINDERS: 'r', RUNS: 'r', EVOLVE: 'r', PY: 'py', PYW: 'pyw', data: (...a) => a.join('/') }, bootAt: clock - 1e7, s: {}, ear: {}, clients: new Set(),
  hasRole: (r) => roles.has(r), helpers: null, hasMain: () => false, sendTo: (r, m) => sent.push([r, m.t, m.show]), healer: { resting: () => false, incident: (...a) => incidents.push(a[0]) }, onConnect: (f) => connect.push(f),
  abilities: { tool: () => null }, log() {}, emit() {}, isSpeaking: () => false, captions: () => ({}), cardState: () => null, toolsNow: () => [], isMuted: () => false, harnessDownFor: () => 0 },
  { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/desktop.js')(J);
const stage = () => sent.filter(([r]) => r === 'stage').map(([, t, s]) => (t === 'stagewin' ? `${t} ${s}` : t)).filter((t) => t !== 'state');
const later = (min) => { for (let i = 0; i < min * 6; i++) { clock += 10000; for (const [ms, f] of timers) if (ms === 10000) f(); } };
const out = {};
J.stage.show(false); out.handedBack = stage(); sent.length = 0; started.length = 0;
J.stage.show(true); out.taken = stage(); sent.length = 0; started.length = 0;
settings.stage = false; J.stage.show(false); out.off = stage(); out.popups = started.slice();
roles.delete('stage'); started.length = 0; later(5); out.brought = started.filter((f) => f === 'stage.pyw').length; out.incidents = incidents.filter((i) => i === 'stage').length;
// one that was still starting when it was turned off, or was there before the app: told as it connects
sent.length = 0; for (const f of connect) f({ role: 'stage' }); out.late = stage();
settings.stage = true; J.stage.show(true); out.on = started.filter((f) => f === 'stage.pyw').length;
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the desktop side ran", False, (r.stderr or r.stdout)[-400:]); return
    check("'give me the screen back' hides it and 'take the screen' shows it, as before", o["handedBack"] == ["stagewin false"] and o["taken"] == ["stagewin true"], str(o))
    check("turned off in the settings: it is told to quit, and the pop-ups start", o["off"] == ["stagequit"] and o["popups"] == ["popup.pyw"], str(o))
    check("...and it is not brought back, nor counted as a failure", o["brought"] == 0 and o["incidents"] == 0, str(o))
    check("...one that connects after that is told too", o["late"] == ["stagequit"], str(o))
    check("turned on again: it starts", o["on"] == 1, str(o))
    rd = lambda *p: open(os.path.join(ROOT, "app", "features", "screen", *p), encoding="utf-8").read()
    s, err = page("""out.got = []; window.pywebview = { api: { quit: () => out.got.push('quit'), show: (on) => out.got.push(on) } };
      await app({ t: 'stagewin', show: false }); await app({ t: 'stagewin', show: true }); await app({ t: 'stagequit' });""")
    check("the screen's page hands it to its window", s and s["got"] == [False, True, "quit"], err or str(s))
    check("...which ends its process", "def quit(self):" in rd("stage.pyw") and "bye(0)" in rd("stage.pyw").split("def quit(self):")[1][:400])
    st = rd("stage.pyw").replace("\r\n", "\n")
    check("the window is looked up each time (taken off the taskbar it gets another handle), leaves docked apps on top when it comes forward, and is told to leave the keyboard alone after that",
          "return u32.FindWindowW(None, TITLE)" in st and "self.hwnd" not in st and st.count("docked_over()") == 4 and st.index("Api().keyboard(False)") > st.index('stage.place("--hidden" not in sys.argv'))

    # 26 Dec 2026: started during a full-screen game, when the orb has not been drawn and its window still lies at 0,0
    # (the main monitor), his screen is on the monitor where they put the orb; that one unplugged, on another
    fn = ast.parse(st); fn.body = [n for n in fn.body if getattr(n, "name", "") in ("MONITORINFO", "screen")]
    put = os.path.join(tempfile.mkdtemp(prefix="assistant-side-"), "orb.json")
    with open(put, "w") as f:
        f.write('{"cx": -1787, "cy": 123}')
    class U:                                                       # noqa: E306  (two monitors: 1 the main one, 2 on its left)
        there = 2
        def FindWindowW(self, *a): return 7                        # noqa: E301,E704
        def MonitorFromWindow(self, *a): return 1                  # noqa: E301,E704
        def MonitorFromPoint(self, p, how): return self.there if p.x < 0 else 1      # noqa: E301,E704
        def GetMonitorInfoW(self, m, mi):                          # noqa: E301
            m = getattr(m, "value", m); r = mi._obj.rcMonitor; r.left, r.top, r.right, r.bottom = (-1920, 0, 0, 1080) if m == 2 else (0, 0, 1920, 1080)
        class EnumDisplayMonitors:                                 # noqa: E301
            def __new__(cls, *a): return None                      # noqa: E301,E704  (no other monitor)
    u = U(); at = {"ctypes": ctypes, "wintypes": wintypes, "os": os, "json": json, "u32": u, "P": types.SimpleNamespace(data=lambda *a: put)}
    exec(compile(fn, "stage.pyw", "exec"), at); on = at["screen"](); u.there = None; gone = at["screen"]()
    check("his screen opens on the monitor where they put the orb, though the orb's own window is not there yet; unplugged, on the one there is", on == (-1920, 0, 1920, 1080) and gone == (0, 0, 1920, 1080), str((on, gone)))

    # 25 Dec 2026: the window's own steps, without a window: shown again, the docked apps come over it again; the
    # screens changed, they are placed again; and it takes back what it marked before it ends
    did, at = [], [(0, 0, 100, 100)]
    want = ("Stage", "unmark_all", "bye")
    tree = ast.parse(st)
    tree.body = [n for n in tree.body if getattr(n, "name", "") in want]
    env = {"PAGE": "x", "screen": lambda: at[0], "log": lambda m: None, "docked_over": lambda: did.append("over"), "dock_fit": lambda: did.append("fit"),
           "docking": lambda: types.SimpleNamespace(marks=lambda: {7: 1}, mark=lambda h, on: did.append((h, on))), "threading": __import__("threading"),
           "os": types.SimpleNamespace(_exit=lambda c: did.append(f"exit {c}")), "time": types.SimpleNamespace(sleep=lambda x: None),
           "u32": types.SimpleNamespace(GetForegroundWindow=lambda: 0, FindWindowW=lambda *a: 1)}
    exec(compile(tree, "stage", "exec"), env)
    s = env["Stage"](); s.on_ui = lambda f: True
    steps = []
    for show, box in ((True, at[0]), (False, at[0]), (True, at[0]), (True, (0, 0, 200, 100))):
        at[0] = box; did.clear(); s.place(show); steps.append(list(did))
    check("shown again, the docked apps come over it again; on another place, they are placed again", steps == [["over"], [], ["over"], ["over", "fit"]], str(steps))
    did.clear(); env["bye"](0)
    check("before it ends, no docked window counts as full screen any more", did == [([7], False), "exit 0"], str(did))
