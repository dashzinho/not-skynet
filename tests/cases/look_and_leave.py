"""An app started only to look something up is closed again (app/features/abilities/apps/appkit.py looked, leave.py); a
site that refuses the page reader is read in the person's browser (features/models/claude-code/refused.py); what they
asked for a moment ago is told in a game too (mind/tray.js). Nothing is opened or closed here."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APPS = os.path.join(ROOT, "app", "features", "abilities", "apps")


def run(check):
    sys.path.insert(0, APPS)
    import appkit as K
    import leave
    home = tempfile.mkdtemp(prefix="look-")

    # ---- when a mark is made, touched and taken away
    started = []
    keep = (K.LOGS, K.subprocess.Popen)
    K.LOGS, K.subprocess.Popen = home, lambda a, **k: started.append(a)
    try:
        mark = os.path.join(home, "kites.looked")
        app = K.App("kites", process="kites.exe", launch=[])
        K.looked(app, "list", True)
        ran = os.path.exists(mark)
        app.began = True
        K.looked(app, "status", True); K.looked(app, "open", False)
        wanted = os.path.exists(mark)
        K.looked(app, "list", True)
        made = os.path.exists(mark), len(started)
        os.utime(mark, (time.time() - 30,) * 2)
        K.looked(K.App("kites", process="kites.exe", launch=[]), "shot", False)
        again = time.time() - os.path.getmtime(mark) < 10, len(started)
        K.looked(K.App("kites", process="kites.exe", launch=[]), "play", False)
        done = os.path.exists(mark)
        K.looked(app, "list", True); os.utime(mark, (1, 1)); K.looked(app, "list", True)
        stale = len(started)
    finally:
        K.LOGS, K.subprocess.Popen = keep
    if os.name == "nt":
        check("an app that ran already is not marked for closing, nor one that was opened to be used", not ran and not wanted, str([ran, wanted]))
        check("one that was started for a look is, once; a second look puts it off, and doing something with it takes the mark away", made == (True, 1) and again == (True, 1) and not done, str([made, again, done]))
        check("a mark whose watcher was stopped does not keep the app open for ever", stale == 3, str(stale))
        src = open(os.path.join(APPS, "appkit.py"), encoding="utf-8").read()
        check("it is told before a command begins, not only after it: none is closed under a command at work", src.index("looked(self.app, cmd, c[\"safe\"])         #") < src.index("code, began = 0"), "")

    src = open(os.path.join(ROOT, "app", "features", "abilities", "pc", "pcctl.py"), encoding="utf-8").read()
    check("an app they ask to have opened by name is wanted from then on", '".looked")' in src.split('if k == "open":')[1][:2200], "")

    # ---- the wait
    def wait(windows=(5,), hand=lambda t: "", dock=False, each=None):
        with open(mark, "w") as f:
            f.write("{}")
        os.utime(mark, (1000, 1000))
        t, closed = [1000], []

        def sleep(s):
            t[0] += s
            if each:
                each(t[0])
        came = leave.wait(mark, lambda: list(windows), lambda w: hand(t[0]), lambda w: dock, closed.extend, sleep, lambda: t[0])
        return came, closed, t[0] - 1000, os.path.exists(mark)
    check("left alone it is asked to close, after a while and not at once", wait() == ("closed", [5], leave.AFTER, False), str(wait()))
    check("taken up by the person, or docked on the screen, it stays", wait(hand=lambda t: t > 1010 and "used")[:2] == ("theirs", []) and wait(dock=True)[:2] == ("theirs", []), "")
    check("a second of the mouse in it does not keep it open; bringing it to the front does", wait(hand=lambda t: t == 1005 and "used")[0] == "closed" and wait(hand=lambda t: t == 1005 and "up")[0] == "theirs", "")
    h, seen = leave.Hand(), []
    for h.look in [lambda s=s: s for s in ((5, 1, (0, 0), False), (5, 1, (0, 0), True), (5, 2, (9, 9), False), (5, 3, (9, 9), False), (5, 4, (7, 7), True), (8, 5, (7, 7), True), (5, 5, (7, 7), True))]:
        seen.append(h([5]))
    check("in front since it was started, or the mouse on its way elsewhere, is no use of it; a key, the mouse in it and coming back to it are", seen == ["", "", "", "used", "used", "", "up"], str(seen))
    check("another look puts the closing off", wait(each=lambda t: t == 1030 and os.utime(mark, (1030, 1030)))[2] == 30 + leave.AFTER, "")
    check("a command that uses it meanwhile keeps it open", wait(each=lambda t: t == 1020 and os.remove(mark))[:2] == ("wanted", []), "")
    check("closed by them already: nothing is asked", wait(windows=())[:2] == ("gone", []), "")

    # ---- a site that refuses the reader
    def after(resp, tool="WebFetch"):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "models", "claude-code", "refused.py")], capture_output=True,
                           input=json.dumps({"tool_name": tool, "tool_input": {"url": "https://films.example.org/7"}, "tool_response": resp}).encode())
        return r.stdout.decode("utf-8", "replace")
    says = "The server returned HTTP 403 Forbidden.\n\nThe response body was not retrieved."
    told = [after({"code": 403, "codeText": "Forbidden", "result": says}), after(says), after([{"type": "text", "text": says}])]
    check("a site that refuses the page reader: the way through their own browser is said at once", all("claude-in-chrome" in t and json.loads(t)["hookSpecificOutput"]["hookEventName"] == "PostToolUse" for t in told), str([t[:60] for t in told]))
    quiet = [after({"code": 200, "result": "A page about locks. " * 9 + says}), after("The server returned HTTP 429 Too Many Requests."), after("A page about locks. " * 9 + says), after(says, "Read"), after(None)]
    check("...not for a page that was read, a site that wants fewer requests, or another tool", quiet == [""] * 5, str([q[:60] for q in quiet]))

    # ---- told in a game, when they talk to him over it
    js = r"""const path = require('path'), root = process.argv[1];
const real = Date.now; let ahead = 0; Date.now = () => real() + ahead;
let busy = 'full screen in kites'; const hs = {};
const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')), busyNow: () => busy, isQuiet: () => false }, P: require(path.join(root, 'app/core/engine/settings/paths.js')), settings: {}, s: { earState: 'standby' },
  log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).forEach((f) => f(a)), say: () => true, isSpeaking: () => false, isMuted: () => false,
  lastSayAt: () => 0, lastSpokenEnd: () => '', route: () => {}, helpers: { scan: () => {}, list: () => [] }, present: () => true };
require(path.join(root, 'app/core/mind/tray.js'))(J);
const out = [J.tray.busy()]; J.emit('heard', 'find the kite scores'); ahead = 40e3; out.push(J.tray.busy());
busy = 'on a call in kites'; out.push(J.tray.busy()); busy = 'full screen in kites'; ahead = 200e3; out.push(J.tray.busy());
console.log(JSON.stringify(out)); process.exit(0);"""
    env = dict(os.environ, NOTSKYNET_STATE=home, NOTSKYNET_ROOT=ROOT)
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", env=env)
    got = (r.stdout.strip().splitlines() or [r.stderr[-300:]])[-1]
    check("a game holds back what comes by itself, not what they asked for a moment ago; a call holds back both", got == json.dumps(["occupied", "", "occupied", "occupied"]).replace(", ", ","), got)
