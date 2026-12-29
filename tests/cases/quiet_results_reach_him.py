"""14 Dec 2026: what a routine came to, and who hears of it. Of the 53 results of the week before, none reached him:
9 were "could not run, the connector is not loaded", filed as ordinary quiet results because only a routine run beside
the conversation was checked for that (mind/side.js), and the end of something he was having tracked, or a question
left for him, had no way to him short of being said aloud. Here: a routine run in the mind that could not read what it
needs is told by the same rule and on the same clock as one run beside it (once, one entry in the repair record with
it, never one per routine: 30 Nov 2026; since 15 Dec 2026 once per outage, not once in twelve hours for as long as it
lasts: tests/cases/warned_once_then_it_is_back.py); and a result that begins with NOTE: is kept for a pause
(mind/tray.js), one sentence, never said by itself and never sent to the phone. TELL: is as it was."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path');
const root = process.argv[1];
const S = require(path.join(root, 'app/core/mind/side.js'));
function make() {
  const h = {}, said = [], logs = [], phone = [], incidents = [];
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), settings: {}, s: { thinking: true, turnOpen: true, lastUserText: '', earState: 'standby' },
    P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }) }, log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); return true; }, isMuted: () => false, harness: { handleError: () => false }, lastRequest: () => ({}),
    isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null,
    healer: { incident: (part, why) => incidents.push([part, why]) },
    phoneAvailable: () => true, notifyPhone: (t) => { phone.push(t); return Promise.resolve(true); } };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  const routine = (name, text) => { h.request.forEach((f) => f({ text: `[Scheduled task "${name}", not asked just now.] ...`, quiet: true })); (h.harness || []).forEach((f) => f({ k: 'text', text, final: true })); (h.harness || []).forEach((f) => f({ k: 'end' })); };
  const next = () => { const req = { text: 'what time is it', prefix: [] }; (h['request:compose'] || []).forEach((f) => f(req)); return [...req.prefix, ...J.turn.takeKept()].join(' '); };
  return { J, said, logs, phone, incidents, routine, next };
}
const out = {};
(async () => {
  // could not read what it needs, in the mind: told once (said by day, kept by night), whichever routine
  let A = make();
  A.routine('Inbox watch', 'UNREACHABLE: the Gmail connector is not loaded');
  A.routine('Parcel tracking', 'UNREACHABLE: the Gmail connector is not loaded\nNothing else was done.');
  A.routine('Daily round', 'TELL: UNREACHABLE: Calendar');
  await new Promise((r) => setTimeout(r, 20));
  const toldA = A.said.concat(A.phone, [A.next()]).filter((t) => /could not read what it needs/.test(t));
  out.lost = { told: toldA.length, names: toldA.join(' '), raw: A.said.concat(A.phone).some((t) => /UNREACHABLE/.test(t)), incidents: A.incidents.length,
    logged: A.logs.filter((l) => /could not read what it needs/.test(l) && /^scheduled:/.test(l)).length, sideClock: S.warnDue(A.J) };
  A.next();
  A.J._unreachable.warnedAt = Date.now() - 13 * 3600e3;
  A.routine('Inbox watch', 'UNREACHABLE: Gmail');                        // (13 hours on and still out: the same outage, not told again)
  await new Promise((r) => setTimeout(r, 20));
  out.sameOutage = A.said.concat(A.phone, [A.next()]).filter((t) => /Inbox watch could not read what it needs \(Gmail\)/.test(t)).length;
  A.routine('Inbox watch', 'Looked at the inbox: nothing new.');         // (it is back; A.next() below takes the line kept of that)
  A.next();
  A.routine('Inbox watch', 'UNREACHABLE: Gmail');
  await new Promise((r) => setTimeout(r, 20));
  out.lostLater = A.said.concat(A.phone, [A.next()]).filter((t) => /Inbox watch could not read what it needs \(Gmail\)/.test(t)).length;
  out.incidentsLater = A.incidents.length;
  // a note: kept for the next request, its first sentence, and nothing else
  let B = make();
  B.routine('Parcel tracking', 'NOTE: The parcel from the bookshop was delivered to the pickup point today. It can be collected until Thursday, and the code is in the mail.');
  B.routine('Parcel tracking', 'NOTE: The parcel from the bookshop was delivered to the pickup point today. Nothing else.');
  B.routine('Inbox watch', 'NOTE: Nothing new in the inbox.');
  B.routine('Inbox watch', 'note: ' + 'The landlord asks whether the lease is renewed and waits for an answer, '.repeat(8) + 'this week.');
  await new Promise((r) => setTimeout(r, 20));
  const quietPage = B.J.turn.quiet();
  const pb = B.next();
  out.note = { said: B.said.length, phone: B.phone.length, first: (pb.match(/delivered to the pickup point today\./g) || []).length, rest: /collected until Thursday/.test(pb), nothing: /Nothing new/.test(pb),
    long: /landlord asks/.test(pb), len: pb.length, mark: /NOTE:/i.test(pb), again: B.next() };
  let C = make();
  for (let i = 1; i <= 7; i++) C.routine('Price watch', `NOTE: The price of item number ${i} has reached its end state.`);
  const pc = C.next();
  out.cap = [(pc.match(/item number/g) || []).length, /item number 7/.test(pc), /item number 1 /.test(pc), C.said.length + C.phone.length];
  // TELL: as before: said, or kept and sent to the phone; nothing to tell stays nothing
  let D = make();
  D.routine('Parcel tracking', 'TELL: Your parcel is at the pickup point, collect it by Thursday.');
  D.routine('Parcel tracking', 'TELL: Nothing needs you today.');
  D.routine('Parcel tracking', 'Checked two parcels, both on their way.');
  await new Promise((r) => setTimeout(r, 20));
  out.tell = [D.said.concat(D.phone).filter((t) => /pickup point, collect it by Thursday/.test(t)).length, D.said.concat(D.phone).length, D.logs.filter((l) => /kept quiet \(scheduled\)/.test(l)).length];
  const who = { him: 'them', his: 'their' };
  out.ask = S.ask('Inbox watch', 'Run it.', who);
  out.rx = [S.unreachable('NOTE: all fine'), S.unreachable('UNREACHABLE: Gmail')];
  console.log(JSON.stringify(out)); setTimeout(() => process.exit(0), 20);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the replies run", False, (r.stderr or r.stdout)[-400:])
        return
    lost = o["lost"]
    check("a routine in the mind that could not read what it needs is told, by name and with what was missing",
          lost["told"] == 1 and "Inbox watch could not read what it needs (the Gmail connector is not loaded)" in lost["names"] and lost["raw"] is False, str(lost))
    check("...once, however many routines fail: one entry in the repair record, the others only in the log, and one clock with the side runs",
          lost["incidents"] == 1 and lost["logged"] == 3 and lost["sideClock"] is False, str(lost))
    check("...not again while it lasts, and again when it was back and is lost anew", o["sameOutage"] == 0 and o["lostLater"] == 1 and o["incidentsLater"] == 2, str([o["sameOutage"], o["lostLater"], o["incidentsLater"]]))
    n = o["note"]
    check("a NOTE: is never said and never sent to the phone", n["said"] == 0 and n["phone"] == 0, str(n))
    check("...it is kept: its first sentence, once, without the mark", n["first"] == 1 and n["rest"] is False and n["mark"] is False and n["again"] == "", str(n))
    check("...a note that says nothing is dropped, and a long one is cut at 300 characters", n["nothing"] is False and n["long"] is True and n["len"] < 300 + 90 + 300, str(n))
    check("...and at most four wait, the newest", o["cap"] == [4, True, False, 0], str(o["cap"]))
    check("TELL: is as it was: told once (said, or kept and on the phone), and nothing to tell stays quiet", o["tell"] == [1, 1, 2], str(o["tell"]))
    check("a routine beside the conversation is asked for it", "begin it with TELL:" in o["ask"] and "begin it with NOTE: (then one sentence)" in o["ask"] and "UNREACHABLE:" in o["ask"] and o["rx"] == [None, "Gmail"], o["ask"][:400])
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    sch, side = src("app", "core", "engine", "run", "schedule.js"), src("app", "core", "mind", "side.js")
    to_mind = sch.split("const toMind = ")[1].split("{ quiet: true });")[0] if "const toMind = " in sch else ""
    check("...and so is one run in the mind", "SIDE.NOTE_ASK(" in to_mind and "begin your last message with UNREACHABLE:" in to_mind and "that begins with TELL:" in to_mind, to_mind[:300])
    check("a note from a run beside the conversation is not also put in the mind's own note of its routines", "(?:TELL|NOTE):/i.test(text)) { unseen.push(" in side and "if (warnDue(J, job.name, warning)) { deliver(job.name," in side, "")
