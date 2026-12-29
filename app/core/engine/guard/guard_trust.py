"""What a turn has read from outside, and what it may then do without a word from the person (used by guard.py and
guard_send.py).

No model tells a command from data reliably: a line in a web page, a mail or a shared file can ask for anything. So
the protection is in what a turn is able to do once it has read such a thing, not in what it is told. The guard sees
every call that reads from outside, on every harness, and notes it here: where and when, never what was read. A turn
that has such a note since the person last spoke is a turn that read outside, and in it whatever lasts or leaves
waits for their word:

  - a write to what shapes him for good (profile, character, instructions, skills, abilities, schedule, settings),
    with the edit tools or from a command;
  - starting or finishing a change to the product;
  - a command that calls an address which carries something along (a query, or a part worked out when it runs).

(19 Dec 2026. Before, one harness knew this from its own transcript, only a mail or a chat counted, and only the edit
tools were held: engine/guard/guard_wall.py, which is still asked where a transcript is handed over.)

A run nobody attends notes nothing: it reads for itself and has rules of its own (guard_unattended, the wall). A
helper's reading comes back into the conversation when its report does, which may be after the person spoke again,
so it counts for a while whatever was said since.

note(tool, inp, helper)   note the call if it reads from outside; returns what was noted, or ''
outside(tool, inp)        what a call reads from outside ('' if nothing)
read_since()              what was read from outside in this turn, as short names
lasting(cmd)              what a command would do that lasts or leaves ('' if nothing): asked only in such a turn"""
import json, os, re, time
import notskynet_paths as P  # noqa: E402

KEEP = 20                 # notes kept
HELPER_FOR = 600          # seconds a helper's reading counts, whatever the person said since
OLD = 6 * 3600            # a note older than this is of no turn still open

LOCAL = re.compile(r"(?i)^(?:127\.\d+\.\d+\.\d+|localhost|\[?::1\]?|0\.0\.0\.0)$")
URL = re.compile(r"(?i)\bhttps?://([^\s/\"'?#:@]+(?:\.[^\s/\"'?#:@]+)*)(?::\d+)?([^\s\"'<>|;]*)")
NET = re.compile(r"(?i)\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)(?:\.exe)?\b")
# his own tools that bring in what others wrote: the message and mail CLIs, the web abilities
OWN_READS = re.compile(r"(?i)\b(?:whatsapp|telegram|discord|signal|messenger|mail|inbox)\w*\.py[\"']?\s+(?:read|unread|peek|find|starred|chat|chats|messages|show|list|inbox|open)\b"
                       r"|[\\/]abilities[\\/]web[\\/]\w+\.py\b|\bagenda\.py[\"']?\s+refresh\b")
# a connector's tool that looks: by the words of its name (the same words the lock for what goes out reads)
LOOKS = {"get", "list", "search", "read", "query", "find", "fetch", "suggest", "preview", "resolve", "download", "answer", "details", "info",
         "navigate", "page", "text", "snapshot", "screenshot", "open", "view", "threads", "messages", "content", "export"}


def _file():
    return os.path.join(P.STATE, "outside.json")


def _host(url):
    m = URL.search(str(url or ""))
    return m.group(1).lower() if m else ""


def outside(tool, inp):
    tool, inp = str(tool or ""), inp if isinstance(inp, dict) else {}
    if tool == "WebFetch":
        h = _host(inp.get("url"))
        return "" if h and LOCAL.match(h) else "a page from " + (h or "the web")[:60]
    if tool == "WebSearch":
        return "a web search"
    if tool.startswith("mcp__"):
        name = tool.split("__")[-1].lower()
        return name[:60] if set(re.split(r"[_\-]", name)) & LOOKS else ""
    if tool in ("Bash", "PowerShell", "Monitor"):
        cmd = str(inp.get("command") or "")
        m = OWN_READS.search(cmd)
        if m:
            return re.split(r"[\\/]", m.group(0).split(".py")[0])[-1][:40]
        if NET.search(cmd):
            hosts = [h.lower() for h, _ in URL.findall(cmd) if not LOCAL.match(h)]
            if hosts:
                return "a page from " + hosts[0][:60]
    return ""


def _load():
    """the notes, newest last; None when the record cannot be read back"""
    try:
        with open(_file(), encoding="utf-8") as f:
            v = json.load(f)
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    if not isinstance(v, list) or not all(isinstance(x, dict) and isinstance(x.get("at"), (int, float)) for x in v):
        return None
    return v


def note(tool, inp, helper=False):
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        return ""
    what = outside(tool, inp)
    if not what:
        return ""
    now = time.time()
    kept = [x for x in (_load() or []) if now - x["at"] < OLD][-(KEEP - 1):]
    kept.append({"at": now, "what": what, "helper": bool(helper)})
    f = _file()
    os.makedirs(os.path.dirname(f), exist_ok=True)
    tmp = f"{f}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(kept, fh, ensure_ascii=False)
    os.replace(tmp, f)
    return what


def _spoke_at(since):
    """when the person last spoke after `since` (epoch seconds), or 0: their own signed words (engine/guard/consent.py)"""
    import consent
    turns = consent.user_turns_since(since)
    return float(turns[-1].get("t") or 0) if turns else 0.0


def read_since(now=None):
    now = now if now is not None else time.time()
    notes = _load()
    if notes is None:
        # (what cannot be read back is taken as something read: a record that broke is not a check switched off.
        # Their next words after it broke open a clean turn again.)
        try:
            at = os.path.getmtime(_file())
        except OSError:
            at = now
        return [] if _spoke_at(at) else ["something the record could not give back"]
    notes = [x for x in notes if now - x["at"] < OLD]
    if not notes:
        return []
    spoke = _spoke_at(min(x["at"] for x in notes))
    found = []
    for x in notes:
        if x["at"] > spoke or (x.get("helper") and now - x["at"] < HELPER_FOR):
            w = str(x.get("what") or "something")
            found.append(w + " (by a helper)" if x.get("helper") else w)
    return sorted(set(found))


STANDING_CMD = re.compile(r"(?i)[\\/](?:profile|persona|instructions|duties|routines|brain)\.md\b|[\\/]skills[\\/]|[\\/]abilities[\\/]|[\\/]schedule\.json\b|[\\/]settings\.json\b")
CHANGE = re.compile(r"(?i)\bchange\.py[\"']?\s+(?:start|finish)\b")
CARRIES = re.compile(r"\?[^\s\"']*=|\$\(|`|\$\{?\w|%\w+%")


def lasting(cmd, helper=False):
    """What this command would do that lasts or leaves. A helper cannot ask, and looking things up is its work: only
    what lasts is asked of it."""
    import guard_wall as GW
    cmd = str(cmd or "")
    if GW.writes_memory(cmd) and (STANDING_CMD.search(cmd.replace("\\\\", "\\")) or GW.shared_standing(cmd.replace("\\\\", "\\"))):
        return "change your standing memory"
    if CHANGE.search(cmd):
        return "change the product"
    if not helper and NET.search(cmd):
        for h, rest in URL.findall(cmd):
            if not LOCAL.match(h) and CARRIES.search(rest):
                return "carry something out in an address"
    return ""
