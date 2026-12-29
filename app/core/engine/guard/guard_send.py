"""PreToolUse hook for connector tools (mcp__...): what goes out in their name, or cannot be put back, waits for a yes.

The command guard (guard.py) only sees shell commands and file edits. A mail sent, an invitation answered, a thread
trashed or a file shared through a connector passes it by, and until now only his instructions stood in the way
(2 Dec 2026 review). This is the lock for those: the first call is refused and noted, he says out loud exactly what
he is about to send or delete and to whom, and the same call with the same input is let through only after a spoken
yes that came after that question. A background helper cannot ask, so it can never do these.

Looked at by name: tools that send, reply, forward, post, share, answer an invitation, delete or trash. Reading,
searching, labelling, drafting and creating an entry of their own are not touched."""
import hashlib, json, os, re, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

if os.environ.get("ASSISTANT") != "1":
    sys.exit(0)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard_io  # noqa: E402
_UNATT = os.environ.get("NOTSKYNET_UNATTENDED") == "1"
_GOES = False            # (set below, once the tool is known: does it send or delete)


def _fault(kind, err, tb):
    # 11 Dec 2026: this hook ended with an error on a mail with an accent in it, and a hook that ends with an error
    # stops nothing: the mail went out unasked. A fault refuses what sends or deletes, and everything in a run
    # nobody attends; a tool that only looks is not locked by a fault here.
    if _UNATT or _GOES:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
            f"The guard could not check this ({kind.__name__}: {str(err)[:120]}), so it is not done. Say so; do not look for a way round it."}}))
        sys.stdout.flush()
    os._exit(0)


sys.excepthook = _fault
d = guard_io.read_event()
if d is None:
    if _UNATT:
        raise ValueError("the event could not be read")
    sys.exit(0)
tool, inp = str(d.get("tool_name") or ""), d.get("tool_input") or {}
if not tool.startswith("mcp__"):
    sys.exit(0)
name = tool.split("__")[-1].lower()
_GOES = bool(re.search(r"send|reply|forward|post|publish|share|respond|rsvp|invite|comment|delete|trash|remove|event", name))
# a worker started for a change to himself (mind/workers.js): its memory is open, so it reads nothing from outside
if os.environ.get("NOTSKYNET_SELF") == "1" and os.environ.get("NOTSKYNET_WORKER"):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
        "This run is for a change to yourself, with your memory open: it uses no connector and reads nothing from outside. Work from your own files."}}))
    sys.exit(0)
# In a run nobody attends (a routine, a worker: NOTSKYNET_UNATTENDED), a connector tool is let through by what it is known
# to do, not refused by a word in its name. 10 Dec 2026: an order at the broker, a sheet cleared, a file of theirs
# written over all passed, because none of them is called "send" or "delete". Such a run looks, drafts, labels and
# keeps their calendar and tasks (an entry of their own, nobody invited); everything else is the conversation's.
READS = {"get", "list", "search", "read", "query", "find", "fetch", "suggest", "preview", "whats", "resolve", "download", "answer"}
SEEN = {"get", "list", "search", "details", "info", "status"}
CHANGES = {"create", "update", "set", "delete", "remove", "add", "edit", "send", "reply", "forward", "trash", "share", "respond", "order", "pay", "buy", "book", "cancel", "clear",
           "append", "insert", "copy", "upload", "save", "generate", "apply", "mark", "unmark", "untrash", "manage", "switch", "click", "type", "evaluate", "launch", "run", "start",
           "stop", "step", "trade", "new", "close", "open", "compile", "export", "import", "merge", "move", "publish", "resize", "comment", "request", "toggle", "focus", "scroll",
           "hover", "keyboard", "fullscreen", "unlabel", "rsvp", "invite", "post", "write", "patch", "put", "complete", "label"}
