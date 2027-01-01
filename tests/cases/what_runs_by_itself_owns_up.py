"""26 Dec 2026, a week of logs. "I don't want that, remove it" was said of a line the app had spoken by itself, and the
mind, which had never seen that line, took it to be about its own last answer. A check that failed every time was run
again after every restart and nobody was told; one deadline was tried on the phone again each minute, because "in 57
minutes" and "in 55 minutes" are different words; and a limit that names no end was said to end in an hour. Here, with
the real modules: the app's line, and an offer it let go with the command that declines it, go with what they say next,
once; a check that fails three times stops and says so once, across a restart; a deadline goes to the phone at most
twice, and never over a question that waits for a yes; a limit with no end says so, and unasked work waits longer each
time until something works; the night's list of faults is made by code; and "open the lease" is one command."""
import datetime as dt, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const { mock } = require('node:test');
const root = process.argv[1], cp = require('child_process');
let phoneErr = 'the phone is not reachable', runs = [], failing = true;
cp.spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.stdin = { write: () => true, end: () => {} }; return p; };
cp.execFile = (exe, args, o, cb) => { const a = (args || []).map(String); runs.push(a);
  if (typeof cb !== 'function') return;
  if (/notify\.py$/.test(a[0])) return cb(null, JSON.stringify({ ok: !phoneErr, error: phoneErr }), '');
  if (/bad\.py$/.test(a[0]) && failing) return cb(Object.assign(new Error('Command failed\nValueError: no board'), { code: 1 }), '', '');
  cb(null, '', ''); };
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 22, 10, 0).getTime() });
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
fs.mkdirSync(path.dirname(P.data('nudge-state.json')), { recursive: true }); fs.mkdirSync(path.dirname(P.data('deadlines.json')), { recursive: true });
const flush = async () => { for (let i = 0; i < 40; i++) await Promise.resolve(); };
const out = {};
(async () => {
  // ---- the app's own line goes with their next words ----
  const hs = {}, sent = [], logs = [];
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: {}, s: { earState: 'standby', turnOpen: false, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)), onMessage: () => {}, route: () => {}, clients: new Set(), bootAt: Date.now() - 600e3,
    walkthroughActive: () => false, setStatus: () => {}, send: () => {}, hasMain: () => false, lastRequest: () => ({}), harness: { interrupt: () => {}, handleError: () => false, errorLine: () => '' }, tellEar: () => {},
    healer: { note: () => {}, incident: () => {}, resting: () => 0 }, sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => sent.push(t), queueRequest: () => {}, readBody: () => {}, runLocal: () => {},
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, helpers: { scan: () => {}, list: () => [], active: () => [] } };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  for (const f of ['app/features/voice/speech.js', 'app/core/mind/replies.js', 'app/core/mind/requests.js']) require(path.join(root, f))(J);
  const ask = (t) => { const n = sent.length; J.submit(t); const r = sent.slice(n).join(' || '); J.s.thinking = false; J.s.turnOpen = false; return r; };
  let no = 0;
  J.say('Three subscriptions renew [this] week. Shall we look?', { interrupt: false });
  J.offer('Review my subscriptions with me.', 45000, () => { no++; }, 'PY D:/made-up/admin.py later');
  out.offer = ask("I don't want that, remove it");
  out.once = ask('and what is the capital of Peru');
  J.say('Shall we look?', {}); J.offer('Review my subscriptions with me.', 45000, () => { no++; }, 'PY D:/made-up/admin.py later');
  out.plainNo = [ask('no'), no];
  mock.timers.tick(200e3);
  J.say('The parcel is here.', {}); mock.timers.tick(121e3);
  out.old = ask('and what is the capital of Chile');
  J.say('The parcel is here.', {}); mock.timers.tick(31 * 60e3); out.older = ask('and of Peru');
  J.say('The parcel is here.', {}); J.say('Santiago is the capital.', { part: true });
  out.afterMind = ask('how many people live in that place');
  J.s.thinking = true; J.say('Still on it.', { wait: true }); J.s.thinking = false;
  out.waitLine = ask('and how high is it above the sea');
  // ---- a check that keeps failing ----
  mock.timers.reset(); mock.timers.enable({ apis: ['Date'], now: new Date(2026, 11, 22, 11, 0).getTime() });
  const A = require(path.join(root, 'app/core/engine/plugs/abilities.js')), { Nudger } = require(path.join(root, 'app/features/reminders/nudger.js'));
  const bad = P.data('bad.py'); fs.mkdirSync(path.dirname(bad), { recursive: true }); fs.writeFileSync(bad, '');
  A.nudges = () => [{ name: 'board', run: [bad], every: 5, hours: [0, 24], repeat: 20 }];
  const told = [], said = [], phone = [], nlogs = [], st = { asking: false, here: true };
  const mk = () => new Nudger({ say: (t) => { said.push(t); return true; }, isSpeaking: () => false, isMuted: () => false, isThinking: () => false, log: (m) => nlogs.push(m), cap: () => 3, checks: () => ['x is broken'], showPage: () => {},
    announce: (t) => told.push(t), asking: () => st.asking, unheard: () => (st.here ? '' : 'away'), present: () => st.here, phoneOk: () => true, phone: (t, key) => J.notifyPhone(t, { key }) });
  const badRuns = () => runs.filter((a) => /bad\.py$/.test(a[0])).length;
  let n = mk(); await n.tick(); n = mk(); await n.tick();
  out.restart = badRuns();                                            // (a restart does not run it again before its time)
  for (let i = 0; i < 5; i++) { mock.timers.tick(6 * 60e3); n = mk(); await n.tick(); }
  out.stopped = { runs: badRuns(), told: told.slice(), logged: nlogs.filter((l) => /^nudge check failed/.test(l)) };
  mock.timers.tick(24 * 3600e3); n = mk(); await n.tick(); out.dayOn = [badRuns(), told.length];
  failing = false; fs.utimesSync(bad, new Date(2026, 11, 23), new Date(2026, 11, 23)); mock.timers.tick(6 * 60e3); await n.tick();
  out.mended = [badRuns(), Object.keys(n.fails).length];
  // ---- the phone, and a deadline over an open question ----
  J.abilities = { notifier: () => ['D:/made-up/notify.py'] }; J.announce = (t) => told.push(t); told.length = 0;
  require(path.join(root, 'app/features/presence/notify.js'))(J); J.present = () => st.here;
  st.here = false; runs = [];
  fs.writeFileSync(P.data('deadlines.json'), JSON.stringify([{ text: 'The call with the plumber', due: Date.now() / 1000 + 58 * 60, lead: [60] }]));
  n = mk();
  for (let i = 0; i < 40; i++) { mock.timers.tick(60e3); await n.tick(); await flush(); }
  out.phone = { tries: runs.filter((a) => /notify\.py$/.test(a[0])).map((a) => a[1]), told: told.slice(), said: said.slice() };
  st.here = true; st.asking = true; n.lastNudge = 0; await n.tick(); out.overQuestion = said.length;
  n.selfCheck(2); st.here = false; out.selfCheckAway = said.length; n.selfCheck(2); out.selfCheckAway2 = said.length;
  st.here = true; st.asking = false; n.lastNudge = 0; await n.tick(); out.saidAfter = said[said.length - 1];
  // ---- a limit that names no end ----
  const uh = {}, uJ = { P, log: () => {}, on: (e, f) => { uh[e] = f; }, emit: () => {} };
  const U = () => { require(path.join(root, 'app/features/models/usage.js'))(uJ); return uJ.usage; };
  let u = U(); const waits = [];
  for (let i = 0; i < 7; i++) { const r = u.limit(null); waits.push([(r.until - Date.now()) / 3600e3, r.known]); if (i === 2) u.limit(null); mock.timers.tick(r.until - Date.now() + 1000); u.out(); if (i === 1) u = U(); }
  out.waits = waits;
  u.ok(); out.afterOk = (u.limit(null).until - Date.now()) / 3600e3; u.ok();
  const kn = u.limit(Date.now() + 5 * 3600e3), unk = u.limit(null); out.knownKept = [kn.known, unk.known, unk.until === kn.until];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 900) })); process.exit(0); });
