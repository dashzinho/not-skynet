"""WhatsApp: whatsapp.py <command> [args]. Every command prints one line of JSON. WhatsApp Desktop is a WebView2 app
whose page is exposed to UI Automation, so it is driven through its controls, in the background (appkit Background): no
mouse, their focus never moves, and WhatsApp goes back to the tray (or wherever it was) afterwards. The controls are
known by their English names: WhatsApp must show itself in English.

WhatsApp does not allow automated or bulk messaging and can close an account for it. This is made for one person's own
messages, a few a day: every message to someone else is one they approved, or falls under a rule they approved.

SENDING is two steps and needs their own spoken yes, which this tool checks itself in the record of what they said
(appkit Confirm):
  send "<chat>" <text...>        prepares it: checks the chat exists, returns the question to ask them and an id
  send --confirm <id>            sends exactly that text to exactly that chat, only if the last thing they said after
                                 the question was a yes (and not a no), within 10 minutes
An order they just gave in so many words ("tell Sam ...", "call Sam", "send Sam the file plan") stands for that yes, for one
person and only where no other chat fits the name (_Gate). Two chats of one name are never told apart by guessing: nothing is done and both are listed.
Typing is the moment WhatsApp comes to the front: it types only while WhatsApp has the focus, reads the box
back and compares it with the approved text, presses the Send button, then gives their focus back. Whatever is sent is
watched until its tick shows; once a last button was pressed, no answer ever says "nothing sent" (_Going).
`chats`, `unread` and `peek` never open a chat; `read` does, which marks it read on their phone too."""
import collections
import json
import os
import re
import threading
import time

import appkit as K  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import ownkeys  # noqa: E402  (features/presence: found through the same)

app = K.App('whatsapp', process='WhatsApp.Root.exe', title_re='^WhatsApp', launch=['appid:5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App'], restart_stuck=True)
cli = K.Cli(app, __file__)
# every place that presses a key or the mouse here, appkit's own calls among them (a window brought to the front takes an ALT tap,
# also when their focus is given back): marked as his, so a note sent while they are out does not count as them being at the PC
for _f in ("give_focus", "type_text", "click_in_front"):
    setattr(K, _f, ownkeys.marked(getattr(K, _f)))


# an order, word for word: "Can you <send a message to> <the chat's whole name> <that> <the whole message>"
POLITE = set("can could would will you please and so ok okay hey hi oh well now just assistant".split())
LEAD = set("a an the to my message text whatsapp on via please".split())
JOINED = ([], ["that"], ["saying"], ["saying", "that"], ["a", "message", "saying"], ["a", "message", "that", "says"], ["a", "text", "saying"])
# what else they may order so, each to the end of what they said: nothing before it but POLITE, nothing after it but THEN
THEN = r"(?: on whatsapp)?(?: (?:right )?now| please| for me)*"
CALL = r"(?:give {who} a (?:video |voice )?call|(?:video |voice |whatsapp )?(?:call|ring|phone) {who}(?: on video)?|(?:make|start) a (?:video |voice )?call (?:to|with) {who})" + THEN
THING = r"(?:(?:the|my) )?(?:(?:file|document|photo|picture|video|pdf) )?(?:called |named )?{file}(?:(?: dot)? {ext})?(?: (?:file|document|photo|picture|video))?"
FILE = r"(?:send|whatsapp) (?:{who} " + THING + "|" + THING + r" to {who})" + THEN + "{caption}"
FORWARD = r"forward (?:to {to} )?(?:the |that |my )?(?:message|one) (?:about |saying |that says |with )?{part} from {who}(?: to {to})?" + THEN
NUMBERS = {w: i + 1 for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split())}
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
AT_TIME = re.compile(rf"""(?:for )?(?:(?:on )?(?P<day>today|tonight|tomorrow|{'|'.join(DAYS)}|this)(?: (?P<part>morning|afternoon|evening|night))? )?at (?P<h>\d{{1,2}}|{'|'.join(NUMBERS)})
(?: ?(?P<m>[0-5]\d))?(?: ?(?P<half>am|pm|a m|p m|o'clock))?(?: in the (?P<part2>morning|afternoon|evening)| at (?P<night>night))?(?: (?:on )?(?P<day2>today|tonight|tomorrow|{'|'.join(DAYS)}))?""".replace("\n", ""))
SOON = re.compile(rf"in (?:about )?(?P<n>\d{{1,3}}|{'|'.join(NUMBERS)}|an?) (?P<unit>minute|hour)s?")
_WORDS = re.compile(r"[^\W_]+(?:'[^\W_]+)*")


def _as_written(x):
    """The same words as _tokens, with their accents: Jose is not José."""
    import unicodedata
    return _WORDS.findall(unicodedata.normalize("NFC", str(x or "")).casefold().replace(chr(0x2019), "'"))


def _tokens(x):
    return _WORDS.findall(K.fold(x).replace(chr(0x2019), "'"))


def _signs(x):
    """an emoji or the like in it, which nobody says"""
    import unicodedata
    return any(unicodedata.category(c)[0] == "S" and c not in "+=$<>|~^`" or unicodedata.category(c) == "Sc" for c in x)


def _means(words, said_at, at):
    """Do these words, said then, name exactly this time ("tomorrow at ten", "at 8 pm", "in ten minutes")? Without a day it is the next time
    the clock shows it. A bare hour that may be the morning's or the evening's is the morning's from seven to eleven, else unsure."""
    import datetime as dt
    then, now = dt.datetime.strptime(at, "%Y-%m-%d %H:%M"), dt.datetime.fromtimestamp(said_at)
    m = SOON.fullmatch(words)
    if m:
        n = NUMBERS.get(m["n"]) or (1 if m["n"] in ("a", "an") else int(m["n"]))
        return abs((then - now).total_seconds() - n * (60 if m["unit"] == "minute" else 3600)) <= 90
    m = AT_TIME.fullmatch(words)
    if not m or m["day"] and m["day2"] or m["day"] == "this" and not m["part"] or m["part"] and (m["part2"] or m["night"]) or now.hour < 5 and (m["day"] or m["day2"]):
        return False                                             # (in the small hours "tomorrow" may mean today)
    h, minute, day = NUMBERS.get(m["h"]) or int(m["h"]), int(m["m"] or 0), m["day"] or m["day2"] or ""
    part = (m["half"] or "").replace(" ", "") if m["half"] != "o'clock" else ""
    part = part or m["part"] or m["part2"] or m["night"] or ("night" if day == "tonight" else "")
    if part in ("pm", "afternoon", "evening", "night") and h < 12:
        h += 12
    elif part in ("am", "morning", "night") and h == 12:
        return False                                             # (twelve at night: which day is that?)
    if h > 23:
        return False
    when = [now.replace(hour=x, minute=minute, second=0, microsecond=0) for x in ([h, h + 12] if not part and 0 < h < 12 else [h])]
    if day in DAYS or day == "tomorrow":
        when = [w + dt.timedelta(days=(DAYS.index(day) - now.weekday() - 1) % 7 + 1 if day in DAYS else 1) for w in when]
    else:
        when = [w for w in when if w > now] or ([] if day else [w + dt.timedelta(days=1) for w in when])
    return bool(when) and (len(when) == 1 or 7 <= h) and when[0] == then


