"""Any account or service of theirs, connected: one tool for all of them, and no service is known to it by name.

How he gets in is a way (ways/, a file each: a key, a browser with no window) or a connector of the harness he runs on, which
each harness tells in its own words (app/features/models/<harness>/connect.md). What a service looks like is data, not code
(examples/): where its pages are and what a row is on them, so that nothing he learns there can press or send.

A connection is one piece, locked to this Windows account in the brain's locked part (features/sources/locked.py): way, address, key,
pages. It is made, signed in again or taken away only on a word of theirs, and with somebody there. Run with no arguments it says how."""
import hashlib
import importlib
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

if __name__ != "__main__":
    raise ImportError("connect.py is run, never loaded: it holds keys and sign-ins")

import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(P.ABILITIES, "apps"), P.GUARD, os.path.join(P.ROOT, "app", "core", "memory")]
os.environ["BRAIN_DIRECT"] = "1"
if P.SHARED_HOME:                            # (a brain that lies somewhere else has its locked part there too)
    os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = P.SHARED_HOME, P.BRAIN_SETTINGS
import appkit as K       # noqa: E402
import guard_io          # noqa: E402
from brain import locked  # noqa: E402
import ways              # noqa: E402

AppError, Down = K.AppError, ways.Down
WAYS = {f[:-3]: importlib.import_module("ways." + f[:-3]) for f in sorted(os.listdir(os.path.join(HERE, "ways"))) if re.fullmatch(r"[a-z]+\.py", f)}
ALONE = os.environ.get("NOTSKYNET_UNATTENDED") == "1"
NAMES, MARKS, SEEN = "connections", os.path.join(P.STATE, "marks", "connections.json"), os.path.join(P.STATE, "marks", "connections-seen.json")
TOLD = os.path.join(P.STATE, "marks", "connections-told.json")
TAUGHT = {"pages": dict, "rows": dict, "catchup": bool, "tell": bool, "note": str}
# an address that says it changes something is no look, whatever method it takes: that is `send`, which asks. Read as an address is
# built: a whole part (/delete), or the word a name begins with (/sendMessage, chat.postMessage, delete_item), never a word in a title
# (/transfer-news). The second list is things as often as acts: only as the beginning of a name (postMessage, not /post/5)
ACTS = {"send", "delete", "remove", "cancel", "pay", "buy", "purchase", "checkout", "transfer", "publish", "unsubscribe", "subscribe", "logout", "signout", "reply", "forward", "invite", "rsvp",
        "revoke", "destroy", "create", "update", "clear", "reset", "approve", "accept", "decline", "disable", "enable", "upload", "add", "confirm", "submit", "trash", "archive", "save", "edit",
        "insert", "unfollow", "vote", "join", "leave", "rename", "merge", "move"}
ACTS_IN_A_NAME = {"post", "order", "share", "book", "follow", "comment", "place", "set", "put", "make", "mark", "close", "open", "start", "stop", "run", "turn", "toggle", "switch", "write", "log"}


# ---- what is kept

def names():
    try:
        return [n for n in locked.get(NAMES).split("\n") if n]
    except OSError:                          # (another PC or another account: Windows opens nothing of it)
        return []


def load(name):
    try:
        return json.loads(locked.get("connect-" + name))
    except (ValueError, OSError):
        raise AppError(f"{name} cannot be opened on this PC any more" if name in names() else f"nothing is connected under the name {name}", "`drop` it and `add` it anew" if name in names() else "connected: " + (", ".join(names()) or "nothing yet"), code=1) from None


def every():
    """all that can be opened"""
    out = []
    for n in names():
        try:
            out.append(load(n))
        except AppError:
            pass
    return out


def keep(c):
    locked.put("connect-" + c["name"], json.dumps(c))
    locked.put(NAMES, "\n".join(sorted({*names(), c["name"]})))


def _json(path):
    return P.read_json(path, {}) or {}


def _write(path, what):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(what, f, ensure_ascii=False)
    os.replace(path + ".new", path)


def mark(c, state, words=""):
    """how the last look went, for the health check and the list: no address in it, no key"""
    os.makedirs(os.path.dirname(MARKS), exist_ok=True)
    with K._Lock("connect-marks"):
        m = _json(MARKS)
        m.pop(c["name"], None)
        if state is not None:
            m[c["name"]] = {"way": c["way"], "state": state, "why": words, "at": time.time()}
        _write(MARKS, m)


