"""26 Dec 2026: asked for an episode in the morning, he spoke first of fixes from the night. What a routine had found was
put beside whatever they asked next, with "answer first, then say it" (replies.js, watch.js) or "before anything else"
(schedule.js), and the replies opened with it. Here, with the real replies.js, schedule.js, watch.js and tray.js: a
request carries nothing of what was kept; it waits in the queue (mind/tray.js), and comes in the pause after the
answer, once, or when they ask what there is. What the nightly review says of its own fixes goes nowhere: their record
says it (tests/cases/only_fixes_that_wait.py). And the first start of an instance from before that record."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { mock } = require('node:test');
const root = process.argv[1];
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 26, 10, 0).getTime() });
const later = (ms) => { for (let i = 0; i < ms; i += 1000) mock.timers.tick(1000); };
const flush = async () => { for (let i = 0; i < 8; i++) await Promise.resolve(); };
function make(dir) {
  dir = dir || fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-first-'));
  const h = {}, said = [], logs = [], st = { idle: 900, last: 0 };
  const J = { L: { ...require(path.join(root, 'app/core/engine/run/local.js')) }, settings: {}, s: { thinking: false, turnOpen: false, lastUserText: '', earState: 'standby', lastSubmit: 0 },
    P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '', is: 'are' }), data: (...p) => path.join(dir, ...p), fwd: (x) => String(x).replace(/\\/g, '/'), PRESENCE: path.join(root, 'app/features/presence'), REMINDERS: path.join(root, 'app/features/presence'), RUNS: path.join(root, 'app/features/presence'), EVOLVE: path.join(root, 'app/features/presence'), MIND: path.join(root, 'app/core/mind'), PY: 'python', ROOT: root, BRAIN: dir, CONFIG: dir, STATE: dir },
    log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {}, route: () => {}, save: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).slice().forEach((f) => f(a)); },
    say: (t) => { said.push(t); st.last = Date.now(); return true; }, isMuted: () => false, isSpeaking: () => false, hasMain: () => false, present: () => st.idle < 300, lastSayAt: () => st.last, speechEndedAt: () => st.last, lastSpokenEnd: () => said[said.length - 1] || '', lastSpoken: () => '',
    harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, explore: null, healer: { incident: () => {} }, helpers: { scan: () => {}, list: () => [] },
    presentPage: () => true, takeHeldAlone: () => [], holdPages: () => {}, pageTitle: () => '', pageNarrated: () => false, brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, abilities: { notifier: () => null }, sessionUp: () => true, sessionReady: () => true };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  for (const f of ['app/core/mind/replies.js', 'app/core/mind/tray.js', 'app/core/engine/run/schedule.js', 'app/features/presence/watch.js']) { delete require.cache[require.resolve(path.join(root, f))]; require(path.join(root, f))(J); }
  const run = (name, text) => { J.emit('request', { text: `[Scheduled task "${name}", not asked just now.] ...`, quiet: true }); J.emit('harness', { k: 'text', text, final: true }); J.emit('harness', { k: 'end' }); J.emit('turn:end'); };
  const compose = (text) => { const req = { text, prefix: [], wait: [] }; J.emit('request:compose', req); return req.prefix.join(' '); };
  const asks = (text) => { J.s.lastUserText = text; J.emit('heard', text); const p = compose(text); J.emit('request', { text }); J.s.turnOpen = true; return p; };
  const answers = (text) => { J.emit('harness', { k: 'text', text, final: true }); J.emit('harness', { k: 'end' }); J.s.turnOpen = false; J.emit('turn:end'); };
  return { J, said, logs, st, run, asks, answers, compose, dir };
}
const PARCEL = 'TELL: The parcel with the garden hose is at the pickup point until Thursday.';
const out = {};
(async () => {
  // one thing kept while nobody was there: the request has nothing of it; it is said in the pause after the answer
  // asked for the queue as the very first thing: it is not "nothing's waiting"
  let Q = make(); Q.run('Parcel tracking', PARCEL); Q.st.idle = 5; Q.J.emit('heard', "what's in the queue");
  out.queueFirst = [Q.J.tray.hear("what's in the queue"), Q.said.join(' ')];
  // asked what else there is: what the mind told, in its own words, is not said again; what it left out, or was cut off in, is
  const told = (say, end) => { const X = make(); X.run('Parcel tracking', PARCEL); X.st.idle = 5; X.asks('anything else?'); if (end) X.J.emit(end, {}); X.answers(say); later(120e3); return X.said.filter((t) => /garden hose is at/.test(t)).length; };
  out.toldByMind = [told('Yes, the garden hose has arrived, you can fetch it until Thursday.'), told('Just one: your parcel is at the kiosk.'), told('Nothing that I know of.'), told('Your parcel is at', 'cancelled')];
  { const X = make(); X.run('Parcel tracking', PARCEL); X.st.idle = 5; X.asks('is the download of the parcel list still pending'); X.answers('It has three minutes left.'); later(120e3); out.inPassing = X.said.filter((t) => /garden hose/.test(t)).length; }
  // two results, and an answer about the first of them: the second is still theirs to hear
  { const X = make(); X.run('Daily round', 'TELL: The dentist moved your appointment to nine on Tuesday and the garage has your car ready since noon.'); X.run('Inbox watch', 'TELL: Your bank card was blocked.');
    X.st.idle = 5; X.asks('what is the time'); X.answers('Ten past ten.'); later(60e3);
    X.asks('when is the dentist and is my car ready'); X.answers('The dentist moved your appointment to nine on Tuesday, and the garage has your car ready since noon.'); later(5e3);
    out.half = JSON.stringify(X.J.tray.list()) + (X.J.tray.hear("go through the queue"), later(3000), X.said.slice(-1)[0]); }
  // a full-screen game holds it back: it comes when that is over, with nothing asked again
  { const X = make(); X.run('Parcel tracking', PARCEL); X.st.idle = 5; X.J.L.busyNow = () => 'game'; X.asks('what is the time'); X.answers('Ten past ten.'); later(90 * 60e3);
    const during = X.said.filter((t) => /garden hose/.test(t)).length; X.J.L.busyNow = () => ''; later(60e3); out.game = [during, X.said.filter((t) => /garden hose/.test(t)).length]; }
  // muted for hours: the newest of what tells how the PC stands, with its time; every event; and asked, they are handed over
  { const X = make(); let muted = true; X.J.isMuted = () => muted; X.st.idle = 5;
    X.J.announce('Memory is nearly full. Game is using 5 gigabytes.', 'memory'); X.J.announce('Your download finished: hose1.zip.', 'downloads', { phone: false }); X.J.announce('Your download finished: hose2.zip.', 'downloads', { phone: false });
    later(3600e3); X.J.announce('Memory is nearly full. Paint is using 6 gigabytes.', 'memory'); later(3600e3);
    const n = X.said.length; muted = false; later(60e3); out.unmuted = X.said.slice(n);
    const Y = make(); Y.J.isMuted = () => true; Y.st.idle = 5; Y.J.announce('Memory is nearly full. Game is using 5 gigabytes.', 'memory');
    out.mutedAsked = [Y.asks('is there anything waiting for me'), Y.J.watch.pending().length, Y.J.tray.list().length]; }
  let A = make();
  A.run('Parcel tracking', PARCEL);
  A.st.idle = 5;
  out.beside = A.asks('play the next episode of the harbour series');
  later(3000); const during = A.said.length;
  A.answers('The next episode is on.');
  const first = A.said.slice();
  later(60e3);
  out.one = { during, first, all: A.said.slice(), after: A.asks('and turn it up a little') };
  A.answers('Louder now.'); later(120e3);
  out.oneOnce = A.said.filter((t) => /garden hose/.test(t)).length;
  // on their return with nothing asked: the queue starts nothing out of nothing (the homecoming tells it)
  let B = make();
  B.run('Parcel tracking', PARCEL);
  B.st.idle = 5; later(120e3);
  out.unasked = [B.said.length, B.J.turn.kept().length, B.J.tray.list().length];
  // several, of three kinds: one question, and nothing with the request
  let C = make();
  C.run('Parcel tracking', PARCEL);
  C.run('Inbox watch', 'NOTE: The landlord wrote about the lease.');
  fs.writeFileSync(C.J.P.data('schedule.json'), '{ not a list'); C.J.schedule.tick(); fs.writeFileSync(C.J.P.data('schedule.json'), '[]');
  C.st.idle = 5;
  const p = C.asks('play the next episode of the harbour series');
  C.answers('The next episode is on.'); later(60e3);
  out.several = { beside: p, offers: C.said.filter((t) => /\?$/.test(t)).length, said: C.said.slice(), items: C.J.tray.list().length };
  const q = C.said.length; C.J.emit('heard', 'yes please'); C.J.tray.hear('yes please'); later(2000);
  out.yes = C.said.slice(q).join(' ');
  // ...and a restart in between loses none of it
  let D = make();
  D.run('Parcel tracking', PARCEL); D.run('Inbox watch', 'NOTE: The landlord wrote about the lease.');
  D.st.idle = 5; D.asks('what is the time'); D.answers('Ten past ten.'); later(60e3);
  const E = make(D.dir);
  out.restart = [E.J.tray.list().length, E.J.turn.kept().length, /landlord/.test(JSON.stringify(E.J.tray.list())) || /landlord/.test(E.asks('what else is there'))];
  // asked for: then the mind is told
  let F = make();
  F.run('Parcel tracking', PARCEL); F.st.idle = 5;
  out.asked = /News from my routines/.test(F.asks('is anything else waiting for me'));
  // told on their return instead
  let G = make();
  G.run('Parcel tracking', PARCEL); G.run('Inbox watch', 'NOTE: The landlord wrote about the lease.');
  G.st.idle = 5; G.asks('what is the time'); G.answers('Ten past ten.'); later(60e3);
  G.J.keptTold('FOUND: The parcel with the garden hose is at the pickup point until Thursday. FOUND: The landlord wrote about the lease.');
  out.home = G.J.tray.list().length;
  // the review of himself: what it says of its fixes goes nowhere, whatever mark it bears; anything else it has for them is kept
  let H = make();
  H.run('Nightly self-review', 'TELL: Three tested fixes are waiting for your yes.');
  H.run('Nightly self-review', 'NOTE: I merged nothing, two fixes wait for your answer.');
  H.run('Nightly self-review', 'Three fixes are waiting, all tested.');
  H.J.turn.deliver('Night work', 'TELL: Two fixes wait for your yes.', true);
  const none = H.J.turn.kept().length;
  H.run('Nightly self-review', 'TELL: I noticed you ask about the tides most evenings, so I look at them at seven now.');
  out.written = fs.readFileSync(H.J.P.data('unattended.jsonl'), 'utf8').split('\n').filter((l) => /fixes|yes|answer/.test(l)).length;
  out.review = [none, H.J.turn.kept().length, H.said.length];
  const S = require(path.join(root, 'app/core/mind/side.js'));
  out.is = [S.isReview('Nightly self-review'), S.isReview('Night', 'Follow the self-improve skill'), S.isReview('Weekly review of the budget'), S.isReview('Parcel tracking', 'look')];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 700) })); process.exit(0); });
"""

