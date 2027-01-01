"""Instant PC control without Claude: volume, media keys, window layout, open apps.
Usage: pcctl.py apps (what `open` knows, as JSON) | volume up|down|set N|mute on|mute off | appvolume APP up|down|mute|unmute|set N|get | media playpause|next|prev | window left|right|max|min|restore|desktop | open NAME [--dry]
Prints one short line of what it did; exit 1, with one line saying what it takes, if it did not know what to do.
--dry does nothing and prints what it would have done."""
import ctypes, os, re, subprocess, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
HOME = os.path.expanduser("~")

U = ctypes.windll.user32
VK = {"volup": 0xAF, "voldown": 0xAE, "mute": 0xAD, "playpause": 0xB3, "next": 0xB0, "prev": 0xB1,
      "win": 0x5B, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "d": 0x44}

def note(kind, what, **data):
    """What was done, for "undo that" (undo.py). Never in the way of the action itself."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import undo
        undo.note(kind, what, **data)
    except Exception:
        pass


def front_window():
    """The window in front, with where it is now (to put it back)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import dock
        U.GetForegroundWindow.restype = ctypes.c_void_p
        h = U.GetForegroundWindow()
        if not h:
            return None
        pl = dock.placement(ctypes.c_void_p(h))
        return {"hwnd": int(h), "rc": pl["rc"], "show": pl["show"], "flags": pl["flags"]}
    except Exception:
        return None


def docked_front():
    """The name of the docked app that window keys would move out of its place: the one in front, or the topmost one
    when Assistant's own screen is in front. '' when it is neither."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import pointed
        on = pointed.docked()
        h = pointed.u32.GetForegroundWindow() if on else None
        if h and pointed.title_of(h) == pointed.STAGE:
            return on[0]["name"]
        return next((d["name"] for d in on if h and int(d["hwnd"]) == int(h)), "")
    except Exception:
        return ""


def tap(*keys, n=1):
    for _ in range(n):
        codes = [VK[k] for k in keys]
        for c in codes: U.keybd_event(c, 0, 0, 0)
        for c in reversed(codes): U.keybd_event(c, 0, 2, 0)
        time.sleep(0.01)
    try:        # (15 Dec 2026: his own volume or window key, pressed between two clicks, is not them taking the keyboard back)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import hands
        hands.mine()
    except Exception:
        pass

START = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")
# spoken name -> what to launch (URL, executable or Start Menu shortcut search)
APPS = {
    "spotify": "spotify:", "chrome": "chrome", "edge": "msedge", "notepad": "notepad", "calculator": "calc",
    "explorer": "explorer", "files": "explorer", "file explorer": "explorer", "settings": "ms-settings:",
    "task manager": "taskmgr", "terminal": "wt", "paint": "mspaint", "discord": "Discord", "whatsapp": "WhatsApp",
    "youtube": "https://www.youtube.com", "gmail": "https://mail.google.com", "calendar": "https://calendar.google.com",
    # folders (opened in Explorer)
    "downloads": os.path.join(os.path.expanduser("~"), "Downloads"), "documents": os.path.join(os.path.expanduser("~"), "Documents"),
    "desktop": os.path.join(os.path.expanduser("~"), "Desktop"), "pictures": os.path.join(os.path.expanduser("~"), "Pictures"),
    "music": os.path.join(os.path.expanduser("~"), "Music"), "videos": os.path.join(os.path.expanduser("~"), "Videos"),
    "projects": P.projects(), "code projects": P.projects(), "assistant": P.ROOT,
    # more simple apps
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "outlook": "outlook", "snipping tool": "snippingtool",
    "camera": "microsoft.windows.camera:", "clock": "ms-clock:", "maps": "bingmaps:", "store": "ms-windows-store:", "control panel": "control",
    "cmd": "cmd", "command prompt": "cmd", "powershell": "powershell", "vs code": "code", "vscode": "code", "code": "code",
    "github": "https://github.com", "chatgpt": "https://chatgpt.com", "netflix": "https://www.netflix.com",
}
# his own apps, sites and projects: "sites" in config/personal.json ({"spoken name": "url, program or path"})
APPS.update({str(k).lower(): os.path.expandvars(os.path.expanduser(str(v))) for k, v in (P.personal().get("sites") or {}).items()})

def find_shortcut(name):
    """The Start Menu shortcut for a name: the one called exactly that, else one that starts with it, else one that
    contains it ("stremio" is Stremio, not "Stremio Service"; "ea" is EA, not Voice Access)."""
    n, best = name.lower().strip(), (9, None)
    common = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs")
    for base in (START, common):
        for root, _, files in os.walk(base):
            for f in files:
                low = f.lower()
                if not low.endswith(".lnk") or n not in low:
                    continue
                stem = low[:-4]
                rank = 0 if stem == n else 1 if stem.startswith(n + " ") or stem.startswith(n) else 2
                if "uninstall" in stem and "uninstall" not in n:
                    rank += 3                                     # never an uninstaller by accident
                if rank < best[0]:
                    best = (rank, os.path.join(root, f))
    return best[1]

def endpoint():
    """The PC's main sound output (its mute and its level), through pycaw; None when that cannot be had."""
    try:
        from pycaw.pycaw import AudioUtilities
        d = AudioUtilities.GetSpeakers()
        ev = getattr(d, "EndpointVolume", None)              # (older pycaw hands out the device itself)
        if ev is None:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import IAudioEndpointVolume
            ev = cast(d.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))
        return ev
    except Exception:
        return None