# ---- what is allowed

OFFER = "connect-offer"


def offered(c):
    """What they are to hear before anything opens, and is then done on their next words: this way, this address and no other. So what he
    reads meanwhile, a page that would like to be connected too, changes nothing of it."""
    locked.put(OFFER, json.dumps({"c": c, "at": time.time()}))
    w = WAYS[c["way"]]
    return {"not_open_yet": True, "tell_them": f"you can get into {c['called']} with {w.WHAT}, at {urllib.parse.urlparse(c['at']).netloc}. What they do: {w.HAND}" + getattr(w, "BUT", ""),
            "then": f"ask whether you shall, and end your turn. On their yes, in the background: connect.py add {c['name']}. Only then does something open"}


def on_their_word(since=0, reads=True):
    """Only with somebody there, on words of their own from just now. reads: and not in a turn that read what others wrote, for their
    next words open it again (engine/guard/guard_trust.py)."""
    if ALONE:
        raise AppError("nobody is there for it", "say in your result what needs connecting or signing in again", code=1)
    if ways.TRIAL and os.environ["NOTSKYNET_CONNECT_TRIAL"] == "1":
        return
    import consent
    import guard_trust
    said = consent.user_turns_since(max(since, time.time() - 900))
    notes = guard_trust._load() if said and reads else []
    # (a helper's reading stays noted for ten minutes, whatever they say. Here it counts until they speak, as his own does)
    if not said or notes is None or reads and ([x for x in guard_trust.read_since() if not x.endswith("(by a helper)")] or [x for x in notes if x.get("helper") and x["at"] > float(said[-1]["t"])]):
        raise AppError("not yet, and nothing is wrong: this waits for their word", "say what you would do, end your turn, and do it after their yes", code=1)


def address(at):
    u = urllib.parse.urlparse(at)
    host = (u.hostname or "").lower()
    if not re.fullmatch(r"[a-z0-9.-]+", host) or "@" in u.netloc or re.search(r"\s", at):
        raise AppError("that is no plain web address", "like https://members.example.com/", code=1)
    try:
        ips = [ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(host, None)]
    except (OSError, ValueError):
        raise AppError(f"{host} cannot be found", "check the address", code=1) from None
    here = any(i.is_loopback or i.is_unspecified for i in ips)
    if here and not ways.TRIAL:
        raise AppError("that is this PC itself", "a program here is an app: the onboard-app skill", code=1)
    if u.scheme != "https" and not (u.scheme == "http" and all(i.is_private for i in ips)):
        raise AppError("only https (http for a device in their own home)", code=1)
    return u._replace(fragment="", query="", path=u.path.rstrip("/") + "/").geturl()          # (its pages are relative to it)


def changes(url):
    u = urllib.parse.urlparse(url)
    found = set()
    for s in [*u.path.split("/"), *(x for kv in urllib.parse.parse_qsl(u.query, keep_blank_values=True) for x in kv)]:
        s = urllib.parse.unquote(s)
        for name in s.split(".") if re.fullmatch(r"[\w.]+", s) else ():
            words_ = guard_io.tool_name(name).split("_")
            glued = re.match(r"(?:send|delete|remove|cancel|post)(?=(?:message|item|order|all|account|user|comment|post|mail)s?$)", words_[0])
            if words_[0] in ACTS or len(words_) > 1 and words_[0] in ACTS_IN_A_NAME or glued:
                found.add(glued[0] if glued else words_[0])
    return sorted(found)


