"""25 Dec 2026: every command was ended after 45 s, also a WhatsApp send that may rightly watch its message for 41 s
after Send was pressed: the "do NOT send it again" was then never said, nothing was logged or counted, and a second send
could follow. A file, a reply, a forward, a poll and a contact card were called sent without a look at their tick, a number
of unread messages sounded complete, and nothing older than the screen could be read. Tried on a page kept in memory (all invented): no app is opened."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PAGE = r"""
import contextlib, importlib.util, json, os, re, sys, time, types
import notskynet_paths as P
import appkit as K
spec = importlib.util.spec_from_file_location("tool", sys.argv[1]); W = importlib.util.module_from_spec(spec); spec.loader.exec_module(W)
REAL = dict(vars(W))                     # (a case that needs one of its functions as it is takes it from here)
os.makedirs(P.STATE, exist_ok=True)
now = [time.time()]
W.time = types.SimpleNamespace(time=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s), **{k: getattr(time, k) for k in ("strftime", "localtime", "mktime", "strptime")})
CLOCK = lambda: time.strftime("%H:%M", time.localtime(now[0]))

class El:
    CurrentHasKeyboardFocus = True
    def __init__(s, n, top): s.n, s.top = n, top
    CurrentBoundingRectangle = property(lambda s: types.SimpleNamespace(left=500, right=900, top=s.top, bottom=s.top + 20))
class N:
    automation_id = class_name = ""
    def __init__(s, kind, name="", kids=(), top=0, do=None, raw="", pats=None, parent=None):
        s.control_type, s.name, s.kids, s.do, s.raw, s.pats, s.parent = kind, name, list(kids), do, raw, pats or {}, parent
        s.element = El(s, top); s.runtime_id = (id(s),)
    def children(s): return s.kids
class Page:
    def __init__(s): s.controls, s.msgs, s.title, s.said, s.first = {}, [], "Sam", [], 0
    def let_activate(s): pass
    def keep_open(s): s.said.append("left open")
    def in_front(s): return True
    def __exit__(s, *a): s.said.append("put back")
    def rows(s):
        out = []
        for i, m in enumerate(s.msgs):
            if callable(m.get("tick")): m = dict(m, tick=m["tick"]())
            raw = m["text"] + ("" if m.get("date") else " " + m["at"])
            out.append(N("DataItem", "", ([N("Button", m["at"] + " " + m["tick"])] if m.get("tick") else []) + ([N("Group", m["who"] + ":")] if m.get("who") else []), top=100 + 30 * i, raw=(m["who"] + ": " if m.get("who") else "") + raw, parent=s.pane))
        return out
    pane, preview = None, False
    def nodes(s, **k): return list(s.controls.values()) + s.rows()
page = Page()
def add(name, do=None, kind="Button", **k): page.controls[name] = N(kind, name, do=do, **k)
def drop(*names): [page.controls.pop(n, None) for n in names]
K._Lock = lambda name: contextlib.nullcontext()
K.page_text = lambda nodes, n, limit=0: n.raw
K.pattern = lambda el, name: el.n.pats.get(name) or (types.SimpleNamespace(Invoke=el.n.do or (lambda: None)) if name == "invoke" else None)
K.press = lambda n: (n.do or (lambda: None))() or True
K.expand = lambda n, collapse=False: True
K.toggle_on = lambda n, on=True: True
K.pick_file = lambda nodes, path: True
W.session = lambda: contextlib.nullcontext(page)
W._open_named = lambda s, name: setattr(s, "title", name) or name
W._preview_open = lambda s: s.preview
W._longer = lambda s, name: False
real_type = W._type_into_composer
W._title = lambda s: page.title
W._type_into = lambda s, node, text, what="": True
box = [""]
W._type_into_composer = lambda s, title, text: box.__setitem__(0, text) or True
W.composer_text = lambda s: box[0]
W._clear_composer = lambda s: box.__setitem__(0, "") or True
W._open_by_its_entry = lambda s: page.said.append("opened by its entry")
W._close_panel = lambda s: page.said.append("closed") or True
W._dismiss = lambda s: None
W._menu_items = lambda s: {k: N("MenuItem", k, do=page.menu.get(k)) for k in page.menu}
W._message_menu = lambda s, row: W._menu_items(s)
W._tick_contact = lambda s, name: name
page.menu = {}
# no window of this PC is ever looked at: what WhatsApp has open is what a case says
def nowhere(*a, **k): raise AssertionError("a test reached for a real window")
K.family = K.top_windows = K.main_window = K.Background = W._buttons_of = nowhere
windows, W._kind = {1: "WhatsApp"}, lambda s: page.kind
W._windows, W._call_now = lambda: dict(windows), lambda: None
page.kind = "contact"

