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
  // somebody else is in the room: only that there is one, once; its words from his mind, when they ask or say they are alone; at once if anybody may hear them
  let here = true; const bus = (X) => { const on = {}; X.J.on = (e, f) => { on[e] = f; }; X.J.companyHere = () => here; require(path.join(root, 'app/features/reminders/reminders.js'))(X.J); return (text) => { const r = { text, prefix: [] }; on['request:compose'](r); return r.prefix.join(''); }; };
  let G = make({}); const ask = bus(G);
  G.set([{ due: due(-2), text: 'the cream for the rash' }, { due: due(-2), text: 'the oven', anyone: true }]);
  mock.timers.tick(16e3); await flush(); mock.timers.tick(10 * 60e3); await flush();
  const g0 = G.said.slice();
  // (nobody is heard any more: nothing for the rest of the hour, then the words, once)
  here = false; mock.timers.tick(20 * 60e3); await flush();
  const g1 = G.said.length; mock.timers.tick(40 * 60e3); await flush();
  out.company = { first: g0, quiet: g1 - g0.length, then: G.said.slice(g1), file: G.file().length };
  // ...and his mind has them before that; one that repeats, hushed yesterday, is judged afresh when its next time has come, with company or without
  here = true; let N = make({}); const askN = bus(N); N.set([{ due: due(-2), text: 'the cream' }]); mock.timers.tick(16e3); await flush(); out.company.mind = askN('they have all left now'); out.company.list = N.J.reminders.kept();
  const DAYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
  out.round = []; for (const alone of [true, false]) { here = true; const Q = make({}); bus(Q); Q.set([{ due: due(-86400 - 30), kept: due(-86400 - 10), text: 'the ferns', every: DAYS }]); here = !alone; mock.timers.tick(16e3); await flush(); out.round.push(Q.said.slice(), Math.round((Q.file()[0].due - Date.now() / 1000) / 3600)); }
  // told to wait, nobody heard: somebody is there all the same, on the phone or at the door
  here = false; let W = make({}), waits = true; bus(W); W.J.toldToWait = () => waits; W.set([{ due: due(-2), text: 'the cream' }]); mock.timers.tick(16e3); await flush(); waits = false; mock.timers.tick(61 * 60e3); await flush(); out.waits = W.said;
  // moved, or come round again, it is a new one: with company it is said again that there is one
  here = true; let H = make({}); bus(H);
  H.set([{ due: due(-2), text: 'the cream' }]);
  mock.timers.tick(16e3); await flush();
  const h0 = H.said.length; H.set(H.file().map((r) => ({ ...r, due: due(300) })));
  mock.timers.tick(5 * 60e3 + 16e3); await flush();
  out.moved = [h0, H.said.length, H.said.some((t) => /cream/.test(t))];
  // away from the PC, two at once: one line into the room, and both on the phone, once each; so does one that was hushed just before they left
  let K = make({ present: false, phone: true }); K.J.companyHere = () => true;
  K.set([{ due: due(-2), text: 'the clinic' }, { due: due(-2), text: 'the train' }]);
  mock.timers.tick(3 * 60e3); await flush();
  let M = make({ phone: true }); M.J.companyHere = () => true;
  M.set([{ due: due(-2), text: 'the clinic' }]);
  mock.timers.tick(16e3); await flush(); const m0 = M.phone.length;
  M.st.present = false; mock.timers.tick(3 * 60e3); await flush();
  out.left = { said: K.said.length, phone: K.phone, file: K.file().length, before: m0, after: M.phone, spoken: M.said.length };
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
          m["a2"] == {"said": ["Just a reminder: call the dentist."], "file": ["stretch"]} and m["later"] == 1, str(m))
    check("...the log says how late it was and never what it was", m["log"] == 1 and m["text"] is False, str(m))
    p = o["phone"]
    check("muted with a phone to reach him on: it goes there, leaves the file, and is not said as well afterwards",
          p == {"b0": {"phone": 1, "file": 0}, "said": 0, "phone": 1, "log": 1}, str(p))
    f = o["refused"]
    check("...and when the phone does not take it, it stays, and the phone is tried again a minute on, not at every look", f == {"first": 1, "second": 2, "file": 1, "said": 0}, str(f))
    pl = o["plain"]
    check("not muted, it is said on time whether he is at the PC or not, and goes to his phone as well only when he is not",
          pl == {"away": [["Just a reminder: the parcel at the post office."], 1, 0], "there": [["Just a reminder: stretch."], 0, 0]}, str(pl))
    c = o["company"]
    check("with somebody else in the room only that there is one is said, once, and one that anybody may hear whole", len(c["first"]) == 2 and not any("rash" in t for t in c["first"])
          and any("there's one for you" in t for t in c["first"]) and any("oven" in t for t in c["first"]) , str(c))
    check("...and not why its words are left out", "Just a reminder: there's one for you." in c["first"], str(c["first"]))
    check("...its words come with the next hourly turn once nobody is about, and it is off the list; before that his mind has them, for when they ask or are alone, and for what waits",
          c["quiet"] == 0 and len(c["then"]) == 1 and "the cream for the rash" in c["then"][0] and c["file"] == 0 and c["list"] == ["the cream"] and "the cream" in c["mind"] and "say they are alone" in c["mind"], str(c))
    check("one that repeats, said without its words yesterday, is new when its next time has come: with its words when they are alone, else that there is one",
          o["round"] == [["Just a reminder: the ferns."], 24, ["Just a reminder: there's one for you."], 0], str(o["round"]))
    check("on the phone or at the door the same: that there is one, its words later", len(o["waits"]) == 2 and o["waits"][0] == "Just a reminder: there's one for you." and "the cream" in o["waits"][1], str(o["waits"]))
    check("...one that is moved is a new one, and is told of again", o["moved"] == [1, 2, False], str(o["moved"]))
    l = o["left"]
    check("...and while they are away each goes to the phone with its words, once, also the second of two and one hushed before they left",
          l["said"] == 1 and sorted(l["phone"]) == ["Just a reminder: the clinic.", "Just a reminder: the train."] and l["file"] == 0 and l["before"] == 0 and l["after"] == ["Just a reminder: the clinic."] and l["spoken"] == 1, str(l))
    check("a reminder added meanwhile is kept, and a file that cannot be read is left as it is", o["safe"] == {"file": ["two"], "broken": "{ broken"}, str(o["safe"]))