def page(c, what, words):
    """(the address of a page of it, is it one it was taught, what a row is on it)"""
    pages = {k: v if isinstance(v, str) else v["at"] for k, v in (c.get("pages") or {}).items()}
    own = (c.get("pages") or {}).get(what)
    what = re.sub(r"^[A-Za-z]:[\\/](?:[^\\/]+[\\/])*?Git[\\/]", "/", what)           # (Git Bash makes a path of this PC of what begins with /)
    if what in ("new", "find", "open") or what in pages:
        if what not in pages and not (what == "new" and not pages):
            raise AppError(f"it was not taught where \"{what}\" is", "look at a /path, then teach it with `set`", code=1)
        if what in ("find", "open") and not words:
            raise AppError("find what?" if what == "find" else "open which one?", code=1)
        given = urllib.parse.quote(" ".join(words)[:200], safe="")
        url, taught = pages.get(what, "").replace("{words}", given).replace("{id}", given), True
        plain = urllib.parse.urljoin(c["at"], pages.get(what, "").replace("{words}", "0").replace("{id}", "0"))       # (what they search for is no act)
    elif what.startswith("/"):
        url, taught, plain = what, False, urllib.parse.urljoin(c["at"], what)
        if ALONE:
            raise AppError("with nobody there only the pages it was taught are looked at", "new, find or open", code=1)
    else:
        raise AppError("look at what?", "a page it was taught (" + (", ".join(pages) or "none yet") + "), or a /path", code=1)
    url = urllib.parse.urljoin(c["at"], url)
    if urllib.parse.urlparse(url)[:2] != urllib.parse.urlparse(c["at"])[:2]:
        raise AppError("that is another site", "a connection reaches its own address only", code=1)
    if changes(plain):
        raise AppError("that address says it changes something (" + ", ".join(changes(plain)) + ")", "`send`, where the way can: the app asks them", code=1)
    return url, taught, own["rows"] if isinstance(own, dict) else c.get("rows") if what in ("new", "find") else None


def taught(c, new):
    """what he may teach a connection: where things are on it. Never where it goes, how it gets in, or anything that runs"""
    for k, v in new.items():
        if k not in TAUGHT or not isinstance(v, TAUGHT[k]):
            raise AppError(f"{k} is not something to teach", "pages, rows, catchup, tell, note", code=1)
    for k, v in (new.get("pages") or {}).items():
        if not re.fullmatch(r"[a-z][a-z-]{1,20}", k) or not (isinstance(v, str) or isinstance(v, dict) and set(v) == {"at", "rows"} and isinstance(v["at"], str)):
            raise AppError('a page is a name of small letters, and where it is ("loans", or {"at": "loans", "rows": {...}})', code=1)
    for rows in [new.get("rows"), *(v["rows"] for v in (new.get("pages") or {}).values() if isinstance(v, dict))]:
      if rows is not None and not (isinstance(rows, dict) and isinstance(rows.get("each"), str) and isinstance(rows.get("fields"), dict) and {"id"} <= set(rows["fields"]) and all(isinstance(v, str) for v in rows["fields"].values()) and isinstance(rows.get("none", ""), str)):
        raise AppError("rows need each, fields (with an id) and, where a list can be empty, none", "an example: connect.py example", code=1)
    c.update({**new, **({"pages": {**(c.get("pages") or {}), **new["pages"]}} if "pages" in new else {})})
    for k in new.get("pages") or {}:
        page(c, k, ["x"])
    if c.get("catchup") and not ("new" in (c.get("pages") or {}) and page(c, "new", [])[2]):
        raise AppError("for the catch-up it must know its page \"new\" and what a row is there", "teach it those, or catchup false", code=1)
    if c.get("tell") and not watched(c):
        raise AppError("to tell them of a change it must know a page and what a row is there", "teach it rows, or tell false", code=1)
    return c


# ---- looking

class Fault(AppError):
    def __init__(self, state, words, hint):
        super().__init__(words, hint, code=1)
        self.state = state



def look(c, url, rows=None, source=False, main=True):
    """main: is it the page its health is told by (a search that looks another way is no fault of the connection)"""
    try:
        got = WAYS[c["way"]].get(c, url, rows, source)
    except Down as e:
        if main or e.state != "changed":
            mark(c, e.state, str(e))
        raise Fault(e.state, f"{c['called']}: {e}", {"signed_out": "offer the window again, once: on their yes `again`", "refused": "offer to put in a new key: on their yes `again`",
                       "changed": "look at the page (--source) and `set` its rows anew"}.get(e.state, "say so, never that nothing is new; try later")) from None
    mark(c, "ok")
    try:                                     # (whoever ran this, a script of his too: what is there was written by others)
        import guard_trust
        guard_trust.note("Bash", {"command": "connect.py look"})
    except Exception:
        pass
    return got


def when(text):
    """a moment in ms, or None where it does not say one"""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if re.fullmatch(r"\d{13}|\d{10}(?:\.\d+)?", t):
        return float(t) * (1 if re.fullmatch(r"\d{13}", t) else 1000)
    try:
        return datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() * 1000 if len(t) > 15 else None
    except ValueError:
        m = re.search(r"([A-Z][a-z]{2})[a-z]* (\d{1,2}), (\d{4})\D+?(\d{1,2}):(\d{2})\s*([AP]M)", t)
        try:
            return datetime.strptime(" ".join(m.groups()), "%b %d %Y %I %M %p").timestamp() * 1000 if m else None
        except ValueError:
            return None


