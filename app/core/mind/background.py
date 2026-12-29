"""Run a slow command in the background and have Assistant tell you when it finishes.
Usage: bg.py "short name" -- <command words...>
Output goes to jobs/<name>.log. When done Assistant says 'Finished <name>' (or 'failed'), now or at the next pause in the
conversation, and the mind is told the last output line with the next request."""
import os, re, subprocess, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
D = P.ROOT
a = sys.argv[1:]
if "--" not in a or a.index("--") != 1:
    print(__doc__); sys.exit(1)
name, cmd = a[0], a[2:]
os.makedirs(P.data("jobs"), exist_ok=True)
log = P.data("jobs", re.sub(r"\W+", "-", name)[:40] + ".log")

def worker():
    t0 = time.time()
    mark = log[:-4] + ".running"          # while this exists the orb shows a job ring
    try: open(mark, "w").write(str(os.getpid()))
    except OSError: pass
    try:
        with open(log, "w", encoding="utf-8", errors="replace") as f:
            try: rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, shell=len(cmd) == 1).returncode
            except Exception as e: f.write(str(e)); rc = 1
    finally:
        try: os.remove(mark)
        except OSError: pass
    tail = ""
    try: tail = [l for l in open(log, encoding="utf-8", errors="replace").read().splitlines() if l.strip()][-1][:120]
    except Exception: pass
    msg = f"Finished {name}." if rc == 0 else f"{name} failed."
    # through the queue (mind/tray.js): said now if nobody is busy, else at a pause; the mind is told its last line
    if P.call_app("/queue", {"do": "job", "name": name, "ok": "1" if rc == 0 else "0", "tail": tail}, timeout=5) is None:
        P.say(msg)

if os.environ.get("BG_CHILD") == "1":
    worker()
else:
    env = dict(os.environ, BG_CHILD="1")
    subprocess.Popen([sys.executable] + sys.argv, env=env, creationflags=0x08000000 | 0x00000008, close_fds=True)
    print(f"started {name}; log at {log}")