class _Gate(K.Confirm):
    """The gate may take an order they just gave as the yes ("tell Sam I am late"): a message, now or at a time, a file, a call
    or a forward, only when this tool looked and no other chat fits (only_one), and only if the whole order stands in one thing
    they said: a verb, the chat's whole name, then this very message and no more. An order is used once. Any doubt: they are asked."""
    ORDERS = {"send": K.consent.ORDER, "schedule": re.compile(K.consent.ORDER.pattern + r"|\bschedule\b", re.I), "call": re.compile(r"\b(?:call|ring|phone)\b"),
              "send-file": re.compile(r"\b(?:send|whatsapp)\b"), "forward": re.compile(r"\bforward\b")}

    def _acts(self, what):
        """what reaches another person: to whom, so that a job they said yes to covers it; once, as every message"""
        who = what.get("to") or what.get("chat")                    # (a forward goes to `to`, from `chat`)
        return super()._acts(what) if what.get("do") not in ("send", "reply", "send-file", "forward", "schedule") or not isinstance(who, str) else [{"kind": "send", "target": who.strip().lower()}]

    def told(self, what):
        return self._ordered({**what, "only_one": True})[0]

    def _ordered(self, what, now=None):
        if not isinstance(what, dict) or what.get("do") not in self.ORDERS or what.get("only_one") is not True or K.consent.handed_over():
            return False, ""
        words = self._plainly(what, now)
        return super()._ordered(what, now=now) if words and what["do"] == "send" else (bool(words), words)

    def _plainly(self, what, now=None):
        try:
            now = now if now is not None else time.time()
            said = [e for e in K.consent.user_turns_since(now - 240, os.path.join(self.brain, "raw") if self.brain else None) if float(e.get("t") or 0) <= now + 5]
            order = next((e for e in reversed(said) if self.ORDERS[what["do"]].search(K.fold(e.get("text")))), None)
            if order is None or any(K.consent.takes_back(e.get("text")) for e in said if float(e["t"]) > float(order["t"])):
                return ""
            words, at = str(order["text"]), float(order["t"])
            is_it = {"send": lambda: self._is_order(words, str(what["chat"]), str(what["text"])), "schedule": lambda: self._is_timed(words, at, what)}.get(what["do"], lambda: self._is_said(words, what))
            return words if is_it() and not self._used(at) else ""
        except Exception:                                        # (what cannot be read is no order)
            return ""

    @staticmethod
    def _is_said(said, what):
        """a call, a file or a forward, in one of the ways above; what must be said of it stands in the words they used"""
        if what["chat"].endswith("(You)") or str(what.get("to", "")).endswith("(You)"):
            return False
        say = lambda x: re.escape(" ".join(_as_written(x)))
        who, words = say(what["chat"]), re.sub(rf"^(?:(?:{'|'.join(POLITE)}) )*", "", " ".join(_as_written(said)))
        if not who:
            return False
        if what["do"] == "call":
            return bool(re.fullmatch(CALL.format(who=who), words)) and (what["kind"] == "video") == ("video" in re.sub(who, "", words, count=1).split())
        if what["do"] == "send-file":
            stem, ext = os.path.splitext(os.path.basename(what["path"]))
            cap = f"(?: with the caption| saying) {say(what['caption'])}" if what["caption"] else ""
            return bool(say(stem)) and not _signs(what["caption"]) and bool(re.fullmatch(FILE.format(who=who, file=say(stem), ext=say(ext) or "file", caption=cap), words))
        to, part = say(what["to"]), say(what.get("part"))
        return bool(to and part) and words.count(" to ") == 1 and bool(re.fullmatch(FORWARD.format(who=who, to=to, part=part), words))

    @classmethod
    def _is_timed(cls, said, t, what):
        """the same order as for now, with this very time standing before the message ("tell Sam tomorrow at ten that ...")"""
        words = _as_written(said)
        for i in range(len(words)):
            for j in range(i + 2, min(len(words), i + 11) + 1):
                rest = words[:i] + words[j:]
                if i < len(rest) - len(_tokens(what["text"])) and _means(" ".join(words[i:j]), t, what["at"]):
                    first = next((k for k, w in enumerate(rest) if w not in POLITE), 0)
                    if rest[first] == "schedule":
                        rest[first] = "send"
                    if cls._is_order(" ".join(rest), what["chat"], what["text"]):
                        return True
        return False

    @staticmethod
    def _is_order(said, chat, text):
        words, msg, name = _tokens(said), _tokens(text), _tokens(chat)
        if not msg or not name or _signs(text) or chat.endswith("(You)"):
            return False                                         # (an emoji in the message or a "(You)" is nothing they said; one in a name nobody says, and no other chat fits it)
        verb = next((k for k, w in enumerate(words) if K.consent.ORDER.fullmatch(w)), None)
        if verb is None or not set(words[:verb]) <= POLITE or "?" in text and (verb or "?" not in said):
            return False                                         # (a question to be sent is theirs only where nothing else in it asks)
        rest, full, called = words[verb + 1:], _as_written(said), _as_written(chat)
        if len(full) != len(words):
            return False
        full = full[verb + 1:]
        for i in range(len(rest)):
            if full[i:i + len(name)] == called and any(rest[i + len(name):] == j + msg for j in JOINED):
                return True
            if rest[i] not in LEAD:
                break
        return False

    def _used(self, since):
        """Did anything go out, or may it have, since the order was given? Then it was used."""
        if not os.path.exists(self.log):
            return False
        with open(self.log, encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    at = time.mktime(time.strptime(json.loads(ln)["at"], "%Y-%m-%d %H:%M:%S"))
                    if at >= int(since):
                        return True
        return False


gate = _Gate("whatsapp")


def _no_ask(what):
    """For a command that no longer asks (the ask-less rule: hang-up, unmute-mic, a reaction to a message that is clear):
    with nobody there it refuses, in a test it says what it would do and does nothing. None: go on and do it."""
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        raise K.AppError(f"nobody is at the PC to see it: {what} not done", hint="do it when they ask for it in the conversation")
    if K.testing():
        return {"test": True, "would": what, "done": False, "note": "a test round stops here: nothing was done"}


def _did(log, back):
    """Something done without a question is in the log like the rest, and "undo that" is told how it is put back."""
    try:
        with open(gate.log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M:%S"), **log, "approved_by": "", "asked": False}, ensure_ascii=False) + "\n")
        import sys
        import notskynet_paths as _P
        sys.path.insert(0, os.path.join(_P.ABILITIES, "pc"))
        import undo
        undo.note("final", "what I just did in WhatsApp" + (f" with {log['chat']}" if log.get("chat") else ""), why=back)
    except Exception:
        pass
SENDING = 110                 # seconds for a command that sends: the tick may rightly take 41 of them after Send was pressed
                              # (45 s, everybody's limit, cut that off); under the two minutes a tool call may last

WHEN = re.compile(r"\s(Today|Yesterday|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|\d{1,2}/\d{1,2}/\d{2,4}|\d{1,2}:\d{2}(?:\s?[AP]M)?)$")
UNREAD = re.compile(r"\s*(\d+)\s+unread messages?\s*$", re.I)
HEADER = re.compile(r"^(?:Contact|Group|Community|Channel|Business|Profile) info\s+(.+)$", re.I)
TIME_BTN = re.compile(r"^(\d{1,2}:\d{2}(?:\s?[AP]M)?)\s*(Read|Delivered|Sent|Pending)?", re.I)
SECTIONS = {"Chats", "Contacts", "Groups in common", "Messages", "In a group with you"}
NBSP, OBJ = chr(0xA0), chr(0xFFFC)


def session():
    return K.Background(app, window_class="WinUIDesktopWin32WindowClass", title_prefix="WhatsApp",
                        ready=lambda b: any(n.control_type == "Edit" for n in b.nodes(max_nodes=4000)))


# ---------------- what leaves for other people ----------------
class MaybeOut(K.AppError):
    """The last button was pressed and WhatsApp did not show that it went: never to be done a second time."""


class _Going:
    """One thing on its way to other people, from the first look to its tick. Its last button is pressed through
    `press`, which writes it in the log first (the daily count reads that log). From then on every end that is not a
    seen success, an error, a stuck WhatsApp or the time running out, answers "it may be out: not again". Before it,
    the time running out answers "nothing sent"."""

    def __init__(self, what, hint="do NOT send it again: it could arrive twice. Tell them it may be out; `read` the chat in a minute to see whether it went",
                 give_back=False, ended=None):
        self.what, self.hint, self.back, self.ended = what, hint, give_back, ended      # (ended: told "out", "maybe" or "not" when the time runs out)
        self.s, self.pressed, self.out, self.over = None, False, False, False
        self.lock = threading.Lock()
        self.began = getattr(getattr(app, "_run", None), "t0", None) or time.time()

    def left(self):
        return SENDING - 6 - (time.time() - self.began)          # (6 s before the run is ended from outside, with no such answer)

    def __enter__(self):
        self.timer = threading.Timer(max(1.0, self.left()), self._late)
        self.timer.daemon = True
        self.timer.start()
        return self

    def press(self, do, log=None):
        with self.lock:
            if self.over or self.left() < 15:
                raise K.AppError(f"WhatsApp was too slow for {self.what}: stopped before the last button, nothing sent", hint="try again in a moment")
            if log is not None:
                gate.done(log)
            self.pressed = True
        do()

    def not_yet(self):
        """What was pressed only led to one more step (a preview with its own Send)."""
        self.pressed = False

    def maybe(self, why=""):
        why = " ".join(str(why or "WhatsApp did not show it").split())[:160]
        why = re.sub(r"[:,]?\s*(?:closed, |cancelled, |cleared, )?nothing (?:sent|done|typed)\b", "", why)      # (it was pressed: that cannot be said any more)
        try:
            with open(gate.log, "a", encoding="utf-8") as f:     # (no "chars": the press was counted already)
                f.write(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M:%S"), "not_confirmed": self.what, "why": why}, ensure_ascii=False) + "\n")
        except OSError:
            pass
        return MaybeOut(f"the last button was pressed for {self.what}, and it may be out: {why}", hint=self.hint)

    def __exit__(self, kind, e, tb):
        self.timer.cancel()
        if e is None or not self.pressed or isinstance(e, MaybeOut) or not isinstance(e, Exception):
            return False
        if self.out:                                             # it went, and only the tidying up afterwards failed
            return True
        raise self.maybe(e) from e

    def _late(self):
        with self.lock:
            self.over = True
            pressed, out = self.pressed, self.out
        run = getattr(app, "_run", None)
        if out:
            body, code = {"result": {"sent": self.what, "note": "it went out; WhatsApp was slow to close afterwards"}}, 0
        elif pressed:
            e = self.maybe("the time ran out before WhatsApp showed it")
            body, code = {"error": str(e), "hint": e.hint}, 3
        else:
            again = self.back and gate.give_back()
            body, code = {"error": f"WhatsApp was too slow for {self.what}: stopped before the last button, nothing sent",
                          "hint": "their yes still stands: run the same --confirm again, WITHOUT asking them again" if again else "try again in a moment"}, 3
        if self.ended:                                           # what is kept about it says the same as the answer
            t = threading.Thread(target=lambda: self.ended("out" if out else "maybe" if pressed else "not"), daemon=True)
            t.start(); t.join(2.0)
        if run is not None:
            run.answer(body, code)
        if self.s is not None:                                   # WhatsApp back where it was, if Windows still answers
            t = threading.Thread(target=lambda: self.s.__exit__(None, None, None), daemon=True)
            t.start(); t.join(2.0)
        os._exit(code)


# ---------------- the chat list ----------------
def _search(s):
    # its name is its placeholder ("Search or start a new chat") only while it is empty; with text left in it the name
    # is blank, so it is also known by its class (the message box is not an html-input)
    edits = [n for n in s.nodes(max_nodes=6000) if n.control_type == "Edit"]
    for n in edits:
        if (n.name or "").startswith("Search"):
            return n
    for n in edits:
        if (n.class_name or "").startswith("html-input"):
            return n
    raise K.AppError("WhatsApp is not signed in, is not in English, or its search box changed",
                     hint="if a QR code shows, they must link this PC from their phone (WhatsApp > Linked devices); its language is in WhatsApp's settings")


def parse_row(name, head):
    """One chat-list row: its full name ("<chat> <when> <last message>[ Muted chat][ N unread messages]") and the
    name of its header item ("<chat> <when>")."""
    marked = name.startswith("Unread ") and head.startswith("Unread ")   # a chat they marked as unread by hand: no count, a prefix
    if marked:
        name, head = name[len("Unread "):], head[len("Unread "):]
    m = WHEN.search(head)
    chat, when = (head[:m.start()].strip(), m.group(1)) if m else (head.strip(), "")
    rest = name[len(head):].strip() if name.startswith(head) else ""
    um = UNREAD.search(rest)
    rest = UNREAD.sub("", rest)
    marks = set()
    while True:                                                  # "... Muted chat Pinned chat", in either order
        mk = re.search(r"\s*(Muted|Pinned) chat$", rest)
        if not mk:
            break
        marks.add(mk.group(1)); rest = rest[:mk.start()]
    muted = "Muted" in marks
    return {"chat": chat, "when": when, "last": rest.replace(NBSP, " ").strip(), "unread": int(um.group(1)) if um else (1 if marked else 0),
            "muted": muted, **({"pinned": True} if "Pinned" in marks else {}), **({"marked_unread": True} if marked else {})}


def _rid(n):
    return tuple(n.runtime_id or ()) or id(n)


def _one_line(a, b):
    """Do two controls lie on the same line of a list? (Two rows never do; a row and what is inside it always do.)"""
    try:
        (_, t1, _, b1), (_, t2, _, b2) = _rect(a), _rect(b)
    except Exception:
        return False
    return b1 > t1 and b2 > t2 and min(b1, b2) - max(t1, t2) > 0.5 * min(b1 - t1, b2 - t2)


def _rows(s):
    """The chat list as it is now (the visible part), or the chats a search found. A row is a list item whose own
    header item holds "<chat> <when>" (or just "<chat>" for a contact). Search results come in sections: the
    "Messages" one lists messages that mention the words, not chats, so it is skipped. Two rows with the same name are
    two chats, and both are given: only what is the same row again (its own header, a copy of it) is left out."""
    out, done, section = [], set(), None
    for n in s.nodes():
        name = n.name or ""
        if n.control_type != "DataItem" or not name or _rid(n) in done:
            continue
        if name in SECTIONS:
            section = name
            continue
        if section == "Messages":
            continue
        items = [c for c in K.walk(n, max_depth=4, max_nodes=30) if c is not n and c.control_type == "DataItem" and c.name]
        kids = [c.name for c in items]
        heads = [k for k in kids if name.startswith(k) and WHEN.search(k)]
        head = min(heads, key=len) if heads else (name if name in kids and not WHEN.search(name) else None)
        if not head:
            continue
        done.add(_rid(n)); done.update(_rid(c) for c in items)
        row = parse_row(name, head)
        # the same row once more: on the same line, or listed in two sections with the same time and last message
        if any(r["chat"] == row["chat"] and (_one_line(r["_node"], n) or (r["_section"] != section and row["when"] and (r["when"], r["last"]) == (row["when"], row["last"])))
               for r in out):
            continue
        out.append({**row, "_node": n, "_section": section})
    return out


def _public(rows, last=True):
    return [{k: v for k, v in r.items() if not k.startswith("_") and (last or k != "last")} for r in rows]


def _chat_key(x):
    """A chat name as compared: NFKC, accents and case off, emoji, variation selectors, zero-width characters and
    other symbols dropped, spaces collapsed ("Robin ⭐" and "robin" are the same key)."""
    import unicodedata
    t = unicodedata.normalize("NFKC", str(x or "")).replace(NBSP, " ")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    out = []
    for c in t:
        cat = unicodedata.category(c)
        if c.isspace():
            out.append(" ")
        elif cat[0] in "LN" or c in "+()'&-.":
            out.append(c)
        else:                                   # So/Sk (emoji), Cf (zero-width, joiners), Mn (variation selectors), Cs...
            out.append(" ")
    return " ".join("".join(out).casefold().split())


def _search_text(name):
    """What is typed into WhatsApp's search box: the name without emoji (its search does not find "Robin ⭐"
    reliably when the emoji is typed), the name itself when nothing is left."""
    import unicodedata
    t = unicodedata.normalize("NFKC", str(name or ""))
    t = "".join(c if (unicodedata.category(c)[0] in "LNPZM" and unicodedata.category(c) != "Mn" or c.isspace()
                      or unicodedata.combining(c)) and unicodedata.category(c) != "Cf" else " " for c in t)
    t = " ".join(t.split())
    return t or str(name or "")


def _match_chats(rows, name):
    """The rows a name means: this very name first, then its own chat "(You)", then the same _chat_key. More than one:
    it is not certain which, and nobody may pick. A phone number means the chat shown under that number."""
    key = _chat_key(name)
    if PHONE.match(key):
        by = [r for r in rows if PHONE.match(_chat_key(r["chat"])) and re.sub(r"\D", "", r["chat"]) == re.sub(r"\D", "", key)]
        if by:
            return by
    return ([r for r in rows if _exact(r["chat"], name)] or [r for r in rows if _exact(r["chat"], f"{name} (You)")]
            or [r for r in rows if key and _chat_key(r["chat"]) == key]
            or [r for r in rows if key and _chat_key(r["chat"]) == key + " (you)"])


def _find_chat(s, name):
    """Search for a chat (the caller clears the search): the exact matches (accents, case, emoji and invisible
    characters ignored; the person's own chat answers to their name only if no contact has it) and every chat found."""
    if any(n.control_type == "Window" and n.class_name == "#32770" for n in s.nodes(max_nodes=400)):
        K.cancel_file_dialog(lambda: s.nodes(max_nodes=4000))     # a file dialog left open by an attach that failed blocks the page
    vp = K.pattern(_search(s).element, "value")
    vp.SetValue(_search_text(name))
    # the list filters a moment after the text lands, and now and then a long moment: read it until it has settled
    time.sleep(0.9)
    end, last, rows, exact = time.time() + 3.5, None, [], []
    sure = isinstance(name, _Approved) and not PHONE.match(_chat_key(name))      # (only this very name will do: its row may be drawn after a lookalike's)
    while True:
        rows = _rows(s)
        exact = [r for r in rows if _exact(r["chat"], name)] if sure else _match_chats(rows, name)
        names = [r["chat"] for r in rows]
        if (names == last and (exact or not sure and time.time() > end - 2.0)) or time.time() > end:
            break
        last = names
        time.sleep(0.4)
    return vp, exact, rows


def _near(rows, exact=()):
    if len(exact) > 1:
        # (a line with neither, in another section, is often a contact whose chat is the other line)
        bare = lambda r: not r["when"] and not r["last"] and any(x.get("_section") != r.get("_section") for x in exact)
        return "ask them which one, never pick: " + "; ".join(f"{r['chat']} ({r['when'] or 'no message yet'}{': ' + r['last'][:40] if r['last'] else ''}"
                                                              f"{', listed under ' + str(r.get('_section') or 'the chats') + ', perhaps the same person' if bare(r) else ''})" for r in exact[:6]) \
            + ". The phone number in full, with its country code, says which one for certain"
    near = sorted({r["chat"] for r in rows})[:8]
    return "near: " + ", ".join(near) if near else "check the name with `chats`"


def _no_single(name, exact):
    return f"no single chat called '{name}'" + (f": {len(exact)} chats have that name" if len(exact) > 1 else "")


def _title(s):
    for n in s.nodes():
        if n.control_type == "Button" and n.name:
            m = HEADER.match(n.name)
            if m:
                return m.group(1).strip()
    return None


KIND = re.compile(r"^(Contact|Group|Community|Channel|Business|Profile) info\s", re.I)


def _kind(s):
    """What the open chat is, from the name of its header button: "contact", "group", "community", "channel"... or ""."""
    return next((KIND.match(n.name).group(1).lower() for n in s.nodes() if n.control_type == "Button" and n.name and KIND.match(n.name)), "")


def _exact(a, b):
    """The same name to the letter, the accent and the emoji (case, spaces and signs nobody can see aside)."""
    import unicodedata
    seen = lambda c: c not in "\ufe0e\ufe0f" and (unicodedata.category(c) != "Cf" or "\U000E0020" <= c <= "\U000E007F")      # (those spell a flag)
    f = lambda x: unicodedata.normalize("NFC", " ".join("".join(c for c in str(x or "").replace(NBSP, " ") if seen(c)).split()).casefold())
    return f(unicodedata.normalize("NFC", str(a or ""))) == f(unicodedata.normalize("NFC", str(b or "")))


def _after(x, name):
    """What follows a name in a line that begins with it ("Hey there" in "Sam Hey there", for Sam), "" for the name alone; else None."""
    import unicodedata
    x, n = (" ".join(unicodedata.normalize("NFC", str(v or "")).replace(NBSP, " ").casefold().split()) for v in (x, name))
    return x[len(n):].strip() if n and x.startswith(n) and not x[len(n):len(n) + 1].isalnum() else None


def _same(a, b):
    """The same name, where one of the two may lack its emoji (the page does not always give them). Their own chat
    "(You)" is not a contact of that name, and a name made of emoji alone is compared as it is."""
    x, y = _chat_key(a), _chat_key(b)
    if not x or not y:
        return _exact(a, b)
    return x == y


def _alike(s, rows, chat):
    """Notes the chats found that are called the same but for an emoji or the "(You)": the question names them (_called)."""
    base = lambda x: _chat_key(x).removesuffix(" (you)")
    s.alike = sorted({r["chat"] for r in rows if base(chat) and base(r["chat"]) == base(chat) and not _exact(r["chat"], chat)})


def _called(s, chat):
    """The chat as a question to them names it: "Sam (not Sam ⭐)" where a lookalike exists, so that they choose."""
    other = getattr(s, "alike", None)
    return chat + (f" (not {' or '.join(other)})" if other else "")


class _Approved(str):
    """The name of a chat as it stands in what they said yes to: only the chat of exactly this name is it, in the list and
    in the header, to the emoji and the "(You)". A name they only said may be found more loosely (it is asked about)."""


def _open(s, name):
    """Open a chat without the mouse: search for it, then the row's default action. Returns its title."""
    vp, exact, rows = _find_chat(s, name)
    approved, number = isinstance(name, _Approved), PHONE.match(_chat_key(name))
    if approved and not number:
        exact = [r for r in rows if _exact(r["chat"], name)]
    try:
        if len(exact) != 1:
            raise K.AppError(_no_single(name, exact), hint=_near(rows, exact))
        # (the row's default action does not always open the chat: K.open_item tries every way and proves it by the header)
        # with another chat whose name differs by an emoji only, the header has to say this one's name exactly
        chat = exact[0]["chat"]
        _alike(s, rows, chat)
        is_it = _exact if approved or s.alike else _same
        K.open_item(exact[0]["_node"], lambda: (lambda t: bool(t) and is_it(t, chat))(_title(s)), name=chat)
        return _title(s)
    finally:
        try:
            vp.SetValue("")
        except Exception:
            pass


# ---------------- messages ----------------
def clean_message(text, label, chat, when):
    """A message row's text as the page gives it ("You: <text> <hh:mm> ... Forward media") as {from, text}.
    The sender is the row's label ("You:", or "<name>:" in a group); a 1:1 message from the other person has none."""
    t = re.sub(r"\s+", " ", (text or "").replace(NBSP, " ").replace(OBJ, " ")).strip()
    t = re.sub(r"\s*\bForward media\b\s*", " ", t).strip()
    sender = (label or "").rstrip(":").strip() or chat
    if label and t.startswith(label):
        t = t[len(label):].strip()
    if when:
        i = t.rfind(when)
        if i > 0:
            t = t[:i].strip()
    t = re.sub(r"\s*(?:Picture-in-picture mode|Unable to play media\.|Video player)(?:\s+\d+:\d{2})?", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return {"from": "you" if sender == "You" else sender, "text": t}


DAY = re.compile(r"^(?:Today|Yesterday|(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day|\d{1,2}[/.]\d{1,2}[/.]\d{2,4}|[A-Z][a-z]+ \d{1,2}, \d{4}|\d{1,2} [A-Z][a-z]+ \d{4})$")


def _messages(s, chat, limit, raw=False):
    """The messages of the open chat that WhatsApp has drawn (the visible part, oldest first). Each is a row of the
    message pane, read whole through the page's text (links, quotes and captions included); its time is the last
    hh:mm in it, and a tick (read, delivered, sent) on its time button means it is their own. Its day is known when the
    date line above it is on screen. raw: one whose sender is only assumed (nothing above it says) is marked."""
    nodes = list(s.nodes())
    grid = next((n for n in nodes if n.control_type == "DataGrid" and (n.name or "") == "Chat list"), None)
    edge = grid.element.CurrentBoundingRectangle.right if grid else 0
    rows, seen = [], set()
    for p in nodes:
        if p.control_type != "DataItem" or p.name:
            continue
        try:
            r = p.element.CurrentBoundingRectangle
        except Exception:
            continue
        if r.left < edge or r.bottom - r.top < 8:
            continue
        key = tuple(p.runtime_id or ()) or id(p)
        if key not in seen:
            seen.add(key)
            rows.append((r.top, p))
    rows.sort(key=lambda x: x[0])
    out, prev, texts, day, sure = [], chat, set(), "", False
    for _, p in rows[-limit - 6:]:                               # a few more, so the first ones know their sender
        words = K.page_text(nodes, p)
        times = re.findall(r"\b(\d{1,2}:\d{2}(?:\s?[AP]M)?)\b", words)
        line = " ".join(words.replace(NBSP, " ").replace(OBJ, " ").split())
        if not times and DAY.match(line):
            day = line
        if not times or words in texts:                          # a date line, an empty shell, or a row seen inside another
            continue
        texts.add(words)
        kids = list(K.walk(p, max_depth=6, max_nodes=80))
        label = next((g.name for g in kids if g.control_type == "Group" and g.name and g.name.endswith(":")), "")
        tick = next((TIME_BTN.match(b.name) for b in kids if b.control_type == "Button" and b.name and TIME_BTN.match(b.name)), None)
        when = tick.group(1) if tick else times[-1]
        status = (tick.group(2) or "").lower() if tick else ""
        msg = {**clean_message(words, label, chat, when), "time": when, **({"day": day} if day else {})}
        if status:                                               # ticks only on their own messages
            msg["from"], msg["status"] = "you", status
        elif not label:                                          # the label is only on the first of a run of messages
            msg["from"] = prev if prev != "you" else chat
        sure = sure or bool(status or label)
        if raw and not sure:
            msg["_unsure"] = True
        prev = msg["from"]
        if msg["text"]:
            out.append(msg)
    return out[-limit:]


# ---------------- the message box ----------------
def _composer(s, wait=0.0):
    """The message box. Right after a chat is opened (or WhatsApp woken from the tray) it can be missing for a moment
    or still be the one being replaced: `wait` seconds are given for it to appear; the focused one is preferred."""
    end = time.time() + wait
    while True:
        found = [n for n in s.nodes() if n.control_type == "Edit" and (n.name or "").startswith("Type a message")]
        if found or time.time() >= end:
            break
        time.sleep(0.3)
    for n in found:
        try:
            if n.element.CurrentHasKeyboardFocus:
                return n
        except Exception:
            pass
    return found[0] if found else None


def composer_text(s):
    comp = _composer(s)
    vp = K.pattern(comp.element, "value") if comp else None
    return ((vp.CurrentValue if vp else "") or "").replace(NBSP, " ")


def _norm(x):
    return re.sub(r"\s+", " ", str(x or "").replace(NBSP, " ").replace("’", "'")).strip()


def _clear_composer(s):
    """Empty the box: the front is taken back first if WhatsApp just lost it, and the box is checked empty."""
    from pywinauto import keyboard
    for _ in range(3):
        if not s.in_front():
            K.give_focus(s.h)
        if s.in_front():
            with ownkeys.typing():
                keyboard.send_keys("^a{DELETE}")
            time.sleep(0.25)
        if not _norm(composer_text(s)):
            return True
    return False


class OtherChat(K.AppError):
    """Another chat is open than the one approved (they clicked on it): nothing more is typed, cleared or sent."""


def _still_in(s, title, covered=False):
    """Is the approved chat still the open one? Asked before the box is touched and right before the last button. The box
    of another chat is left alone: it may hold their own draft. covered: a preview or a dialog of that chat may hide its
    header; then only another chat's header is a no."""
    t = _wait_for(s, lambda: _title(s), 1.5)
    if (t and _exact(t, title)) or (covered and not t):
        return
    raise OtherChat(f"another chat was opened meanwhile, not '{title}': stopped, nothing sent",
                    hint="part of the text may stand in a message box, not sent: tell them")


def _clear_here(s, title):
    """Take what this tool typed out of the box, if it is still the approved chat's. Before it typed anything, what stands
    there is theirs: it is left alone."""
    if getattr(s, "typed", False) and _exact(_title(s) or "", title) and _clear_composer(s):
        s.typed = False
        _note_left(title)


def _no_file_waiting(s):
    """A file in its preview, not sent: it must not go out with what is sent now, and it is theirs to send or to close."""
    end = time.time() + 1.5                                      # (just after a chat is opened, the Send of the one before can still be drawn)
    while _preview_open(s):
        if time.time() < end:
            time.sleep(0.25)
            continue
        raise K.AppError("a file is waiting to be sent in that chat: nothing sent, and it was left as it is", hint="they send it or close its preview first")


class TheirDraft(K.AppError):
    """Words of theirs, not sent, stand in the box: they are neither sent nor cleared, so nothing is done there."""


def _box_words(s):
    """What stands in the message box, once it stands still. Just after a chat is opened it can read empty for a moment, or
    still be the box of the chat before: empty counts after half a second, words after one and a half."""
    words = composer_text(s)
    since, end = time.time(), time.time() + 5.0
    while time.time() < end and time.time() - since < (1.5 if _norm(words) else 0.5):
        time.sleep(0.25)
        now = composer_text(s)
        if _norm(now) != _norm(words):
            words, since = now, time.time()
    return words


def _no_draft(s, undo=None, wait=0.0):
    """With words of theirs in the box, a Send on the page may be the chat's own, and a file takes them as its caption. So
    nothing goes out while they stand there. What an earlier run of this tool left there (_note_left) is cleared."""
    _composer(s, wait=wait)
    words, title = _box_words(s), _title(s)
    ours = bool(title) and _was_left(title, words)
    if title and not ours:
        _note_left(title)                                        # (gone, or changed by them: from now on what stands there is theirs)
    if not _norm(words):
        return
    if ours:
        s.let_activate()
        comp = _composer(s)
        if comp and K.give_focus(s.h) and K.take_focus(comp) and s.in_front() and _exact(_title(s) or "", title) and composer_text(s) == words and _clear_composer(s):
            _note_left(title)
            return
    if undo:
        undo()
    if ours:
        raise K.AppError("words this tool left in that chat's box could not be cleared: nothing sent", hint="try again")
    # (how long, not which words: this answer is kept in logs)
    raise TheirDraft(f"an unsent draft of theirs stands in that chat ({len(_norm(words))} characters): nothing sent, and it was left as it is",
                     hint="tell them: they send it or clear it first, then prepare this again")


CAPTION = re.compile(r"^(?:Add a caption|Type a message)")


def _captions(s):
    """What stands in the boxes a file's caption can be in, the empty ones left out."""
    out = [_norm(composer_text(s))]
    for n in _uniq(s):
        if n.control_type == "Edit" and CAPTION.match(n.name or ""):
            vp = K.pattern(n.element, "value")
            v = _norm(vp.CurrentValue if vp else "")
            out.append("" if v == _norm(n.name) else v)
    return {x for x in out if x}


def _preview_open(s):
    """Is a file's preview open over the chat? Its caption box looks like the message box and its button is Send too, but
    an empty message box has no Send button."""
    return not _norm(composer_text(s)) and _send_button(s) is not None


def _type_into_composer(s, title, text):
    """With WhatsApp in front and the box focused: refuse if words of theirs stand in it (TheirDraft), type the
    text only while WhatsApp keeps the focus, and read it back. True if the box holds exactly the text.
    Just after a chat switch or a wake from the tray, WhatsApp re-renders the box while the first keys arrive: it is let
    settle before typing, and the read-back is polled for a moment instead of read once."""
    comp = _composer(s, wait=4.0)
    if not comp:
        # a chat sometimes opens before its box has loaded: it is opened once more and given a few seconds more
        try:
            _open_named(s, _Approved(title))
        except Exception:
            pass
        comp = _composer(s, wait=5.0)
    if not comp:
        raise K.AppError(f"'{title}' has no message box (a channel, or a chat you cannot write to): nothing sent")
    time.sleep(0.6)                                              # let the freshly opened chat finish rendering the box
    comp = _composer(s, wait=2.0) or comp
    if not K.give_focus(s.h) or not K.take_focus(comp) or not s.in_front():
        raise K.AppError("the message box did not take the focus: nothing typed, nothing sent", hint="try again")
    _still_in(s, title)
    if not getattr(s, "typed", False):                           # (later the box holds what this tool typed)
        _no_draft(s)
    s.typed = True
    if not _clear_composer(s):                                   # (nothing is typed behind what still stands there)
        return False
    time.sleep(0.2)
    _note_left(title, text, part=True)                           # (first: this run may be ended while it types)
    typed = K.type_text(text, s.in_front)
    want, got, raw = _norm(text), "", ""
    end = time.time() + 3.5                                      # (the box can read '' for a moment after typing)
    while time.time() < end:
        time.sleep(0.3)
        raw = composer_text(s)
        got = _norm(raw)
        if got == want:
            break
    if got and _exact(_title(s) or "", title):                   # (else another chat's box was read)
        _note_left(title, raw if want.startswith(got) else "")   # (with words of theirs in it, the box is theirs)
    s.last_readback = {"typed": typed, "front": s.in_front(), "box": len(got)}
    return typed and got == want


# ---------------- commands ----------------
@cli.command("chats", "recent chats: name, when, last message, unread count (read-only; opens nothing)", safe=True, launch=False,
             args=[("--limit", {"type": int, "default": 15}), ("--unread", {"action": "store_true", "help": "only chats with unread messages"}),
                   ("--no-last", {"action": "store_true", "help": "leave the last messages out"}),
                   ("--archived", {"action": "store_true", "help": "the archived chats instead"})], example=["--limit", "5", "--no-last"])
def chats(a):
    with K._Lock(app.name), session() as s:
        _search(s)
        rows, note = _archived(s, a.limit) if a.archived else (_rows(s), "")
        rows = [r for r in rows if r["unread"] or not a.unread][:a.limit]
        return {"count": len(rows), "chats": _public(rows, last=not a.no_last), **({"note": note} if note else {})}


def _archived(s, limit):
    """The archived chats (the Archived button of the list), read page by page: (rows, what to say about them)."""
    _tab(s, "Chats")
    old = {_rid(r["_node"]) for r in _rows(s)}                   # (the usual list may stay in the page behind it)
    b = _one(s, name="Archived")
    if b is None:
        return [], "WhatsApp shows no Archived section: nothing is archived"
    if not K.toggle_on(b):
        raise K.AppError("the archived chats did not open", hint="repair with `tree --filter Archived`")
    try:
        new = lambda: [r for r in _rows(s) if _rid(r["_node"]) not in old]
        rows = _wait_for(s, new, 4.0)
        if not rows:
            raise K.AppError("the Archived section opened and no chat could be read in it", hint="`show chats`, and they press Archived")
        key = lambda r: (r["chat"], r["when"], r["last"])
        sc, still, until = _scroller(rows[0]["_node"]), 0, time.time() + 15
        while sc is not None and still < 2 and len(rows) < limit and time.time() < until:
            _scroll(sc, DOWN); time.sleep(0.4)
            have = {key(r) for r in rows}
            more = [r for r in new() if key(r) not in have]
            still = 0 if more else still + 1
            rows += more
        return rows, "" if still >= 2 else "there may be more further down"
    finally:
        _tab(s, "Chats")


def _scroller(node, most=14):
    """The scroll pattern of the nearest thing around a row that scrolls (the chat list, the messages), or None."""
    for _ in range(most):
        if node is None:
            return None
        p = K.pattern(node.element, "scroll")
        try:
            if p and p.CurrentVerticallyScrollable:
                return p
        except Exception:
            pass
        node = getattr(node, "parent", None)
    return None


UP, DOWN = 0, 3                                                  # a page back, a page on (UIA ScrollAmount); 2 is "not sideways"


def _scroll(sc, way):
    try:
        sc.Scroll(2, way)
        return True
    except Exception:                                            # (at its end, or it went away)
        return False


def _all_unread(s, until):
    """Every unread chat: WhatsApp's own "Unread" filter above the list, read page by page, and the filter that was on
    put back. (the rows, whether that is all of them), or (None, False) if the filter could not be used."""
    box = _one(s, name="Chat filters", types=("Group",))
    btns = [n for n in K.walk(box, max_depth=3, max_nodes=40) if n.control_type == "Button" and n.name] if box is not None else []
    only = next((b for b in btns if re.match(r"^Unread\b", b.name)), None)
    if only is None:
        return None, False

    def is_on(b):
        p = K.pattern(b.element, "toggle")
        return bool(p and p.CurrentToggleState == 1)
    was = next((b for b in btns if is_on(b)), None) or next((b for b in btns if b.name == "All"), None)
    if was is None:
        return None, False
    was, mine = was.name, is_on(only)
    try:
        if not mine:
            K.press(only)
        last = [None]

        def filtered():
            rows = _rows(s)
            names = [r["chat"] for r in rows]
            ok = names == last[0] and all(r["unread"] for r in rows)
            last[0] = names
            return (rows,) if ok else None                       # (an empty list is an answer too)
        got = _wait_for(s, filtered, 4.0, every=0.4)
        if not got:
            return None, False
        key = lambda r: (r["chat"], r["when"], r["last"])            # (two chats may have the same name)
        rows, have = list(got[0]), {key(r) for r in got[0]}
        sc, still, whole = _scroller(rows[0]["_node"]) if rows else None, 0, True
        while sc is not None and still < 2:
            if time.time() > until:
                whole = False
                break
            _scroll(sc, DOWN); time.sleep(0.4)
            new = [r for r in _rows(s) if r["unread"] and key(r) not in have]
            still = 0 if new else still + 1
            rows += new; have |= {key(r) for r in new}
        return rows, whole
    finally:
        if not mine:
            b = next((n for n in _uniq(s) if n.control_type == "Button" and n.name == was), None)
            if b is not None:
                K.press(b)


@cli.command("unread", "chats with unread messages and their last message (read-only; opens nothing, so they stay unread): those among the chats the list "
             "shows now; --all finds older ones too, with WhatsApp's own Unread filter", safe=True,
             launch=False, args=[("--all", {"action": "store_true", "help": "also the older ones, further down the list"})], example=[])
def unread(a):
    with K._Lock(app.name), session() as s:
        _search(s)
        drawn = _rows(s)
        rows, whole, why = [r for r in drawn if r["unread"]], False, ""
        if a.all:
            more, whole = _all_unread(s, time.time() + 20)
            if more is None:
                why = "the Unread filter could not be used, so "
            else:
                rows = more
        return {"count": len(rows), "messages": sum(r["unread"] for r in rows), "chats": _public(rows),
                **({} if whole else {"note": f"{why}at least these: only the newest chats were looked at" + ("" if a.all else " (`unread --all` looks further down)")})}


@cli.command("peek", "a chat's last message from the chat list, without opening it (it stays unread)", launch=False,
             args=[("name", {"help": "the chat name"})])
def peek(a):
    with K._Lock(app.name), session() as s:
        vp, exact, rows = _find_chat(s, "(You)" if K.fold(a.name) in ME else a.name)
        try:
            if K.fold(a.name) in ME:
                exact = [r for r in rows if r["chat"].endswith("(You)")]
            if len(exact) != 1:
                raise K.AppError(_no_single(a.name, exact), hint=_near(rows, exact))
            return _public(exact)[0]
        finally:
            vp.SetValue("")


def _joined(older, newer):
    """Two readings of the same chat, one screen apart, as one list: where they overlap, the messages are there once.
    (the list, whether they did overlap). A message at the top of a screen does not show whose it is or its day:
    the messages before it say so."""
    key = lambda m: (m["text"], m["time"])
    a, b, out, met = [key(m) for m in older], [key(m) for m in newer], None, False
    for i in range(len(a)):
        n = min(len(a) - i, len(b))
        if a[i:i + n] == b[:n]:
            out, met = older[:i + n] + newer[n:], True
            break
    out = [dict(m) for m in (out if met else older + newer)]
    for before, m in zip(out, out[1:]):
        if met:
            if m.get("_unsure") and not before.get("_unsure") and before["from"] != "you":
                m["from"] = before["from"]; m.pop("_unsure")
            if before.get("day") and not m.get("day"):
                m["day"] = before["day"]
    return out, met


def _older(s, chat, limit, until):
    """The messages of the open chat further back than the screen, by scrolling its pane up a page at a time.
    (messages oldest first, what to say about how far it got)."""
    got = _messages(s, chat, 400, raw=True)
    rows = _msg_rows(s)
    sc = _scroller(rows[0][0]) if rows else None
    if sc is None:
        return got, "" if not rows else "only the messages on screen: this chat could not be scrolled"
    note, first = "", lambda ms: [(m["text"], m["time"]) for m in ms[:2]]
    try:
        while len(got) < limit:
            if time.time() > until:
                note = "older messages were not reached in time"
                break
            before = first(got)
            _scroll(sc, UP)
            page = _wait_for(s, lambda: (lambda p: p if p and first(p) != before else None)(_messages(s, chat, 400, raw=True)), 5.0, every=0.4)
            if not page:
                note = "nothing older came up: the chat starts here, or the rest is only on their phone"
                break
            time.sleep(0.3)
            page = _messages(s, chat, 400, raw=True) or page     # (rows still loading a moment ago)
            joined, met = _joined(page, got)
            if len(joined) <= len(got):
                note = "nothing older came up: the chat starts here, or the rest is only on their phone"
                break
            got = joined
            if not met:
                note = "a few messages may be missing in between"
    finally:
        try:
            sc.SetScrollPercent(-1, 100)                         # the newest in view again
        except Exception:
            pass
    return got, note


@cli.command("read", "the last messages of a chat; with --older also those further back than the screen (--limit says how many). Opens it, which marks it read on "
             "their phone too: say so if it had unread ones",
             launch=False, timeout=100, args=[("name", {}), ("--limit", {"type": int, "help": "how many: 12, or 60 with --older; 300 at most"}),
                                              ("--older", {"action": "store_true", "help": "scroll back past the screen"})])
def read(a):
    limit = max(1, min(300, a.limit or (60 if a.older else 12)))
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        time.sleep(0.6)
        if a.older:
            msgs, note = _older(s, t, limit, time.time() + 50)
            msgs = [{k: v for k, v in m.items() if k != "_unsure"} for m in msgs[-limit:]]
        else:
            msgs = _messages(s, t, limit)
            note = "only the messages on screen (`read --older` goes further back)" if len(msgs) < limit else ""
        return {"chat": t, "count": len(msgs), "messages": msgs, **({"note": note} if note else {})}


@cli.command("open-chat", "show WhatsApp in front, on a chat, for them to look at", launch=False, args=[("name", {})])
def open_chat(a):
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        s.keep_open()
        return {"chat": t}


@cli.command("send", "send a WhatsApp message, in two steps: `send \"<chat>\" <text>` prepares it and gives the question to ask them; "
             "after their spoken yes, `send --confirm <id>` sends it. The tool checks their yes itself: never confirm without asking.",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("text", {"nargs": "*"}), ("--confirm", {"help": "the id from the prepare step"})])
def send(a):
    if not a.confirm:
        text = " ".join(a.text or []).strip()
        if not a.name or not text:
            raise K.AppError("give the chat and the text", hint='send "Sam" See you at eight', code=2)
        with K._Lock(app.name), session() as s:
            chat = _resolve(s, a.name)
            called = _called(s, chat)
            what = {"do": "send", "chat": chat, "text": text}
            others = _sure_who(s, what, chat)
        r = gate.prepare(what, ask=f'Send "{text}" to {called}?', command="whatsapp.py send")
        return {**r, **({"fits_too": others[:8]} if others else {})}
    what = gate.take(a.confirm, do="send")                       # their own yes, after the question, or an error
    try:
        return _do_send(what)
    except (MaybeOut, TheirDraft):                               # Send was pressed: never again on this yes; or the box is theirs to empty first
        raise
    except K.AppError as e:
        # nothing went out (the box did not take the text, the focus was lost): their yes stands for this same message
        if "nothing sent" in str(e) and gate.give_back():
            raise K.AppError(str(e), hint=f"their yes still stands: run `send --confirm {a.confirm}` again in a few seconds, WITHOUT asking them again")
        raise


def _sure_who(s, what, chat):
    """Marks what an order they just gave says (only_one), if no other chat could be meant and it is one person, not a group: then that
    order is the yes. The other chats it could have been, or None if there was no such order."""
    others = _others(s, chat) if gate.told(what) else None
    if others == [] and _what_it_is(s, chat)[1] in ("contact", "business"):
        what["only_one"] = True
    return others


def _others(s, chat):
    """The other chats that the first word of this one's name fits too ("Sam" for Sam Costa: Sam Kim, Sam and Lee), or
    None if that could not be told."""
    w = next((w for w in re.findall(r"[a-z0-9']+", K.fold(chat)) if len(w) > 1), None)
    if not w:
        return None
    try:
        vp, _, rows = _find_chat(s, w)
        vp.SetValue("")
    except Exception:
        return None
    names = [r["chat"] for r in rows if re.search(r"\b" + re.escape(w) + r"\b", K.fold(r["chat"]))]
    mine = next((n for n in names if _exact(n, chat)), None)
    if mine is None:                                             # (its own search does not show it: something is off)
        return None
    names.remove(mine)
    return names


def _do_send(what, extra=None, ended=None):
    if K.testing():                                              # (notes to themselves and rules send without a question)
        raise K.AppError("a test round sends nothing: nothing sent")
    with _Going("the message", give_back=True, ended=ended) as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        if what.get("person") and _kind(s) in ("group", "community", "channel"):      # (a rule is for one person)
            raise K.AppError(f"'{title}' is a {_kind(s)}, and a rule is for one person: nothing sent", hint="`send` with its own yes, and `allowed --stop <rule>`")
        _no_file_waiting(s)                                      # a file that was not sent: it must not go out with this message
        s.let_activate()                                         # the one moment WhatsApp may take the focus
        ok = False
        for attempt in range(3):                                 # (a focus change is over in a second: tried again before giving up)
            _still_in(s, title)
            try:
                ok = _type_into_composer(s, title, what["text"])
            except (OtherChat, TheirDraft):
                raise
            except K.AppError:
                if attempt == 2:
                    raise
                ok = False
            if ok:
                break
            _clear_here(s, title)
            time.sleep(1.2)
        if not ok:
            rb = getattr(s, "last_readback", {})
            raise K.AppError("the message box did not match the approved text (a focus change or their typing got in): cleared, nothing sent "
                             f"(typed={rb.get('typed')}, in front={rb.get('front')}, {rb.get('box')} characters in the box)",
                             hint="try the same command again")
        btn = next((n for n in s.nodes() if n.control_type == "Button" and n.name == "Send"), None)
        inv = K.pattern(btn.element, "invoke") if btn else None
        if not inv:
            _clear_here(s, title)
            raise K.AppError("the Send button was not found: cleared, nothing sent", hint="repair with `tree --filter Send`")
        before = _own_rows(s)
        if _norm(composer_text(s)) != _norm(what["text"]):     # last look: Send only with exactly the approved text
            _clear_here(s, title)
            raise K.AppError("the message box changed just before Send: cleared, nothing sent", hint="try the same command again")
        _still_in(s, title)                                      # ...and only in the approved chat
        try:
            going.press(inv.Invoke, {"chat": title, "chars": len(what["text"]), **(extra or {})})
        except K.AppError:                                       # (too late to press it)
            _clear_here(s, title)
            raise
        time.sleep(1.0)
        if not _norm(composer_text(s)):
            _note_left(title)
        _see_tick(s, going, before, [what["text"]])
    return {"sent_to": title, "text": what["text"]}


def _open_by_its_entry(s):
    """WhatsApp opened the way a person opens it (its own start entry, which brings the running app up and online), in front
    for these seconds. Background puts it back in the tray afterwards if that is where it was."""
    try:
        app.start()
        time.sleep(2.5)
        s.u.ShowWindow(s.h, 9)
        K.give_focus(s.h)
    except Exception:
        pass


def _letters(x):
    """Only the letters and digits: the page leaves out emoji and the signs of bold or a list."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKC", str(x or "")).casefold() if c.isalnum())


def _tick_of(row):
    """What their own message's time button says ("sent", "delivered", "read", "pending"), "" for anyone else's."""
    for c in K.walk(row, max_depth=6, max_nodes=80):
        m = TIME_BTN.match(c.name or "") if c.control_type == "Button" else None
        if m and m.group(2):
            return m.group(2).lower()
    return ""


def _own_rows(s):
    """Their own messages among the last ones on screen: [(its letters, its tick)], oldest first."""
    return [(_letters(_plain(raw)), st) for p, raw in _msg_rows(s, last=8) for st in [_tick_of(p)] if st]


def _just_now(raw):
    """Is the time a message ends with this minute, or one of the two before it?"""
    times = re.findall(r"(\d{1,2}):(\d{2})", raw)
    if not times:
        return False
    n = time.localtime(time.time())
    return ((n.tm_hour * 60 + n.tm_min) - (int(times[-1][0]) * 60 + int(times[-1][1]))) % 720 <= 2


def _went_out(s, before, texts, wait):
    """Did what was just sent leave the PC? "out" once the last of their own messages is a new one, holds these words and
    has a tick (sent, delivered or read); "pending" if not within `wait` seconds. `before`: _own_rows from before Send
    was pressed (the same words sent earlier are not this message); None for a chat not read before: its time then
    has to be this minute's. `texts`: any of them will do; none, for a photo without words."""
    want = [w for x in texts for w in (_letters(x)[:40], _letters(x)[-30:]) if w]
    had = collections.Counter(w for w, _ in before or [])
    end = time.time() + wait
    while time.time() < end:
        try:
            if before is None:
                own = [(_letters(_plain(raw)), st) for p, raw in _msg_rows(s, last=8) for st in [_tick_of(p)] if st and _just_now(raw)]
            else:
                own = _own_rows(s)
            if own:
                words, st = own[-1]
                new = collections.Counter(w for w, _ in own)[words] > had[words]
                if new and st in ("sent", "delivered", "read") and (not want or any(w in words for w in want)):
                    return "out"
        except Exception:
            pass
        time.sleep(1.2)
    return "pending"


def _see_tick(s, going, before, texts, wait=8.0):
    """After Send: watch what was sent until it has its tick, or say that it may still be waiting. The chat it went to is open."""
    if _went_out(s, before, texts, wait) != "out":
        # woken from the tray by this tool WhatsApp can stay offline, with the message waiting in the chat; opened
        # the way a person opens it, it reconnects and sends what waits. So it is opened that way and the same
        # message is watched for longer. It is never sent a second time: it would arrive twice.
        _open_by_its_entry(s)
        if _went_out(s, before, texts, max(1.0, min(30.0, going.left() - 8))) != "out":
            s.keep_open()                                        # left open: it sends what waits once it is back online
            raise going.maybe("WhatsApp took it and shows no tick on it yet; it waits in the chat and goes out by itself when WhatsApp is back online (left open for that)")
    going.out = True


def _wake_app(max_age_h=2.0):
    """Before a message that goes out with nobody watching: WhatsApp left in the tray for hours can hold a dead
    connection and fail the send. If it has been running that long with no window shown (nothing of theirs is open in
    it, no call either), it is started afresh."""
    import psutil
    procs = [q for q in psutil.process_iter(["name", "create_time"]) if (q.info["name"] or "").lower() == app.process.lower()]
    if not procs or time.time() - min(q.info["create_time"] for q in procs) < max_age_h * 3600 or K.top_windows([q.pid for q in procs]):
        return
    for q in procs:
        try:
            q.kill()
        except psutil.Error:
            pass
    time.sleep(2.5)
    app.start()
    time.sleep(18)                                               # it loads its chats and connects


STANDING = os.path.join(K.P.STATE, "whatsapp-standing.json")
SCHEDULE = os.path.join(K.P.CONFIG, "schedule.json")


def _read_json(path, default):
    try:
        with open(path, encoding="utf-8-sig") as f:          # (a file saved with a byte-order mark still reads)
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path, value):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:              # plain UTF-8, no byte-order mark: the scheduler reads it
        json.dump(value, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


LEFTOVER = os.path.join(K.P.STATE, "whatsapp-left.json")


def _left():
    d = _read_json(LEFTOVER, {})
    return d if isinstance(d, dict) else {}


def _note_left(chat, text="", part=False):
    """Words this tool typed into a chat's box and has not seen leave it: kept (the chat, the words, nothing else) until the box
    is seen without them, so that a run that broke off is not taken for a draft of theirs. part: how far it got is not known."""
    notes = _left()
    if not text and chat not in notes:
        return
    notes.pop(chat, None)
    if text:
        notes[chat] = {"text": text, **({"part": True} if part else {})}
    try:
        _write_json(LEFTOVER, notes) if notes else os.remove(LEFTOVER)
    except OSError:
        pass


def _was_left(chat, words):
    """Is what stands in this chat's box what this tool left there: exactly that, or, where it was cut off while typing, the beginning of it?"""
    note = _left().get(chat)
    if not isinstance(note, dict) or not _norm(words):
        return False
    return _norm(note.get("text")).startswith(_norm(words)) if note.get("part") else _norm(words) == _norm(note.get("text"))


class _files:
    """One command at a time reads and rewrites the standing and schedule files (a send finishing while another
    message is being confirmed must not write over it)."""
    def __enter__(self):
        import msvcrt
        self.f, self.held = open(os.path.join(K.P.STATE, "whatsapp-files.lock"), "a+"), False
        for _ in range(100):
            try:
                self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1); self.held = True; break
            except OSError:
                time.sleep(0.05)
        return self

    def __exit__(self, *a):
        try:
            import msvcrt
            self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        self.f.close()


def _standing():
    v = _read_json(STANDING, [])
    return v if isinstance(v, list) else []


def _schedule():
    """The schedule's entries. A file that is there but cannot be read is an error, never an empty list: writing
    back would wipe everything else scheduled."""
    if not os.path.exists(SCHEDULE):
        return []
    v = _read_json(SCHEDULE, None)
    if not isinstance(v, list):
        raise K.AppError("the schedule file cannot be read, so nothing was changed", hint="fix self/settings/schedule.json first (it must be a JSON list)")
    return v


@cli.command("schedule-send", "a message to send LATER at an exact time without asking again, in two steps like send: "
             '`schedule-send "<chat>" --at "YYYY-MM-DD HH:MM" <text>` prepares it and gives the question to ask them; after their spoken yes, '
             "`schedule-send --confirm <id>` records it. It then goes out by itself, exactly that text to that chat at that time "
             "(within 30 minutes of it, once), and tells them if it failed or was missed. Never confirm without asking.",
             launch=False, args=[("name", {"nargs": "?"}), ("text", {"nargs": "*"}), ("--at", {"help": "YYYY-MM-DD HH:MM, local time"}),
                                 ("--confirm", {"help": "the id from the prepare step"})])
def schedule_send(a):
    if not a.confirm:
        text = " ".join(a.text or []).strip()
        if not a.name or not text or not a.at:
            raise K.AppError("give the chat, the time and the text", hint='schedule-send "Sam" --at "2027-03-08 10:00" See you at eight', code=2)
        try:
            when = time.mktime(time.strptime(a.at.strip(), "%Y-%m-%d %H:%M"))
        except ValueError:
            raise K.AppError("the time must be YYYY-MM-DD HH:MM", hint='--at "2027-03-08 10:00"', code=2)
        if when < time.time() + 60:
            raise K.AppError("that time has passed", hint="give a time in the future", code=2)
        with K._Lock(app.name), session() as s:
            chat = _resolve(s, a.name)
            called, what = _called(s, chat), {"chat": chat, "text": text, "at": time.strftime("%Y-%m-%d %H:%M", time.localtime(when)), "do": "schedule"}
            _sure_who(s, what, chat)
        at = time.strftime("%Y-%m-%d %H:%M", time.localtime(when))      # (the schedule compares the day as text: "2027-1-6" would never come)
        hm = at.split(" ")[1]
        nice = time.strftime("%A %d %B", time.localtime(when)).replace(" 0", " ")
        return gate.prepare(what,
                            ask=f'Send "{text}" to {called} on {nice} at {hm}, by myself, without asking again?', command="whatsapp.py schedule-send")
    what = gate.take(a.confirm, do="schedule")
    day, hm = what["at"].split(" ")
    sid = "msg-" + time.strftime("%m%d%H%M%S")
    until = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.mktime(time.strptime(what["at"], "%Y-%m-%d %H:%M")) + 30 * 60))
    _schedule()                                                  # (unreadable means nothing is recorded at all)
    with _files():
        _record_new(sid, what, until, day, hm)
    gate.done({"chat": what["chat"], "chars": len(what["text"]), "scheduled": what["at"], "standing": sid})
    return {"scheduled": sid, "to": what["chat"], "at": what["at"], "text": what["text"]}