FIRST_START = r"""const path = require('path'), fs = require('fs'), root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js')), I = require(path.join(root, 'app/core/engine/run/instance.js'));
const logs = []; I.ensure(P, (m) => logs.push(m)); I.ensure(P, (m) => logs.push(m));
const files = (d) => fs.existsSync(d) ? fs.readdirSync(d) : [];
console.log(JSON.stringify({ rec: fs.readFileSync(P.data('fixes.json'), 'utf8'), note: fs.readFileSync(P.data('upkeep', 'selfreview-latest.md'), 'utf8'), kept: files(path.join(P.data('backups'), 'before-fixes-record')), said: logs.filter((l) => /offers nothing any more/.test(l)).length }));
"""


def node(js, *a, **env):
    r = subprocess.run(["node", "-e", js, ROOT, *a], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=90, env={**os.environ, **env})
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout)[-700:]}


def run(check):
    o = node(JS)
    if o.get("error"):
        check("the parts run", False, o["error"])
        return
    check("a request carries nothing of what a routine had kept", "hose" not in o["beside"] and "Parcel" not in o["beside"] and "While they were away" not in o["beside"], o["beside"])
    a = o["one"]
    check("...the answer is said first, with nothing before it", a["during"] == 0 and a["first"] == ["The next episode is on."], str(a))
    check("...then, in the pause, what was kept, once", len(a["all"]) == 2 and "garden hose" in a["all"][1] and o["oneOnce"] == 1 and "hose" not in a["after"].replace("was presented", ""), str(a))
    check("nobody is spoken to out of nothing for it", o["unasked"] == [0, 1, 0], str(o["unasked"]))
    s = o["several"]
    check("several, from a routine, a note and the schedule: one item, one question, nothing with the request",
          s["offers"] == 1 and s["items"] == 1 and "landlord" not in s["beside"] and "schedule" not in s["beside"].lower(), str(s))
    check("...and a yes says them all", all(x in o["yes"] for x in ("garden hose", "landlord", "schedule file")), o["yes"])
    check("...they outlive a restart", o["restart"] == [1, 0, True], str(o["restart"]))
    check("asked what else there is, the mind knows of them", o["asked"] is True, "")
    check("told on their return, they leave the queue", o["home"] == 0, str(o["home"]))
    check("what the nightly review says of its fixes goes nowhere; a duty he took on is still told", o["review"] == [0, 1, 0], str(o["review"]))
    check("...known by its name or its skill, and no other review is taken for it", o["is"] == [True, True, False, False], str(o["is"]))

    check("...nor is it written down for what is told on their return", o["written"] == 0, str(o["written"]))
    check("asked for the queue first of all, what a routine kept is in it", o["queueFirst"][0] is True and "One thing is waiting" in o["queueFirst"][1], str(o["queueFirst"]))
    check("what the mind told when asked for more is not said again; what it did not tell, or was cut off in, is", o["toldByMind"] == [0, 0, 1, 1], str(o["toldByMind"]))
    check("...and a question that only has the word in it takes nothing away", o["inPassing"] == 1, str(o["inPassing"]))
    check("an answer about one of two results leaves the other", "bank card" in o["half"] and "dentist" not in o["half"].lower(), o["half"])
    check("a game holds it back, and it comes when the game is over", o["game"] == [0, 1], str(o["game"]))
    u = o["unmuted"]
    check("at unmute: the newest of what tells how the PC stands, both downloads, each with its time",
          len(u) == 3 and sum("Memory" in x for x in u) == 1 and any(x.startswith("At ") and "6 gigabytes" in x for x in u) and all(any(z in x for x in u) for z in ("hose1", "hose2")), str(u))
    m = o["mutedAsked"]
    check("...asked meanwhile what is waiting, the mind has it, and it waits in one place only", "5 gigabytes" in m[0] and m[1:] == [0, 1], str(m))

    # ---- the return: an older line of the review, with its old offer in it ----
    home = tempfile.mkdtemp(prefix="assistant-return-")
    os.makedirs(os.path.join(home, "state", "logs")); os.makedirs(os.path.join(home, "config")); os.makedirs(os.path.join(home, "brain"))
    code = (f"import sys, os, json, time; sys.path[:0] = [{os.path.join(ROOT, 'app', 'core', 'engine', 'settings')!r}, {os.path.join(ROOT, 'app', 'features', 'presence')!r}]\n"
            "import notskynet_paths as P, homecoming as H\n"
            "f = P.data('unattended.jsonl'); os.makedirs(os.path.dirname(f), exist_ok=True)\n"
            "row = lambda n, t: json.dumps({'t': time.time() - 600, 'name': n, 'text': t, 'told': 'quiet'})\n"
            "open(f, 'w').write(row('Nightly self-review', 'Fixed two bugs on a branch (self-test 47 passed, 0 failed), which waits with an older fix for a yes in the morning') + '\\n' + row('Parcel tracking', 'I could not sign in to the shop') + '\\n')\n"
            "r = H.back(60); print(json.dumps([r['did'], [x[0] for x in r['failed']]]))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    check("on their return, what an older note of the review said of its fixes is not told as a failure", json.loads((r.stdout.strip().splitlines() or ["0"])[-1]) == [["Nightly self-review"], ["Parcel tracking"]], (r.stdout + r.stderr)[-600:])

    # ---- the words ----
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    ins = src("starter", "brain", "instructions.md")
    check("the instructions: what they asked is done and its result is the first sentence, nothing older before it",
          "do it, and its result is your first sentence" in ins and "opens a reply; it waits for a pause" in ins, "")
    check("no part puts a line in front of a request that is to be told before anything else",
          not any("before anything else.]" in src("app", *d.split("/"), f) for d in ("core/mind", "features/presence", "features/reminders", "features/screen", "core/engine/run", "core/engine/guard", "core/engine/plugs") for f in os.listdir(os.path.join(ROOT, "app", *d.split("/"))) if f.endswith(".js")), "")

    # ---- an instance from before the record of fixes ----
    home = tempfile.mkdtemp(prefix="assistant-before-fixes-")
    for d in ("config", "state", os.path.join("brain", "upkeep"), os.path.join("brain", "tracking")):
        os.makedirs(os.path.join(home, d))
    ver = json.loads(subprocess.run(["node", "-e", "console.log(require(process.argv[1]).VERSION)", os.path.join(ROOT, "app", "core", "engine", "run", "instance.js")], capture_output=True, text=True, env={**os.environ, "NOTSKYNET_HOME": home}).stdout.strip() or "4")
    with open(os.path.join(home, "config", "instance.json"), "w", encoding="utf-8") as f:
        json.dump({"version": ver, "seedSkills": []}, f)
    with open(os.path.join(home, "brain", "upkeep", "selfreview-latest.md"), "w", encoding="utf-8", newline="") as f:
        f.write("# Self-review\n\nWaiting (not re-tested): the lamp fix.\n\nStatus: pending\n")
    with open(os.path.join(home, "brain", "tracking", "open-items.json"), "w", encoding="utf-8") as f:
        json.dump([{"key": "radio-spike", "problem": "The radio restarts", "status": "closed", "how": "dropped", "needs_him": True, "closed": "2026-12-01", "note": "leave it"},
                   {"key": "was-nothing", "problem": "A noise", "status": "closed", "how": "dropped", "closed": "2026-12-01"}, {"key": "lamp-dim", "problem": "The lamp is dim", "status": "open"}], f)
    f = node(FIRST_START, NOTSKYNET_HOME=home)
    check("the first start of an older instance begins a record in which nothing waits, and their no from before is in it", not f.get("error") and [(x["key"], x["state"], x["why"]) for x in json.loads(f["rec"])["fixes"]] == [("radio-spike", "refused", "leave it")], str(f)[:600])
    check("...its last self-review offers nothing any more, a copy of it is kept, and it is done once",
          "pending" not in f.get("note", "pending") and "Nothing in it waits" in f.get("note", "") and f.get("kept") == ["selfreview-latest.md"] and f.get("said") == 1 and f.get("note", "").count("older than the record") == 1, str(f)[:600])
