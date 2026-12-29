"""25 Dec 2026, their order: "these safety checks are annoying ... remove the safety check on stuff like this". Hanging up,
putting their own microphone on again and a reaction to a message that is clear are done at once, with no question, and the
answer says how it is put back. What is sent to a person or changes what others see keeps exactly one question. Tried on
the page kept in memory of whatsapp_right_chat.py (all names invented): no app is opened, nothing is sent."""
import importlib.util, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("whatsapp_right_chat", os.path.join(HERE, "whatsapp_right_chat.py"))
RC = importlib.util.module_from_spec(_s); _s.loader.exec_module(RC)

LESS = RC.WORLD + r"""
chats(("Sam", "Monday", "x"), ("Boat trip", "Monday", "y"))
asked, real = [], W.gate.prepare
W.gate.prepare = lambda what, ask, command="": asked.append(ask) or real(what, ask, command)
UP = "\U0001F44D"
ONE, TWO, ALIKE = {"text": "Dinner at eight?", "at": "19:02"}, {"text": "see you", "at": "19:03"}, {"text": "see you there", "at": "19:04"}
def react(words, msgs, at=-1, more=()):
    fresh(*[dict(m) for m in msgs]); asked.clear(); rows = Page.rows; state = {"on": False}; pressed = []
    def with_it(s):
        got = rows(s)
        if state["on"]: got[at].kids.append(N("Button", f"reaction {UP}. View reactions"))
        return got
    Page.rows = with_it
    page.menu = {"React": lambda: [add(x, lambda x=x: (pressed.append(x), state.update(on=True))) for x in (UP, "\u2764\ufe0f")]}
    try: return {**go("react", args=["Sam", "--message", *words, "--emoji", UP, *more]), "asked": list(asked), "pressed": pressed}
    finally: Page.rows = rows
out["react"] = {"last": react(["last"], [ONE, TWO]), "only one": react(["dinner"], [ONE, TWO], at=0), "two fit": react(["see"], [ONE, TWO, ALIKE]),
                "stale id": react(["last"], [ONE, TWO], more=["--confirm", "abc12345"])}
fresh(ONE); asked.clear(); out["react"]["id alone"] = {**go("react", args=["--confirm", "abc12345"]), "asked": list(asked)}

# a call that is on
W._call_now = REAL["_call_now"]
def call(cmd, btns, *more):
    st = {"b": list(btns)}; pressed = []
    def do(x):
        pressed.append(x)
        st["b"] = [] if W.END_CALL.match(x) else [{"Mute": "Unmute", "Unmute": "Mute"}.get(y, y) for y in st["b"]]
    W._buttons_of = lambda h: [N("Button", x, do=lambda x=x: do(x)) for x in st["b"]]
    fresh(); asked.clear(); return {**go(cmd, args=list(more)), "asked": list(asked), "pressed": pressed}
out["calls"] = {"hang-up": call("hang-up", ["Mute", "End call"]), "hang-up, stale id": call("hang-up", ["Mute", "End call"], "--confirm", "abc12345"), "no call": call("hang-up", ["Mute", "Leave"]),
                "unmute": call("unmute-mic", ["Unmute", "End call"]), "unmute, stale id": call("unmute-mic", ["Unmute", "End call"], "--confirm", "abc12345"), "is on": call("unmute-mic", ["Mute", "End call"])}

# what reaches a person still asks, once: the question, then nothing without their answer, and no second question
W._call_now = lambda: None
def once(cmd, args, *msgs):
    fresh(*[dict(m) for m in msgs]); asked.clear(); sent = []
    for b in ("Send", "Voice call", "Delete", "Delete for everyone"): add(b, lambda b=b: sent.append(b))
    page.menu = {"Reply": lambda: sent.append("Reply"), "Delete": lambda: sent.append("Delete")}
    first = go(cmd, args=args)
    second = go(cmd, args=["--confirm", str(first["r"].get("prepared"))])
    return {"first": first["r"], "second": second["r"], "asked": list(asked), "pressed": sent, "log": second["log"]}
MINE = {"text": "wrong chat, sorry", "at": "10:00", "tick": "Read"}
if sys.argv[2] == "live":
    out["once"] = {"send": once("send", ["Sam", "see you at eight"], ONE), "reply": once("reply", ["Sam", "--to", "dinner", "--text", "yes please"], ONE),
                   "call": once("call", ["Sam"]), "delete-message": once("delete-message", ["Sam", "--message", "wrong chat"], ONE, MINE)}
print(json.dumps(out))
"""


