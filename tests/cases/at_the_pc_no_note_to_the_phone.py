"""30 Dec 2026: notes to their phone, trimmed down. At the PC nothing goes there, muted and in quiet mode too, nor while a film or a
game fills the screen: it is on the screen, or it waits. What nobody asked for is three notes a day. A line that counts down is one
thing, told once and once more near its end. The assistant's own troubles never go there. All made up."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test'), root = process.argv[1], cp = require('child_process');
mock.timers.enable({ apis: ['Date'], now: new Date(2026, 11, 15, 9, 0).getTime() });
const sent = []; cp.execFile = (exe, a, o, cb) => { sent.push(a[a.length - 1]); cb(null, '{"ok": true}'); };
const dir = process.env.NOTSKYNET_HOME, P = require(path.join(root, 'app/core/engine/settings/paths')), idleF = P.data('idle.txt'); fs.mkdirSync(path.dirname(idleF), { recursive: true });
const idle = (s) => (s === null ? fs.rmSync(idleF, { force: true }) : fs.writeFileSync(idleF, String(s)));
let act = {}, muted = false, compose; const J = { P, settings: {}, log() {}, on: (e, f) => { if (e === 'request:compose') compose = f; }, isMuted: () => muted, L: { recentActivity: () => [act] }, abilities: { notifier: () => ['D:/made-up/note.py'] } };
require(path.join(root, 'app/features/presence/notify.js'))(J);
const out = {}, send = async (t, o) => { const n = sent.length, r = await J.notifyPhone(t, o); return [J.phoneAvailable(), r, sent.length - n]; };
const hint = () => { const req = { prefix: [] }; compose(req); return req.prefix.join(' ').includes('put it on their phone'); };
(async () => {
  idle(10); out.here = await send('one'); muted = true; out.hereMuted = await send('two', { again: true }); out.hintHere = hint();
  idle(null); out.unknown = await send('three', { again: true });
  idle(1200); act = { app: 'chrome', fs: true }; out.film = await send('four', { again: true }); act = { mic: 'phone' }; out.call = await send('four', { again: true }); out.must = [J.phoneAvailable(true), (await send('mine', { again: true, must: true }))[1]]; idle(3 * 3600); out.leftOpen = await send('five', { again: true });
  act = {}; idle(1200); out.hintAway = hint();
  out.own = []; for (const t of ['a', 'b', 'c', 'd']) out.own.push((await send(t))[1]); out.asked = [(await send('e', { again: true }))[1], (await send('f', { key: 'f' }))[1]];
  mock.timers.tick(24 * 3600e3); out.nextDay = (await send('d'))[1];
  // a check that counts down, every hour through a day
  const A = require(path.join(root, 'app/core/engine/plugs/abilities.js')), I = require(path.join(root, 'app/core/mind/intents.js'));
  let left = 10; I.runPy = (a, cb) => cb(null, /tide\.py/.test(a[0]) ? `The tide turns on Tuesday at 19:00, in ${left} hours. Bring boots.` : '');
  A.nudges = () => [{ name: 'tide', run: ['tide.py'], every: 30, hours: [0, 24], repeat: 20 }];
  const { Nudger } = require(path.join(root, 'app/features/reminders/nudger.js')), notes = [], shown = []; let here = false;
  const n = new Nudger({ say: () => !muted, isSpeaking: () => false, isMuted: () => muted, isThinking: () => false, log() {}, cap: () => 9, present: () => here, phoneOk: () => !here, phone: async (t) => { notes.push(t); return true; }, show: (t) => shown.push(t) });
  for (; left > 1; left--) { await n.tick(); mock.timers.tick(3600e3); }
  out.countdown = notes.filter((t) => /tide/.test(t)).length;
  // a deadline they set, at the PC and muted: on the screen, once a lead, and not on the phone
  here = true; notes.length = 0; mock.timers.setTime(new Date(2026, 11, 17, 10, 0).getTime());
  fs.writeFileSync(P.data('deadlines.json'), JSON.stringify([{ text: 'The call with the plumber', due: Date.now() / 1000 + 50 * 60, lead: [60] }]));
  await n.tick(); mock.timers.tick(60e3 * 3); await n.tick(); out.deadline = [shown.slice(), notes.length];
  // the same with a film on and nobody at the keys: the phone if there is one, the screen if not, never nothing
  here = false; notes.length = shown.length = 0; mock.timers.tick(3600e3);
  const dl = (t) => fs.writeFileSync(P.data('deadlines.json'), JSON.stringify([{ text: t, due: Date.now() / 1000 + 9 * 60, lead: [10] }]));
  dl('The ferry'); await n.tick(); out.film2 = [notes.length, shown.length]; mock.timers.tick(3600e3);
  n.h.phoneOk = () => false; dl('The bus'); await n.tick(); out.noPhone = [notes.length, shown.length];
  // a reminder, the same
  const told = [], J2 = { P, log() {}, isMuted: () => true, present: () => true, say: () => false, announce: (t, w, o) => told.push([t, o.phone, o.show]), phoneAvailable: () => false };
  let tick; const si = global.setInterval; global.setInterval = (f) => { tick = f; return { unref() {} }; };
  fs.writeFileSync(P.data('reminders.json'), JSON.stringify([{ due: Date.now() / 1000 - 5, text: 'water the plants' }]));
  require(path.join(root, 'app/features/reminders/reminders.js'))(J2); J2.reminders.tick(); J2.reminders.tick(); global.setInterval = si;
  out.reminder = [told, JSON.parse(fs.readFileSync(P.data('reminders.json'), 'utf8')).length];
  // the real keeper of what is not said: on the screen at once also in a call, once each time it comes, and what is for the PC only stays that after a restart
  const lines = [], mk = () => { const W = { P, L: J.L, s: { earState: 'standby' }, settings: {}, log() {}, isMuted: () => true, isSpeaking: () => false, present: () => true, say: () => false, emit: (e, x) => { if (e === 'reply') lines.push(x.text); } };
    require(path.join(root, 'app/features/presence/watch.js'))(W); return W; };
  let keepIt; global.setInterval = (f, ms) => { if (ms === 3000) keepIt = f; return { unref() {} }; };
  const W = mk(); act = { mic: 'phone' }; W.announce('Drink water', 'reminder', { phone: true, show: true }); W.announce('The disk is nearly full', 'disk'); out.once = lines.filter((l) => l === 'Drink water').length;
  W.watch.take(true); W.announce('Drink water', 'reminder', { phone: true, show: true }); out.again = lines.filter((l) => l === 'Drink water').length;
  W.watch.take(true); W.announce('The disk is nearly full', 'disk'); keepIt(); out.pc = JSON.parse(fs.readFileSync(P.data('watch-untold.json'), 'utf8')).pc;
  const W2 = mk(), sent2 = []; W2.present = () => false; W2.phoneAvailable = () => true; W2.notifyPhone = (t) => { sent2.push(t); return Promise.resolve(true); };
  W2.announce('A watch of theirs', 'watch', { phone: true }); mock.timers.tick(2 * 60e3); W2.watch.tick(); mock.timers.tick(2 * 60e3); W2.watch.tick(); out.afterRestart = sent2; global.setInterval = si;
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 700) })); process.exit(0); });
"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60, env=dict(os.environ, NOTSKYNET_HOME=home, PYTHONUTF8="1"))
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the notes run", False, (r.stderr or r.stdout)[-600:]); return
    if o.get("error"):
        check("the notes run", False, o["error"]); return
    no, yes = [False, False, 0], [True, True, 1]
    check("at the PC no note goes to the phone, muted or not, nor when it is not known where they are", o["here"] == no and o["hereMuted"] == no and o["unknown"] == no, str(o))
    check("a film or a game that fills the screen is at the PC too, for two hours", o["film"] == no and o["leftOpen"] == yes, str((o["film"], o["leftOpen"])))
    check("...and so is a call; their own reminder or deadline goes then, or it would be lost if they had gone out", o["call"] == no and o["must"] == [True, True], str((o["call"], o["must"])))
    check("a deadline during a film: on the phone, or on the screen when there is no phone, never nowhere", o["film2"] == [1, 0] and o["noPhone"] == [1, 1], str((o["film2"], o["noPhone"])))
    check("a reminder is on the screen at once in a call too, and again when the same one comes another time", o["once"] == 1 and o["again"] == 2, str((o["once"], o["again"])))
    check("what is for the PC only stays off the phone after a restart", o["pc"] == ["The disk is nearly full"] and o["afterRestart"] == ["A watch of theirs"], str((o["pc"], o["afterRestart"])))
    check("muted at the PC, the mind is not pointed at the phone; away it is", o["hintHere"] is False and o["hintAway"] is True, str((o["hintHere"], o["hintAway"])))
    check("what nobody asked for is three notes a day; what they asked for still goes", o["own"] == [True, True, True, False] and o["asked"] == [True, True] and o["nextDay"] is True, str(o))
    check("a line that counts down goes once, and once more near its end", o["countdown"] == 2, str(o["countdown"]))
    check("a deadline of theirs while they are muted at the PC is on the screen, once, and not on the phone", len(o["deadline"][0]) == 1 and "plumber" in o["deadline"][0][0] and o["deadline"][1] == 0, str(o["deadline"]))
    check("...and a reminder too: handed over once, to be shown and said when the voice is back", len(o["reminder"][0]) == 1 and "plants" in o["reminder"][0][0][0] and o["reminder"][0][0][1:] == [True, True] and o["reminder"] [1] == 0, str(o["reminder"]))
    rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    check("the app's own troubles never go to the phone", "notifyPhone" not in rd("app", "core", "engine", "run", "schedule.js") and rd("app", "core", "mind", "replies.js").count("notifyPhone(") == 1
          and "could not read what it needs \\(/.test(line)" in rd("app", "core", "mind", "replies.js"), "")
    check("what the PC reports is for the PC, unless it is asked to go to the phone", "opts.phone !== true" in rd("app", "features", "presence", "watch.js"), "")
