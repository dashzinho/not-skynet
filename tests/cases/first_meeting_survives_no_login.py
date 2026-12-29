"""15 Dec 2026: on a fresh install Assistant introduces himself once (the first-awakening skill), and the mark that he
has done so (first-awakening.done) was written BEFORE the request was sent. With a Claude login that had run out,
or none yet, that turn failed, the mark stayed, and the person never met him: no later start tried again. The mark is
written when that turn was really answered; a turn that failed is tried again at the next start, not again and again
in the same run."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), path = require('path'), ROOT = process.argv[1], H = process.argv[2];
const BRAIN = path.join(H, 'brain'), CONFIG = path.join(H, 'config');
for (const d of [BRAIN, CONFIG]) fs.mkdirSync(d, { recursive: true });
fs.writeFileSync(path.join(CONFIG, 'profile.json'), JSON.stringify({ name: '', city: '' }));
const realTimeout = setTimeout;
global.setTimeout = (f) => setImmediate(f);                       // (the forty seconds after a start, at once)
const MARK = path.join(H, 'first-awakening.done');
// one start of the app: boot, then what the harness answers to the introduction
function start(answer) {
  const handlers = {}, sent = [], logs = [];
  const base = { settings: {}, s: { turnOpen: false, thinking: false, earState: 'standby' }, bootAt: Date.now() - 60000,
    P: { ROOT, BRAIN, CONFIG, data: (n) => path.join(H, n), profile: () => JSON.parse(fs.readFileSync(path.join(CONFIG, 'profile.json'), 'utf8')) },
    log: (m) => logs.push(m), on: (e, f) => { (handlers[e] = handlers[e] || []).push(f); }, isSpeaking: () => false, sessionUp: () => true, sessionReady: () => true,
    ear: {}, tts: {}, browserExists: () => true, instanceProblems: () => [], showNow: () => {}, sendRequest: (t) => sent.push(t) };
  const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
  const emit = (e, a) => (handlers[e] || []).forEach((f) => f(a));
  require(ROOT + '/app/features/presence/awaken.js')(J);
  emit('boot');
  return new Promise((res) => realTimeout(() => {
    const r = { sent: sent.length, first: /^\[First awakening/.test(sent[0] || ''), markAtSend: fs.existsSync(MARK) };
    if (sent.length) answer(emit);
    r.mark = fs.existsSync(MARK);
    emit('boot');                                                   // (nothing starts it a second time in the same run)
    realTimeout(() => { r.sentAfter = sent.length; r.logs = logs.filter((l) => /first awakening/.test(l)); res(r); }, 150);
  }, 150));
}
(async () => {
  const out = {};
  out.expired = await start((emit) => { emit('harness', { k: 'user' }); emit('harness', { k: 'text', text: 'Not logged in. Please run /login', err: 'auth', final: true }); emit('harness', { k: 'end' }); emit('turn:end'); });
  out.apiError = await start((emit) => { emit('harness', { k: 'user' }); emit('harness', { k: 'text', text: 'API Error: 401 authentication_error', final: true }); emit('harness', { k: 'end' }); emit('turn:end'); });
  out.lost = await start((emit) => { emit('harness', { k: 'user' }); emit('session:lost'); });
  out.silent = await start((emit) => { emit('harness', { k: 'user' }); emit('harness', { k: 'end' }); emit('turn:end'); });
  out.answered = await start((emit) => { emit('harness', { k: 'user' }); emit('harness', { k: 'tool', name: 'Skill', input: {} }); emit('harness', { k: 'text', text: 'Hello. I am Assistant.', partial: true });
    emit('harness', { k: 'text', text: 'Hello. I am Assistant, and I live on this PC. What should I call you?', final: true }); emit('harness', { k: 'end' }); emit('turn:end'); });
  out.after = await start(() => {});
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    h = tempfile.mkdtemp(prefix="assistant-first-")
    r = subprocess.run(["node", "-e", JS, ROOT, h], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the first meeting ran", False, (r.stderr or r.stdout)[-400:]); return
    e = o["expired"]
    check("on a fresh install he introduces himself once the start has settled", e["sent"] == 1 and e["first"], str(e))
    check("the mark that he has done so is not written before the request is sent", not e["markAtSend"], str(e))
    check("a login that has run out: the introduction is not marked as done", not e["mark"], str(e))
    check("...it is not tried again in the same run, and the log says it waits for the next start", e["sentAfter"] == 1 and any("next start" in l for l in e["logs"]), str(e))
    for k, what in (("apiError", "an API error for an answer"), ("lost", "a session that ended under it"), ("silent", "a turn that ended without a word")):
        check(f"...the next start tries again, and {what} leaves it for the one after", o[k]["sent"] == 1 and o[k]["first"] and not o[k]["mark"] and o[k]["sentAfter"] == 1, str(o[k]))
    a = o["answered"]
    check("once the turn is really answered, the mark is written", a["sent"] == 1 and a["mark"], str(a))
    check("...and no later start introduces him again", o["after"]["sent"] == 0, str(o["after"]))