def _record_new(sid, what, until, day, hm):
    sched = _schedule()
    items = _standing()
    items.append({"id": sid, "chat": what["chat"], "text": what["text"], "from": what["at"], "until": until,
                  "approved_by": f"their spoken yes on {time.strftime('%Y-%m-%d %H:%M')} to this chat, text and time (asked, or ordered so in words)", "sent": None})
    _write_json(STANDING, items)
    sched.append({"name": f"WhatsApp {sid}", "at": hm, "on": day, "within": 30,
                  "run": ["{ABILITY:whatsapp}/whatsapp.py", "send-standing", sid]})
    _write_json(SCHEDULE, sched)


# ---- notes to their own chat, without asking: on when they want them, for their own chat only; every note is logged;
# a message to anyone else still needs its own yes, always ----
SELF = os.path.join(K.P.CONFIG, "whatsapp-self.json")
SELF_MAX_DAY, SELF_MAX_CHARS = 8, 700


def _self_allowed():
    """Since when notes to themselves are on, or None."""
    d = _read_json(SELF, None)
    return d if isinstance(d, dict) and d.get("allowed") is True else None


def _sent_today(key, value):
    """How many messages went out today under a rule, or as notes to themselves (the log of what was done)."""
    day, n = time.strftime("%Y-%m-%d"), 0
    try:
        with open(gate.log, encoding="utf-8") as f:
            for ln in f:
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                if e.get(key) == value and "chars" in e and str(e.get("at", "")).startswith(day):
                    n += 1
    except OSError:
        pass
    return n


@cli.command("self-notes", "notes to THEIR OWN chat: `self-notes allow` turns them on at once, when they want them (nobody else gets them, so nothing is asked), "
             "`self-notes stop` turns them off, `self-notes status` says which. Only their own chat, ever.",
             launch=False, args=[("what", {"choices": ["allow", "stop", "status"]}), ("--confirm", {"help": "from when it still asked: taken and ignored"})])
def self_notes(a):
    if a.what == "status":
        d = _self_allowed()
        return {"allowed": bool(d), "since": (d or {}).get("since"), "sent_today": _sent_today("standing", "self-notes"), "most_a_day": SELF_MAX_DAY}
    if a.what == "stop":
        _write_json(SELF, {"allowed": False, "since": time.strftime("%Y-%m-%d %H:%M")})
        return {"allowed": False}
    if not _self_allowed():
        stop = _no_ask("notes to their own chat")
        if stop:
            return stop
        _write_json(SELF, {"allowed": True, "since": time.strftime("%Y-%m-%d %H:%M")})
        _did({"self_notes": "allowed"}, "`self-notes stop` turns the notes to their own chat off")
    return {"allowed": True, "how": "whatsapp.py note-to-self <text>"}


def _at_the_pc():
    "a key or the mouse in the last five minutes, or a film, a game or a call for two hours; not known counts as there (as in features/presence/notify.js)"
    try:
        with open(K.P.data("idle.txt"), encoding="utf-8") as f:
            idle = float(f.read())
    except (OSError, ValueError):
        return True
    if idle < 300 or idle >= 7200:
        return idle < 300
    try:
        with open(K.P.data("activity.jsonl"), "rb") as f:
            f.seek(max(0, f.seek(0, 2) - 4000))
            now = json.loads(f.read().splitlines()[-1])
        return bool(now.get("fs") or now.get("mic"))
    except (OSError, ValueError, IndexError, AttributeError):
        return False


@cli.command("note-to-self", "send a short note to THEIR OWN chat, with no question, once it is on (`self-notes allow`). For what they asked to be "
             "told of: a parcel that arrived, a result, a reminder of theirs. One or two sentences, plain text.",
             launch=False, timeout=SENDING, args=[("text", {"nargs": "+"})])
def note_to_self(a):
    if not _self_allowed():
        raise K.AppError("notes to their own chat are not allowed yet", hint="if they asked for such a note, `self-notes allow` turns them on, with no question")
    # (a routine writes here directly, past the app's own check, features/presence/notify.js: at the PC they need no note. Asked for in
    # the conversation itself, it goes)
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1" and _at_the_pc():
        raise K.AppError("they are at the PC, so no note was sent", hint="not again later: end with it as your answer (TELL:), it is told here")
    used = _in_use()
    if used:
        raise K.AppError(f"WhatsApp is in use ({used}), so nothing was sent", hint="later, by itself: a note never gets in their way")
    text = " ".join(a.text).strip()
    if not text:
        raise K.AppError("give the text", code=2)
    if len(text) > SELF_MAX_CHARS:
        raise K.AppError(f"too long for a note ({len(text)} characters, at most {SELF_MAX_CHARS})", hint="one or two sentences")
    if _sent_today("standing", "self-notes") >= SELF_MAX_DAY:
        raise K.AppError(f"the daily limit of {SELF_MAX_DAY} notes is reached", hint="tell them the rest when they next talk to you")
    _wake_app()
    with K._Lock(app.name), session() as s:
        title = _open_named(s, "me")
        if not title.endswith("(You)"):                          # (never anyone else's chat on this path)
            raise K.AppError("their own chat was not found, so nothing was sent", hint="open it once in WhatsApp (New chat > Message yourself)")
    r = _do_send({"chat": "me", "text": text}, extra={"standing": "self-notes"})
    return {"sent_to": r.get("sent_to"), "text": text, "left_today": SELF_MAX_DAY - _sent_today("standing", "self-notes")}


# ---- messaging someone for them, by a rule they approved once: who, about what, until when, how many a day. Inside it the
# messages are written without asking; outside it (another person, another subject, after the last day) each needs its yes ----
RULES = os.path.join(K.P.CONFIG, "whatsapp-rules.json")
RULE_MAX_CHARS = 500


def _rules():
    d = _read_json(RULES, [])
    return d if isinstance(d, list) else []


