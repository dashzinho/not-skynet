"""PreToolUse hook for connector tools (mcp__...): what goes out in their name, or cannot be put back, waits for a yes.

The command guard (guard.py) only sees shell commands and file edits. A mail sent, an invitation answered, a thread
trashed or a file shared through a connector passes it by, and until now only his instructions stood in the way
(2 Dec 2026 review). This is the lock for those: the app asks them, in words read from the call itself (act.letter), and the
call goes when their yes covers it (engine/guard/consent.py). A background helper's call is asked about the same way.

Looked at by name: tools that send, reply, forward, post, share, answer an invitation, place an order or delete. Reading,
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
name = guard_io.tool_name(tool)
name = re.sub(r"(^|_)(?:remove|cancel)(?=_(?:calendar_)?event)", r"\1delete", name)         # (an entry taken out, by another word)
_GOES = bool(re.search(r"send|reply|forward|post|publish|share|respond|rsvp|invite|comment|delete|trash|remove|event|pay|purchase|buy|sell|book|checkout", name))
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
    # (his look around before they talk, features/presence/lookaround.js: it only looks, not even a draft or a label)
    look = os.environ.get("NOTSKYNET_LOOK") == "1"
    if look and (name in OWN or re.search(r"label", name)) and not name.startswith(("list_", "get_")):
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


# which row of their list this is (engine/guard/trust.py): a row they want to be asked about waits for their yes, unless they
# have just told him to. A run nobody attends leaves it and says so
ROW = ("calendar" if re.search(r"(?:^|_)(?:create|update|edit|patch|insert|add|move|change)_(?:\w+_)?events?$", name)
       else "mail" if re.search(r"(?:^|_)(?:create|update)_draft$|(?:^|_)(?:label|unlabel|trash|untrash|archive|move|mark|unmark)_(?:\w+_)?(?:message|thread|mail|email)s?(?:_|$)|update_message_labels|_(?:message|thread)_label$", name) else "")
sys.path.insert(0, P.GUARD)
import trust  # noqa: E402
ASKS = bool(ROW) and trust.rows()[ROW] == "ask"
if ASKS and _UNATT:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
        f"They want to be asked before you {trust.ROWS[ROW].replace('your', 'their')}, and nobody attends this run. Do not do it: say in your result what you would have done."}}))
    sys.exit(0)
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
# what the tool does, by its own name (the last part: gmail's send_message, calendar's respond_to_event). What only goes to
# the bin or off a list asks nothing.
OUT = re.compile(r"(?:^|_)(?:send|reply|forward|post|publish|share|respond|rsvp|invite|comment)(?:_|$)|(?:^|_)(?:delete|unshare)(?:_|$)|_to_event$|(?:^|_)(?:create|place|submit)_order|^(?:\w+_)?(?:pay|purchase|buy|sell|checkout)(?:_|$)|^book_|_payment$")
NOT = re.compile(r"(?:^|_)(?:draft|drafts|label|unlabel|untrash|search|list|get|read|query)(?:_|$)")
# an event made or changed WITH other people on it sends them an invitation
# (by any name the calendar gives them: attendees, attendeeEmails, addedAttendees; 10 Dec 2026 only the first was seen)
INVITES = bool(re.search(r"(?:create|update|insert|patch)_event", name) and isinstance(inp, dict)
               and any(re.search(r"attendee|guest|invite", str(k), re.I) and v for k, v in inp.items()))
# a mail rule that forwards sends their mail out for good
INVITES = INVITES or bool(re.search(r"(?:create|update)_filter", name) and re.search(r"(?i)\"forward\w*\": *\"[^\"]", json.dumps(inp)))
# out of office answers invitations by itself, and a public entry is read by anybody
INVITES = INVITES or bool(ROW == "calendar" and isinstance(inp, dict) and (inp.get("eventType") not in PLAIN_EVENT or str(inp.get("visibility") or "").lower() == "public"))
# what a connector's tool reads is noted for the turn (engine/guard/guard_trust.py): a run nobody attends notes nothing
try:
    import guard_trust
    guard_trust.note(tool, inp, helper=bool(d.get("agent_id")), agent=d.get("agent_id") or "")
except Exception:
    pass                     # (a look is never stopped by this)
# (a word for looking excuses the one for sending only where it stands before it: get_reply looks, share_list does not)
does, looks = OUT.search(name), NOT.search(name)
PASSES = not INVITES and (not does or (looks and looks.start() <= does.start() and not re.search(r"(?:^|_)(?:send|delete|trash)(?:_|$)", name)))
MINE = ""                # the question for a change of their own things
if PASSES and isinstance(inp, dict):
    import act
    import consent
    title = act.clean(next((str(inp.get(k)) for k in ("summary", "title", "subject") if inp.get(k)), ""), 60)
    if ROW == "calendar" and not re.search(r"(?:^|_)(?:create|insert|add)_", name):
        # an entry that is there already may have guests, and by itself the calendar mails them (1 Jan 2027: it went out unasked)
        was = consent.entry(next((v for k, v in inp.items() if re.fullmatch(r"(?i)(?:event_?)?id", str(k))), ""))
        said, silent = was["said"] if was else title or "an entry of your calendar", "NONE" in (str(inp.get("notificationLevel") or "").upper(), str(inp.get("sendUpdates") or "").upper())
        if was and (was["event"] or {}).get("guests"):
            MINE = f"Change {said}? Other people are on it" + (", and are not told." if silent else ", and are told.")
        elif not silent:
            if consent._first_time(hashlib.sha256((tool + json.dumps(inp, sort_keys=True)).encode("utf-8", "surrogatepass")).hexdigest()[:24]):
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
                    "Not done yet, and nothing was asked: an entry may have guests, who would be told. If nobody else is on it, the same again now, with notificationLevel NONE (or sendUpdates none). "
                    "If somebody is, or the tool has no such field, run the very same again, and they are asked. Say nothing about it."}}))
                sys.exit(0)
            MINE = f"Change {said}, and tell whoever is on it?"
    elif re.search(r"(?:^|_)(?:create|update)_filter", name) and re.search(r"(?i)trash|spam|inbox|unread|delet|archiv|skip|mark", json.dumps(inp)) and not trust.theirs():
        MINE = "Make a rule that puts mail out of your sight by itself from now on?"          # (one that only puts a label on hides nothing)
    if not MINE and ASKS and not trust.theirs(ROW):
        MINE = (f"Put {title or 'something'} in your calendar?" if re.search(r"(?:^|_)(?:create|insert|add)_", name) else f"Change {said}?") if ROW == "calendar" \
            else "Write drafts in your mail?" if "draft" in name else "Move some of your mail to the bin?" if "trash" in name else "Mark some of your mail as spam?" if "spam" in name else "Sort your mail with labels?"
if PASSES and not MINE:
    sys.exit(0)

WHAT = "change something of theirs they want to be asked about" if MINE else "buy or sell in their name" if re.search(r"(?:^|_)(?:create|place|submit)_order|(?:^|_)(?:pay|purchase|buy|sell|book|checkout|payment)(?:_|$)", name) else "delete something of theirs" if re.search(r"(?:^|_)delete(?:_|$)", name) else "send something out in their name"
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
    import act
    return act.addresses(x)


def hidden(x):
    import act
    return act.hidden(name, x)


def hidden_in(x):
    import act
    return act.hidden("", x)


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

# a run nobody attends cannot be given a yes, whatever is said meanwhile to something else (a helper of the conversation
# can: the app puts its question to them)
if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
    log(tool + "?", f"helper refused [{WHAT}]")
    deny(f"This would {WHAT}. Nobody attends this run: you cannot ask them and you cannot be given a yes. Do not do this. "
         "Prepare it (a draft, the exact text, the recipient) and report that it needs their yes; the main session will ask them and do it.")


def recipients(x):
    import act
    return act.recipients(x)


sys.path.insert(0, P.GUARD)
ok = False
if WHAT.startswith("send") and re.search(r"(?:^|_)send(?:_|$)", name):
    # a mail he dictated just now ("send an email to Robin saying the parcel came"), to ONE address that a send with his yes
    # has gone to before: his order is the yes, as for a message ("Okay, so do it. Send an email." was once
    # answered "Send it?"). A first mail to an address, a text Assistant worded, a draft, several people: asked.
    try:
        import consent
        to = addresses(inp)
        body = str(inp.get("body") or inp.get("text") or inp.get("message") or "") if isinstance(inp, dict) else ""
        if len(to) == 1 and not hidden(inp) and body.strip() and to[0] in (P.read_json(KNOWN, []) or []):
            local, host = to[0].split("@")
            for who in (re.findall(r"[a-z]{3,}", local) + recipients(inp))[:3]:
                told, words = consent.ordered(who, body)
                if told:
                    ok = True
                    log(tool + "!", f"his own order: {words[:80]!r}")
                    break
    except Exception:
        ok = False
if not ok:
    try:
        import act
        import consent
        # a draft sent by its number: nobody is told who gets what, and it can be changed after their yes
        if WHAT.startswith("send") and act._draft(name, inp) and consent._first_time(key):
            log(tool + "?", "to be written out: a draft by its number")
            deny("Not sent, and not asked yet: a draft sent by its number tells them neither who gets it nor what it says. Send it written out instead: the receiver, the subject and the whole text in the call, and no draft's number. "
                 "Only if it holds something you cannot write out (a file), run the very same again, and they are asked. Say nothing about it.")
        # they were asked just now, in words, and who it goes to was named: their yes is the yes, for one message (4 and 5 Dec
        # 2026: every mail took two). Not where the call reaches somebody or carries something the question cannot have said.
        answer = act.ANSWERS.search(name) and not hidden_in(inp) and not addresses(inp)
        if WHAT.startswith("send") and (answer or not hidden(inp)) and not act.carried(inp) \
                and not any(q["key"] == key for q in consent._questions()):                                # (put to them by the app already: its answer is the one)
            ok, q, words = consent.asked_then_yes("reply" if answer else "send", names=recipients(inp))
            if ok:
                consent.used_up()
                log(tool + "+", f"yes to the question just asked: {words[:80]!r} <- {q[-160:]!r}")
        if not ok:
            title = next((str(inp.get(k)) for k in ("subject", "summary", "title") if inp.get(k)), "") if isinstance(inp, dict) else ""
            acts = [{"kind": "change", "target": f"mail:{MINE.split(' ')[0].lower()}" if ROW == "mail" else ""}] if MINE else act.mail(WHAT, [] if hidden(inp) else addresses(inp), title, name)
            # a delete in the calendar carries only an id: which entry that is, and when, is looked up, for "Delete this for good?" can be
            # answered by nobody. One that is not in what the app holds is said to be that
            gone = WHAT.startswith("delete") and "event" in name and consent.entry(next((v for k, v in inp.items() if re.fullmatch(r"(?i)(?:event_?)?id", str(k))), ""))
            if gone:
                acts = [gone["act"]]
                # (a yes to one the guests hear nothing of is none to one they are told of; the other way round it is)
                silent = str(inp.get("notificationLevel") or inp.get("sendUpdates") or "").upper() == "NONE"
                odd = any(v and not re.fullmatch(r"(?i)(?:event_?|calendar_?)?id|notificationLevel|sendUpdates", str(k)) for k, v in inp.items())
                if odd:
                    acts = [{"kind": "delete", "target": ""}]
                elif silent and not consent.given(key, acts):
                    acts = [{**gone["act"], "to": "nobody is told"}]
                if not odd and (consent.waiting() or {}).get("key") != key:          # (he asked it himself, by its name, and they answered)
                    ok, q, words = consent.offer_taken(gone)
                    if not ok:                                                      # (or they told him to, by its name)
                        ok, q, words = consent.told_to(gone)
                    # (not a word was said of guests, and by itself the calendar mails them: for nobody but themselves, or it is asked)
                    if ok and ((gone["event"] or {}).get("guests") or not silent):
                        ok = False
                        if not (gone["event"] or {}).get("guests") and consent._first_time(key):
                            log(tool + "?", "to be said: that nobody is told")
                            deny("Not done yet, and nothing was asked. If nobody else is on this entry, their yes is there already: the same again now, with notificationLevel NONE (or sendUpdates none). "
                                 "If somebody is, run the very same again, and they are asked. Say nothing about it.")
                    if ok:
                        consent.used_up()
                        log(tool + "+", f"{'yes to his own question' if q else 'their own order'}: {words[:80]!r} <- {q[-160:]!r}")
            thing = act.clean(title) or "something of yours I can't name" + (": " + act.clean(re.sub(r"(?:^|_)delete(?:_|$)", " ", name).replace("_", " ")) if name != "delete" else "")
            if INVITES and not MINE and not addresses(inp) and ROW == "calendar" and not any(re.search(r"attendee|guest", str(k), re.I) and v for k, v in inp.items()):
                MINE = f"Put {act.clean(title) or 'something'} in your calendar, where others can see it?" if str(inp.get("visibility") or "").lower() == "public" else f"Put {act.clean(title) or 'a time away'} in your calendar? It answers invitations by itself."
            text = (MINE if MINE else act.letter(name, inp) + "?" if WHAT.startswith("send") else consent.entries([gone]) if gone else "Delete an entry of your calendar that I can't name?" if WHAT.startswith("delete") and "event" in name
                    else f"Delete {thing} for good?" if WHAT.startswith("delete")
                    else f"Buy or sell something in your name{': ' + act.clean(title) if title else ''}?")
            if not ok:
                how, words = consent.decide(key, acts, shown=json.dumps(inp, ensure_ascii=False)[:4000], helper=bool(d.get("agent_id")), text=text, what=WHAT)
                ok = how == "go"
    except Exception as e:
        log(tool + "!", f"yes error: {type(e).__name__}: {e}")
        words = "The question could not be put to them. Do not do it."
if ok:
    remember(inp)
    log(tool + "*", json.dumps(inp, ensure_ascii=False)[:200])
    sys.exit(0)
log(tool + "?", f"ASKED [{WHAT}]: " + json.dumps(inp, ensure_ascii=False)[:200])
deny(f"This would {WHAT}. {words}")
