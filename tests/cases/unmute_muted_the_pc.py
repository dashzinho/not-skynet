"""15 Dec 2026: "unmute" could mute the PC. "Mute" and "unmute" both went to the one mute key, which only switches;
"volume 40" was fifty key taps down and twenty up; opening an app started a PowerShell each time and broke on a name
with an apostrophe; and a word pcctl.py did not know ended in silence or a stack trace. Here, with the sound device,
the keys and the launcher replaced by fakes (nothing on this PC is changed, pressed or opened): mute on and mute off
set the state, the volume is set to the number, the keys are only the way when the device cannot be reached; an app
is handed to Windows directly when it is certain what will open, with PowerShell (the name quoted) for the rest; and
what is not understood is answered with one line."""
import importlib.util, io, json, os, subprocess, sys, tempfile
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "app", "features", "abilities", "pc", "pcctl.py")

JS = r"""const I = require('./app/core/mind/intents.js');
const tool = (r) => (r && r.run ? r.run.map((x) => String(x).split(/[\\/]/).pop()).join(' ') : null);
console.log(JSON.stringify(['unmute', 'mute', 'Unmute the sound.', 'mute the pc', 'unmute it', 'volume 40', 'set the volume to 35 percent'].map((s) => tool(I.localIntent(s)))));"""


class Device:
    def __init__(self, muted=0, level=0.5, broken=False):
        self.muted, self.level, self.broken, self.calls = muted, level, broken, []

    def SetMute(self, v, _):
        if self.broken: raise OSError("no device")
        self.calls.append(("mute", v)); self.muted = v

    def GetMute(self):
        if self.broken: raise OSError("no device")
        return self.muted

    def SetMasterVolumeLevelScalar(self, v, _):
        if self.broken: raise OSError("no device")
        self.calls.append(("level", round(v, 2))); self.level = v


