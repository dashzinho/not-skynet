"""25 Dec 2026: a checker found that WhatsApp could send to the wrong chat, or send or lose what they had begun to write:
after a yes to "Sam" the chat "Sam ⭐" would do, a photo sent along the draft that stood in the box, "tell Sam ..." was the
yes for any Sam and for more than one message, two rules shared an id, two runs sent one timed message twice. Each is tried
on a page kept in memory (all names invented): no window of this PC is looked at."""
import importlib.util, json, os, subprocess, sys, tempfile

import spoken

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
_s = importlib.util.spec_from_file_location("whatsapp_never_twice", os.path.join(HERE, "whatsapp_never_twice.py"))
NT = importlib.util.module_from_spec(_s); _s.loader.exec_module(NT)
LOADED = "spec.loader.exec_module(W)\n"
assert NT.PAGE.count(LOADED) == 1

# a chat list, a search and a message box over the page of the other case. A chat is (name, when, last message[, the name its
# header gives]); selecting its name line opens it, unless it is dead
WORLD = NT.PAGE.replace(LOADED, "spec.loader.exec_module(W); REAL = dict(vars(W))\n") + r"""
import datetime, traceback
sys.path.append(os.path.join(P.ROOT, "tests"))
import spoken
def nowhere(*a, **k): raise AssertionError("a real window was looked up")
for k in ("family", "top_windows", "main_window", "Background", "cancel_file_dialog"): setattr(K, k, nowhere)
os.makedirs(P.CONFIG, exist_ok=True)
K.time = W.time
for k in ("_open_named", "_title", "_type_into_composer", "_preview_open", "_longer"): setattr(W, k, REAL.get(k))
real_take = W.gate.take
STAR, FIRE = "\u2b50", "\U0001F525"
view = {"q": "", "chats": [], "dead": ()}
def line(i, c):
    name, when, last = c[:3]
    sel = lambda f: name in view["dead"] or setattr(page, "title", c[3] if len(c) > 3 else name)
    head = N("DataItem", f"{name} {when}".strip(), top=1000 + 40 * i, pats={"legacy": types.SimpleNamespace(Select=sel, DoDefaultAction=lambda: None)})
    return N("DataItem", f"{name} {when} {last}".strip() if when else name, [head], top=1000 + 40 * i, pats={"legacy": types.SimpleNamespace(Select=lambda f: None, DoDefaultAction=lambda: None)})
def chats(*cs, dead=()): view.update(q="", chats=[(c, line(i, c)) for i, c in enumerate(cs)], dead=dead)
def drawn():
    q, out = W._chat_key(view["q"]), []
    for c, n in view["chats"]:
        if not q or q in W._chat_key(c[0]) or q in W._chat_key(c[0]).replace(" ", ""): out += [n, *n.kids]
    return out
page.kind, page.h = "Contact", 1
Page.nodes = lambda s, **k: drawn() + ([N("Button", f"{s.kind} info {s.title}")] if s.title else []) + [n for n in s.controls.values() if box[0] or not getattr(n, "its", False)] + s.rows()
W._search = lambda s: types.SimpleNamespace(element=El(N("Edit", pats={"value": types.SimpleNamespace(SetValue=lambda v: view.update(q=v))}), 0))
W._composer = lambda s, wait=0: N("Edit", "Type a message")
K.give_focus = K.take_focus = lambda x: True
K.type_text = lambda text, *a, **k: box.__setitem__(0, box[0] + text) or True
W._wake_app = lambda *a: None
if "_kind" in REAL: W._kind = REAL["_kind"]                      # (what kind of chat it is stands in the header here)
W._windows = lambda: dict.fromkeys(range(1 + ("rang" in gone)))
OLD = {"text": "on my way", "at": "08:01", "tick": "Read"}
f, g = (os.path.join(P.STATE, x) for x in ("plan.pdf", "sea.jpg")); open(f, "w").write("x"); open(g, "w").write("x")
gone = []                                                        # what any Send, or a last button, let out
base_fresh = fresh
def fresh(*msgs, title=""):
    base_fresh(*(msgs or (dict(OLD),))); page.title, page.typed, page.preview, page.kind = title, False, False, "Contact"; page.draft = None; gone.clear(); W.gate.take = real_take
    chats(("Sam", "Monday", "x"))
def its_send(tick=0):
    "the chat's own Send, there only while something stands in the box: it lets that out"
    add("Send", lambda: (gone.append(box[0]), leaves(box[0], after=tick))); page.controls["Send"].its = True
def approved(**what): return what
def on(name, code):
    try: out[name] = code()
    except Exception: out[name] = "EXC " + traceback.format_exc()[-700:]
t = lambda d: time.strftime("%Y-%m-%d %H:%M", time.localtime(now[0] + d))
def timed(*ids, chat="Sam", text="on my way"): W._write_json(W.STANDING, [{"id": i, "chat": chat, "text": text, "from": t(-120), "until": t(1200), "approved_by": "yes"} for i in ids])
def rule(chat): W._write_json(W.RULES, [{"id": "r1", "chat": chat, "about": "x", "until": "", "a_day": 5, "approved_by": "yes"}])
K.user_turns_since = lambda t: [1]
num = types.SimpleNamespace
def menus():
    "the attach menu and a message's menu, each with its own last button"
    add("Attach")
    sends = lambda what, *shut: (lambda: (gone.append(what), page.msgs.append({"text": what, "at": CLOCK(), "tick": "Sent"}), drop(*shut)))
    second = lambda what, *shut: page.controls.__setitem__("Send2", N("Button", "Send", do=sends(what, "Send2", *shut)))
    def poll():
        add("Create poll", kind="Text")
        for i, v in enumerate(("When?", "June", "July")): page.controls[f"f{i}"] = N("Edit", "", pats={"value": num(CurrentValue=v)})
        second("When? June July", "Create poll")
    page.menu = {"Document": lambda: (add("plan", kind="Text"), second("plan.pdf")), "Photos & videos": lambda: second("PHOTO"), "Poll": poll,
                 "Contact": lambda: (add("Send contacts", kind="Text"), add("Send selected contacts", sends("Kim Park", "Send contacts", "Send selected contacts"))),
                 "Reply": lambda: (add("Quoted message", raw="on my way"), add("Cancel", lambda: drop("Quoted message", "Cancel"))),
                 "Delete": lambda: add("Delete for everyone", lambda: (gone.append("deleted"), page.msgs.__setitem__(0, {"text": "You deleted this message", "at": "08:01"}))),
                 "Forward": lambda: (add("1 selected", kind="Text"), add("Forward", lambda: (add("Search name or number", kind="Edit", pats={"value": num(SetValue=lambda v: None)}),
                     [page.controls.__setitem__(f"box{i}", N("CheckBox", x)) for i, x in enumerate(page.boxes)], add("You have selected 1 chat", kind="Text"), second("forwarded on my way", "Search name or number"))))}
page.boxes = ["Lee"]
RAW = "on my way 08:01"
ACTS = {"send": approved(do="send", chat="Sam", text="hello"), "send-file": approved(do="send-file", chat="Sam", path=g, caption=""), "send-contact": approved(do="send-contact", chat="Sam", contact="Kim Park"),
        "poll": approved(do="poll", chat="Sam", question="When?", options=["June", "July"], one=False), "reply": approved(do="reply", chat="Sam", message=RAW, text="hello"),
        "forward": approved(do="forward", chat="Sam", message=RAW, to="Lee"), "call": approved(do="call", chat="Sam", kind="voice"), "delete-message": approved(do="delete-message", chat="Sam", message=RAW, everyone=True),
        "add-member": approved(do="add-member", group="Sam", members=["Lee"])}
W._menu = lambda s, side, item: (add("Add member", kind="Text"), add("Remove member Lee"), add("Confirm", lambda: (gone.append("added"), drop("Add member"))))
def act(name, setup=lambda: None, draft=""):
    fresh(); menus(); setup(); box[0] = draft; its_send(); add("Voice call", lambda: gone.append("rang"))
    if name == "add-member": page.kind = "Group"
    if name == "forward": view["chats"].append((("Lee", "Monday", "x"), line(9, ("Lee", "Monday", "x"))))
    if name == "send-standing": timed("m1"); r = go(name, args=["m1"])
    elif name == "send-allowed": rule("Sam"); r = go(name, args=["r1", "hello"])
    else: r = go(name, ACTS[name])
    return {"r": r["r"], "gone": list(gone), "open": page.title, "box": box[0], "log": r["log"]}
ALL = [*ACTS, "send-standing", "send-allowed"]
"""