@cli.command("allow", "a RULE for messaging one person without asking each time: `allow \"<chat>\" --about \"what the messages are about\" --until "
             "\"YYYY-MM-DD HH:MM\" (or never: until they stop it) [--a-day 5]` prepares it and gives the ONE question to ask them; after their spoken yes, `allow --confirm <id>` "
             "records it. From then on `send-allowed <rule> <text>` sends what you write to that person, about that subject only, until that time. "
             "Never confirm without asking; never make the subject wider than what they asked for.",
             launch=False, args=[("name", {"nargs": "?"}), ("--about", {"help": "the subject, in their words"}), ("--until", {"help": "YYYY-MM-DD HH:MM, local time"}),
                                 ("--a-day", {"type": int, "default": 5}), ("--confirm", {"help": "the id from the prepare step"})])
def allow(a):
    if not a.confirm:
        if not a.name or not a.about:
            raise K.AppError("give the person and what it is about", hint='allow "Robin" --about "a parcel of mine was delivered" [--until "2027-03-12 20:00"]', code=2)
        until = (a.until or "never").strip()
        forever = until.lower() in ("never", "always", "none", "")
        if not forever:
            try:
                end = time.mktime(time.strptime(until, "%Y-%m-%d %H:%M"))
            except ValueError:
                raise K.AppError("the time must be YYYY-MM-DD HH:MM, or never", code=2)
            if end < time.time() + 600:
                raise K.AppError("that time has passed", code=2)
            until = time.strftime("%Y-%m-%d %H:%M", time.localtime(end))       # (it is compared as text: "2027-1-6" would not end before October)
        if K.fold(a.name) in ME:
            raise K.AppError("their own chat needs no rule", hint="note-to-self <text>")
        with K._Lock(app.name), session() as s:
            chat, kind = _what_it_is(s, a.name)
            if kind in ("group", "community", "channel"):
                raise K.AppError(f"'{chat}' is a {kind}: a rule is for one person", hint="`send` asks for each message to it")
        n = max(1, min(12, a.a_day))
        nice = "until you tell me to stop" if forever else "until " + time.strftime("%A %d %B at %H:%M", time.localtime(end)).replace(" 0", " ")
        about = " ".join(a.about.split())[:200]
        return gate.prepare({"do": "rule", "chat": chat, "about": about, "until": "" if forever else until, "a_day": n},
                            ask=f"Shall I message {_called(s, chat)} myself, without asking each time, about {about}, {nice}, at most {n} a day?", command="whatsapp.py allow")
    what = gate.take(a.confirm, do="rule")
    with _files():
        rules = _rules()
        rid = base = K.fold(what["chat"]).split()[0][:12].strip() + "-" + time.strftime("%m%d%H%M%S")
        n = 1
        while any(x.get("id") == rid for x in rules):            # (the id decides who gets the message)
            n += 1
            rid = f"{base}-{n}"
        rules.append({"id": rid, "chat": what["chat"], "about": what["about"], "until": what["until"], "a_day": what["a_day"],
                      "since": time.strftime("%Y-%m-%d %H:%M"), "approved_by": getattr(gate, "approved_by", "")[:200]})
        _write_json(RULES, rules)
    gate.done({"rule": rid, "chat": what["chat"], "about": what["about"], "until": what["until"], "scheduled": "rule"})
    return {"rule": rid, "to": what["chat"], "about": what["about"], "until": what["until"], "how": f"whatsapp.py send-allowed {rid} <text>"}


@cli.command("allowed", "the rules they approved for messaging people without asking each time (who, about what, until when); `allowed --stop <rule>` ends one",
             launch=False, args=[("--stop", {"help": "the id of a rule"})])
def allowed(a):
    if a.stop:
        with _files():                                           # (read inside the lock too: a rule approved this moment is not lost)
            rules = _rules()
            keep = [r for r in rules if r.get("id") != a.stop]
            if len(keep) == len(rules):
                raise K.AppError("no such rule", hint="`allowed` lists them")
            _write_json(RULES, keep)
        return {"stopped": a.stop}
    rules = _rules()
    now = time.strftime("%Y-%m-%d %H:%M")
    return {"rules": [{"id": r["id"], "to": r["chat"], "about": r["about"], "until": r["until"], "a_day": r["a_day"],
                       "active": not r["until"] or r["until"] >= now, "sent_today": _sent_today("rule", r["id"])} for r in rules],
            "own_chat": "notes to their own chat need no rule (note-to-self)" if _self_allowed() else "notes to their own chat are turned off"}


@cli.command("send-allowed", "send a message you wrote to the person of a rule they approved (`allowed` lists them), with no question: only about that "
             "rule's subject, in their name, short and plain. Anything else, to anyone else, goes through `send` and their yes.",
             launch=False, timeout=SENDING, args=[("rule", {}), ("text", {"nargs": "+"})])
def send_allowed(a):
    r = next((x for x in _rules() if x.get("id") == a.rule), None)
    if not r or not r.get("approved_by"):
        raise K.AppError("no such rule", hint="`allowed` lists them; `allow` asks them for a new one")
    if r["until"] and time.strftime("%Y-%m-%d %H:%M") > r["until"]:
        raise K.AppError(f"that rule ended on {r['until']}: nothing sent", hint="ask them again with `allow` if it should go on")
    text = " ".join(a.text).strip()
    if not text:
        raise K.AppError("give the text", code=2)
    if len(text) > RULE_MAX_CHARS:
        raise K.AppError(f"too long ({len(text)} characters, at most {RULE_MAX_CHARS})", hint="two or three sentences")
    hour = time.localtime().tm_hour
    if hour < 8 or hour >= 22:
        # at night nothing goes out by itself; while they are up and talking (something said in the last quarter of an
        # hour) it is their evening, not the middle of the night
        if not K.user_turns_since(time.time() - 900):
            raise K.AppError("between ten at night and eight in the morning nothing is sent to other people by a rule while they are not there", hint="send it after eight")
    if _sent_today("rule", r["id"]) >= r["a_day"]:
        raise K.AppError(f"{r['a_day']} messages went out under this rule today, which is its limit", hint="tell them instead")
    _wake_app()
    out = _do_send({"chat": r["chat"], "text": text, "person": True}, extra={"rule": r["id"]})
    return {"sent_to": out.get("sent_to"), "text": text, "rule": r["id"], "left_today": r["a_day"] - _sent_today("rule", r["id"])}


@cli.command("scheduled", "the messages waiting to be sent at their time, and the ones sent or failed; `scheduled --cancel <id>` takes one out",
             launch=False, args=[("--cancel", {"help": "the id of a waiting message"})])
def scheduled(a):
    items = _standing()
    if a.cancel:
        sched = None
        try:
            sched = _schedule()
        except K.AppError:
            pass                                                 # (an unreadable schedule is not touched; the record below is what counts)
        with _files():                                           # (looked at inside the lock: it may be going out this very moment)
            items = _standing()
            it = next((i for i in items if i.get("id") == a.cancel), None)
            if it is None:
                raise K.AppError("no such timed message", hint="`scheduled` lists them")
            if it.get("sent"):
                raise K.AppError(f"too late: it went out at {it['sent']}" + (" (its tick was not seen)" if it.get("failed") else "") + ", nothing cancelled",
                                 hint="`delete-message` can take it back for everyone, with its own yes")
            if it.get("sending"):
                raise K.AppError(f"too late: its sending began at {it['sending']}, so it may be out: nothing cancelled", hint="`read` the chat in a minute, then tell them")
            _write_json(STANDING, [i for i in items if i.get("id") != a.cancel])   # without its record it can no longer be sent
            if sched is not None:
                _write_json(SCHEDULE, [e for e in _schedule() if not (isinstance(e, dict) and e.get("name") == f"WhatsApp {a.cancel}")])
        return {"cancelled": a.cancel}
    return {"count": len(items), "messages": [{k: i.get(k) for k in ("id", "chat", "text", "from", "sent", "failed") if i.get(k)} | ({"sending_since": i["sending"]} if i.get("sending") else {}) for i in items]}


@cli.command("send-standing", "send ONE message they approved in advance (exact chat, text and time window recorded in whatsapp-standing.json "
             "with their own words). Used by scheduled tasks: `send-standing <id>`. Sends only inside its window, only once, only that exact text.",
             launch=False, timeout=SENDING, args=[("id", {})])
def send_standing(a):
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":      # (a routine could write itself an approval and send on it)
        raise K.AppError("a run nobody attends does not send on a standing approval: the schedule does that, at its time", hint="nothing sent")
    if K.testing():                                        # (before its record is touched: it still has to go out at its time)
        raise K.AppError("a test round sends nothing: nothing sent")
    def record(**change):
        """Re-read, change this one record, write: another command may have added or cancelled one meanwhile."""
        with _files():
            fresh = _standing()
            mine = next((i for i in fresh if i.get("id") == a.id), None)
            if mine is None:
                return None
            mine.update(change)
            _write_json(STANDING, fresh)
            return mine

    def once(it):
        if it.get("sent"):
            raise K.AppError("already sent: nothing done", hint="never send twice")
        if it.get("sending"):
            # another try is sending it, or was cut off while it did: it may have gone out. Never a second one.
            raise K.AppError(f"another try began at {it['sending']} and is sending it or was cut off: it may or may not have gone out, so it is not sent again",
                             hint="look at the chat, then tell them")

    items = _standing()
    if not items:
        raise K.AppError("no standing approvals recorded", hint="they must approve first")
    it = next((i for i in items if i.get("id") == a.id), None)
    if not it or not it.get("approved_by"):
        raise K.AppError("no such approved message", hint="nothing sent")
    once(it)
    now = time.time()
    t0 = time.mktime(time.strptime(it["from"], "%Y-%m-%d %H:%M"))
    t1 = time.mktime(time.strptime(it["until"], "%Y-%m-%d %H:%M"))
    if not (t0 <= now <= t1):
        raise K.AppError("outside the approved window: nothing sent", hint=f"window {it['from']} to {it['until']}")
    _wake_app()
    with _files() as lock:                                       # looked at and marked in one go: of two runs only one gets past here
        if not lock.held:
            raise K.AppError("the record of timed messages is in use: nothing sent", hint="try again in a moment")
        fresh = _standing()
        it = next((i for i in fresh if i.get("id") == a.id), None)
        if it is None:
            raise K.AppError("it was cancelled a moment ago: nothing sent", hint="nothing to do")
        once(it)
        it["sending"] = time.strftime("%Y-%m-%d %H:%M:%S")       # (first: a crash halfway never sends it twice)
        _write_json(STANDING, fresh)

    def ended(how):                                              # (the time ran out: this program is ended before the lines below)
        at = time.strftime("%Y-%m-%d %H:%M:%S")
        if how == "not":
            record(sending=None, failed=f"{at}: WhatsApp was too slow, nothing sent")
        else:
            record(sending=None, sent=at, **({"failed": "not confirmed: the time ran out"} if how == "maybe" else {}))

    try:
        r = _do_send({"chat": it["chat"], "text": it["text"]}, extra={"standing": a.id}, ended=ended)
    except MaybeOut as e:                                        # Send was pressed: it counts as sent, so it never goes twice
        record(sending=None, sent=time.strftime("%Y-%m-%d %H:%M:%S"), failed=f"not confirmed: {str(e)[:200]}")
        raise
    except Exception as e:                                       # it did not go out (the tool clears the box when it fails)
        record(sending=None, failed=f"{time.strftime('%Y-%m-%d %H:%M:%S')}: {str(e)[:200]}")
        raise
    record(sending=None, sent=time.strftime("%Y-%m-%d %H:%M:%S"))
    try:                                                         # its schedule entry has done its work (best effort: the message is out)
        with _files():
            sched = _schedule()
            if any(isinstance(e, dict) and e.get("name") == f"WhatsApp {a.id}" for e in sched):
                _write_json(SCHEDULE, [e for e in sched if not (isinstance(e, dict) and e.get("name") == f"WhatsApp {a.id}")])
    except K.AppError:
        pass
    return r


@cli.command("call", "a WhatsApp voice or video call, in two steps like send: `call \"<chat>\" [--video]` checks the chat and gives the "
             "question to ask them; after their spoken yes, `call --confirm <id>` rings that chat and brings the call to the front. "
             "Never confirm without asking: a call rings someone at once.",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("--video", {"action": "store_true"}), ("--confirm", {"help": "the id from the prepare step"})])
def call(a):
    if not a.confirm:
        if not a.name:
            raise K.AppError("give the chat", hint='call "Robin" --video', code=2)
        with K._Lock(app.name), session() as s:
            chat = _resolve(s, a.name)
            called, what = _called(s, chat), {"do": "call", "chat": chat, "kind": "video" if a.video else "voice"}
            _sure_who(s, what, chat)
        return gate.prepare(what, ask=f"{'Video' if a.video else 'Voice'} call {called}?", command="whatsapp.py call")
    what = gate.take(a.confirm, do="call")
    label = "Video call" if what["kind"] == "video" else "Voice call"
    with _Going("the call", hint="do NOT call again: it may be ringing. Look at WhatsApp first") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        btn = next((n for n in s.nodes() if n.control_type == "Button" and n.name == label), None)
        inv = K.pattern(btn.element, "invoke") if btn else None
        if not inv:
            raise K.AppError(f"the {label} button was not found: nobody was called",
                             hint="a group has one call button that can ring everyone: `open-chat` puts the group in front for them to start it; "
                                  "otherwise repair with `tree --filter call`")
        s.keep_open()                                            # the call is theirs to see: WhatsApp stays in front
        before = set(_windows())
        _still_in(s, title)
        going.press(inv.Invoke, {"chat": title, "call": what["kind"]})
        # seen: a window of WhatsApp that was not there, or a button that ends a call
        if not _wait_for(s, lambda: set(_windows()) - before or _call_now(), 10.0, every=0.5):
            raise K.AppError("no call was seen to open")
        going.out = True
    return {"calling": title, "kind": what["kind"]}


# ---------------- the page beyond the chat list: menus, panels, tabs ----------------
# Everything here works with WhatsApp behind their windows or in the tray, without the mouse:
#   a menu button ("Menu", "Attach") opens with Expand (its default action does nothing); its items press with Invoke;
#   a sidebar tab (Chats, Calls, Status, You) is a toggle; a radio button selects; the info panel's rows are buttons;
#   a message's own menu (reply, forward, star) is the context menu of an element inside its bubble.
# A menu item with a submenu (Mute notifications ▸, Add to list ▸) does not open that way: the same action is in the
# chat's info panel. The window's own title bar also has a "Close" button (it hides WhatsApp): never press a "Close"
# that is not inside the page.
ME = ("me", "myself", "you", "my own chat", "note to self", "notes")
PHONE = re.compile(r"^\+[\d\s().-]{8,20}$")                     # a number they give in full, with its country code
MESSAGE_MENU = {"Reply", "Forward", "Star", "Unstar", "Copy", "Delete"}


def _uniq(s):
    seen, out = set(), []
    for n in s.nodes():
        k = tuple(n.runtime_id or ()) or id(n)
        if k not in seen:
            seen.add(k)
            out.append(n)
    return out


def _rect(n):
    r = n.element.CurrentBoundingRectangle
    return r.left, r.top, r.right, r.bottom


def _one(s, name=None, rx=None, types=("Button",), nodes=None):
    for n in (nodes if nodes is not None else _uniq(s)):
        nm = n.name or ""
        if n.control_type in types and ((name is not None and nm == name) or (rx is not None and re.search(rx, nm))):
            return n
    return None


def _wait_for(s, test, timeout=4.0, every=0.3):
    end = time.time() + timeout
    while time.time() < end:
        got = test()
        if got:
            return got
        time.sleep(every)
    return None


def _press_one(s, name, what="nothing done", nodes=None):
    """Press the button of this name, or say plainly that it is not there."""
    b = _one(s, name=name, nodes=nodes)
    if b is None:
        raise K.AppError(f"the {name} button was not found: {what}", hint=f"repair with `tree --filter {name}`")
    return K.press(b)


def _menu_items(s):
    return {n.name: n for n in _uniq(s) if n.control_type == "MenuItem" and n.name and n.name != "System"}


def _menu_btn(s, side):
    """The "Menu" button of the chat list ("list": new group, starred, select chats) or of the open chat ("chat")."""
    btns = sorted({_rect(n): n for n in _uniq(s) if n.control_type == "Button" and n.name == "Menu"}.items())
    if not btns:
        raise K.AppError("WhatsApp's menu button was not found", hint="repair with `tree --filter Menu`")
    cancel = _one(s, name="Cancel selection")                 # while chats are being selected, a third menu: the selection's own,
    row = _rect(cancel)[1] if cancel is not None else None    # on the line of "Cancel selection"
    if side == "selection":
        mine = [n for r, n in btns if row is not None and abs(r[1] - row) < 12]
        if not mine:
            raise K.AppError("the selection's menu was not found", hint="repair with `tree --filter Menu`")
        return mine[0]
    if row is not None:
        btns = [(r, n) for r, n in btns if abs(r[1] - row) >= 12] or btns
    if side == "chat":
        if len(btns) < 2:
            raise K.AppError("no chat is open, so it has no menu")
        return btns[-1][1]
    return btns[0][1]


def _dismiss(s):
    """Close a menu left open (a context menu cannot be closed by itself without keys: another menu replaces it)."""
    if _menu_items(s):
        try:
            b = _menu_btn(s, "list")
            K.expand(b); time.sleep(0.4); K.expand(b, collapse=True); time.sleep(0.3)
        except Exception:
            pass


def _menu(s, side, item):
    """Open a menu and press one of its items (by name, accents and case aside). The items it had, if not there."""
    _dismiss(s)
    btn = _menu_btn(s, side)
    if not K.expand(btn):
        raise K.AppError("WhatsApp's menu did not open", hint="repair with `tree --filter Menu`")
    items = _wait_for(s, lambda: _menu_items(s), 3.0) or {}
    hit = next((n for k, n in items.items() if K.fold(k) == K.fold(item)), None)
    if hit is None:
        K.expand(btn, collapse=True)
        raise K.AppError(f"its menu has no '{item}'", seen=sorted(items))
    K.press(hit)
    time.sleep(0.7)


def _tab(s, name):
    """Show a section of WhatsApp (Chats, Calls, Status, Channels, Communities, You = settings and profile)."""
    b = _one(s, name=name)
    if b is None:
        raise K.AppError(f"WhatsApp has no '{name}' section here", seen=[n.name for n in _uniq(s) if n.control_type == "Button" and K.pattern(n.element, "toggle")][:10])
    if not K.toggle_on(b):
        K.press(b)
    time.sleep(0.8)


def _back(s):
    for name in ("Back", "Cancel selection"):
        b = _one(s, name=name)
        if b is not None:
            K.press(b); time.sleep(0.5)
            return True
    return False


def _close_panel(s):
    """Close the info panel or a dialog of the page: the "Close" inside the page, never the window's own (which hides
    WhatsApp; it has an automation id, sits in the title bar, and a copy of it has no place at all)."""
    nodes = _uniq(s)
    bar = next((_rect(n)[3] for n in nodes if n.control_type == "Button" and n.automation_id == "Close"), _rect(s.w.element_info)[1] + 32)
    for n in nodes:
        if n.control_type == "Button" and n.name == "Close" and not n.automation_id:
            try:
                l, t, r, btm = _rect(n)
            except Exception:
                continue
            if r > l and t >= bar:
                K.press(n); time.sleep(0.5)
                leave = _one(s, rx=r"^Discard$")                 # "Leave poll? Your edits won't be saved": yes, leave
                if leave is None and _one(s, rx=r"(?i)^leave poll\b|won.t be saved", types=("Text",)) is not None:
                    leave = _one(s, name="Leave")                # (never the Leave of anything else: a group, a call)
                if leave is not None:
                    K.press(leave); time.sleep(0.4)
                return True
    return False


def _open_named(s, name):
    """_open, where "me" (or "myself", "note to self") is their own chat. (An approved name is a chat's own: one called
    "Notes" is that chat. Only a note to themselves is approved as "me".)"""
    if K.fold(name) in (("me",) if isinstance(name, _Approved) else ME):
        vp = K.pattern(_search(s).element, "value")
        try:
            vp.SetValue("(You)"); time.sleep(1.2)
            mine = [r for r in _rows(s) if r["chat"].endswith("(You)")]
            if len(mine) != 1:
                raise K.AppError("their own chat was not found", hint="open it once in WhatsApp (New chat > Message yourself)")
            chat, s.alike = mine[0]["chat"], []
            K.open_item(mine[0]["_node"], lambda: (lambda t: bool(t) and _exact(t, chat))(_title(s)), name=chat)
            return _title(s)
        finally:
            try:
                vp.SetValue("")
            except Exception:
                pass
    if PHONE.match(name.strip()):
        try:
            return _open(s, name)
        except K.AppError as e:
            if "no single chat" not in str(e):
                raise
            return _open_number(s, name)
    return _open(s, name)


def _open_number(s, number):
    """Open the chat of a phone number they have no chat or contact for: New chat > Phone number, its own dial pad (every
    key is a button), then the one result. Its title."""
    digits = "+" + re.sub(r"\D", "", number)
    _tab(s, "Chats")
    b = _one(s, name="New chat")
    if b is None:
        raise K.AppError("the New chat button was not found", hint="repair with `tree --filter New`")
    K.press(b)
    try:
        pad = _wait_for(s, lambda: _one(s, name="Phone number"), 4.0)
        if not pad:
            raise K.AppError("the phone number pad was not found", hint="repair with `tree --filter Phone`")
        K.press(pad)
        if not _wait_for(s, lambda: _one(s, name="Backspace"), 4.0):
            raise K.AppError("the phone number pad did not open", hint="repair with `tree --filter Backspace`")
        before = {tuple(n.runtime_id or ()) for n in _uniq(s) if n.control_type == "DataItem"}
        for ch in digits:
            key = _one(s, name=ch)
            if key is None:
                raise K.AppError(f"the pad has no '{ch}' key")
            K.press(key); time.sleep(0.12)
        shown = _wait_for(s, lambda: _one(s, name=digits, types=("Text",)), 3.0)
        if not shown:
            raise K.AppError("the pad does not show the number as given: nothing opened", hint="look with `shot`")

        def result():
            if _one(s, name="No results found", types=("Text",)):
                return "none"
            return next((n for n in _uniq(s) if n.control_type == "DataItem" and n.name and K.pattern(n.element, "value")
                         and tuple(n.runtime_id or ()) not in before and _rect(n)[2] > _rect(n)[0]), None)
        got = _wait_for(s, result, 6.0)
        if got is None or got == "none":
            raise K.AppError(f"{digits} is not on WhatsApp (no result for that number)")
        name, was = " ".join(got.name.replace(NBSP, " ").split()), _title(s)
        plain = lambda x: "+" + re.sub(r"\D", "", x) if PHONE.match(_chat_key(x)) else None
        if plain(name) not in (None, digits):
            raise K.AppError(f"WhatsApp found {name}, not {digits}: nothing opened")
        twin = plain(name) is None and was and _exact(was, name)   # (another chat of that name may be what is open)
        K.pattern(got.element, "legacy").Select(3)
        # the pad closing is not enough: the header has to name what was chosen
        is_it = lambda x: bool(x) and (_exact(x, name) or plain(x) == digits)
        t = _wait_for(s, lambda: (lambda x: x if is_it(x) else None)(_title(s)) if _composer(s) is not None and _one(s, name="Backspace") is None else None, 5.0)
        if not t:
            raise K.AppError(f"the chat with {digits} was not seen to open: nothing sent", hint="look with `shot`")
        if twin:                                                 # (the header cannot tell them apart: the number in the chat's info can)
            try:
                shows = any(plain(n.name) == digits for n in _info_open(s, t) if n.name)
            except K.AppError:
                shows = False
            _close_panel(s)
            if not shows:
                raise K.AppError(f"a chat called '{name}' was open already, so it could not be seen whether the one of {digits} opened: nothing sent", hint="`open-chat` another chat, then try again")
        return t
    except K.AppError:
        _back(s); _back(s)
        raise