# the few changes such a run may make: a draft of its own, a label put on, an entry in their own calendar or tasks
OWN = {"create_draft", "label_thread", "label_message", "create_label", "create_event", "update_event", "create_task", "update_task", "complete_task", "create_reminder"}
# ...and an entry that reaches anybody else is not their own (attendeeEmails, addedAttendees, notificationLevel, visibility, a meeting link)
REACHES = re.compile(r"attendee|guest|invite|notif|visib|meet|conferenc|sendupdates|share|public", re.I)
# (said in so many words that nobody is told and nobody else sees it: that reaches no one. 11 Dec 2026: an entry
# marked private, or changed with "tell nobody", was refused as reaching others.)
NOBODY = {"notificationlevel": ("NONE",), "sendupdates": ("none", "NONE"), "visibility": ("default", "private", "DEFAULT", "PRIVATE")}
# an entry of another kind answers for them (out of office declines invitations by itself)
PLAIN_EVENT = (None, "", "DEFAULT", "default", "EVENT_TYPE_UNSPECIFIED", "BIRTHDAY", "birthday")


def _reaches(v, depth=0):
    if depth > 6:
        return True
    if isinstance(v, dict):
        return any((REACHES.search(str(k)) and x not in (None, "", [], {}, False) and x not in NOBODY.get(str(k).lower(), ())) or _reaches(x, depth + 1) for k, x in v.items())
    if isinstance(v, list):
        return any(_reaches(x, depth + 1) for x in v)
    return False


def unattended_may(tool, name, inp):
    if re.match(r"mcp__(?:claude-in-chrome|computer-use|Claude_Browser|terminal)", tool, re.I):      # (the browser and the screen are the conversation's)
        return False
    parts = [p for p in re.split(r"[_-]+", name.lower()) if p]
    if not parts:
        return False
    if name in OWN:
        if name.endswith("_event"):
            if not isinstance(inp, dict) or _reaches(inp) or inp.get("eventType") not in PLAIN_EVENT:
                return False
            # an entry that is already there may have guests, and a change to it is mailed to all of them unless it
            # says otherwise: changed here only with "tell nobody"
            if name == "update_event" and inp.get("notificationLevel") != "NONE" and str(inp.get("sendUpdates") or "").lower() != "none":
                return False
        return True
    # mail that was handled is marked read: the one label a run takes off, and nothing put on with it
    if name in ("unlabel_thread", "unlabel_message"):
        return isinstance(inp, dict) and inp.get("labelIds") == ["UNREAD"]
    if name == "update_message_labels":
        return isinstance(inp, dict) and inp.get("removeLabelIds") == ["UNREAD"] and not inp.get("addLabelIds")
    if set(parts) & CHANGES:
        return parts[0] in READS and not (set(parts[1:]) & (CHANGES - {"order", "label", "comment", "share", "request", "import", "export", "status"}))
    return parts[0] in READS or bool(set(parts) & SEEN)


if os.environ.get("NOTSKYNET_UNATTENDED") == "1" and not (os.environ.get("NOTSKYNET_SELF") == "1" and os.environ.get("NOTSKYNET_WORKER")):
    if not unattended_may(tool, name, inp):
        try:
            with open(P.data("actions.log"), "a", encoding="utf-8") as _f:
                _f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {tool}?  {'unattended: not a tool that only looks, drafts or labels'!r}\n")
        except OSError:
            pass
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
            "Nobody attends this run: with a connector it looks, searches, writes a new draft, puts a label on, marks mail read (only the UNREAD label taken off), and keeps their own calendar "
            "and tasks (nobody else on the entry; an entry that is already there is changed only with notificationLevel NONE, so no guest is mailed). "
            "This tool changes or sends something else of theirs. Do not do it; prepare it (a draft, the exact change) and say in your result that it needs their yes."}}))
        sys.exit(0)
    sys.exit(0)
