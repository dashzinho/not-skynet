"""25 Dec 2026: read through, the WhatsApp ability took two chats of one name for one and used the first, let "tell Sam ..." be
the yes for any Sam, sent a file without looking which chat was open by then, threw away what they had begun to write, and
called things done that it had not looked at. And what a person does every day was missing: keep a file, correct a message,
react, leave a draft, hang up. Tried on a page kept in memory (all names invented): no window of this PC is looked at."""
import importlib.util, json, os, tempfile

import spoken

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("whatsapp_never_twice", os.path.join(HERE, "whatsapp_never_twice.py"))
NT = importlib.util.module_from_spec(_s); _s.loader.exec_module(NT)

# a chat list and a search over the page of the other case: a chat is (name, when, last message[, section]); selecting its
# name line opens it, unless it is dead
WORLD = NT.PAGE + r"""
import datetime
sys.path.append(os.path.join(P.ROOT, "tests"))
import spoken
os.makedirs(P.CONFIG, exist_ok=True)
K.time = W.time
for k in ("_open_named", "_title", "_type_into_composer", "_clear_composer"): globals()["real" + k] = REAL[k]
view = {"q": "", "chats": [], "dead": ()}
def line(i, c):
    name, when, last = c[:3]
    head = N("DataItem", f"{name} {when}".strip(), top=1000 + 40 * i, pats={"legacy": types.SimpleNamespace(Select=lambda f: name in view["dead"] or setattr(page, "title", c[4] if len(c) > 4 else name), DoDefaultAction=lambda: None)})
    return N("DataItem", f"{name} {when} {last}".strip() if when else name, [head], top=1000 + 40 * i, pats={"legacy": types.SimpleNamespace(Select=lambda f: None, DoDefaultAction=lambda: None)})
def chats(*cs, dead=()):
    view.update(q="", chats=[(c, line(i, c)) for i, c in enumerate(cs)], dead=dead)
def drawn():
    out, sec = [], None
    for c, n in view["chats"]:
        q, key = W._chat_key(view["q"]), W._chat_key(c[0])
        if q and q not in key and q not in key.replace(" ", ""): continue
        if len(c) > 3 and c[3] and c[3] != sec: sec = c[3]; out.append(N("DataItem", sec))
        out += [n, *n.kids]
    return out
Page.nodes = lambda s, **k: drawn() + list(s.controls.values()) + s.rows()
W._search = lambda s: types.SimpleNamespace(element=El(N("Edit", pats={"value": types.SimpleNamespace(SetValue=lambda v: view.update(q=v))}), 0))
W._open_named = real_open_named
Page.last_readback = None
def shown(r): return {k: v for k, v in r["r"].items() if k != "next"}
"""