def leaves(text, tick="Sent", after=0, at=None, then=None):
    "what Send does: the message is in the chat, its tick comes `after` seconds later (None: never)"
    t0 = now[0]
    page.msgs.append({"text": text, "at": at or CLOCK(), "tick": lambda: "Pending" if after is None or now[0] < t0 + after else tick})
    box[0] = ""
    drop("Send")
    if then: then()
def log(): return [json.loads(l) for l in open(W.gate.log, encoding="utf-8")] if os.path.exists(W.gate.log) else []
def fresh(*msgs):
    page.controls.clear(); page.msgs[:] = msgs; page.said.clear(); page.menu = {}; page.title = "Sam"; box[0] = ""
    if os.path.exists(W.gate.log): os.remove(W.gate.log)
def go(cmd, what=None, args=()):
    "a command as after the yes: what was approved is handed over, the rest is the command itself"
    if what is not None:
        W.gate.take = lambda pid, do=None: what
        args = ("--confirm", "x")
    try:
        r = W.cli.cmds[cmd]["fn"](W.cli.parser().parse_args([cmd, *args]))
    except K.AppError as e:
        r = {"error": str(e), "hint": e.hint}
    return {"r": r, "log": log(), "said": list(page.said)}
out = {}
"""

FLOWS = PAGE + r"""
OLD = {"text": "on my way", "at": "08:01", "tick": "Read"}
say = {"do": "send", "chat": "Sam", "text": "on my way"}
fresh(OLD); add("Send", lambda: leaves("on my way", after=3)); out["sent"] = go("send", say)
fresh(OLD); add("Send", lambda: leaves("on my way", after=20)); out["late"] = go("send", say)
fresh(OLD); add("Send", lambda: leaves("on my way", after=None)); out["waits"] = go("send", say)
fresh(OLD); add("Send", lambda: (_ for _ in ()).throw(OSError("the page went away"))); out["broke"] = go("send", say)
fresh(OLD); out["no button"] = go("send", say)
# they click on another chat: while it is opened, while it is typed, just before Send
def clicked(when):
    fresh(OLD); add("Send", lambda: leaves("on my way")); box[0] = "a draft for Kim"; wiped = []
    keep = W._type_into_composer, W._own_rows, W._clear_composer
    def typing(s, title, text):
        if when == "typing": page.title = "Kim"; return False
        box[0] = text; return True
    def before(s):
        if when == "send": page.title = "Kim"
        return []
    W._type_into_composer, W._own_rows, W._clear_composer = typing, before, lambda s: wiped.append(page.title)
    try: return {**go("send", say), "wiped": wiped, "left": [m["text"] for m in page.msgs]}
    finally: W._type_into_composer, W._own_rows, W._clear_composer = keep
out["clicked"] = [clicked("typing"), clicked("send")]
fresh(); page.title = "Kim"; page.h = 1; comp = N("Edit", "Type a message"); W._composer = lambda s, wait=0: comp; wiped = []
K.give_focus = K.take_focus = lambda x: True; K.type_text = lambda *a, **k: wiped.append("typed"); W._clear_composer = lambda s: wiped.append("cleared")
try: real_type(page, "Sam", "hi"); out["typed elsewhere"] = "no error"
except K.AppError as e: out["typed elsewhere"] = [str(e), wiped]
W._clear_composer = lambda s: box.__setitem__(0, "") or True
def waiting(closes):
    fresh(OLD); page.preview = True; add("Send", lambda: leaves("on my way")); keep = W._close_panel
    W._close_panel = lambda s: setattr(page, "preview", not closes)
    try: return go("send", say)
    finally: W._close_panel, page.preview = keep, False