def new_in(c):
    """what is new there, for a catch-up; what says no moment is new when it was first seen"""
    url, _, rows = page(c, "new", [])
    rows = [r for r in look(c, url, rows)["rows"] if r.get("id")]
    seen = _json(SEEN).get(c["name"])
    now = {r["id"]: (seen or {}).get(r["id"], time.time() * 1000 if seen is not None else 0) for r in rows}
    # (its moment is part of what it is: an answer in a conversation that was told is new again)
    out = [{**{k: r.get(k, "") for k in ("from", "address", "subject", "snippet")}, "id": f"{c['name']}:{r['id']}" + (f":{int(at / 1000)}" if at else ""), "at": at or now[r["id"]], "in": c["called"]} for r, at in ((r, when(r.get("when"))) for r in rows)]
    return now, [r for r in out if r["at"] and time.time() * 1000 - r["at"] < 4 * 86400e3]


# ---- telling them by itself when something there changes

def watched(c):
    """its pages that are a list: what is new, changed or gone there can be told. (A page of text changes with every visit)"""
    at = {k: v if isinstance(v, str) else v["at"] for k, v in (c.get("pages") or {}).items()}
    return [k for k, v in at.items() if "{" not in v and page(c, k, [])[2]]


def _print(r):
    """what a row says, without what only tells how long ago it was"""
    said = json.dumps({k: re.sub(r"(?i)\b(?:\d+|an?|one) (?:second|minute|hour|day|week|month|year)s? ago\b", "", v) for k, v in r.items() if k != "when"}, sort_keys=True)
    return hashlib.sha256(said.encode()).hexdigest()[:16]


def _told(name, change):
    with K._Lock("connect-told"):
        all_ = {k: v for k, v in _json(TOLD).items() if k in names()}
        all_[name] = change(all_.get(name) or {})
        _write(TOLD, all_)
        return all_[name]


def compare(c):
    """looks at its lists and keeps what is different from last time, for a day: whoever says it may not get to it at once"""
    found, down = {}, None
    for k in watched(c):
        try:
            url, _, rows = page(c, k, [])
            found[k] = {r["id"]: _print(r) for r in look(c, url, rows, main=k == "new")["rows"] if r.get("id")}
        except Fault as e:
            down = e.state

    def change(old):
        was, news, at = old.get("pages") or {}, old.get("news") or {}, old.get("at", 0)
        if time.time() - at > 86400:
            news = {}
        for k, now in found.items():
            if k in was:
                d = [sum(i not in was[k] for i in now), sum(i in was[k] and was[k][i] != p for i, p in now.items()), sum(i not in now for i in was[k])]
                if any(d):
                    news, at = {**news, k: [a + b for a, b in zip(d, news.get(k) or [0, 0, 0])]}, time.time()
        lost = down if down in ("signed_out", "refused", "changed") else None
        return {"pages": {**was, **found}, "news": news, "at": at, "looked": time.time(), "down": lost, "since": old.get("since", 0) if lost and lost == old.get("down") else time.time()}
    return _told(c["name"], change)


def line(c, s):
    """one sentence for them. How many and where, never the words of the page: nobody reads those before they are spoken"""
    if s.get("down"):
        return "" if time.time() - s["since"] > 86400 else {"signed_out": f"{c['called']} has signed me out, so I can't keep an eye on it until you sign in again.",
            "refused": f"{c['called']} no longer takes your key, so I can't keep an eye on it until there is a new one."}.get(s["down"], f"{c['called']} looks different now, and I can't read it until I have learnt it again.")
    say = lambda k, d: " and ".join(f"{n} {w}" for n, w in zip(d, ("new", "changed", "gone")) if n) + ("" if k == "new" else f" under {k.replace('-', ' ')}")
    news = [say(k, d) for k, d in (s.get("news") or {}).items()] if time.time() - s.get("at", 0) < 86400 else []
    return f"Something changed at {c['called']}: {', '.join(news)}." if news else ""


# ---- the commands

