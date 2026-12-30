"""One reading of an account of theirs, for the core (incoming.js): {"what": "calendar" | "mail" | "inbox"} on stdin, {"ok", "data"} or
{"ok": false, "why"} on stdout. The way there is the wiki's own (app/core/memory/learn/worker.py, connector): one tool that only looks, its
answer taken by code. Never why in the service's words: they could hold an address."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "memory"))
os.environ["BRAIN_DIRECT"] = "1"            # (the core is what the wiki asks: it does not ask itself)
from brain import appointments, mail, worker  # noqa: E402

READ = {"calendar": appointments.raw, "mail": lambda: dict(zip(("threads", "older"), mail.raw())), "inbox": mail.inbox}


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