def drive(home, mode):
    env = dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    for k in ("NOTSKYNET_APP_TEST", "NOTSKYNET_UNATTENDED", "NOTSKYNET_APP_NO_SCREEN"):
        env.pop(k, None)
    if mode != "live":
        env["NOTSKYNET_APP_TEST" if mode == "test" else "NOTSKYNET_UNATTENDED"] = "1"
    r = subprocess.run([sys.executable, "-c", LESS, os.path.join(ROOT, "app", "features", "abilities", "whatsapp", "whatsapp.py"), mode], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        raise AssertionError((r.stdout[-500:] + r.stderr[-1500:]))


def run(check):
    UP = "\U0001F44D"
    with tempfile.TemporaryDirectory() as home:
        o = drive(home, "live")
    r, c = o["react"], o["calls"]
    done = lambda x: x["r"].get("reaction") == UP and x["asked"] == [] and x["pressed"] == [UP] and "takes it away" in x["r"].get("undo", "") and [e.get("reacted") for e in x["log"]] == [UP]
    check("whatsapp: a reaction to the last message, or to the only one with these words, asks nothing and says how it is taken away", done(r["last"]) and done(r["only one"]) and r["only one"]["r"]["message"].startswith("Dinner"), str([r["last"], r["only one"]])[:900])
    check("...with two messages that fit, the only question is which one, and nothing is pressed", "which message? 2 messages" in r["two fit"]["r"].get("error", "")
          and r["two fit"]["pressed"] == [] and r["two fit"]["asked"] == [] and r["two fit"]["log"] == [], str(r["two fit"])[:600])
    check("...and an id from when it still asked is taken and ignored; one alone does nothing", done(r["stale id"]) and "give the chat" in r["id alone"]["r"].get("error", "") and r["id alone"]["asked"] == [], str([r["stale id"], r["id alone"]])[:900])
    check("whatsapp: hanging up asks nothing, also with an old id, and says how to get back", all(c[k]["r"].get("call") == "ended" and "call" in c[k]["r"].get("undo", "") and c[k]["asked"] == [] and c[k]["pressed"] == ["End call"]
          and c[k]["log"][-1].get("asked") is False for k in ("hang-up", "hang-up, stale id")) and "no WhatsApp call" in c["no call"]["r"].get("error", "") and c["no call"]["pressed"] == [], str([c["hang-up"], c["hang-up, stale id"], c["no call"]])[:900])
    check("whatsapp: their microphone is put on again with no question, and says how it is silenced again", all(c[k]["r"].get("microphone") == "on" and "mute-mic" in c[k]["r"].get("undo", "") and c[k]["asked"] == [] and c[k]["pressed"] == ["Unmute"]
          for k in ("unmute", "unmute, stale id")) and c["is on"]["r"].get("already") and c["is on"]["pressed"] == [], str([c["unmute"], c["unmute, stale id"], c["is on"]])[:900])
    n = o["once"]
    check("whatsapp: a message, a reply, a call and a deleted message still ask, exactly once, and nothing happens without their answer",
          set(n) == {"send", "reply", "call", "delete-message"} and all(x["first"].get("ask") and len(x["asked"]) == 1 and "nothing done" in x["second"].get("error", "") and x["pressed"] == [] and x["log"] == [] for x in n.values()), str(n)[:1500])
    with tempfile.TemporaryDirectory() as home:
        t = drive(home, "test")
    would = [t["react"]["last"], t["react"]["only one"], t["calls"]["hang-up"], t["calls"]["unmute"]]
    check("whatsapp: in a test round none of the three acts: each says what it would do, and nothing is pressed", all(x["r"].get("test") is True and x["r"].get("done") is False and x["r"].get("would") and x["pressed"] == [] and x["log"] == [] for x in would)
          and "which message?" in t["react"]["two fit"]["r"].get("error", ""), str(would)[:900])
    with tempfile.TemporaryDirectory() as home:
        a = drive(home, "away")
    away = [a["react"]["last"], a["calls"]["hang-up"], a["calls"]["unmute"]]
    check("whatsapp: with nobody at the PC each of the three refuses in one sentence, and nothing is pressed", all("nobody is at the PC" in x["r"].get("error", "") and x["pressed"] == [] and x["log"] == [] for x in away), str(away)[:900])