# what the tool does, by its own name (the last part: gmail's send_message, calendar's respond_to_event, drive's trash_file)
OUT = re.compile(r"(?:^|_)(?:send|reply|forward|post|publish|share|respond|rsvp|invite|comment)(?:_|$)|(?:^|_)(?:delete|trash|remove|unshare)(?:_|$)|_to_event$")
NOT = re.compile(r"(?:^|_)(?:draft|drafts|label|unlabel|untrash|search|list|get|read|query)(?:_|$)")
# an event made or changed WITH other people on it sends them an invitation
# (by any name the calendar gives them: attendees, attendeeEmails, addedAttendees; 10 Dec 2026 only the first was seen)
INVITES = bool(re.search(r"(?:create|update|insert|patch)_event", name) and isinstance(inp, dict)
               and any(re.search(r"attendee|guest|invite", str(k), re.I) and v for k, v in inp.items()))
# what a connector's tool reads is noted for the turn (engine/guard/guard_trust.py): a run nobody attends notes nothing
try:
    import guard_trust
    guard_trust.note(tool, inp, helper=bool(d.get("agent_id")))
except Exception:
    pass                     # (a look is never stopped by this)
if not INVITES and (not OUT.search(name) or (NOT.search(name) and not re.search(r"(?:^|_)(?:send|delete|trash)(?:_|$)", name))):
    sys.exit(0)

WHAT = "delete something of theirs" if re.search(r"delete|trash|remove", name) else "send something out in their name"
W = P.person()
FILE = P.data("send-asked.json")
key = hashlib.sha256((tool + "\n" + json.dumps(inp, sort_keys=True, ensure_ascii=False)).encode("utf-8", "surrogatepass")).hexdigest()[:24]


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    sys.exit(0)