RIGHT = WORLD + r"""
OLD = {"text": "on my way", "at": "08:01", "tick": "Read"}
say = {"do": "send", "chat": "Sam", "text": "on my way"}
SAMS = [("Sam", "Monday", "see you there"), ("Sam", "14:05", "ok"), ("Kim", "Monday", "thanks")]
fresh(OLD); chats(*SAMS); add("Send", lambda: leaves("on my way"))
out["two"] = [go("send", args=["Sam", "hi"]), go("read", args=["Sam"]), go("peek", args=["Sam"]), go("chats")]
keep = W.gate.take; out["two, after a yes"] = go("send", say); W.gate.take = keep
fresh(OLD); chats(("Boat trip", "Monday", "ok", "Chats"), ("Boat trip", "Monday", "ok", "Groups in common")); out["listed twice"] = go("send", args=["Boat trip", "hi"])

# a name that differs by an emoji only, already open while the row does not open
fresh(OLD); chats(("Sam", "Monday", "x"), ("Sam \u2b50", "Monday", "y"), dead=("Sam",)); page.title = "Sam \u2b50"; out["lookalike"] = go("open-chat", args=["Sam"])
chats(("Sam", "Monday", "x"), ("Sam \u2b50", "Monday", "y")); page.title = "Sam \u2b50"; out["lookalike opens"] = go("open-chat", args=["Sam"])
chats(("Lee \u2b50", "Monday", "x", None, "Lee")); out["header without its emoji"] = go("open-chat", args=["Lee"])
out["same"] = [W._same("Ana (You)", "Ana"), W._same("\U0001F338", "\U0001F525"), W._same("Lee \u2b50", "Lee")]
chats((" ".join(["+351", "900", "000", "000"]), "Monday", "x")); out["number"] = go("send", args=["".join(["+351", "900", "000", "000"]), "hi"])

# "tell Sam ..." is the yes only when no other chat could be meant, and never for a reply
def told(words):
    os.makedirs(P.RAW, exist_ok=True)
    f = os.path.join(P.RAW, datetime.date.today().isoformat() + ".jsonl")
    open(f, "w", encoding="utf-8").write(json.dumps(spoken.line({"t": time.time() - 1, "kind": "turn", "role": "user", "text": words})) + "\n")
def confirm(pid):
    try: return {"took": W.gate.take(pid, do="send")}
    except K.AppError as e: return {"error": str(e)}
told("Tell Sam the parcel arrived"); fresh({"text": "Dinner at eight?", "at": "19:02"})
chats(("Sam", "Monday", "x"), ("Sam Kim", "Monday", "y")); out["order, two fit"] = go("send", args=["Sam", "the parcel arrived"]); out["order, two fit: confirm"] = confirm(out["order, two fit"]["r"]["prepared"])
chats(("Sam Costa", "Monday", "x"), ("Kim", "Monday", "y")); out["order, one fits"] = go("send", args=["Sam Costa", "the parcel arrived"]); out["order, one fits: confirm"] = confirm(out["order, one fits"]["r"]["prepared"])
told("Reply to Sam the parcel arrived"); out["order, reply"] = go("reply", args=["Sam Costa", "--to", "dinner", "--text", "the parcel arrived"])

# they click on another chat before the file is chosen, while its preview opens, before the call is pressed
f = os.path.join(P.STATE, "plan.pdf"); open(f, "w").write("x"); chosen = []
def clicked(when):
    fresh(OLD); chats(("Sam", "Monday", "x")); add("Attach"); chosen.clear()
    K.expand = lambda n, collapse=False: when == "menu" and setattr(page, "title", "Kim") or True
    page.menu = {"Document": lambda: (chosen.append(1), add("plan", kind="Text"), add("Send", lambda: leaves("plan.pdf")), when == "preview" and setattr(page, "title", "Kim"))}
    return {**go("send-file", {"do": "send-file", "chat": "Sam", "path": f, "caption": ""}), "chosen": len(chosen), "left": [m["text"] for m in page.msgs]}
out["file"] = [clicked("menu"), clicked("preview"), clicked("never")]; K.expand = lambda n, collapse=False: True
rung = []; fresh(); add("Voice call", lambda: rung.append(1)); keep = W._windows
W._windows = lambda: page.__setattr__("title", "Kim") or {1: "WhatsApp"}
out["call"] = [go("call", {"do": "call", "chat": "Sam", "kind": "voice"}), rung]; W._windows = keep

# what they had begun to write there
W._type_into_composer, W._composer, page.h = real_type_into_composer, lambda s, wait=0: N("Edit", "Type a message"), 1
W._clear_composer = lambda s: box.__setitem__(0, "") or True
K.give_focus = K.take_focus = lambda x: True
def typed(text, *a, **k): box[0] += text; return True
K.type_text = typed
def drafted():
    fresh(OLD); chats(("Sam", "Monday", "x")); box[0] = "half a thought"; page.typed = False; add("Send", lambda: leaves("on my way"))
    return {**go("send", say), "box": box[0]}
out["draft"] = drafted()

# later
t = lambda d: time.strftime("%Y-%m-%d %H:%M", time.localtime(now[0] + d))
W.gate.take = keep = REAL["gate"].__class__.take.__get__(W.gate)
fresh(); chats(("Sam", "Monday", "x")); out["date"] = [go("schedule-send", args=["Sam", "hi", "--at", "2099-1-6  9:00"]), go("schedule-send", args=["Sam", "hi", "--at", "2099-01-06 09:00"])]
W._write_json(W.STANDING, [{"id": "a", "chat": "Sam", "text": "x", "from": t(60), "until": t(90)}, {"id": "b", "chat": "Sam", "text": "x", "sent": "2026-12-25 10:00:00"}, {"id": "c", "chat": "Sam", "text": "x", "sending": "2026-12-25 10:00:00"}])
out["cancel"] = [go("scheduled", args=["--cancel", x])["r"] for x in "abcd"]; out["kept"] = [i["id"] for i in W._standing()]

# done is only what was seen
def select(changes):
    def f(s, name, items):
        if changes: chats(("Sam", "Monday", "x 3 unread messages")) if "unread" in items[0] else chats(("Kim", "Monday", "y"))
        return "Sam", items[0]
    return f
def ticked(cmd, changes, *start):
    fresh(); add("Chats"); chats(*start or [("Sam", "Monday", "x")]); W._selected_action = select(changes); return go(cmd, args=["Sam"])["r"]
out["marks"] = [ticked("mark-unread", True), ticked("mark-unread", False), ticked("mark-unread", False, ("Sam", "Monday", "x 3 unread messages")), ticked("archive", True), ticked("archive", False)]
fresh(OLD); chats(("Sam", "Monday", "x")); page.menu = {"Star": None}; out["star"] = go("star", args=["Sam"])["r"]

# a button that is not there is said in plain words, and what was half made is closed
W._back = lambda s: page.said.append("back") and False
def picked(s, m): add("Remove Lee from add list")
W._pick_members = picked
fresh(); add("Chats"); add("New chat", lambda: add("New group", lambda: add("Add group members", kind="Text")))
out["no next"] = go("new-group", {"do": "new-group", "group": "Boat trip", "members": ["Lee"]}); W.gate.take = keep
fresh(); W._info_open = lambda s, t: list(page.controls.values()); add("Notification settings"); add("Mute notifications"); add("Always", kind="RadioButton"); out["no mute"] = go("mute", args=["Sam"])

# who is meant is looked up before anything is asked
def people(*names):
    fresh(); add("Chats"); chats(("Boat trip", "Monday", "x"), ("Sam", "Monday", "x"))
    val = {"value": types.SimpleNamespace(SetValue=lambda v: ([page.controls.pop(k) for k in [k for k in page.controls if k.startswith("row")]],
           [page.controls.__setitem__(f"row{i}", N("DataItem", n, top=10 + 50 * i, pats={"value": 1})) for i, n in enumerate(names) if W._chat_key(v) in W._chat_key(n)]))}
    add("New chat", lambda: add("Search name or number", kind="Edit", pats=val))
people("Lee", "Kim Park", "Kim Park", "Rob \u2b50")
page.kind = "group"
out["people"] = {k: go(c, args=a)["r"] for k, c, a in (("ok", "new-group", ["Boat trip", "lee", "rob"]), ("none", "new-group", ["Boat trip", "Zoe"]), ("two", "add-member", ["Boat trip", "Kim Park"]), ("card", "send-contact", ["Sam", "Zoe"]))}
fresh(); add("Chats"); add("Kim"); add("New chat", lambda: (add("Search name or number", kind="Edit", pats={"value": types.SimpleNamespace(SetValue=lambda v: None)}), add("Kim Park Hey there"), add("Kimberley")))
out["people"]["as buttons"] = [go("new-group", args=["Boat trip", x])["r"] for x in ("Kim Park", "Lee")]; people("Lee")
page.kind = "contact"; out["people"]["no group"] = go("add-member", args=["Sam", "Lee"])["r"]
out["rule"] = go("allow", args=["Sam", "--about", "the parcel"])["r"]; page.kind = "group"; out["rule, group"] = go("allow", args=["Boat trip", "--about", "the parcel"])["r"]
fresh(OLD); chats(("Sam", "Monday", "x")); add("Send", lambda: leaves("on my way")); out["rule sends to a group"] = go("send", {**say, "person": True}); W.gate.take = keep
fresh(OLD); chats(("Sam", "Monday", "x"), ("Sam Kim", "Monday", "x"), ("Lee", "Monday", "x"))
out["forward"] = [go("forward", args=["Lee", "--message", "on my way", "--to", "".join(["+351", "900", "000", "001"])])["r"], go("forward", args=["Lee", "--message", "on my way", "--to", "Sam"])["r"]]
# the newer commands too: after a yes to Sam, neither a lookalike nor the chat left open will do
def alike(cmd, **what):
    fresh({"text": "see you", "at": "19:02", "tick": "Read"}); page.title = "Kim"; chats(("Sam \u2b50", "Monday", "x")); page.kind = "group" if cmd == "leave-group" else "contact"
    page.menu = {"Edit": lambda: page.said.append("EDIT"), "React": lambda: page.said.append("REACT")}
    keep = W._info_open; W._info_open = lambda s, t: [N("Button", "Exit group", do=lambda: page.said.append("LEFT"))]
    # (a reaction asks nothing since the ask-less rule: it is given whole, and the chat must still be exactly that one)
    try: return {**(go(cmd, args=[what["chat"], "--message", "see you", "--emoji", what["emoji"]]) if cmd == "react" else go(cmd, {"do": cmd, **what})), "open": page.title}
    finally: W._info_open = keep
out["alike"] = [alike("leave-group", group="Sam"), alike("edit-message", chat="Sam", message="see you 19:02", old="see you", text="bye"), alike("react", chat="Sam", message="see you 19:02", emoji="\U0001F44D")]
print(json.dumps(out))
"""

