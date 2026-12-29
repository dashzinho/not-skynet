"""23 Dec 2026: the nightly tidy was told to read the day with a command, and mostly read its beginning ("head -c 3000"
of 111,622 characters, "head -c 6000" of 22,387), or nothing of it. A night when the session only answered with the
usage limit was written down as done too, and that day never came back. The app now hands the day over itself, page by
page, and a day counts as done only when every page was taken and its journal page reaches the day's end.
Here with the real memory/record/index.js, the real scripts and an invented day; only the session is a stand-in, which copies
the words "FACT ..." it was given into the journal, as the instructions ask."""
import datetime as dt, json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "memory", "record"))

JS = r"""const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
global.setInterval = () => 0;                                  // (nothing by the clock here: the tidy is called)
const P = require('./app/core/engine/settings/paths');
const day = process.argv[1], [y, m, d] = day.split('-').map(Number);
const realNow = Date.now; let shift = 0; Date.now = () => realNow() + shift;
const night = () => new Date(y, m - 1, d + 1, 3, 0);
const c = { sent: [], logs: [], incidents: [], restarts: 0, out: false, session: 'works', hear: [] };
const JOURNAL = path.join(P.JOURNAL, `${day}.md`), LAST = path.join(P.BRAIN, 'upkeep', 'upkeep.last');
const GYM = path.join(P.BRAIN, 'notes', 'gym.md'), GYM_NOTE = (was, is) => `---\nsources: [r-1]\nupdated: 2026-12-20\nsummary: the gym he trains at\n---\n# Gym\nThe gym he trains at is ${is}${was ? ', no longer the old one' : ''}.\n`;
const J = { P, settings: {}, s: { earState: 'standby', lastSubmit: 0 }, log: (l) => c.logs.push(l), on: (e, f) => { if (e === 'harness') c.hear.push(f); }, emit: () => {},
  healer: { incident: (part, what, did) => c.incidents.push(`${what}: ${did}`) }, idle: () => true, sessionReady: () => true,
  harness: { interrupt: () => {} }, restartHarness: () => { c.restarts++; }, usage: { out: () => c.out },
  sendSilently: (text, done) => {
    c.sent.push(text);
    if (c.session === 'limit') { c.out = true; setImmediate(() => done(false)); return; }
    if (c.session === 'fails') { setImmediate(() => done(false)); return; }
    for (const f of c.hear) f({ k: 'user', text: c.session === 'cut' ? text.slice(0, 5000) : `[opening] ${text.replace(/\n/g, ' ')}` });
    const last = text.includes('at most twelve file changes');
    if (last && /^corrects/.test(c.session)) {
      fs.writeFileSync(GYM, GYM_NOTE('Ironworks', 'Boulder Hall'));
      if (c.session === 'corrects, and its check') execFileSync(P.PY, [path.join(P.RECORD, 'checks.py'), 'add', 'which gym does he train at', 'Boulder Hall']);
    }
    if (/^(works|cut|corrects)/.test(c.session) || (c.session === 'stops early' && !last)) { fs.mkdirSync(P.JOURNAL, { recursive: true }); fs.appendFileSync(JOURNAL, (text.match(/FACT \w+/g) || ['nothing more']).join('\n') + '\nthe garden shed, its roof, the felt it needs, the price of the felt, and who could lay it before the winter comes\n'); }
    setImmediate(() => done(true));
  } };
require('./app/core/memory/record')(J);
const read = (f) => { try { return fs.readFileSync(f, 'utf8'); } catch { return ''; } };
const run = async () => { const n = c.sent.length; await J.brainTidy.run(night()); return { sent: c.sent.length - n, last: read(LAST) }; };
const again = () => { fs.rmSync(LAST, { force: true }); fs.rmSync(path.join(P.BRAIN, 'upkeep', 'upkeep.try'), { force: true }); fs.rmSync(JOURNAL, { force: true }); c.sent.length = 0; c.incidents.length = 0; shift = 0; };
const HOUR = 3600e3 + 1000;
(async () => {
  const out = {};
  out.whole = await run();
  out.texts = c.sent.slice(); out.journal = read(JOURNAL); out.restarts = c.restarts;
  out.next = await run();                                     // the day is done: nothing more that night
  // the usage limit: the day waits, is not counted as a try, and is tidied when the limit is over
  again(); c.session = 'limit';
  out.limit = [await run(), await run()];
  c.out = false; c.session = 'works';
  out.afterLimit = await run();
  // a session that fails: again an hour later, three times in all, then said and left
  again(); c.session = 'fails';
  out.fails = [await run(), await run()];
  for (let i = 0; i < 4; i++) { shift += HOUR; out.fails.push(await run()); }
  out.gaveUp = c.incidents.slice();
  // a session that answers "done" and wrote nothing
  again(); c.session = 'idle';
  out.idle = await run(); out.idleLogs = c.logs.slice(-3);
  shift += HOUR; c.session = 'works';
  out.idleThen = await run();
  // a session that was given only the beginning of what was sent (a terminal's paste, cut)
  again(); c.session = 'cut';
  out.cut = await run();
  // a session that wrote the first part into the journal and nothing after it
  again(); c.session = 'stops early';
  out.early = await run();
  // a fact corrected, with the check that asks for it and without
  for (const how of ['corrects, and its check', 'corrects']) {
    again(); c.session = how;
    fs.mkdirSync(path.dirname(GYM), { recursive: true }); fs.writeFileSync(GYM, GYM_NOTE('', 'Ironworks'));
    execFileSync(P.PY, [path.join(P.RECORD, 'checks.py'), 'add', 'which gym does he train at', 'Ironworks']);
    await run(); out[how] = [read(GYM).includes('Boulder Hall'), c.incidents.slice()];
  }
  // ...and in a brain where the new answer is a common word: a new check for it is refused, a corrected one is not
  const add = (q, e) => execFileSync(P.PY, [path.join(P.RECORD, 'checks.py'), 'add', q, e], { encoding: 'utf8' }).trim();
  for (const [f, t] of [['swim', 'Swimming with Kim costs five francs'], ['chess', 'Chess club has five tables']]) fs.writeFileSync(path.join(path.dirname(GYM), `${f}.md`), `# ${f}\n${t}\n`);
  out.common = [add('what does swimming cost', 'francs'), add('which club has tables', 'chess'), add('how often does he train', 'four times'), add('how many tables has the club', 'five'), add('how often does he train', 'five')];
  // a short day whose journal page was written in the evening, after the last exchange: nothing to add is no failure
  const record = path.join(P.RAW, `${day}.jsonl`), all = read(record);
  fs.writeFileSync(record, all.split('\n').slice(0, 20).join('\n') + '\n');
  again(); c.session = 'idle'; fs.mkdirSync(P.JOURNAL, { recursive: true }); fs.writeFileSync(JOURNAL, 'the whole day\n');
  out.covered = await run();
  // ...and one that stops before the last exchange is
  again(); fs.writeFileSync(JOURNAL, 'the start\n'); fs.utimesSync(JOURNAL, new Date(y, m - 1, d, 9, 1), new Date(y, m - 1, d, 9, 1));
  out.short = await run();
  fs.writeFileSync(record, all);
  // a day with nothing in it but the benchmark's requests
  again(); c.session = 'works';
  fs.writeFileSync(path.join(P.RAW, `${day}.jsonl`), read(path.join(P.RAW, `${day}.jsonl`)).split('\n').filter((l) => /"via": "bench"/.test(l)).join('\n') + '\n');
  out.bench = await run();
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def a_day(day):
    """An invented day of about 60,000 characters, with a fact near its end, and two requests of the benchmark."""
    t = time.mktime(day.timetuple()) + 9 * 3600
    turns = []
    for i in range(200):
        turns.append({"role": "user", "text": f"Question {i}: " + "what about the garden shed and its roof " * 3})
        turns.append({"role": "assistant", "text": f"Answer {i}: " + "the roof needs a new layer of felt before the winter " * 3})
    turns[2]["text"] = "FACT first"
    turns[370]["text"] = "FACT quarter"
    turns.insert(100, {"role": "user", "text": "BENCH request", "via": "bench"})
    turns.insert(101, {"role": "assistant", "text": "BENCH answer", "via": "bench"})
    return [{"id": f"r-{day:%Y%m%d}-{i + 1:06d}", "t": int(t + i * 90), "kind": "turn", **x} for i, x in enumerate(turns)]


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-wholeday-")
    day = dt.date.today() - dt.timedelta(days=1)
    os.makedirs(os.path.join(home, "brain", "raw"))
    record = os.path.join(home, "brain", "raw", f"{day}.jsonl")
    turns = a_day(day)
    with open(record, "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(t) + "\n" for t in turns) + '{"id": "r-half a li')       # (a line cut by a crash hides only itself)
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}
    r = subprocess.run(["node", "-e", JS, day.isoformat()], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {"error": (r.stderr or r.stdout)[-600:]}
    if o.get("error"):
        check("the tidy ran", False, o["error"]); return
    his = [t["text"].strip() for t in turns if t.get("via") != "bench"]
    given = "\n".join(o["texts"])
    check("every exchange of a 60,000-character day is handed to the tidy", sum(len(x) for x in his) > 55000 and not [x for x in his if x not in given],
          f"{len([x for x in his if x not in given])} of {len(his)} missing")
    check("...in pages, none of them long", 2 < len(o["texts"]) < 6 and max(map(len, o["texts"])) < 32000, str([len(x) for x in o["texts"]]))
    check("...the tidy's instructions coming once, with the last", ["at most twelve file changes" in x for x in o["texts"]] == [False] * (len(o["texts"]) - 1) + [True], str([x[:60] for x in o["texts"]]))
    check("a fact in the last quarter of the day reaches the journal", "FACT first" in o["journal"] and "FACT quarter" in o["journal"], o["journal"][:300])
    check("what the benchmark asked is not part of the day", "BENCH" not in given)
    check("then the day is done, once", o["whole"]["last"] == day.isoformat() and o["next"]["sent"] == 0 and o["restarts"] == 1, str(o["next"]))
    lim = o["limit"]
    check("a night at the usage limit is not written down as done, and nothing is sent while it lasts",
          lim[0]["sent"] == 1 and lim[0]["last"] == "" and lim[1] == {"sent": 0, "last": ""}, str(lim))
    check("...and the day is tidied when the limit is over", o["afterLimit"]["sent"] == o["whole"]["sent"] and o["afterLimit"]["last"] == day.isoformat(), str(o["afterLimit"]))
    f = o["fails"]
    check("a tidy that fails is tried again an hour later, three times in all, and then said and left",
          [x["sent"] for x in f] == [1, 0, 1, 1, 0, 0] and f[3]["last"] == "" and f[4]["last"] == day.isoformat()
          and any("was not tidied" in x for x in o["gaveUp"]), str([f, o["gaveUp"]]))
    check("\"done\" with no journal page for the day is not done", o["idle"]["last"] == "" and o["idleThen"]["last"] == day.isoformat(), str([o["idle"], o["idleLogs"]]))
    check("...nor is a long day whose last part left the journal page as it was", o["early"]["sent"] > 1 and o["early"]["last"] == "", str(o["early"]))
    check("a corrected fact is kept when the check that asks for it was corrected too, and undone when it was not",
          o["corrects, and its check"] == [True, []] and o["corrects"][0] is False and "made recall worse" in str(o["corrects"][1]), str([o["corrects, and its check"], o["corrects"]]))
    check("a common word is refused as the answer of a new check, not as the corrected answer of one that is there",
          [x.split(":")[0] for x in o["common"]] == ["added", "added", "added", "not added", "added"], str(o["common"]))
    check("...which the tidy is told", "SAME question and the new answer" in o["texts"][-1])
    check("a page the session took only the beginning of is not a page read", o["cut"]["last"] == "", str(o["cut"]))
    check("a short day's page written after its last exchange needs nothing more; one that stops before it does",
          o["covered"]["last"] == day.isoformat() and o["short"]["last"] == "", str([o["covered"], o["short"]]))
    check("a day of benchmark requests only costs no tidy", o["bench"] == {"sent": 0, "last": day.isoformat()}, str(o["bench"]))

    # a very long day: his answers are shortened, their words never
    import day as D
    long = [{"t": 1e9 + i, "role": "user" if i % 2 == 0 else "assistant", "text": f"{i} " + "word " * 130} for i in range(600)]
    pages = D.pages(long)
    check("a day past what a tidy can carry keeps every word of theirs and shortens his",
          all(t["text"].strip() in "\n".join(pages) for t in long if t["role"] == "user") and sum(map(len, pages)) < 0.7 * sum(len(t["text"]) for t in long)
          and all(f"Assistant: {i} " in "\n".join(pages) for i in range(1, 600, 2)), str([len(p) for p in pages]))
