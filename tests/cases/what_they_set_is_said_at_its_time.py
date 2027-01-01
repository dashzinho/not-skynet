"""A warning they had set for twenty past ten at night was held by an hour that is only for what he brings up himself, without a word in
the log; and a reminder sounded seconds after they had said that it was done. What they set is said at its time, day or night, what is
held or never said stands in the log, and a reminder that falls due while they speak or are being answered waits a moment for it."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), EV = require('events');
const { mock } = require('node:test');
const root = process.argv[1], P = require(path.join(root, 'app/core/engine/settings/paths.js'));
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 10, 20, 22, 20).getTime() });
const { Nudger } = require(path.join(root, 'app/features/reminders/nudger.js'));
fs.mkdirSync(path.dirname(P.data('deadlines.json')), { recursive: true });
const at = (h, m) => mock.timers.setTime(new Date(2026, 10, 20, h, m).getTime()), sec = () => Date.now() / 1000;
const busy = (o) => fs.writeFileSync(P.data('activity.jsonl'), o ? JSON.stringify({ t: sec(), ...o }) + '\n' : '');
async function look(rows, o = {}) {
  fs.writeFileSync(P.data('deadlines.json'), JSON.stringify(rows.map((r) => ({ fired: [], ...r }))));
  const c = { said: [], opts: [], logs: [], here: true, open: false, ...o };
  const n = new Nudger({ say: (t, o) => { c.said.push(t); c.opts.push(o); return true; }, talking: () => !!c.talks, isSpeaking: () => false, isMuted: () => false, isThinking: () => true, midAnswer: () => c.open, present: () => c.here, company: () => !!c.guest, log: (m) => c.logs.push(m), cap: () => 3, checks: () => [], showPage() {}, unheard: () => 'night' });
  c.tick = () => n.tick(); await n.tick(); return c;
}
(async () => {
  const out = {}, due = (min) => sec() + min * 60;
  P.settingsFile = () => ({ runsOff: true });
  out.forty = (await look([{ text: 'Be at the ferry, then walk down to the kites', due: due(40), lead: [40, 15] }])).said;
  out.guest = (await look([{ text: 'The clinic about the results', due: due(40), lead: [40] }], { guest: true })).said;
  at(23, 5); out.late = (await look([{ text: 'Ferry', due: due(15), lead: [15] }])).said;
  at(3, 0); out.night = [(await look([{ text: 'Lamps', due: due(10), lead: [10], src: 'agenda' }], { here: false })).said.length, (await look([{ text: 'Lamps', due: due(10), lead: [10] }], { here: false })).said.length, (await look([{ text: 'Lamps', due: due(10), lead: [10], src: 'agenda' }])).said.length];
  // held by a film, and by an answer that is open: written down once, said when it is over, or in the last quarter of an hour all the same
  at(20, 0); busy({ fs: true, app: 'player' }); let c = await look([{ text: 'Choir', due: due(40), lead: [40] }]); await c.tick();
  const held = [c.said.length, c.logs.filter((l) => /^nudge held \(full screen in player\), .*Choir, 40 minutes ahead$/.test(l)).length]; at(20, 26); busy({ fs: true, app: 'player' }); await c.tick(); out.film = [...held, c.said];
  busy(null); at(20, 0); c = await look([{ text: 'Choir', due: due(40), lead: [40] }], { open: true }); const open = c.said.length; c.open = false; await c.tick(); out.open = [open, c.said.length];
  // they are speaking: it waits, and in the last two minutes it goes to the voice, which says it however long they talk
  c = await look([{ text: 'Choir', due: due(40), lead: [40] }], { talks: true }); const talked = [c.said.length, JSON.parse(fs.readFileSync(P.data('deadlines.json'), 'utf8'))[0].fired.length]; c.talks = false; await c.tick(); talked.push(c.said.length, c.opts[0].forThem);
  c = await look([{ text: 'Choir', due: due(2), lead: [2] }], { talks: true }); out.speaking = [...talked, c.said.length];
  // a call to the end: never said, and that is written down
  busy({ mic: 'phone' }); at(20, 30); c = await look([{ text: 'Choir', due: due(10), lead: [10] }]); at(20, 41); busy({ mic: 'phone' }); await c.tick(); out.never = [c.said.length, c.logs.filter((l) => /never said/.test(l)).length]; busy(null);

  // ---- reminders ----
  at(18, 0);
  const J = new EV(), said = [], logs = []; Object.assign(J, { P, s: { earState: 'standby' }, log: (m) => logs.push(m), isMuted: () => false, present: () => true, say: (t) => { said.push(t); return true; } });
  const f = P.data('reminders.json'), put = (l) => fs.writeFileSync(f, JSON.stringify(l)), left = () => JSON.parse(fs.readFileSync(f, 'utf8')).length;
  fs.writeFileSync(P.data('deadlines.json'), JSON.stringify([{ text: 'Meet Robin', due: sec() + 1800 }, { text: 'Regatta', due: sec() + 1800, src: 'agenda' }, { text: 'Far off', due: sec() + 9000 }]));
  require(path.join(root, 'app/features/reminders/reminders.js'))(J);
  const ask = (t, quiet) => { const r = { text: t, prefix: [], quiet }; J.emit('request:compose', r); return r.prefix.join(''); };
  put([{ due: sec() + 5, text: 'turn the oven off' }, { due: sec() + 5000, text: 'stretch' }]);
  out.told = [ask("right, oven's off"), ask('[a note]'), ask('x', true)];
  put([{ due: sec() + 5, text: 'take your pill', every: ['mon'] }]); out.often = ask('yep, taken it');
  put([{ due: sec() + 5, text: 'turn the oven off' }]);
  const said0 = () => { J.s.turnOpen = true; J.s.lastSubmit = Date.now(); };
  said0(); mock.timers.tick(14e3); const one = said.length; put([{ due: sec() + 5000, text: 'stretch' }]); J.s.turnOpen = false; J.emit('turn:end'); mock.timers.tick(20e3); out.done = [one, said.length];
  put([{ due: sec() + 1, text: 'call Clara' }]); said0(); mock.timers.tick(14e3); const two = said.length; J.s.turnOpen = false; J.emit('turn:end'); mock.timers.tick(600); out.after = [two, said.length, left()];
  mock.timers.tick(16e3 - Date.now() % 15e3); put([{ due: sec(), text: 'call Clara' }]); said0(); mock.timers.tick(14e3); const three = said.length; mock.timers.tick(2e3); out.long = [three, said.length];
  // the work goes on for minutes: a timer is not held by it
  J.s.lastSubmit = Date.now() - 60e3; put([{ due: sec(), text: 'the eggs' }]); mock.timers.tick(15e3); out.timer = [said.length, left()]; J.s.turnOpen = false;
  put([{ due: sec() + 5, text: 'take the pan off' }]); J.s.earState = 'listening'; mock.timers.tick(46e3); const four = [said.length, left()]; J.s.earState = 'standby'; J.emit('ear:state', 'standby'); mock.timers.tick(600); out.talking = [...four, said.length, left()];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(String(e && e.stack)); process.exit(1); });
"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1", "TZ": "UTC"})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the parts run", False, (r.stdout + r.stderr)[-900:]); return
    check("a warning they set for the late evening is said at its time, also in the middle of a talk, with the time in front", o["forty"] == ["Heads up. In 40 minutes: Be at the ferry, then walk down to the kites."], str(o["forty"]))
    check("with somebody else in the room it says that something starts, and not what", o["guest"] == ["Heads up. Something of yours starts in 40 minutes. Ask me what."], str(o["guest"]))
    check("...after eleven at night too", o["late"] == ["Heads up. In 15 minutes: Ferry."], str(o["late"]))
    check("at night with nobody there: what they told him is said into the room, what only stands in their calendar is not", o["night"] == [0, 1, 1], str(o["night"]))
    check("held by a film it stands in the log, once, and is said in the last quarter of an hour", o["film"] == [0, 1, ["Heads up. In 14 minutes: Choir."]], str(o["film"]))
    check("never into an answer that is open, and as soon as it is over", o["open"] == [0, 1], str(o["open"]))
    check("one that could never be said is written down too", o["never"] == [0, 1], str(o["never"]))
    t = o["told"]
    check("what is due soon goes with their words, theirs only and nothing from the calendar", '"turn the oven off" at 18:00 (remind.py); "Meet Robin" at 18:30 (nudge.py)' in t[0] and "stretch" not in t[0] and "Regatta" not in t[0] and "Far off" not in t[0] and t[1:] == ["", ""], str(t))
    check("a reminder due while they are answered waits for the end of it, and is not said when that took it off the list", o["done"] == [0, 0], str(o["done"]))
    check("...else it is said right after the answer, once, and is off the list", o["after"] == [0, 1, 0], str(o["after"]))
    check("...and a quarter of a minute after their words at most; a long piece of work holds nothing, it may be the eggs", o["long"] == [1, 2] and o["timer"] == [3, 0], str([o["long"], o["timer"]]))
    check("...and of one that repeats he is told so: done is not gone for good", "one that repeats (remind.py)" in o["often"] and 'done "text"' in o["often"], o["often"])
    check("a warning due while they speak is not marked as said: it comes when they are done; in the last two minutes it waits with the voice", o["speaking"] == [0, 0, 1, True, 1], str(o["speaking"]))
    check("due while they talk on for longer than a line is held: it stays in the file, and is said when they are done", o["talking"] == [3, 1, 4, 0], str(o["talking"]))