NEW = WORLD + r"""
chats(("Sam", "Monday", "x"), ("Boat trip", "Monday", "y"))
def after_yes(cmd, args):
    "both steps: what the first one prepared is what the second does"
    first = go(cmd, args=args)["r"]
    if "ask" not in first: return [first]
    pend = json.load(open(W.gate.file, encoding="utf-8"))["what"]; keep = W.gate.take
    try: return [first, go(cmd, pend)]
    finally: W.gate.take = keep

# archived chats: the usual list stays in the page behind them
class T: CurrentToggleState = 0
def archive(rows):
    fresh(); add("Chats"); add("Archived")
    def on(n, on=True):
        if n.name == "Archived": [page.controls.__setitem__(f"a{i}", line(50 + i, c)) for i, c in enumerate(rows)]
        return True
    K.toggle_on = on
    return go("chats", args=["--archived"])["r"]
out["archived"], out["archived, unread by it"] = archive([("Old choir", "Monday", "bye"), ("Sam", "Friday", "z")]), archive([]); K.toggle_on = lambda n, on=True: True

# a file: a button in the bubble, a line of the menu, the save dialog, none, one that never comes
folder = os.path.join(P.STATE, "down"); os.makedirs(folder); W._downloads = lambda: folder
def put(name, size=5): open(os.path.join(folder, name), "w").write("x" * size)
put("plan.pdf"); put("old.txt")
SENT = {"text": "plan.pdf 2 pages", "at": "19:02"}
def keep_file(menu=None, button=None, after=()):
    fresh(dict(SENT)); page.menu = menu or {"Reply": None}
    if button:
        rows = Page.rows
        def with_button(s):
            got = rows(s); got[-1].kids.append(N("Button", "Download", do=button)); return got
        Page.rows = with_button
        try: return go("save-file", args=["Sam", "plan"])["r"]
        finally: Page.rows = rows
    return go("save-file", args=["Sam", *after])["r"]
out["save"] = {"button": keep_file(button=lambda: (put("plan (1).pdf"), put("plan (2).pdf.crdownload"))), "menu": keep_file({"Download": lambda: put("photo.jpg", 3000)}), "none": keep_file(), "never": keep_file({"Download": None})}
def dialog():
    offered = types.SimpleNamespace(CurrentValue="..\\..\\plan.pdf"); offered.SetValue = lambda v: setattr(offered, "CurrentValue", v)
    page.controls["w"] = N("Window", "Save As"); page.controls["w"].class_name = "#32770"
    page.controls["e"] = N("Edit", "File name:", pats={"value": offered}); page.controls["e"].automation_id = "1001"
    page.controls["s"] = N("Button", "Save", do=lambda: (open(offered.CurrentValue, "w").write("new"), drop("w", "e", "s"))); page.controls["s"].automation_id = "1"
out["save"]["dialog"] = keep_file({"Save as\u2026": dialog}); out["untouched"] = open(os.path.join(folder, "plan.pdf")).read()

# changing a message of their own
def edit(end="Done", takes=True, old="see you at eigth", offers=True, args=("--message", "eigth", "--text", "see you at eight"), draft=""):
    fresh({"text": "see you at eigth", "at": "19:02", "tick": "Read"}); box[0] = draft; add("Send", lambda: page.said.append("SEND PRESSED"))
    val = types.SimpleNamespace(CurrentValue=old)
    def opened():
        add("edit", kind="Edit", pats={"value": val}); add("Cancel", lambda: (page.said.append("cancelled"), drop("edit", "Cancel")))
        if end: add(end, lambda: (page.msgs.__setitem__(0, {"text": val.CurrentValue + " Edited", "at": "19:02", "tick": "Read"}), drop("edit", end)))
    page.menu = {"Reply": None, **({"Edit": opened} if offers else {})}
    W._type_into = lambda s, n, text, what="": takes and (setattr(val, "CurrentValue", text) or True)
    r = after_yes("edit-message", ["Sam", *args]); return {"r": r, "says": page.msgs[0]["text"], "said": list(page.said)}
out["edit"] = {"ok": edit(), "no end": edit(end=None), "other box": edit(old="something else"), "not taken": edit(takes=False), "too late": edit(offers=False), "same": edit(args=("--message", "eigth", "--text", "see you at eigth")), "draft": edit(draft="half")}
fresh({"text": "see you", "at": "19:02"}); out["edit"]["not theirs"] = {"r": [go("edit-message", args=["Sam", "--message", "see", "--text", "no"])["r"]]}

# a reaction
UP = "\U0001F44D"
def react(shows=(UP, "\u2764\ufe0f"), lands=True, there=False, emoji=UP):
    fresh({"text": "see you " + UP, "at": "19:02"}); rows = Page.rows; state = {"on": there}
    def with_it(s):
        got = rows(s)
        if state["on"]: got[-1].kids.append(N("Button", f"reaction {UP}. View reactions"))
        return got
    Page.rows = with_it
    page.menu = {"React": lambda: [add(x, lambda: state.update(on=lands)) for x in shows]}
    try: return after_yes("react", ["Sam", "--message", "see you", "--emoji", emoji])
    finally: Page.rows = rows
out["react"] = {"ok": react(), "unseen": react(lands=False), "not offered": react(shows=("\U0001F602",)), "already": react(there=True), "word": react(emoji="thumbsup")}

# a draft: typed, read back, never sent
W._type_into_composer = lambda s, title, text: box.__setitem__(0, text) or True
W._composer = lambda s, wait=0: 1
sent = []
def draft(begun=""): fresh(); box[0] = begun; add("Send", lambda: sent.append(1)); return {**go("draft", args=["Sam", "see", "you"]), "box": box[0]}
out["drafts"], out["drafts sent"] = [draft(), draft("mine")], sent

# a call
W._call_now = REAL["_call_now"]
def call(cmd, btns, end=True, flips=True, two=True):
    st = {"b": list(btns)}; pressed = []
    def do(x):
        pressed.append(x)
        if W.END_CALL.match(x): st["b"] = [] if end else st["b"]
        elif flips: st["b"] = [{"Mute": "Unmute", "Unmute": "Mute"}.get(y, y) for y in st["b"]]
    W._buttons_of = lambda h: [N("Button", x, do=lambda x=x: do(x)) for x in st["b"]]
    fresh(); return {"r": after_yes(cmd, []), "pressed": pressed}
out["calls"] = {"none": call("hang-up", ["Mute", "Leave"]), "ends": call("hang-up", ["Mute", "End call"]), "stays": call("hang-up", ["Mute", "End call"], end=False), "mute": call("mute-mic", ["Mute", "End call"]),
                "already": call("mute-mic", ["Unmute", "End call"]), "deaf": call("mute-mic", ["Mute", "End call"], flips=False), "unmute": call("unmute-mic", ["Unmute", "End call"]), "no button": call("mute-mic", ["End call"])}

# leaving a group; its question also has a Leave, and closing the panel must never press it
W._close_panel = REAL["_close_panel"]; W._dismiss = lambda s: None; page.w = types.SimpleNamespace(element_info=N("Window"))
def leave(kind="group", exit="Exit group", asks=("Cancel", "Exit group"), gone=True):
    fresh(); page.kind = kind; pressed = []
    W._info_open = lambda s, t: (exit and add("panel exit", lambda: [page.controls.__setitem__("q" + x, N("Button", x, do=lambda x=x: (pressed.append(x), gone and x != "Cancel" and add("Delete group")))) for x in asks]), exit and setattr(page.controls["panel exit"], "name", exit), add("Close", lambda: pressed.append("closed"), top=100)) and list(page.controls.values())
    return {"r": after_yes("leave-group", ["Boat trip"]), "pressed": pressed}
out["leave"] = {"ok": leave(), "person": leave(kind="contact"), "no button": leave(exit=None), "unknown": leave(asks=("Cancel", "Exit", "Leave")), "unseen": leave(gone=False)}
fresh(); hit = []; add("Close", top=100); add("Leave", lambda: hit.append("left")); W._close_panel(page); add("Leave poll? Your edits won't be saved", kind="Text"); W._close_panel(page); out["panel"] = hit
print(json.dumps(out))
"""