class Connections:
    name, process, title_re, selectors_file = "connect", None, None, ""

    def running(self):
        return True

    def window(self, launch=True, timeout=None):
        return None

    def selectors(self):
        return {}


class Cli(K.Cli):
    def _builtins(self):
        @self.command("commands", "every command, its arguments and whether it is read-only", safe=True, launch=False, example=[])
        def _commands(a):
            return [{"name": n, "help": c["help"], "args": [x[0] for x in c["args"]], "safe": c["safe"]} for n, c in self.cmds.items()]


cli, NAME = Cli(Connections(), __file__, timeout=100), ("name", {})
gate = K.Confirm("connect")


def example(name):
    e = _json(os.path.join(HERE, "examples", os.path.basename(name) + ".json"))
    if not e:
        raise AppError("there is no such example", "connect.py example", code=1)
    return e


def first_look(c):
    url, _, rows = page(c, "new", []) if (c.get("pages") or {}).get("new") else (c["at"], False, None)
    got = look(c, url, rows)
    return {"connected": c["name"], "first_look": {k: (v[:5] if isinstance(v, list) else v[:1500]) for k, v in got.items()}, "next": "say what you see there and ask whether it is the right account; then `set` what you will need again"}


@cli.command("list", "what is connected, and how the last look at each went", safe=True, launch=False)
def _list(a):
    m = _json(MARKS)
    return [{"name": c["name"], "called": c["called"], "way": c["way"], "site": urllib.parse.urlparse(c["at"]).netloc, "pages": sorted(c.get("pages") or {}), "catchup": bool(c.get("catchup")), "tell": bool(c.get("tell")),
             "last": (m.get(c["name"]) or {}).get("state", "never looked at"), **({"note": c["note"]} if c.get("note") else {})} for c in every()] + [{"name": n, "called": n, "way": "?", "last": "cannot be opened on this PC"} for n in names() if n not in [c["name"] for c in every()]]


@cli.command("example", "the worked examples, or one of them whole", safe=True, launch=False, args=[("which", {"nargs": "?", "default": ""})])
def _example(a):
    return example(a.which) if a.which else {f[:-5]: example(f[:-5])["about"] for f in sorted(os.listdir(os.path.join(HERE, "examples")))}


@cli.command("add", "connect something: the person's part by hand, then a first look", launch=False, timeout=900,
             args=[NAME, ("--way", {"default": ""}), ("--at", {"default": ""}), ("--like", {"default": ""}), ("--called", {"default": ""}), *(x for w in WAYS.values() for x in w.takes)])
def _add(a):
    if ALONE:
        on_their_word()
    if not P.BRAIN_SETS:
        raise AppError("connections need the brain: they are kept in its locked part", code=1)
    a.name = re.sub(r"[^a-z0-9]+", "-", a.name.lower()).strip("-")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", a.name) or a.name in names():
        raise AppError("a name of small letters, digits and -, that is not taken", "connected: " + (", ".join(names()) or "nothing yet"), code=1)
    try:
        kept = json.loads(locked.get(OFFER))
    except (ValueError, OSError):
        kept = {"c": {}, "at": 0}
    bare = not (a.way or a.at or a.like)
    if bare and (kept["c"].get("name") != a.name or time.time() - kept["at"] > 900):
        raise AppError("connect what, and where?", "add NAME --way WAY --at ADDRESS", code=1)
    like = example(a.like) if a.like else {}
    if bare:
        on_their_word(since=kept["at"], reads=False)
        return _by_hand(kept["c"])
    c = {"name": a.name, "way": a.way or like.get("way"), "at": address(a.at or like.get("at") or ""), "called": a.called or like.get("called") or a.name}
    if c["way"] not in WAYS:
        raise AppError("which way?", "; ".join(f"{k}: {w.WHEN}" for k, w in WAYS.items()), code=1)
    c.update({k: getattr(a, k) or like.get(k, "") for k in (f.lstrip("-").replace("-", "_") for f, _ in WAYS[c["way"]].takes)})
    taught(c, {k: like[k] for k in TAUGHT if k in like})
    return offered(c)


