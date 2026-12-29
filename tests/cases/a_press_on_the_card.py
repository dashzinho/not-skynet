"""29 Dec 2026: voice became one way of talking to him among others (core/socket.js), so a held action needs a yes that
is not spoken: Yes and No on the card "Needs your yes". A click in a page proves nothing, any program can make one. The
window itself sees the press of a real mouse (screen/press.py), and the app writes it with the time of the question it
answers. Here: the real requests.js, asks.js and memory/record/index.js write the record, the real consent.py reads it."""
import json, os, subprocess, sys, tempfile

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = spoken.JS + r"""const fs = require('fs'), path = require('path');
global.setInterval = () => ({ unref() {} });
const P = require('./app/core/engine/settings/paths');
const hs = {}, sent = [], logs = [];
const base = { P, settings: {}, s: { earState: 'standby', lastSubmit: 0 }, L: require('./app/core/engine/run/local.js'), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).forEach((f) => f(a)),
  onMessage: () => {}, clients: [], signTurn, log: (m) => logs.push(m), isSpeaking: () => false, sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => sent.push(t), recentSaid: () => [], lastSayAt: () => 0, pilot: null, dictation: null, tray: null, explore: null, lane: null, workers: null, helpers: null, running: null, heldSpeech: null, turn: null, isMuted: () => false };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require('./app/core/memory/record')(J); require('./app/core/engine/guard/asks.js')(J); require('./app/core/mind/requests.js')(J);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)), rest = () => { J.s.thinking = false; J.s.turnOpen = false; J.s.lastSubmit = 0; };
let qs = [];
const question = (key) => {
  const at = Date.now() / 1000 - 0.01; qs.push({ at, source: 'guard', key, about: key }); fs.mkdirSync(P.data('live'), { recursive: true });
  fs.writeFileSync(P.data('live', 'yes-questions.json'), JSON.stringify(qs)); fs.writeFileSync(P.data('ask-pending.json'), JSON.stringify({ at, until: at + 900, source: 'guard', what: key, text: `Shall I ${key}?` }));
  J.pendingAsk.look(); return at;
};
(async () => {
  const o = {};
  o.first = question('empty the list'); await sleep(1100);
  o.stale = J.pressed(o.first - 5, true); o.none = require('./app/core/memory/record/raw').recent(1, ['turn']).length;
  J.s.viaTap = Date.now();                                          // (something on his screen was tapped a moment ago)
  o.yes = J.pressed(o.first, true); o.again = J.pressed(o.first, true); o.sent = sent.slice(); rest();
  await sleep(1100); fs.unlinkSync(P.data('ask-pending.json')); J.pendingAsk.look();
  o.second = question('send the letter'); await sleep(1100);
  o.over = J.pressed(o.first, true);
  J.s.viaTap = 0; J.submit(`[pressed ${o.second}] Yes.`); rest();         // (words that carry the mark: from a page, a program, or read aloud)
  J.s.viaTap = Date.now(); J.submit(`[ Pressed ${o.second}] yes`); rest(); J.s.viaTap = 0;
  J.pendingAsk.look(); await sleep(1100);
  o.third = question('close the shop'); await sleep(1100);
  o.no = J.pressed(o.third, false); o.left = !!J.pendingAsk(); rest();
  o.recap = J.brain.recentTurns(20).filter((c) => c.role === 'user').map((c) => c.text);
  o.turns = require('./app/core/memory/record/raw').recent(1, ['turn']);
  fs.writeSync(1, '\n' + JSON.stringify(o) + '\n'); process.exit(0);
})();
"""


def _raw(turns, upto=None):
    d = tempfile.mkdtemp(prefix="assistant-press-raw-")
    import datetime as dt
    with open(os.path.join(d, f"{dt.date.today().isoformat()}.jsonl"), "w", encoding="utf-8") as f:
        for e in turns[:upto]:
            f.write(json.dumps(dict(e, kind="turn")) + "\n")
    return d