def _info_open(s, title):
    """Open the open chat's info panel; the list of its controls."""
    b = _one(s, rx=r"^(?:Contact|Group|Community|Channel|Business|Profile) info ")
    if b is None:
        raise K.AppError(f"'{title}' has no info panel", hint="repair with `tree --filter info`")
    K.press(b)
    ok = _wait_for(s, lambda: _one(s, rx=r"^(?:Media, links and docs|Notification settings|Add to Favorites|Remove from Favorites)"), 5.0)
    if not ok:
        raise K.AppError(f"the info panel of '{title}' did not open", hint="repair with `tree --filter info`")
    time.sleep(0.4)
    return _uniq(s)


# ---------------- messages, one by one ----------------
def _msg_rows(s, nodes=None, last=None):
    """The message rows on screen, oldest first: [(node, raw text)]; last: only that many, the newest."""
    nodes = nodes if nodes is not None else list(s.nodes())
    grid = next((n for n in nodes if n.control_type == "DataGrid" and (n.name or "") == "Chat list"), None)
    edge = grid.element.CurrentBoundingRectangle.right if grid else 0
    rows, seen = [], set()
    for p in nodes:
        if p.control_type != "DataItem" or p.name:
            continue
        try:
            r = p.element.CurrentBoundingRectangle
        except Exception:
            continue
        key = tuple(p.runtime_id or ()) or id(p)
        if r.left < edge or r.bottom - r.top < 8 or key in seen:
            continue
        seen.add(key)
        rows.append((r.top, p))
    rows.sort(key=lambda x: x[0])
    out = []
    for _, p in rows[-last:] if last else rows:
        raw = K.page_text(nodes, p)
        if re.search(r"\b\d{1,2}:\d{2}\b", raw):                # a message, not a date line or an empty shell
            out.append((p, raw))
    return out


def _plain(raw):
    t = re.sub(r"\s+", " ", (raw or "").replace(NBSP, " ").replace(OBJ, " ")).strip()
    return re.sub(r"\s*\bForward media\b\s*", " ", t).strip()


def _find_message(s, part):
    """The one message on screen that holds these words (the last message when `part` is "last")."""
    rows = _msg_rows(s)
    if not rows:
        raise K.AppError("this chat shows no messages", hint="it may be empty, or its older messages are only on their phone")
    if not part or K.fold(part) in ("last", "the last", "latest", "last message"):
        return rows[-1]
    want = K.fold(part)
    hits = [(p, raw) for p, raw in rows if want in K.fold(_plain(raw))]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise K.AppError(f"no message on screen holds '{part}'", hint="`read` shows the last messages; only those on screen can be reached",
                         seen=[_plain(raw)[:50] for _, raw in rows[-6:]])
    raise K.AppError(f"{len(hits)} messages hold '{part}'", hint="give more of its words", seen=[_plain(raw)[:60] for _, raw in hits[-6:]])


def _message_menu(s, row):
    """Open a message's own menu and return its items. The context menu belongs to whatever lies at the middle of the
    element asked, and a row is as wide as the pane: so it is asked of the parts inside the bubble, largest first,
    until the menu is a message's (it has Reply, Forward, Star or Copy), not the pane's (Close chat, Select messages)."""
    _dismiss(s)
    try:
        l, t, r, b = _rect(row)
    except Exception:
        raise K.AppError("the message is no longer on screen", hint="try again")
    cands = []
    for c in K.walk(row, max_depth=8, max_nodes=80):
        if c.control_type not in ("Group", "Text", "Button", "Hyperlink"):
            continue
        try:
            cl, ct, cr, cb = _rect(c)
        except Exception:
            continue
        if cr > cl and (cr - cl) < (r - l) - 20:
            cands.append(((cr - cl) * (cb - ct), c))
    cands.sort(key=lambda x: -x[0])
    for _, c in cands[:5]:
        if not K.context_menu(c):
            continue
        items = _wait_for(s, lambda: (lambda m: m if MESSAGE_MENU & set(m) else None)(_menu_items(s)), 1.5)
        if items:
            return items
    _dismiss(s)
    raise K.AppError("the message's menu did not open", hint="repair: see what the row holds with `tree`")


def _starred(row):
    return any((c.name or "").strip() == "Starred messages" or (c.name or "") == "ic-grade-filled" for c in K.walk(row, max_depth=8, max_nodes=80))


# ---------------- commands: reading more ----------------
def _hits(s):
    """The messages a search found, as the list shows them now: [{chat, when, text, _node}]."""
    out, section, seen = [], None, set()
    for n in s.nodes():
        name = n.name or ""
        if n.control_type != "DataItem" or not name:
            continue
        if name in SECTIONS:
            section = name
            continue
        if section != "Messages":
            continue
        kids = [c.name for c in K.walk(n, max_depth=4, max_nodes=30) if c is not n and c.control_type == "DataItem" and c.name]
        heads = [k for k in kids if name.startswith(k) and WHEN.search(k)]
        if not heads:
            continue
        row = parse_row(name, min(heads, key=len))
        key = (row["chat"], row["when"], row["last"])
        if key not in seen:
            seen.add(key)
            out.append({"chat": row["chat"], "when": row["when"], "text": row["last"], "_node": n})
    return out


@cli.command("find", "search their messages for words, in every chat, or in one with --in \"<chat>\" (read-only; opens nothing): which chat, when, the line found",
             safe=True, launch=False, timeout=60, args=[("words", {"nargs": "+"}), ("--in", {"dest": "chat", "help": "only this chat"}),
                                                        ("--limit", {"type": int, "default": 10})], example=["ok", "--limit", "3"])
def find(a):
    here = lambda r: not a.chat or (r["chat"].endswith("(You)") if K.fold(a.chat) in ME else bool(_match_chats([r], a.chat)))
    with K._Lock(app.name), session() as s:
        vp = K.pattern(_search(s).element, "value")
        try:
            vp.SetValue(" ".join(a.words)); time.sleep(0.8)
            # read until it has settled; "nothing" is believed only after a few seconds (a slow search is not a no)
            end, last = time.time() + 4.0, None
            while True:
                hits = _hits(s)
                now = [(h["chat"], h["when"], h["text"]) for h in hits]
                if (now and now == last) or time.time() > end:
                    break
                last = now
                time.sleep(0.4)
            have, key = {}, lambda h: (h["chat"], h["when"], h["text"])
            have.update((key(h), h) for h in hits)
            sc, still, until, cut = None, 0, time.time() + 25, False
            enough = lambda: sum(1 for h in have.values() if here(h)) >= a.limit
            while hits and not enough() and still < 2:           # further down the list of what was found
                sc = sc or _scroller(hits[-1]["_node"])
                cut = sc is None or time.time() > until
                if cut:
                    break
                _scroll(sc, DOWN); time.sleep(0.4)
                new = {key(h): h for h in _hits(s) if key(h) not in have}
                still = 0 if new else still + 1
                have.update(new)
            found = [{"chat": h["chat"], "when": h["when"], "text": h["text"]} for h in have.values() if here(h)][:a.limit]
            note = ("" if found and not cut else f"only the first {len(have)} messages WhatsApp found were looked at" if cut
                    else "nothing found on this PC; older messages may only be on their phone")
            return {"words": " ".join(a.words), **({"in": a.chat} if a.chat else {}), "count": len(found), "found": found, **({"note": note} if note else {})}
        finally:
            vp.SetValue("")


@cli.command("starred", "their starred messages (read-only)", safe=True, launch=False, args=[("--limit", {"type": int, "default": 15})], example=["--limit", "3"])
def starred(a):
    with K._Lock(app.name), session() as s:
        _tab(s, "Chats")
        _menu(s, "list", "Starred messages")
        try:
            if not _wait_for(s, lambda: _one(s, name="Starred messages", types=("Text",)), 4.0):
                raise K.AppError("the starred messages did not open", hint="repair with `tree --filter Starred`")
            time.sleep(0.6)
            nodes = list(s.nodes())
            box = _one(s, name="Search", types=("Edit",), nodes=nodes)       # the panel's own search box: its rows end where it ends
            edge = _rect(box)[2] + 40 if box else 10 ** 6
            out, seen = [], set()
            for p in nodes:
                if p.control_type != "DataItem" or p.name:
                    continue
                try:
                    if _rect(p)[2] > edge:
                        continue
                except Exception:
                    continue
                t = _plain(K.page_text(nodes, p))
                if t and t not in seen:
                    seen.add(t)
                    out.append(t[:300])
            return {"count": len(out[:a.limit]), "starred": out[:a.limit]}
        finally:
            _back(s)


@cli.command("info", "about a chat: a contact's number and about line, a group's members, whether it is muted, a favourite, its "
             "disappearing messages. Opens the chat (which marks it read on their phone too)", launch=False, args=[("name", {})])
def info(a):
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        nodes = _info_open(s, t)
        try:
            names = [(n.control_type, n.name or "") for n in nodes if n.name]
            btn = lambda rx: next((nm for ct, nm in names if ct == "Button" and re.search(rx, nm)), None)
            head = next((nm for ct, nm in names if ct == "Button" and HEADER.match(nm)), "")
            out = {"chat": t, "kind": "group" if head.lower().startswith("group") else "contact"}
            phone = next((nm for ct, nm in names if ct == "Text" and re.fullmatch(r"\+[\d\s().-]{7,}", nm.strip())), None)
            if phone:
                out["phone"] = phone.strip()
            members = btn(r"^\d+ members?$")
            if members:
                out["members"] = int(members.split()[0])
                lst = next((n for n in nodes if n.control_type == "Group" and (n.name or "").startswith("Members list")), None)
                if lst is not None:
                    who = []
                    for c in K.walk(lst, max_depth=5, max_nodes=200):
                        nm = (c.name or "").strip()
                        if c.control_type in ("Button", "DataItem", "ListItem") and nm and nm not in who and len(nm) < 80:
                            who.append(nm)
                    out["shown_members"] = who[:25]
            note = btn(r"^Notification settings")
            out["muted"] = bool(note and "muted" in note.lower())
            if out["muted"]:
                out["muted_until"] = note.split("until", 1)[-1].strip() if "until" in note.lower() else "always"
            dis = btn(r"^Disappearing messages")
            if dis:
                out["disappearing"] = dis.replace("Disappearing messages", "").strip() or "?"
            out["favourite"] = bool(btn(r"^Remove from Favorites"))
            media = btn(r"^Media, links and docs")
            if media:
                out["media"] = media.replace("Media, links and docs", "").strip()
            common = next((nm for ct, nm in names if ct == "Text" and re.search(r"groups? in common", nm)), None)
            if common:
                out["groups_in_common"] = common
            return out
        finally:
            _close_panel(s)


@cli.command("calls", "their recent WhatsApp calls: who, when, voice or video, missed or not (read-only)", safe=True, launch=False,
             args=[("--limit", {"type": int, "default": 10})], example=["--limit", "3"])
def calls(a):
    with K._Lock(app.name), session() as s:
        _search(s)
        _tab(s, "Calls")
        try:
            if not _wait_for(s, lambda: _one(s, name="Calls drawer", types=("Group",)), 4.0):
                raise K.AppError("the calls did not open", hint="repair with `tree --filter Calls`")
            time.sleep(0.5)
            drawer = _one(s, name="Calls drawer", types=("Group",))
            rows, seen = [], set()
            for n in K.walk(drawer, max_depth=14, max_nodes=1500):
                nm = re.sub(r"\s+", " ", (n.name or "").replace(NBSP, " ")).strip()
                if n.control_type in ("DataItem", "ListItem", "Button") and nm and nm not in seen and re.search(r"\b(?:Today|Yesterday|\d{1,2}:\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b", nm):
                    if not any(nm in x or x in nm for x in seen):
                        seen.add(nm)
                        rows.append(nm[:140])
            return {"count": len(rows[:a.limit]), "calls": rows[:a.limit]}
        finally:
            _tab(s, "Chats")


@cli.command("statuses", "whose status updates are waiting (read-only: lists them, views none, so nobody sees they looked)", safe=True,
             launch=False, args=[], example=[])
def statuses(a):
    with K._Lock(app.name), session() as s:
        _search(s)
        _tab(s, "Status")
        try:
            drawer = _wait_for(s, lambda: _one(s, name="Status tab drawer", types=("Group",)), 4.0)
            if not drawer:
                raise K.AppError("the status updates did not open", hint="repair with `tree --filter Status`")
            time.sleep(0.5)
            rows, seen = [], set()
            for n in K.walk(drawer, max_depth=14, max_nodes=1500):
                nm = re.sub(r"\s+", " ", (n.name or "").replace(NBSP, " ")).strip()
                if n.control_type in ("DataItem", "ListItem", "Button") and nm and nm not in seen and nm not in (
                        "Text status", "Photo and video", "Status menu", "Add status") and not nm.startswith("My status"):
                    if not any(nm in x for x in seen):
                        seen.add(nm)
                        rows.append(nm[:120])
            return {"count": len(rows), "updates": rows[:30]}
        finally:
            _tab(s, "Chats")


@cli.command("contacts", "find people in their WhatsApp contacts by name, also those they have no chat with yet (read-only)", safe=True, launch=False,
             args=[("words", {"nargs": "+"}), ("--limit", {"type": int, "default": 10})], example=["an", "--limit", "3"])
def contacts(a):
    with K._Lock(app.name), session() as s:
        _tab(s, "Chats")
        b = _one(s, name="New chat")
        if b is None:
            raise K.AppError("the New chat button was not found", hint="repair with `tree --filter New`")
        before = {n.name for n in _uniq(s) if n.control_type == "Button" and n.name}
        K.press(b)
        try:
            box = _wait_for(s, lambda: _one(s, rx=r"^Search name", types=("Edit",)), 4.0)
            if not box:
                raise K.AppError("the contact search did not open", hint="repair with `tree --filter Search`")
            K.pattern(box.element, "value").SetValue(" ".join(a.words)); time.sleep(1.4)
            skip = {"Back", "Phone number", "New group", "New contact", "New community", "Menu", "New chat", "Close", "End icon button"}
            out = []
            for n in _uniq(s):
                nm = re.sub(r"\s+", " ", (n.name or "").replace(NBSP, " ")).strip()
                if n.control_type == "Button" and nm and n.name not in before and nm not in skip and nm not in out:
                    out.append(nm[:100])
            return {"words": " ".join(a.words), "count": len(out[:a.limit]), "contacts": out[:a.limit]}
        finally:
            _back(s)


def _people(s, names):
    """The contacts these names mean, as WhatsApp writes them, looked up before anything is asked. More than one of a name,
    or none: an error that lists who is near, never a guess."""
    _tab(s, "Chats")
    old = {n.name for n in _uniq(s) if n.control_type == "Button"}
    before = {_rid(n) for n in _uniq(s) if n.control_type == "DataItem"}      # (the chat list can still be in the page: its rows are no contacts)
    _press_one(s, "New chat")
    out = []
    try:
        box = _wait_for(s, lambda: _one(s, rx=r"^Search name", types=("Edit",)), 4.0)
        if not box:
            raise K.AppError("the contact search did not open: nothing done", hint="repair with `tree --filter Search`")

        def lines():                                             # a contact's name line: a list item that takes a value
            got = []
            for n in _uniq(s):
                if n.control_type == "DataItem" and n.name and n.name not in SECTIONS and _rid(n) not in before and K.pattern(n.element, "value") and not any(n.name == m.name and _one_line(m, n) for m in got):
                    got.append(n)
            return got

        def with_signs(line, name):                              # ("Kim" and "Kim * Hey there", with an emoji for the *: the emoji is part of the name)
            import unicodedata
            n = len(name) if _after(line, name) is not None else len(line)
            while n < len(line) and (line[n].isspace() or unicodedata.category(line[n])[0] == "S" or unicodedata.category(line[n]) in ("Cf", "Mn")):
                n += 1
            return line[:n].strip() if len(name) <= n < len(line) or n == len(line) and _after(line, name) is not None else name

        for name in names:
            key = _chat_key(name)
            K.pattern(box.element, "value").SetValue(_search_text(name)); time.sleep(0.8)
            last, end = None, time.time() + 4.0
            while True:
                seen = [" ".join(n.name.replace(NBSP, " ").split()) for n in lines()]
                hit = [x for x in seen if _exact(x, name)] or [x for x in seen if key and _chat_key(x) == key]
                if (hit and seen == last) or time.time() > end:
                    break
                last = seen
                time.sleep(0.4)
            if not seen:                                         # (no name line at all: `contacts` finds them there as buttons, with more than the name in it)
                seen = [x for x in {" ".join(n.name.replace(NBSP, " ").split()) for n in _uniq(s) if n.control_type == "Button" and n.name and n.name not in old}
                        if key and (_chat_key(x) + " ").startswith(key + " ")]
                hit = [with_signs(x, name.strip()) for x in seen]
            if len(hit) != 1:
                raise K.AppError(f"no single contact called '{name}'" + (f": {len(hit)} have that name" if hit else "") + ": nothing done",
                                 hint="ask them which one" if hit else "`contacts <words>` lists the names as WhatsApp has them", seen=sorted({x[:40] for x in seen})[:8])
            if hit[0] in out:
                raise K.AppError(f"'{hit[0]}' is named twice: nothing done")
            out.append(hit[0])
        return out
    finally:
        _back(s)


# ---------------- commands: their own settings of a chat (nobody else sees these; each one can be undone) ----------------
def _mute_button(s):
    return _one(s, rx=r"^(?:Mute notifications|Muted\b)")


@cli.command("mute", "silence a chat's notifications: mute \"<chat>\" [--for 8h|1w|always]. Only they see it; `unmute` undoes it",
             launch=False, args=[("name", {}), ("--for", {"dest": "how_long", "choices": ["8h", "1w", "always"], "default": "always"})])
def mute(a):
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        nodes = _info_open(s, t)
        try:
            row = _one(s, rx=r"^Notification settings", nodes=nodes)
            if row is None:
                raise K.AppError(f"'{t}' cannot be muted (their own chat has no notifications)")
            if "muted" in (row.name or "").lower():
                return {"chat": t, "muted": True, "already": row.name.replace("Notification settings", "").strip(),
                        **({"note": "it was muted already and stays muted for as long as it was: `unmute` first for another length"} if a.how_long != "always" else {})}
            K.press(row)
            b = _wait_for(s, lambda: _mute_button(s), 4.0)
            if not b:
                raise K.AppError("the notification settings did not open", hint="repair with `tree --filter Mute`")
            K.press(b)
            label = {"8h": "8 hours", "1w": "1 week", "always": "Always"}[a.how_long]
            radio = _wait_for(s, lambda: _one(s, name=label, types=("RadioButton",)), 4.0)
            if not radio:
                raise K.AppError("the mute choices did not open", hint="repair with `tree --filter hours`")
            K.press(radio); time.sleep(0.3)
            _press_one(s, "Mute")
            done = _wait_for(s, lambda: _one(s, rx=r"^Muted\b"), 4.0)
            if not done:
                raise K.AppError(f"'{t}' did not get muted", hint="look with `shot`")
            return {"chat": t, "muted": True, "until": done.name.replace("Muted", "").strip() or label}
        finally:
            _back(s); _close_panel(s)


@cli.command("unmute", "let a chat's notifications sound again", launch=False, args=[("name", {})])
def unmute(a):
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        nodes = _info_open(s, t)
        try:
            row = _one(s, rx=r"^Notification settings", nodes=nodes)
            if row is None or "muted" not in (row.name or "").lower():
                return {"chat": t, "muted": False, "already": True}
            K.press(row)
            b = _wait_for(s, lambda: _one(s, rx=r"^Muted\b"), 4.0)
            if not b:
                raise K.AppError("the notification settings did not open", hint="repair with `tree --filter Mute`")
            K.press(b)
            ok = _wait_for(s, lambda: _one(s, name="Unmute"), 3.0)
            if ok:
                K.press(ok)
            if not _wait_for(s, lambda: _one(s, name="Mute notifications"), 4.0):
                raise K.AppError(f"'{t}' is still muted", hint="look with `shot`")
            return {"chat": t, "muted": False}
        finally:
            _back(s); _close_panel(s)


def _favourite(a, want):
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        nodes = _info_open(s, t)
        try:
            add, rem = _one(s, name="Add to Favorites", nodes=nodes), _one(s, name="Remove from Favorites", nodes=nodes)
            if (want and rem) or (not want and add):
                return {"chat": t, "favourite": want, "already": True}
            b = add if want else rem
            if b is None:
                raise K.AppError(f"'{t}' has no favourites button", hint="repair with `tree --filter Favorites`")
            K.press(b)
            other = "Remove from Favorites" if want else "Add to Favorites"
            if not _wait_for(s, lambda: _one(s, name=other), 4.0):
                raise K.AppError(f"'{t}' did not change", hint="look with `shot`")
            return {"chat": t, "favourite": want}
        finally:
            _close_panel(s)


@cli.command("favorite", "put a chat among their favourites (their Favorites list and calls)", launch=False, args=[("name", {})])
def favorite(a):
    return _favourite(a, True)


@cli.command("unfavorite", "take a chat out of their favourites", launch=False, args=[("name", {})])
def unfavorite(a):
    return _favourite(a, False)


def _selected_action(s, name, items):
    """Tick one chat in the list's selection mode and press the first of `items` its menu offers. The chat must be
    in the list as it shows now (recent chats; the archive when that is open)."""
    bare = lambda x: _chat_key(x).replace(" ", "")
    _menu(s, "list", "Select chats")
    try:
        boxes = _wait_for(s, lambda: [n for n in _uniq(s) if n.control_type == "CheckBox" and (n.name or "").startswith("Select chat ")], 4.0) or []
        want = bare(name)
        hit = [n for n in boxes if _exact(n.name[len("Select chat "):], name)] or \
              [n for n in boxes if want and bare(n.name[len("Select chat "):]) == want] or \
              [n for n in boxes if bare(n.name[len("Select chat "):]) == want + "you"]
        if len(hit) != 1:
            raise K.AppError(_no_single(name, hit) + " in the list as it shows now",
                             hint="this works on the recent chats that the list shows: for an older one, `open-chat` it and they do it there",
                             seen=[n.name[len("Select chat "):] for n in boxes][:12])
        chat = hit[0].name[len("Select chat "):]
        if not K.toggle_on(hit[0]):
            raise K.AppError(f"'{chat}' could not be selected", hint="try again")
        time.sleep(0.4)
        btn = _menu_btn(s, "selection")
        K.expand(btn)
        menu = _wait_for(s, lambda: _menu_items(s), 3.0) or {}
        for item in items:
            if item in menu:
                K.press(menu[item]); time.sleep(1.0)
                return chat, item
        K.expand(btn, collapse=True)
        raise K.AppError(f"the selection's menu has none of: {', '.join(items)}", seen=sorted(menu))
    finally:
        b = _one(s, name="Cancel selection")
        if b is not None:
            K.press(b); time.sleep(0.4)


