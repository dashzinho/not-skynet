"""The way in for an AI that may act, not only look: what it wants done is handed to the assistant this brain belongs to,
which does it under its own guards (app/gateway/act/gate.js). The brain itself does nothing here, and without an assistant there
is no such way.

Who may is decided by a key that only the person gives out (python -m brain plug NAME --act, at their keyboard): the AI's
own settings hold the key, the assistant's hold its hash. What an AI calls itself proves nothing."""
import hashlib
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import settings, write

KEY = "BRAIN_ACT_KEY"


def _put(keys):
    write.put(Path(settings.gate()["keys"]), json.dumps(keys, indent=1))


def new():
    if not settings.gate():
        raise write.Refused("There is no assistant here to hand anything over to. Start it first, then try again in a minute.")
    return secrets.token_hex(32)


def told(key):
    return {KEY: key} if key else {}


def _hash(key):
    return hashlib.sha256(key.encode()).hexdigest()


def fits(name, key):
    """Whether it is the key they gave that one."""
    return settings.acting().get(name, {}).get("hash") == _hash(key)


def keep(name, key):
    _put({**settings.acting(), name: {"hash": _hash(key), "since": int(time.time())}})


def drop(name):
    """-> whether it had one"""
    keys = settings.acting()
    if name not in keys:
        return False
    _put({k: v for k, v in keys.items() if k != name})
    return True


def may():
    return bool(os.environ.get(KEY))


def ask(what):
    """One question to the assistant, answered within half a minute."""
    try:
        with open(settings.gate()["at"], encoding="utf-8") as f:
            at = json.load(f)
        req = urllib.request.Request(f"http://127.0.0.1:{int(at['port'])}/gate?t={at['token']}", json.dumps(what).encode("utf-8"), {"Content-Type": "application/json", "X-Gate-Key": os.environ[KEY]})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=40) as r:
            said = json.load(r)
    except urllib.error.HTTPError as e:
        raise write.Refused("You may look here, not act: the person has not allowed it, or not any more." if e.code == 403 else "The assistant could not take that.")
    except (OSError, ValueError, KeyError):
        raise write.Refused("The assistant is not running, so nothing can be done now.")
    if said.get("state") == "refused":
        raise write.Refused(said.get("say") or "Not taken.")
    more = "" if said.get("state") in ("done", "not done") else f"\nStill open: ask with result, id {said.get('id')}."
    return f"{said.get('say')}{more}"
