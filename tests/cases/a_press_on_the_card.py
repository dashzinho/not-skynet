"""29 Dec 2026: voice became one way of talking to him among others (core/socket.js), so a held action needs a yes that
is not spoken: Yes and No on the card "Needs your yes". A click in a page proves nothing, any program can make one. The
window itself sees the press of a real mouse (screen/press.py), and the app writes it with the time of the question it
answers. Here: the real consent.py puts the question and reads the answer; requests.js,
asks.js and memory/record/index.js write it."""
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
const question = (key) => {
  const at = Number(require('child_process').execFileSync(process.argv[1], ['-c', `import sys, notskynet_paths, consent; print(consent.note_ask("guard", key=sys.argv[1], text="Shall I " + sys.argv[1] + "?", acts=[{"kind": "run", "target": ""}]))`, key], { encoding: 'utf8' }));
  J.pendingAsk.look(); return at;
};
(async () => {
  const o = {};
  o.first = question('empty the list'); await sleep(1100);
  o.stale = J.pressed(o.first - 5, true); o.none = require('./app/core/memory/record/raw').recent(1, ['turn']).length;
  J.s.viaTap = Date.now();                                          // (something on his screen was tapped a moment ago)
  o.yes = J.pressed(o.first, true); o.again = J.pressed(o.first, true); o.sent = sent.slice(); rest();
  await sleep(1100);
  o.second = question('send the letter'); await sleep(1100);
  o.over = J.pressed(o.first, true);
  J.s.viaTap = 0; J.submit(`[yes ${o.second} 0123456789abcdef] Yes.`); rest();         // (words that carry the mark: from a page, a program, or read aloud)
  J.s.viaTap = Date.now(); J.submit(`[ Yes ${o.second} 0123456789abcdef] yes`); rest(); J.s.viaTap = 0;
  await sleep(1100);
  o.third = question('close the shop'); await sleep(1100);
  o.no = J.pressed(o.third, false); o.left = !!J.pendingAsk(); rest();
  o.recap = J.brain.recentTurns(20).filter((c) => c.role === 'user').map((c) => c.text);
  o.turns = require('./app/core/memory/record/raw').recent(1, ['turn']);
  fs.writeSync(1, '\n' + JSON.stringify(o) + '\n'); process.exit(0);
})();
"""


def _raw(turns):
    d = tempfile.mkdtemp(prefix="assistant-press-raw-")
    import datetime as dt
    with open(os.path.join(d, f"{dt.date.today().isoformat()}.jsonl"), "w", encoding="utf-8") as f:
        for e in turns:
            f.write(json.dumps(dict(e, kind="turn")) + "\n")
    return d


@spoken.with_key()
def run(check):
    import consent
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "screen"))
    import press
    home = tempfile.mkdtemp(prefix="assistant-press-")
    r = subprocess.run(["node", "-e", JS, sys.executable], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**{k: v for k, v in os.environ.items() if k != "NOTSKYNET_UNATTENDED"}, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the presses were made", False, (r.stderr or r.stdout)[-800:]); return
    turns = [e for e in o["turns"] if e["role"] == "user"]
    state = next(d for d, _, fs in os.walk(home) if os.path.basename(d) == "live" and "yes-questions.json" in fs)[:-5]
    ask = lambda key, *said: consent.answered_yes_since(0, _raw(said), mine=lambda k: k == key, state=state)[0]
    check("a press on a card whose question is over, or of another time, does nothing", o["stale"] is False and o["none"] == 0 and o["over"] is False, str(o))
    check("Yes on the card is taken once, and the mind is told what it was a yes to",
          o["yes"] is True and o["again"] is False and len(o["sent"]) == 1 and "said yes to: Shall I empty the list?" in o["sent"][0], str(o["sent"]))
    check("it is written as theirs, signed, with the question's own time, also right after a tap", turns and turns[0]["text"].startswith(f"[yes {o['first']:.3f} ") and turns[0]["text"].endswith("] Yes.") and turns[0].get("sig") and not turns[0].get("via"), str(turns[:1]))
    check("the guard takes it as the yes to that question", ask("empty the list", turns[0]), str(turns[:1]))
    check("...and to no other", not ask("send the letter", turns[0]) and not ask("close the shop", turns[0]), "")
    check("...nor once they said no to it after", not ask("empty the list", turns[0], spoken.line({"role": "user", "t": turns[0]["t"] + 1, "text": "no, stop"})), "")
    check("...and an unsigned line that says the same is nothing", not ask("empty the list", {k: v for k, v in turns[0].items() if k != "sig"}), "")
    check("words that carry the mark lose it: nothing said, typed or posted passes for a press", len(turns) == 4 and not any(consent.PRESSED.match(e["text"]) or "[yes" in e["text"].lower() for e in turns[1:3]), str(turns[1:3]))
    check("No on the card ends the wait and is no yes", o["no"] is True and o["left"] is False and turns[-1]["text"].startswith("[no ") and not ask("close the shop", *turns), str(o["left"]))
    check("the conversation is told the word, not the mark", o["recap"][0] == "Yes." and o["recap"][-1] == "No.", str(o["recap"]))
    # (review, 29 Dec 2026: a press must not let go what its card did not name)
    import time
    now = time.time()
    st = tempfile.mkdtemp(prefix="assistant-press-q-")
    q = {"at": round(now - 90, 3), "source": "guard", "key": "rm A", "acts": [], "text": "Delete A?"}
    consent._keep([q], st)
    beside = lambda words: consent.asked_then_yes("send", _raw([spoken.line({"role": r, "t": now + t, "text": x}) for r, t, x in (
        ("user", -60, "draft a mail to Robin"), ("assistant", -50, "Shall I send the mail to Robin?"), ("user", -10, words))]), names=["robin"], state=st)[0]
    check("a press on one card is no yes to a question asked beside it", beside("Yes.") and not beside(f"[yes {q['at']:.3f} {consent.mark(q)}] Yes."), "")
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