def _shortcut(s, keys, toast=None):
    """One of WhatsApp's own keyboard shortcuts on the open chat (its settings list them: archive Ctrl+Shift+A, pin
    Ctrl+Alt+Shift+P...), for what no menu reaches in the background. Real keys: WhatsApp comes to the front for that
    moment, the keyboard focus is put inside the page first, and nothing is typed unless WhatsApp is in front.
    Returns the confirmation WhatsApp shows (its toast), if `toast` words are given."""
    from pywinauto import keyboard
    rows = _msg_rows(s)
    target = rows[-1][0] if rows else _one(s, rx=r"^(?:Contact|Group|Community|Channel|Business|Profile) info ")
    if target is None:
        raise K.AppError("no chat is open to act on")
    s.let_activate()
    if not K.give_focus(s.h) or not K.take_focus(target) or not s.in_front():
        raise K.AppError("WhatsApp did not take the keyboard: nothing done", hint="try again")
    with ownkeys.typing():
        keyboard.send_keys(keys)
    if not toast:
        time.sleep(1.0)
        return ""
    got = _wait_for(s, lambda: next((n.name for n in _uniq(s) if n.control_type == "Text" and re.search(toast, n.name or "", re.I)), None), 3.0)
    return got or ""


@cli.command("archive", "put a chat away in the archive (nobody else sees it; `unarchive` brings it back)", launch=False, args=[("name", {})])
def archive(a):
    with K._Lock(app.name), session() as s:
        _tab(s, "Chats")
        like = lambda name: sum(_chat_key(r["chat"]).removesuffix(" (you)") == _chat_key(name).removesuffix(" (you)") for r in _rows(s))
        had = like(a.name)
        chat, _ = _selected_action(s, a.name, ["Archive chat"])
        if not _wait_for(s, lambda: like(chat) < max(1, had), 4.0):
            raise K.AppError(f"'{chat}' still shows in the list: it was not archived", hint="look with `shot`")
        return {"chat": chat, "archived": True}


@cli.command("unarchive", "bring an archived chat back to the chat list", launch=False, args=[("name", {})])
def unarchive(a):
    with K._Lock(app.name), session() as s:
        b = _one(s, name="Archived")
        if b is None:
            raise K.AppError("nothing is archived (WhatsApp shows no Archived section)")
        K.toggle_on(b); time.sleep(1.0)
        try:
            lines, inner = [], set()                             # each chat's "<chat> <when>" line, once
            for n in _uniq(s):
                if n.control_type == "DataItem" and n.name and WHEN.search(n.name) and _rid(n) not in inner:
                    inner.update(_rid(c) for c in K.walk(n, max_depth=4, max_nodes=30))
                    lines.append(n)
            name = lambda n: WHEN.sub("", n.name).strip()
            hit = [n for n in lines if _exact(name(n), a.name)]
            if len(hit) != 1:
                raise K.AppError(f"no single archived chat called '{a.name}'" + (f": {len(hit)} chats have that name" if hit else ""), hint="ask them which one; `chats --archived` lists them",
                                 seen=sorted({name(n) for n in lines if _chat_key(a.name) and _chat_key(a.name) in _chat_key(name(n))})[:8])
            K.pattern(hit[0].element, "legacy").Select(3)
            t = _wait_for(s, lambda: (lambda x: x if x and _exact(x, a.name) else None)(_title(s)), 4.0)
            if not t:
                raise K.AppError(f"the archived chat '{a.name}' did not open", hint="look with `shot`")
            said = _shortcut(s, "^+a", toast=r"unarchived")
            if not said:
                raise K.AppError(f"'{t}' did not come out of the archive", hint="look with `shot`")
            return {"chat": t, "archived": False}
        finally:
            _tab(s, "Chats")


def _pin(a, want):
    """Pinning has no menu that opens in the background: WhatsApp's own shortcut (Ctrl+Alt+Shift+P) flips it for the
    open chat. Whether it is pinned is read from the chat list before and after (a pinned chat sits at its top)."""
    pinned = lambda t: next((bool(r.get("pinned")) for r in _rows(s) if _same(r["chat"], t)), False)
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        time.sleep(0.5)
        if pinned(t) == want:
            return {"chat": t, "pinned": want, "already": True}
        _shortcut(s, "^%+p")
        if not _wait_for(s, lambda: pinned(t) == want, 4.0):
            raise K.AppError(f"'{t}' is {'not pinned' if want else 'still pinned'}", hint="WhatsApp pins three chats at most; look with `shot`")
        return {"chat": t, "pinned": want}


@cli.command("pin", "keep a chat at the top of the list (WhatsApp comes to the front for a moment)", launch=False, args=[("name", {})])
def pin(a):
    return _pin(a, True)


@cli.command("unpin", "let a pinned chat go back to its place in the list", launch=False, args=[("name", {})])
def unpin(a):
    return _pin(a, False)


def _marked(s, name):
    """Is this chat marked unread in the list as it shows now? None: it is not there, or more than one is."""
    hit = _match_chats(_rows(s), name)
    return bool(hit[0]["unread"]) if len(hit) == 1 else None


def _mark(s, name, want):
    """Mark a chat unread or read from the list, and look whether its row says so."""
    if _marked(s, name) is want:
        return {"chat": _match_chats(_rows(s), name)[0]["chat"], "unread": want, "already": True}
    chat, _ = _selected_action(s, name, ["Mark as unread" if want else "Mark as read"])
    if _wait_for(s, lambda: _marked(s, chat) is want, 4.0):
        return {"chat": chat, "unread": want}
    raise K.AppError(f"'{chat}' was not seen to become {'unread' if want else 'read'}", hint="look with `chats`")


@cli.command("mark-unread", "mark a chat as unread, to come back to it (only they see it)", launch=False, args=[("name", {})])
def mark_unread(a):
    with K._Lock(app.name), session() as s:
        _tab(s, "Chats")
        return _mark(s, a.name, True)


@cli.command("mark-read", "mark a chat as read without opening it", launch=False, args=[("name", {})])
def mark_read(a):
    with K._Lock(app.name), session() as s:
        _tab(s, "Chats")
        try:
            return _mark(s, a.name, False)
        except K.AppError as e:
            if "has none of" not in str(e):
                raise
        chat = _open_named(s, a.name)                            # this WhatsApp offers no "Mark as read": opening it is what reads it
        if not _wait_for(s, lambda: _marked(s, chat) is not True, 4.0):
            raise K.AppError(f"'{chat}' still shows unread", hint="look with `chats`")
        return {"chat": chat, "unread": False, "note": "it was opened to read it"}


def _star(a, want):
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        time.sleep(0.6)
        row, raw = _find_message(s, " ".join(a.message or []))
        if _starred(row) == want:
            return {"chat": t, "message": _plain(raw)[:80], "starred": want, "already": True}
        items = _message_menu(s, row)
        item = "Star" if want else "Unstar"
        if item not in items:
            _dismiss(s)
            raise K.AppError(f"this message's menu has no {item}", seen=sorted(items))
        K.press(items[item])
        state = lambda: next((_starred(p) for p, r2 in _msg_rows(s) if r2 == raw), None)
        _wait_for(s, lambda: state() is want, 4.0)
        now = state()
        if now is not None and now is not want:
            raise K.AppError(f"the message was not {'starred' if want else 'unstarred'}", hint="look with `shot`")
        return {"chat": t, "message": _plain(raw)[:80], "starred": want,
                **({"note": "the message moved off the screen: not checked"} if now is None else {})}


@cli.command("star", "star a message, to find it again (only they see it): star \"<chat>\" [words of the message; none = the last one]",
             launch=False, args=[("name", {}), ("message", {"nargs": "*"})])
def star(a):
    return _star(a, True)


@cli.command("unstar", "take the star off a message", launch=False, args=[("name", {}), ("message", {"nargs": "*"})])
def unstar(a):
    return _star(a, False)


PLACES = {"chats": "Chats", "calls": "Calls", "status": "Status", "channels": "Channels", "communities": "Communities",
          "settings": "You", "profile": "You", "meta-ai": "Meta AI"}


@cli.command("show", "bring WhatsApp to the front at a place, for them to look or to do something themselves: chats, calls, status, "
             "channels, communities, settings, starred, or a chat's own info or media (show info \"<chat>\", show media \"<chat>\")",
             launch=False, args=[("place", {"choices": sorted(PLACES) + ["starred", "info", "media"]}), ("name", {"nargs": "?"})])
def show(a):
    with K._Lock(app.name), session() as s:
        if a.place in ("info", "media"):
            if not a.name:
                raise K.AppError("give the chat", hint='show info "Robin"', code=2)
            t = _open_named(s, a.name)
            nodes = _info_open(s, t)
            if a.place == "media":
                b = _one(s, rx=r"^Media, links and docs", nodes=nodes)
                if b is None:
                    raise K.AppError(f"'{t}' has no media list")
                K.press(b)
            s.keep_open()
            return {"showing": a.place, "chat": t}
        if a.place == "starred":
            _tab(s, "Chats")
            _menu(s, "list", "Starred messages")
        else:
            _tab(s, PLACES[a.place])
        s.keep_open()
        return {"showing": a.place}


# ---------------- commands that act for them towards other people: always two steps, on their own yes ----------------
# Each one: without --confirm it checks everything it can (the chat, the message, the file) and returns the question
# to ask them; with --confirm <id> it takes their recorded yes (appkit Confirm), does exactly what was prepared, checks
# on the page that it is about to do that and nothing else (the quoted message, the file's name, the group's
# members), and only then presses the last button.
IMAGES = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".mp4", ".mov", ".mkv", ".webm", ".avi", ".3gp")


def _resolve(s, name):
    """The exact chat a name means, without opening it (their own chat for "me")."""
    if K.fold(name) in ME:
        vp, _, rows = _find_chat(s, "(You)")
        vp.SetValue("")
        mine = [r for r in rows if r["chat"].endswith("(You)")]
        if len(mine) != 1:
            raise K.AppError("their own chat was not found", hint="open it once in WhatsApp (New chat > Message yourself)")
        return mine[0]["chat"]
    vp, exact, rows = _find_chat(s, name)
    vp.SetValue("")
    _alike(s, rows, exact[0]["chat"] if len(exact) == 1 else "")
    if len(exact) != 1:
        if PHONE.match(name.strip()) and not exact:              # a number with no chat yet: it is dialled when the action is done
            return "+" + re.sub(r"\D", "", name)
        raise K.AppError(_no_single(name, exact), hint=_near(rows, exact))
    return exact[0]["chat"]


def _what_it_is(s, name):
    """(the chat a name means, "contact" or "group"... or "" if not looked). Only the header of the open chat says it, so an
    unread one stays shut: opened, its sender would see it as read, for nothing they asked. Then the doing looks."""
    if K.fold(name) not in ME:
        vp, exact, rows = _find_chat(s, name)
        vp.SetValue("")
        if len(exact) == 1 and exact[0]["unread"]:
            return exact[0]["chat"], ""
    return _open_named(s, name), _kind(s)


def _type_into(s, node, text, what="the box"):
    """Type into one of the page's rich editors (they ignore SetValue): only with WhatsApp in front and the focus in
    that editor, emptied first, read back afterwards. True if it holds exactly the text."""
    from pywinauto import keyboard
    if not K.give_focus(s.h) or not K.take_focus(node) or not s.in_front():
        raise K.AppError(f"{what} did not take the focus: nothing typed, nothing sent", hint="try again")
    with ownkeys.typing():
        keyboard.send_keys("^a{DELETE}")
    time.sleep(0.2)
    typed = K.type_text(text, s.in_front)
    time.sleep(0.4)
    vp = K.pattern(node.element, "value")
    norm = lambda x: re.sub(r"\s+", " ", (x or "").replace(NBSP, " ")).strip()
    return typed and s.in_front() and norm(vp.CurrentValue if vp else "") == norm(text)


def _send_button(s):
    return _one(s, rx=r"^Send(?: \d+ selected)?$")


def _longer(s, name):
    """Does the list know another chat or contact whose name begins with this one ("Sam Kim" for Sam)? "No" only after the
    list was read for as long as it may take to fill."""
    end = time.time() + 0.9 + 3.5
    vp, _, rows = _find_chat(s, name)
    while not any(_after(r["chat"], name) for r in rows) and time.time() < end:
        time.sleep(0.4)
        rows = _rows(s)
    vp.SetValue("")
    return any(_after(r["chat"], name) for r in rows)


def _boxes_of(boxes, name, longer):
    """The tick boxes of exactly this name. A box can read "<name> <their about line>": its own name line says which is which.
    Without one, more than the name is believed only where nothing else begins with it, in these boxes or in the list
    (longer), and where what follows is words: an emoji or a "(You)" would belong to the name."""
    own = lambda n: next((c.name for c in K.walk(n, max_depth=4, max_nodes=30) if c is not n and c.control_type == "DataItem" and c.name and _after(n.name, c.name) is not None), None)
    hit = [n for n in boxes if _exact(own(n) or n.name, name)]
    begins = [n for n in boxes if _after(n.name, name) is not None]
    if not hit and not longer and len(begins) == 1 and own(begins[0]) is None and _after(begins[0].name, name)[:1].isalnum():
        return begins
    return hit


def _press_send(s, going, log, gone, undo=None, sure=None):
    """Press the page's Send button and wait until `gone()` says the thing left (the preview closed, the box emptied).
    undo: what closes it again when it is not pressed at all. sure: a last look, once the button is found."""
    b = _send_button(s)
    try:
        if b is None or not K.pattern(b.element, "invoke"):
            raise K.AppError(f"the Send button was not found: nothing sent ({going.what})", hint="repair with `tree --filter Send`")
        if sure:
            sure()
        going.press(lambda: K.press(b), log)
    except K.AppError as e:
        if undo and not going.pressed and not isinstance(e, OtherChat):      # (what is open in another chat is left alone)
            undo()
        raise
    if not _wait_for(s, gone, 6.0):
        raise K.AppError("WhatsApp still shows it")


@cli.command("send-file", "send a file, a photo or a video, in two steps like send: `send-file \"<chat>\" <path> [--caption words]` checks the "
             "chat and the file and gives the question to ask them; after their yes, `send-file --confirm <id>`",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("path", {"nargs": "?"}), ("--caption", {"nargs": "+"}), ("--confirm", {})])
def send_file(a):
    if not a.confirm:
        if not a.name or not a.path:
            raise K.AppError("give the chat and the file", hint='send-file "Sam" C:/path/photo.jpg', code=2)
        path = os.path.abspath(os.path.expandvars(os.path.expanduser(a.path)))
        if not os.path.isfile(path):
            raise K.AppError(f"no such file: {path}")
        size = os.path.getsize(path)
        if size > 2 * 1024 ** 3:
            raise K.AppError("WhatsApp takes files up to 2 GB")
        cap = " ".join(a.caption or []).strip()
        with K._Lock(app.name), session() as s:
            chat = _resolve(s, a.name)
            called, what = _called(s, chat), {"do": "send-file", "chat": chat, "path": path, "caption": cap}
            _sure_who(s, what, chat)
        nice = f"{size / 1024 ** 2:.1f} MB" if size >= 1024 ** 2 else f"{max(1, size // 1024)} kB"
        return gate.prepare(what,
                            ask=f'Send the file "{os.path.basename(path)}" ({nice}) to {called}' + (f' with the caption "{cap}"?' if cap else "?"),
                            command="whatsapp.py send-file")
    what = gate.take(a.confirm, do="send-file")
    path = os.path.normpath(what["path"])                       # Windows' file dialog takes backslashes only
    base = os.path.basename(path)
    if not os.path.isfile(path):
        raise K.AppError(f"the file is gone: {path}: nothing sent")
    with _Going("the file") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        _no_file_waiting(s)
        time.sleep(0.6)
        _no_draft(s, wait=4.0)
        before = _own_rows(s)
        att = _one(s, name="Attach")
        if att is None or not K.expand(att):
            raise K.AppError(f"'{title}' has no attach button (a chat you cannot write to): nothing sent")
        items = _wait_for(s, lambda: _menu_items(s), 3.0) or {}
        kind = "Photos & videos" if path.lower().endswith(IMAGES) and "Photos & videos" in items else "Document"
        if kind not in items:
            K.expand(att, collapse=True)
            raise K.AppError("the attach menu has no Document entry: nothing sent", seen=sorted(items))
        _still_in(s, title)                                      # (they may have clicked on another chat: the file goes to the open one)
        _no_draft(s)
        K.press(items[kind])
        if not K.pick_file(lambda: s.nodes(), path):
            raise K.AppError("Windows' file dialog did not take the file: nothing sent", hint="look with `shot`")
        if not _wait_for(s, lambda: _send_button(s), 12.0):
            _close_panel(s)                                      # (it may still come: the next run refuses while it stands there)
            raise K.AppError("the file's preview did not open: nothing sent", hint="look with `shot`")
        time.sleep(0.5)
        shown = " ".join(n.name or "" for n in _uniq(s) if n.control_type in ("Button", "Text"))
        stem = os.path.splitext(base)[0]
        if kind == "Document" and base not in shown and stem not in shown:
            _close_panel(s)
            raise K.AppError("the preview does not show that file: closed, nothing sent", hint="look with `shot`")
        if what.get("caption"):
            box = _one(s, name="Type a message", types=("Edit",)) or _one(s, rx=r"^(?:Add a caption|Type a message)$", types=("Edit",))
            if box is None:
                _close_panel(s)
                raise K.AppError("the preview has no caption box: closed, nothing sent")
            s.let_activate()
            if not _type_into(s, box, what["caption"], "the caption box"):
                _close_panel(s)
                raise K.AppError("the caption did not match the approved text: closed, nothing sent", hint="prepare it again")
        _still_in(s, title, covered=True)
        if _captions(s) != ({_norm(what["caption"])} if what.get("caption") else set()):      # last look: no words but the approved ones
            _close_panel(s)
            raise K.AppError("the caption box does not hold what was approved: closed, nothing sent", hint="prepare it again")
        _press_send(s, going, {"chat": title, "file": base}, lambda: _send_button(s) is None, undo=lambda: _close_panel(s),
                    sure=lambda: _still_in(s, title, covered=True))
        # a document shows its name; a photo or a video only its caption, if it has one. A big one takes its time to upload
        _see_tick(s, going, before, [what["caption"]] if what.get("caption") else [stem] if kind == "Document" else [],
                  wait=8.0 if os.path.getsize(path) < 5 * 1024 ** 2 else max(8.0, going.left() - 45))
    return {"sent_to": title, "file": base, **({"caption": what["caption"]} if what.get("caption") else {})}


@cli.command("reply", "reply to one message (it is quoted above the reply), in two steps: `reply \"<chat>\" --to <words of that message> "
             "--text <the reply>` finds the message and gives the question to ask them; after their yes, `reply --confirm <id>`",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("--to", {"nargs": "+"}), ("--text", {"nargs": "+"}), ("--confirm", {})])
def reply(a):
    if not a.confirm:
        text = " ".join(a.text or []).strip()
        if not a.name or not text:
            raise K.AppError("give the chat, the message and the reply", hint='reply "Sam" --to Sunday lunch --text Count me in', code=2)
        with K._Lock(app.name), session() as s:
            t = _open_named(s, a.name)
            time.sleep(0.6)
            _, raw = _find_message(s, " ".join(a.to or []))
        quote = _plain(raw)
        return gate.prepare({"do": "reply", "chat": t, "message": quote[:200], "text": text},
                            ask=f'Reply "{text}" to {_called(s, t)}, quoting "{quote[:70]}"?', command="whatsapp.py reply")
    what = gate.take(a.confirm, do="reply")
    with _Going("the reply") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        time.sleep(0.6)
        _no_file_waiting(s)
        _no_draft(s, wait=4.0)
        hits = [(p, raw) for p, raw in _msg_rows(s) if _plain(raw)[:200] == what["message"]]
        if len(hits) != 1:
            raise K.AppError("the message to reply to is no longer the only one like it on screen: nothing sent", hint="prepare it again")
        items = _message_menu(s, hits[0][0])
        if "Reply" not in items:
            _dismiss(s)
            raise K.AppError("that message cannot be replied to", seen=sorted(items))
        K.press(items["Reply"])
        q = _wait_for(s, lambda: _one(s, name="Quoted message"), 4.0)

        def cancel():
            comp = _composer(s)
            b = next((n for n in _uniq(s) if n.control_type == "Button" and n.name == "Cancel" and _rect(n)[1] > _rect(comp)[1] - 120), None) if comp is not None else None
            if b is not None:
                K.press(b)
        quoted = _plain(K.page_text(list(s.nodes()), q)) if q else ""
        probe = re.sub(r"\s+", " ", quoted)[:25]
        if not q or not probe or K.fold(probe) not in K.fold(what["message"] + " " + title):
            cancel()
            raise K.AppError("WhatsApp quoted another message than the one approved: cancelled, nothing sent", hint="prepare it again")
        s.let_activate()
        try:
            if not _type_into_composer(s, title, what["text"]):
                _still_in(s, title)
                _clear_here(s, title)
                raise K.AppError("the message box did not match the approved text: cleared, nothing sent", hint="prepare it again")
            before = _own_rows(s)
            _still_in(s, title)
            _press_send(s, going, {"chat": title, "reply_to": what["message"][:60], "chars": len(what["text"])}, lambda: composer_text(s).strip() == "",
                        undo=lambda: _clear_here(s, title), sure=lambda: _still_in(s, title))
            _note_left(title)
        except Exception as e:                                   # (not pressed: the quote does not stay over their box)
            if not going.pressed and not isinstance(e, OtherChat):
                cancel()
            raise
        _see_tick(s, going, before, [what["text"]])
    return {"sent_to": title, "replied_to": what["message"][:80], "text": what["text"]}


@cli.command("forward", "forward one message to another chat, in two steps: `forward \"<chat>\" --message <words of it> --to \"<other chat>\"` "
             "checks both and gives the question to ask them; after their yes, `forward --confirm <id>`",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("--message", {"nargs": "+"}), ("--to", {}), ("--confirm", {})])