def _by_hand(c):
    try:
        WAYS[c["way"]].setup(c)
    except Down as e:
        raise AppError(str(e), "say so, and leave it unless they want to try again" if e.state == "refused" else None, code=1) from None
    try:
        got = first_look(c)
    except Fault as e:
        if e.state in ("signed_out", "refused", "window_open"):
            if c["name"] not in names() and e.state != "window_open":
                WAYS[c["way"]].forget(c)
                mark(c, None)
                offered(c)
                e.hint = ("nothing was kept. " + getattr(WAYS[c["way"]], "FAILED", "") + f"Say what you saw and ask whether they want to try once more: on their yes connect.py add {c['name']}")
            raise
        # (their part is done and is not thrown away: only the page looked at was not the right one)
        got = {"connected": c["name"], "first_look": str(e), "next": "their part is kept: look at a /path there until you see something, `set` its pages, then ask whether it is the right account"}
    keep(c)
    return got


@cli.command("again", "the person's part once more: a sign-in that ran out, a new key", launch=False, timeout=900, args=[NAME])
def _again(a):
    c = load(a.name)
    on_their_word(reads=False)               # (it opens what they connected themselves, and nothing else)
    return _by_hand(c)


@cli.command("look", "a page of it: new, find WORDS, open ID, another it was taught, or a /path. --source: the page as it is built, to teach rows", safe=True, launch=False,
             args=[NAME, ("what", {"nargs": "?", "default": "new"}), ("words", {"nargs": "*"}), ("--source", {"action": "store_true"})])
def _look(a):
    c = load(a.name)
    url, _, rows = page(c, a.what, a.words)
    got = look(c, url, None if a.source else rows, a.source, main=a.what == "new")
    if "rows" in got:
        if c.get("tell") and not ALONE and a.what in watched(c):           # (they hear it now: it is not told a second time)
            _told(c["name"], lambda s: {**s, "pages": {**(s.get("pages") or {}), a.what: {r["id"]: _print(r) for r in got["rows"] if r.get("id")}}, "news": {k: v for k, v in (s.get("news") or {}).items() if k != a.what}})
        if "open" in (c.get("pages") or {}):
            got["answer"] = "from these. `open` only when they want the whole of it: there it may then count as read"
    return got


@cli.command("set", "teach it: its pages, its rows, whether it belongs in the catch-up, a note", launch=False, args=[NAME, ("file", {"help": "a JSON file"})])
def _set(a):
    if ALONE:
        raise AppError("nobody is there for it", code=1)
    c, new = load(a.name), P.read_json(a.file, None)
    if not isinstance(new, dict):
        raise AppError("that file holds no JSON object", "an example: connect.py example", code=1)
    held = {}
    if new.get("note"):                      # (it is read back in every talk: not the words of a page)
        import guard_trust
        if [x for x in guard_trust.read_since() if not x.startswith("connect")]:
            new.pop("note")
            held = {"note": "not kept yet, for you just read what others wrote: `set` it alone once they have spoken again"}
    c = taught(c, new)
    url, _, rows = page(c, "new", []) if (c.get("pages") or {}).get("new") else (None, None, None)
    got = look(c, url, rows) if url else {}
    keep(c)
    if new.get("catchup"):
        held["tell_them"] = "what is new there is part of their catch-ups from now on"
    if new.get("tell"):
        compare(c)
        held["tell_them"] = "you look there every hour of the day and say by yourself when something is new, changed or gone under " + ", ".join(watched(c)) + ". That is all of it: build nothing for it"
        text = [k for k, v in c["pages"].items() if "{" not in (v if isinstance(v, str) else v["at"]) and k not in watched(c)]
        held.update({"not_watched": f"{', '.join(text)}: give them rows if they are to be told of those too"} if text else {})
    return {"taught": sorted(new), **held, **({"it_reads_now": got["rows"][:5]} if "rows" in got else {})}


def _aloud(x):
    """a body in words: every field by its name, without the signs of a program"""
    if isinstance(x, dict):
        return ", ".join(f"{k.replace('_', ' ')} " + (f'"{v}"' if isinstance(v, str) else _aloud(v)) for k, v in x.items())
    if isinstance(x, list):
        return " and ".join(_aloud(v) for v in x)
    return {True: "yes", False: "no", None: "nothing"}.get(x, str(x)) if isinstance(x, bool) or x is None else str(x)


