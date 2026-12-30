"""15 Dec 2026, a week of logs: 13 lines Assistant said without being asked, and for none of them had anything asked
whether he was in the room. What a routine found (TELL:), a watch that came true, "I missed ..." and "my login has
expired" were each said the moment they arose and counted as told; the login line had no night either, so a failure at
ten past three was spoken at ten past three. Here: one rule in front of all four (mind/replies.js, unheard). With him
away from the PC for a quarter of an hour (or at night, muted, in quiet mode) the line is not said: it is kept and goes
to his phone, as a line that could not be said always did, and is said when he is back, once. With him there, or when
he has just been talking from across the room, it is said as before."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test');
const root = process.argv[1];
const at = (h, m) => new Date(2026, 11, 15, h, m).getTime();
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: at(10, 0) });
const flush = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };
function make(o = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-room-'));
  const h = {}, said = [], logs = [], phone = [];
  const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: 0 },
    P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }), data: (...p) => path.join(dir, ...p), PRESENCE: path.join(root, 'app', 'features', 'presence'), REMINDERS: path.join(root, 'app', 'features', 'presence'), RUNS: path.join(root, 'app', 'features', 'presence'), EVOLVE: path.join(root, 'app', 'features', 'presence'), PY: 'python', ROOT: root, BRAIN: dir, CONFIG: dir, STATE: dir },
    log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); return true; }, isMuted: () => !!o.muted, isSpeaking: () => !!o.speaking, harness: { handleError: () => false }, lastRequest: () => ({}),
    isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null, healer: { incident: () => {} },
    abilities: { notifier: () => null }, sessionUp: () => true, sessionReady: () => true };
  J.L.isQuiet = () => !!o.quiet; J.L.busyNow = () => '';
  require(path.join(root, 'app/features/presence/notify.js'))(J);                  // J.present: from idle.txt, as in the app
  const idle = (s) => fs.writeFileSync(J.P.data('idle.txt'), String(s));
  idle(o.idle === undefined ? 10 : o.idle);
  J.phoneAvailable = () => o.phone !== false; J.notifyPhone = (t) => { phone.push(t); return Promise.resolve(true); };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  const routine = (name, text) => { h.request.forEach((f) => f({ text: `[Scheduled task "${name}", not asked just now.] ...`, quiet: true })); (h.harness || []).forEach((f) => f({ k: 'text', text, final: true })); (h.harness || []).forEach((f) => f({ k: 'end' })); };
  const next = () => { const req = { text: 'what time is it', prefix: [] }; (h['request:compose'] || []).forEach((f) => f(req)); if (req.prefix.length) return `beside: ${req.prefix.join(' ')}`; return [...J.turn.takeKept(), ...(J.schedule ? J.schedule.take() : []), ...(J.watch ? J.watch.take() : [])].join(' '); };
  const ledger = () => { try { return fs.readFileSync(J.P.data('unattended.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l).told); } catch { return []; } };
  return { J, said, logs, phone, routine, next, idle, ledger, dir };
}
const out = {};
const TELL = 'TELL: Your parcel is at the pickup point, collect it by Thursday.';
(async () => {
  // ---- what a routine found ----
  let A = make({ idle: 900 });
  A.routine('Parcel tracking', TELL);
  const keptThen = A.J.turn.kept().length;
  await flush();
  out.away = { said: A.said.length, kept: keptThen, phone: A.phone.length, ledger: A.ledger(), after: A.J.turn.kept().length, next: A.next(), why: A.logs.some((l) => /kept for a pause \(scheduled, away\)/.test(l)) };
  let B = make({ idle: 900, phone: false });
  B.routine('Parcel tracking', TELL);
  await flush();
  const p1 = B.next();
  out.awayNoPhone = { said: B.said.length, phone: B.phone.length, next: (p1.match(/pickup point/g) || []).length, again: B.next() };
  let C = make({ idle: 10 });
  C.routine('Parcel tracking', TELL);
  await flush();
  out.there = { said: C.said.filter((t) => /pickup point/.test(t)).length, all: C.said.length, kept: C.J.turn.kept().length, phone: C.phone.length, ledger: C.ledger() };
  let D = make({ idle: 900 });
  D.J.s.lastSubmit = Date.now() - 60e3;                                  // he asked something a minute ago, from across the room
  D.routine('Parcel tracking', TELL);
  await flush();
  out.talking = { said: D.said.length, phone: D.phone.length };
  let Sp = make({ speaking: true });                                      // he is saying something to them just now
  Sp.routine('Parcel tracking', TELL);
  await flush();
  out.speaking = { said: Sp.said.length, phone: Sp.phone.length, kept: Sp.J.turn.kept().length };
  // ---- "my login has expired": never at night, never into an empty room, said when he is back, once ----
  mock.timers.setTime(at(3, 10));
  let E = make({ idle: 10, phone: false });
  E.J.mindFailed('auth', false, '"Inbox watch" could not run');
  const night = E.said.length, waits = E.J.mindFailure.waiting().length;
  mock.timers.tick(20 * 60e3); await flush();
  const stillNight = E.said.length;
  E.J.mindFailed('auth', false);                                         // (the next routine fails the same way: nothing more)
  mock.timers.tick(3.5 * 3600e3); E.J.mindFailed('auth', false);
  const waitsLater = E.J.mindFailure.waiting().length;
  mock.timers.setTime(at(9, 0)); E.idle(900);
  mock.timers.tick(5 * 60e3); await flush();
  const morningAway = E.said.length;
  E.idle(5);
  mock.timers.tick(30e3);
  const passing = E.said.length;                                         // (half a minute at the PC is not yet "back")
  mock.timers.tick(60e3);
  const back = E.said.filter((t) => /login has expired/.test(t)).length;
  mock.timers.tick(30 * 60e3);
  E.J.mindFailed('auth', false);
  mock.timers.tick(5 * 60e3);
  out.login = { night, waits, stillNight, waitsLater, morningAway, passing, back, later: E.said.length, told: E.J.mindFailure.told('auth') > 0 };
  mock.timers.setTime(at(3, 10));
  let F = make({ idle: 10 });
  F.J.mindFailed('auth', true);
  F.J.mindFailed('request', false);
  out.asked = { said: F.said.filter((t) => /login has expired/.test(t)).length, all: F.said.length, waits: F.J.mindFailure.waiting().length };
  mock.timers.setTime(at(14, 0));
  let G = make({ idle: 900 });
  G.J.mindFailed('auth', false);
  const g0 = [G.said.length, G.phone.length];
  await flush();
  G.idle(5); mock.timers.tick(10 * 60e3); await flush();
  out.awayLogin = { then: g0, waits: G.J.mindFailure.waiting().length, said: G.said.length };
  let G2 = make({ idle: 10 });
  G2.J.mindFailed('auth', false);
  out.thereLogin = G2.said.length;
  // ---- a watch that came true, and what else was noticed ----
  let W = make({ idle: 900, phone: false });
  require(path.join(root, 'app/features/presence/watch.js'))(W.J);
  W.J.announce('The build has finished.', 'watch');
  const w0 = [W.said.length, W.J.watch.pending().length];
  mock.timers.tick(3 * 60e3);
  const w1 = W.said.length;
  W.idle(5); mock.timers.tick(15e3);
  const w2 = W.said.filter((t) => /build has finished/.test(t)).length;
  mock.timers.tick(60e3);
  out.watch = { away: w0, stillAway: w1, back: w2, later: W.said.length, pending: W.J.watch.pending().length, next: W.next() };
  let W2 = make({ idle: 900, phone: false });
  require(path.join(root, 'app/features/presence/watch.js'))(W2.J);
  W2.J.announce('The build has finished.', 'watch');
  const pn = W2.next();
  W2.idle(5); mock.timers.tick(60e3);
  out.watchNext = { next: (pn.match(/build has finished/g) || []).length, said: W2.said.length };
  // ---- "I missed ...", and the other things the schedule says by itself ----
  let S = make({ idle: 900 });
  fs.writeFileSync(S.J.P.data('schedule.json'), '{ not a list');
  require(path.join(root, 'app/core/engine/run/schedule.js'))(S.J);
  S.J.schedule.tick();
  const s0 = [S.said.length, S.J.schedule.pending().length, S.phone.length];
  await flush();
  out.schedule = { away: s0, afterPhone: S.J.schedule.pending().length, next: S.next() };
  let S2 = make({ idle: 900, phone: false });
  fs.writeFileSync(S2.J.P.data('schedule.json'), '{ not a list');
  require(path.join(root, 'app/core/engine/run/schedule.js'))(S2.J);
  S2.J.schedule.tick();
  // (restarted before he asked anything: it is still to be told)
  const S3 = make({ idle: 900, phone: false }); S3.J.P.data = S2.J.P.data;
  fs.writeFileSync(S2.J.P.data('schedule.json'), '[]');
  require(path.join(root, 'app/core/engine/run/schedule.js'))(S3.J);
  const p3 = S3.next();
  out.scheduleKept = { said: S2.said.length, next: (p3.match(/cannot be read/g) || []).length, again: S3.next() };
  let S4 = make({ idle: 10 });
  fs.writeFileSync(S4.J.P.data('schedule.json'), '{ not a list');
  require(path.join(root, 'app/core/engine/run/schedule.js'))(S4.J);
  S4.J.schedule.tick();
  out.scheduleThere = [S4.said.filter((t) => /cannot be read/.test(t)).length, S4.J.schedule.pending().length];
  // ---- the rule itself ----
  const { unheard } = require(path.join(root, 'app/core/mind/replies.js'));
  const j = (o) => make(o).J;
  mock.timers.setTime(at(14, 0));
  out.rule = [unheard(j({ idle: 10 })), unheard(j({ idle: 900 })), unheard(j({ idle: 10, muted: true })), unheard(j({ idle: 10, quiet: true }))];
  mock.timers.setTime(at(23, 30));
  const late = j({ idle: 10 }); late.s.lastSubmit = Date.now() - 10 * 60e3;
  out.rule.push(unheard(late), unheard(late, { late: true }));
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=90)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the four speakers run", False, (r.stderr or r.stdout)[-500:])
        return
    if o.get("error"):
        check("the four speakers run", False, o["error"])
        return
    a = o["away"]
    check("away from the PC for a quarter of an hour, what a routine found is not said to the empty room: kept, and on his phone",
          a["said"] == 0 and a["kept"] == 1 and a["phone"] == 1 and a["ledger"] == ["kept", "phone"] and a["why"], str(a))
    check("...and once it is on his phone it is not told again", a["after"] == 0 and a["next"] == "", str(a))
    n = o["awayNoPhone"]
    check("...with no phone to send it to, it waits for the queue, once", n["said"] == 0 and n["phone"] == 0 and n["next"] == 1 and n["again"] == "", str(n))
    t = o["there"]
    check("at the PC it is said, once, as before, and nothing is kept or sent", t == {"said": 1, "all": 1, "kept": 0, "phone": 0, "ledger": ["said"]}, str(t))
    check("someone who has just been talking to him from across the room is there too", o["talking"] == {"said": 1, "phone": 0}, str(o["talking"]))
    check("he is only talking to them: the line waits for the pause, and does not go to the phone as well", o["speaking"] == {"said": 0, "phone": 0, "kept": 1}, str(o["speaking"]))
    g = o["login"]
    check("a login that runs out at 03:10 is not announced at 03:10, however many routines fail after it: it waits, once",
          g["night"] == 0 and g["waits"] == 1 and g["stillNight"] == 0 and g["waitsLater"] == 1, str(g))
    check("...nor in the morning to an empty room, nor at a hand on the mouse in passing", g["morningAway"] == 0 and g["passing"] == 0, str(g))
    check("...it is said when he has been back for a minute, once, and not again for the same outage", g["back"] == 1 and g["later"] == 1 and g["told"], str(g))
    check("his own request at night still gets its line at once; a refused request nobody made leaves nothing for later", o["asked"] == {"said": 1, "all": 1, "waits": 0}, str(o["asked"]))
    check("away by day, the login line stays off his phone and waits for his return", o["awayLogin"] == {"then": [0, 0], "waits": 1, "said": 0}, str(o["awayLogin"]))
    check("at the PC by day it is said as before", o["thereLogin"] == 1, str(o["thereLogin"]))
    w = o["watch"]
    check("a watch that comes true with nobody there is not said: it waits", w["away"] == [0, 1] and w["stillAway"] == 0, str(w))
    check("...and is said when he is back, once, and then not told again", w["back"] == 1 and w["later"] == 1 and w["pending"] == 0 and w["next"] == "", str(w))
    check("...and a request that comes first carries nothing of it: it is said after that, once", o["watchNext"] == {"next": 0, "said": 1}, str(o["watchNext"]))
    s = o["schedule"]
    check("what the schedule has to say by itself is not said to an empty room either: kept, not on his phone, and told with his next request",
          s["away"] == [0, 1, 0] and s["afterPhone"] == 1 and "cannot be read" in s["next"], str(s))
    check("...kept across a restart when it could go nowhere, and told once", o["scheduleKept"]["said"] == 0 and o["scheduleKept"]["next"] == 1 and o["scheduleKept"]["again"] == "", str(o["scheduleKept"]))
    check("...and said at once when he is there", o["scheduleThere"] == [1, 0], str(o["scheduleThere"]))
    check("one rule: there, away, muted, quiet mode, night, and at night a line he is waiting for when he has just been talking",
          o["rule"] == ["", "away", "muted", "quiet", "night", ""], str(o["rule"]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    check("...and all four ask it", all("unheard(J" in src(*p) for p in (("app", "core", "mind", "replies.js"), ("app", "features", "presence", "watch.js"), ("app", "core", "engine", "run", "schedule.js"))), "")