out["file waiting"] = [waiting(True), waiting(False)]
fresh(); add("Send", lambda: leaves("Happy birthday  see you", after=0)); out["emoji"] = go("send", {**say, "text": "Happy *birthday* \U0001F389 see you"})
f = os.path.join(P.STATE, "plan.pdf"); open(f, "w").write("x")
def file(after, name=f, caption="", row="plan.pdf 1 page"):
    fresh(OLD); add("Attach"); page.menu = {"Document": lambda: (add("plan", kind="Text"), add("Send", lambda: leaves(row, after=after))), "Photos & videos": None}
    page.menu["Photos & videos"] = page.menu["Document"]
    return go("send-file", {"do": "send-file", "chat": "Sam", "path": name, "caption": caption})
g = os.path.join(P.STATE, "sea.jpg"); open(g, "w").write("x")
out["file"], out["file waits"], out["photo"] = file(2), file(None), file(2, g, row="")
def reply(after):
    fresh({"text": "Dinner at eight?", "at": "19:02"}); page.menu = {"Reply": lambda: add("Quoted message", raw="Dinner at eight?")}
    add("Type a message", kind="Edit"); add("Send", lambda: leaves("Dinner at eight? yes please", after=after))
    return go("reply", {"do": "reply", "chat": "Sam", "message": "Dinner at eight? 19:02", "text": "yes please"})
out["reply"], out["reply waits"] = reply(2), reply(None)
def forward(after):
    fresh({"text": "the boarding pass", "at": "19:02"})
    def sent():
        page.title = "Kim"; page.msgs[:] = [{"text": "the boarding pass", "at": "03:00" if CLOCK()[:2] != "03" else "09:00", "tick": "Read"}]
        leaves("Forwarded the boarding pass", after=after, then=lambda: drop("Search name or number"))
    page.menu = {"Forward": lambda: (add("1 selected", kind="Text"), add("Forward", lambda: (add("Search name or number", kind="Edit", pats={"value": types.SimpleNamespace(SetValue=lambda v: None)}),
                 add("Kim", kind="CheckBox"), add("You have selected 1 chat", kind="Text"), add("Send", sent))))}
    return go("forward", {"do": "forward", "chat": "Sam", "message": "the boarding pass 19:02", "to": "Kim"})
out["forward"], out["forward waits"] = forward(2), forward(None)
def poll(after):
    fresh(OLD); add("Attach")
    val = lambda v: {"value": types.SimpleNamespace(CurrentValue=v)}
    def opened():
        add("Create poll", kind="Text")
        for i, v in enumerate(("When?", "June", "July")):
            page.controls[f"f{i}"] = N("Edit", "", pats=val(v))
        add("Send", lambda: leaves("When? June 0 July 0", after=after, then=lambda: drop("Create poll", "f0", "f1", "f2")))
    page.menu = {"Poll": opened}
    return go("poll", {"do": "poll", "chat": "Sam", "question": "When?", "options": ["June", "July"], "one": False})
out["poll"], out["poll waits"] = poll(2), poll(None)
def card(after, preview):
    fresh(OLD); add("Attach")
    end = lambda: leaves("Kim Park", after=after, then=lambda: drop("Send contacts", "Send selected contacts"))
    page.menu = {"Contact": lambda: (add("Send contacts", kind="Text"), add("Send selected contacts", (lambda: add("Send", end)) if preview else end))}
    return go("send-contact", {"do": "send-contact", "chat": "Sam", "contact": "Kim Park"})
out["card"], out["card at once"], out["card waits"] = card(2, True), card(2, False), card(None, True)

