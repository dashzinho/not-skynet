"""Coming in to him: his first words belong together (features/presence/presence.js), he gets ready when they sit down at the PC
(engine/run/idle.js), and they can tell when he is all there, by the core of the brain (screen/desktop.js) and once in his own voice
after a real rest (features/presence/cues.js)."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const fs = require('fs'), os = require('os'), path = require('path'), EV = require('events');
const R = process.argv[1], out = {}, real = Date.now; let now = 1e12; Date.now = () => now;
const every = [], later = []; global.setInterval = (f, ms) => { every.push({ f, ms, at: now }); return { unref() {} }; }; global.clearInterval = () => {};
global.setTimeout = (f, ms) => { later.push({ f, at: now + (ms || 0) }); return { unref() {} }; };
const go = (ms) => { const end = now + ms; while (now < end) { now += 500; for (const t of later.splice(0)) (t.at <= now ? t.f() : later.push(t)); for (const e of every) if (now - e.at >= e.ms) { e.at = now; e.f(); } } };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'welcome-')), idle = (s) => fs.writeFileSync(path.join(tmp, 'idle.txt'), String(s));
function make(which) {
  every.length = later.length = 0; const J = new EV(), said = [], told = []; J.setMaxListeners(99);
  Object.assign(J, { said, told, P: { data: (f) => path.join(tmp, f) }, settings: { idleAfter: 15 }, s: { earState: 'standby' }, L: { isQuiet: () => false }, log() {}, isMuted: () => false, isSpeaking: () => false,
    tellEar() {}, ttsWrite: (m) => told.push(m), say: (t) => said.push(t), v: 'ready', running: { get: () => ({ voice: { state: J.v } }) }, sessionReady: () => true, ear: { ready: true }, speechEndedAt: () => J.ended || 0 });
  J.P.title = () => which.includes('cues') && J.boss || '';
  require(path.join(R, which))(J); return J;
}
{ const run = (o = {}) => { idle(5); const J = make('app/core/engine/run/idle.js'); let back = 0; J.on('returned', () => back++); go(17 * 60e3); const rests = J.idleMode.on(); if (o.game) J.emit('pc:resources', { playing: 'kite.exe' }); idle(o.away || 1200); go(6000); idle(3); go(6000); const up = !J.idleMode.on(); go(4 * 60e3); return { rests, back, up, again: J.idleMode.on() }; };
  out.back = run(); out.game = run({ game: true }); out.short = run({ away: 200 }); }
{ const run = (rest, load) => { const J = make('app/features/presence/cues.js'); J.emit('heard'); go(rest); J.v = 'loading'; J.emit('addressed'); go(1000); J.emit('heard'); go(load); J.v = 'ready'; go(3000); return J.said; };
  out.rested = run(30 * 60e3, 30e3); out.minute = run(2 * 60e3, 30e3); out.quick = run(30 * 60e3, 3000);
  const J = make('app/features/presence/cues.js'); J.v = 'loading'; J.emit('addressed'); go(30e3); J.v = 'ready'; J.s.turnOpen = true; go(5000); out.busy = [...J.said]; J.s.turnOpen = false; go(1000); out.then = J.said;
  J.v = 'ready'; J.boss = 'boss'; out.hello = J.awakeLine(); J.v = 'loading'; out.hello2 = J.awakeLine(); }
{ const J = make('app/features/presence/cues.js'); J.v = 'loading'; J.emit('addressed'); go(30e3); J.v = 'ready'; J.ended = now; J.emit('asked'); go(15e3); out.question = [...J.said]; go(8e3); out.after = J.said; }
{ idle(5); const J = make('app/core/engine/run/idle.js'); let back = 0; J.on('returned', () => back++); go(17 * 60e3); now += 8 * 3600e3; go(6000); out.slept = [back, J.idleMode.on()]; }
fs.rmSync(tmp, { recursive: true, force: true });
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the parts run", False, (r.stderr or r.stdout)[-500:])
        return
    check("back at the PC after a while: he gets ready before he is called, and rests again when he is not", o["back"] == {"rests": True, "back": 1, "up": True, "again": True}, str(o["back"]))
    check("...not with a game open, and not after a few minutes", not o["game"]["back"] and not o["game"]["up"] and not o["short"]["back"], str([o["game"], o["short"]]))
    check("called after a real rest while his voice loads, he says once that he is all there", o["rested"] == ["I'm fully awake."], str(o["rested"]))
    check("...not after a minute, nor for a load nobody noticed", o["minute"] == [] and o["quick"] == [], str([o["minute"], o["quick"]]))
    check("...and never into an answer: when it is over", o["busy"] == [] and o["then"] == ["I'm fully awake."], str([o["busy"], o["then"]]))
    js = r"""const src = require('fs').readFileSync(process.argv[1] + '/app/features/presence/presence.js', 'utf8'), a = src.indexOf('const opens ='), b = src.indexOf('// what the brain did by itself is told once');
const HOME = new Function('span', src.slice(a, b) + '; return HOME;')(() => '3 hours');
console.log(JSON.stringify([HOME(200, 'F'), HOME(0, 'F', 'said'), HOME(0, 'F', 'asked'), HOME(0, 'F', 'late'), HOME(0, 'F', 'said', true, 'how are you')].map((t) => [/this first turn opens it/.test(t), /ONE thing now/.test(t), /undefined|\$\{/.test(t), t.endsWith(']\nF\n')])));"""
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=30)
    got = json.loads(r.stdout) if r.stdout.strip() else r.stderr[-400:]
    yes, no = [True, False, False, True], [False, True, False, True]
    check("his first words when they come in or wake him are an opening; asked what is new, he answers that, and what waited for their request is one thing", got == [yes, yes, no, no, no], str(got))
    check("ready before he was called, his hello has it, with how they like to be addressed", o["hello"] == "I'm fully awake, boss." and o["hello2"] == "", str([o["hello"], o["hello2"]]))
    check("...and it never takes the place of their answer to a question of his", o["question"] == [] and o["after"] == ["I'm fully awake."], str([o["question"], o["after"]]))
    check("a PC that was put to sleep counts as away", o["slept"] == [1, False], str(o["slept"]))
    js = "const L = require(process.argv[1] + '/app/features/voice/phrasing.js'), t = 'You are in the kite regatta, start number fourteen, so well done, that tail was worth all the fuss. Robin also wants to know whether you are bringing the big one on Saturday, they leave at nine. Shall I say yes?'; console.log(JSON.stringify([55, 45, true].map((unasked) => L.shorten(t, '', 900, { unasked }) === t)));"
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("the opening is heard whole, and so is a thing told after it with their question; anything else by itself is as short as ever", r.stdout.strip() == "[true,true,false]", (r.stdout + r.stderr)[-300:])
    js = "const L = require(process.argv[1] + '/app/features/voice/phrasing.js'), t = 'The ferry to Bergen is running again tomorrow morning, after four days in the harbour with a broken pump. I would still take the early one, because that captain has been wrong twice this week already.'; console.log(JSON.stringify([45, true].map((unasked) => L.shorten(t, '', 900, { unasked }) === t)));"
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("...but the sentence with what he makes of it is not cut off", r.stdout.strip() == "[true,false]", (r.stdout + r.stderr)[-300:])
    page = open(os.path.join(ROOT, "app", "features", "screen", "os", "web", "assistant.js"), encoding="utf-8").read()
    check("his screen shows it without a word", "still loading" not in page and "ully awake" not in page, "")
