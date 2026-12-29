"""27 Dec 2026: he was mending two things in himself while a film was on. Notes on how far that was ("waiting its turn to
go in", "the full check is running once more") were kept as finished results, one of them under the words of a shell
command, and twice he asked "Which one shall I open?": "those are fixes, those are not something for me to open".
Now: with something still at work a halfway note is not a result (mind/tray.js); a short report with no page is told at
the next pause, not asked about; a command's own text is never a name (mind/helpers.js)."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
(async () => {
  const out = {}; let away = true, speaking = false;
  const hs = {}, said = [], logs = [], routes = {};
  let helpers = [];
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { said.push(t); return true; }, isSpeaking: () => speaking, isMuted: () => false, present: () => true,
    lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: (p, f) => { routes[p] = f; },
    walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), harness: null,
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: (id) => ({ 'inbox.html': 'Inbox overview' }[id] || ''), pageNarrated: () => false,
    takeHeldAlone: () => [], holdPages: () => {}, presentPage: () => true,
    helpers: { scan: () => {}, list: () => helpers },
    explore: { active: () => false, page: () => null, busy: () => false, spokeLast: () => false, claim: () => null, follow: () => false } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  const T = J.tray;
  const report = (text) => { J.emit('harness', { k: 'text', text, final: true, id: `r${Date.now()}${Math.random()}` }); J.emit('harness', { k: 'end' }); };
  const names = () => T.list().map((i) => i.name);
  const call = (q) => new Promise((done) => { const res = { writeHead: () => res, end: (t) => done(String(t || '')) }; routes['/queue']({}, res, new URL('http://x/queue?' + q)); });
  J.emit('harness', { k: 'end' });

  J.L.busyNow = () => away;                                      // (a film is on)
  const finish = { id: 'c1', what: 'a long command', command: true, state: 'working', lastAt: Date.now() };
  const note = (text) => { J.emit('heard', 'x'); report(text); };
  // ---- the four notes of that evening, with the check still running ----
  helpers = [finish, { id: 'h1', what: 'Rewriting the two fixes', state: 'done', lastAt: Date.now() }];
  for (const t of ['Halfway there: the episode option is in, tried only on a pretend page, and docking is still in the self-test.', 'The docking fix passed its self-test and is just waiting its turn to go in.',
    'Docking is still waiting on one timing test before it can go in.', 'The timing test passed on its own, so the full check is running once more.']) note(t);
  out.half = [names(), logs.filter((l) => /halfway/.test(l)).length];
  const req = { text: 'x', raw: 'x', prefix: [] }; J.emit('request:compose', req);
  out.told = [req.prefix.filter((p) => /^\[Not said to/.test(p)).length, req.prefix.some((p) => p.includes('running once more'))];
  const again = { text: 'x', raw: 'x', prefix: [] }; J.emit('request:compose', again); out.toldOnce = again.prefix.filter((p) => /^\[Not said to/.test(p)).length;
  // ---- a result beside something that still runs keeps the result; a question of his is never dropped ----
  note('The clean-up fix is in and passed the full self-test. The docking one is still running.');
  out.mixed = T.list().map((i) => i.text);
  await call('do=drop&n=all');
  note('The check is still running. Shall I stop it?');
  out.asks = names().length;
  await call('do=drop&n=all');
  // ---- nothing at work: the same words are what it came to ----
  helpers = [{ id: 'h2', what: 'Parcel check', state: 'done', lastAt: Date.now() }];
  note('The parcel is still waiting at the depot.');
  out.idle = names();
  await call('do=drop&n=all');
  // ---- two ends wait, the film is over: each is told, nothing is asked ----
  helpers = [{ id: 'a', what: 'Clean-up fix', state: 'done', lastAt: Date.now() }]; note('The clean-up fix is in and passed the full self-test.');
  helpers = [{ id: 'b', what: 'a long command', command: true, state: 'done', lastAt: Date.now() }]; note('Docking is in too, and works after the next restart.');
  out.names = names();
  const now = Date.now; Date.now = () => now() + 5 * 60e3;        // (long after they last spoke)
  J.s.turnOpen = false; said.length = 0; away = false;
  T.tick(); const one = names().length; Date.now = () => now() + 6 * 60e3; T.tick();
  out.end = [one, names().length, said.filter((s) => /\?\s*$/.test(s)), logs.filter((l) => /^queue: (?:offered|presenting)/.test(l)).length, logs.some((l) => /^queue: offered/.test(l))];
  // ---- a command's own text is no name ----
  const K = { hs: {}, l: [] };
  const J2 = { ...J, log: () => {}, on: (e, f) => { (K.hs[e] = K.hs[e] || []).push(f); }, emit: () => {}, route: () => {}, helpers: null };
  require(path.join(root, 'app/core/mind/helpers.js'))(J2);
  for (const [id, what] of [['1', "cd D:/made-up/state; ls state 2>&1 | head"], ['2', "& D:/made-up/python.exe change.py finish x"], ['3', 'Fetch a year of prices']]) (K.hs.harness || []).forEach((f) => f({ k: 'task', id, what, state: 'working' }));
  out.cmd = J2.helpers.list().map((h) => h.what).sort();
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    env = dict(os.environ, NOTSKYNET_HOME=tempfile.mkdtemp(prefix="told-"))
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=90, cwd=ROOT, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert not o.get("error"), o["error"]
    except Exception as e:
        check("the queue runs", False, (str(e) + r.stdout + r.stderr)[-600:])
        return
    check("the four halfway notes of that evening are not results while the work still runs", o["half"] == [[], 4], str(o["half"]))
    check("...and the mind is told once that they were not said", o["told"] == [1, True] and o["toldOnce"] == 0, str([o["told"], o["toldOnce"]]))
    check("a result beside something that still runs is kept, without the part that runs", o["mixed"] == ["The clean-up fix is in and passed the full self-test."], str(o["mixed"]))
    check("a question of his is never dropped", o["asks"] == 1, str(o["asks"]))
    check("with nothing at work the same words are a result", o["idle"] == ["Parcel check"], str(o["idle"]))
    check("a command is not a name", o["names"] == ["Clean-up fix", "Something I finished"] and o["cmd"] == ["Fetch a year of prices", "a long command", "a long command"], str([o["names"], o["cmd"]]))
    check("two short results with no page are told one after the other, and nothing is asked", o["end"][:3] == [1, 0, []] and o["end"][4] is False, str(o["end"]))
