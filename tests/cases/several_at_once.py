"""14 Dec 2026, the week of 8-14 Dec: of 26 results put in the queue only 5 were presented, and only 3 of 13 offers got
a yes. When several waited the offer only named them ("Two things are ready: X and Y. Want one now?"), so each had to be
asked for in turn to learn anything of it. And a full "stop" killed every background job whatever its age and had the
mind stop every helper, though a bare "stop" over his voice already spared a helper at work for more than a minute.
Now the offer of several says what each came to, in a sentence of its own report, and asks which to open (mind/tray.js);
and "stop" spares a background job at work for more than a minute that the stopped request did not start, until a second
stop, "stop everything" or "abort" (mind/requests.js)."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1];
const killed = [];
require('child_process').execFile = (cmd, args, cb) => { killed.push(args[args.length - 1]); if (cb) cb(null); };   // (taskkill: nothing is killed here)
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function world(withRequests) {
  try { fs.rmSync(P.data('queue.json'), { force: true }); } catch {}
  const hs = {};
  const c = { said: [], logs: [], held: [], shown: [], sent: [], routes: {}, speaking: false, lastSay: 0, lastEnd: '', helpers: [] };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: (t) => { c.said.push(t); c.lastSay = Date.now(); c.lastEnd = t; return true; }, isSpeaking: () => c.speaking, isMuted: () => false,
    lastSayAt: () => c.lastSay, lastSpokenEnd: () => c.lastEnd, lastSpoken: () => c.lastEnd, route: (p, f) => { c.routes[p] = f; },
    walkthroughActive: () => false, send: () => {}, harness: { interrupt: () => {} }, hush: () => {},
    sessionUp: () => true, sessionReady: () => !!withRequests, sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} },
    pageTitle: () => '', pageNarrated: () => false, takeHeldAlone: () => [], holdPages: (ids) => { c.held.push(...ids); return ids; }, presentPage: (id) => { c.shown.push(id); return true; },
    helpers: { scan: () => {}, list: () => c.helpers, active: () => c.helpers.filter((h) => h.state === 'working') } };
  require(path.join(root, 'app/core/mind/replies.js'))(J);
  require(path.join(root, 'app/core/mind/tray.js'))(J);
  if (withRequests) require(path.join(root, 'app/core/mind/requests.js'))(J);
  c.J = J; c.T = J.tray;
  // a result that comes while an answer is being made: kept, and offered when it is over
  c.result = (o) => { J.s.turnOpen = true; const it = c.T.result(o); J.s.turnOpen = false; return it; };
  c.last = () => c.said[c.said.length - 1];
  c.presented = () => c.logs.filter((l) => /^queue: presenting/.test(l)).map((l) => /"([^"]+)"/.exec(l)[1]);
  return c;
}
const FLIGHTS = 'The morning flight is the cheapest by forty euros and the evening one is direct. The page compares all three of them side by side.';
const FLATS = 'The flat search is done: seventeen new flats fit what you want and fifty three were passed over, with the two best both in the same street. The shortlist is refreshed.';
(async () => {
  const out = {};
  // ---- two wait: what each came to, a sentence each, then which to open ----
  let c = world();
  c.result({ name: 'Flight prices', text: FLIGHTS, worker: 1 }); c.result({ name: 'Flat search', text: FLATS, worker: 2 });
  c.T.tick();
  out.two = [c.said.slice(), c.T.list().map((i) => i.offered)];
  c.T.tick(); out.once = c.said.length;
  // a yes does not say which; its name does, and the other is "the next one"
  out.yes = [c.T.hear('yes'), c.last()];
  c.lastEnd = c.last();
  out.named = [c.T.hear('the flights one'), c.presented(), c.T.list().map((i) => i.name)];
  // "all of them": one after the other, as before
  c = world();
  c.result({ name: 'Flight prices', text: FLIGHTS, worker: 1 }); c.result({ name: 'Flat search', text: FLATS, worker: 2 });
  c.T.tick();
  out.all = [c.T.hear('all of them'), c.presented()];
  // "later": they stay
  c = world();
  c.result({ name: 'Flight prices', text: FLIGHTS, worker: 1 }); c.result({ name: 'Flat search', text: FLATS, worker: 2 });
  c.T.tick();
  out.later = [c.T.hear('later'), c.T.list().map((i) => i.declined)];
  // ---- one that did not finish is said so; one with no report keeps its name; a long sentence is cut short ----
  c = world();
  c.result({ name: 'Hotel list', text: 'Three hotels fit.', worker: 1 });
  c.result({ name: 'Price check', text: 'It broke on the second page.', worker: 2, failed: true });
  c.T.addPages(['budget-2026.html']);
  c.T.tick();
  out.mixed = c.last();
  c = world();
  c.result({ name: 'Parcel tracking', text: 'One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty. More.', worker: 1 });
  c.result({ name: 'Hotel list', text: 'Three hotels fit.', worker: 2 });
  c.T.tick();
  out.cut = c.last();
  // ---- nothing to say of any of them: the question as it was; a short one alone is told ----
  c = world();
  c.result({ name: 'Flight prices', worker: 1 }); c.result({ name: 'Flat search', worker: 2 });
  c.T.tick();
  out.bare = c.last();
  c = world();
  c.result({ name: 'Flight prices', text: FLIGHTS, worker: 1 });
  c.T.tick();
  out.one = c.last();

  // ---- "stop": a background job at work for a while, not started by what is stopped, carries on ----
  const jd = P.data('jobs'); fs.mkdirSync(jd, { recursive: true });
  const job = (name, pid, agoMs) => { const f = path.join(jd, `${name}.running`); fs.writeFileSync(f, String(pid)); const t = new Date(Date.now() - agoMs); fs.utimesSync(f, t, t); };
  const left = () => fs.readdirSync(jd).filter((f) => f.endsWith('.running')).map((f) => f.replace('.running', '')).sort();
  const clear = () => { for (const f of fs.readdirSync(jd)) fs.rmSync(path.join(jd, f), { force: true }); killed.length = 0; };
  // the request being stopped began two minutes ago: the job it started ninety seconds ago is its own
  c = world(true); clear();
  job('backup', 4001, 5 * 60e3); job('its-own', 4002, 90e3); job('just-now', 4003, 5e3);
  c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now() - 120e3;
  c.J.cancelJob();
  out.stop = [killed.slice().sort(), left(), c.logs.filter((l) => /^spared background job backup \(at work for 5 min/.test(l)).length, c.J.s.turnOpen, c.logs.includes('job cancelled')];
  // a second stop within ten seconds: everything
  killed.length = 0; c.J.cancelJob();
  out.second = [killed.slice(), left()];
  // said, with nothing open: "stop" spares it; "abort", "stop everything", "cancel everything" do not
  const say = (text) => { const w = world(true); clear(); job('backup', 4001, 5 * 60e3); job('just-now', 4003, 5e3); w.J.submit(text); return [killed.slice().sort(), left()]; };
  out.said = [say('stop'), say('Assistant, cancel that'), say('abort'), say('stop everything'), say('cancel everything')];
  out.notStop = (() => { const w = world(true); clear(); job('backup', 4001, 5 * 60e3); w.J.submit('cancel everything on Friday in my calendar'); return [killed.length, left(), w.sent.length]; })();
  // nothing else there to stop: the word is meant for the job, and it stops
  out.alone = (() => { const w = world(true); clear(); job('backup', 4001, 5 * 60e3); w.J.submit('stop'); return [killed.slice(), left()]; })();
  // "stop talking": the answer only, as before
  out.quiet = (() => { const w = world(true); clear(); job('just-now', 4003, 5e3); w.J.submit('stop talking'); return [killed.length, left()]; })();
  // the helpers: one at work for five minutes is not the mind's to stop; one started a moment ago is, by name
  c = world(true); clear();
  c.helpers = [{ id: 'a', what: 'Flat search', state: 'working', started: Date.now() - 5 * 60e3, lastAt: Date.now() }];
  // (14 Dec 2026, review: his voice alone is not "something else to stop"; an answer being made is. tests/cases/stop_says_what_it_spared.py)
  c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now() - 10e3; c.J.cancelJob();
  let d = world(true);
  d.helpers = [{ id: 'a', what: 'Flat search', state: 'working', started: Date.now() - 5 * 60e3, lastAt: Date.now() }, { id: 'b', what: 'Flight prices', state: 'working', started: Date.now() - 5e3, lastAt: Date.now() }];
  d.J.cancelJob();
  let e = world(true);
  e.helpers = [{ id: 'a', what: 'Flat search', state: 'working', started: Date.now() - 5 * 60e3, lastAt: Date.now() }];
  e.J.cancelJob({ all: true });
  await sleep(1500);
  out.helpers = [c.sent.length, c.logs.some((l) => /^spared 1 helper at work for more than a minute: Flat search$/.test(l)),
    d.sent.length === 1 && /said stop\. Silently stop only the background agent started a moment ago/.test(d.sent[0]) && d.sent[0].includes('"Flight prices"') && !d.sent[0].includes('Flat search'),
    e.sent.length === 1 && /Silently stop any background agent or task still running/.test(e.sent[0])];
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-several-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120,
                       env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stdout + r.stderr)[-400:])
        return
    if o.get("error"):
        check("the test ran", False, o["error"][:400])
        return
    check("two results wait: the one question says what each came to, in a sentence of its own report, and asks which to open",
          o["two"] == [["Two things are ready. The flight prices: The morning flight is the cheapest by forty euros and the evening one is direct. "
                        "The flat search is done: seventeen new flats fit what you want and fifty three. Which one do you want to hear?"], [1, 1]] and o["once"] == 1, str([o["two"], o["once"]]))
    check("a yes is asked which, and its name presents it, as before", o["yes"] == [True, "Which one: the flight prices or the flat search?"]
          and o["named"] == [True, ["Flight prices"], ["Flat search"]], str([o["yes"], o["named"]]))
    check("\"all of them\" and \"later\" work as before", o["all"] == [True, ["Flight prices"]] and o["later"] == [True, [True, True]], str([o["all"], o["later"]]))
    check("one that did not finish is said so, with nothing of its report; one with no report keeps its name",
          o["mixed"] == "Three things are waiting. The hotel list: Three hotels fit. The price check did not finish. The budget 2026 is ready. Which one shall I open?", str(o["mixed"]))
    check("a long first sentence is cut to about fifteen words",
          o["cut"] == "Two things are ready. The parcel tracking: One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen. The hotel list: Three hotels fit. Which one do you want to hear?", str(o["cut"]))
    check("with no report to quote, the question is the one it was; one short answer alone is told, not announced",
          o["bare"] == "Two things are ready: the flight prices and the flat search. Want one now?" and o["one"].startswith("The morning flight"), str([o["bare"], o["one"]]))
    check("\"stop\" ends the job started a moment ago and the one the stopped request started; one at work for five minutes carries on, and the log says so",
          o["stop"] == [["4002", "4003"], ["backup"], 1, False, True], str(o["stop"]))
    check("a second stop within ten seconds stops that one too", o["second"] == [["4001"], []], str(o["second"]))
    spared, everything = [["4003"], ["backup"]], [["4001", "4003"], []]
    check("with nothing else to stop, \"stop\" stops the job at work", o["alone"] == [["4001"], []], str(o["alone"]))
    check("said: \"stop\" and \"cancel that\" spare it; \"abort\", \"stop everything\" and \"cancel everything\" stop everything",
          o["said"] == [spared, spared, everything, everything, everything], str(o["said"]))
    check("a sentence that only begins like it is not a stop; \"stop talking\" still touches no job", o["notStop"][0] == 0 and o["notStop"][1] == ["backup"] and o["quiet"] == [0, ["just-now"]],
          str([o["notStop"], o["quiet"]]))
    check("the mind is not asked to stop a helper at work for a while; it is asked for the one just started, by name; everything on \"stop everything\"",
          o["helpers"] == [0, True, True, True], str(o["helpers"]))
