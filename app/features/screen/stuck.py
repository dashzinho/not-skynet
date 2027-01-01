"""One window of his screen at a time, and never a dead one in the way of the next: for stage.pyw."""
import os

import psutil


def end_others(file):
    """End the other processes that run `file` (this install's own) and the browser inside their window: it is up and no
    longer reaches the app. Not this one, not the launcher it came from, and no program they opened. -> how many"""
    me, mark, ended = psutil.Process(), os.path.normcase(os.path.abspath(file)), 0
    mine = {me.pid} | {p.pid for p in me.parents()}
    for p in psutil.process_iter(["pid", "cmdline"]):
        if p.info["pid"] in mine or not any(os.path.normcase(os.path.abspath(a)) == mark for a in (p.info["cmdline"] or [])[1:2]):
            continue
        try:
            tree = [*(q for q in p.children(recursive=True) if q.name().lower() == "msedgewebview2.exe"), p]
        except psutil.Error:
            continue
        for q in tree:
            try:
                q.kill()
            except psutil.Error:
                pass
        psutil.wait_procs(tree, timeout=5)
        ended += 1
    return ended
