"""15 Dec 2026: Assistant did not back off at the usage limit of the plan his mind runs on. That the limit was reached
was known to one variable inside the harness and changed nothing but the words: the schedule went on sending
routines into it and marked each one as run (lost for the day), a routine beside the conversation that ended at it
was written off without a word to anyone, "is still out until" was said for every turn that failed, the ones nobody
asked for too, and what Claude Code itself says about the limit between messages (rate_limit_event) was dropped.

Now the limit is a state the app knows (features/models/usage.js): set from the turn that failed at it and from that notice
(read tolerantly: its real shape is to be learnt from the log, where its field names are written once), over when a
turn works or the reset time passes. While it holds, a routine is put off and not marked as run, and runs after the
reset if its time has not passed (never a pile: one occurrence of a routine at most); the message watch does not
look; nothing is said for a turn nobody asked for; their own request gets one line. "Near" is only recorded."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test');
const root = process.argv[1];
const at = (h, m) => new Date(2026, 11, 15, h, m).getTime();
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: at(10, 1) });
const ST = require(path.join(root, 'app/features/models/claude-code/stream.js'));
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const CC = require(path.join(root, 'app/features/models/claude-code/index.js'));
const out = {};

// ---- what the session writes -> what the app is told ----
const failure = (text) => [
  { type: 'assistant', error: 'rate_limit', message: { id: 'msg_f' + Math.random(), content: [{ type: 'text', text }], usage: { input_tokens: 0, output_tokens: 0 } } },
  { type: 'result', subtype: 'success', is_error: true, result: text }];
const events = (lines, map = new ST.StreamMapper()) => lines.flatMap((l) => map.feed(l));
const failEv = events(failure("You've hit your limit · resets 11am"));
out.failure = failEv.filter((e) => e.k === 'text').map((e) => [e.err, e.final, /hit your limit/.test(e.text)]);
const soon = Math.round(at(11, 0) / 1000);
const notice = (info) => events([{ type: 'rate_limit_event', rate_limit_info: info, uuid: 'u-1', session_id: 'secret-session' }])[0];
out.notice = { warn: notice({ status: 'allowed_warning', resetsAt: soon, rateLimitType: 'five_hour' }), rejected: notice({ status: 'rejected', resetsAt: soon }),
  ms: notice({ status: 'rejected', resetsAt: at(11, 0) }).until, iso: notice({ status: 'rejected', resets_at: new Date(at(11, 0)).toISOString() }).until,
  flat: events([{ type: 'rate_limit_event', status: 'allowed', reset: soon }])[0],
  odd: [events([{ type: 'rate_limit_event' }])[0], events([{ type: 'rate_limit_event', rate_limit_info: 'full', status: 7, resetsAt: 'soon' }])[0], events([{ type: 'rate_limit_event', rate_limit_info: { status: 'rejected', resetsAt: 12 } }])[0]]
    .map((e) => [e.status, e.until]),
  past: notice({ status: 'rejected', resetsAt: Math.round(at(9, 0) / 1000) }).until, far: notice({ status: 'rejected', resetsAt: Math.round(at(10, 0) / 1000) + 30 * 86400 }).until };

// ---- the app around it: the state, what is said, the schedule, a routine beside the conversation ----
function make(o = {}) {
  const dir = o.dir || fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-limit-'));
  const h = {}, said = [], logs = [], sent = [], sides = [];
  const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: 0 },
    P: Object.assign(Object.create(P), { data: (...p) => path.join(dir, ...p), person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }) }),
    log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {}, save: () => {}, of: (n) => (J.settings[n] = J.settings[n] || {}),
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).slice().forEach((f) => f(a)); },
    say: (t) => { said.push(t); return true; }, isMuted: () => false, isSpeaking: () => false, lastRequest: () => ({}),
    isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null, healer: { incident: () => {} },
    require: (n) => require(path.join(P.APP, 'node_modules', n)), composePrompt: () => '', writePrompt: () => '', writeRoutinePrompt: () => 'prompt',
    abilities: { notifier: () => null, allSkills: () => [] }, sessionUp: () => true, sessionReady: () => true, present: () => true,
    sendRequest: (t, opt) => sent.push([t, opt]) };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  require(path.join(root, 'app/features/models/usage.js'))(J);
  // the real harness's own words for a limit (handleError), with a routine runner that is the test's
  const real = CC.create(J);
  try { real.stop(); } catch {}                                   // (its timers: it is never started here)
  let harness = { id: 'claude-code', handleError: real.handleError, errorLine: real.errorLine, side: (a) => { sides.push(a); return { stop: () => {} }; } };
  Object.defineProperty(J, 'harness', { get: () => harness });
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/side.js'))(J);
  const hand = (evs) => evs.forEach((e) => J.emit('harness', { ...e }));
  const ask = (q) => { J.emit('heard', q); J.s.lastUserText = q; J.emit('request', { text: q, raw: q }); J.emit('harness', { k: 'user' }); };
  const state = () => { try { return JSON.parse(fs.readFileSync(path.join(dir, 'schedule-state.json'), 'utf8')); } catch { return {}; } };
  const marks = () => Object.entries(state()).filter(([k]) => !k.startsWith('#')).map(([k, v]) => `${k.split('|').slice(0, 2).join(' ')}=${v}`).sort();
  J.emit('harness', { k: 'end' });
  return { J, said, logs, sent, sides, hand, ask, marks, dir };
}
(async () => {
  const LIMIT = "You've hit your limit · resets 11am";
  // nobody asked (a helper's report that failed at the limit): the app knows, nothing is said
  const A = make();
  A.hand(events(failure(LIMIT))); A.hand([{ k: 'end' }]);
  out.unasked = { said: A.said.slice(), state: A.J.usage.state(), until: A.J.usage.state().until === at(11, 0) };
  // their own request: one line, at once; another turn nobody asked for: nothing again
  A.ask('what is on today'); A.hand(events(failure(LIMIT))); A.hand([{ k: 'end' }]);
  out.asked = A.said.slice();
  A.hand(events(failure(LIMIT))); A.hand([{ k: 'end' }]);
  A.hand(events(failure(LIMIT))); A.hand([{ k: 'end' }]);
  out.unaskedAgain = A.said.length;
  A.ask('and now?'); A.hand(events(failure(LIMIT))); A.hand([{ k: 'end' }]);
  out.askedAgain = A.said.slice(1);
  // a routine in the mind that fails at the limit: nothing said, nothing filed as its result
  A.J.emit('request', { text: '[Scheduled task "Parcels", not asked just now.] look', quiet: true }); A.hand(events(failure(LIMIT))); A.hand([{ k: 'end' }]);
  out.quiet = { said: A.said.length, ledger: fs.existsSync(path.join(A.dir, 'unattended.jsonl')) };
  // kept across a restart: still out, and they are not told as if for the first time
  const A2 = make({ dir: A.dir });
  out.restart = A2.J.usage.state();
  A2.ask('still?'); A2.hand(events(failure(LIMIT))); A2.hand([{ k: 'end' }]);
  out.restartSaid = A2.said.slice();

  // ---- the schedule: put off, not marked as run; after the reset, once ----
  const S = make();
  fs.writeFileSync(path.join(S.dir, 'schedule.json'), JSON.stringify([
    { name: 'Inbox watch', at: ['09:50', '10:20'], days: 'daily', prompt: 'Look at the inbox in the browser.' },
    { name: 'Daily round', at: '10:00', days: 'daily', prompt: 'Do the daily round.' },
    { name: 'Old news', at: '08:30', days: 'daily', prompt: 'Read the news in the browser.' }]));
  S.J.usage.limit(at(11, 0));
  require(path.join(root, 'app/core/engine/run/schedule.js'))(S.J);
  require(path.join(root, 'app/features/presence/msgwatch.js'))(S.J);
  mock.timers.tick(60e3); S.J.schedule.tick();
  out.deferred = { marks: S.marks(), sent: S.sent.length, sides: S.sides.length };
  mock.timers.tick(20 * 60e3); S.J.schedule.tick(); S.J.schedule.tick();
  out.deferredLater = { marks: S.marks(), sent: S.sent.length, sides: S.sides.length };
  out.watch = S.J.msgwatch.tick(at(10, 25));
  mock.timers.tick(40 * 60e3);                                    // 11:02: the reset time has passed
  out.over = S.J.usage.out();
  for (let i = 0; i < 6; i++) { S.J.schedule.tick(); mock.timers.tick(30e3); }                  // (now 11:05)
  out.after = { marks: S.marks(), ran: S.sent.map(([t]) => (/Scheduled task "([^"]+)"/.exec(t) || [])[1]).concat(S.sides.map((x) => (/Routine "([^"]+)"/.exec(x.text) || [])[1])).sort(), said: S.said.length };
  out.logged = S.logs.filter((l) => /put off|left out|was not run/.test(l)).length;

  // ---- a routine beside the conversation that ends at the limit before it did anything: given back, not lost ----
  const B = make();
  fs.writeFileSync(path.join(B.dir, 'schedule.json'), JSON.stringify([{ name: 'Daily round', at: '11:00', days: 'daily', prompt: 'Do the daily round.' }, { name: 'Parcels', at: '11:00', days: 'daily', prompt: 'Track the parcels.' }]));
  require(path.join(root, 'app/core/engine/run/schedule.js'))(B.J);
  B.J.schedule.tick();
  const first = { marks: B.marks(), sides: B.sides.length };
  B.sides[0].onDone({ ok: false, started: true, calls: 0, tokens: 0, kind: 'limit', why: "You've hit your limit \u00b7 resets 12pm" });
  out.side = { first, marks: B.marks(), out: B.J.usage.state().out, said: B.said.length };
  mock.timers.tick(30e3); B.J.schedule.tick();
  out.sideHeld = { marks: B.marks(), sides: B.sides.length };
  mock.timers.tick(60 * 60e3); B.J.schedule.tick();               // 12:05, past the reset (12:00), inside the routine's two hours
  out.sideAfter = { marks: B.marks(), sides: B.sides.length };
  // ...one that had begun its work is not run twice
  B.sides[1].onDone({ ok: false, started: true, calls: 3, tokens: 9000, kind: 'limit', why: "You've hit your limit · resets 1pm" });
  out.sideBegun = B.marks();

  // ---- Claude Code's own notice ----
  const N = make();
  N.hand([notice({ status: 'allowed_warning', resetsAt: Math.round((Date.now() + 3600e3) / 1000), rateLimitType: 'five_hour' })]);
  out.near = { state: N.J.usage.state(), said: N.said.length };
  N.hand([notice({ status: 'allowed_warning', resetsAt: Math.round((Date.now() + 3600e3) / 1000) }), events([{ type: 'rate_limit_event', what: 'ever' }])[0]]);
  const keyLines = N.logs.filter((l) => /its fields/.test(l));
  out.keys = { n: keyLines.length, names: /rate_limit_info: rateLimitType,resetsAt,status/.test(keyLines[0] || ''), noValues: !/five_hour|secret-session|u-1/.test(N.logs.join('\n')) };
  const reset = Date.now() + 2 * 3600e3;
  N.hand([notice({ status: 'rejected', resetsAt: Math.round(reset / 1000) })]);
  out.rejected = { out: N.J.usage.state().out, until: Math.abs(N.J.usage.state().until - reset) < 1000, said: N.said.length };
  N.hand([{ k: 'text', text: 'It is ten past twelve.', final: true }]);
  out.worked = N.J.usage.state().out;
  N.hand([notice({ status: 'rejected', resetsAt: Math.round(reset / 1000) })]);
  out.disproved = N.J.usage.state().out;
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 600) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-limit-home-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=120, env=dict(os.environ, NOTSKYNET_HOME=home))
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the limit was played through", False, (r.stderr or r.stdout)[-500:]); return
    if o.get("error"):
        check("the limit was played through", False, o["error"]); return
    check("a turn that failed at the limit is marked as that by the session's own mark", o["failure"] == [["limit", True, True]], str(o["failure"]))
    n = o["notice"]
    check("Claude Code's notice of the limit is no longer dropped: a status and a reset time are read where they are (seconds, milliseconds or a date; in a part of it or at its top)",
          n["warn"]["status"] == "near" and n["rejected"]["status"] == "out" and n["rejected"]["until"] == n["ms"] == n["iso"] == n["warn"]["until"] and n["flat"]["status"] == "ok" and n["flat"]["until"] == n["ms"], str(n)[:400])
    check("...and a shape that is not understood says nothing (no status, no time; a time in the past or a month away is not believed)",
          n["odd"] == [["", None], ["", None], ["out", None]] and n["past"] is None and n["far"] is None, str(n["odd"]) + str(n["past"]) + str(n["far"]))
    check("its field names go into what is handed on, never a value", n["warn"]["keys"] == "rate_limit_info,session_id,type,uuid; rate_limit_info: rateLimitType,resetsAt,status", n["warn"]["keys"])
    u = o["unasked"]
    check("a turn nobody asked for that fails at the limit: the app knows (out, until the reset the message gave) and nothing is said",
          u["said"] == [] and u["state"]["out"] is True and u["until"] and u["state"]["told"] is False, str(u))
    check("their own next request gets one line, with the time", len(o["asked"]) == 1 and "has hit its usage limit until about 11:00" in o["asked"][0], str(o["asked"]))
    check("...further turns nobody asked for say nothing (it was said for each of them)", o["unaskedAgain"] == 1, str(o["unaskedAgain"]))
    check("...and asking again is answered, in one line, not met with silence", len(o["askedAgain"]) == 1 and "is still out until about 11:00" in o["askedAgain"][0], str(o["askedAgain"]))
    check("a routine in the mind that fails at the limit says nothing, and its failure is not filed as what it found", o["quiet"] == {"said": 2, "ledger": False}, str(o["quiet"]))
    check("the limit is kept across a restart: still out, and not told as if it were new",
          o["restart"]["out"] is True and o["restart"]["told"] is True and len(o["restartSaid"]) == 1 and "is still out" in o["restartSaid"][0], str(o["restart"]) + str(o["restartSaid"]))
    d = o["deferred"]
    check("while the limit holds a routine that is due is put off, not marked as run, and nothing is started (in the mind or beside it)",
          "Daily round 10:00=deferred" in d["marks"] and not any(m.endswith("=run") for m in d["marks"]) and d["sent"] == 0 and d["sides"] == 0, str(d))
    dl = o["deferredLater"]
    check("...and never a pile: of a routine due twice during the limit one occurrence waits, the later one",
          "Inbox watch 09:50=skipped" in dl["marks"] and "Inbox watch 10:20=deferred" in dl["marks"] and dl["sent"] == 0 and dl["sides"] == 0, str(dl))
    check("the message watch does not look while the limit holds", o["watch"] is False, str(o["watch"]))
    a = o["after"]
    check("the limit is over when its reset time has passed, without a word", o["over"] is False and a["said"] == 0, str(o["over"]) + str(a))
    check("...then each routine put off runs once, if its time has not passed: none lost, none twice",
          a["ran"] == ["Daily round", "Inbox watch"] and "Daily round 10:00=run" in a["marks"] and "Inbox watch 10:20=run" in a["marks"] and "Inbox watch 09:50=skipped" in a["marks"], str(a))
    check("what was put off or left out is in the log", o["logged"] >= 3, str(o["logged"]))
    s = o["side"]
    check("a routine beside the conversation that ends at the limit before its first step is given back to the schedule (it was written off as run), the app knows, nothing is said",
          "Daily round 11:00=run" in s["first"]["marks"] and "Daily round 11:00=deferred" in s["marks"] and s["out"] is True and s["said"] == 0, str(s))
    check("...nothing else is started meanwhile", o["sideHeld"]["sides"] == 1 and "Parcels 11:00=deferred" in o["sideHeld"]["marks"], str(o["sideHeld"]))
    check("...and after the reset it runs", o["sideAfter"]["sides"] == 2 and any(m.endswith("=run") for m in o["sideAfter"]["marks"]), str(o["sideAfter"]))
    check("one that had begun its work when it met the limit is not run twice", sum(1 for m in o["sideBegun"] if m.endswith("=run")) == 1 and sum(1 for m in o["sideBegun"] if m.endswith("=deferred")) == 1, str(o["sideBegun"]))
    check("\"near the limit\" is recorded and nothing else: not out, nothing said", o["near"]["state"]["near"] is True and o["near"]["state"]["out"] is False and o["near"]["said"] == 0, str(o["near"]))
    check("the notice's field names are logged once per run, and never a value of it", o["keys"] == {"n": 1, "names": True, "noValues": True}, str(o["keys"]))
    check("a notice that says the limit is reached sets it, with its reset time, without a word", o["rejected"] == {"out": True, "until": True, "said": 0}, str(o["rejected"]))
    check("a turn that works ends it, and the same notice is not believed again over a session that works", o["worked"] is False and o["disproved"] is False, str(o["worked"]) + str(o["disproved"]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    check("getting ready and the catch-up do not start by themselves at the limit either",
          "if (J.usage && J.usage.out()) return;" in src("app", "core", "engine", "run", "ready.js") and src("app", "features", "presence", "catchup.js").count("J.usage && J.usage.out()") == 5, "")       # (the catch-up, its look while they talk, the one for a question, what that look hands over, and what it asks his mind then)
    check("the state is one of the app's parts", "'../../../features/models/usage'," in src("app", "core", "engine", "run", "main.js"), "")