"""

OPEN = r"""import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import files as F
opened, d = [], sys.argv[2]
os.startfile = lambda p: opened.append(os.path.basename(p))
hit = lambda n: {"path": os.path.join(d, n), "t": time.time(), "size": 5}
for names in (["lease.pdf"], ["lease.pdf", "lease 2.pdf"], ["lease.exe"], []):
    F.find = lambda words, *a, names=names: ([hit(n) for n in names], len(names), "index")
    F.main(["open", "the", "lease"]); print("==")
print(json.dumps(opened))
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-owns-up-")
    env = dict(os.environ, NOTSKYNET_HOME=home, ASSISTANT="1", PYTHONUTF8="1", PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-600:]); return
    if o.get("error"):
        check("ran", False, o["error"]); return
    a = o["offer"]
    check("what the app said by itself goes with their next words, quoted without brackets", 'The app itself said to them, not you, in this order: "Three subscriptions renew (this) week. Shall we look?" (just now).' in a, a)
    check("...with the offer that is let go and the one command that declines it", "PY D:/made-up/admin.py later" in a and "Review my subscriptions" in a and a.endswith("remove it"), a)
    check("...once", o["once"] == "and what is the capital of Peru", o["once"])
    check("a plain no still goes to whoever offered, and nothing to the mind", o["plainNo"] == ["", 1], str(o["plainNo"]))
    check("after two minutes, or once the mind has spoken, it is no longer what \"that\" is about, but he still knows he said it: asked about a reminder, he had denied it",
          all("The parcel is here." in o[k] and "about the last of them" not in o[k] for k in ("old", "afterMind")), str([o["old"], o["afterMind"]]))
    check("...not after half an hour, and never a wait line of a turn", all("The app itself said" not in o[k] for k in ("older", "waitLine")), str([o["older"], o["waitLine"]]))
    s = o["stopped"]
    check("a check is not run again because of a restart", o["restart"] == 1, str(o["restart"]))
    check("a check that fails is in the log with why; after three in a row it is stopped, and that is said once", s["runs"] == 3 and len(s["told"]) == 1 and "board" in s["told"][0]
          and len(s["logged"]) == 3 and "ValueError: no board" in s["logged"][0], str(s))
    check("...and it runs again once its file has changed", o["mended"] == [5, 0], str(o["mended"]))
    check("...or once a day, without saying it again", o["dayOn"] == [4, 1], str(o["dayOn"]))
    p = o["phone"]
    check("one deadline is tried on the phone at most twice, whatever minute it names", len(p["tries"]) == 2 and p["tries"][0] != p["tries"][1], str(p))
    check("...then it is said, once, that notes do not arrive", len(p["told"]) == 1 and "phone" in p["told"][0], str(p["told"]))
    check("nothing is said over a question that waits for a yes; the deadline comes right after", o["overQuestion"] == len(p["said"]) and "plumber" in o["saidAfter"], str(o))
    check("the startup check is said to somebody, not to an empty room", o["selfCheckAway"] == o["overQuestion"] + 1 and o["selfCheckAway2"] == o["selfCheckAway"], str(o))
    check("a limit with no end: one hour, two, four, up to a day, kept across a restart, and their own tries do not stretch it",
          [w[0] for w in o["waits"]] == [1, 2, 4, 8, 16, 24, 24] and not any(w[1] for w in o["waits"]), str(o["waits"]))
    check("...one success starts it over, and a time that was given stays", o["afterOk"] == 1 and o["knownKept"] == [True, True, True], str([o["afterOk"], o["knownKept"]]))
    idx = open(os.path.join(ROOT, "app", "features", "models", "claude-code", "index.js"), encoding="utf-8").read()
    check("he says that the end is not known", "and it doesn't say until when" in idx and "I don't know when that ends" in idx, "")

    # ---- the night's list ----
    for d in ("core", "core/routine"):
        if os.path.join(ROOT, "app", *d.split("/")) not in sys.path: sys.path.insert(0, os.path.join(ROOT, "app", *d.split("/")))
    import faults
    now = dt.datetime(2026, 12, 22, 20, 0); at = lambda m: now - dt.timedelta(minutes=m)
    log = [(at(i), "display: commute.html written by a routine (not shown: no answer is presenting it)") for i in range(60)] + [(at(5), "display: once.html written (not shown)")]
    log += [(at(9), "nudge check failed (1 in a row): board: exit 1"), (at(3), "nudge check failed (2 in a row): board: exit 1"), (at(2), "reply: the check failed")]
    heals = [{"t": at(m).timestamp(), "part": "voice", "why": "exit code 1", "repair": True} for m in (30, 20, 10)] + [{"t": at(m).timestamp(), "part": "orb", "why": "x"} for m in (200, 10)]
    l = faults.faults(log, heals, ["2026-12-22 10:00:00  Edit  'D:/made-up/a.md'"], now - dt.timedelta(days=1))
    check("the night's list names a check that failed, a restart that did not help and a page written over and over, and nothing else",
          len(l) == 3 and l[0].startswith("failed 2 times") and "voice, 3 repairs" in l[1] and l[2] == "written 60 times on 2026-12-22: commute.html", str(l))
    skill = open(os.path.join(ROOT, "starter", "brain", "skills", "self-improve", "SKILL.md"), encoding="utf-8").read()
    q = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "evolve", "faults.py")], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    check("...and the nightly review reads it", "EVOLVE/faults.py" in skill and "`EVOLVE` means `{PRODUCT}/app/core/evolve`" in skill and q.returncode == 0 and bool(q.stdout.strip()), q.stdout + q.stderr[-300:])

    # ---- one command for "open the lease" ----
    r = subprocess.run([sys.executable, "-c", OPEN, os.path.join(ROOT, "app", "features", "abilities", "pc"), home], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    parts = r.stdout.split("==")
    check("a file is found and opened in one command when only one fits; two, a program or none: nothing is opened, and it says so",
          len(parts) == 5 and json.loads(parts[4]) == ["lease.pdf"] and parts[0].strip().startswith("Opened lease.pdf") and "Nothing was opened" in parts[1] and "Nothing was opened" in parts[2] and "I found no" in parts[3], r.stdout + r.stderr[-400:])
