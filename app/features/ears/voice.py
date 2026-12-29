"""His voiceprint, by voice: so interrupting works and the TV or a guest can't talk to Assistant.
Usage: voice.py enroll [--seconds 60]   the listener keeps what he reads aloud while Assistant is quiet (up to the time
                                       given, or until it has 20 s of his voice) and makes the voiceprint from it
       voice.py status                 is there a voiceprint, and since when
Prints one line of JSON. Before `enroll`, put three or four sentences on screen for him to read and say "Read the lines
on screen aloud for me, at your own pace"; then run it. (14 Dec 2026: said here, where it is used, and no longer in
the instructions he reads on every step.)
"""
import json, os, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
a = sys.argv[1:]
if not a or a[0] not in ("enroll", "status"):
    sys.exit(__doc__)
PRINT = P.data("voiceprint.npy")
if a[0] == "status":
    print(json.dumps({"ok": True, "voiceprint": os.path.exists(PRINT),
                      "since": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(PRINT))) if os.path.exists(PRINT) else None}))
    sys.exit(0)
secs = 60
if "--seconds" in a:
    try:
        secs = int(a[a.index("--seconds") + 1])
    except (ValueError, IndexError):
        pass
if not P.endpoint():
    print(json.dumps({"ok": False, "why": "Assistant is not running"})); sys.exit(1)
r = P.call_app("/voice", {"do": "enroll", "seconds": secs}, timeout=secs + 45, as_json=True)
print(json.dumps(r if isinstance(r, dict) else {"ok": False, "why": "no answer from Assistant"}, ensure_ascii=False))
sys.exit(0 if isinstance(r, dict) and r.get("ok") else 1)
