"""Weekly housekeeping for Assistant: trims logs, drops old backups, old display pages and scratch files.
Safe to run any time. Location independent: works on whatever folder it sits in."""
import os, time, glob, json
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

D = P.ROOT
WEEK = 7 * 86400
now = time.time()
freed = 0


def old(p, age=WEEK):
    return now - os.path.getmtime(p) > age


def rm(p):
    global freed
    try:
        freed += os.path.getsize(p)
        os.remove(p)
    except OSError:
        pass


def trim(p, keep=400):
    try:
        lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
        if len(lines) > keep:
            open(p, "w", encoding="utf-8").write("\n".join(lines[-keep:]) + "\n")
    except OSError:
        pass


for name in ("actions.log", "hook.log"):
    trim(P.data(name))
# (the main log is not trimmed here: the nightly review and the guard that judges merged fixes read days of it; it
# rotates by size on its own, engine/run/context.js. 23 Nov 2026: cut to 200 lines weekly, the report said "0 requests")

for p in glob.glob(os.path.join(D, "**", "*.bak*"), recursive=True):
    if "node_modules" not in p and "venv" not in p and not p.startswith(os.path.join(D, "downloads") + os.sep) and old(p):
        rm(p)
for p in glob.glob(os.path.join(P.DISPLAY, "*.html")):
    if old(p):
        rm(p)
for name in ("say.txt", "progress.txt", "progress.last"):
    p = P.data(name)
    if os.path.exists(p) and old(p, 86400):
        rm(p)

try:
    ap = P.data("activity.jsonl")
    keep = [l for l in open(ap, encoding="utf-8") if now - json.loads(l)["t"] < WEEK]
    open(ap, "w", encoding="utf-8").writelines(keep)
except (OSError, ValueError, KeyError):
    pass

with open(P.data("cleanup.last"), "w") as f:
    f.write(str(now))
print(f"cleanup done, freed {freed / 1024:.0f} KB")