def _short(x):
    """every field by its name, and of a long one how it begins: nothing of it goes unsaid"""
    if isinstance(x, dict):
        return {k: _short(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_short(v) for v in x]
    return x if not isinstance(x, str) or len(x) < 90 else f"{x[:80]}... ({len(x)} characters)"


@cli.command("send", "what changes something there: the app asks them first (a key only)", launch=False,
             args=[NAME, ("method", {"nargs": "?"}), ("path", {"nargs": "?"}), ("--json", {"default": ""}), ("--confirm", {"default": ""})])
def _send(a):
    c = load(a.name)
    way = WAYS[c["way"]]
    if not hasattr(way, "send"):
        raise AppError("that way only looks", "where something must be done there: a key, a connector, or their own browser", code=1)
    if ALONE:
        raise AppError("nobody is there to say yes", "prepare it, and say in your result that it needs their yes", code=1)
    if a.confirm:
        w = gate.take(a.confirm)
        if w["name"] != c["name"]:
            raise AppError("that yes was for another connection", code=1)
        try:
            return way.send(c, w["method"], w["url"], w["body"])
        except Down as e:
            raise AppError(str(e), "say so; do not send it a second time without asking: it may have arrived", code=1) from None
    a.path = re.sub(r"^[A-Za-z]:[\\/](?:[^\\/]+[\\/])*?Git[\\/]", "/", str(a.path or ""))
    if a.method not in ("GET", "POST", "PUT", "PATCH", "DELETE") or not a.path.startswith("/"):
        raise AppError("send NAME METHOD /path [--json FILE.json]", code=1)
    body = P.read_json(a.json, None) if a.json else None
    if a.json and body is None:
        raise AppError("that file holds no JSON", code=1)
    url = urllib.parse.urljoin(c["at"], a.path)
    if urllib.parse.urlparse(url)[:2] != urllib.parse.urlparse(c["at"])[:2]:
        raise AppError("that is another site", code=1)
    said = json.dumps(_short(body), ensure_ascii=False) if body is not None else ""
    if len(said) > 900:
        raise AppError("that is too much for one question", "send it in parts they can hear, or let them do it there", code=1)
    u = urllib.parse.urlparse(url)
    what = " ".join(urllib.parse.unquote(x) for x in u.path.removeprefix(urllib.parse.urlparse(c["at"]).path).split("/") if x and not re.fullmatch(r"api|v\d+", x)) + (f" ({urllib.parse.unquote_plus(u.query)})" if u.query else "")
    to = next((str(body[k]) for k in ("to", "recipient", "recipients", "email", "chat", "channel") if isinstance(body, dict) and isinstance(body.get(k), (str, int))), "")
    # (a message by its person, so that "yes, send it" is the answer to it; in words, for it is said aloud: what it is in the service's own is in "exactly")
    do = {"do": "send", "to": to} if a.method == "POST" and to else {"do": f"{a.method} at {c['called']}"}
    rest = [k for k in body if k not in ("to", "recipient")] if isinstance(body, dict) else []
    plain = a.method == "POST" and to and len(rest) == 1 and isinstance(body[rest[0]], str) and not u.query
    return {**gate.prepare({**do, "name": c["name"], "method": a.method, "url": url, "body": body},
                        ask=f'Send {to} at {c["called"]}: "{_short(body[rest[0]])}"?' if plain else {"GET": "Run", "POST": "Send", "DELETE": "Delete"}.get(a.method, "Change") + f" this at {c['called']}, {what}" + (f": {_aloud(_short(body))}" if body is not None else "") + "?",
                        command=f"connect.py send {c['name']}"), "exactly": f"{a.method} {url} {said}"}


@cli.command("drop", "take a connection away, with its key or sign-in", launch=False, args=[NAME])
def _drop(a):
    on_their_word()
    try:
        c = load(a.name)
    except AppError:
        if a.name not in names():
            raise
        c = {"name": a.name, "way": "browser"}              # (it cannot be opened: what may lie beside it goes too)
    WAYS[c["way"]].forget(c)
    locked.drop("connect-" + c["name"])
    locked.put(NAMES, "\n".join(n for n in names() if n != c["name"]))
    mark(c, None)
    return {"gone": c["name"], "say": ("It is gone here. " + getattr(WAYS[c["way"]], "LEFT", "")).strip()}


@cli.command("catchup", "what is new in all that belong in their catch-ups (the app asks this)", safe=True, launch=False, timeout=55)
def _catchup(a):
    mine = [c for c in every() if c.get("catchup")]

    def one(c):
        try:
            return c, *new_in(c), ""
        except Exception as e:               # (one that fails costs the others nothing)
            return c, None, [], str(e) if isinstance(e, AppError) else type(e).__name__
    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(one, mine))
    seen = _json(SEEN)
    _write(SEEN, {**{k: v for k, v in seen.items() if k in names()}, **{c["name"]: now for c, now, _, _ in got if now is not None}})
    return {"items": [r for _, _, rows, _ in got for r in rows], "down": [{"name": c["name"], "in": c["called"], "why": why} for c, _, _, why in got if why]}