def forward(a):
    if not a.confirm:
        if not a.name or not a.to:
            raise K.AppError("give the chat, the message and where it goes", hint='forward "Robin" --message boarding pass --to "Sam"', code=2)
        with K._Lock(app.name), session() as s:
            target = _resolve(s, a.to)
            to = _called(s, target)
            if re.fullmatch(r"\+\d+", target):                   # (a number they have no chat with: that list does not know it)
                raise K.AppError(f"{target} has no chat yet, and WhatsApp forwards only to chats and contacts: nothing sent", hint="`send` or `send-file` works with a number")
            t = _open_named(s, a.name)
            time.sleep(0.6)
            _, raw = _find_message(s, " ".join(a.message or []))
            quote, whose = _plain(raw), _called(s, t)
            what = {"do": "forward", "chat": t, "message": quote[:200], "to": target, "part": " ".join(a.message or [])}
            if K.fold(what["part"]) in K.fold(quote):            # (words of the message itself, not "last")
                _sure_who(s, what, target)
        return gate.prepare(what, ask=f'Forward "{quote[:70]}" from {whose} to {to}?', command="whatsapp.py forward")
    what = gate.take(a.confirm, do="forward")
    with _Going("the forward") as going, K._Lock(app.name), session() as s:
        going.s = s
        longer = _longer(s, what["to"])
        title = _open_named(s, _Approved(what["chat"]))
        time.sleep(0.6)
        hits = [(p, raw) for p, raw in _msg_rows(s) if _plain(raw)[:200] == what["message"]]
        if len(hits) != 1:
            raise K.AppError("the message to forward is no longer the only one like it on screen: nothing sent", hint="prepare it again")
        _no_draft(s)
        items = _message_menu(s, hits[0][0])
        if "Forward" not in items:
            _dismiss(s)
            raise K.AppError("that message cannot be forwarded", seen=sorted(items))
        K.press(items["Forward"])
        undo = lambda: (_close_panel(s), (lambda b: b is not None and K.press(b))(_one(s, name="Cancel forward")))
        one = _wait_for(s, lambda: _one(s, name="1 selected", types=("Text",)), 4.0)
        go = _one(s, name="Forward")
        if not one or go is None:
            undo()
            raise K.AppError("WhatsApp did not select exactly that one message: cancelled, nothing sent", hint="look with `shot`")
        K.press(go)
        box = _wait_for(s, lambda: _one(s, rx=r"^Search name", types=("Edit",)), 5.0)
        if not box:
            undo()
            raise K.AppError("the list of chats to forward to did not open: cancelled, nothing sent")
        name = what["to"][:-len(" (You)")] if what["to"].endswith(" (You)") else what["to"]
        K.pattern(box.element, "value").SetValue(name); time.sleep(1.4)
        boxes = [n for n in _uniq(s) if n.control_type == "CheckBox" and n.name and not n.name.startswith(("Checkbox,", "Select chat"))]
        hit = _boxes_of(boxes, what["to"], longer)
        if len(hit) != 1:
            undo()
            raise K.AppError(f"no single chat called '{what['to']}' among those it can be forwarded to: cancelled, nothing sent",
                             seen=[n.name[:40] for n in boxes][:8])
        if not K.toggle_on(hit[0]):
            undo()
            raise K.AppError("the chat could not be ticked: cancelled, nothing sent")
        said = _wait_for(s, lambda: _one(s, rx=r"^You have selected 1 chat", types=("Group", "Text")), 3.0)
        if not said:
            undo()
            raise K.AppError("WhatsApp did not show exactly one chat chosen: cancelled, nothing sent")
        same = _exact(title, what["to"])
        before = _own_rows(s) if same else None
        _no_draft(s, undo=undo)
        _press_send(s, going, {"from": title, "to": what["to"], "message": what["message"][:60]}, lambda: _one(s, rx=r"^Search name", types=("Edit",)) is None, undo=undo,
                    sure=lambda: _still_in(s, title, covered=True))
        # WhatsApp goes to the chat it was forwarded to by itself; if it does not, that chat is opened to see the tick
        if not same and not _wait_for(s, lambda: (lambda x: bool(x) and _exact(x, what["to"]))(_title(s)), 3.0):
            _open_named(s, _Approved(what["to"]))
        words = re.sub(r"^[^:]{1,40}:\s", "", re.sub(r"\s*\d{1,2}:\d{2}(?:\s?[AP]M)?\s*(?:Read|Delivered|Sent|Pending)?\s*$", "", what["message"]))      # (without who wrote it, and when)
        _see_tick(s, going, before, [words])
    return {"forwarded_to": what["to"], "from": title, "message": what["message"][:80]}


def _mine(row):
    """Their own message? Only those have a tick."""
    return bool(_tick_of(row))


@cli.command("delete-message", "delete one message, in two steps: `delete-message \"<chat>\" --message <words of it>` deletes a message of THEIR OWN for everyone; "
             "--for-me takes any message away on their side only. It gives the question to ask them; after their yes, `delete-message --confirm <id>`. It cannot be put back",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("--message", {"nargs": "+"}), ("--for-me", {"action": "store_true"}), ("--confirm", {})])
def delete_message(a):
    if not a.confirm:
        if not a.name or not a.message:
            raise K.AppError("give the chat and words of the message", hint='delete-message "Sam" --message see you at eight', code=2)
        with K._Lock(app.name), session() as s:
            t = _open_named(s, a.name)
            time.sleep(0.6)
            row, raw = _find_message(s, " ".join(a.message))
            if not a.for_me and not _mine(row):
                raise K.AppError("that message is not their own: only their own can be deleted for everyone", hint="--for-me takes it away on their side only")
        quote = _plain(raw)
        return gate.prepare({"do": "delete-message", "chat": t, "message": quote[:200], "everyone": not a.for_me},
                            ask=f'Delete the message "{quote[:70]}" in the chat with {_called(s, t)}, {"only for you" if a.for_me else "for everyone"}? It cannot be put back.',
                            command="whatsapp.py delete-message")
    what = gate.take(a.confirm, do="delete-message")
    label = "Delete for everyone" if what["everyone"] else "Delete for me"
    with _Going("the deletion", hint="look at the chat with `read` before trying again") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        time.sleep(0.6)
        same = lambda: [(p, raw) for p, raw in _msg_rows(s) if _plain(raw)[:200] == what["message"]]
        hits = same()
        if len(hits) != 1:
            raise K.AppError("the message to delete is no longer the only one like it on screen: nothing done", hint="prepare it again")
        if what["everyone"] and not _mine(hits[0][0]):
            raise K.AppError("that message is not their own: nothing done")
        items = _message_menu(s, hits[0][0])
        if "Delete" not in items:
            _dismiss(s)
            raise K.AppError("that message cannot be deleted: nothing done", seen=sorted(items))
        K.press(items["Delete"])
        # WhatsApp asks for whom. Only the button that says exactly what was approved is pressed; with any other answer it is left
        go = _wait_for(s, lambda: _one(s, name=label), 4.0)
        try:
            if not go:
                raise K.AppError(f"WhatsApp did not offer '{label}' (for everyone works only for a while after sending): nothing done",
                                 seen=sorted({n.name for n in _uniq(s) if n.control_type == "Button" and re.match(r"(?:Delete|Cancel|OK)", n.name or "")})[:8])
            _still_in(s, title, covered=True)
            going.press(lambda: K.press(go), {"chat": title, "deleted": what["message"][:60], "for": "everyone" if what["everyone"] else "me"})
        except K.AppError:
            if not going.pressed:
                for name in ("Cancel", "Cancel selection"):
                    b = _one(s, name=name)
                    if b is not None:
                        K.press(b); time.sleep(0.4)
            raise
        if not _wait_for(s, lambda: bool(_msg_rows(s, last=8)) and not same(), 6.0):
            raise K.AppError("WhatsApp still shows the message")
        going.out = True
    return {"deleted": what["message"][:80], "chat": title, "for": "everyone" if what["everyone"] else "them only"}


@cli.command("poll", "send a poll, in two steps: `poll \"<chat>\" --question <words> --option <words> --option <words> [...] [--one-answer]` "
             "gives the question to ask them; after their yes, `poll --confirm <id>`",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("--question", {"nargs": "+"}), ("--option", {"nargs": "+", "action": "append"}),
                                 ("--one-answer", {"action": "store_true"}), ("--confirm", {})])
def poll(a):
    if not a.confirm:
        q = " ".join(a.question or []).strip()
        opts = [" ".join(o).strip() for o in (a.option or []) if " ".join(o).strip()]
        if not a.name or not q or len(opts) < 2:
            raise K.AppError("give the chat, the question and two options or more", hint='poll "Family" --question Dinner Saturday? --option Yes --option No', code=2)
        if len(opts) > 12:
            raise K.AppError("a WhatsApp poll takes 12 options at most")
        with K._Lock(app.name), session() as s:
            chat = _resolve(s, a.name)
        return gate.prepare({"do": "poll", "chat": chat, "question": q, "options": opts, "one": bool(a.one_answer)},
                            ask=f'Send a poll to {_called(s, chat)}: "{q}" with the options {", ".join(opts)}?', command="whatsapp.py poll")
    what = gate.take(a.confirm, do="poll")
    with _Going("the poll") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        time.sleep(0.6)
        _no_draft(s, wait=4.0)
        before = _own_rows(s)
        att = _one(s, name="Attach")
        if att is None or not K.expand(att):
            raise K.AppError(f"'{title}' has no attach button: nothing sent")
        items = _wait_for(s, lambda: _menu_items(s), 3.0) or {}
        if "Poll" not in items:
            K.expand(att, collapse=True)
            raise K.AppError("this chat's attach menu has no Poll: nothing sent", seen=sorted(items))
        _still_in(s, title)
        _no_draft(s)
        K.press(items["Poll"])
        if not _wait_for(s, lambda: _one(s, name="Create poll", types=("Text",)), 5.0):
            raise K.AppError("the poll did not open: nothing sent", hint="look with `shot`")
        # in the order the page holds them (the options scroll inside the dialog: their place on screen says nothing)
        fields = lambda: [n for n in _uniq(s) if n.control_type == "Edit" and not n.name and K.pattern(n.element, "value")]
        s.let_activate()
        wanted = [what["question"]] + what["options"]
        for i, text in enumerate(wanted):
            fs = _wait_for(s, lambda: (lambda f: f if len(f) > i else None)(fields()), 3.0)   # a new option box appears as the last is filled
            if not fs or not _type_into(s, fs[i], text, "the poll"):
                _close_panel(s)
                raise K.AppError("the poll did not take the approved text: closed, nothing sent", hint="prepare it again")
        if what.get("one"):
            multi = _one(s, name="Allow multiple answers")
            state = lambda: (lambda t: t.CurrentToggleState if t else None)(K.pattern(multi.element, "toggle")) if multi is not None else None
            if state() == 1 and not K.toggle_on(multi, on=False):
                K.click_in_front(s, multi)                       # the switch takes no pattern: one real click, in front, in this approved step
                time.sleep(0.5)
            if state() != 0:
                _close_panel(s)
                raise K.AppError("the poll could not be set to one answer only: closed, nothing sent", hint="send it allowing several answers, or look with `shot`")
        norm = lambda x: re.sub(r"\s+", " ", (x or "").replace(NBSP, " ")).strip()
        got = [norm(K.pattern(n.element, "value").CurrentValue) for n in fields()]
        if [g for g in got if g] != [norm(w) for w in wanted]:
            _close_panel(s)
            raise K.AppError("the poll on screen is not the one approved: closed, nothing sent", hint="prepare it again", seen=got)
        _still_in(s, title, covered=True)
        _no_draft(s, undo=lambda: _close_panel(s))
        _press_send(s, going, {"chat": title, "poll": what["question"][:60]}, lambda: _one(s, name="Create poll", types=("Text",)) is None, undo=lambda: _close_panel(s),
                    sure=lambda: _still_in(s, title, covered=True))
        _see_tick(s, going, before, [what["question"]])
    return {"sent_to": title, "poll": what["question"], "options": what["options"]}


def _tick_contact(s, name):
    """In a "Select contact ..." list (add member, send a contact): search the name and tick its box. These boxes take
    no pattern (Toggle, default action, selection, focus and Space all leave them empty): one real click, with WhatsApp
    in front, inside an approved step (`s.let_activate()` first). The exact name ticked."""
    boxes = [n for n in _uniq(s) if n.control_type == "Edit" and (n.name or "").startswith("Search name") and _rect(n)[2] > _rect(n)[0]]
    if boxes:
        K.pattern(boxes[-1].element, "value").SetValue(name); time.sleep(1.3)
    ticks = [n for n in _uniq(s) if n.control_type == "CheckBox" and (n.name or "").startswith("Select contact ") and K.pattern(n.element, "toggle")]
    hit = [n for n in ticks if _exact(n.name[len("Select contact "):], name)]
    if len(hit) != 1:
        raise K.AppError(f"no single contact called '{name}'", hint="`contacts <words>` lists the names as WhatsApp has them",
                         seen=sorted({n.name[len("Select contact "):][:30] for n in ticks})[:8])
    state = lambda: K.pattern(hit[0].element, "toggle").CurrentToggleState
    if state() != 1 and (not K.click_in_front(s, hit[0]) or not _wait_for(s, lambda: state() == 1, 3.0)):
        raise K.AppError(f"'{name}' could not be ticked", hint="look with `shot`")
    return hit[0].name[len("Select contact "):]


@cli.command("send-contact", "send someone's contact card, in two steps: `send-contact \"<chat>\" \"<contact>\"` gives the question to ask "
             "them; after their yes, `send-contact --confirm <id>`",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("contact", {"nargs": "?"}), ("--confirm", {})])
def send_contact(a):
    if not a.confirm:
        if not a.name or not a.contact:
            raise K.AppError("give the chat and the contact", hint='send-contact "Sam" "Kim Park"', code=2)
        with K._Lock(app.name), session() as s:
            chat = _resolve(s, a.name)
            who = _people(s, [a.contact])[0]
        return gate.prepare({"do": "send-contact", "chat": chat, "contact": who},
                            ask=f"Send {who}'s contact card to {_called(s, chat)}?", command="whatsapp.py send-contact")
    what = gate.take(a.confirm, do="send-contact")
    with _Going("the contact card") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        time.sleep(0.6)
        _no_draft(s, wait=4.0)
        before = _own_rows(s)
        att = _one(s, name="Attach")
        if att is None or not K.expand(att):
            raise K.AppError(f"'{title}' has no attach button: nothing sent")
        items = _wait_for(s, lambda: _menu_items(s), 3.0) or {}
        if "Contact" not in items:
            K.expand(att, collapse=True)
            raise K.AppError("this chat's attach menu has no Contact: nothing sent", seen=sorted(items))
        _still_in(s, title)
        _no_draft(s)
        K.press(items["Contact"])
        if not _wait_for(s, lambda: _one(s, name="Send contacts", types=("Text",)), 5.0):
            raise K.AppError("the contact list did not open: nothing sent", hint="look with `shot`")
        s.let_activate()
        try:
            _tick_contact(s, what["contact"])
        except K.AppError as e:
            _close_panel(s)
            raise K.AppError(str(e) + ": closed, nothing sent", hint=e.hint, seen=e.seen)
        others = sum(1 for n in _uniq(s) if n.control_type == "CheckBox" and (n.name or "").startswith("Select contact ")
                     and K.pattern(n.element, "toggle") and K.pattern(n.element, "toggle").CurrentToggleState == 1
                     and not _exact(n.name[len("Select contact "):], what["contact"]))
        go = _one(s, name="Send selected contacts")
        if others or go is None:
            _close_panel(s)
            raise K.AppError("more than that one contact is ticked, or the next button is missing: closed, nothing sent", hint="look with `shot`")
        _still_in(s, title, covered=True)
        _no_draft(s, undo=lambda: _close_panel(s))
        _still_in(s, title, covered=True)                        # (that look took a moment)
        log = {"chat": title, "contact": what["contact"]}
        going.press(lambda: K.press(go))                         # (this may send it at once, or show the card with a Send of its own)
        time.sleep(1.2)
        if _send_button(s) is not None:                           # a preview of the card, with its own Send
            going.not_yet()
            _press_send(s, going, log, lambda: _send_button(s) is None, undo=lambda: _close_panel(s), sure=lambda: _still_in(s, title, covered=True))
        elif _one(s, name="Send contacts", types=("Text",)) is not None:
            _close_panel(s)
            raise K.AppError("WhatsApp still shows the list of contacts")
        else:
            gate.done(log)
        _see_tick(s, going, before, [what["contact"]])
    return {"sent_to": title, "contact": what["contact"]}


def _pick_members(s, members):
    """In a "add members" list: search each name and select its name line; each must end up as a chip."""
    bare = lambda x: _chat_key(x).replace(" ", "")
    for m in members:
        boxes = [n for n in _uniq(s) if n.control_type == "Edit" and (n.name or "").startswith("Search name") and _rect(n)[2] > _rect(n)[0]]
        if not boxes:
            raise K.AppError("the member search was not found: nothing created")
        K.pattern(boxes[-1].element, "value").SetValue(m); time.sleep(1.3)
        # a contact's row holds its name line ("<name>", a DataItem that takes a value); selecting that line adds it
        lines = [n for n in _uniq(s) if n.control_type == "DataItem" and n.name and _exact(n.name, m) and K.pattern(n.element, "value")]
        lines = [n for n in lines if _rect(n)[2] > _rect(n)[0]] or lines
        if len(lines) != 1:
            raise K.AppError(f"no single contact called '{m}': nothing created", hint="`contacts <words>` lists the names as WhatsApp has them",
                             seen=sorted({n.name[:40] for n in _uniq(s) if n.control_type == "DataItem" and n.name and K.pattern(n.element, "value")})[:8])
        K.pattern(lines[0].element, "legacy").Select(3)
        if not _wait_for(s, lambda: _one(s, rx=r"^Remove .* from add list$") is not None and
                         any(bare(m) in bare(n.name) for n in _uniq(s) if n.control_type == "Button" and (n.name or "").endswith("from add list")), 4.0):
            raise K.AppError(f"'{m}' was not added: nothing created", hint="look with `shot`")


@cli.command("new-group", "create a group, in two steps: `new-group \"<name>\" <member> <member> ...` (names as `contacts` lists them) gives the "
             "question to ask them; after their yes, `new-group --confirm <id>`. Everyone added is told at once",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("members", {"nargs": "*"}), ("--confirm", {})])
def new_group(a):
    if not a.confirm:
        if not a.name or not a.members:
            raise K.AppError("give the group's name and its members", hint='new-group "Boat trip" "Sam" "Robin"', code=2)
        with K._Lock(app.name), session() as s:
            who = _people(s, a.members)
        return gate.prepare({"do": "new-group", "group": a.name.strip()[:100], "members": who},
                            ask=f'Create the group "{a.name.strip()[:100]}" with {", ".join(who)}?', command="whatsapp.py new-group")
    what = gate.take(a.confirm, do="new-group")
    with _Going("the new group", hint="do NOT do it again before looking: `chats`, or the group's `info`, shows whether it is there") as going, K._Lock(app.name), session() as s:
        going.s = s
        _tab(s, "Chats")
        b = _one(s, name="New chat")
        if b is None:
            raise K.AppError("the New chat button was not found: nothing created")
        K.press(b)
        ng = _wait_for(s, lambda: _one(s, name="New group"), 4.0)
        if not ng:
            raise K.AppError("New group was not found: nothing created")
        K.press(ng)
        try:
            if not _wait_for(s, lambda: _one(s, name="Add group members", types=("Text",)), 4.0):
                raise K.AppError("the member list did not open: nothing created")
            _pick_members(s, what["members"])
            chips = [n.name for n in _uniq(s) if n.control_type == "Button" and re.fullmatch(r"Remove .* from add list", n.name or "")]
            if len(chips) != len(what["members"]):
                raise K.AppError(f"the group would have {len(chips)} members, not the {len(what['members'])} approved: nothing created")
            _press_one(s, "Next", "nothing created")
            subj = _wait_for(s, lambda: _one(s, rx=r"^Group subject", types=("Edit",)), 4.0)
            if not subj:
                raise K.AppError("the group's name box did not open: nothing created")
            K.pattern(subj.element, "value").SetValue(what["group"]); time.sleep(0.5)
            if (K.pattern(subj.element, "value").CurrentValue or "").strip() != what["group"]:
                s.let_activate()
                if not _type_into(s, subj, what["group"], "the group's name"):
                    raise K.AppError("the group's name did not take: nothing created")
            create = _one(s, name="Create group")
            if create is None:
                raise K.AppError("the Create group button was not found: nothing created")
            going.press(lambda: K.press(create), {"group": what["group"], "members": what["members"]})
            made = _wait_for(s, lambda: (lambda t: t if t and _same(t, what["group"]) else None)(_title(s)), 10.0)
            if not made:
                raise K.AppError("WhatsApp did not open the new group: check `chats` before trying again")
            going.out = True
        except Exception:                                        # (whatever went wrong, the half-made group is not left open)
            for _ in range(3):
                if not _back(s):
                    break
            raise
    return {"created": what["group"], "members": what["members"]}


@cli.command("add-member", "add people to a group they administer, in two steps: `add-member \"<group>\" <member> ...` gives the question; "
             "after their yes, `add-member --confirm <id>`",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("members", {"nargs": "*"}), ("--confirm", {})])
def add_member(a):
    if not a.confirm:
        if not a.name or not a.members:
            raise K.AppError("give the group and who to add", hint='add-member "Family" "Kim"', code=2)
        with K._Lock(app.name), session() as s:
            chat, kind = _what_it_is(s, a.name)
            if kind not in ("group", "community", ""):
                raise K.AppError(f"'{chat}' is not a group", hint="`new-group` makes one")
            who = _people(s, a.members)
        return gate.prepare({"do": "add-member", "group": chat, "members": who},
                            ask=f"Add {', '.join(who)} to the group {_called(s, chat)}?", command="whatsapp.py add-member")
    what = gate.take(a.confirm, do="add-member")
    with _Going("the new members", hint="do NOT do it again before looking: `chats`, or the group's `info`, shows whether it is there") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["group"]))
        if _kind(s) not in ("group", "community"):
            raise K.AppError(f"'{title}' is not a group: nobody added")
        _menu(s, "chat", "Add member")
        try:
            if not _wait_for(s, lambda: _one(s, name="Add member", types=("Text",)), 5.0):
                raise K.AppError("the member list did not open: nobody added (they may not be an admin of this group)")
            s.let_activate()
            for m in what["members"]:
                _tick_contact(s, m)
            chips = [n.name for n in _uniq(s) if n.control_type == "Button" and (n.name or "").startswith("Remove member ")]
            if len(chips) != len(what["members"]):
                raise K.AppError(f"{len(chips)} people are chosen, not the {len(what['members'])} approved: nobody added")
            ok = _one(s, name="Confirm")
            if ok is None:
                raise K.AppError("the Confirm button was not found: nobody added", hint="repair with `tree --filter Confirm`")
            _still_in(s, title, covered=True)
            going.press(lambda: K.press(ok), {"group": title, "added": what["members"]}); time.sleep(1.0)
            sure = _one(s, rx=r"^Add members?$")                 # "Add X to the group?"
            if sure is not None:
                K.press(sure); time.sleep(1.0)
            if not _wait_for(s, lambda: _one(s, name="Add member", types=("Text",)) is None, 6.0):
                raise K.AppError("WhatsApp still shows the member list: check the group before trying again", hint="look with `shot`")
            going.out = True
        except K.AppError as e:
            _close_panel(s)
            if going.pressed:                                    # (Confirm was pressed: "nobody added" cannot be said any more)
                raise
            raise K.AppError(str(e) + ("" if "nobody added" in str(e) or "check the group" in str(e) else ": nobody added"), hint=e.hint, seen=e.seen)
    return {"group": title, "added": what["members"]}


@cli.command("post-status", "post a text status (their contacts see it for 24 hours), in two steps: `post-status <text>` gives the question; "
             "after their yes, `post-status --confirm <id>`", launch=False, timeout=SENDING, args=[("text", {"nargs": "*"}), ("--confirm", {})])
def post_status(a):
    if not a.confirm:
        text = " ".join(a.text or []).strip()
        if not text:
            raise K.AppError("give the text", hint="post-status Back on Monday", code=2)
        return gate.prepare({"do": "post-status", "text": text}, ask=f'Post "{text}" as your WhatsApp status, for your contacts to see?',
                            command="whatsapp.py post-status")
    what = gate.take(a.confirm, do="post-status")
    with _Going("the status", hint="do NOT post it again before looking: `show status` shows it") as going, K._Lock(app.name), session() as s:
        going.s = s
        _search(s)
        _tab(s, "Status")
        try:
            b = _wait_for(s, lambda: _one(s, name="Text status"), 4.0)
            if not b:
                raise K.AppError("Text status was not found: nothing posted", hint="repair with `tree --filter status`")
            K.press(b)
            box = _wait_for(s, lambda: _one(s, name="Type a status", types=("Edit",)), 4.0)
            if not box:
                raise K.AppError("the status editor did not open: nothing posted")
            close = lambda: (lambda c: c is not None and K.press(c))(_one(s, name="Close status posting view"))
            K.pattern(box.element, "value").SetValue(what["text"]); time.sleep(0.5)
            norm = lambda x: re.sub(r"\s+", " ", (x or "").replace(NBSP, " ")).strip()
            if norm(K.pattern(box.element, "value").CurrentValue) != norm(what["text"]):
                s.let_activate()
                if not _type_into(s, box, what["text"], "the status editor"):
                    close()
                    raise K.AppError("the status editor did not take the approved text: closed, nothing posted")
            _no_draft(s, undo=close)                             # (a chat may still be open beside it, with a Send of its own)
            _press_send(s, going, {"status": what["text"][:80]}, lambda: _one(s, name="Type a status", types=("Edit",)) is None, undo=close)
            going.out = True
        finally:
            _tab(s, "Chats")
    return {"posted": what["text"], "note": "WhatsApp took it; a status shows no tick here, so whether it is up already was not seen (`show status`)"}


