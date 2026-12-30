"""26 Dec 2026, "he can't open whatsapp, it is insanely annoying": WhatsApp ran and showed no window, because Windows Search
had stopped answering and it waits for that. Assistant asked to restart it, did, said it still showed nothing, and then asked
to restart it once more: the question had been kept while they talked. Now the tool says what is wrong; an app of ours that is
only stuck is started again without a question; and a kept question goes when what it asked for is done."""
import json, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))

JS = r"""
const path = require('path'), fs = require('fs'), os = require('os'), root = process.argv[1], dir = fs.mkdtempSync(path.join(os.tmpdir(), 'asks-'));
const hs = {}, over = []; const J = { s: {}, say: () => false, hush() {}, isSpeaking: () => false, sendRequest() {}, brain: { logTurn() {} }, P: { data: (f) => path.join(dir, f || ''), person: () => ({ He: 'They', his: 'their', His: 'Their' }) }, log() {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, d) => { if (e === 'ask:over') over.push(d.at); } };
require(path.join(root, 'app/core/engine/guard/asks.js'))(J);
const put = (at) => { fs.writeFileSync(J.P.data('ask-pending.json'), JSON.stringify({ at, until: Date.now() / 1000 + 900, source: 'guard', what: 'uninstall', text: 'Uninstall Kestrel?', acts: [{ kind: 'uninstall', target: 'Kestrel' }] })); J.pendingAsk.look(); };
put(5); fs.unlinkSync(J.P.data('ask-pending.json')); J.pendingAsk.look();
put(6); J.asking.typed('no, leave it');
fs.rmSync(dir, { recursive: true, force: true }); console.log(JSON.stringify(over)); process.exit();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("the end of a question is told, by a yes and by a no, with which it was", r.stdout.strip() == "[5,6]", r.stdout + r.stderr)
    tray = open(os.path.join(ROOT, "app", "core", "mind", "tray.js"), encoding="utf-8").read().replace("\r\n", "\n")
    m = re.search(r"J\.on\('ask:over', (\(\{ at \}\) => \{\n.*?\n  \})\);", tray, re.S)
    js = "let items = [{ id: 1, name: 'a', ask: 5 }, { id: 2, name: 'b', ask: 6 }, { id: 3, name: 'c' }]; const save = () => {}, J = { log() {} }; const over = " + (m.group(1) if m else "0") + "; over({ at: 5 }); over({ at: undefined }); console.log(items.map((i) => i.id).join())"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("...and the question kept for later goes with it, and nothing else does", r.stdout.strip() == "2,3", r.stdout + r.stderr)

    import appkit as K
    kept = K.pids_of, K.search_stuck, K.time.sleep
    import psutil
    was = psutil.Process
    try:
        K.time.sleep = lambda s: None
        killed, state = [], {"open": False, "starts": 0}
        psutil.Process = lambda pid: type("P", (), {"kill": lambda self: killed.append(pid)})()
        K.pids_of = lambda p: [41, 42]

        def app(**kw):
            a = K.App("pretend", process="pretend-app.exe", launch=[], start_wait=0, **kw)
            def start():
                state["starts"] += 1; state["open"] = bool(killed); return True
            a.start = start
            return a
        find = lambda: state["open"] and "window"
        K.search_stuck = lambda: True
        try:
            app(restart_stuck=True).unstick(find); said = None
        except K.AppError as e:
            said = e
        check("when Windows Search is what it waits for, that is said, with the cure, and the app is left alone",
              said and "Windows Search" in str(said) and "administrator" in said.hint and not killed and not state["starts"], str(said))
        K.search_stuck = lambda: False
        check("an app that did not say so is never ended for having no window", not app().unstick(find) and not killed)
        check("one that did is ended and started again, once, with no question", app(restart_stuck=True).unstick(find) == "window" and killed == [41, 42] and state["starts"] == 1, str((killed, state)))
        killed.clear()
        check("...not when its window is there after all", app(restart_stuck=True).unstick(find) == "window" and not killed)
        K.pids_of = lambda p: []
        check("...and there is nothing to end when it does not run", app(restart_stuck=True).unstick(lambda: None) is None and not killed)
    finally:
        K.pids_of, K.search_stuck, K.time.sleep = kept
        psutil.Process = was
    wa = open(os.path.join(ROOT, "app", "features", "abilities", "whatsapp", "whatsapp.py"), encoding="utf-8").read()
    check("WhatsApp is one of them", "restart_stuck=True" in wa)

    sys.path.insert(0, os.path.join(ROOT, "app", "features", "abilities", "pc"))
    import files as F
    t = time.time()
    try:
        F.in_time(lambda: time.sleep(5), .3); late = False
    except TimeoutError:
        late = time.time() - t < 3
    check("looking for a file does not wait for a Windows Search that never answers", late and F.in_time(lambda: 7) == 7)