@cli.command("news", "what changed where they want to be told of it (the app asks this now and then). --look: looks there first", safe=True, launch=False, timeout=170, args=[("--look", {"action": "store_true"})])
def _news(a):
    mine = [c for c in every() if c.get("tell")]
    if a.look:
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(compare, mine))
    told = _json(TOLD)
    for c in mine:
        if line(c, told.get(c["name"]) or {}):
            print(line(c, told[c["name"]]), flush=True)
    if not a.look and any(time.time() - (told.get(c["name"]) or {}).get("looked", 0) > 3300 for c in mine):
        # (a look takes longer than the app waits for a sentence: it goes on by itself, and is told the next time)
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "news", "--look"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    os._exit(0)                              # (a sentence for the app, or nothing: no answer of a program behind it)


@cli.command("try", "how a service can be reached: what stands at its address and its usual help pages, seen by nobody in particular", safe=True, launch=False, args=[("at", {})])
def _try(a):
    import html
    import urllib.request
    at = urllib.parse.urlparse(address(a.at))._replace(path="/").geturl()           # (the host alone: an address may carry something)

    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, url):
            return super().redirect_request(req, fp, code, msg, headers, url) if urllib.parse.urlparse(url)[:2] == urllib.parse.urlparse(at)[:2] else None
    web = urllib.request.build_opener(Stay, urllib.request.ProxyHandler({}))

    def one(p):
        try:
            with web.open(urllib.request.Request(at + p, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r:
                t = r.read(200_000).decode("utf-8", "replace")
                signs = bool(re.search(r"(?i)type=[\"']?password", t))
                t = html.unescape(re.sub(r"\s+", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>|<[^>]+>", " ", t))).strip()
                return "/" + p, ("asks to sign in: " if signs else "") + t[:900]
        except urllib.error.HTTPError as e:
            return "/" + p, f"{e.code}"
        except Exception as e:
            return "/" + p, f"no answer ({type(e).__name__})"
    with ThreadPoolExecutor(4) as pool:
        got = dict(pool.map(one, ("", "help", "docs", "api", "developers", "developer", "openapi.json")))
    try:
        import guard_trust
        guard_trust.note("Bash", {"command": "connect.py look"})
    except Exception:
        pass
    seen, out = {}, {}
    for p, t in got.items():
        if not re.fullmatch(r"404|410", t) and t not in seen.values():
            seen[p] = out[p] = t
    return {"at": at, "pages": out, "next": "a page of theirs on keys or an API: the way `key`. Else the way `browser`. Not clear: search the web for its name and API"}


def how():
    """what he reads before he connects something: this, the ways, and what the harness he runs on says of its connectors"""
    with open(os.path.join(HERE, "how.md"), encoding="utf-8") as f:
        text = f.read()
    h = re.sub(r"[^\w-]", "", str(P.settings().get("harness") or "claude-code"))
    try:
        with open(os.path.join(P.MODELS, h, "connect.md"), encoding="utf-8") as f:
            own = f.read().strip().replace("{CONNECTORS}", P.fwd(os.path.join(P.MODELS, h, "connectors.py")))
    except OSError:
        own = "what you run on now takes none: another way."
    at = _list(None) if P.BRAIN_SETS else []
    return ("CONNECTED: " + ("; ".join(f"{x['name']} ({x['called']}, {x['way']}, last look: {x['last']})" for x in at) or "nothing yet") + "\n\nWAYS, the first that fits:\n- connector: " + own
            + "".join(f"\n- {k}: {WAYS[k].WHEN}. What they do: {WAYS[k].HAND}" + "".join(f" [{f} {o.get('help', '')}]" for f, o in WAYS[k].takes) for k in sorted(WAYS, reverse=True)) + "\n\n" + text)


if len(sys.argv) < 2:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(how())
    sys.stdout.flush()
    os._exit(0)                              # (whoever loads this file by a back door gets the words, and nothing that opens a key)
else:
    cli.run()
