"""One reading of an account of theirs, for the core (incoming.js): {"what": "calendar" | "mail" | "inbox" | "others"} on stdin, {"ok", "data"} or
{"ok": false, "why"} on stdout. The way there is the wiki's own (app/core/memory/learn/worker.py, connector): one tool that only looks, its
answer taken by code. Never why in the service's words: they could hold an address."""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "memory"))
os.environ["BRAIN_DIRECT"] = "1"            # (the core is what the wiki asks: it does not ask itself)
from brain import appointments, mail, worker  # noqa: E402


def others():
    """What is new in the connections that belong in their catch-ups (the ability connect), beside the first mailbox. That one could not
    be read is a line too: never silence, which sounds like "nothing new"."""
    import notskynet_paths as P
    a = next((a for a in P.abilities() if a["name"] == "connect" and a["on"]), None)
    if not a:
        return []
    try:
        r = subprocess.run([sys.executable, os.path.join(a["dir"], "connect.py"), "catchup"], capture_output=True, text=True, encoding="utf-8", timeout=58, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        said = json.loads(r.stdout.strip().splitlines()[-1])
        got = said.get("result") or {"items": [], "down": [{"name": "connect", "in": "what is connected", "why": str(said.get("error") or "")}]}
    except Exception as e:
        got = {"items": [], "down": [{"name": "connect", "in": "what is connected", "why": type(e).__name__}]}
    return mail.others(got["items"]) + [{"id": f"{d['name']}:unread:{time.strftime('%Y-%m-%d')}", "at": time.time() * 1000, "from": d["in"], "subject": "It could not be read", "snippet": d["why"][:160]} for d in got["down"]]


READ = {"calendar": appointments.raw, "mail": lambda: dict(zip(("threads", "older"), mail.raw())), "inbox": mail.inbox, "others": others}


def main():
    try:
        out = {"ok": True, "data": READ[json.load(sys.stdin)["what"]]()}
    except worker.Unavailable as e:
        out = {"ok": False, "why": str(e)}
    except Exception as e:
        out = {"ok": False, "why": f"it could not be read ({type(e).__name__})"}
    sys.stdout.buffer.write(json.dumps(out).encode())


if __name__ == "__main__":
    main()