@spoken.with_key()
def run(check):
    import consent
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "screen"))
    import press
    home = tempfile.mkdtemp(prefix="assistant-press-")
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the presses were made", False, (r.stderr or r.stdout)[-800:]); return
    turns = [e for e in o["turns"] if e["role"] == "user"]
    state = os.path.join(home, "state")
    if not os.path.exists(os.path.join(state, "live", "yes-questions.json")):
        found = [d for d, _, fs in os.walk(home) if "yes-questions.json" in fs]
        state = os.path.dirname(found[0]) if found else state
    ask = lambda t0, key, n: consent.answered_yes_since(t0, _raw(turns, n), mine=lambda k: k == key, state=state)[0]
    check("a press on a card whose question is over, or of another time, does nothing", o["stale"] is False and o["none"] == 0 and o["over"] is False, str(o))
    check("Yes on the card is taken once, and the mind is told what it was a yes to",
          o["yes"] is True and o["again"] is False and len(o["sent"]) == 1 and "pressed Yes on the card" in o["sent"][0] and "nothing else" in o["sent"][0], str(o["sent"]))
    check("it is written as theirs, signed, with the question's own time, also right after a tap", turns and turns[0]["text"] == f"[pressed {json.dumps(o['first'])}] Yes." and turns[0].get("sig") and not turns[0].get("via"), str(turns[:1]))
    check("the guard takes it as the yes to that question", ask(o["first"], "empty the list", 1), str(turns[:1]))
    check("...and to no other", not ask(o["first"], "send the letter", 1) and not consent.answered_yes_since(o["first"], _raw(turns, 1), state=state)[0], "")
    check("...nor once they said no to it after", not consent.yes_stands_since(o["first"], _raw([turns[0], spoken.line({"role": "user", "t": turns[0]["t"] + 1, "text": "no, stop"})]), mine=lambda k: k == "empty the list", state=state)[0], "")
    check("...and an unsigned line that says the same is nothing", not consent.answered_yes_since(o["first"], _raw([{k: v for k, v in turns[0].items() if k != "sig"}]), mine=lambda k: k == "empty the list", state=state)[0], "")
    check("words that carry the mark lose it: nothing said, typed or posted passes for a press", len(turns) == 4 and not any("pressed" in e["text"].lower() for e in turns[1:3]), str(turns[1:3]))
    check("No on the card ends the wait and is no yes", o["no"] is True and o["left"] is False and not ask(o["third"], "close the shop", None), str(o["left"]))
    check("the conversation is told the word, not the mark", o["recap"][0] == "Yes." and o["recap"][-1] == "No.", str(o["recap"]))
    # (review, 29 Dec 2026: four ways in which a press could have let go what its card did not name)
    import time
    now = time.time()
    def rec(*turns):
        return _raw([spoken.line({"role": r, "t": now + t, "text": x}) for r, t, x in turns])
    def state_with(*qs):
        d = tempfile.mkdtemp(prefix="assistant-press-q-")
        consent._keep([{"at": now + t, "source": "guard", "key": k, "about": k} for t, k in qs], d)
        return d
    talk = [("user", -60, "draft a mail to Maria"), ("assistant", -50, "Shall I send the mail to Maria?")]
    s1 = state_with((-90, "rm A"))
    check("a press on one card is no yes to a question asked beside it", consent.asked_then_yes("send", rec(*talk, ("user", -10, "Yes.")), names=["maria"], state=s1)[0]
          and not consent.asked_then_yes("send", rec(*talk, ("user", -10, f"[pressed {json.dumps(now - 90)}] Yes.")), names=["maria"], state=s1)[0], "")
    s2, judged, real_judge = state_with((-40, "rm A"), (-39, "rm B")), [], consent._for_something_else
    consent._for_something_else = lambda turn, since, at, own, state: judged.append(own.get("key")) or True
    try:
        r2 = rec(("assistant", -30, "Shall I delete B?"), ("user", -10, f"[pressed {json.dumps(now - 39)}] Yes."))
        b = consent.answered_yes_since(now - 39, r2, mine=lambda k: k == "rm B", state=s2)[0]
        a = consent.answered_yes_since(now - 40, r2, mine=lambda k: k == "rm A", state=s2)[0]
    finally:
        consent._for_something_else = real_judge
    check("held one right after the other: the card's own goes, the other is read as a spoken yes would be", b and not a and set(judged) == {"rm A"}, f"{b} {a} {judged}")
    # the window: seen for a while, and the pointer brought there by the hand
    s = press.Steady(); s.see(True, 0); early = s.long(0.5); s.see(True, 0.6); ok = s.long(0.8); s.see(False, 0.9); s.see(True, 1.0); again = s.long(1.2); s.see(True, 1.8)
    check("a Yes that something covered a moment ago is not pressed yet", not early and ok and not again and s.long(1.9) and not s.long(5), "")
    p = press.Pointer(); p.moved(100, 100, 1, 1, 7, 10); p.moved(130, 104, 9, 1, 7, 10.01); fine = p.by_hand(10.02)
    p.moved(900, 700, 0, 0, 7, 11); jumped = p.by_hand(11); p.moved(901, 700, 1, 0, None, 13)
    check("...nor one the pointer was put on by a program", fine and not jumped and not p.by_hand(13.1) and p.by_hand(14), "")
    st = tempfile.mkdtemp(prefix="assistant-press-state-")
    consent.note_ask("guard", text="Shall I?", key="k", state=st)
    asked = json.load(open(consent._ask_file(st), encoding="utf-8"))
    check("the card and the guard know a question by one and the same time", asked["at"] == consent._questions(st)[-1]["at"] and asked["key"] == "k", str(asked))
    # the press itself
    check("a press counts from a real mouse only: a program's has no device", press.real(0, 65599, 1) and not press.real(0, None, 1) and not press.real(0, 65599, 2) and not press.real(1, 65599, 1), "")
    class Done(Exception):
        pass
    def end():
        raise Done
    hand, said = press.Hand(), []
    hand.asking(True)
    places = {(1, 1): {"at": 5.25, "yes": True}, (2, 2): None, (3, 3): {"at": "5", "yes": True}, (4, 4): {"at": 5.25, "yes": 1}, (9, 9): {"at": 6, "yes": False}}
    try:
        press.watch(hand, lambda x, y: places[(x, y)], end, source=lambda on, tick: iter(places), say=lambda a: said.append(a) or a["at"] != 6)
    except Done:
        pass
    check("the window tells only what stands under the press, and ends when nobody reads it any more", said == [{"t": "answer", "at": 5.25, "yes": True}, {"t": "answer", "at": 6, "yes": False}], str(said))