class Keys:
    def keybd_event(self, *a): pass
    def __getattr__(self, n): return lambda *a, **k: 0


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the volume shortcuts ran", False, (r.stderr or r.stdout)[-300:]); o = None
    if o:
        check("\"unmute\" asks for mute off and \"mute\" for mute on: neither for the key that only switches",
              o[:5] == ["pcctl.py volume mute off", "pcctl.py volume mute on", "pcctl.py volume mute off", "pcctl.py volume mute on", "pcctl.py volume mute off"]
              and o[5:] == ["pcctl.py volume set 40", "pcctl.py volume set 35"], str(o))

    spec = importlib.util.spec_from_file_location("pcctl_under_test", TOOL)
    P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
    taps = []
    P.U = Keys()                                              # no key reaches Windows, whatever the code does
    P.tap = lambda *keys, n=1: taps.append((keys, n))
    P.note = lambda *a, **k: None

    def do(*a, dev=None):
        P.endpoint = lambda: dev
        del taps[:]
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = P.main(list(a))
        return code, buf.getvalue().strip(), list(taps)

    on, off = Device(muted=1), Device(muted=0)
    a = [do("volume", "mute", "off", dev=on), do("volume", "mute", "off", dev=off), do("volume", "mute", "on", dev=off), do("volume", "mute", "on", dev=off)]
    check("mute off unmutes and leaves an unmuted PC unmuted; mute on mutes and leaves a muted one muted; no key is pressed",
          [x[:2] for x in a] == [(0, "unmuted"), (0, "unmuted"), (0, "muted"), (0, "muted")] and on.muted == 0 and off.muted == 1 and not any(x[2] for x in a), str(a))
    d = Device(level=0.8)
    v = [do("volume", "set", "37", dev=d), do("volume", "set", "250", dev=d)]
    check("the volume is set to the number itself, not tapped there", v[0][:2] == (0, "volume 37") and d.calls == [("level", 0.37), ("level", 1.0)] and not v[0][2] and not v[1][2], str(v) + str(d.calls))
    m = Device(muted=1)
    check("...and a volume set while muted says it is still muted", do("volume", "set", "30", dev=m)[1] == "volume 30 (still muted)", "")
    b = Device(broken=True)
    k = [do("volume", "mute", "off", dev=b), do("volume", "mute", "on", dev=None), do("volume", "set", "40", dev=b)]
    check("when the sound device cannot be reached the keys are the way: a volume key to bring the sound back, the mute key only after it to mute",
          k[0][0] == 0 and k[0][2] == [(("volup",), 1), (("voldown",), 1)] and k[1][2] == [(("volup",), 1), (("voldown",), 1), (("mute",), 1)]
          and k[2][1] == "volume 40" and k[2][2] == [(("voldown",), 50), (("volup",), 20)], str(k))
    dev = Device()
    dry = [do("volume", "mute", "off", "--dry", dev=dev), do("volume", "mute", "on", "--dry", dev=dev), do("volume", "set", "40", "--dry", dev=dev),
           do("volume", "up", "--dry", dev=dev), do("volume", "down", "--dry", dev=dev), do("volume", "mute", "--dry", dev=dev), do("media", "next", "--dry", dev=dev)]
    check("--dry says what it would do and does nothing: no key, no change (\"volume up --dry\" pressed the keys)",
          [x[1] for x in dry] == ["unmuted", "muted", "volume 40", "volume up", "volume down", "mute toggled", "next"] and not any(x[2] for x in dry) and not dev.calls, str(dry))

    # opening: what is handed to Windows directly, and what still needs PowerShell
    tmp = tempfile.mkdtemp(prefix="assistant-open-")
    link = os.path.join(tmp, "Assassin's Creed.lnk"); open(link, "w").close()
    bindir = os.path.join(tmp, "bin"); os.makedirs(bindir)
    open(os.path.join(bindir, "fakeapp.exe"), "w").close(); open(os.path.join(bindir, "bare"), "w").close()
    was_path, was_cwd = os.environ.get("PATH", ""), os.getcwd()
    try:
        os.environ["PATH"] = bindir + os.pathsep + was_path
        os.makedirs(os.path.join(tmp, "nosuchapp-here"))
        open(os.path.join(tmp, "localonly.exe"), "w").close()
        os.chdir(tmp)
        plans = [P.plan("https://www.youtube.com"), P.plan("ms-settings:"), P.plan(link), P.plan("fakeapp"), P.plan("bare"), P.plan("nosuchapp-here"), P.plan("localonly"), P.plan("o'brien's app")]
    finally:
        os.chdir(was_cwd); os.environ["PATH"] = was_path
    check("a site, an app's own address, a shortcut (apostrophe and all) and a program found on the PATH are handed to Windows directly",
          plans[0] == ("startfile", "https://www.youtube.com") and plans[1] == ("startfile", "ms-settings:") and plans[2] == ("startfile", link)
          and plans[3][0] == "startfile" and os.path.normcase(plans[3][1]) == os.path.normcase(os.path.join(bindir, "fakeapp.exe")), str(plans[:4]))
    check("a name that is not certainly a program (a file without an ending, a folder or a program that only lies in the current folder, an unknown name) is left to PowerShell",
          [p[0] for p in plans[4:]] == ["powershell"] * 4, str(plans[4:]))
    check("...with the name quoted, so an apostrophe stays part of it", "-FilePath 'o''brien''s app'" in plans[7][1] and P.ps_start("it\u2019s") .count("\u2019\u2019") == 1, plans[7][1])
    started, ran = [], []

    class R:
        def __init__(self, code): self.returncode = code

    def refuse(what): started.append(what); raise OSError("Windows cannot find it")
    ok1 = P.launch("https://example.invalid/x", False, start=started.append, run=lambda *a, **k: ran.append(a[0]) or R(0))
    first = (list(started), list(ran))
    ok2 = P.launch("https://example.invalid/y", False, start=refuse, run=lambda *a, **k: ran.append(a[0]) or R(0))
    ok3 = P.launch("https://example.invalid/z", False, start=refuse, run=lambda *a, **k: ran.append(a[0]) or R(1))
    check("opening starts no PowerShell when Windows takes it; when Windows refuses, PowerShell is tried, and a no from both is a no (never \"opened\")",
          ok1 is True and first == (["https://example.invalid/x"], []) and ok2 is True and ok3 is False and len(ran) == 2 and ran[0][0] == "powershell" and "Start-Process" in ran[0][-1], str((ok1, first, ok2, ok3, ran))[:300])
    check("--dry opens nothing", P.launch("https://example.invalid/x", True, start=refuse, run=refuse) is True and len(started) == 3, "")

    # what it does not understand: one line, exit 1 (in a process of its own, with arguments that press nothing in any version)
    env = dict(os.environ, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    bad = []
    for args in (["frobnicate", "now"], ["volume", "sideways", "--dry"], ["volume", "set", "loud", "--dry"], ["volume"], ["window", "upside-down", "--dry"], ["media", "rewind", "--dry"]):
        p = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", timeout=60)
        bad.append((p.returncode, p.stdout.strip(), p.stderr.strip()[-120:]))
    check("a word pcctl.py does not know is answered with one line saying what it takes (exit 1), not silence or a stack trace",
          all(c == 1 and len(out.splitlines()) == 1 and out.startswith("Not done: ") and "volume up|down|set N|mute on|mute off" in out and "Traceback" not in err for c, out, err in bad), str(bad)[:500])