# a message approved ahead of time, pressed and not seen leaving: counted as sent, never tried again
W._wake_app = lambda *a: None
W.time.strftime = time.strftime
t = lambda d: time.strftime("%Y-%m-%d %H:%M", time.localtime(now[0] + d))
fresh(OLD); add("Send", lambda: leaves("on my way", after=None))
W._write_json(W.STANDING, [{"id": "m1", "chat": "Sam", "text": "on my way", "from": t(-120), "until": t(1200), "approved_by": "yes"}])
first = go("send-standing", args=["m1"]); add("Send", lambda: leaves("on my way")); out["standing"] = [first, go("send-standing", args=["m1"])]

# deleting: their own for everyone, only by the button that says it
MINE, HERS = {"text": "wrong chat, sorry", "at": "10:00", "tick": "Read"}, {"text": "see you", "at": "10:01"}
def delete(everyone, offers, msg=MINE):
    fresh(OLD, dict(msg)); pressed = []
    page.menu = {"Reply": None, "Delete": lambda: [add(x, lambda x=x: (pressed.append(x), page.msgs.pop() if x.startswith("Delete") else None)) for x in offers]}
    raw = msg["text"] + " " + msg["at"]
    r = go("delete-message", {"do": "delete-message", "chat": "Sam", "message": raw, "everyone": everyone})
    return {**r, "pressed": pressed}
out["deleted"] = delete(True, ["Cancel", "Delete for me", "Delete for everyone"])
out["too late"] = delete(True, ["Cancel", "Delete for me"])
out["not theirs"] = delete(True, ["Delete for everyone"], HERS)
fresh(dict(HERS)); out["ask theirs"] = go("delete-message", args=["Sam", "--message", "see you"])
# a call, a status, a group, a member: pressed and noted once, and "nobody" or "nothing" is not said after the press
fresh(); add("Voice call", lambda: windows.update({2: "Voice call"})); out["call"] = go("call", {"do": "call", "chat": "Sam", "kind": "voice"}); windows.pop(2)
fresh(); add("Voice call"); out["call waits"] = go("call", {"do": "call", "chat": "Sam", "kind": "voice"})
def status(shut):
    fresh(); val = types.SimpleNamespace(CurrentValue="back on Monday", SetValue=lambda v: None)
    add("Status", ); add("Chats"); add("Text status", lambda: (add("Type a status", kind="Edit", pats={"value": val}), add("Send", (lambda: drop("Type a status")) if shut else None)))
    W._search = lambda s: None
    return go("post-status", {"do": "post-status", "text": "back on Monday"})
out["status"], out["status waits"] = status(True), status(False)
def member(shut):
    fresh(); page.kind = "group"; W._menu = lambda s, side, item: (add("Add member", kind="Text"), add("Remove member Lee"), add("Confirm", (lambda: drop("Add member")) if shut else None))
    return go("add-member", {"do": "add-member", "group": "Boat trip", "members": ["Lee"]})
out["member"], out["member waits"] = member(True), member(False)
def group(made):
    fresh(); val = types.SimpleNamespace(CurrentValue="Boat trip", SetValue=lambda v: None); W._pick_members = lambda s, m: add("Remove Lee from add list"); W._back = lambda s: False
    add("Chats"); add("New chat", lambda: add("New group", lambda: add("Add group members", kind="Text")))
    add("Next", lambda: (add("Group subject", kind="Edit", pats={"value": val}), add("Create group", (lambda: setattr(page, "title", "Boat trip")) if made else None)))
    return go("new-group", {"do": "new-group", "group": "Boat trip", "members": ["Lee"]})
out["group"], out["group waits"] = group(True), group(False)
out["limits"] = {n: c["timeout"] for n, c in W.cli.cmds.items()}
print(json.dumps(out))
"""

READS = PAGE + r"""
class Scroll:
    CurrentVerticallyScrollable = True
    def __init__(s, move): s.move = move
    def Scroll(s, side, way): s.move(way)
    def SetScrollPercent(s, x, y): s.move("end")
