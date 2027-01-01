"""A window of his screen that runs but no longer reaches the app is replaced by the repair: before, the new one saw it there
and ended, every time. Stand-ins only: no window opens."""
import os, subprocess, sys, tempfile, time

import psutil

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCREEN = os.path.join(ROOT, "app", "features", "screen")

JS = r"""const cp = require('child_process'), made = []; let beat = null, now = 1e9, up = false, on = null;
cp.spawn = (exe, args) => { made.push(args.slice(1)); return { on() {}, unref() {}, stdout: { on() {} } }; };
Date.now = () => now; global.setInterval = (f, ms) => { if (ms === 10000) beat = beat || f; return { unref() {} }; }; global.setTimeout = () => ({ unref() {} });
const P = require('./app/core/engine/settings/paths');
const J = new Proxy({ P, settings: { popups: false }, s: {}, bootAt: now, L: require('./app/core/engine/run/local.js'), hasRole: () => up, healer: { resting: () => false, incident() {} }, onConnect: (f) => { on = f; } }, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require('./app/features/screen/desktop.js')(J);
const at = (s) => { now = 1e9 + s * 1000; made.length = 0; beat(); return JSON.stringify(made); }, o = {};
J.startStage(); o.start = JSON.stringify(made);
o.early = at(50); o.lost = at(100); o.soon = at(130); o.again = at(165);
up = true; at(170); up = false; o.gone = at(200); o.later = at(235);
console.log(JSON.stringify(o)); process.exit(0);"""


def run(check):
    import json
    with tempfile.TemporaryDirectory(prefix="assistant-stuck-") as home:
        r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env={k: v for k, v in {**os.environ, "NOTSKYNET_HOME": home}.items() if k != "NOTSKYNET_HUD_NO_ORB"}, stdin=subprocess.DEVNULL)
        o = json.loads(r.stdout or "{}")
        check("the first start leaves one that is there alone", o.get("start") == "[[]]" and o["early"] == "[]", r.stderr[-300:] + str(o))
        check("not heard from for a minute: the next one takes its place, each time", o.get("lost") == '[["--instead"]]' and o["soon"] == "[]" and o["again"] == '[["--instead"]]', str(o))
        check("a short gap ends nothing", o.get("gone") == "[]" and o["later"] == '[["--instead"]]', str(o))

        mark, other = os.path.join(home, "stage.pyw"), os.path.join(home, "two", "stage.pyw")
        os.mkdir(os.path.dirname(other))
        for f in (mark, other):
            with open(f, "w") as w:
                w.write("import subprocess, sys, time\nif 'app' in sys.argv: subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\ntime.sleep(60)\n")
        with open(os.path.join(home, "stage_new.py"), "w") as w:
            w.write(f"import sys; sys.path.insert(0, {SCREEN!r}); import stuck; print(stuck.end_others({mark!r}) > 0)")
        old, far = subprocess.Popen([sys.executable, mark, "app"]), subprocess.Popen([sys.executable, other])
        theirs = []
        try:
            late = time.monotonic() + 15
            while not theirs and time.monotonic() < late:
                time.sleep(0.2)
                theirs = [p for p in psutil.Process(old.pid).children(recursive=True) if "-c" in p.cmdline()]
            r = subprocess.run([sys.executable, os.path.join(home, "stage_new.py")], capture_output=True, text=True, stdin=subprocess.DEVNULL)
            check("the stuck one is ended", r.stdout.strip() == "True" and old.wait(10) is not None, r.stdout + r.stderr[-300:])
            check("a program it opened stays", bool(theirs) and all(p.is_running() for p in theirs), str(theirs))
            check("and so does the window of another install", far.poll() is None)
        finally:
            for p in [*theirs, *psutil.Process(far.pid).children(recursive=True), far, old]:
                try:
                    p.kill()
                except (psutil.Error, OSError):
                    pass
            far.wait(5), old.wait(5)