# ---------------- a call that is on, a file to keep, an edit, a reaction, a draft, leaving a group ----------------
# Written without the real window: the labels in this block that were NEVER SEEN on it are named in each docstring. Each
# is looked for while the command runs; one that is not there ends the command with what was seen instead, and nothing
# is called done that was not read back.
END_CALL = re.compile(r"^(?:End|Leave) (?:the )?call$|^Hang up$", re.I)
MIC_LIVE = re.compile(r"^(?:Mute(?: (?:mic|microphone|call|audio|yourself))?|Turn off (?:your )?(?:mic|microphone))$", re.I)
MIC_MUTED = re.compile(r"^(?:Unmute(?: (?:mic|microphone|call|audio|yourself))?|Turn on (?:your )?(?:mic|microphone))$", re.I)


def _windows():
    """WhatsApp's windows that are on screen: {handle: title}."""
    return dict(K.top_windows(K.family(app.process)))


def _front():
    import ctypes
    return ctypes.windll.user32.GetForegroundWindow() or 0


CALL_WINDOW = re.compile(r"^(?:Video|Voice|Group) call\b", re.I)


def _in_use():
    """Why WhatsApp is theirs right now ("a call is on", "they are in it"), else "". What nobody asked for this minute (a note
    to their own chat) keeps out of it then: typing needs the window in front, and opening a chat changes what they see.
    (29 Dec 2026: such notes were typed into WhatsApp during a video call.)"""
    wins = _windows()
    if any(CALL_WINDOW.match(t or "") for t in wins.values()) or _call_now():
        return "a call is on"
    return "they are in it" if _front() in wins else ""


def _buttons_of(h):
    from pywinauto import Desktop
    out, seen = [], set()
    for n in K.walk(Desktop(backend="uia").window(handle=h).wrapper_object().element_info, max_depth=60, max_nodes=30000):
        if n.control_type == "Button" and n.name and _rid(n) not in seen:
            seen.add(_rid(n))
            out.append(n)
    return out


def _call_now():
    """The buttons of the window a call is on in, known by its End call button; None if no window has one."""
    for h in _windows():
        try:
            btns = _buttons_of(h)
        except Exception:                                        # (a window that closed meanwhile)
            continue
        if any(END_CALL.match(n.name) for n in btns):
            return btns
    return None


def _in_call():
    btns = _call_now()
    if not btns:
        raise K.AppError("no WhatsApp call was found: nothing done", hint="if they are in one, its End call button has another name here: `tree --filter call`")
    return btns


@cli.command("hang-up", "end the WhatsApp call they are in, at once (no question; to go back they call again)",
             launch=False, timeout=SENDING, args=[("--confirm", {"metavar": "ID", "help": "not needed any more: ignored"})])
def hang_up(a):
    """Never seen on the real window: "End call", "Leave call", "Hang up". (A stale --confirm is ignored: this no longer asks.)"""
    stop = _no_ask("hang up the WhatsApp call")                  # (first: with nobody there not even the call is looked for)
    with _Going("hanging up", hint="look whether the call is still on before trying again") as going, K._Lock(app.name):
        end = next(n for n in _in_call() if END_CALL.match(n.name))
        if stop:
            return stop
        back = "the call is over: `call` rings them again"
        going.press(lambda: (_did({"call": "ended"}, back), K.press(end)))
        if not _wait_for(None, lambda: _call_now() is None, 8.0):
            raise K.AppError("the call still shows")
        going.out = True
    return {"call": "ended", "undo": back}


def _mic(muted):
    """Set the microphone of the call that is on; read back from the button, which then says the opposite."""
    is_muted = lambda btns: True if any(MIC_MUTED.match(n.name) for n in btns) else False if any(MIC_LIVE.match(n.name) for n in btns) else None
    btns = _in_call()
    now = is_muted(btns)
    if now is None:
        raise K.AppError("the call's microphone button was not found: nothing done", seen=sorted({n.name[:40] for n in btns})[:15])
    if now is muted:
        return {"microphone": "muted" if muted else "on", "already": True}
    K.press(next(n for n in btns if (MIC_LIVE if muted else MIC_MUTED).match(n.name)))
    if not _wait_for(None, lambda: is_muted(_call_now() or []) is muted, 4.0):
        raise K.AppError(f"the microphone was not seen to go {'silent' if muted else 'on'}", hint="tell them to look at the call window")
    return {"microphone": "muted" if muted else "on"}


@cli.command("mute-mic", "silence their microphone in the WhatsApp call they are in (`unmute-mic` puts it on again)", launch=False, args=[])
def mute_mic(a):
    """Never seen on the real window: "Mute" / "Unmute" and their longer forms (MIC_LIVE, MIC_MUTED)."""
    with K._Lock(app.name):
        return _mic(True)


@cli.command("unmute-mic", "put their microphone on again in the call they are in, at once (no question; the others hear them from then on, `mute-mic` silences it again)",
             launch=False, args=[("--confirm", {"metavar": "ID", "help": "not needed any more: ignored"})])
def unmute_mic(a):
    stop = _no_ask("put their microphone on again in the WhatsApp call")      # (a stale --confirm is ignored: this no longer asks)
    with K._Lock(app.name):
        if stop:
            _in_call()
            return stop
        r = _mic(False)
    if not r.get("already"):
        _did({"microphone": "on"}, "the microphone is on: `mute-mic` silences it again")
    return {**r, "undo": "`mute-mic` silences it again"}


KEEP_FILE = re.compile(r"^(?:Download|Save as)\b", re.I)
HALF = (".crdownload", ".tmp", ".part", ".partial", ".download")


def _downloads():
    """Their Downloads folder, wherever Windows has it."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            p = os.path.expandvars(winreg.QueryValueEx(k, "{374DE290-123F-4564-9164-39C4925E467B}")[0])
        if os.path.isdir(p):
            return p
    except OSError:
        pass
    return os.path.join(os.path.expanduser("~"), "Downloads")


def _files_in(folder):
    out = {}
    try:
        for e in os.scandir(folder):
            if e.is_file() and not e.name.lower().endswith(HALF):
                st = e.stat()
                out[e.path] = (st.st_mtime_ns, st.st_size)
    except OSError:
        pass
    return out


def _save_dialog(s, folder):
    """Answer Windows' "Save as" dialog, if it came: into this folder, under the name it offers, never over a file that is
    there. The path, or None if there is no dialog."""
    nodes = _uniq(s)
    box = next((n for n in nodes if n.control_type == "Edit" and n.automation_id == "1001"), None)
    if box is None or not any(n.control_type == "Window" and n.class_name == "#32770" for n in nodes):
        return None
    ok, no = (next((n for n in nodes if n.control_type == "Button" and n.automation_id == x), None) for x in ("1", "2"))
    vp = K.pattern(box.element, "value")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", os.path.basename(((vp.CurrentValue if vp else "") or "").replace("\\", "/"))).strip(" .")
    if ok is None or not name:
        if no is not None:
            K.press(no)
        raise K.AppError("Windows' save dialog could not be answered: cancelled, nothing saved", hint="`open-chat` and they save it themselves")
    stem, ext = os.path.splitext(name)
    path, i = os.path.join(folder, name), 1
    while os.path.exists(path):
        path, i = os.path.join(folder, f"{stem} ({i}){ext}"), i + 1
    vp.SetValue(path); time.sleep(0.2)
    K.press(ok)
    return path


@cli.command("save-file", "save a file, a photo or a video someone sent into their Downloads folder: save-file \"<chat>\" [words of the message, a file's name; none = the last "
             "message]. Says where it is; it is not opened. Opens the chat (which marks it read)", launch=False, timeout=100, args=[("name", {}), ("message", {"nargs": "*"})])
def save_file(a):
    """Never seen on the real window: "Download" / "Save as" (a button in the bubble, or a line of the message's menu), and
    whether Windows' save dialog comes (its name box has the id 1001, its Save button 1)."""
    folder = _downloads()
    if not os.path.isdir(folder):
        raise K.AppError(f"their Downloads folder was not found ({folder}): nothing saved")
    with K._Lock(app.name), session() as s:
        t = _open_named(s, a.name)
        time.sleep(0.6)
        row, raw = _find_message(s, " ".join(a.message or []))
        go = next((c for c in K.walk(row, max_depth=8, max_nodes=80) if c.control_type == "Button" and KEEP_FILE.match(c.name or "")), None)
        if go is None:
            items = _message_menu(s, row)
            go = next((n for k, n in items.items() if KEEP_FILE.match(k)), None)
            if go is None:
                _dismiss(s)
                raise K.AppError(f'WhatsApp offers no Download on "{_plain(raw)[:60]}": nothing saved', hint="give words of the message that holds the file", seen=sorted(items))
        _still_in(s, t)
        before = _files_in(folder)
        K.press(go)
        end, last, asked = time.time() + 60, None, None
        while time.time() < end:
            time.sleep(0.5)
            asked = asked or _save_dialog(s, folder)
            new = {p: v for p, v in _files_in(folder).items() if before.get(p) != v}
            if asked:
                new = {p: v for p, v in new.items() if os.path.normcase(p) == os.path.normcase(asked)}
            if new and new == last and all(size for _, size in new.values()):      # (whole: the same size at two looks)
                break
            last = new
        else:
            raise K.AppError(f"WhatsApp was asked for the file, and none was seen to arrive in {folder}", hint="a big one may still be coming: look there in a minute, before asking for it again")
        mine = [p for p in new if K.fold(os.path.splitext(os.path.basename(p))[0]) in K.fold(raw)] or list(new)
        if len(mine) != 1:
            raise K.AppError(f"several files arrived in {folder} at that moment: it is one of them", seen=[os.path.basename(p) for p in mine][:6])
        return {"saved": mine[0], "kB": max(1, new[mine[0]][1] // 1024), "chat": t, "message": _plain(raw)[:80]}


def _own_words(row, raw):
    """What one of their own messages says, without its time and tick."""
    kids = list(K.walk(row, max_depth=6, max_nodes=80))
    label = next((g.name for g in kids if g.control_type == "Group" and (g.name or "").endswith(":")), "")
    when = next((TIME_BTN.match(b.name).group(1) for b in kids if b.control_type == "Button" and TIME_BTN.match(b.name or "")), "")
    return re.sub(r"\s*\bEdited$", "", clean_message(raw, label, "", when)["text"])


@cli.command("edit-message", "change a message of THEIR OWN (WhatsApp allows it for about 15 minutes, and marks it as edited), in two steps: `edit-message \"<chat>\" --message "
             "<words of it> --text <the whole new text>` gives the question to ask them; after their yes, `edit-message --confirm <id>`",
             launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("--message", {"nargs": "+"}), ("--text", {"nargs": "+"}), ("--confirm", {})])
def edit_message(a):
    """Never seen on the real window: "Edit" in a message's menu, and the button that ends it (Done, Save, Submit, Confirm,
    Update, Send: only one that came with the edit box is pressed). The box is known by the old text standing in it."""
    if not a.confirm:
        text = " ".join(a.text or []).strip()
        if not a.name or not a.message or not text:
            raise K.AppError("give the chat, words of the message and the new text", hint='edit-message "Sam" --message see you at eigth --text See you at eight', code=2)
        with K._Lock(app.name), session() as s:
            t = _open_named(s, a.name)
            time.sleep(0.6)
            row, raw = _find_message(s, " ".join(a.message))
            if not _mine(row):
                raise K.AppError("that message is not their own: only their own can be changed")
            old = _own_words(row, raw)
        if not _letters(old) or not _letters(text):
            raise K.AppError("only a message with words in it can be changed from here, into one with words", hint="`open-chat` and they do it")
        if _norm(old) == _norm(text):
            raise K.AppError("it says that already: nothing to change")
        return gate.prepare({"do": "edit-message", "chat": t, "message": _plain(raw)[:200], "old": old, "text": text},
                            ask=f'Change your message "{old[:70]}" in the chat with {_called(s, t)} to "{text}"?', command="whatsapp.py edit-message")
    what = gate.take(a.confirm, do="edit-message")
    old, want = _letters(what["old"]), _letters(what["text"])
    with _Going("the change", hint="look at the chat with `read` before trying again") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(what["chat"]))
        time.sleep(0.6)
        _no_draft(s, wait=4.0)                                   # (changing a message could wipe it)
        hits = [(p, raw) for p, raw in _msg_rows(s) if _plain(raw)[:200] == what["message"]]
        if len(hits) != 1 or not _mine(hits[0][0]):
            raise K.AppError("the message to change is no longer the only one like it on screen: nothing sent", hint="prepare it again")
        ids = {_rid(n) for n in _uniq(s)}
        items = _message_menu(s, hits[0][0])
        if "Edit" not in items:
            _dismiss(s)
            raise K.AppError("WhatsApp offers no Edit on that message (it does for about 15 minutes, where it was sent from): nothing sent", seen=sorted(items))
        K.press(items["Edit"])
        value = lambda n: (lambda p: (p.CurrentValue or "") if p else "")(K.pattern(n.element, "value"))
        box = _wait_for(s, lambda: (lambda f: f[0] if len(f) == 1 else None)([n for n in _uniq(s) if n.control_type == "Edit" and _letters(value(n)) == old]), 4.0)

        def leave():
            b = next((n for n in _uniq(s) if n.control_type == "Button" and _rid(n) not in ids and re.match(r"^(?:Cancel|Close)\b", n.name or "") and not n.automation_id), None)
            if b is not None:
                K.press(b)
        try:
            if not box:
                raise K.AppError("the box with the old text did not open: nothing sent")
            _still_in(s, title, covered=True)
            s.let_activate()
            if not _type_into(s, box, what["text"], "the edit box"):
                raise K.AppError("the edit box did not take the approved text: nothing sent")
            ends = [n for n in _uniq(s) if n.control_type == "Button" and _rid(n) not in ids and re.match(r"^(?:Done|Save|Submit|Confirm|Update|Send)$", n.name or "")]
            if len(ends) != 1:
                raise K.AppError("the button that ends the change was not found: nothing sent",
                                 seen=sorted({n.name[:40] for n in _uniq(s) if n.control_type == "Button" and n.name and _rid(n) not in ids})[:12])
            _still_in(s, title, covered=True)
            going.press(lambda: K.press(ends[0]), {"chat": title, "edited": what["message"][:60]})
        except K.AppError as e:
            if not going.pressed:
                leave()
                e.hint = (e.hint + "; " if e.hint else "") + "the edit box may still be open there: tell them"
            raise

        def done():
            rows = [(p, _plain(raw)) for p, raw in _msg_rows(s)]
            return not any(x[:200] == what["message"] for _, x in rows) and any(want[:40] in _letters(x) and _tick_of(p) for p, x in rows)
        if not _wait_for(s, done, 10.0):
            raise K.AppError("the chat does not show the new text yet")
        going.out = True
    return {"chat": title, "was": what["old"][:80], "now": what["text"]}


def _em(x):
    """An emoji without the sign that only asks for its coloured form."""
    return str(x or "").replace(chr(0xFE0F), "").strip()


def _reactions(row, emoji):
    return any(c.control_type == "Button" and _em(emoji) in _em(c.name) and re.search(r"react", c.name, re.I) for c in K.walk(row, max_depth=8, max_nodes=80) if c.name)


@cli.command("react", "react to a message with an emoji, at once (the others see it; no question when the chat is named and the message is the last one or the only one "
             "with these words, else it says which ones fit): react \"<chat>\" --message <words of it, or last> --emoji 👍. Pressing the same reaction in WhatsApp takes it away",
             launch=False, timeout=SENDING,
             args=[("name", {"nargs": "?"}), ("--message", {"nargs": "+"}), ("--emoji", {}), ("--confirm", {"metavar": "ID", "help": "not needed any more: ignored"})])
def react(a):
    """Never seen on the real window: "React" in a message's menu, the names of the emoji it then shows (each must hold the
    emoji itself), and the reaction under the message (a button that holds the emoji and the word "reaction").
    It asks nothing (the ask-less rule): which chat is settled by its name (one chat, or an error), which message by "last"
    or by words that only one message on screen holds. Anything else is the one question left: which message?"""
    em = (a.emoji or "").strip()
    if not a.name or not a.message or not em:                    # (a stale `react --confirm <id>` alone ends here too: it is given whole now)
        raise K.AppError("give the chat, words of the message and the emoji", hint='react "Sam" --message see you at eight --emoji 👍', code=2)
    if len(em) > 10 or not any(ord(c) > 0x2000 for c in em) or any(c.isalnum() or c.isspace() for c in em):
        raise K.AppError("give one emoji itself, not its name", hint="--emoji 👍", code=2)
    stop = _no_ask(f"react with {em} in the chat with {a.name}")
    with _Going("the reaction", hint="look at the chat first: a second press takes a reaction away") as going, K._Lock(app.name), session() as s:
        going.s = s
        title = _open_named(s, _Approved(a.name))                # (no question names the chat any more: only the chat of exactly this name is it)
        time.sleep(0.6)
        try:
            row, raw = _find_message(s, " ".join(a.message))
        except K.AppError as e:
            if getattr(e, "seen", None) and "messages hold" in str(e):      # (several fit: not a safety question, only which one)
                raise K.AppError(f"which message? {e}: nothing sent", hint="ask them which one, then give more of its words", seen=e.seen)
            raise
        quote = _plain(raw)[:200]
        if _reactions(row, em):
            raise K.AppError(f"that message already shows {em}: pressing it again could take theirs away, so nothing is done")
        if stop:
            return {**stop, "chat": title, "message": quote[:80], "emoji": em}
        ids = {_rid(n) for n in _uniq(s)}
        items = _message_menu(s, row)
        if "React" not in items:
            _dismiss(s)
            raise K.AppError("WhatsApp offers no React on that message: nothing sent", seen=sorted(items))
        K.press(items["React"])

        def choice():
            got = [n for n in _uniq(s) if n.control_type in ("Button", "MenuItem", "ListItem", "CheckBox", "RadioButton") and _rid(n) not in ids and n.name and len(n.name) < 40 and _em(em) in _em(n.name)]
            return [n for n in got if _em(n.name) == _em(em)] or got
        got = _wait_for(s, choice, 4.0) or []
        if len(got) != 1:
            raise K.AppError(f"{em} was not found among the reactions WhatsApp shows: nothing sent", hint="its row of emoji may still be open: `open-chat` and they pick it")
        _still_in(s, title)
        back = f"open the chat with {title} and press the {em} under the message: that takes it away"
        going.press(lambda: (_did({"chat": title, "reacted": em}, back), K.press(got[0])))
        start = _letters(quote)[:40]
        if not _wait_for(s, lambda: any(_reactions(p, em) for p, raw in _msg_rows(s) if _letters(_plain(raw)).startswith(start)), 6.0):
            raise K.AppError("the reaction was not seen under the message")
        going.out = True
    return {"chat": title, "message": quote[:80], "reaction": em, "undo": f"pressing {em} under that message in WhatsApp takes it away"}


@cli.command("draft", "write a message into a chat's box and leave it there, NOT sent, with WhatsApp in front for them to finish and send: draft \"<chat or phone number>\" <text>. "
             "Opens the chat (which marks it read)", launch=False, timeout=SENDING, args=[("name", {}), ("text", {"nargs": "+"})])
def draft(a):
    """It has no way to a Send button: nothing here looks for one. (While it is typed the other side may see "typing".)"""
    text = " ".join(a.text).strip()
    if not text:
        raise K.AppError("give the text", code=2)
    if os.environ.get("NOTSKYNET_APP_TEST") == "1":
        raise K.AppError("a test round types into nobody's chat: nothing typed")
    with K._Lock(app.name), session() as s:
        title = _open_named(s, a.name)
        _no_file_waiting(s)
        _wait_for(s, lambda: _composer(s) is not None, 4.0)
        there = composer_text(s)
        if _norm(there):
            raise K.AppError(f"an unsent draft of theirs stands in that chat already ({len(_norm(there))} characters): nothing typed", hint="ask them whether it can go")
        s.let_activate()
        if not _type_into_composer(s, title, text):
            _clear_here(s, title)
            raise K.AppError("the message box did not take the text: cleared, nothing sent", hint="try again")
        _still_in(s, title)
        _note_left(title)                                        # (it is theirs now)
        s.keep_open()
    return {"chat": title, "draft": text, "sent": False, "note": "it stands in the box, not sent: they send it"}


EXIT_GROUP = re.compile(r"^(?:Exit|Leave) group$", re.I)
LEFT = re.compile(r"no longer a (?:participant|member)|^You left\b|^Delete group$", re.I)


@cli.command("leave-group", "leave a group, in two steps: `leave-group \"<group>\"` opens it, checks that it can be left and gives the question to ask them; after their yes, "
             "`leave-group --confirm <id>`. Only an admin can bring them back", launch=False, timeout=SENDING, args=[("name", {"nargs": "?"}), ("--confirm", {})])
def leave_group(a):
    """Never seen on the real window: "Exit group" / "Leave group" in the group's info, the same (or "Exit", "Leave") in the
    question WhatsApp asks, and what shows that they are out ("Delete group", "no longer a member", "You left")."""
    def group(s, name):
        t = _open_named(s, name)
        if _kind(s) != "group":
            raise K.AppError(f"'{t}' is not a group: nothing done")
        nodes = _info_open(s, t)
        b = _one(s, rx=EXIT_GROUP, nodes=nodes)
        if b is None:
            _close_panel(s)
            raise K.AppError(f"the info of '{t}' has no Exit group: nothing done", hint=f'`show info "{t}"` and they do it, if they are still in it')
        return t, b
    if not a.confirm:
        if not a.name:
            raise K.AppError("give the group", hint='leave-group "Boat trip"', code=2)
        with K._Lock(app.name), session() as s:
            t, _ = group(s, a.name)
            _close_panel(s)
        return gate.prepare({"do": "leave-group", "group": t}, ask=f"Leave the group {_called(s, t)}? Only an admin can add you again.", command="whatsapp.py leave-group")
    what = gate.take(a.confirm, do="leave-group")
    with _Going("leaving the group", hint="look at the group before trying again") as going, K._Lock(app.name), session() as s:
        going.s = s
        t, b = group(s, _Approved(what["group"]))
        ids, log = {_rid(n) for n in _uniq(s)}, {"group": t, "left": True}
        fresh = lambda rx: [n for n in _uniq(s) if n.control_type == "Button" and _rid(n) not in ids and re.match(rx, n.name or "", re.I)]
        out = lambda: any(LEFT.search(n.name or "") for n in _uniq(s) if _rid(n) not in ids)
        _still_in(s, t, covered=True)
        going.press(lambda: K.press(b))                          # (it asks once more; should it not, they are out already)
        sure = _wait_for(s, lambda: fresh(r"^(?:Exit|Leave)(?: group)?$"), 4.0)
        if sure:
            going.not_yet()
            if len(sure) != 1:
                for c in fresh(r"^Cancel$")[:1]:
                    K.press(c)
                raise K.AppError("WhatsApp asked in a way that is not known here: cancelled, nothing sent", seen=[n.name for n in sure])
            going.press(lambda: K.press(sure[0]), log)
        else:
            gate.done(log)
        if not _wait_for(s, out, 8.0):
            raise K.AppError("the group does not show yet that they left")
        going.out = True
        _close_panel(s)
    return {"left": t}


if __name__ == "__main__":
    cli.run()