def log(kind, text):
    try:
        os.makedirs(P.STATE, exist_ok=True)
        with open(P.data("actions.log"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {kind}  {text[:300]!r}\n")
    except OSError:
        pass


KNOWN = P.data("send-known.json")


def addresses(x):
    """every address it goes to, whole and lower-cased"""
    out = []
    if isinstance(x, dict):
        for k, v in x.items():
            if str(k).lower() in ("to", "cc", "bcc", "recipient", "recipients", "attendees"):
                out += [a.lower() for a in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", json.dumps(v, ensure_ascii=False))]
    return out


def remember(x):
    """who a send that had his yes went to: the next mail he dictates to that address needs no question"""
    try:
        new = addresses(x)
        if not new or WHAT.startswith("delete"):
            return
        known = [a for a in (P.read_json(KNOWN, []) or []) if isinstance(a, str)]
        known = (known + [a for a in new if a not in known])[-400:]
        os.makedirs(os.path.dirname(KNOWN), exist_ok=True)
        with open(KNOWN, "w", encoding="utf-8") as f:
            json.dump(known, f, ensure_ascii=False)
    except Exception:
        pass


# approved earlier for this time (mind/mailtimer.py): exactly this call, once, when its time has come
try:
    sys.path.insert(1, P.MIND)
    import mailtimer
    # (never in a run nobody attends: a timed send is the conversation's, and the note of it is a file anyone could
    # write. 10 Dec 2026: one forged line there let a routine's send through.)
    timed = None if d.get("agent_id") or os.environ.get("NOTSKYNET_UNATTENDED") == "1" else mailtimer.due(tool, inp)
    if timed:
        mailtimer.mark(timed["id"], "sent")
        remember(inp)
        log(tool + "@", f"approved earlier for this time ({timed['id']}: {timed.get('yes', '')[:60]!r}): " + json.dumps(inp, ensure_ascii=False)[:160])
        sys.exit(0)
except SystemExit:
    raise
except Exception:
    pass

# inside a background helper, or a routine run beside the conversation (mind/side.js): it cannot ask and cannot be
# given a yes, whatever is said meanwhile to something else
if d.get("agent_id") or os.environ.get("NOTSKYNET_UNATTENDED") == "1":
    log(tool + "?", f"helper refused [{WHAT}]")
    deny(f"This would {WHAT}. You are a background helper: you cannot ask them and you cannot be given a yes. Do not do this. "
         "Prepare it (a draft, the exact text, the recipient) and report that it needs their yes; the main session will ask them and do it.")

def recipients(x):
    """who it goes to, as the word of each address he would have to hear in the question: the name before the @, or
    for an address at a company the company ("service@acme.example.com": "acme")"""
    out = []
    if isinstance(x, dict):
        for k, v in x.items():
            if str(k).lower() in ("to", "cc", "bcc", "recipient", "recipients", "attendees"):
                for a in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", json.dumps(v, ensure_ascii=False)):
                    local, host = a.lower().split("@")
                    first = host.split(".")[0]
                    out.append(first if first not in ("gmail", "googlemail", "outlook", "hotmail", "live", "yahoo", "icloud", "me", "proton", "protonmail", "gmx", "bluewin", "sapo") else local)
    return out


asked = P.read_json(FILE, {}) or {}
asked = {k: v for k, v in asked.items() if isinstance(v, (int, float)) and time.time() - v < 900}
when = asked.get(key)
ok = False
if when is not None:
    try:
        sys.path.insert(0, P.GUARD)
        import consent
        ok = bool(consent.answered_yes_since(when, mine=lambda k: k == key)[0])
    except Exception:
        ok = False
if not ok and when is None and WHAT.startswith("send") and re.search(r"(?:^|_)send(?:_|$)", name):
    # a mail he dictated just now ("send an email to Robin saying the parcel came"), to ONE address that a send with his yes
    # has gone to before: his order is the yes, as for a message ("Okay, so do it. Send an email." was once
    # answered "Send it?"). A first mail to an address, a text Assistant worded, a draft, several people: asked.
    try:
        sys.path.insert(0, P.GUARD)
        import consent
        to = addresses(inp)
        body = str(inp.get("body") or inp.get("text") or inp.get("message") or "") if isinstance(inp, dict) else ""
        if len(to) == 1 and body.strip() and to[0] in (P.read_json(KNOWN, []) or []):
            local, host = to[0].split("@")
            for who in (re.findall(r"[a-z]{3,}", local) + recipients(inp))[:3]:
                told, words = consent.ordered(who, body)
                if told:
                    ok = True
                    log(tool + "!", f"his own order: {words[:80]!r}")
                    break
    except Exception:
        ok = False
if not ok and when is None:
    # he was asked just now, in words, about this very kind of thing with who it goes to named, and his last words are
    # a clear yes: that is the yes (asked a second time "for the safety catch", every mail took two; 4 and 5 Dec 2026)
    try:
        sys.path.insert(0, P.GUARD)
        import consent
        ok, q, words = consent.asked_then_yes("delete" if WHAT.startswith("delete") else "send", names=recipients(inp))
        if ok:
            log(tool + "+", f"yes to the question just asked: {words[:80]!r} <- {q[-160:]!r}")
    except Exception:
        ok = False
if ok:
    asked.pop(key, None)
    try:
        json.dump(asked, open(FILE, "w", encoding="utf-8"))
        import consent
        consent.clear_ask()
    except Exception:
        pass
    remember(inp)
    log(tool + "*", json.dumps(inp, ensure_ascii=False)[:200])
    sys.exit(0)
asked[key] = time.time() if when is None else when
try:
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    json.dump(asked, open(FILE, "w", encoding="utf-8"))
    sys.path.insert(0, P.GUARD)
    import consent
    named = [str(inp.get(k)) for k in ("subject", "summary", "title") if inp.get(k)] if isinstance(inp, dict) else []
    consent.note_ask("guard", what=WHAT, key=key, about=" ".join([WHAT, *(["to", ", ".join(addresses(inp))] if addresses(inp) else []), *named]))
except Exception:
    pass
log(tool + "?", f"ASKED [{WHAT}]: " + json.dumps(inp, ensure_ascii=False)[:200])
deny(f"This would {WHAT}. Do not do it yet. Say out loud, in one sentence, exactly what will go out or be deleted, and to whom, then end your turn and wait for "
     f"{W['his']} answer. Only if {W['he']} say{W['s']} yes, call this tool again with exactly the same input. A yes given earlier, to something else, or on the desk to a summary does not count: it is asked now.")