SENDS = WORLD + r"""
on("fine", lambda: {k: act(k) for k in ALL})
on("only a lookalike", lambda: {k: act(k, lambda: chats(("Sam " + STAR, "Monday", "x"))) for k in ALL})
on("header of another", lambda: {k: act(k, lambda: (chats(("Sam", "Monday", "x"), dead=("Sam",)), setattr(page, "title", "Sam " + STAR))) for k in ALL})
def other(chat, listed): fresh(); chats((listed, "Monday", "x")); its_send(); return [go("send", approved(do="send", chat=chat, text="hello"))["r"], list(gone)]
on("others alike", lambda: [other("Ana", "Ana (You)"), other("\U0001F338", FIRE), other("Sam " + STAR, "Sam " + FIRE), other("Sam " + STAR, "Sam")])
def asked(*cs, name="Sam"): fresh(); chats(*cs); return go("send", args=[name, "hello"])["r"]
on("two Sams", lambda: asked(("Sam", "Monday", "see you there"), ("Sam", "14:05", "ok")))
on("a lookalike beside it", lambda: asked(("Sam", "Monday", "x"), ("Sam " + STAR, "Friday", "y")))
on("two lookalikes", lambda: asked(("Sam " + FIRE, "Monday", "x"), ("Sam " + STAR, "Friday", "y")))
on("one sun", lambda: other("Robin \u2600\ufe0f", "Robin \u2600"))

DRAFT = "half a thought about tea"
on("draft", lambda: {k: act(k, draft=DRAFT) for k in ("send", "send-file", "send-contact", "poll", "reply", "forward", "send-standing", "send-allowed")})
def status():
    fresh(title="Sam"); box[0] = DRAFT; its_send(); val = num(CurrentValue="back on Monday", SetValue=lambda v: None)
    add("Status"); add("Chats"); add("Text status", lambda: add("Type a status", kind="Edit", pats={"value": val}))
    return [go("post-status", approved(do="post-status", text="back on Monday"))["r"], list(gone), box[0]]
on("draft, status", status)
def note():
    fresh(); chats(("Rob (You)", "Monday", "x")); box[0] = DRAFT; its_send(); W._write_json(W.SELF, {"allowed": True})
    return [go("note-to-self", args=["the parcel is here"])["r"], list(gone), box[0]]
on("draft, note", note)
def in_use(wins, front=0, buttons=()):
    "a note to their own chat while WhatsApp is theirs; and the reason given"
    keep = W._windows, W._front, W._call_now
    W._windows, W._front, W._call_now = lambda: wins, lambda: front, lambda: [N("Button", b) for b in buttons] or None
    try:
        fresh(); chats(("Rob (You)", "Monday", "x")); its_send(); W._write_json(W.SELF, {"allowed": True})
        return [go("note-to-self", args=["the parcel is here"])["r"], list(gone), W._in_use()]
    finally: W._windows, W._front, W._call_now = keep
on("in use", lambda: [in_use({7: "Video call"}), in_use({7: "WhatsApp"}, buttons=["End call"]), in_use({7: "WhatsApp"}, front=7), in_use({7: "WhatsApp"}, front=8), in_use({})])
def carried():
    "the draft is seen in the preview's caption box only"
    fresh(); add("Attach"); cap = num(CurrentValue=DRAFT)
    page.menu = {"Document": None, "Photos & videos": lambda: (add("Type a message", kind="Edit", pats={"value": cap}), add("Send", lambda: (gone.append(cap.CurrentValue), leaves(cap.CurrentValue))))}
    return [go("send-file", ACTS["send-file"])["r"], list(gone)]
on("draft as a caption", carried)
def focus(times, draft=DRAFT):
    n = [0]
    def take(x): n[0] += 1; return n[0] > times
    K.take_focus = take
    try: return act("send", draft=draft)
    finally: K.take_focus = lambda x: True
on("draft, no focus", lambda: [focus(1), focus(9)])
on("empty, no focus", lambda: focus(1, ""))
def quote():
    K.take_focus = lambda x: False
    try: r = act("reply"); return [r, "Quoted message" in page.controls]
    finally: K.take_focus = lambda x: True
on("quote", quote)
def waiting():
    "a photo they had chosen themselves stands in its preview, and does not close"
    return act("send-file", lambda: page.controls.__setitem__("Send3", N("Button", "Send", do=lambda: gone.append("THEIR PHOTO"))))
on("their photo", waiting)
def clicked(name):
    "they click on another chat while the menu opens, or while the call button is looked for"
    fresh(); chats(("Sam", "Monday", "x"), ("Kim", "Monday", "y")); menus()
    keep = K.expand; K.expand = lambda n, collapse=False: setattr(page, "title", "Kim") or True
    try: return [go(name, ACTS[name])["r"], list(gone)]
    finally: K.expand = keep
on("clicked", lambda: {k: clicked(k) for k in ("send-file", "poll", "send-contact")})
def rang():
    fresh(); chats(("Sam", "Monday", "x")); pat = K.pattern; add("Voice call", lambda: gone.append("rang to " + page.title))
    def seen(el, name):
        if el.n.name == "Voice call": page.title = "Kim"
        return pat(el, name)
    K.pattern = seen
    try: return [go("call", ACTS["call"])["r"], list(gone)]
    finally: K.pattern = pat
on("clicked, call", rang)

def forward(to, *boxes, known=()):
    ticked = []; keep = K.toggle_on; K.toggle_on = lambda n, on=True: ticked.append(n.name) or True
    fresh(); chats(("Sam", "Monday", "x"), ("Kim", "Monday", "x"), *[(c, "Monday", "x") for c in known]); menus(); page.boxes = boxes
    try: return [go("forward", {**ACTS["forward"], "to": to})["r"], list(gone), ticked]
    finally: K.toggle_on, page.boxes = keep, ["Lee"]
on("forward", lambda: [forward("Kim", "Kim " + STAR), forward("Kim " + STAR, "Kim"), forward("Kim", "Kim", "Kim"), forward("Kim", "Kim Park", known=["Kim Park"]), forward("Kim", "Kim", "Kim " + STAR)])
HEY = "Kim Hey there! I am using WhatsApp."
def own():
    "a box whose own name line says it is Kim Park"
    keep = N("CheckBox", "Kim Park at the sea", [N("DataItem", "Kim Park")]); real = W._uniq
    W._uniq = lambda s: [keep if n.name == keep.name else n for n in real(s)]
    try: return [forward("Kim", keep.name), forward("Kim Park", keep.name, known=["Kim Park"])]
    finally: W._uniq = real
on("about line", lambda: [forward("Kim", HEY), forward("Kim", HEY, "Kim Park"), forward("Kim", HEY, known=["Kim " + STAR]), *own()])

# in the lists of contacts the name has to be the very name too
class Tick: CurrentToggleState = 0
def tick(name, *shown):
    fresh(); clicks = []; W._tick_contact = REAL["_tick_contact"]; keep = K.click_in_front
    for x in shown:
        p = Tick(); add("Select contact " + x, kind="CheckBox", pats={"toggle": p}); page.controls["Select contact " + x].p = p
    K.click_in_front = lambda s, n: clicks.append(n.name) or setattr(n.p, "CurrentToggleState", 1) or True
    try: W._tick_contact(page, name)
    except K.AppError as e: return [str(e), clicks]
    finally: W._tick_contact = lambda s, name: name; K.click_in_front = keep
    return ["ticked", clicks]
on("contact", lambda: [tick("Kim", "Kim " + STAR), tick("Kim", "Kim", "Kim " + STAR)])
def member(name, shown):
    fresh(); picked = []; val = num(SetValue=lambda v: None)
    add("Search name", kind="Edit", pats={"value": val}); add(shown, lambda: None, kind="DataItem", pats={"value": val, "legacy": num(Select=lambda f: (picked.append(shown), add(f"Remove {shown} from add list")))})
    chats()
    try: REAL["_pick_members"](page, [name])
    except K.AppError as e: return [str(e), picked]
    return ["added", picked]
on("member", lambda: [member("Kim", "Kim " + STAR), member("Kim", "Kim")])

def rules():
    fresh(); chats(("Sam Costa", "Monday", "x"), ("Sam Kim", "Monday", "y")); ids = []; W._write_json(W.RULES, [])
    W.gate.approved_by = "yes"
    for c in ("Sam Costa", "Sam Kim"): ids.append(go("allow", approved(do="rule", chat=c, about="the parcel", until="", a_day=5))["r"]["rule"])
    its_send(); r = go("send-allowed", args=[ids[1], "hello"]); return [ids, r["r"], page.title]
on("rules", rules)
def twice():
    "a second run starts while the first one wakes WhatsApp"
    fresh(); timed("m1"); its_send(); runs, first = [], [1]
    def wake(*a):
        if first: first.pop(); runs.append(go("send-standing", args=["m1"])["r"]); its_send()
    W._wake_app = wake
    try: runs.append(go("send-standing", args=["m1"])["r"])
    finally: W._wake_app = lambda *a: None
    return [runs, list(gone)]
on("timed twice", twice)
on("day", lambda: (fresh(), go("schedule-send", args=["Sam", "hi", "--at", "2099-1-6  9:00"])["r"])[1])
made_up = lambda k: " ".join(["+351", "900", "000", f"{k:03}"])      # (nobody's number, and not written out: the self-test looks for real ones)
def number(result, opens):
    "the pad closes; the chat that is open then is `opens`"
    fresh(title="Kim"); chats(("Kim", "Monday", "x")); add("Chats"); shown = [""]
    def key(c):
        shown[0] += c; page.controls["shown"] = N("Text", shown[0])
        page.controls["res"] = N("DataItem", result, pats={"value": 1, "legacy": num(Select=lambda f: (drop("Backspace", "res", "shown"), setattr(page, "title", opens)))})
    add("New chat", lambda: add("Phone number", lambda: (add("Backspace"), [add(c, lambda c=c: key(c)) for c in ("+", *map(str, range(10)))])))
    its_send(); return [go("send", approved(do="send", chat=made_up(1).replace(" ", ""), text="hello"))["r"], list(gone)]
on("number", lambda: [number(made_up(1), "Kim"), number("Lee", "Lee"), number(made_up(1), made_up(1)), number(made_up(2), made_up(2))])
def unarchive(name, *cs):
    fresh(); chats(); add("Chats"); add("Archived"); opened = []; W._shortcut = lambda s, k, toast=None: opened.append(page.title) or "Chat unarchived"
    for i, c in enumerate(cs): page.controls[f"a{i}"] = N("DataItem", f"{c} Monday", pats={"legacy": num(Select=lambda f, c=c: setattr(page, "title", c))})
    return [go("unarchive", args=[name])["r"], opened]
on("unarchive", lambda: [unarchive("\U0001F338", "\U0001F338", FIRE), unarchive("Sam", "Sam", "Sam"), unarchive("Sam", "Sam " + STAR), unarchive("Sam", "Sam", "Kim")])

def act_on(left, chat="Sam"):
    r = []
    for name in ("send", "send-standing"):
        fresh(); chats(("Sam", "Monday", "x"), ("Kim", "Monday", "y")); box[0] = left; its_send()
        if name == "send-standing": timed("m1", chat=chat); r.append([go(name, args=["m1"])["r"], list(gone), box[0]])
        else: r.append([go(name, approved(do="send", chat=chat, text="see you"))["r"], list(gone), box[0]])
        left = left if gone == [] else ""
    return r
NOTE = os.path.join(P.STATE, "whatsapp-left.json")
def broken(kind):
    "typing broke off: they clicked on another chat after some of it, or the box could not be cleared, or the time ran out"
    fresh(); chats(("Sam", "Monday", "x"), ("Kim", "Monday", "y")); its_send(); keep = K.type_text, W._clear_composer
    def half(text, *a, **k):
        box[0] += text[:7]
        if kind == "clicked": page.title = "Kim"
        if kind == "ended": raise SystemExit(1)
        return False
    K.type_text = half
    if kind != "clicked": W._clear_composer = lambda s: not box[0]
    try: go("send", approved(do="send", chat="Sam", text="hello there"))
    except SystemExit: pass
    finally: K.type_text, W._clear_composer = keep
    return box[0]
def leftover(kind, words=None, chat="Sam"):
    left = broken(kind); left = words or left; return [left, act_on(left, chat), os.path.exists(NOTE)]
on("left by itself", lambda: [leftover(k) for k in ("clicked", "not cleared", "ended")])
on("left, then theirs", lambda: [leftover("clicked", "hello, a thought of mine"), leftover("clicked", chat="Kim")])
def at_first(shows, sec, cmd="send"):
    "for some seconds after the chat was opened its box reads as something else"
    fresh(); menus(); shows and its_send(); t0 = [None]; keep = W.composer_text, W._open_named, W._clear_composer; wiped = []
    def opened(s, n): x = keep[1](s, n); t0[0] = t0[0] or now[0]; return x
    if shows == "": box[0] = DRAFT
    W._open_named, W.composer_text = opened, lambda s: shows if t0[0] and now[0] < t0[0] + sec else box[0]
    W._clear_composer = lambda s: (wiped.append(box[0]) if box[0] == DRAFT else None, box.__setitem__(0, "")) and True
    try: return [go(cmd, ACTS[cmd])["r"], list(gone), wiped]
    finally: W.composer_text, W._open_named, W._clear_composer = keep
on("reads empty", lambda: [at_first("", 0.3, "poll"), at_first("", 0.8), at_first("", 1.0)])
on("box of before", lambda: [at_first("a draft for Kim", 0.8, c) for c in ("send", "send-file", "poll")])
def closable():
    fresh(); its_send(); add("Send", lambda: gone.append("THEIR PHOTO")); shut = []; keep = W._close_panel
    W._close_panel = lambda s: (shut.append(1), drop("Send"))
    try: return [go("send", ACTS["send"])["r"], list(gone), shut]
    finally: W._close_panel = keep
on("their photo closes", closable)
def reply_switched():
    fresh(); chats(("Sam", "Monday", "x"), ("Kim", "Monday", "y")); menus(); its_send(); keep = W._send_button
    def found(s):
        if box[0] == "hello": page.title, box[0] = "Kim", "a draft for Kim"
        return keep(s)
    W._send_button = found
    try: return [go("reply", ACTS["reply"])["r"], list(gone), box[0]]
    finally: W._send_button = keep
on("reply, clicked", reply_switched)
on("other letters", lambda: [other("Jose", "Jos\u00e9"), other("Jos\u00e9", "Jose\u0301"), other("\u304b\u304d", "\u304b\u304e"),
    other("Sam \U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F", "Sam \U0001F3F4\U000E0067\U000E0062\U000E0073\U000E0063\U000E0074\U000E007F")])
def slow():
    "the lookalike's row is drawn first, the right one two seconds later"
    fresh(); chats(("Sam " + STAR, "Monday", "y")); its_send(); t0 = now[0]; row = line(1, ("Sam", "Monday", "x")); keep = Page.nodes
    Page.nodes = lambda s, **k: ([row, *row.kids] if now[0] > t0 + 2 else []) + keep(s)
    try: return [go("send", ACTS["send"])["r"], list(gone), page.title]
    finally: Page.nodes = keep
on("drawn late", slow)
def twin(phone):
    "the number's result has the name of the chat that is open already; the chat's info shows a number"
    keep = W._info_open; W._info_open = lambda s, title: [N("Text", phone)]
    real = fresh; globals()["fresh"] = lambda *a, title="": real(*a, title="Lee")
    try: return number("Lee", "Lee")
    finally: W._info_open = keep; globals()["fresh"] = real
on("number, open already", lambda: [twin(made_up(1)), twin(made_up(2))])
def sections():
    fresh(); chats(("Sam", "Monday", "see you there"), ("Sam", "", "")); keep = Page.nodes; (_, a), (_, b) = view["chats"]
    b.kids.clear(); b.kids.append(N("DataItem", "Sam", top=1040))
    Page.nodes = lambda s, **k: [N("DataItem", "Chats"), a, *a.kids, N("DataItem", "Contacts"), b, *b.kids]
    try: return go("send", args=["Sam", "hello"])["r"]
    finally: Page.nodes = keep
on("sections", sections)
def listed(): fresh(); timed("m1"); x = W._standing(); x[0]["sending"] = "2026-12-25 10:00:00"; W._write_json(W.STANDING, x); return go("scheduled")["r"]
on("began", listed)
def looked_up(cmd, *args, shown=()):
    "the name as WhatsApp has it is found before the question"
    fresh(); chats(("Sam", "Monday", "x")); add("Chats"); val = num(SetValue=lambda v: None)
    if cmd == "add-member": page.kind = "Group"
    add("New chat", lambda: (add("Search name", kind="Edit", pats={"value": val}), [page.controls.__setitem__(f"c{i}", N("DataItem", x, top=2000 + 40 * i, pats={"value": val})) for i, x in enumerate(shown)]))
    r = go(cmd, args=list(args))["r"]; return r.get("ask") or r.get("error")
KIM = "Kim " + STAR
on("asked by its name", lambda: [looked_up("send-contact", "Sam", "Kim", shown=[KIM]), looked_up("new-group", "Trip", "Kim", shown=[KIM]), looked_up("add-member", "Sam", "Kim", shown=[KIM]),
    looked_up("send-contact", "Sam", "Kim", shown=[KIM, "Kim " + FIRE])])
def behind():
    "they write on behind what this tool had typed, and the box cannot be cleared"
    fresh(); its_send(); keep = K.type_text, W._clear_composer
    K.type_text = lambda text, *a, **k: box.__setitem__(0, "hel and a long thought of mine") or False
    W._clear_composer = lambda s: not box[0]
    try: go("send", ACTS["send"])
    finally: K.type_text, W._clear_composer = keep
    noted = open(NOTE, encoding="utf-8").read() if os.path.exists(NOTE) else ""
    return [noted, act_on(box[0])]
on("theirs behind ours", behind)
def lines():
    fresh(); W._note_left("Sam", "one\ntwo"); return act_on("one\n\ntwo\n")
on("other line breaks", lines)
def looked(cmd):
    "they click on another chat just as the last button is looked for; what is open there is not closed"
    fresh(); chats(("Sam", "Monday", "x"), ("Kim", "Monday", "y"), ("Lee", "Monday", "x")); menus(); its_send(); keep = W._press_send, W._send_button, W._close_panel, W._no_draft; arm, shut = [0], []
    def away(): page.title, arm[0] = "Kim", 2
    def press(*a, **k): arm[0] = 1; return keep[0](*a, **k)
    def found(s):
        b = keep[1](s)
        if arm[0] == 1: away()
        return b
    def draft(s, undo=None, wait=0.0):
        keep[3](s, undo=undo, wait=wait)
        if cmd == "send-contact" and undo: away()                # (the card's last button is not a Send)
    W._press_send, W._send_button, W._close_panel, W._no_draft = press, found, lambda s: shut.append(1), draft
    try: return [go(cmd, ACTS[cmd])["r"], list(gone), arm[0], shut]
    finally: W._press_send, W._send_button, W._close_panel, W._no_draft = keep
on("clicked at the last", lambda: {c: looked(c) for c in ("send-file", "poll", "send-contact", "forward")})
def card_preview():
    "the card is shown once more with a Send of its own, and they click on another chat then"
    fresh(); chats(("Sam", "Monday", "x"), ("Kim", "Monday", "y")); menus(); keep = W._send_button; base = page.menu["Contact"]
    page.menu["Contact"] = lambda: (base(), add("Send selected contacts", lambda: (drop("Send contacts"), add("Send", lambda: gone.append("Kim Park")))))
    def found(s):
        b = keep(s)
        if b is not None: page.title = "Kim"
        return b
    W._send_button = found
    try: return [go("send-contact", ACTS["send-contact"])["r"], list(gone)]
    finally: W._send_button = keep
on("clicked, card shown", card_preview)
def old_send(sec):
    "the Send of the chat before is still drawn for a moment"
    fresh(); menus(); its_send(); t0 = [None]; keep = W._open_named, W._send_button
    def opened(s, n): x = keep[0](s, n); t0[0] = t0[0] or now[0]; return x
    W._open_named, W._send_button = opened, lambda s: N("Button", "Send") if t0[0] and now[0] <= t0[0] + sec else keep[1](s)
    try: return [go("send", ACTS["send"])["r"], list(gone)]
    finally: W._open_named, W._send_button = keep
on("old Send", lambda: old_send(0.8))
def late():
    "the chat with the longer name comes into the list two seconds later"
    t0 = [None]; keep = Page.nodes; row = line(20, ("Kim Park", "Monday", "x")); real = REAL["_longer"]
    def longer(s, name): t0[0] = now[0]; return real(s, name)
    W._longer = longer; Page.nodes = lambda s, **k: keep(s) + ([row, *row.kids] if t0[0] and now[0] > t0[0] + 2 else [])
    try: return forward("Kim", "Kim Park Hey there")
    finally: W._longer, Page.nodes = real, keep
on("list late", late)
def list_behind():
    "the chat list is still in the page behind the contacts, and its row reads like a contact"
    keep = globals()["line"]
    def valued(i, c): n = keep(i, c); n.kids[0].pats["value"] = num(SetValue=lambda v: None); return n
    globals()["line"] = valued; real = globals()["chats"]; globals()["chats"] = lambda *cs, **k: real(*cs, ("Kim", "", ""), **k)
    try: return looked_up("send-contact", "Sam", "Kim", shown=["Kim"])
    finally: globals()["line"], globals()["chats"] = keep, real
on("list behind", list_behind)
print(json.dumps(out))
"""

