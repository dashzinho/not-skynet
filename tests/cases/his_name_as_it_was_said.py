"""27 Dec 2026: someone whose assistant is called Nova said "Nova, can you make it 3D?", the recogniser wrote just that,
and the conversation, the record and the screen were given "<default name>, can you make it 3D?". The ear swapped their
name for the product's default in everything it heard (engine/settings/paths.js, asDefault), for the sake of the built-in phrases;
and since the default had been changed no phrase knew it: "Nova, stop" stopped nothing.
Now the words go on as they were said, and only what compares them with a built-in phrase reads the name as "assistant".
Here the real ear.js and requests.js, with the listener's own lines fed in."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), { EventEmitter } = require('events');
const root = process.argv[1], cp = require('child_process');
let proc = null;
cp.spawn = () => { proc = new EventEmitter(); proc.stdout = new EventEmitter(); proc.stderr = new EventEmitter(); proc.stdin = { writable: true, write() {} }; proc.kill = () => {}; return proc; };
cp.execFile = (cmd, args, o, cb) => { const f = [o, cb].find((x) => typeof x === 'function'); if (f) f(null, ''); return new EventEmitter(); };
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
function hear(text, more = {}) {
  const hs = {}, c = { sent: [], rec: [], windows: [], heard: [], logs: [], local: [], cancelled: 0, hushed: 0 };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, EAR_KEYS: {}, TUNING: {}, settings: { front: false, wake: true },
    s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(String(m)), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, ...a) => { if (e === 'heard') c.heard.push(a[0]); if (e === 'cancelled') c.cancelled++; (hs[e] || []).slice().forEach((f) => f(...a)); },
    say: () => true, isSpeaking: () => false, isMuted: () => false, lastSayAt: () => 0, speechEndedAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {}, onMessage: () => {}, onConnect: () => {},
    healer: { incident: () => {}, note: () => {}, resting: () => 0 }, fx: () => {}, ttsWrite: () => {}, send: (m) => { if (m.e === 'text') c.windows.push(m.missed ? JSON.stringify(m) : m.text); }, harness: { interrupt: () => {} }, hush: () => { c.hushed++; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: (li, t) => c.local.push(t),
    turn: { silence: () => {}, currentTool: () => '', takeCutOff: () => '', hushed: () => {} },
    brain: { record: () => {}, recentTurns: () => [], logTurn: (role, t) => { if (role === 'user') c.rec.push(t); } } };
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  require(path.join(root, 'app/features/ears/ear.js'))(J);
  J.startEar();
  proc.stdout.emit('data', JSON.stringify({ e: 'text', text, trigger: 'followup', waited: 0.9, written: 0.1, sure: -0.3, ...more }) + '\n');
  return c;
}
const out = { d: P.product().assistant, known: ['Nova, wait', 'hey nova open my mail', 'yes, Nova.', 'what does a nova look like', 'play Bossa Nova', 'Novak called'].map((t) => (P.asKnown ? P.asKnown(t) : null)),
  opening: P.asKnown ? P.asKnown('Nova, type hello, Nova', true) : null, said: {} };
for (const t of JSON.parse(process.argv[2])) out.said[t] = hear(t);
const M = hear('did you hear me?', { missed: 'is the "ferry" on time' }); out.missed = M.sent; out.kept = JSON.stringify([M.logs, M.windows, M.rec]);
console.log('RESULT' + JSON.stringify(out));
process.exit(0);
"""


def run(check):
    def world(profile, says):
        with tempfile.TemporaryDirectory(prefix="assistant-said-", ignore_cleanup_errors=True) as home:
            os.makedirs(os.path.join(home, "config"))
            with open(os.path.join(home, "config", "profile.json"), "w", encoding="utf-8") as f:
                json.dump(profile, f)
            env = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG")}
            r = subprocess.run(["node", "-e", JS, ROOT, json.dumps(says)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=dict(env, NOTSKYNET_HOME=home), cwd=ROOT, timeout=60)
        line = next((x for x in r.stdout.splitlines() if x.startswith("RESULT")), "")
        return (json.loads(line[6:]), "") if line else ({"said": {}, "d": "?"}, (r.stderr or r.stdout)[-400:])

    ASKS = ["Nova, can you make it 3D?", "Hey Nova, is there a way to look at all the games I have installed?", "Is that the one I asked about, Nova?"]
    ORDERS = ["Nova, stop.", "Stop, Nova.", "Hey Nova, stop everything", "Nova, wait."]
    o, err = world({"assistant": "Nova"}, ASKS + ORDERS)
    said, d = o["said"], o["d"]
    for t in ASKS:
        c = said.get(t) or {}
        got = {k: c.get(k) for k in ("sent", "rec", "heard", "windows")}
        check(f"what they said reaches the conversation, the record and the screen with the name they said: {t[:30]}",
              all(len(v or []) == 1 and t in v[0] for v in got.values()), err or str(got)[:400])
    check("...and the product's default name is nowhere in it, nor in the log", said and not any(d in json.dumps(said[t]) for t in ASKS), err or d)
    check("a stop with the name before or after it stops", all((said.get(t) or {}).get("cancelled") == 1 and not said[t]["sent"] for t in ORDERS[:3]), err or str({t: (said.get(t) or {}).get("cancelled") for t in ORDERS}))
    check("...and a wait with it hushes, and is written as it was said", (said.get("Nova, wait.") or {}).get("hushed") == 1 and said["Nova, wait."]["rec"] == ["Nova, wait."], err or str(said.get("Nova, wait."))[:300])
    check("\"did you hear me?\" takes with it what the ears had let go just before, as no yes to anything", len(o.get("missed") or []) == 1 and "is the  ferry  on time" in o["missed"][0] and "no yes to anything" in o["missed"][0] and o["missed"][0].endswith("did you hear me?"), err or str(o.get("missed")))
    check("...and those words are in no log, no window and no record", "did you hear me?" in o.get("kept", "") and "ferry" not in o.get("kept", "ferry"), err or str(o.get("kept"))[:400])
    check("the built-in phrases read the name as the word they are written with, only where it addresses the assistant",
          o.get("known") == ["assistant, wait", "hey assistant open my mail", "yes, assistant.", "what does a nova look like", "play Bossa Nova", "Novak called"], str(o.get("known")))
    check("...and words to type keep their end", o.get("opening") == "assistant, type hello, Nova", str(o.get("opening")))
    o, err = world({}, [f"{d}, stop.", f"{d}, can you make it 3D?"])
    s = o["said"]
    check("nobody chose a name: the default one works the same", (s.get(f"{d}, stop.") or {}).get("cancelled") == 1
          and f"{d}, can you make it 3D?" in " ".join((s.get(f"{d}, can you make it 3D?") or {}).get("sent") or []), err or str(s)[:300])
