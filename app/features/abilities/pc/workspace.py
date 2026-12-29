"""Workspaces: the windows they work with, put in place with one sentence. "Save this as my trading workspace" keeps
which apps are open, where each window sits and which are docked on Assistant's screen; "set me up for trading" opens
what is not running, puts every window back where it was and docks the same apps again.

    workspace.py save NAME        keep the layout as it is now (a name used before is replaced)
    workspace.py open NAME        lay it out: apps not running are started, windows placed, the docked ones docked
    workspace.py list             the names
    workspace.py forget NAME

Kept in config/workspaces.json (theirs, not in the product). Which page, tab or chart is open inside an app is not
kept: only the app's own abilities can do that. Laying one out is noted for "undo that": the windows go back where
they were (apps that were started stay open)."""
import ctypes, json, os, re, subprocess, sys, time
from ctypes import wintypes

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import dock

FILE = os.path.join(P.CONFIG, "workspaces.json")
u32 = ctypes.windll.user32
HERE = os.path.dirname(os.path.abspath(__file__))
OWN = ("pythonw.exe", "python.exe")                          # Assistant's own windows are never part of one
NOT_APPS = ("applicationframehost.exe", "textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe", "systemsettings.exe")
MAX = 12


def load():
    try:
        d = json.load(open(FILE, encoding="utf-8-sig"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_all(d):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def key(name):
    n = re.sub(r"[^a-z0-9 ]", "", str(name).lower())
    n = re.sub(r"^(?:my|the) ", "", n.strip())
    return re.sub(r" (?:workspace|layout|setup|mode)$", "", n).strip()


def exe_of(hwnd):
    try:
        import psutil
        return psutil.Process(dock.pid_of(wintypes.HWND(hwnd))).exe()
    except Exception:
        return ""


def nice(proc):
    n = proc.lower().replace(".exe", "").replace(".root", "")
    n = {"msedge": "Edge", "code": "VS Code", "explorer": "File Explorer", "windowsterminal": "Terminal", "tradingview": "TradingView", "whatsapp": "WhatsApp"}.get(n, n)
    return n[:1].upper() + n[1:]


def listing(names):
    names = list(dict.fromkeys(names))
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def snapshot():
    """Every window on a screen now: where it is and how to find or start its app again."""
    docked = {e["hwnd"] for e in dock.load()}
    out = []
    for hwnd, title, proc, _ in dock.windows():
        if proc in OWN or proc in NOT_APPS or hwnd in docked:
            continue
        pl = dock.placement(wintypes.HWND(hwnd))
        out.append({"hwnd": int(hwnd), "proc": proc, "exe": exe_of(hwnd), "title": title[:120], "show": pl["show"], "flags": pl["flags"], "rc": pl["rc"]})
    return out


def save(name):
    k = key(name)
    if not k:
        print("It needs a name: save it as what?"); return 1
    wins = [w for w in snapshot() if w["show"] != 2][:MAX]           # (a minimised window is not part of what they are looking at)
    docked = [e["name"] for e in dock.load()]
    if not wins and not docked:
        print("There is nothing open to keep."); return 1
    d = load()
    d[k] = {"saved": time.strftime("%Y-%m-%d %H:%M"), "docked": docked,
            "windows": [{x: w[x] for x in ("proc", "exe", "title", "show", "flags", "rc")} for w in wins]}
    save_all(d)
    parts = []
    if docked:
        parts.append(f"{listing(docked)} on my screen")
    if wins:
        parts.append(f"{listing([nice(w['proc']) for w in wins])} where {'it is' if len(wins) == 1 else 'they are'}")
    print(f"Saved as {k}: {', '.join(parts)}. Say set me up for {k} to get it back.")
    return 0


def start(w):
    """Start the app of a saved window. True when something was started."""
    exe = w.get("exe") or ""
    try:
        if exe and os.path.exists(exe) and "\\windowsapps\\" not in exe.lower():
            subprocess.Popen([exe], cwd=os.path.dirname(exe), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            return True
        how = dock.launch_of(nice(w["proc"]))                        # a Store app Assistant has learnt
        if how:
            subprocess.Popen(how, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            return True
        r = subprocess.run([sys.executable, os.path.join(HERE, "pcctl.py"), "open", nice(w["proc"]).lower()], capture_output=True, timeout=15, creationflags=0x08000000)
        return r.returncode == 0
    except Exception:
        return False


def match(saved, now, used):
    """The window now open that a saved one means: the same app, the nearest title, each window once."""
    same = [n for n in now if n["proc"] == saved["proc"] and n["hwnd"] not in used]
    if not same:
        return None
    words = set(re.findall(r"\w{3,}", saved["title"].lower()))
    return max(same, key=lambda n: len(words & set(re.findall(r"\w{3,}", n["title"].lower()))))


def open_(name):
    d, k = load(), key(name)
    ws = d.get(k) or next((v for n, v in d.items() if k and (k in n or n in k)), None)
    if not ws:
        print(f"There is no workspace called {k}." + (f" There {'is' if len(d) == 1 else 'are'}: {listing(list(d))}." if d else " None is saved yet: say save this as my, and a name.")); return 1
    # what is docked now and is not part of it goes back first: left docked, its window was not seen, and the app was
    # started a second time (25 Dec 2026)
    docked = ws.get("docked") or []
    wanted = {dock.key_of(a) for a in docked}
    undocked = [e["name"] for e in dock.load() if dock.key_of(e["name"]) not in wanted]
    if undocked:
        subprocess.run([sys.executable, os.path.join(HERE, "dock.py"), "off", *undocked], capture_output=True, timeout=25, creationflags=0x08000000)
    before = snapshot()
    front = u32.GetForegroundWindow()
    # what is not running is started, then its window is waited for
    now, used, started, plan = before, set(), [], []
    for w in ws.get("windows") or []:
        m = match(w, now, used)
        if m:
            used.add(m["hwnd"]); plan.append((w, m["hwnd"]))
        else:
            plan.append((w, None))
    missing = [w for w, h in plan if h is None]
    running = {w[2] for w in dock.windows()}                         # (with the docked ones, which snapshot() leaves out)
    for proc in dict.fromkeys(w["proc"] for w in missing):
        if proc not in running:                  # (running with fewer windows than saved: no second copy is started)
            if start(next(w for w in missing if w["proc"] == proc)):
                started.append(proc)
    never, on_mine = [], {e.get("proc") for e in dock.load()}
    if started:
        end = time.time() + 15
        while time.time() < end:
            time.sleep(0.6)
            now = snapshot()
            for i, (w, h) in enumerate(plan):
                if h is None:
                    m = match(w, now, used)
                    if m:
                        used.add(m["hwnd"]); plan[i] = (w, m["hwnd"])
            if all(h is not None for w, h in plan if w["proc"] in started):
                time.sleep(0.8)                                      # (a window just made still moves itself once)
                break
    placed = []
    for w, h in plan:
        if h is None:
            if w["proc"] not in on_mine:                             # (docked, its window is on my screen)
                never.append(nice(w["proc"]))
            continue
        try:
            show = 3 if w.get("show") == 3 else 4                    # maximised, or shown without taking the keyboard
            dock.place(wintypes.HWND(h), w["rc"], show, w.get("flags"))
            placed.append(nice(w["proc"]))
        except Exception:
            never.append(nice(w["proc"]))
    if front:
        u32.SetForegroundWindow(front)
    dock_line, on = "", False
    already = {e["name"].lower() for e in dock.load()}
    new_docked = [a for a in docked if a.lower() not in already]
    if docked:
        r = subprocess.run([sys.executable, os.path.join(HERE, "dock.py"), "put", *docked], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60, creationflags=0x08000000)
        on = r.returncode == 0
        dock_line = ((r.stdout or "").strip().splitlines() or [""])[0]
    try:
        import undo
        moved = {h for w, h in plan if h is not None}
        undo.note("workspace", f"laying out the {k} workspace", windows=[b for b in before if b["hwnd"] in moved], docked=new_docked, undocked=undocked, started=started)
    except Exception:
        pass
    parts = []
    if placed:
        parts.append(f"{listing(placed)} in place")
    if on:
        parts.append(f"{listing(docked)} on my screen")
    line = f"{k.capitalize()} is set up: {', '.join(parts)}." if parts else f"Nothing of {k} could be set up."
    if never:
        line += f" {listing(never)} did not open."
    print(line)
    if dock_line and re.search(r"not|cannot|could", dock_line, re.I):
        print(dock_line)
    return 0


def main(a):
    if not a:
        print(__doc__); return 0
    if a[0] == "save" and len(a) > 1:
        return save(" ".join(a[1:]))
    if a[0] == "open" and len(a) > 1:
        return open_(" ".join(a[1:]))
    if a[0] == "list":
        d = load()
        print(f"Your workspaces: {listing(list(d))}." if d else "No workspace is saved yet. Arrange your windows and say: save this as my, and a name.")
        return 0
    if a[0] == "names":                                              # for the local layer
        print(json.dumps(list(load()))); return 0
    if a[0] == "forget" and len(a) > 1:
        d, k = load(), key(" ".join(a[1:]))
        if k not in d:
            print(f"There is no workspace called {k}."); return 1
        del d[k]; save_all(d)
        print(f"Forgot the {k} workspace."); return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
