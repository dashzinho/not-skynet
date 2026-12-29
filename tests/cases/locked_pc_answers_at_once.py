"""21 Dec 2026: the PC locked itself during an unattended benchmark, and every screen request spent 7 to 9 seconds trying
to bring a window to the front ("Windows did not let it come to the front"), then handed back saying that the app
could not be brought there. Nothing on the screen can be worked while Windows shows its lock screen: the screen tool
says so at once, and the pilot hands back with that reason, without trying to open the app or look again."""
import json, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")


class Locked:
    """A world whose lock screen is in front: anything more asked of it is a failure of the test."""
    def __init__(self, locked):
        self.is_locked, self.asked = locked, []

    def wake(self):
        return False

    def locked(self):
        return self.is_locked

    def __getattr__(self, name):
        self.asked.append(name)
        raise AttributeError(name)


def run(check):
    sys.path.insert(0, PC)
    import io, contextlib
    import elements as E
    for argv in (["front", "Notepad", "--wait", "6"], ["do", "key escape", "--window", "Untitled"], ["list"]):
        w, out = Locked(True), io.StringIO()
        t = time.time()
        with contextlib.redirect_stdout(out):
            code = E.main(argv, world=w)
        check(f"locked: `{argv[0]}` says so at once and touches nothing", code == 1 and "locked" in out.getvalue().lower() and time.time() - t < 1 and not w.asked, f"{code} {out.getvalue()!r} {w.asked}")
    w, out = Locked(False), io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            E.main(["list"], world=w)
        except Exception:
            pass
    # (the real check: the window in front taken for LockApp's tells locked, its own way and with nothing failing quietly)
    import psutil
    keep = psutil.Process
    psutil.Process = lambda pid: type("P", (), {"name": lambda self: "LockApp.exe"})()
    try:
        r = E.Real()
        def tid(h, ref):                                  # (any PC, also one with nothing in front: pid 42)
            ref._obj.value = 42
            return 1
        r.u32 = type("U", (), {"GetForegroundWindow": staticmethod(lambda: 7), "GetWindowThreadProcessId": staticmethod(tid)})()
        real = r.locked()
    finally:
        psutil.Process = keep
    check("the real world tells the lock screen by LockApp being in front", real is True, str(real))
    check("not locked: it goes on as ever", "locked" not in out.getvalue().lower() and w.asked, out.getvalue()[:200])

    spec_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pilot_turns.py")
    import importlib.util
    spec = importlib.util.spec_from_file_location("pilot_turns_locked", spec_path)
    pt = importlib.util.module_from_spec(spec); spec.loader.exec_module(pt)
    head = pt.JS.split("const out = {}, pick =")[0]
    mine = r"""
(async () => {
  const out = {};
  const LOCK = 'The PC is locked: nothing on the screen can be worked until it is unlocked.';
  const c = world({ answers: ['press #1 "Seven"\ndone "Seven."'], run: (a) => ({ code: 1, out: LOCK }) });
  c.ask('In the Calculator app, press 7'); await c.over();
  out.ran = c.ran.map((x) => x[0]); out.sent = c.sent; out.prompts = c.prompts.length;
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""
    home = __import__("tempfile").mkdtemp(prefix="assistant-locked-")
    env = {**{k: v for k, v in os.environ.items() if k not in pt.MARKS}, "NOTSKYNET_HOME": home}
    r = subprocess.run(["node", "-e", head + mine, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "crashed" not in o, o["crashed"]
    except Exception as e:
        check("the pilot's world runs", False, (str(e) + r.stdout + r.stderr)[-800:])
        return
    check("the pilot hands back at the first answer that the PC is locked: no app opened, no planner asked", o["ran"] == ["front"] and o["prompts"] == 0 and len(o["sent"]) == 1 and "locked" in o["sent"][0], str(o))
