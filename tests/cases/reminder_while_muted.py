"""15 Dec 2026: a reminder that came due while he was muted was gone without a word. It was taken out of the file
first and said second, and muted the voice says nothing (voice/speech.js: say returns false). Here: a reminder leaves
the file only when it has reached him, said or on his phone; until then it stays and is tried again, so it is said the
moment he unmutes, once. He set it for that time, so it does not wait for him to be at the PC; when he is not, it goes
to his phone as well. The log says how late it was, never what it was."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test');
const root = process.argv[1];
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 15, 10, 0).getTime() });
const flush = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };
function make(o = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-remind-'));
  const st = { muted: !!o.muted, present: o.present !== false, phoneOk: !!o.phone, phoneWorks: o.phoneWorks !== false };
  const said = [], logs = [], phone = [];
  const J = { P: { data: (...p) => path.join(dir, ...p) }, log: (m) => logs.push(m), isMuted: () => st.muted, present: () => st.present,
    say: (t) => { if (st.muted) return false; said.push(t); return true; },
    phoneAvailable: () => st.phoneOk, notifyPhone: (t) => { phone.push(t); return Promise.resolve(st.phoneWorks); } };
  const f = J.P.data('reminders.json');
  const file = () => JSON.parse(fs.readFileSync(f, 'utf8'));
  const set = (list) => fs.writeFileSync(f, JSON.stringify(list));
  require(path.join(root, 'app/features/reminders/reminders.js'))(J);
  return { J, st, said, logs, phone, file, set };
}
const due = (s) => Date.now() / 1000 + s;
const out = {};
(async () => {
  // muted, no phone: it stays, and is said when he unmutes, once
  let A = make({ muted: true });
  A.set([{ due: due(-5), text: 'call the dentist' }, { due: due(3600), text: 'stretch' }]);
  mock.timers.tick(16e3); await flush();
  const a0 = { said: A.said.length, file: A.file().map((r) => r.text) };
  mock.timers.tick(5 * 60e3); await flush();
  const a1 = { said: A.said.length, file: A.file().length, logged: A.logs.filter((l) => /kept until it reaches him/.test(l)).length };
  A.st.muted = false;
  mock.timers.tick(16e3); await flush();
  const a2 = { said: A.said.slice(), file: A.file().map((r) => r.text) };
  mock.timers.tick(5 * 60e3); await flush();
  out.muted = { a0, a1, a2, later: A.said.length, log: A.logs.filter((l) => /^reminder: said, \d+ s late$/.test(l)).length, text: A.logs.some((l) => /dentist/.test(l)) };
  // muted, with a phone: it goes there, then leaves the file, and is not said as well on unmuting
  let B = make({ muted: true, phone: true });
  B.set([{ due: due(-5), text: 'call the dentist' }]);
  mock.timers.tick(16e3); await flush();
  const b0 = { phone: B.phone.length, file: B.file().length };
  B.st.muted = false;
  mock.timers.tick(5 * 60e3); await flush();
  out.phone = { b0, said: B.said.length, phone: B.phone.length, log: B.logs.filter((l) => /^reminder: on his phone, \d+ s late$/.test(l)).length };
  // muted, and the phone refuses: still in the file, the phone tried again a minute on, not at every look
  let C = make({ muted: true, phone: true, phoneWorks: false });
  C.set([{ due: due(-5), text: 'call the dentist' }]);
  mock.timers.tick(50e3); await flush();
  const c0 = C.phone.length;
  mock.timers.tick(60e3); await flush();
  out.refused = { first: c0, second: C.phone.length, file: C.file().length, said: C.said.length };
  // not muted: said on time whether he is at the PC or not; when he is not, his phone as well
  let D = make({ present: false, phone: true });
  D.set([{ due: due(-2), text: 'the parcel at the post office' }]);
  mock.timers.tick(16e3); await flush();
  let E = make({});
  E.set([{ due: due(-2), text: 'stretch' }]);
  mock.timers.tick(16e3); await flush();
  out.plain = { away: [D.said, D.phone.length, D.file().length], there: [E.said, E.phone.length, E.file().length] };
  // one added while another was on its way is not lost; a file that cannot be read is left alone
  let F = make({ muted: true });
  F.set([{ due: due(-5), text: 'one' }]);
  mock.timers.tick(16e3); await flush();
  F.set(F.file().concat([{ due: due(7200), text: 'two' }]));
  F.st.muted = false;
  mock.timers.tick(16e3); await flush();
  const f0 = F.file().map((r) => r.text);
  fs.writeFileSync(F.J.P.data('reminders.json'), '{ broken');
  mock.timers.tick(16e3);
  out.safe = { file: f0, broken: fs.readFileSync(F.J.P.data('reminders.json'), 'utf8') };
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=90)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the reminders run", False, (r.stderr or r.stdout)[-500:])
        return
    if o.get("error"):
        check("the reminders run", False, o["error"])
        return
    m = o["muted"]
    check("a reminder that comes due while he is muted is not lost: nothing is said, and it is still in the file",
          m["a0"] == {"said": 0, "file": ["call the dentist", "stretch"]} and m["a1"] == {"said": 0, "file": 2, "logged": 1}, str(m))
    check("...and it is said when he unmutes, exactly once, and only then taken out",
          m["a2"] == {"said": ["Just reminding you to call the dentist."], "file": ["stretch"]} and m["later"] == 1, str(m))
    check("...the log says how late it was and never what it was", m["log"] == 1 and m["text"] is False, str(m))
    p = o["phone"]
    check("muted with a phone to reach him on: it goes there, leaves the file, and is not said as well afterwards",
          p == {"b0": {"phone": 1, "file": 0}, "said": 0, "phone": 1, "log": 1}, str(p))
    f = o["refused"]
    check("...and when the phone does not take it, it stays, and the phone is tried again a minute on, not at every look", f == {"first": 1, "second": 2, "file": 1, "said": 0}, str(f))
    pl = o["plain"]
    check("not muted, it is said on time whether he is at the PC or not, and goes to his phone as well only when he is not",
          pl == {"away": [["Just a reminder: the parcel at the post office."], 1, 0], "there": [["Just reminding you to stretch."], 0, 0]}, str(pl))
    check("a reminder added meanwhile is kept, and a file that cannot be read is left as it is", o["safe"] == {"file": ["two"], "broken": "{ broken"}, str(o["safe"]))
