"""15 Dec 2026: a note to his phone could arrive twice. A reminder that had not reached him was handed to the notifier
again every minute (features/reminders/reminders.js), a watch every ten (features/presence/watch.js), and the notifier can say "no" when a
second try is wrong: it has taken the note and waits ("pending"), its limit for the day is reached ("cap"), or it was
still sending when its time ran out. Here, with a notifier that is a small script: a note that was taken is never sent
again; after the time limit the same line is not sent again by itself; after another failure it is tried again after
1, 5 and 15 minutes and then given up; after the cap nothing is tried until tomorrow."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAKE = r"""const fs = require('fs');
const [dir, ...text] = process.argv.slice(2);
fs.appendFileSync(dir + '/calls.txt', text.join(' ') + '\n');
const mode = fs.readFileSync(dir + '/mode.txt', 'utf8').trim();
if (mode === 'hang') setTimeout(() => {}, 20000);
else if (mode === 'crash') process.exit(3);
else { console.log('some chatter first'); console.log(mode); }
"""

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test');
const root = process.argv[1];
mock.timers.enable({ apis: ['Date'], now: new Date(2026, 11, 15, 10, 0).getTime() });
const min = (n) => mock.timers.tick(n * 60e3);
function make(mode) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-notify-'));
  fs.writeFileSync(path.join(dir, 'fake.js'), process.argv[2]);
  fs.writeFileSync(path.join(dir, 'calls.txt'), '');
  const set = (m) => fs.writeFileSync(path.join(dir, 'mode.txt'), typeof m === 'string' ? m : JSON.stringify(m));
  set(mode); fs.writeFileSync(path.join(dir, 'idle.txt'), '1200');       // (they are away: at the PC no note goes)
  const logs = [];
  const J = { P: { PY: process.execPath, data: (...p) => path.join(dir, ...p) }, settings: {}, log: (m) => logs.push(m), on: () => {},
    abilities: { notifier: () => [path.join(dir, 'fake.js'), dir] } };
  require(path.join(root, 'app/features/presence/notify.js'))(J, { timeoutMs: 700 });
  const calls = () => fs.readFileSync(path.join(dir, 'calls.txt'), 'utf8').split('\n').filter(Boolean);
  const send = (t) => J.notifyPhone(t, { again: true });
  return { J, logs, calls, send, set };
}
const out = {};
(async () => {
  // an ordinary failure: the callers ask every minute and more; it is tried after 1, 5 and 15 minutes, then given up
  let A = make({ ok: false, error: 'the phone is not reachable' });
  const seen = [], ask = async () => { const r = await A.send('Just reminding you to stretch.'); seen.push(A.calls().length); return r; };
  await ask();                       // 1st try
  mock.timers.tick(30e3); await ask(); // half a minute on: not yet
  mock.timers.tick(31e3); await ask(); // 2nd, a minute after the first
  min(1); await ask(); min(3); await ask();
  min(1.1); await ask();             // 3rd, five minutes after the second
  min(10); await ask();
  min(5.1); await ask();             // 4th, fifteen minutes after the third
  min(1); await ask(); min(60); await ask();
  const other = await A.send('Just a reminder: the parcel.');
  out.backoff = { seen, gaveUp: A.logs.filter((l) => /given up after 4 tries/.test(l)).length, otherLineTried: A.calls().length };
  // ...and one that works again after a failure goes, once
  let A2 = make({ ok: false, error: 'the phone is not reachable' });
  await A2.send('one'); A2.set({ ok: true }); min(1.1);
  const a2 = [await A2.send('one'), A2.calls().length];
  out.recovers = a2;
  // taken by the notifier, waiting: as good as sent, never again
  let B = make({ ok: false, pending: true, error: 'taken, waiting for him' });
  const b = [await B.send('note'), B.calls().length];
  let B2 = make({ ok: false, error: 'Taken, waiting. Do not send again.' });
  out.pending = { flag: b, words: [await B2.send('note'), B2.calls().length], log: B.logs.filter((l) => /waiting there, not sent again/.test(l)).length };
  // the day's cap: nothing more today, whatever the line; tomorrow again
  let C = make({ ok: false, cap: true, error: 'enough for today' });
  const c0 = await C.send('first');
  min(30); await C.send('first'); await C.send('second');
  const today = C.calls().length;
  C.set({ ok: true });
  min(23 * 60);                      // 09:30 the next day
  out.cap = { c0, today, tomorrow: await C.send('second'), calls: C.calls().length, log: C.logs.filter((l) => /until tomorrow/.test(l)).length };
  // stopped by the time limit while sending: it may have gone, so the same line is not sent again by itself
  let D = make('hang');
  const d0 = await D.send('slow one');
  D.set({ ok: true });
  min(2); const d1 = await D.send('slow one'); min(30); const d2 = await D.send('slow one');
  out.timeout = { answers: [d0, d1, d2], calls: D.calls().length, log: D.logs.filter((l) => /may or may not be on his phone/.test(l)).length, otherGoes: await D.send('another') };
  // they are in that app themselves (a call): no try is counted, nothing is tried for five minutes, then it goes
  let H = make({ ok: false, error: 'WhatsApp is in use (a call is on), so nothing was sent' });
  const h = [];
  for (let i = 0; i < 6; i++) { h.push(await H.send('goal')); h.push(await H.send('other')); min(5.1); }
  const during = H.calls().length; H.set({ ok: true });
  out.inUse = { h: h.some(Boolean), during, after: await H.send('goal'), gaveUp: H.logs.filter((l) => /given up/.test(l)).length };
  // unchanged: a plain yes, a refusal ("not allowed": half an hour of nothing at all), a tool that says nothing
  let E = make({ ok: true });
  const e0 = [await E.send('a'), await E.J.notifyPhone('a'), E.calls().length];
  let F = make({ ok: false, error: 'not allowed yet' });
  await F.send('a'); min(10); await F.send('b');
  const f0 = F.calls().length;
  min(25); F.set({ ok: true });
  const f1 = [await F.send('b'), F.calls().length];
  let G = make('crash');
  out.plain = { e0, f0, f1, crash: await G.send('x') };
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT, FAKE], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=120)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the notes run", False, (r.stderr or r.stdout)[-500:])
        return
    if o.get("error"):
        check("the notes run", False, o["error"])
        return
    b = o["backoff"]
    check("a note that did not go is tried again after 1, 5 and 15 minutes, not every minute, and then given up with a log line",
          b["seen"] == [1, 1, 2, 2, 2, 3, 3, 4, 4, 4] and b["gaveUp"] == 1, str(b))
    check("...each line by itself: another note still goes meanwhile, and one that works on the next try is sent once",
          b["otherLineTried"] == 5 and o["recovers"] == [True, 2], str(b) + str(o["recovers"]))
    p = o["pending"]
    check("a note the notifier has taken and holds (\"pending\": true, or \"do not send again\") counts as sent: asked once, never again",
          p == {"flag": [True, 1], "words": [True, 1], "log": 1}, str(p))
    c = o["cap"]
    check("after the notifier's cap for the day nothing more is tried today, whatever the note, and tomorrow it is",
          c == {"c0": False, "today": 1, "tomorrow": True, "calls": 2, "log": 1}, str(c))
    t = o["timeout"]
    check("a notifier stopped by the time limit may have sent it: that line is not sent again by itself, and the log says so",
          t == {"answers": [False, False, False], "calls": 1, "log": 1, "otherGoes": True}, str(t))
    check("while they use that app themselves a note waits: looked at every five minutes, never given up, sent once it is free",
          o["inUse"] == {"h": False, "during": 6, "after": True, "gaveUp": 0}, str(o["inUse"]))
    pl = o["plain"]
    check("as before: a yes is a yes (and the same note is not repeated), \"not allowed\" stops every note for half an hour, a tool that dies is a no",
          pl == {"e0": [True, True, 1], "f0": 1, "f1": [True, 2], "crash": False}, str(pl))
    nt = open(os.path.join(ROOT, "app", "features", "presence", "notify.js"), encoding="utf-8").read()
    dt = open(os.path.join(ROOT, "docs", "DETAILS.md"), encoding="utf-8").read()
    check("what the notifier may answer is written down where its contract is", '"pending": true' in nt and '"cap": true' in nt and '"pending": true' in dt, "")