# a group's chat of 20 messages, six on the screen, a page is four
ALL = [{"text": "Yesterday", "date": 1}] + [{"text": f"line {i}", "at": f"12:{i:02d}", "who": "Kim" if i == 0 else "Lee" if i == 10 else ""} for i in range(20)]
pos = [len(ALL) - 6]
def move(way):
    pos[0] = len(ALL) - 6 if way == "end" else max(0, pos[0] - 4) if way == W.UP else min(len(ALL) - 6, pos[0] + 4)
    page.msgs[:] = ALL[pos[0]:pos[0] + 6]
fresh(); move("end"); page.pane = N("Group", pats={"scroll": Scroll(move)})
out["screen"] = go("read", args=["Boat trip"])["r"]; out["older"] = go("read", args=["Boat trip", "--older", "--limit", "12"])["r"]
out["start"] = go("read", args=["Boat trip", "--older"])["r"]; out["at the end again"] = pos[0] == len(ALL) - 6

# the chat list: 5 of 12 on screen; every third one is unread, and the filter shows only those
CHATS = [(f"Chat {i}", 1 if i % 3 == 0 else 0) for i in range(12)]
view = {"on": "All", "at": 0}
W._search = lambda s: types.SimpleNamespace(element=El(N("Edit", pats={"value": types.SimpleNamespace(SetValue=lambda v: view.__setitem__("words", v))}), 0))
grid = N("DataGrid", "Chat list", pats={"scroll": Scroll(lambda way: view.__setitem__("at", min(view["at"] + 1, 1)))})
def rows(s):
    cs = [c for c in CHATS if c[1] or view["on"] == "All"]
    n = 5 if view["on"] == "All" else 3
    return [{"chat": c, "when": "", "last": "x", "unread": u, "muted": False, "_node": N("DataItem", c, parent=grid)} for c, u in cs[view["at"]:view["at"] + n]]
W._rows = rows
fresh(); out["unread"] = go("unread")["r"]; out["no filter"] = go("unread", args=["--all"])["r"]
def pick(name): view.update(on=name, at=0)
kids = [N("Button", x, do=lambda x=x: pick(x), pats={"toggle": property}) for x in ("All", "Unread")]
for k in kids: k.pats["toggle"] = type("T", (), {"CurrentToggleState": property(lambda s, k=k: int(view["on"] == k.name))})()
page.controls["f"] = N("Group", "Chat filters", kids); [page.controls.__setitem__(k.name, k) for k in kids]
out["all"] = go("unread", args=["--all"])["r"]; out["put back"] = view["on"]

# a search: nine hits in three chats, three drawn at a time, and slow to come
HITS = [(["Sam", "Kim", "Lee"][i % 3], f"the address {i}") for i in range(9)]
at, asked = [0], [0]
found = N("DataGrid", pats={"scroll": Scroll(lambda way: at.__setitem__(0, min(6, at[0] + 3)))})
def nodes(**k):
    if not asked[0]: asked[0] = now[0]
    if now[0] < asked[0] + 2.5: return []
    out = [N("DataItem", "Messages")]
    for c, x in HITS[at[0]:at[0] + 3]:
        out.append(N("DataItem", f"{c} Monday {x}", [N("DataItem", f"{c} Monday")], parent=found))
    return out
