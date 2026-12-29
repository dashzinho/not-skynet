"""14 Dec 2026, security review of the scoped "stop" of the same day (a background job at work for more than a minute,
not started by what is stopped, carries on): his own voice counted as "something else to stop", so a job that had run
for five minutes survived a "stop" said while he was only offering something from the queue, with nothing being worked
on or answered; and whenever a job or a helper was spared, nothing was said of it: "stop" was answered with silence
while work he may have meant to end went on. Now his voice counts only when it is an answer being said; with nothing
else there to stop, the word is meant for the job, which ends; and when a stop spares something he says so, once,
after the hush, with the way to end it too. The rule of 9 Dec (a bare "stop" over his voice, with only helpers long
at work, stops the answer and leaves them) is as it was, and now says which it left. "Stop talking" says nothing."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const killed = [];
require('child_process').execFile = (cmd, args, cb) => { killed.push(args[args.length - 1]); if (cb) cb(null); };   // (taskkill: nothing is killed here)
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function world() {
  const hs = {};
  const c = { said: [], logs: [], sent: [], speaking: false, lastSay: 0, lastEnd: '', helpers: [], hushed: 0, order: [] };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: { front: false }, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t, o) => { c.said.push(t); c.order.push(['say', o && o.interrupt === false ? 'after' : 'over']); c.lastSay = Date.now(); c.lastEnd = t; return true; }, isSpeaking: () => c.speaking, isMuted: () => false,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd, route: () => {},
    walkthroughActive: () => false, send: () => {}, harness: { interrupt: () => {} }, hush: () => { c.hushed++; c.order.push(['hush']); c.speaking = false; },
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    helpers: { scan: () => {}, list: () => c.helpers, active: () => c.helpers.filter((h) => h.state === 'working') } };
  require(path.join(root, 'app/core/mind/requests.js'))(J);
  c.J = J;
  c.spared = () => c.said.filter((t) => /stop everything/i.test(t));
  return c;
}
const jd = P.data('jobs'); fs.mkdirSync(jd, { recursive: true });
const job = (name, pid, agoMs) => { const f = path.join(jd, `${name}.running`); fs.writeFileSync(f, String(pid)); const t = new Date(Date.now() - agoMs); fs.utimesSync(f, t, t); };
const left = () => fs.readdirSync(jd).filter((f) => f.endsWith('.running')).map((f) => f.replace('.running', '')).sort();
const clear = () => { for (const f of fs.readdirSync(jd)) fs.rmSync(path.join(jd, f), { force: true }); killed.length = 0; };
const OLD = 5 * 60e3;
(async () => {
  const out = {};
  // his voice alone (an offer of the queue, a line of the app's): the old job is what "stop" is said of
  let c = world(); clear(); job('backup', 4001, OLD);
  c.speaking = true; c.J.submit('stop');
  await sleep(1500);
  out.voiceOnly = [killed.slice(), left(), c.spared().length];
  // an answer is being made: the old job is spared, and he says so once, naming it, after the hush
  c = world(); clear(); job('backup', 4001, OLD);
  c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now() - 10e3; c.J.s.thinking = true;
  c.J.submit('stop');
  out.atOnce = c.spared().length;
  await sleep(1500);
  out.turn = [killed.slice(), left(), c.spared(), c.order.map((x) => x.join(':'))];
  // an answer is being said (the turn is over): spared too, and said
  c = world(); clear(); job('backup', 4001, OLD);
  c.J.emit('reply', { text: 'Here is what I found about the flights.', final: true }); c.lastSay = Date.now(); c.speaking = true;
  c.J.submit('stop');
  await sleep(1500);
  out.answer = [killed.slice(), left(), c.spared().length];
  // two spared: both named, in one line
  c = world(); clear(); job('backup', 4001, OLD); job('photo-sort', 4002, OLD);
  c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now() - 10e3; c.J.s.thinking = true;
  c.J.cancelJob();
  await sleep(1500);
  out.two = c.spared();
  // nothing spared: nothing said; "stop everything": nothing spared
  c = world(); clear(); job('just-now', 4003, 5e3);
  c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now() - 10e3; c.J.s.thinking = true;
  c.J.submit('stop');
  let d = world(); job('backup', 4001, OLD);
  d.J.s.turnOpen = true; d.J.s.turnOpenAt = Date.now() - 10e3; d.J.s.thinking = true;
  d.J.submit('stop everything');
  await sleep(1500);
  out.none = [c.spared().length, d.spared().length, left()];
  // 9 Dec: a bare "stop" over his voice with only a helper long at work: the answer stops, the helper stays, and is named
  c = world(); clear();
  c.helpers = [{ id: 'a', what: 'Flat search', state: 'working', started: Date.now() - OLD, lastAt: Date.now() }];
  c.speaking = true; c.J.submit('stop');
  await sleep(1500);
  out.helper = [c.sent.length, c.spared(), c.logs.includes('answer stopped (the background work carries on)')];
  // a helper long at work and an answer being made, through cancelJob: spared, named, and the mind is not asked
  c = world(); clear();
  c.helpers = [{ id: 'a', what: 'Flat search', state: 'working', started: Date.now() - OLD, lastAt: Date.now() }];
  c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now() - 10e3; c.J.s.thinking = true;
  c.J.submit('cancel that');
  await sleep(1500);
  out.helperTurn = [c.sent.length, c.spared()];
  // "stop talking": his voice only, and no line about what carries on
  c = world(); clear(); job('backup', 4001, OLD);
  c.helpers = [{ id: 'a', what: 'Flat search', state: 'working', started: Date.now() - OLD, lastAt: Date.now() }];
  c.speaking = true; c.J.submit('stop talking');
  await sleep(1500);
  out.quiet = [killed.length, left(), c.said.length];
  const PH = require(path.join(root, 'app/features/voice/phrases.json'));
  // (15 Dec 2026: the four other languages told him to say the English words. Each line names words of its own
  // language, and those words, said, end the job a plain stop spares.)
  const named = (x) => ((/\u00ab\s*([^\u00bb]+?)\s*\u00bb/.exec(x) || /Say (.+?) to end/.exec(x) || [])[1] || '');
  out.langs = [];
  for (const l of Object.keys(PH).filter((k) => k !== '_')) for (const x of (PH[l].spared || [''])) {
    const d = world(); clear(); job('backup', 4001, OLD);
    d.J.s.turnOpen = true; d.J.s.turnOpenAt = Date.now() - 10e3; d.J.s.thinking = true;
    d.J.submit(named(x) || 'nothing named');
    out.langs.push([l, named(x), x.includes('{what}'), killed.slice(), left()]);
  }
  const plain = (t) => { const d = world(); clear(); job('backup', 4001, OLD); d.J.s.turnOpen = true; d.J.s.turnOpenAt = Date.now() - 10e3; d.J.s.thinking = true; d.J.submit(t); return left().length; };
  out.notAll = ['para todo el mundo', 'compra tudo para tudo', 'ferma tutto il resto ma non questo', 'tout arr\u00eate', 'para tudo o que for preciso'].map(plain);
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-stop-spared-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stdout + r.stderr)[-400:])
        return
    if o.get("error"):
        check("the test ran", False, o["error"][:400])
        return
    check("\"stop\" over his voice alone, nothing being worked on or answered: the job long at work is what it is said of, and ends",
          o["voiceOnly"] == [["4001"], [], 0], str(o["voiceOnly"]))
    t = o["turn"]
    check("\"stop\" while an answer is being made: the job long at work carries on", t[0] == [] and t[1] == ["backup"], str(t[:2]))
    check("...and he says so once, naming it, with the way to end it too",
          len(t[2]) == 1 and "backup" in t[2][0] and "stop everything" in t[2][0] and t[2][0].startswith("Stopped."), str(t[2]))
    check("...after the hush, never over it", o["atOnce"] == 0 and t[3] == ["hush", "say:after"], str([o["atOnce"], t[3]]))
    check("an answer still being said when the turn is over is something to stop too: the job is spared, and said", o["answer"] == [[], ["backup"], 1], str(o["answer"]))
    check("two spared: one line, both named", len(o["two"]) == 1 and "backup" in o["two"][0] and "photo-sort" in o["two"][0], str(o["two"]))
    check("nothing spared, or \"stop everything\": no such line, and nothing left", o["none"] == [0, 0, []], str(o["none"]))
    h = o["helper"]
    check("9 Dec, as it was: a bare \"stop\" over his voice leaves a helper long at work, the mind is not asked to stop it",
          h[0] == 0 and h[2] is True, str(h))
    check("...and now he says which he left", len(h[1]) == 1 and "flat search" in h[1][0].lower(), str(h[1]))
    check("a helper long at work behind an answer being made: spared and named, the mind not asked", o["helperTurn"][0] == 0 and len(o["helperTurn"][1]) == 1 and "flat search" in o["helperTurn"][1][0].lower(), str(o["helperTurn"]))
    check("\"stop talking\" touches nothing and says nothing", o["quiet"] == [0, ["backup"], 0], str(o["quiet"]))
    check("the line exists in every language he can be answered in", sorted(l[0] for l in o["langs"]) == ["en", "es", "fr", "it", "pt"] and all(l[1] and l[2] for l in o["langs"]), str(o["langs"]))
    for lang, words, _, dead, still in o["langs"]:
        check(f"{lang}: the words its line tells him to say (\"{words}\") end the job a plain stop spared", dead == ["4001"] and still == [], f"{dead} {still}")
    check("...and they are that language's own words, not English ones", [l[1] for l in o["langs"] if l[0] != "en" and "stop everything" in l[1]] == [], str(o["langs"]))
    check("a sentence that only holds those words is not \"stop everything\"", o["notAll"] == [1] * 5, str(o["notAll"]))