# "tell Sam ..." as the yes
ORDERS = WORLD + r"""
def told(*turns):
    os.makedirs(P.RAW, exist_ok=True)
    with open(os.path.join(P.RAW, datetime.date.today().isoformat() + ".jsonl"), "w", encoding="utf-8") as fh:
        for ago, words in turns: fh.write(json.dumps(spoken.line({"t": time.time() - ago, "kind": "turn", "role": "user", "text": words})) + "\n")
K.user_turns_since = REAL["K"].consent.user_turns_since
MSG = "the parcel arrived"
def order(turns, cs, name, text=MSG, kind="Contact", cmd=None):
    told(*([(2, turns)] if isinstance(turns, str) else turns)); fresh(); chats(*[(c, "Monday", "x") for c in cs]); page.kind = kind
    r = go("send", args=[name, text])["r"] if not cmd else go(cmd[0], args=cmd[1:])["r"]
    if "prepared" not in r: return r
    try: took = W.gate.take(r["prepared"])["chat"]
    except K.AppError as e: took = str(e)
    return {"ordered": r.get("ordered", False), "ask": r.get("ask", ""), "took": took}
for name, args in {
    "plain": ("Tell Sam the parcel arrived", ["Sam", "Kim"], "Sam"), "surname unsaid": ("Can you send a message to Sam saying the parcel arrived?", ["Sam Costa", "Kim"], "Sam Costa"),
    "surname said": ("Tell Sam Costa the parcel arrived", ["Sam Costa"], "Sam Costa"), "surname of another": ("Tell Sam Kim the parcel arrived", ["Sam Costa", "Lee"], "Sam Costa"),
    "two fit": ("Tell Sam the parcel arrived", ["Sam Costa", "Sam Kim"], "Sam Costa"), "a filler word": ("Tell Sam the parcel arrived", ["The Smiths", "Sam"], "The Smiths"),
    "a group by its name": ("Tell Sam the parcel arrived", ["Sam surprise party"], "Sam surprise party"), "a group": ("Tell Family the parcel arrived", ["Family"], "Family", MSG, "Group"),
    "two orders": ([(100, "Tell Sam the parcel arrived"), (3, "And tell Kim dinner is at eight")], ["Kim", "Sam"], "Kim"),
    "words changed": ("Tell Sam the parcel arrived", ["Sam"], "Sam", "the parcel arrived, come and get it"), "a no": ("Don't tell Sam the parcel arrived", ["Sam"], "Sam"),
    "that": ("Please tell Sam that the parcel arrived", ["Sam"], "Sam"), "their question": ("Text Sam where are you?", ["Sam"], "Sam", "Where are you?"),
    "him": ("Tell him Sam says the parcel arrived", ["Sam", "Kim"], "Sam"), "star unsaid": ("Tell Sam the parcel arrived", ["Sam " + STAR], "Sam " + STAR), "you unsaid": ("Tell Sam the parcel arrived", ["Sam (You)"], "Sam (You)"),
    "to say": ("Tell Sam to say hello to Kim", ["Sam", "Kim"], "Sam", "hello to Kim"), "accent": ("Tell Jose the parcel arrived", ["Jos\u00e9"], "Jos\u00e9"), "accent said": ("Tell Jos\u00e9 the parcel arrived", ["Jos\u00e9"], "Jos\u00e9"),
    "words in between": ("Tell Sam her message is late", ["Sam"], "Sam", "late"), "words after": ("Tell Sam the parcel arrived and lock the door", ["Sam"], "Sam"), "a question made of it": ("Tell Sam the parcel arrived", ["Sam"], "Sam", "The parcel arrived?"),
}.items(): on(name, lambda args=args: order(*args))
def reply(): return order("Reply to Sam the parcel arrived", ["Sam"], "Sam", cmd=("reply", "Sam", "--to", "on my way", "--text", *MSG.split()))
on("reply", reply)
def two(tick):
    "the order, its message sent, and the same prepared again"
    told((2, "Tell Sam the parcel arrived")); fresh(); res = []
    for i in range(2):
        box[0] = ""; its_send(tick)
        p = go("send", args=["Sam", MSG])["r"]; res.append([p.get("ordered", False), go("send", args=["--confirm", p["prepared"]])["r"]])
    return [res, list(gone)]
on("used", lambda: [two(0), two(None)])
def yes_once():
    "a yes to the question, and the very same message prepared again"
    told(); fresh(); a = go("send", args=["Sam", MSG])["r"]; spoken.answer(P.STATE, P.RAW)
    return [bool(a.get("ask")), W.gate.take(a["prepared"], do="send")["text"], bool(go("send", args=["Sam", MSG])["r"].get("ask"))]
on("yes once", yes_once)
# what else they order in words: a call, a file, a forward, a message for later
PLAN = os.path.join(P.STATE, "garden plan.pdf"); open(PLAN, "w").write("x")
def also(words, cmd, *args, cs=("Sam", "Kim"), kind="Contact", signed=True, then=()):
    told((2, words), *then)
    if not signed:
        f = os.path.join(P.RAW, datetime.date.today().isoformat() + ".jsonl"); line = json.loads(open(f, encoding="utf-8").readline()); line.pop("sig")
        open(f, "w", encoding="utf-8").write(json.dumps(line) + "\n")
    fresh({"text": "the boat leaves at nine", "at": "08:01", "tick": "Read"}); chats(*[(c, "Monday", "x") for c in cs]); page.kind = kind
    r = go(cmd, args=[str(x) for x in args])["r"]
    return ["ordered" if r.get("ordered") else "asked" if r.get("ask") else r, W.gate._ordered(json.load(open(W.gate.file, encoding="utf-8"))["what"])[0]]
def later(words, at, said=(2026, 3, 4, 10, 30)):        # (a Wednesday)
    t = datetime.datetime(*said).timestamp()
    return W._Gate._is_timed(words, t, {"chat": "Sam", "text": MSG, "at": at})
in5 = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - 2 + 300)); in9h = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + 32400))
YES = {
    "later": ("In five minutes, tell Sam that the parcel arrived", "schedule-send", "Sam", *MSG.split(), "--at", in5),
    "call": ("Call Sam", "call", "Sam"), "call politely": ("Hey, can you please give Sam a call now?", "call", "Sam"), "video": ("Video call Sam", "call", "Sam", "--video"),
    "file": ("Send Sam the file garden plan", "send-file", "Sam", PLAN), "file to": ("Please send the garden plan PDF to Sam", "send-file", "Sam", PLAN), "file, caption": ("Send Sam the garden plan saying here it is", "send-file", "Sam", PLAN, "--caption", "here it is"),
    "forward": ("Forward the message about the boat from Kim to Sam", "forward", "Kim", "--message", "the boat", "--to", "Sam"),
}
NO = {
    "another person": ("Call Kim", "call", "Sam"), "voice for video": ("Call Sam", "call", "Sam", "--video"), "video for voice": ("Video call Sam", "call", "Sam"), "not to call": ("Don't call Sam", "call", "Sam"), "whether to call": ("Should I call Sam?", "call", "Sam"),
    "more in it": ("Call Sam a taxi", "call", "Sam"), "another file": ("Send Sam the file holiday plan", "send-file", "Sam", PLAN), "a file not named": ("Send Sam the file", "send-file", "Sam", PLAN), "a caption of its own": ("Send Sam the garden plan", "send-file", "Sam", PLAN, "--caption", "here it is"),
    "the last one": ("Forward the last message from Kim to Sam", "forward", "Kim", "--message", "last", "--to", "Sam"), "to somebody else": ("Forward the message about the boat from Kim to Lee", "forward", "Kim", "--message", "the boat", "--to", "Sam"),
    "another time": ("In ten minutes, tell Sam that the parcel arrived", "schedule-send", "Sam", *MSG.split(), "--at", in9h), "no time": ("Tell Sam that the parcel arrived", "schedule-send", "Sam", *MSG.split(), "--at", in9h),
}
on("ordered so", lambda: {k: also(*v) for k, v in YES.items()})
on("not ordered so", lambda: {**{k: also(*v) for k, v in NO.items()}, "a group": also("Call Sam", "call", "Sam", kind="Group"), "two that fit": also("Call Sam", "call", "Sam", cs=("Sam", "Sam Kim")),
    "taken back": also("Call Sam", "call", "Sam", then=((1, "No, wait"),)), "unsigned": also("Call Sam", "call", "Sam", signed=False)})
on("times", lambda: [
    [later(*x) for x in (("Tell Sam tomorrow at ten that the parcel arrived", "2026-03-05 10:00"), ("Tomorrow at 10:30 tell Sam the parcel arrived", "2026-03-05 10:30"), ("At 8 pm tell Sam the parcel arrived", "2026-03-04 20:00"),
        ("Schedule a message to Sam for tonight at nine saying the parcel arrived", "2026-03-04 21:00"), ("At eight tell Sam the parcel arrived", "2026-03-04 20:00"), ("On Friday at 15:00 tell Sam the parcel arrived", "2026-03-06 15:00"), ("At three in the afternoon tell Sam the parcel arrived", "2026-03-04 15:00"))],
    [later(*x) for x in (("Tell Sam tomorrow at ten that the parcel arrived", "2026-03-06 10:00"), ("Tell Sam tomorrow at three that the parcel arrived", "2026-03-05 03:00"), ("At eight tell Sam the parcel arrived", "2026-03-05 08:00"),
        ("Tell Sam at ten the parcel arrived", "2026-03-05 10:00"), ("Tell Sam the parcel arrived tomorrow at ten", "2026-03-05 10:00"), ("Tomorrow tell Sam the parcel arrived", "2026-03-05 10:00"), ("Don't tell Sam tomorrow at ten that the parcel arrived", "2026-03-05 10:00"), ("Tomorrow at ten tell Kim the parcel arrived", "2026-03-05 10:00"))]])
print(json.dumps(out))
"""