page.nodes = nodes
out["find"] = go("find", args=["address", "--in", "Kim"])["r"]; at[0] = asked[0] = 0
out["find any"] = go("find", args=["address", "--limit", "2"])["r"]
print(json.dumps(out))
"""

# the time runs out while WhatsApp hangs: the real clock, with the limit made short
STUCK = PAGE + r"""
import threading
W.time = time; W.SENDING = 6 + 16
ended = []
def stop(code): ended.append(code); print(json.dumps({"said": answers, "code": code, "log": log()})); sys.stdout.flush(); real(code)
real, answers = os._exit, []
W.os = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os) if not k.startswith("__")}); W.os._exit = stop
W.app._run = types.SimpleNamespace(t0=time.time() - float(sys.argv[2]), answer=lambda body, code: answers.append(body))
page.s = None
fresh(); add("Send", lambda: time.sleep(60))
if sys.argv[3] != "after": W._open_named = lambda s, name: time.sleep(60)
if sys.argv[3] == "standing":
    t = lambda d: time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + d)); W._wake_app = lambda *a: None
    W._write_json(W.STANDING, [{"id": "m1", "chat": "Sam", "text": "on my way", "from": t(-120), "until": t(1200), "approved_by": "yes"}])
    log = lambda: W._standing()
    go("send-standing", args=["m1"])
