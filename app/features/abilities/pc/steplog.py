"""The clocks of his hands on the screen: one line for each press, click, typed text and step of a batch, in
state/logs/screen-steps.jsonl. For the tools that act there (elements.py, batch.py, screen.py, typetext.py); not a
tool itself.

15 Dec 2026: screen work cost one turn of the model for each action (about 2.7 s), and where a step's own time went
(the tool starting, the press, the window settling) was in no file: it could only be guessed from the turn's total.

What a line holds: when the tool started, which tool and what kind of step, how many milliseconds after its start
the action was handed to the app and the screen had settled, whether it was done; for a batch, how many steps ran,
failed and were not run. Numbers and kinds only. NEVER a name of anything on the screen, a window's title or a typed
character: the function takes no text, and a kind it does not know is written as "other".
Read by app/core/mind/timing.js (how many screen calls and steps a request took) and tests/live/screenbench.js."""
import json
import os
import time

import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("logs", "screen-steps.jsonl")
TOOLS = ("press", "do", "click", "type", "front", "wake")
KINDS = ("press", "click", "type", "key", "wait", "expect", "focus", "batch", "there", "tied", "switch", "slide", "display")          # (the last three and "focus": how a window came to the front)
LOADED = time.time()
START = None           # (screend.py: a process that stays up sets the start of each request here)


def born():
    """When this tool's process began (the start of Python is part of what a step costs)."""
    if START is not None:
        return START
    try:
        import psutil
        t = psutil.Process().create_time()
        return t if 0 <= LOADED - t < 60 else LOADED
    except Exception:
        return LOADED


def ms(a, b):
    return None if a is None or b is None else max(0, int(round((b - a) * 1000)))


def note(tool, kind, start, posted=None, settled=None, ok=True, **counts):
    """One line. start, posted, settled: times (time.time()). counts: whole numbers only (step, steps, run, failed,
    not_run, boot_ms); anything else is left out."""
    line = {"t": round(float(start), 3), "tool": tool if tool in TOOLS else "other", "kind": kind if kind in KINDS else "other",
            "posted_ms": ms(start, posted), "settled_ms": ms(start, settled), "ok": bool(ok)}
    for k in ("step", "steps", "run", "failed", "not_run", "boot_ms"):
        v = counts.get(k)
        if isinstance(v, int) and not isinstance(v, bool):
            line[k] = v
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        if os.path.exists(FILE) and os.path.getsize(FILE) > 1_000_000:       # (kept small, the one before kept)
            os.replace(FILE, FILE.replace(".jsonl", ".old.jsonl"))
        with open(FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
    except OSError:
        pass
    return line
