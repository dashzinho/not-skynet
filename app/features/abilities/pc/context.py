"""What he is doing: the active window now, a short timeline, time per app today. Add 'clip' to include the clipboard.
Usage: context.py [minutes=30] [clip]"""
import json, subprocess, sys, time
from collections import defaultdict
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = P.ROOT
mins = int(next((a for a in sys.argv[1:] if a.isdigit()), 30))
ev = []
try:
    for ln in open(P.data("activity.jsonl"), encoding="utf-8").read().splitlines()[-4000:]:
        ev.append(json.loads(ln))
except OSError:
    pass
now = time.time()
if ev:
    cur = ev[-1]
    print(f"NOW: {cur['app']}" + (f" - {cur['title']}" if cur['title'] else "") + (" (idle)" if cur['idle'] else "") + f", since {int((now - cur['t']) / 60)} min ago")
    print(f"LAST {mins} MIN:")
    seen = None
    for e in ev:
        if e["t"] < now - mins * 60: continue
        k = (e["app"], e["title"])
        if k != seen:
            print(f"  {time.strftime('%H:%M', time.localtime(e['t']))} {e['app']}" + (f" - {e['title']}" if e['title'] else "") + (" [idle]" if e['idle'] else ""))
            seen = k
    per = defaultdict(float)
    for a, b in zip(ev, ev[1:] + [{"t": now, "app": "", "title": "", "idle": True}]):
        if a["t"] >= now - 86400 and not a["idle"]: per[a["app"]] += min(b["t"] - a["t"], 900)
    print("TODAY (active time): " + ", ".join(f"{k} {int(v / 60)}m" for k, v in sorted(per.items(), key=lambda x: -x[1])[:6]))
else:
    print("no activity recorded yet")
if "clip" in sys.argv:
    clip = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    print(f"CLIPBOARD ({len(clip)} chars): {clip[:1500]}")
