"""26 Dec 2026: "the one I talk to should be like a manager: talking with me, understanding what I want, then he delegates."
Three helpers at once, each on its own thing, and what they come to is told by itself when they are free: a result, the
end of a command that went on in the background, and above all a yes a helper needs, which used to wait behind "the disk
clean-up is ready, want to go through it now?" while the work stood still."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path'), fs = require('fs'), root = process.argv[1], out = {}, real = Date.now; let ahead = 0; Date.now = () => real() + ahead;
const L = require(path.join(root, 'app/core/engine/run/local.js')), P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const hs = {}, said = []; let lastSay = 0;
const J = { L, P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' }, log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
  say: (t) => { said.push(t); lastSay = Date.now(); return true; }, isSpeaking: () => false, isMuted: () => false, hasMain: () => true, present: () => true, lastSayAt: () => lastSay, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {},
  walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), pageTitle: () => '', brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} } };
const tr = path.join(process.env.NOTSKYNET_HOME, 'talk.jsonl'), sub = path.join(process.env.NOTSKYNET_HOME, 'talk', 'subagents'); fs.mkdirSync(sub, { recursive: true });
J.harness = { transcript: () => tr, handleError: () => false };
for (const m of ['helpers', 'replies', 'tray']) require(path.join(root, `app/core/mind/${m}.js`))(J);
const T = J.tray, H = J.helpers, task = (id, what, state) => J.emit('harness', { k: 'task', id, what, state });
const helper = (id, what, text) => { fs.writeFileSync(path.join(sub, `agent-${id}.meta.json`), JSON.stringify({ description: what, requestShape: 'background' }));
  fs.writeFileSync(path.join(sub, `agent-${id}.jsonl`), JSON.stringify({ type: 'assistant', timestamp: new Date(Date.now()).toISOString(), message: text ? { stop_reason: 'end_turn', content: [{ type: 'text', text }] } : { content: [{ type: 'tool_use', name: 'Read', input: {} }] } }) + '\n'); H.scan(); };
const report = (text) => { J.emit('harness', { k: 'text', text, final: true, id: `r${Math.random()}` }); J.emit('harness', { k: 'end' }); };
const free = () => { ahead += 40e3; T.tick(); return said.splice(0); };
const note = () => { const r = { text: 'hello', prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' ').includes('the most at once'); };
J.emit('harness', { k: 'end' });
helper('a', 'Flight comparison'); helper('b', 'Photo sorting'); out.two = note(); helper('c', 'Disk clean-up'); out.three = [note(), H.active().length];
// free: a helper's result and a command's end are said as they come
helper('a', 'Flight comparison', 'Done.'); report('The flight comparison is done: the morning one is cheapest.');
task('k', 'Copy the album', 'working'); task('k', 'Copy the album', 'done'); report('The album is copied.');
out.free = said.splice(0);
// busy: the yes a helper needs is put to them itself at the next pause, before a result that waits
const long = 'The photo sorting is finished and every picture now sits in a folder for its year, with the doubles kept in one of their own and nothing taken away from anywhere at all.';
const asks = 'The disk clean-up has gone through the old downloads and the unused installers, about forty gigabytes in all, and it stopped before the last step because that one cannot be undone. Shall I delete the old installers?';
J.emit('heard', 'and what is the weather'); helper('b', 'Photo sorting', 'Done.'); report(long); helper('c', 'Disk clean-up', 'Needs a yes.'); report(asks);
out.held = said.splice(0); out.yes = free(); out.left = T.list().map((i) => i.name); J.emit('heard', 'yes'); ahead += 60e3; out.then = free();
// what a scheduled task sent to the background is held to that task's rule, like its helpers
ahead += 200e3; J.emit('request', { quiet: true, raw: '[Scheduled task "tidy"] go', text: 'x' }); task('q', 'Tidy the cache', 'working'); J.emit('harness', { k: 'end' });
ahead += 20e3; task('q', 'Tidy the cache', 'done'); report('The cache is tidy.'); out.sched = said.splice(0);
// stopped by him: the last lines it was writing do not bring it back, a later one does
ahead += 200e3; helper('z', 'Hotel search'); const at = () => (H.list().find((h) => h.id === 'z') || {}).state;
J.emit('harness', { k: 'tool', name: 'TaskStop', input: { task_id: 'z' } }); out.stop = [at()];
const more = (ms) => { ahead += ms; const f = path.join(sub, 'agent-z.jsonl'); fs.appendFileSync(f, fs.readFileSync(f, 'utf8').split('\n')[0] + '\n'); const t = new Date(Date.now()); fs.utimesSync(f, t, t); H.scan(); out.stop.push(at()); };
more(3e3); more(60e3);
console.log(JSON.stringify(out)); process.exit(0);"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-mgr-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=60, env=dict(os.environ, NOTSKYNET_HOME=home, PYTHONUTF8="1"))
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stdout + r.stderr)[-700:]); return
    check("a third helper has room beside two; with three at work he is told that is the most", o["two"] is False and o["three"] == [True, 3], str([o["two"], o["three"]]))
    check("they are free: a helper's result and the end of a command are said by themselves", len(o["free"]) == 2 and "morning one" in o["free"][0] and "album is copied" in o["free"][1], str(o["free"]))
    check("they are busy: nothing is said over it", o["held"] == [], str(o["held"]))
    check("...and at the pause the yes a helper needs is asked itself, first, once", len(o["yes"]) == 1 and o["yes"][0].endswith("Shall I delete the old installers?") and o["left"] == ["Photo sorting"], str([o["yes"], o["left"]]))
    check("...then, once they have answered, the result that waited", len(o["then"]) == 1 and "photo sorting" in o["then"][0].lower(), str(o["then"]))
    check("a command a scheduled task left running is not announced", o["sched"] == [], str(o["sched"]))
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("he is told: one question before handing out what can be read two ways, what is being found out and never by whom, each request on its own",
          "understand first" in ins and "never a second" in ins and "say in one sentence what you are finding out" in ins and "Each new request is a job of its own" in ins)
    check("...and that a helper's step is asked about like any other, once", "A helper's step is asked the same way: it waits with `askctl.py wait`" in ins and "send that same helper a message to run" not in ins)
    check("one he stopped stays stopped while its last lines come in, and is alive again when it goes on later", o["stop"] == ["stopped", "stopped", "working"], str(o["stop"]))