def set_mute(on, dry):
    """Mute on or mute off, said as that and done as that (15 Dec 2026: "unmute" pressed the mute key, which only
    switches: said with the sound on, it muted the PC). The state is set, not switched; only when Windows' sound
    cannot be reached that way are the keys used, in an order that ends the same whatever it was before: a volume
    key brings the sound back, and the mute key after it mutes."""
    word = "muted" if on else "unmuted"
    if dry: return word
    try:
        endpoint().SetMute(1 if on else 0, None)
        return word
    except Exception:
        tap("volup"); tap("voldown")
        if on: tap("mute")
        return word + " (with the keys)"


def set_volume(n, dry):
    """The PC's volume at exactly n percent (it was fifty key taps down and n/2 up: slow, audible, even numbers only).
    The keys are still the way when the level cannot be set directly."""
    if dry: return f"volume {n}"
    try:
        ev = endpoint()
        ev.SetMasterVolumeLevelScalar(n / 100, None)
        return f"volume {n}" + (" (still muted)" if n and ev.GetMute() else "")
    except Exception:
        tap("voldown", n=50); tap("volup", n=n // 2)
        return f"volume {n - n % 2}"


APP_PATHS = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
RUNS = (".exe", ".com", ".bat", ".cmd")


def resolve(target):
    """The full path of what a bare name ("notepad", "code", "winword") starts, or None when that is not certain.
    Found the way PowerShell's Start-Process finds it: a program on the PATH, then the names Windows registers
    (App Paths). Never something in the current folder that merely has that name."""
    import shutil
    hit = shutil.which(target, path=os.environ.get("PATH", ""))
    if hit and hit.lower().endswith(RUNS):
        here, at = os.path.normcase(os.path.abspath(os.getcwd())), os.path.normcase(os.path.dirname(os.path.abspath(hit)))
        on_path = [os.path.normcase(os.path.abspath(d)) for d in os.environ.get("PATH", "").split(os.pathsep) if d.strip() and d.strip() != "."]
        if at != here or here in on_path:
            return os.path.abspath(hit)
    try:
        import winreg
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(root, APP_PATHS + "\\" + (target if target.lower().endswith(".exe") else target + ".exe")) as k:
                    exe = os.path.expandvars(str(winreg.QueryValueEx(k, None)[0])).strip().strip('"')
                if exe and os.path.isfile(exe):
                    return exe
            except OSError:
                continue
    except ImportError:
        pass
    return None


def ps_start(target):
    """The PowerShell line that starts it. The name is quoted so that an apostrophe in it stays part of the name
    (15 Dec 2026: "Assassin's Creed" ended the quotes, and the rest of its name was run as a command)."""
    quoted = re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", str(target))
    return f"try {{ Start-Process -FilePath '{quoted}' -ErrorAction Stop }} catch {{ exit 1 }}"


def plan(target):
    """How it will be started: ("startfile", what) when Windows can be handed exactly what to open (a link, a path, a
    file, or a name whose program was found), else ("powershell", the line), which looks the name up itself."""
    t = str(target)
    if re.match(r"^[a-z][a-z0-9+.-]+:", t, re.I) or os.path.isabs(t):          # a site or an app's own address; a full path
        return ("startfile", t)
    full = resolve(t) if not re.search(r"[\\/]", t) else None
    return ("startfile", full) if full else ("powershell", ps_start(t))


def launch(target, dry, start=None, run=None):
    if dry: return True
    if target == "chrome":                    # always his main profile, where the Claude extension is (chrome.py next to this file)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import chrome
        chrome.open_chrome()
        return True
    if target.lower().endswith(".bat"):
        subprocess.Popen(["cmd", "/c", "start", "", "/min", target], cwd=os.path.dirname(target), creationflags=0x08000000)
    else:
        # (its answer is waited for: "opened" was said for an app that could not be started. 1 Dec 2026: Notepad, removed
        # from this PC, "opened" every time)
        # Handed to Windows directly when it is certain what will open (15 Dec 2026: every app started a PowerShell
        # first, a second or more each time); it says so itself when it cannot. PowerShell stays for a name only it
        # can find, and for whatever Windows refused.
        how, what = plan(target)
        if how == "startfile":
            try:
                (start or os.startfile)(what)
                return True
            except OSError:
                pass
        try:
            r = (run or subprocess.run)(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_start(target)],
                                        creationflags=0x08000000, timeout=12, capture_output=True)
            return r.returncode == 0
        except subprocess.TimeoutExpired:
            return True                     # still starting: taken as started
    return True

