"""9 Dec 2026: "the idea of the workers and queue system is to take this to the next level". A job that stands on its
own is done in a session of its own (mind/workers.js): it does not live in the session he talks in, its pages come
onto the display with its report and never as the page of another answer, its report goes through the queue (said
now when they are free, asked about once when they are not), two run at a time, and one that fails or is cut short
by a restart says so. Measured that evening in the one session that did everything: 107,000 tokens re-read on each
of 181 steps, ten seconds before the first word.

10 Dec 2026, reviewed before it went live (three reviews, each finding checked against the code): a worker reads the
world, so its memory is closed and a change to himself is a run of its own with no web; a page a worker put up stayed
"its" for good, so a later edit of that page was never shown; "stop", meant for his voice, ended every job; a job
that was waiting when the session restarted was failed; numbers started again after a quiet day and an old job's
pages came up with a new one; a failure was offered as "ready"; and what a job worked out was lost with it."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const W = require(path.join(root, 'app/core/mind/workers.js'));
fs.mkdirSync(P.DISPLAY, { recursive: true }); fs.mkdirSync(P.RUN, { recursive: true });
function world(o = {}) {
  if (!o.keep) { try { fs.rmSync(P.data('queue.json'), { force: true }); fs.rmSync(P.data('work.json'), { force: true }); fs.rmSync(P.data('workpages'), { recursive: true, force: true }); } catch {} }
  const hs = {};
  const c = { said: [], logs: [], held: [], routes: {}, shown: [], runs: [], speaking: false, lastSay: 0, lastEnd: '', sideActive: null };
  const harness = { id: 'fake', handleError: () => false, side: (a) => {
    const run = { ...a, stopped: false }; c.runs.push(run);
    // (as the real one: the end comes later, when the process has closed)
    return { pid: 4000 + c.runs.length, stop: () => { run.stopped = true; setImmediate(() => a.onDone({ ok: false, started: true, why: 'stopped' })); } };
  } };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '' },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push(t); c.lastSay = Date.now(); c.lastEnd = t; return true; },
    isSpeaking: () => c.speaking, isMuted: () => false, speechEndedAt: () => 0, lastSayAt: () => c.lastSay, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd,
    route: (p, f) => { c.routes[p] = f; }, walkthroughActive: () => false, setThinking: () => {}, setStatus: () => {}, send: () => {}, lastRequest: () => ({}), hush: () => {}, tellEar: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: (id) => (fs.existsSync(path.join(P.DISPLAY, id)) ? 'Flight comparison' : ''), pageNarrated: () => false,
    takeHeldAlone: () => [], holdPages: (ids) => { c.held.push(...ids); return ids; }, presentPage: (id) => { c.shown.push(id); return true; },
    writeRoutinePrompt: (id, add, opt) => { const f = path.join(P.RUN, `routine-${id}${opt.wall === false ? '-open' : opt.full ? '-full' : ''}.txt`); fs.writeFileSync(f, 'instructions'); return f; },
    helpers: { scan: () => {}, list: () => [], active: () => [] }, side: { active: () => c.sideActive },
    harness: o.noSide ? { handleError: () => false } : o.noHarness ? null : harness };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  require(path.join(root, 'app/core/mind/workers.js'))(J);
  c.J = J; c.T = J.tray; c.W = J.workers; c.harness = harness;
  c.call = (q) => { let body = ''; c.routes['/work']({}, { writeHead: () => ({ end: (t) => { body = t; } }) }, new URL(`http://x/work?${q}`)); return body; };
  c.note = (text) => { const r = { text: text || 'what is the weather', prefix: [] }; J.emit('request:compose', r); return r.prefix.join(' '); };
  c.names = () => c.T.list().map((i) => i.name);
  c.heard = () => c.said.concat(c.T.list().map((i) => i.text));
  if (J.harness && J.harness.handleError) J.emit('harness', { k: 'end' });
  return c;
}
const BRIEF = 'Compare the three flights to Lisbon on the fourteenth by price, time and bags, from the airline sites, and write a page with the comparison and a verdict.';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const realNow = Date.now; let shift = 0; Date.now = () => realNow() + shift;
(async () => {
  const out = {};
  let c = world();

  // ---- what is refused ----
  out.refused = [c.W.start({ name: 'x', brief: BRIEF }).ok, c.W.start({ name: 'Flight comparison', brief: 'too short' }).ok,
    c.W.start({ name: 'Shop order', brief: 'Open the browser, log in to the shop and read the order history for this year, then total it by month.' }).ok,
    /no browser, no screen and no login/.test(c.W.start({ name: 'Shop order', brief: 'Open Chrome and take a screenshot of the order history page and total it by month for me.' }).line), c.runs.length];

  // ---- a job: its own session and folder, its memory closed, the tools it has no use for left out ----
  const r = c.W.start({ name: 'Flight comparison', brief: BRIEF, model: 'gpt; rm -rf' });
  const run = c.runs[0];
  const dir = run.env.NOTSKYNET_DISPLAY_DIR;
  out.started = [r.ok, /Started as #1 "Flight comparison"/.test(r.line), /Do not wait for it and do not report it yourself/.test(r.line), run.wall === true, run.self === false, run.model === '',
    JSON.stringify(run.lean) === '["Agent","PowerShell","Bash"]' && /You have no shell here/.test(run.text), run.env.NOTSKYNET_WORKER === '1', path.resolve(dir) !== path.resolve(P.DISPLAY), fs.existsSync(dir),
    /routine-fake-full\.txt$/.test(run.promptFile), /nobody is listening and nobody can answer/.test(run.text) && run.text.includes(BRIEF) && run.text.includes(P.fwd(dir)) && /notes\.md/.test(run.text) && /memory is closed/.test(run.text),
    c.W.start({ name: 'flight comparison', brief: BRIEF }).ok, c.runs.length, c.W.list()[0].pid === 4001 && !('briefFull' in c.W.list()[0])];
  // what it is doing, as it goes
  run.onData(JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', name: 'WebSearch', input: { query: 'flights to Lisbon' } }] } }) + '\n');
  out.status = [c.W.say(), /#1 "Flight comparison" at work/.test(c.note()), c.note() === '', c.W.rows().length === 1 && c.W.rows()[0].what === 'Flight comparison',
    c.W.asks('How is the flight comparison going?'), c.W.asks('is the flight comparison done yet'), c.W.asks('is my flight going to be delayed'),
    c.W.asks('when the flight comparison is done send it to jordan'), c.W.asks('what is the status of my flight to lisbon'), c.W.asks("i'm going with the morning flight book it")];
  // it writes its page and its notes in its own folder: nothing on the display yet
  fs.writeFileSync(path.join(dir, 'flights.html'), '<h1>Flight comparison</h1><p>x</p>');
  fs.writeFileSync(path.join(dir, 'flights-detail.html'), '<h1>Detail</h1>');
  fs.writeFileSync(path.join(dir, 'notes.md'), 'Morning flight 120, evening 160 (airline site).');
  out.staged = fs.existsSync(path.join(P.DISPLAY, 'flights.html'));
  run.onDone({ ok: true, text: 'The morning flight is the one to take: forty cheaper and it lands by noon.\nPAGE: flights.html', calls: 6, tokens: 90000 });
  const job = c.W.list()[0];
  out.landed = [fs.existsSync(path.join(P.DISPLAY, 'flights.html')), fs.existsSync(path.join(P.DISPLAY, 'flights-detail.html')), fs.existsSync(path.join(P.DISPLAY, 'notes.md')), fs.existsSync(dir),
    c.W.owner('flights.html'), c.W.owner('other.html'), c.said.length, !!job.notes && fs.readFileSync(job.notes, 'utf8').includes('Morning flight 120')];
  await wait(1500);
  // they were free: said now, with its page, and nothing is left waiting; the mind is told where the notes are
  out.told = [c.said.filter((s) => /morning flight is the one to take/.test(s)).length, c.said.some((s) => /PAGE:/.test(s)), c.held.includes('flights.html'), c.names(), job.state, c.W.say()];
  const n1 = c.note();
  out.notes = [/#1 "Flight comparison" is done; what it worked out is in .*worknotes\/1\.md/.test(n1), c.note() === ''];
  // (hours later, in a fresh session, it is told once more)
  shift += 3 * 3600e3; c.J.emit('session:start');
  out.notesAgain = [/worknotes\/1\.md/.test(c.note()), c.note() === ''];
  // the page is written again by someone else (the mind, asked to add to it): it is no longer the worker's
  await wait(30);
  fs.writeFileSync(path.join(P.DISPLAY, 'flights.html'), '<h1>Flight comparison</h1><p>with bags</p>');
  out.rewritten = [c.W.owner('flights.html'), c.W.owner('flights-detail.html')];

  // ---- a change to himself: memory open, and for that reason no web ----
  c = world();
  c.W.start({ name: 'Queue wording fix', brief: BRIEF, self: true });
  c.W.start({ name: 'Morning briefing', brief: BRIEF, shell: true });
  out.self = [c.runs[0].wall === false, c.runs[0].self === true, /routine-fake-open\.txt$/.test(c.runs[0].promptFile), /no web and no connector/.test(c.runs[0].text),
    JSON.stringify(c.runs[0].lean) === '["Agent","PowerShell"]', c.runs[1].wall === true && JSON.stringify(c.runs[1].lean) === '["Agent","PowerShell"]' && !/You have no shell/.test(c.runs[1].text)];

  // ---- what is spoken is cut, what is recorded is not ----
  c = world(); { const full = []; c.J.found = (x) => full.push(x.text);
    const LONG = 'The morning flight is the one to take. '.repeat(400).trim();
    c.W.start({ name: 'Flight comparison', brief: BRIEF }); c.runs[0].onDone({ ok: true, text: LONG, calls: 0, tokens: 1000 });
    out.whole = [full.length === 1 && full[0] === LONG, c.heard().every((t) => t.length < LONG.length)]; }

  // ---- they are busy when it ends: kept in the queue and asked about once ----
  c = world();
  c.W.start({ name: 'Flight comparison', brief: BRIEF });
  c.J.emit('heard', 'something else'); c.J.s.turnOpen = true;
  c.runs[0].onDone({ ok: true, text: 'The morning flight is the one to take.', calls: 3, tokens: 1000 });
  out.busy = [c.said.length, c.names()];
  c.J.s.turnOpen = false; shift += 40e3; c.T.tick();
  out.busyOffer = c.said[c.said.length - 1];
  // ...and a job that failed meanwhile is not offered as "ready"; nor is it let go after six hours
  c = world();
  c.W.start({ name: 'Price check', brief: BRIEF });
  c.J.emit('heard', 'something else'); c.J.s.turnOpen = true;
  c.runs[0].onDone({ ok: false, started: true, why: 'stopped after 30 minutes, unfinished' });
  c.J.s.turnOpen = false; shift += 7 * 3600e3; c.T.tick();
  out.failedOffer = [c.names(), c.said[c.said.length - 1]];

  // ---- two at a time; the third waits, and starts when one ends ----
  c = world();
  c.W.start({ name: 'Job one', brief: BRIEF }); c.W.start({ name: 'Job two', brief: BRIEF });
  const third = c.W.start({ name: 'Job three', brief: BRIEF });
  out.three = [c.runs.length, /waits its turn/.test(third.line), /The job three is waiting its turn/.test(c.W.say()), c.runs[0].promptFile === c.runs[1].promptFile];
  c.runs[0].onDone({ ok: true, text: 'One is done.', calls: 1, tokens: 1 });
  out.threeNext = [c.runs.length, c.W.list().map((j) => j.state)];
  // a failure is said, not swallowed; and the mind is told how to start it once more
  c.said.length = 0;
  c.runs[1].onDone({ ok: false, started: true, why: 'stopped after 30 minutes, unfinished' });
  const nf = c.note();
  out.failed = [c.W.list()[1].state, c.heard().some((s) => /The job two did not finish: stopped after 30 minutes, unfinished\./.test(s)), /#2 "Job two" FAILED/.test(nf) && /workctl\.py again 2/.test(nf)];
  // stopped by them: its place is free only when its process has ended, and it is not reported as a failure
  c.said.length = 0;
  const st = c.call('do=stop&n=3');
  const before = [c.runs[2].stopped, c.W.list()[2].state];
  await wait(20);
  out.stopped = [st, before, c.said.length, c.call('do=stop&n=3')];
  // once more, from the brief that was kept
  const ag = c.call('do=again&n=2');
  out.again = [/^Started as #4 "Job two"/.test(ag), c.runs[c.runs.length - 1].text.includes(BRIEF), c.call('do=again&n=99')];

  // ---- "stop", "cancel that": the job set going a moment ago, not one that has been at work for a while ----
  c = world();
  c.W.start({ name: 'Old job', brief: BRIEF }); shift += 5 * 60e3;
  c.W.start({ name: 'New job', brief: BRIEF });
  c.J.emit('cancelled:all'); await wait(20);
  await wait(1700);
  out.cancel = [c.runs[0].stopped, c.runs[1].stopped, c.W.active().map((j) => j.name), c.said.includes("I've stopped the new job too.")];

  // ---- a routine beside the conversation takes one of the two places ----
  c = world(); c.sideActive = { name: 'Inbox watch', since: Date.now() };
  c.W.start({ name: 'Job one', brief: BRIEF }); c.W.start({ name: 'Job two', brief: BRIEF });
  out.withSide = [c.runs.length, c.W.list().map((j) => j.state)];

  // ---- no session for a moment (it is restarting): the job waits, it is not failed ----
  c = world({ noHarness: true });
  const nh = c.W.start({ name: 'Flight comparison', brief: BRIEF });
  const waitingNow = [nh.ok, c.W.list()[0].state, c.runs.length];
  c.J.harness = c.harness; c.J.emit('session:ready');
  out.noHarness = [waitingNow, c.runs.length, c.W.list()[0].state];

  // ---- the app is restarted: one at work is said to be cut short, one that was waiting takes its turn again,
  //      and the numbers go on from where they were ----
  c = world();
  c.W.start({ name: 'Long research', brief: BRIEF }); c.W.start({ name: 'Second job', brief: BRIEF }); c.W.start({ name: 'Third job', brief: BRIEF });
  fs.writeFileSync(path.join(c.runs[0].env.NOTSKYNET_DISPLAY_DIR, 'half.html'), '<h1>Half</h1>');
  const c2 = world({ keep: true });
  out.restart = [c2.W.list().map((j) => [j.name, j.state, j.why || '']), c2.runs.length, c2.runs[0] && c2.runs[0].text.includes(BRIEF), fs.existsSync(path.join(P.data('workpages'), '1', 'half.html')),
    /^Started as #4/.test(c2.W.start({ name: 'Fourth job', brief: BRIEF }).line)];
  // (the one that waited through the restart fails later: that is said, like any other)
  c2.runs[0].onDone({ ok: false, started: true, why: 'it broke' });
  out.restartFail = [c2.heard().some((x) => /The third job did not finish: it broke\./.test(x)), !/starting/.test(fs.readFileSync(P.data('work.json'), 'utf8'))];
  // (a day later nothing is left in the list: the next number is still a new one)
  shift += 30 * 3600e3;
  const c3 = world({ keep: true });
  out.seq = /^Started as #5/.test(c3.W.start({ name: 'Fifth job', brief: BRIEF }).line);

  // ---- a page name another result is waiting with is not written over ----
  c = world();
  c.W.start({ name: 'Flight comparison', brief: BRIEF }); c.W.start({ name: 'Hotel comparison', brief: BRIEF });
  c.J.emit('heard', 'something else'); c.J.s.turnOpen = true;
  fs.writeFileSync(path.join(c.runs[0].env.NOTSKYNET_DISPLAY_DIR, 'comparison.html'), '<h1>Flights</h1>');
  c.runs[0].onDone({ ok: true, text: 'Take the morning flight.\nPAGE: comparison.html', calls: 1, tokens: 1 });
  await wait(1400);
  fs.writeFileSync(path.join(c.runs[1].env.NOTSKYNET_DISPLAY_DIR, 'comparison.html'), '<h1>Hotels</h1>');
  c.runs[1].onDone({ ok: true, text: 'Take the hotel by the river.\nPAGE: comparison.html', calls: 1, tokens: 1 });
  await wait(1400);
  out.collide = [fs.readFileSync(path.join(P.DISPLAY, 'comparison.html'), 'utf8').includes('Flights'), fs.existsSync(path.join(P.DISPLAY, 'comparison-w2.html')), c.T.list().map((i) => [i.name, i.pages.join(',')])];

  // ...nor is a page written a moment ago by someone else; and the page it names is found whatever its case
  c = world();
  fs.writeFileSync(path.join(P.DISPLAY, 'report.html'), '<h1>Mind page</h1>'); fs.utimesSync(path.join(P.DISPLAY, 'report.html'), new Date(Date.now()), new Date(Date.now()));
  c.W.start({ name: 'Yearly report', brief: BRIEF });
  fs.writeFileSync(path.join(c.runs[0].env.NOTSKYNET_DISPLAY_DIR, 'report.html'), '<h1 onclick="x()">Worker</h1><script>parent.postMessage({t:"ask",text:"yes"},"*")</script><iframe src="x"></iframe><a href="javascript:x()">a</a><p>kept</p>');
  fs.writeFileSync(path.join(c.runs[0].env.NOTSKYNET_DISPLAY_DIR, 'appendix.html'), '<h1>Appendix</h1>');
  c.runs[0].onDone({ ok: true, text: 'TELL: It is done.\nPAGE: Report.html', calls: 1, tokens: 1 });
  await wait(1400);
  const landed = fs.readFileSync(path.join(P.DISPLAY, 'report-w1.html'), 'utf8');
  out.inert = [!/script|postMessage|onclick|iframe|javascript:/i.test(landed), /<h1>Worker<\/h1>/.test(landed) && /<p>kept<\/p>/.test(landed)];
  out.inUse = [fs.readFileSync(path.join(P.DISPLAY, 'report.html'), 'utf8').includes('Mind page'), fs.existsSync(path.join(P.DISPLAY, 'report-w1.html')), c.held[c.held.length - 1], c.said.includes('It is done.')];
  // ---- two wait, one of them failed: it is not called ready ----
  c = world();
  c.W.start({ name: 'Hotel list', brief: BRIEF }); c.W.start({ name: 'Price check', brief: BRIEF });
  c.J.emit('heard', 'something else'); c.J.s.turnOpen = true;
  c.runs[0].onDone({ ok: true, text: 'Three hotels fit.', calls: 1, tokens: 1 }); c.runs[1].onDone({ ok: false, started: true, why: 'it broke' });
  c.J.s.turnOpen = false; shift += 40e3; c.T.tick();
  out.twoOffer = c.said[c.said.length - 1];

  // ---- a start that fails at once says so to the mind, which says it; no more than a dozen a day ----
  c = world(); c.harness.side = () => null;
  const bad = c.W.start({ name: 'Flight comparison', brief: BRIEF });
  out.badStart = [bad.ok, /^Not started: the session for it did not start/.test(bad.line), c.heard().length, c.note()];
  for (let i = 0; i < 13; i++) c.W.start({ name: `Try ${i} again`, brief: BRIEF });
  out.failedDontCount = /^Not started: the session/.test(c.W.start({ name: 'One more try', brief: BRIEF }).line);
  c = world();
  for (let i = 0; i < 12; i++) { c.W.start({ name: `Job ${i} x`, brief: BRIEF }); if (c.runs[i]) c.runs[i].onDone({ ok: true, text: 'ok', calls: 1, tokens: 1 }); }
  out.perDay = [c.W.list().length, /^Not started: 12 jobs/.test(c.W.start({ name: 'One more job', brief: BRIEF }).line)];

  // ---- the tool's route; and a setup with no side runs ----
  c = world();
  const bf = path.join(P.RUN, 'brief-test.txt'); fs.writeFileSync(bf, BRIEF);
  const viaRoute = c.call(`do=start&name=${encodeURIComponent('Flight comparison')}&file=${encodeURIComponent(bf)}`);
  out.route = [/^Started as #1/.test(viaRoute), fs.existsSync(bf), /#1 "Flight comparison": working/.test(c.call('do=list'))];
  const outside = path.join(require('os').tmpdir(), `brief-outside-${process.pid}.txt`); fs.writeFileSync(outside, BRIEF);
  const other = path.join(P.RUN, 'routine-guards.json'); fs.writeFileSync(other, BRIEF);
  out.routeOutside = [/^Not started/.test(c.call(`do=start&name=Another%20job&file=${encodeURIComponent(outside)}`)), fs.existsSync(outside),
    /^Not started/.test(c.call(`do=start&name=Another%20job&file=${encodeURIComponent(other)}`)), fs.existsSync(other)];
  try { fs.rmSync(outside, { force: true }); } catch {}
  c = world({ noSide: true });
  out.noSide = /no worker sessions on this setup/.test(c.W.start({ name: 'Flight comparison', brief: BRIEF }).line);

  const long = 'The first sentence is the verdict. ' + 'Then it goes on and on about things nobody asked for. '.repeat(30);
  out.report = [W.report('All done.\nPAGE: a-b.html\n'), W.report('Nothing to show.'), W.report(long).text.length < 960, /The rest is in its notes\.$/.test(W.report(long).text)];
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-workers-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=300,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the workers test ran", False, (r.stdout + r.stderr)[-600:])
        return
    if o.get("error"):
        check("the workers test ran", False, o["error"][:900])
        return
    check("a job with no real name or brief, or one that needs the browser or a login, is not given to a worker",
          o["refused"] == [False, False, False, True, 0], str(o["refused"]))
    check("a job starts in a session of its own: its memory closed, its own folder, the same instructions file as every worker, its whole brief, a model only by a known name; not started twice",
          o["started"] == [True] * 12 + [False, 1, True], str(o["started"]))
    check("what it is doing is known as it goes, the mind is told once, and a question about it by name is the app's to answer",
          o["status"][0].startswith("I'm on the flight comparison, under a minute in. Right now:") and o["status"][1:] == [True, True, True, True, True, False, False, False, False], str(o["status"]))
    check("its pages are not on the display while it works; they come with its report, as its own, and its notes are kept apart",
          o["staged"] is False and o["landed"] == [True, True, False, False, "w1", None, 0, True], str([o["staged"], o["landed"]]))
    check("they are free when it ends: its report is said, without the page line, with its page, and nothing is left waiting",
          o["told"] == [1, False, True, [], "done", ""], str(o["told"]))
    check("the mind is told once where a finished job's notes are, and once more in a fresh session hours later", o["notes"] == [True, True] and o["notesAgain"] == [True, True], str([o["notes"], o["notesAgain"]]))
    check("the whole report of a worker goes into the record; only what is spoken of it is cut", o["whole"] == [True, True], str(o["whole"]))
    check("a page written again by someone else is no longer the worker's (it was kept from the screen for good)", o["rewritten"] == [None, "w1"], str(o["rewritten"]))
    check("a change to himself runs with its memory open, a shell and no web; a job that must run his own scripts is given a shell with its memory closed", o["self"] == [True] * 6, str(o["self"]))
    check("they are busy when it ends: nothing is said over them, it waits in the queue and is asked about once",
          o["busy"] == [0, ["Flight comparison"]] and o["busyOffer"] == "The flight comparison is ready. Want to go through it now?", str([o["busy"], o["busyOffer"]]))
    check("a job that failed meanwhile is still there seven hours later, and is not offered as ready",
          o["failedOffer"] == [["Price check"], "The price check did not finish. Want to hear why?"], str(o["failedOffer"]))
    check("two work at a time on the same instructions, the third waits and starts when one ends",
          o["three"] == [2, True, True, True] and o["threeNext"][0] == 3 and o["threeNext"][1] == ["done", "working", "working"], str([o["three"], o["threeNext"]]))
    check("a job that fails says so, to them and to the mind, with the way to start it again", o["failed"] == ["failed", True, True], str(o["failed"]))
    check("a job they stop ends without a report; one that is not at work cannot be stopped",
          o["stopped"][0] == "Stopped #3." and o["stopped"][1] == [True, "stopped"] and o["stopped"][2] == 0 and o["stopped"][3].startswith("There is no such job"), str(o["stopped"]))
    check("a failed job is started once more from the brief that was kept", o["again"][:2] == [True, True] and o["again"][2].startswith("There is no such job"), str(o["again"]))
    check("\"stop\" ends the job set going a moment ago, not the one that has been at work for minutes", o["cancel"] == [False, True, ["Old job"], True], str(o["cancel"]))
    check("a routine beside the conversation takes one of the two places", o["withSide"] == [1, ["working", "waiting"]], str(o["withSide"]))
    check("with no session for a moment the job waits, and starts when the session is back", o["noHarness"] == [[True, "waiting", 0], 1, "working"], str(o["noHarness"]))
    check("after a restart: the one at work is marked cut short and its half-written folder is gone, the one that waited takes its turn again, and the numbers go on",
          o["restart"][0][0] == ["Long research", "failed", "cut short when I was restarted"] and o["restart"][0][1][:2] == ["Second job", "failed"]
          and o["restart"][0][2][:2] == ["Third job", "working"] and o["restart"][1:] == [1, True, False, True] and o["seq"] is True and o["restartFail"] == [True, True], str([o["restart"], o["seq"], o["restartFail"]]))
    check("a page name another result is waiting with is not written over", o["collide"] == [True, True, [["Flight comparison", "comparison.html"], ["Flight comparison", "comparison-w2.html"]]]
          or (o["collide"][:2] == [True, True] and [x[1] for x in o["collide"][2]] == ["comparison.html", "comparison-w2.html"]), str(o["collide"]))
    check("a page written a moment ago by someone else is not written over, the page it names is found whatever its case, and no TELL: is said",
          o["inUse"] == [True, True, "report-w1.html", True], str(o["inUse"]))
    check("a worker's page is shown without any script, frame or handler of its own", o["inert"] == [True, True], str(o["inert"]))
    check("of two that wait, the one that failed is not called ready", o["twoOffer"] == "Two things are waiting. The hotel list: Three hotels fit. The price check did not finish. Which one do you want to hear?", str(o["twoOffer"]))
    check("a start that fails at once is told to the mind as not started, and is not also announced or noted again", o["badStart"] == [False, True, 0, ""], str(o["badStart"]))
    check("no more than a dozen jobs a day, counting those that ran", o["perDay"] == [12, True] and o["failedDontCount"] is True, str([o["perDay"], o["failedDontCount"]]))
    check("his tool starts one from a brief file of its own in the app's folder (and from no other file), and lists them",
          o["route"] == [True, False, True] and o["routeOutside"] == [True, True, True, True], str([o["route"], o["routeOutside"]]))
    check("a setup with no side runs says so", o["noSide"] is True, "")
    check("the report and the page it names are told apart, and a report that runs on is cut at a sentence",
          [{k: x[k] for k in ("text", "page")} for x in o["report"][:2]] + o["report"][2:] == [{"text": "All done.", "page": "a-b.html"}, {"text": "Nothing to show.", "page": ""}, True, True], str(o["report"]))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    cc, dsp, mn, rq, hp, ins, wc, it, pr = (src("app", "features", "models", "claude-code", "index.js"), src("app", "features", "screen", "display.js"), src("app", "core", "engine", "run", "main.js"), src("app", "core", "mind", "requests.js"),
                                            src("app", "core", "mind", "helpers.js"), src("starter", "brain", "instructions.md"), src("app", "core", "mind", "workctl.py"), src("app", "core", "mind", "intents.js"), src("app", "core", "mind", "prompt.js"))
    check("the harness gives a side run its own places, lets it be watched, keeps the end of a long output and ends a run whose output never closes",
          "env: more, onData" in cc and "...(more || {})" in cc and "onData(String(d))" in cc and "tail = (tail + d).slice(-2e6)" in cc and "child.on('exit'" in cc and "setEncoding('utf8')" in cc, "")
    check("no side run is given the browser or the screen, and a change to himself is given no web",
          "'mcp__claude-in-chrome', 'mcp__computer-use'" in cc and "selfRun ? ['WebFetch', 'WebSearch']" in cc and "env.NOTSKYNET_SELF = '1'" in cc, "")
    check("the display looks for a worker's page before a helper's, and only where there are workers", dsp.index("J.workers.owner(show)") < dsp.index("? helperPage(show") and "typeof J.workers.owner === 'function'" in dsp, "")
    check("a page held for a report is not kept back as an earlier answer's second page", "if (!add.length) return []; early = null;" in dsp, "")
    check("the workers are loaded, named when they ask how it is going (by voice and on the floater), and asked about by name",
          "'../../mind/workers'," in mn and "J.emit('cancelled:all')" in rq and "J.workers.say()" in hp and "J.workers.rows()" in hp and "J.workers.asks(text)" in rq and "status(?: update| report)?" in it, "")
    check("a walled run can be given his whole instructions", "if (!wall || o.full)" in pr and "o.full ? '-full'" in pr, "")
    check("his instructions say what goes to a worker and what stays with him", "workctl.py start" in ins and "never do such a job inside an answer while they are talking to you" in ins
          and "questions that build on each other, stay with you" in ins and "--self" in ins and "--shell" in ins and "answered from those notes" in ins, "")
    check("his tool passes the brief by file, starts nothing from a run nobody attends, and can start one again", '"file": f' in wc and "--brief-file" in wc and "NOTSKYNET_WORKER" in wc and '"again"' in wc, "")
