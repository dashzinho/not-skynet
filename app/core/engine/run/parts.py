"""What each part of Assistant takes from the PC right now: memory and processor, per part (the app, his mind, hearing,
voice, the stage, the orb, the pop-ups, the tray, the activity watcher), every process the app started counted under
the part it belongs to (a window's browser processes under that window).

  parts.py [--seconds 2] [--pid APP_PID]     one line of JSON: {"parts": {name: {"mb", "private_mb", "cpu", "pids"}},
                                             "mb", "cpu", "commit_gb", "commit_limit_gb"}

mb: memory in use (working set). private_mb: memory reserved, in use or not. commit_gb, commit_limit_gb: what every
program on the PC together has reserved, and the most Windows can give now. cpu: percent of ONE processor core over the sample. Used by the app every few minutes
(engine/run/footprint.js: the log the nightly review reads, and the budget each part must stay within while nobody uses
him) and by status.py."""
import json, sys, time
import psutil
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import resources             # noqa: E402

# a process belongs to the first of these found in its own command line, else to its nearest ancestor that has one
PARTS = [("stage", "stage.pyw"), ("stage", "screen/os/"), ("orb", "orb.pyw"), ("popup", "popup.pyw"), ("tray", "tray.pyw"), ("activity", "activity.py"),
         ("voice", "tts_daemon.py"), ("voice", "chatterbox_worker.py"), ("hearing", "listener.py"),
         ("mind", "claude.exe"), ("mind", "opencode"), ("app", "main.js")]


def part_of(cmd):
    c = cmd.replace("\\", "/").lower()
    for name, mark in PARTS:
        if mark in c:
            return name
    return None


def sample(app_pid, seconds=2.0):
    try:
        root = psutil.Process(app_pid)
    except psutil.Error:
        return None
    procs = [root] + root.children(recursive=True)
    # The screen's own program runs outside the tree (screen/os/client.py). The terminals in it, and all they run in
    # them (a Claude of their own, a build), are theirs: counted apart, never as Assistant's (25 Nov 2026: "app used 1167 MB
    # while nobody was using me" was their Claude).
    theirs = set()
    try:
        screen = psutil.Process(int(P.read_json(P.data("screen.json"))["pid"]))
        if "server.py" in " ".join(screen.cmdline()):
            inside = screen.children(recursive=True)
            procs += [screen, *inside]
            for p in inside:
                if "shell.js" in " ".join(p.cmdline()):
                    theirs |= {p.pid} | {c.pid for c in p.children(recursive=True)}
    except (KeyError, TypeError, ValueError, psutil.Error):
        pass
    own = {}
    for p in procs:
        try:
            own[p.pid] = "terminal" if p.pid in theirs else part_of(" ".join(p.cmdline()) or p.name())
            p.cpu_percent(None)
        except psutil.Error:
            own[p.pid] = None
    time.sleep(seconds)
    parts = {}
    for p in procs:
        try:
            name, q = own.get(p.pid), p
            while name is None and q.pid != app_pid:          # a helper process: its nearest named ancestor
                q = q.parent()
                if q is None:
                    break
                name = own.get(q.pid)
            name = name or "app"
            d = parts.setdefault(name, {"mb": 0.0, "private_mb": 0.0, "cpu": 0.0, "pids": []})
            m = p.memory_info()
            d["mb"] += m.rss / 1048576
            d["private_mb"] += getattr(m, "private", 0) / 1048576     # (Windows only)
            d["cpu"] += p.cpu_percent(None)
            if own.get(p.pid) == name:
                d["pids"].append(p.pid)
        except psutil.Error:
            continue
    for d in parts.values():
        d["mb"], d["private_mb"], d["cpu"] = round(d["mb"]), round(d["private_mb"]), round(d["cpu"], 1)
    pc = resources.Machine()
    pc.read()
    used, limit = pc.commit or (0, 0)
    return {"parts": parts, "mb": sum(d["mb"] for d in parts.values()), "cpu": round(sum(d["cpu"] for d in parts.values()), 1),
            "commit_gb": round(used, 1), "commit_limit_gb": round(limit, 1)}


def main(a):
    seconds, pid = 2.0, None
    if "--seconds" in a:
        seconds = float(a[a.index("--seconds") + 1])
    if "--pid" in a:
        pid = int(a[a.index("--pid") + 1])
    if pid is None:
        e = P.endpoint()
        pid = e and e.get("pid")
    r = sample(pid, seconds) if pid else None
    print(json.dumps(r or {"parts": {}, "mb": 0, "cpu": 0}))
    return 0 if r else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
