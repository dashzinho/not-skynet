"""Assistant tray icon: a live remote for the background app. Started by the Assistant server, mirrors its state."""
import json, os, subprocess, threading, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import psutil
import pystray
from PIL import Image, ImageDraw

D = P.ROOT
EP = P.ENDPOINT
muted_flag = P.data("muted")

# one tray at a time
me = os.getpid()
mine = {me}
try:
    mp = psutil.Process(me)
    mine |= {mp.ppid()} | {c.pid for c in mp.children(recursive=True)}
    par = psutil.Process(mp.ppid())
    mine |= {par.ppid()} | {c.pid for c in par.children(recursive=True)}
except psutil.Error:
    pass
for p in psutil.process_iter(["pid", "name", "cmdline"]):
    try:
        if p.info["pid"] not in mine and (p.info["name"] or "").lower().startswith("python") and any((a or "").lower().endswith("tray.pyw") for a in (p.info["cmdline"] or [])):
            raise SystemExit
    except psutil.Error:
        pass

base = Image.open(os.path.join(P.SCREEN, "shortcut.ico")).convert("RGBA").resize((64, 64))
COLORS = {"listening": "#7cf5c8", "transcribing": "#b9a6ff", "thinking": "#b9a6ff", "speaking": "#ffc27a",
          "standby": None, "muted": "#ff7a8a", "offline": "#6f7d99"}


def icon_for(state):
    im = base.copy()
    c = COLORS.get(state)
    if c:
        d = ImageDraw.Draw(im)
        d.ellipse((38, 38, 62, 62), fill=c, outline="#07080b", width=3)
    return im


endpoint = P.endpoint


def state():
    e = endpoint()
    if not e:
        return "offline", None
    s = P.call_app("/state", timeout=1.5, as_json=True)
    if s is None:
        return "offline", None
    if s.get("muted"):
        return "muted", s
    if s.get("speaking"):
        return "speaking", s
    if s.get("thinking"):
        return "thinking", s
    return s.get("ear", "standby"), s


LABEL = {"listening": "Listening", "transcribing": "Thinking", "thinking": "Thinking", "speaking": "Speaking",
         "standby": "Ready, say hey {name}", "muted": "Voice muted", "offline": "Not running", "starting": "Starting"}


def label(s):
    return LABEL.get(s, s).replace("{name}", P.assistant())


def start_assistant(i=None, it=None, open_window=True):
    args = ["wscript", os.path.join(P.ROOT, "start.vbs")]
    if open_window:
        args.append("--open")
    subprocess.Popen(args)


def toggle_mute(i, it):
    if os.path.exists(muted_flag):
        os.remove(muted_flag)
    else:
        open(muted_flag, "w").close()


def quit_all(i, it):
    e = endpoint()
    # (15 Dec 2026: the app is told first, so its log says "stopping: quit" and its parts close what they started;
    # everything is then ended as before, whether or not it answered)
    try:
        if P.call_app("/shutdown", {"reason": "quit"}, timeout=1.5) is not None:
            time.sleep(0.4)
    except Exception:
        pass
    try:
        pr = psutil.Process(e["pid"])
        for c in pr.children(recursive=True):
            if c.pid != me:
                try:
                    c.kill()
                except psutil.Error:
                    pass
        pr.kill()
    except Exception:
        pass
    # sweep everything else Assistant related: orb, listener, tts daemon, server, its harness session, HUD window
    # (only Assistant's own Claude Code session, recognised by its settings file: never his other Claude windows)
    import re
    # (19 Dec 2026: recognised by the product's own folder, not by a folder name written here)
    rx = re.escape(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
    pat = re.compile(rx + r".app.(core.(engine.run.)?)?main\.js|" + rx + r".hud.(server|orb|tray)|orb\.pyw|popup\.pyw|" + rx + r"[\\/].*(listener|tts_daemon|activity)\.py|claude-code-settings\.json|" + rx + r"[\\/].*(background|bg)\.py|restart\.ps1", re.I)
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if p.info["pid"] == me:
                continue
            cl = " ".join(p.info["cmdline"] or [])
            nm = (p.info["name"] or "").lower()
            if pat.search(cl) or (nm == "msedge.exe" and ("assistant" in cl.lower() or "127.0.0.1" in cl) and "--app" in cl.lower()):
                p.kill()
        except psutil.Error:
            pass
    i.stop()


cur = {"s": "offline"}
menu = pystray.Menu(
    pystray.MenuItem(lambda it: label(cur["s"]), None, enabled=False),
    pystray.Menu.SEPARATOR,
    pystray.MenuItem(lambda it: "Settings" if cur["s"] != "offline" else "Start " + P.assistant(), lambda i, it: start_assistant(), default=True),
    pystray.MenuItem("Mute voice", toggle_mute, checked=lambda it: os.path.exists(muted_flag)),
    pystray.Menu.SEPARATOR,
    pystray.MenuItem(lambda it: "Quit " + P.assistant(), quit_all))
icon = pystray.Icon("assistant", icon_for("offline"), P.assistant(), menu)


def watch():
    """Mirrors the state on the icon, and is the watchdog: if the Assistant server dies (it only stops on purpose
    through Quit, which closes this tray too), it is started again in the background."""
    last = None
    offline_since, last_restart = None, 0.0
    while True:
        s, _ = state()
        cur["s"] = s
        now = time.monotonic()
        if s == "offline":
            offline_since = offline_since or now
            if now - offline_since > 25 and now - last_restart > 90:
                last_restart = now
                try:
                    # why he starts, for his log (engine/run/context.js, startCause: 15 Dec 2026, most starts had no cause)
                    with open(P.data("start-reason.json"), "w", encoding="utf-8") as fh:
                        json.dump({"reason": "watchdog", "at": int(time.time() * 1000)}, fh)
                except OSError:
                    pass
                try:
                    start_assistant(open_window=False)
                except Exception:
                    pass
        else:
            offline_since = None
        now_is = (s, P.assistant())                # (they may rename it while it runs)
        if now_is != last:
            last = now_is
            try:
                icon.icon = icon_for(s)
                icon.title = f"{P.assistant()}: {label(s)}"
                icon.update_menu()
            except Exception:
                pass
        time.sleep(1)


threading.Thread(target=watch, daemon=True).start()
icon.run()