SCHEDULE = r"""const fs = require('fs'), path = require('path'), D = process.argv[1], PY = process.argv[2], said = [];
const J = { P: { data: (f) => path.join(D, f), PY, ROOT: D, BRAIN: D, CONFIG: D, STATE: D, person: () => ({ his: 'their' }) }, on: () => {}, log: () => {},
  L: { busyNow: () => '', isQuiet: () => false }, s: { thinking: false, earState: 'standby' }, say: (t) => { said.push(t); return true; }, isSpeaking: () => false, sessionUp: () => false, sessionReady: () => false,
  sendRequest: () => {}, healer: { incident: () => 0 } };
const S = require('./app/core/engine/run/schedule.js'); S(J);
const now = new Date(), at = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
fs.writeFileSync(path.join(D, 'fails.py'), 'import json, sys\nprint(json.dumps({"ok": False, "error": sys.argv[1]}))\nsys.exit(1)\n');
const why = { 'may be out': 'the last button was pressed for the message, and it may be out: no tick yet', 'nothing sent': 'WhatsApp is not signed in: nothing sent', 'other words': 'a word that may be out of place: nothing sent' };
fs.writeFileSync(path.join(D, 'schedule.json'), JSON.stringify(Object.keys(why).map((name) => ({ name, at, on: S.localDay(now), run: ['{PRODUCT}/fails.py', why[name]] }))));
J.schedule.tick();
const end = Date.now() + 20000, look = setInterval(() => {
  const all = [...said, ...J.schedule.pending()], out = {};
  for (const n of Object.keys(why)) out[n] = all.filter((l) => l.includes(`"${n}"`)).join(' | ');
  if (Object.values(out).every(Boolean) || Date.now() > end) { clearInterval(look); console.log(JSON.stringify(out)); process.exit(0); }
}, 200);"""