go("send", {"do": "send", "chat": "Sam", "text": "on my way"})
print("not stopped")
"""


def drive(home, code, *args):
    env = dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    for k in ("NOTSKYNET_APP_TEST", "NOTSKYNET_UNATTENDED", "NOTSKYNET_APP_NO_SCREEN"):
        env.pop(k, None)
    r = subprocess.run([sys.executable, "-", os.path.join(ROOT, "app", "features", "abilities", "whatsapp", "whatsapp.py"), *args], input=code, capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        raise AssertionError((r.stdout[-500:] + r.stderr[-1500:]))


def run(check):
    with tempfile.TemporaryDirectory() as home:
        o = drive(home, FLOWS)
        maybe = lambda x: "may be out" in x["r"].get("error", "") and "nothing sent" not in x["r"]["error"] and "do NOT send it again" in x["r"]["hint"]
        presses = lambda x: [e for e in x["log"] if "not_confirmed" not in e]
        check("whatsapp: sent means its own tick was seen; the same words sent this morning are not it", o["sent"]["r"].get("sent_to") == "Sam" and len(o["sent"]["log"]) == 1 and o["sent"]["log"][0]["chars"] == 9
              and o["late"]["r"].get("sent_to") == "Sam" and "opened by its entry" in o["late"]["said"], str([o["sent"], o["late"]]))
        check("...a message with an emoji or bold in it is known again without them", o["emoji"]["r"].get("sent_to") == "Sam", str(o["emoji"]))
        check("...after Send was pressed, a message that waits or an app that breaks is never \"nothing sent\", and it is counted",
              all(maybe(o[k]) and [e.get("chars") for e in presses(o[k])] == [9] and any("not_confirmed" in e for e in o[k]["log"]) for k in ("waits", "broke")) and "left open" in o["waits"]["said"], str([o["waits"], o["broke"]]))
        check("...and with no Send pressed it says nothing sent, and nothing is counted", "nothing sent" in o["no button"]["r"]["error"] and o["no button"]["log"] == [], str(o["no button"]))
        a, b = o["clicked"]
        check("whatsapp: when they click on another chat, nothing goes there, and its draft is left alone",
              all("nothing sent" in x["r"].get("error", "") and "another chat" in x["r"]["error"] and x["log"] == [] and x["wiped"] == [] and x["left"] == ["on my way"] for x in (a, b))
              and "another chat" in o["typed elsewhere"][0] and o["typed elsewhere"][1] == [], str([a, b, o["typed elsewhere"]]))
        a, b = o["file waiting"]
        check("whatsapp: a file still waiting in its preview does not go out with the next message", all("a file is waiting" in x["r"].get("error", "") and x["log"] == [] for x in (a, b)), str([a, b]))
        done = ("file", "photo", "reply", "forward", "poll", "card", "card at once")
        check("whatsapp: a file, a photo, a reply, a forward, a poll and a contact card are looked at too", all("error" not in o[k]["r"] and len(o[k]["log"]) == 1 for k in done), str({k: o[k] for k in done})[:900])
        late = ("file waits", "reply waits", "forward waits", "poll waits", "card waits")
        check("...without a tick none of them is called sent, and none is to be sent again", all(maybe(o[k]) and len(presses(o[k])) == 1 for k in late), str({k: o[k] for k in late})[:900])
        first, second = o["standing"]
        check("whatsapp: a message approved ahead of time that may be out is never sent a second time", maybe(first) and "already sent" in second["r"]["error"] and len(presses(second)) == 1, str(o["standing"]))
        check("whatsapp: a message of theirs is deleted for everyone only by the button that says so",
              o["deleted"]["pressed"] == ["Delete for everyone"] and o["deleted"]["r"].get("for") == "everyone" and o["too late"]["pressed"] == ["Cancel"] and "nothing done" in o["too late"]["r"]["error"]
              and o["too late"]["log"] == [] and o["not theirs"]["pressed"] == [] and "not their own" in o["ask theirs"]["r"]["error"], str({k: o[k] for k in ("deleted", "too late", "not theirs", "ask theirs")}))
        ends, open_ = ("call", "status", "member", "group"), ("call waits", "status waits", "member waits", "group waits")
        check("whatsapp: a call, a status, a member and a group are noted at the press, and one not seen to end is not said to be undone",
              all("error" not in o[k]["r"] and len(o[k]["log"]) == 1 for k in ends) and all("may be out" in o[k]["r"].get("error", "") and "nobody" not in o[k]["r"]["error"] and "again" in o[k]["r"]["hint"]
              and len(presses(o[k])) == 1 for k in open_), str({k: o[k] for k in ends + open_})[:1500])
        sends = {"send", "send-file", "reply", "forward", "poll", "send-contact", "post-status", "call", "new-group", "add-member", "note-to-self", "send-allowed", "send-standing", "delete-message"}
        check("whatsapp: every command that sends has the time a tick may take, within what a tool call may last", all(100 <= (o["limits"][n] or 0) < 120 for n in sends), str(o["limits"]))
        r = drive(home, READS)
        check("whatsapp: unread says it saw only the newest chats; --all finds the older ones and puts the filter back",
              r["unread"]["count"] == 2 and "at least" in r["unread"]["note"] and r["all"]["count"] == 4 and "note" not in r["all"] and r["put back"] == "All" and "could not be used" in r["no filter"]["note"], str([r[k] for k in ("unread", "no filter", "all", "put back")]))
        texts = lambda k: [m["text"] for m in r[k]["messages"]]
        check("whatsapp: older messages are read by scrolling back, each once, in order, with who and which day",
              "on screen" in r["screen"]["note"] and texts("older") == [f"line {i}" for i in range(8, 20)] and texts("start") == [f"line {i}" for i in range(20)] and "starts here" in r["start"]["note"]
              and [m["from"] for m in r["start"]["messages"]] == ["Kim"] * 10 + ["Lee"] * 10 and all(m.get("day") == "Yesterday" for m in r["start"]["messages"]) and r["at the end again"], str([r["screen"], r["older"], r["start"]])[:1500])
        check("whatsapp: a slow search is waited for, and one chat's messages are found further down", [f["text"] for f in r["find"]["found"]] == ["the address 1", "the address 4", "the address 7"] and r["find any"]["count"] == 2, str([r["find"], r["find any"]]))
        # (the clock starts so that the limit falls a second or two in)
        a, b, c = drive(home, STUCK, "0", "after"), drive(home, STUCK, "14", "before"), drive(home, STUCK, "14", "standing")
        kept = c["log"][0]
        check("whatsapp: a message approved ahead of time that ran out of time before Send is kept as not sent, and may be tried again",
              "nothing sent" in c["said"][0]["error"] and not kept.get("sending") and not kept.get("sent") and "nothing sent" in kept.get("failed", ""), str(c))
        check("whatsapp: when it hangs after Send, the answer and the log say it may be out", a["code"] == 3 and "may be out" in a["said"][0]["error"] and "do NOT send it again" in a["said"][0]["hint"] and a["log"][0].get("chars") == 9, str(a))
        check("...and before Send, that nothing was sent", b["code"] == 3 and "nothing sent" in b["said"][0]["error"] and b["log"] == [], str(b))
