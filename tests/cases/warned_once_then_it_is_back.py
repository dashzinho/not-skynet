"""15 Dec 2026: "X could not read what it needs" came every twelve hours for as long as a connector was signed out,
and its coming back was never told: the warning had one clock and nothing that ended it. Here: an outage begins with
the first routine that cannot read what it needs and ends with the first of those that reads it again. It is warned
of once, however long it lasts and however many routines it stops; when it ends after a warning, one line is kept for
his next request (never said, never sent to his phone); a failure after that is a new outage with its own warning,
though a connector that comes and goes is not a warning each time. And a routine is told of all three marks (TELL:,
NOTE:, UNREACHABLE:) in its rules as in its request: the rules knew only TELL:, and say they come first."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test');
const root = process.argv[1];
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 15, 10, 0).getTime() });
const S = require(path.join(root, 'app/core/mind/side.js'));
const flush = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };
const fresh = () => fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-outage-'));
function make(dir, o = {}) {
  const h = {}, said = [], logs = [], phone = [], incidents = [];
  const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: 0 },
    P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }), data: (...p) => path.join(dir, ...p), fwd: (p) => p },
    log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); return true; }, isMuted: () => false, isSpeaking: () => false, present: () => o.present !== false, harness: { handleError: () => false }, lastRequest: () => ({}),
    isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null, healer: { incident: (p, w) => incidents.push([p, w]) },
    phoneAvailable: () => false, notifyPhone: (t) => { phone.push(t); return Promise.resolve(true); } };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  const routine = (name, text) => { h.request.forEach((f) => f({ text: `[Scheduled task "${name}", not asked just now.] ...`, quiet: true })); (h.harness || []).forEach((f) => f({ k: 'text', text, final: true })); (h.harness || []).forEach((f) => f({ k: 'end' })); };
  const next = () => { const req = { text: 'what time is it', prefix: [] }; (h['request:compose'] || []).forEach((f) => f(req)); return [...req.prefix, ...J.turn.takeKept()].join(' '); };
  const warned = () => said.filter((t) => /could not read what it needs/.test(t)).length;
  return { J, said, logs, phone, incidents, routine, next, warned };
}
const hours = (n) => { mock.timers.tick(n * 3600e3); while (new Date().getHours() < 9 || new Date().getHours() >= 20) mock.timers.tick(3600e3); };      // (and on to the day: nothing is said at night)
const LOST = 'UNREACHABLE: the mail connector is signed out', OK = 'Looked at the inbox: two newsletters, filed.';
const out = {};
(async () => {
  // three failures, days apart: one warning
  const d1 = fresh();
  let A = make(d1);
  A.routine('Inbox watch', LOST); hours(13);
  A.routine('Inbox watch', LOST); hours(13);
  A.routine('Parcel tracking', LOST); hours(30);
  A.routine('Inbox watch', LOST);
  out.once = { warned: A.warned(), incidents: A.incidents.length, next: A.next() };
  // ...and not again because the app was restarted in between
  let A2 = make(d1);
  A2.routine('Inbox watch', LOST);
  out.restart = A2.warned();
  // it is back: one line for his next request, never said; then a failure is a new outage, with its warning
  A2.routine('Inbox watch', OK);
  A2.routine('Parcel tracking', 'Both parcels are on their way.');
  const afterBack = { said: A2.said.length, phone: A2.phone.length };
  const p = A2.next();
  hours(13);
  A2.routine('Inbox watch', LOST);
  out.back = { afterBack, note: (p.match(/reachable again/g) || []).length, named: /Inbox watch/.test(p), again: A2.next(), warnedAgain: A2.warned(), incidents: A2.incidents.length };
  // success then failure, at once: a new outage, but a connector that comes and goes is not a warning every time
  const d2 = fresh();
  let B = make(d2);
  B.routine('Inbox watch', LOST);
  B.routine('Inbox watch', OK);
  B.routine('Inbox watch', LOST);
  const flap1 = B.warned();
  hours(1); B.routine('Inbox watch', OK); B.routine('Inbox watch', LOST);
  const flap2 = B.warned();
  hours(3); B.routine('Inbox watch', LOST);
  const flap3 = B.warned();
  hours(12); B.routine('Inbox watch', LOST);
  out.flap = [flap1, flap2, flap3, B.warned()];
  // the outage began and ended while he was out and the warning never reached him: it is taken back, and nothing is told
  const d3 = fresh();
  let C = make(d3, { present: false });
  C.routine('Inbox watch', LOST);
  const waiting = C.J.turn.kept().length;
  C.routine('Inbox watch', OK);
  out.unheard = { waiting, said: C.said.length, next: C.next() };
  // a routine that never failed, and results that say nothing, end nothing
  const d4 = fresh();
  let D = make(d4);
  D.routine('Inbox watch', LOST);
  D.routine('Daily round', 'The calendar is empty today.');
  D.routine('Inbox watch', '');
  D.J.turn.deliver('A helper', 'TELL: The report is ready.');
  D.routine('Inbox watch', LOST);
  out.others = { warned: D.warned(), note: /reachable again/.test(D.next()) };
  // the pure rule (mind/side.js), as a routine beside the conversation uses it
  const J = { P: { data: (...p) => path.join(fresh(), ...p) } }, t0 = Date.now();
  out.pure = [S.warnDue(J, 'a', 'line', t0), S.warnDue(J, 'b', 'line', t0 + 1), S.warnDue(J, 'a', 'line', t0 + 99 * 3600e3), S.reachable(J, 'c'), S.reachable(J, 'b'), S.reachable(J, 'a'),
    S.warnDue(J, 'a', 'two', t0 + 1), S.reachable(J, 'a'), S.warnDue(J, 'a', 'two', t0 + 13 * 3600e3)];
  const side = fs.readFileSync(path.join(root, 'app/core/mind/side.js'), 'utf8');
  out.sideUses = /if \(warnDue\(J, job\.name, warning\)\) \{ deliver\(job\.name,/.test(side) && /J\.turn\.reachable\(job\.name\)/.test(side);
  // what a routine is told: its rules and its request say the same
  const J2 = { P: { ...require(path.join(root, 'app/core/engine/settings/paths.js')), fwd: (p) => String(p).replace(/\\/g, '/'), firstName: () => 'Sam' } };
  require(path.join(root, 'app/core/mind/prompt.js'))(J2);
  const file = J2.writeRoutinePrompt('test', '', { wall: true });
  const rules = fs.readFileSync(file, 'utf8').split('THIS RUN IS A ROUTINE')[1] || '';
  out.rules = { tell: /begin it with TELL:/.test(rules), note: /NOTE:/.test(rules), fact: /a fact to keep, never a question and never something to do/.test(rules), lost: /UNREACHABLE:/.test(rules), plain: /Otherwise end with one plain line/.test(rules),
    order: rules.indexOf('TELL:') < rules.indexOf('NOTE:') && rules.indexOf('NOTE:') < rules.indexOf('UNREACHABLE:') && rules.indexOf('UNREACHABLE:') < rules.indexOf('Otherwise end with one plain line') };
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=90)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the routines run", False, (r.stderr or r.stdout)[-500:])
        return
    if o.get("error"):
        check("the routines run", False, o["error"])
        return
    check("a connector that stays out for days is warned of once, whichever routine meets it, with one entry in the repair record",
          o["once"]["warned"] == 1 and o["once"]["incidents"] == 1 and o["once"]["next"] == "", str(o["once"]))
    check("...and not again because the app was restarted meanwhile", o["restart"] == 0, str(o["restart"]))
    b = o["back"]
    check("when it is back, one line is kept for a pause, naming the routine: not said, not sent to his phone, and only once",
          b["afterBack"] == {"said": 0, "phone": 0} and b["note"] == 1 and b["named"] and b["again"] == "", str(b))
    check("a failure after that is a new outage, with its own warning", b["warnedAgain"] == 1 and b["incidents"] == 1, str(b))
    check("...but a connector that comes and goes is not a warning each time: twelve hours lie between two", o["flap"] == [1, 1, 1, 2], str(o["flap"]))
    u = o["unheard"]
    check("an outage that began and ended before the warning reached him is taken back: nothing said, nothing told", u == {"waiting": 1, "said": 0, "next": ""}, str(u))
    check("another routine's result, an empty one or a helper's report ends no outage", o["others"] == {"warned": 1, "note": False}, str(o["others"]))
    pu = o["pure"]
    check("the rule itself: one warning per outage, ended only by a routine that was part of it",
          pu[:4] == [True, False, False, None] and pu[4] == {"warned": True, "line": "line"} and pu[5] is None and pu[6:] == [False, {"warned": False, "line": ""}, True] and o["sideUses"], str(pu))
    ru = o["rules"]
    check("a routine's rules name all three marks, in the words of its request: TELL:, NOTE: (a fact, never a question or something to do), UNREACHABLE:, otherwise one plain line",
          all(ru.values()), str(ru))