@spoken.with_key()
def run(check):
    err = lambda r: r.get("error", "") if isinstance(r, dict) else ""
    with tempfile.TemporaryDirectory() as home:
        o = NT.drive(home, SENDS)
    with tempfile.TemporaryDirectory() as home:
        d = NT.drive(home, ORDERS)

    def ok(what, name, test, o=o):                                # (a page that broke is a failure of that check alone)
        try:
            good = bool(test(o[name]))
        except Exception:
            good = False
        check(what, good, str(o.get(name))[:1500])
    each = lambda test: lambda v: all(test(x) for x in v.values())
    ok("whatsapp safe: with nothing in the way, every command does what they said yes to", "fine", each(lambda x: not err(x["r"]) and len(x["gone"]) == 1 and x["open"] in ("Sam", "Lee")))
    # a. exactly the chat they said yes to
    ok("whatsapp safe: after a yes to Sam, a chat called Sam with a star is not opened, by any command", "only a lookalike",
       each(lambda x: "no single chat called 'Sam'" in err(x["r"]) and not x["gone"] and not x["log"] and x["open"] == ""))
    ok("...nor taken for it when it is the one left open", "header of another", each(lambda x: err(x["r"]) and not x["gone"] and not x["log"]))
    ok("...nor their own chat for a contact of that name, nor one emoji for another", "others alike", lambda v: all("no single chat" in err(r) and g == [] for r, g in v))
    ok("...while a sign nobody can see makes no other name", "one sun", lambda v: not err(v[0]) and v[1] == ["hello"])
    ok("whatsapp safe: two chats of one name are asked about, both listed", "two Sams", lambda v: "2 chats have that name" in err(v) and "Sam (Monday: see you there); Sam (14:05: ok)" in v["hint"])
    ok("...a lookalike is named in the question", "a lookalike beside it", lambda v: v["ask"] == 'Send "hello" to Sam (not Sam \u2b50)?' and v["chat"] == "Sam")
    ok("...and of two lookalikes none is picked", "two lookalikes", lambda v: "no single chat" in err(v) and "Sam \u2b50" in v["hint"] and "Sam \U0001F525" in v["hint"])
    # b. their own unsent words
    ok("whatsapp safe: with a draft of theirs in the box nothing goes out, and it is left as it is", "draft",
       each(lambda x: "unsent draft" in err(x["r"]) and "(24 characters)" in err(x["r"]) and "half a thought" not in json.dumps(x["r"]) and not x["gone"] and not x["log"] and x["box"] == "half a thought about tea"))
    for name in ("draft, status", "draft, note"):
        ok(f"...{name}", name, lambda v: "unsent draft" in err(v[0]) and v[1] == [] and v[2] == "half a thought about tea")
    ok("whatsapp safe: during a call, or while they are in WhatsApp, no note to their own chat is typed; with it out of the way it goes", "in use",
       lambda v: [x[2] for x in v] == ["a call is on", "a call is on", "they are in it", "", ""] and all("in use" in err(x[0]) and x[1] == [] for x in v[:3]) and all(x[1] == ["the parcel is here"] for x in v[3:]))
    ok("...nor does it go along as the caption nobody approved", "draft as a caption", lambda v: "caption box" in err(v[0]) and v[1] == [])
    ok("...and it is not cleared when the box misses the focus", "draft, no focus", lambda v: all(err(x["r"]) and not x["gone"] and x["box"] == "half a thought about tea" for x in v))
    ok("...an empty box that misses the focus once is tried again", "empty, no focus", lambda v: v["gone"] == ["hello"])
    ok("whatsapp safe: a reply that could not be typed takes its quote away", "quote", lambda v: "nothing sent" in err(v[0]["r"]) and v[1] is False)
    ok("whatsapp safe: a photo left in its preview does not go out as the approved one", "their photo", lambda v: "a file is waiting" in err(v["r"]) and v["gone"] == [])
    ok("whatsapp safe: when they click on another chat, no file, poll or card goes there", "clicked", each(lambda v: "another chat" in err(v[0]) and v[1] == []))
    ok("...nor does it ring", "clicked, call", lambda v: "another chat" in err(v[0]) and v[1] == [])
    # c. an order as the yes
    yes = lambda chat: lambda v: v["ordered"] is True and v["took"] == chat
    asks = lambda v: v["ordered"] is False and v["ask"] and "not answered" in v["took"]
    ok("whatsapp safe: \"tell Sam ...\" is the yes for Sam", "plain", yes("Sam"), d)
    ok("...said with the whole name", "surname said", yes("Sam Costa"), d)
    ok("...or with \"that\" before the message", "that", yes("Sam"), d)
    ok("...or a name with its accent", "accent said", yes("Jos\u00e9"), d)
    ok("...or a name whose emoji they did not say, when no other chat fits it", "star unsaid", yes("Sam \u2b50"), d)
    ok("...or a question to pass on", "their question", yes("Sam"), d)
    for what, name in (("a surname left unsaid", "surname unsaid"), ("a (You) left unsaid", "you unsaid"), ("him, Sam says", "him"), ("words between name and message", "words in between"),
                       ("words after the message", "words after"), ("what Sam is to say to Kim", "to say"), ("Jose for Jos\u00e9", "accent"), ("a question mark they did not say", "a question made of it"), ("another surname", "surname of another"), ("two that fit", "two fit"), ("a word that is no name", "a filler word"), ("a chat with more to its name", "a group by its name"), ("a group", "a group"),
                       ("the words of one order with the name of another", "two orders"), ("other words than theirs", "words changed"), ("a don't", "a no"), ("a reply", "reply")):
        ok(f"...{what}: they are asked", name, asks, d)
    ok("whatsapp safe: an order sends one message, also when that one may only be out", "used", lambda v: all(r[0][0] is True and r[1][0] is False and "not answered" in err(r[1][1]) and g == ["the parcel arrived"] for r, g in v), d)
    ok("whatsapp safe: one yes is for one message, also when the same one is prepared again", "yes once", lambda v: v == [True, "the parcel arrived", True], d)
    ok("whatsapp safe: a call, a file, a forward or a message for later that they ordered in words is not asked again", "ordered so", lambda v: len(v) == 8 and all(x == ["ordered", True] for x in v.values()), d)
    ok("...another person, file, kind or time, a group, two that fit, a no, or words that are not on record as theirs: they are asked", "not ordered so", lambda v: len(v) == 17 and all(x == ["asked", False] for x in v.values()), d)
    ok("...and a time counts only as they said it, before the message", "times", lambda v: all(v[0]) and len(v[0]) == 7 and not any(v[1]), d)
    # d, e and the rest
    ok("whatsapp safe: two rules never share an id, and each writes to its own person", "rules", lambda v: v[0][0] != v[0][1] and v[1].get("sent_to") == "Sam Kim" == v[2])
    ok("whatsapp safe: a forward ticks exactly that name, and only if there is one", "forward", lambda v: all("no single chat" in err(r) and g == [] and k == [] for r, g, k in v[:4]) and v[4][2] == ["Kim"] and v[4][1] == ["forwarded on my way"])
    ok("whatsapp safe: a contact is ticked by exactly its name", "contact", lambda v: "no single contact" in v[0][0] and v[0][1] == [] and v[1] == ["ticked", ["Select contact Kim"]])
    ok("...and a new member too", "member", lambda v: "no single contact" in v[0][0] and v[0][1] == [] and v[1] == ["added", ["Kim"]])
    ok("whatsapp safe: a timed message goes out once, also when two runs overlap", "timed twice", lambda v: v[1] == ["on my way"] and v[0][0].get("sent_to") == "Sam" and "already sent" in err(v[0][1]))
    ok("whatsapp safe: a day typed without its zeros is kept as the schedule compares it", "day", lambda v: v.get("at") == "2099-01-06 09:00")
    ok("whatsapp safe: a number's message goes only to the chat its result opened", "number", lambda v: all(err(r) and g == [] for r, g in (v[0], v[3])) and v[1][1] == v[2][1] == ["hello"])
    ok("whatsapp safe: unarchive takes the one chat of exactly that name, or none", "unarchive", lambda v: v[0][1] == ["\U0001F338"] and all("no single archived chat" in err(r) and x == [] for r, x in v[1:3]) and v[3][1] == ["Sam"])
    # what a second look found: it must also go out when it may
    sent = lambda r: not err(r)
    ok("whatsapp safe: words this tool left in the box are cleared by the next run, and the note of them is gone", "left by itself",
       lambda v: len(v) == 3 and all(x[0] and all(sent(r) and g == [m] for (r, g, _), m in zip(x[1], ("see you", "on my way"))) and x[2] is False for x in v))
    ok("...but other words, or the same in another chat, are theirs", "left, then theirs", lambda v: all("unsent draft" in err(r) and g == [] and b == x[0] for x in v for r, g, b in x[1]))
    ok("...also when they wrote on behind ours: not kept, not cleared", "theirs behind ours", lambda v: "thought" not in v[0] and len(v[1]) == 2 and all("unsent draft" in err(r) and g == [] and "thought" in b for r, g, b in v[1]))
    ok("...while other line breaks make ours no other words", "other line breaks", lambda v: all(sent(r) for r, g, b in v))
    ok("whatsapp safe: a file, a poll, a card and a forward look at the chat once more right before the press", "clicked at the last",
       lambda v: len(v) == 4 and all("another chat" in err(r) and g == [] and a == 2 and shut == [] for r, g, a, shut in v.values()))
    ok("...and a card that is shown before it goes", "clicked, card shown", lambda v: err(v[0]) and v[1] == [])
    ok("whatsapp safe: the Send of the chat before, still drawn for a moment, is no file waiting", "old Send", lambda v: sent(v[0]) and v[1] == ["hello"])
    ok("whatsapp safe: a longer name that comes late into the list still counts", "list late", lambda v: "no single chat" in err(v[0]) and v[1] == [] and v[2] == [])
    ok("whatsapp safe: a row of the chat list is no contact", "list behind", lambda v: v == "Send Kim's contact card to Sam?")
    ok("whatsapp safe: a box that reads empty for a moment is read again: their draft stays", "reads empty", lambda v: all(err(r) and g == [] and w == [] for r, g, w in v))
    ok("whatsapp safe: the box of the chat before is not this chat's draft", "box of before", lambda v: len(v) == 3 and all(sent(r) and len(g) == 1 for r, g, _ in v))
    ok("whatsapp safe: a photo of theirs in its preview is not closed", "their photo closes", lambda v: "a file is waiting" in err(v[0]) and v[1] == [] and v[2] == [])
    ok("whatsapp safe: a reply looks at the chat once more right before the press", "reply, clicked", lambda v: "another chat" in err(v[0]) and v[1] == [] and v[2] == "a draft for Kim")
    ok("whatsapp safe: a forward's box may say more than the name, where nothing else begins with it", "about line",
       lambda v: v[0][2] == ["Kim Hey there! I am using WhatsApp."] and sent(v[0][0]) and all("no single chat" in err(x[0]) and x[1] == [] and x[2] == [] for x in v[1:4]) and sent(v[4][0]) and len(v[4][1]) == 1)
    ok("whatsapp safe: another accent or another flag is another chat, the same letter written in two ways is not", "other letters", lambda v: all("no single chat" in err(v[i][0]) and v[i][1] == [] for i in (0, 2, 3)) and v[1][1] == ["hello"])
    ok("whatsapp safe: the exact chat is waited for when a lookalike is drawn first", "drawn late", lambda v: sent(v[0]) and v[1] == ["hello"] and v[2] == "Sam")
    ok("whatsapp safe: a number whose chat is open already is known by its number", "number, open already", lambda v: sent(v[0][0]) and v[0][1] == ["hello"] and "open already" in err(v[1][0]) and v[1][1] == [])
    ok("whatsapp safe: a line without time or message in another section is named as perhaps the same person", "sections", lambda v: "2 chats have that name" in err(v) and "listed under Contacts, perhaps the same person" in v["hint"] and v["hint"].count("perhaps") == 1)
    ok("whatsapp safe: a timed message that began and was cut off shows since when", "began", lambda v: v["messages"][0].get("sending_since") == "2026-12-25 10:00:00")
    ok("whatsapp safe: a contact is asked about by the name WhatsApp has", "asked by its name", lambda v: all("Kim \u2b50" in x and x.endswith("?") for x in v[:3]) and "no single contact" in v[3])
    # the schedule tells them what became of a timed message
    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", SCHEDULE, home, sys.executable], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
    ok("whatsapp safe: a timed message that may be out is never reported as not done", "says", lambda v: "can't tell whether it was done" in v["may be out"] and "was not done" in v["nothing sent"] and "was not done" in v["other words"],
       {"says": json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else r.stderr[-800:]})