def known():
    """Every name `open` would find: the built-in and personal names, and the Start Menu's shortcuts (lower case)."""
    links = []
    for base in (START, r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs"):
        for _root, _, files in os.walk(base):
            links += [f[:-4].lower() for f in files if f.lower().endswith(".lnk")]
    return {"names": sorted(APPS), "links": sorted(set(links))}


TAKES = ("volume up|down|set N|mute on|mute off  |  appvolume APP up|down|mute|unmute|set N|get  |  media playpause|next|prev  |  "
         "window left|right|max|min|restore|desktop  |  open NAME  |  search WORDS  |  apps   (--dry: only say what it would do)")


def number(text):
    """0..100 from "40", "40%" or "40 percent"; None for anything else."""
    m = re.fullmatch(r"(\d{1,3})\s*(?:%|percent)?", str(text).strip())
    return max(0, min(100, int(m[1]))) if m else None


def main(a):
    # (15 Dec 2026: an unknown word ended with exit 1 and nothing said, and "volume set loud" with a stack trace: the
    # mind read both as nothing at all. Now one line says what was not understood and what is taken)
    code = act(a)
    if code == 2:
        print(f"Not done: pcctl.py does not know \"{' '.join(x for x in a if x != '--dry')[:80]}\". It takes: {TAKES}")
        return 1
    return code


def act(a):
    dry = "--dry" in a
    a = [x for x in a if x != "--dry"]
    if a[:1] == ["apps"]:                       # for the local layer: it opens by itself only what is really there
        import json
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(json.dumps(known(), ensure_ascii=False)); return 0
    if len(a) < 2: return 2
    k, arg = a[0], " ".join(a[1:]).lower().strip()
    if k == "volume":
        # (dry: nothing is pressed. "volume up --dry" and "volume mute --dry" pressed the keys all the same)
        if arg == "up":
            if not dry: tap("volup", n=5)
            print("volume up"); return 0
        if arg == "down":
            if not dry: tap("voldown", n=5)
            print("volume down"); return 0
        if arg in ("mute on", "mute off", "unmute"): print(set_mute(arg == "mute on", dry)); return 0
        if arg in ("mute", "mute toggle"):                       # the key itself: it switches, whichever way it was
            if not dry: tap("mute")
            print("mute toggled"); return 0
        if arg.startswith("set ") or number(arg) is not None:
            n = number(arg[4:] if arg.startswith("set ") else arg)
            if n is None: return 2
            print(set_volume(n, dry)); return 0
        return 2
    if k == "appvolume":
        # One app's own volume (Spotify, a browser, a game), leaving everything else as it is.
        # appvolume <app> up|down|mute|unmute|set N|get     (app = part of its process name, e.g. spotify, chrome)
        parts = arg.split()
        if len(parts) < 2: return 2
        app, act = parts[0], parts[1]
        try:
            from pycaw.pycaw import AudioUtilities
        except ImportError:
            print("per-app volume needs pycaw (venv pip install pycaw)"); return 1
        try:
            hits = [s for s in AudioUtilities.GetAllSessions() if s.Process and app in s.Process.name().lower()]
        except Exception:       # (a PC with no sound output at all: found on a clean test machine, 2 Dec 2026)
            print("this PC has no sound output right now, so no app is playing anything"); return 1
        if not hits: print(f"{app} is not playing any sound right now"); return 1
        out = None
        for s in hits:
            v = s.SimpleAudioVolume
            cur = v.GetMasterVolume()
            if act in ("up", "down", "set") and not dry and out is None:
                note("appvolume", f"changing {app}'s volume", app=app, was=round(cur * 100))
            if act == "up": new = min(1.0, cur + 0.15)
            elif act == "down": new = max(0.0, cur - 0.15)
            elif act == "set" and len(parts) > 2 and number(parts[2]) is not None: new = number(parts[2]) / 100
            elif act in ("mute", "unmute"):
                if not dry: v.SetMute(1 if act == "mute" else 0, None)
                out = f"{app} {act}d"; continue
            elif act == "get": out = f"{app} at {round(cur * 100)}%"; continue
            else: return 2
            if not dry: v.SetMasterVolume(new, None)
            out = f"{app} volume {round(new * 100)}%"
        print(out); return 0
    if k == "media" and arg in ("playpause", "next", "prev"):
        if not dry:
            tap(arg)
            if arg != "playpause":
                back = "prev" if arg == "next" else "next"
                note("keys", "skipping the track", args=["media", back], say="Back to the track before." if arg == "next" else "Forward again.")
        print(arg); return 0
    if k == "window":
        m = {"left": ("win", "left"), "right": ("win", "right"), "max": ("win", "up"), "min": ("win", "down"),
             "restore": ("win", "down"), "desktop": ("win", "d")}
        if arg in m:
            # 25 Dec 2026: "maximise this" pulled a docked app out of its place, and with his own screen in front the
            # keys went to that. Exit 1: the mind answers, and knows what is docked.
            name = docked_front() if arg in ("max", "left", "right") else ""
            if name:
                print(f"{name} is docked on my screen and keeps its place there: undock it first (dock.py off \"{name}\")."); return 1
            if not dry:
                w = front_window() if arg != "desktop" else None
                if w: note("windows", "moving that window", windows=[w])
                tap(*m[arg]);
                if arg == "min": time.sleep(0.15); tap("win", "down")
            print("window " + arg); return 0
    if k == "search":
        import urllib.parse
        launch("https://www.google.com/search?q=" + urllib.parse.quote_plus(arg), dry)
        print("searched " + arg); return 0
    if k == "open":
        t = APPS.get(arg)
        # (16 Dec 2026: a site by its address, from the instant "open amazon.com": https and a host, nothing after it)
        if not t and re.fullmatch(r"https://(?:[a-z0-9](?:[a-z0-9-]{0,40}[a-z0-9])?\.){1,3}[a-z]{2,6}", arg):
            t = arg
        if not t:
            sc = find_shortcut(arg)
            if sc: t = sc
        if not t: print("unknown app " + arg); return 1
        before = []
        if not dry:
            try:
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import dock
                before = [int(w[0]) for w in dock.windows()]
            except Exception:
                before = []
        if not launch(t, dry):
            print("could not open " + arg + ": Windows could not start it"); return 1
        if not dry and not str(t).lower().startswith("http"):
            note("opened", f"opening {arg}", name=arg, before=before)
            try:                                              # (wanted now: not closed as one that was only looked into, apps/leave.py)
                os.remove(os.path.join(P.STATE, "apps", arg.replace(" ", "-") + ".looked"))
            except OSError:
                pass
        print("opened " + arg); return 0
    return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
