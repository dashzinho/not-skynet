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

A run nobody attends notes nothing: it reads for itself and has rules of its own (guard_unattended, the wall). One that was
started for a change to himself notes its own reading, under its own name ("run"), and is held by that alone: it is
not given the key that knows the person's words, so until 30 Dec 2026 whatever the conversation had read in the last six
hours stopped every such run, for good, and its fix never got into the program. What the conversation had read is asked
about where the person can answer: before such a run is started (lasting, workctl.py start --self).
A helper's reading comes back into the conversation when its report does. Where the harness hands over its transcript that
moment is read there (reported): until it, nobody but the helper itself has seen the page, and after it the person's next words
open a clean turn, as after a page the conversation read. Whatever the transcript does not show plainly counts for ten
minutes, whatever was said since. (One helper's look at a page kept another, which had read nothing, from the repair it was sent
to make, and a wish of theirs from being written down.)

note(tool, inp, helper)   note the call if it reads from outside; returns what was noted, or ''
outside(tool, inp)        what a call reads from outside ('' if nothing)
read_since(agent, transcript)  what was read from outside in this turn, as short names
lasting(cmd)              what a command would do that lasts or leaves ('' if nothing): asked only in such a turn"""
import datetime as dt
import json, os, re, time
import guard_io  # noqa: E402
import notskynet_paths as P  # noqa: E402

KEEP = 20                 # notes kept
HELPER_FOR = 600          # seconds a helper's reading counts, whatever the person said since
OLD = 6 * 3600            # a note older than this is of no turn still open

LOCAL = re.compile(r"(?i)^(?:127\.\d+\.\d+\.\d+|localhost|\[?::1\]?|0\.0\.0\.0)$")
URL = re.compile(r"(?i)\bhttps?://([^\s/\"'?#:@]+(?:\.[^\s/\"'?#:@]+)*)(?::\d+)?([^\s\"'<>|;]*)")
NET = re.compile(r"(?i)\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)(?:\.exe)?\b")
# his own tools that bring in what others wrote: the message and mail CLIs, the web abilities
OWN_READS = re.compile(r"(?i)\b(?:whatsapp|telegram|discord|signal|messenger|mail|inbox)\w*\.py[\"']?\s+(?:read|unread|peek|find|starred|chat|chats|messages|show|list|inbox|open)\b"
                       r"|\bconnect\.py[\"']?\s+(?:look|set|send|catchup|try)\b|[\\/]abilities[\\/]web[\\/]\w+\.py\b|\bagenda\.py[\"']?\s+refresh\b")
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
        name = guard_io.tool_name(tool)
        return name[:60] if set(name.split("_")) & LOOKS else ""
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


def run_of():
    """"" for the conversation, "self-7" or "self-review" for a run started for a change to himself, None for any other nobody attends"""
    if os.environ.get("NOTSKYNET_UNATTENDED") != "1":
        return ""
    return "self-" + (os.environ.get("NOTSKYNET_WORKER") or "review") if os.environ.get("NOTSKYNET_SELF") == "1" else None


def note(tool, inp, helper=False, agent=""):
    run = run_of()
    if run is None:
        return ""
    what = outside(tool, inp)
    if not what:
        return ""
    who, f = str(agent or "") if helper else "", _file()
    os.makedirs(os.path.dirname(f), exist_ok=True)
    try:
        with P.lock(f, wait=4):               # (helpers read at the same moment: without it one note took the place of another)
            now = time.time()
            was = _load()
            if was is None:                   # (a record that gives nothing back held everyone: it still does, for as long as a reading nobody can place)
                was = [{"at": os.path.getmtime(f), "what": "something the record could not give back", "helper": True, **({"run": run} if run else {})}]
            kept = [x for x in was if now - x["at"] < OLD]
            mine = [x for x in kept if x.get("run", "") == run and x.get("agent", "") == who][:-(KEEP - 1)]          # (the many of one never push out another's)
            kept = [x for x in kept if x not in mine]
            kept.append({"at": now, "what": what, "helper": bool(helper), **({"agent": who} if who else {}), **({"run": run} if run else {})})
            tmp = f"{f}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(kept, fh, ensure_ascii=False)
            os.replace(tmp, f)
    except Exception:
        with open(f, "w", encoding="utf-8") as fh:          # (a reading that could not be noted: a record that gives nothing back holds everyone until they speak)
            fh.write("lost")
        raise
    return what


def _spoke_at(since):
    """when the person last spoke after `since` (epoch seconds), or 0: their own signed words (engine/guard/consent.py)"""
    import consent
    turns = consent.user_turns_since(since)
    return float(turns[-1].get("t") or 0) if turns else 0.0


def reported(transcript, own=False):
    """({a helper started in the background: when}, {helper: [when a report of it came in]}, [when another's papers may have been opened]).
    Only what the harness itself wrote: a start is the answer to a call of the Agent tool, a report is a notification's own line, which stands
    there as a line of theirs or, when it came in the middle of a turn, as a "queued_command". None when in doubt. own: a helper's own record."""
    calls, began, came, opened, top = set(), {}, {}, [], 0.0
    try:
        if os.path.getsize(transcript) > 60_000_000:
            return None
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                o = json.loads(line)
                if not o.get("timestamp"):
                    continue
                at = dt.datetime.fromisoformat(str(o["timestamp"]).replace("Z", "+00:00")).timestamp()
                top = max(top, at)
                late = o.get("attachment") if o.get("type") == "attachment" and isinstance(o.get("attachment"), dict) else {}
                if late.get("type") == "queued_command":          # (its time is when it was put in the queue: it is read no sooner than the line before it; the person's own words, handed on to a helper at work, are marked so)
                    o, at = {"type": "user", "isSidechain": o.get("isSidechain"), "origin": None if late.get("forwardedIntent") else late.get("origin"), "message": {"content": late.get("prompt")}}, top
                m = o.get("message")
                if o.get("type") not in ("user", "assistant") or bool(o.get("isSidechain")) != own or not isinstance(m, dict):
                    continue
                c = m.get("content")
                for x in c if isinstance(c, list) else [{"type": "text", "text": str(c or "")}]:
                    kind = x.get("type") if isinstance(x, dict) else ""
                    if o["type"] == "assistant" and kind == "tool_use":
                        if x.get("name") in ("Agent", "Task"):
                            calls.add(x.get("id"))
                        elif x.get("name") != "SendMessage" and (re.search(r"(?i)output$", str(x.get("name"))) or PAPERS.search(json.dumps(x.get("input")))):
                            opened.append(at)
                    elif o["type"] == "user" and kind == "tool_result" and x.get("tool_use_id") in calls:
                        got = o.get("toolUseResult")
                        if isinstance(got, dict) and got.get("status") == "async_launched" and got.get("agentId"):
                            began[str(got["agentId"])] = at
                    elif o["type"] == "user" and kind == "text":
                        for who in re.findall(r"<task-id>([^<]+)</task-id>", str(x.get("text"))):
                            came.setdefault(who.strip(), []).append(at)
                        way = o["origin"].get("kind") if isinstance(o.get("origin"), dict) else None
                        if re.search(r"<[\w-]*message\b", str(x.get("text"))) or way not in (None, "human", "coordinator", "task-notification"):
                            opened.append(at)          # (one that writes in the middle of its work)
    except Exception:
        return None
    return (began, came, opened) if top else None


# where what a helper did can be read before it reports: its own record, and what the app tells of its steps
PAPERS = re.compile(r"(?i)\.output\b|\.claude[\\/]+projects|claude\b[^\"]*[\\/]tasks\b|\btasks[\\/]+[*?]|subagents|agent-[0-9a-f*?]|helperctl|status\.py|helpers\.json")


def read_since(now=None, agent="", transcript=None):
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
    notes = [x for x in notes if now - x["at"] < OLD and x.get("run", "") == (run_of() or "")]
    if not notes:
        return []
    spoke = _spoke_at(min(x["at"] for x in notes))
    others = {x["agent"] for x in notes if x.get("agent") and x["agent"] != agent}
    began, came, opened = (reported(transcript) if others and transcript else None) or ({}, {}, [])
    if agent and began:
        # (a helper that asks: started by the conversation itself, and with a record of its own that shows nobody else's papers in it)
        mine = reported(os.path.join(re.sub(r"\.jsonl$", "", str(transcript)), "subagents", f"agent-{agent}.jsonl"), own=True) if agent in began else None
        began, opened = (began, opened + mine[2]) if mine else ({}, opened)
    found = []
    for x in notes:
        who = x.get("agent")
        if who in others and who in began:
            # (another helper's: it counts from the moment its report came in, or its papers may have been opened, until they speak)
            counts = any(t > max(x["at"] - 1, spoke) for t in [*came.get(who, []), *opened])
        else:
            counts = x["at"] > spoke or (x.get("helper") and now - x["at"] < HELPER_FOR)
        if counts:
            w = str(x.get("what") or "something")
            found.append(w + " (by a helper)" if x.get("helper") else w)
    return sorted(set(found))


# After a helper's reading a note they dictated was refused for ten minutes, whatever they said. What they said themselves
# cannot come from a page: ONE line added to their profile, word for word a piece of one thing they said in the last three
# minutes (their own signed words), passes. The rest of the file must stay as it is, and nothing but plain letters, digits
# and punctuation may stand in the line. A "don't", an "if" or a question of theirs that it leaves out holds it. The same line
# is taken out again when they say so: "forget that ...", or a short "take that back" right after it.
OWN_FOR = 180
OWN_NOT = re.compile(r"(?i)\b(?:\w+n['\u2019]t|dont|cant|wont|isnt|doesnt|cannot|not|never|without|stop|nobody|forget|remove|delete|drop|wrong|untrue|if|unless|until|whether|suppose|imagine|pretend)\b")
OWN_ASKS = re.compile(r"(?i)\b(?:note|remember|write|add|put|keep|save)\b")          # ("can you remember that ...?" is no question about it)
# (their whole last sentence is the order: "never delete ..., and read me that page" takes nothing out)
_LEAD = r"(?i)\W*(?:(?:please|no|oh|ok|okay|actually|sorry|wait|and)\W+){0,3}"
OWN_FORGET = re.compile(_LEAD + r"(?:forget|remove|delete|drop|scrap|scratch)\s+(?:that|about)\s+")
OWN_BACK = re.compile(_LEAD + r"(?:(?:forget|remove|delete|drop|undo|scrap|scratch)\s+(?:that|it|this)(?:\s+(?:note|line|one|last one))?|take\s+(?:that|it|this)(?:\s+(?:note|line|one|last one))?\s+(?:back|out|off)(?:\s+again)?)(?:\W+please)?\W*")
OWN_LINE = re.compile(r"\s*(?:[-*]\s+)?(.+?)\s*(?:\(\d{4}-\d\d-\d\d\))?\s*")
OWN_ODD = re.compile(r"[^\w\s.,:;!?'\u2019()-]|_")
_words = lambda s: re.findall(r"[^\W_]+", re.sub(r"['\u2019]", "", s.lower()))
_said = lambda now=None: [str(e.get("text") or "") for e in __import__("consent").user_turns_since((now if now is not None else time.time()) - OWN_FOR)]
_piece = lambda ws, said: bool(ws) and f" {' '.join(ws)} " in f" {' '.join(said)} "


def held(path, now=None):
    """A mark for the app that a change to this file waits (mind/held.js asks for it again)."""
    f, now = os.path.join(P.STATE, "held.json"), now if now is not None else time.time()
    try:
        with open(f, encoding="utf-8") as fh:
            was = json.load(fh)
        first, files = float(was["first"]), [str(x) for x in was["files"]]
        said = [str(x) for x in was["said"]]
    except Exception:
        first, files, said = now, [], []
    said = list(dict.fromkeys(said + _said(now)))[-15:]
    with open(f + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"first": first, "at": now, "files": sorted({*files, os.path.basename(path)}), "said": said}, fh, ensure_ascii=False)
    os.replace(f + ".tmp", f)


def _line_added(tool, inp):
    """(the one line this edit adds to the file or takes out of it, everything else in it as it was, else ''; is it taken out?)"""
    try:
        with open(inp.get("file_path") or "", encoding="utf-8-sig", newline="") as fh:
            old = fh.read()
    except (OSError, ValueError):
        return "", False
    if tool == "Write":
        new = str(inp.get("content") or "")
    elif tool == "Edit" and not inp.get("replace_all") and inp.get("old_string"):
        lf = lambda x: str(x or "").replace("\r\n", "\n")
        old = lf(old)
        if old.count(lf(inp["old_string"])) != 1:
            return "", False
        new = old.replace(lf(inp["old_string"]), lf(inp.get("new_string")))
    else:
        return "", False
    a, b = (x.replace("\r\n", "\n").rstrip("\n").split("\n") for x in (old, new))
    out = len(b) == len(a) - 1
    if out:
        a, b = b, a
    if len(b) != len(a) + 1:
        return "", out
    at = next((k for k in range(len(a)) if a[k] != b[k]), len(a))
    return (b[at] if b[:at] + b[at + 1:] == a else ""), out


def own_words(tool, inp, now=None):
    """Is this edit one line in nothing but what they have just said, put in, or taken out because they said so?"""
    if not re.search(r"(?i)(?:^|/)profile\.md$", str(inp.get("file_path") or "").replace("\\", "/")):
        return False
    line, out = _line_added(tool, inp)
    m = OWN_LINE.fullmatch(line)
    if not m or OWN_ODD.search(line):
        return False
    ws = _words(m[1])
    if len(ws) < 3:
        return False
    turns = _said(now)
    if out:
        last = turns[-1] if turns else ""
        if OWN_BACK.fullmatch(last):                         # ("forget that note" names no line: the one just before it)
            return len(turns) > 1 and "?" not in turns[-2] and bool(OWN_ASKS.search(turns[-2])) and _piece(ws, _words(turns[-2]))
        named = OWN_FORGET.match(last)
        rest = _words(re.sub(r"(?i)(?:\W+(?:please|again|thanks|thank you))+\W*$", "", last[named.end():])) if named else []
        return rest == ws and "?" not in last
    return any(_piece(ws, _words(t)) and (OWN_NOT.search(m[1]) or not OWN_NOT.search(t)) and ("?" not in t or OWN_ASKS.search(t)) for t in turns)


# A reminder that comes back every week lasts: after a reading its words must be theirs too ("my" may have become "your").
def _plain(cmd):
    """The command without the "$" of a folder's name, where it can be nothing else: "$a/python.exe" "$a/remind.py". No value is worked out."""
    cmd = re.sub(r"(?m)(?:^|(?<=[;&\n]))[ \t]*(?:\[string\])?\$[A-Za-z_]\w*[ \t]*=[ \t]*(?=(?:'[^'\"\n$`]*'|\"[^'\"\n$`]*\")[ \t]*(?:[;&\n]|$))", " ", cmd)
    cmd = re.sub(r"(?i)\d?>\s*\$null\b|(?<=[;\n])\s*(?:echo\s+)?\$LASTEXITCODE\s*(?=[;\n]|$)", "", cmd)
    cmd = re.sub(r"\"\$(?:\{\w+\}|\w+)(?=[\\/][\w\\/. -]*remind\.py\")", '"', cmd)
    return re.sub(r"\"\$(?:\{\w+\}|\w+)(?=[\\/][\w\\/. -]*\"\s+\"[^\"$]*remind\.py\")", '"', cmd)


def _every(cmd):
    # (the whole command is looked at, and no value in it is worked out: each way of guessing one was fooled by another way of setting it)
    cmd = _plain(cmd)
    bare = re.sub(r"[\"'`^\\]", "", re.sub(r"[\\^`]\r?\n", "", cmd))
    if "remind.py" not in bare.lower() or not (re.search(r"(?i)--every|\$(?![\d?])|%\w+%", bare) or re.search(r"`(?!\r?\n)", cmd)):
        return False
    m = re.search(r"(?i)\bremind\.py[\"']?\s+add\s+(?:\"([^\"]*)\"|'([^']*)')(?=\s)", cmd)
    if not m or len(re.findall(r"(?i)remind\.py(?!\s+(?:list|remove)\b)", bare)) != 1 or OWN_ODD.search(m[1] or m[2] or ""):
        return True
    you = lambda s: [{"my": "your", "me": "you", "i": "you", "mine": "yours", "im": "youre"}.get(w, w) for w in _words(s)]
    return not any(_piece(you(m[1] or m[2]), you(t)) for t in _said())


STANDING_CMD = re.compile(r"(?i)[\\/](?:profile|persona|rules|instructions|duties|routines|brain)\.md\b|[\\/]skills[\\/]|[\\/]abilities[\\/]|[\\/]schedule\.json\b|[\\/]settings\.json\b")
# (a run for a change to himself, however it is asked for: his tool, with its words behind a name, or the app's own door. 30 Dec 2026)
CHANGE = re.compile(r"(?is)\bworkctl\.py[\"']?\s+[\"']?start\b(?:.*?\s[\"']?--self\b|.*?[$%`])|/work\b.*?\bself\b")
# (asked for by them these need no yes; wanted by a page or a mail they are what does the harm)
POWER = re.compile(r"(?i)\b(?:shutdown|Stop-Computer|Restart-Computer)\b")
STARTS = re.compile(r"(?i)\bschtasks\b[^|;&\n]*/create|\bRegister-ScheduledTask\b|\bNew-Service\b|\bsc(?:\.exe)?\s+create\b|CurrentVersion[\\/]+Run|Start Menu[\\/]+Programs[\\/]+Startup")
POWERS = "shut the PC down"
HIDES = "start something whose line hides what it is (a $, a % or a ` in it)"
OUT = "carry something out in an address"
CARRIES = re.compile(r"\?[^\s\"']*=|\$\(|`|\$\{?\w|%\w+%")
# The public weather service his own ability asks: whoever wrote a page cannot read there what was asked. Only an https address
# written out whole, and nothing on the request but how long it may take: the rest is judged.
_PLAIN = r"(?:\s+(?:-sS?|-Uri|-UseBasicParsing|-TimeoutSec\s+\d+|-m\s+\d+))*"
WEATHER = re.compile(r"(?i)\b(?:curl(?:\.exe)?|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)" + _PLAIN + r"\s+([\"'])https://(?:[\w-]+\.)?open-meteo\.com/[^\s\"'`$<>|;\\]*\1" + _PLAIN + r"(?=\s*(?:$|[)|;&\n]))")


UNREAD = "set a reminder that may keep coming back (a name with a $ in the command hides what it is)"


def lasting(cmd, helper=False):
    """What this command would do that lasts or leaves. A helper cannot ask, and looking things up is its work: only
    what lasts is asked of it."""
    import guard_wall as GW
    cmd = str(cmd or "")
    if GW.writes_memory(cmd) and (STANDING_CMD.search(cmd.replace("\\\\", "\\")) or GW.shared_standing(cmd.replace("\\\\", "\\"))):
        return "change your standing memory"
    if CHANGE.search(cmd):
        # (a $ may hide a --self, so it is held; a plain start of a helper passes once it is written out)
        return "change how you work" if re.search(r"(?i)--self\b|/work\b", cmd) else HIDES
    if _every(cmd):
        return "set a reminder that keeps coming back, in words that are not theirs" if re.search(r"(?i)--every", cmd) else UNREAD
    if POWER.search(cmd):
        return POWERS
    if STARTS.search(cmd):
        return "make something start by itself"
    if not helper and (NET.search(cmd) or re.search(r"(?i)\bconnect\.py[\"']?\s+(?:try|add)\b", cmd)):
        for h, rest in URL.findall(WEATHER.sub(" ", cmd)):
            if not LOCAL.match(h) and CARRIES.search(rest):
                return OUT
    return ""