@spoken.with_key()
def run(check):
    err = lambda x: (x.get("r", x) if isinstance(x.get("r", x), dict) else x).get("error", "")
    with tempfile.TemporaryDirectory() as home:
        o = NT.drive(home, RIGHT)
    a, b, c, d = o["two"]
    check("whatsapp: two chats of the same name are two: nothing is asked, opened or sent, and both are listed to choose from",
          all("2 chats have that name" in err(x) and "Sam (Monday: see you there); Sam (14:05: ok)" in x["r"]["hint"] for x in (a, b, c)) and d["r"]["count"] == 3
          and "no single chat" in err(o["two, after a yes"]) and o["two, after a yes"]["log"] == [], str(o["two"])[:1200])
    check("...and one chat that a search lists twice is one", o["listed twice"]["r"].get("ask") == 'Send "hi" to Boat trip?', str(o["listed twice"]))
    check("whatsapp: a chat whose name differs only by an emoji is not taken for it, however it was left open",
          "did not open" in err(o["lookalike"]) and o["lookalike opens"]["r"] == {"chat": "Sam"} and o["header without its emoji"]["r"] == {"chat": "Lee"} and o["same"] == [False, False, True], str([o[k] for k in ("lookalike", "lookalike opens", "header without its emoji", "same")]))
    check("whatsapp: a number means the chat shown under it", o["number"]["r"].get("chat") == " ".join(["+351", "900", "000", "000"]), str(o["number"]))
    check("whatsapp: \"tell Sam ...\" is the yes only when no other chat fits that name, and not for Sam Costa",
          o["order, two fit"]["r"].get("ask") and o["order, two fit"]["r"].get("fits_too") == ["Sam Kim"] and "error" in o["order, two fit: confirm"]
          and o["order, one fits"]["r"].get("ask") and not o["order, one fits"]["r"].get("ordered") and "error" in o["order, one fits: confirm"], str({k: v for k, v in o.items() if k.startswith("order")}))
    check("...and never for a reply, whose quoted message they did not choose", o["order, reply"]["r"].get("ask") and not o["order, reply"]["r"].get("ordered"), str(o["order, reply"]))
    a, b, c = o["file"]
    check("whatsapp: a file does not go to a chat they clicked on meanwhile, nor is that chat rung",
          "another chat" in err(a) and a["chosen"] == 0 and "another chat" in err(b) and all(x["log"] == [] and x["left"] == ["on my way"] for x in (a, b)) and c["r"].get("sent_to") == "Sam"
          and "another chat" in err(o["call"][0]) and o["call"][1] == [], str([o["file"], o["call"]]))
    check("whatsapp: what they had begun to write there is left as it is, and nothing is sent over it (whatsapp_safe_send has every command)",
          "unsent draft" in err(o["draft"]) and o["draft"]["box"] == "half a thought" and o["draft"]["log"] == [], str(o["draft"]))
    check("whatsapp: a day typed without its zeros is kept as the schedule compares it", [x["r"].get("at") for x in o["date"]] == ["2099-01-06 09:00"] * 2, str(o["date"]))
    a, b, c, d = o["cancel"]
    check("whatsapp: a message that went out, or is going out, is not called cancelled", a == {"cancelled": "a"} and "too late" in b.get("error", "") and "may be out" in c.get("error", "") and "no such" in d.get("error", "") and o["kept"] == ["b", "c"], str(o["cancel"]))
    a, b, c, d, e = o["marks"]
    check("whatsapp: marked, archived and starred are said only when seen", a == {"chat": "Sam", "unread": True} and "not seen" in b.get("error", "") and c.get("already") and d.get("archived") is True and "still shows" in e.get("error", "")
          and "was not starred" in o["star"].get("error", ""), str([o["marks"], o["star"]]))
    check("whatsapp: a button that is missing is said in plain words, and a half-made group is closed", "Next button was not found: nothing created" in err(o["no next"]) and "back" in o["no next"]["said"] and "Mute button was not found" in err(o["no mute"]), str([o["no next"], o["no mute"]]))
    p = o["people"]
    check("whatsapp: people are looked up before the question, which names them as WhatsApp does", p["ok"].get("ask") == 'Create the group "Boat trip" with Lee, Rob \u2b50?' and "no single contact called 'Zoe'" in p["none"].get("error", "") and "2 have that name" in p["two"].get("error", "")
          and p["as buttons"][0].get("members") == ["Kim Park"] and "no single contact" in p["as buttons"][1].get("error", "") and "no single contact" in p["card"].get("error", "") and "is not a group" in p["no group"].get("error", ""), str(p))
    check("whatsapp: a rule is for one person, never for a group, also one that was made before", o["rule"].get("ask") and "is a group" in o["rule, group"].get("error", "") and "is a group" in err(o["rule sends to a group"]) and o["rule sends to a group"]["log"] == [], str([o["rule"], o["rule, group"], o["rule sends to a group"]]))
    check("whatsapp: a group is left, a message changed and reacted to only in the chat of exactly that name", all("no single chat called 'Sam'" in err(x) and x["open"] == "Kim" and x["said"] == [] and x["log"] == [] for x in o["alike"]), str(o["alike"]))
    a, b = o["forward"]
    check("whatsapp: a forward to a number without a chat is refused before it is asked", "no chat yet" in a.get("error", "") and b.get("ask"), str(o["forward"]))

    with tempfile.TemporaryDirectory() as home:
        n = NT.drive(home, NEW)
    check("whatsapp: the archived chats are listed by themselves, and an unread section is no empty one", [(c["chat"], c["last"]) for c in n["archived"]["chats"]] == [("Old choir", "bye"), ("Sam", "z")] and "no chat could be read" in n["archived, unread by it"].get("error", ""), str([n["archived"], n["archived, unread by it"]]))
    s = n["save"]; base = lambda x: os.path.basename(x.get("saved", ""))
    check("whatsapp: a file is saved, whole, and said where; nothing there is written over", base(s["button"]) == "plan (1).pdf" and base(s["menu"]) == "photo.jpg" and base(s["dialog"]) == "plan (2).pdf" and n["untouched"] == "xxxxx", str(s))
    check("...and without a Download, or when none arrives, it says so", "no Download" in s["none"].get("error", "") and "none was seen to arrive" in s["never"].get("error", ""), str(s))
    e = n["edit"]; two = lambda x: x["r"][1]["r"]
    check("whatsapp: their message is changed after a yes, and read back", e["ok"]["says"] == "see you at eight Edited" and two(e["ok"]).get("now") == "see you at eight" and e["ok"]["r"][0]["ask"].startswith('Change your message "see you at eigth"'), str(e["ok"]))
    check("...and with any doubt nothing is pressed, never the chat's own Send", all("nothing sent" in two(e[k])["error"] and e[k]["says"] == "see you at eigth" and "SEND PRESSED" not in e[k]["said"] and e[k]["r"][1]["log"] == [] for k in ("no end", "other box", "not taken", "too late", "draft"))
          and "cancelled" in e["no end"]["said"] and "says that already" in e["same"]["r"][0]["error"] and "not their own" in e["not theirs"]["r"][0]["error"], str(e)[:1500])
    r = n["react"]
    check("whatsapp: a reaction to a message that is clear asks nothing, is seen under the message, and is never pressed a second time (that would take it off)", len(r["ok"]) == 1 and r["ok"][0].get("reaction") == "\U0001F44D" and "takes it away" in r["ok"][0].get("undo", "")
          and "may be out" in r["unseen"][0]["error"] and "nothing sent" in r["not offered"][0]["error"] and "already shows" in r["already"][0]["error"] and "one emoji" in r["word"][0]["error"], str(r)[:1500])
    a, b = n["drafts"]
    check("whatsapp: a draft stands in the box, is not sent, and never replaces theirs", a["r"].get("sent") is False and a["box"] == "see you" and "stands in that chat already" in err(b) and b["box"] == "mine" and n["drafts sent"] == [], str(n["drafts"]))
    c = n["calls"]
    check("whatsapp: hanging up asks nothing, ends the call and sees it end; another window's Leave is not touched", "no WhatsApp call" in c["none"]["r"][0]["error"] and c["none"]["pressed"] == [] and len(c["ends"]["r"]) == 1 and c["ends"]["r"][0].get("call") == "ended"
          and c["ends"]["pressed"] == ["End call"] and "may be out" in c["stays"]["r"][0]["error"], str(c)[:900])
    check("whatsapp: the microphone is said to be muted only when its button turned; putting it on asks nothing", c["mute"]["r"] == [{"microphone": "muted"}] and c["already"]["pressed"] == [] and "not seen" in c["deaf"]["r"][0]["error"] and "not found" in c["no button"]["r"][0]["error"]
          and len(c["unmute"]["r"]) == 1 and c["unmute"]["r"][0].get("microphone") == "on" and c["unmute"]["pressed"] == ["Unmute"], str(c)[:1500])
    g = n["leave"]
    check("whatsapp: a group is left after a yes, by the button that says so, and seen to be left", g["ok"]["pressed"][:3] == ["closed", "Exit group", "closed"] and g["ok"]["r"][1]["r"] == {"left": "Boat trip"} and "is not a group" in g["person"]["r"][0]["error"] and "no Exit group" in g["no button"]["r"][0]["error"]
          and g["unknown"]["pressed"] == ["closed", "Cancel"] and "nothing sent" in g["unknown"]["r"][1]["r"]["error"] and "may be out" in g["unseen"]["r"][1]["r"]["error"], str(g)[:1500])
    check("whatsapp: closing a panel presses Leave only for an unsaved poll", n["panel"] == ["left"], str(n["panel"]))
