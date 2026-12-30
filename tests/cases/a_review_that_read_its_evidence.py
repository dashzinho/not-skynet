"""The nightly review was missed when the PC was off or a game stood open at its hour, and a night it ran could be over
in no time: it kept the last lines of each tool, never opened the digest, and reported that nothing was worth
changing. Now a missed night is caught up the same day once the PC is left alone, and never twice; the
digest is printed whole, over every day no review has counted for; and a night counts only when its report holds the two
codes of that digest. A correction that comes back is counted over two weeks, and turns.jsonl tells when the brain
came along. Made-up people and days throughout."""
import datetime as dt, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EVOLVE = os.path.join(ROOT, "app", "core", "evolve")

JS = r"""
const fs = require('fs'), path = require('path'), os = require('os');
const root = process.argv[1], Real = Date;
let NOW = 0;
global.Date = class extends Real { constructor(...a) { super(...(a.length ? a : [NOW])); } static now() { return NOW; } };
require(path.join(root, 'app/core/engine/run/clock.js')).every = () => {};
const S = require(path.join(root, 'app/core/engine/run/schedule.js'));
const at = (d, h, m = 0) => new Real(2026, 11, d, h, m).getTime();
const NIGHT = { name: 'Nightly self-review', at: '03:10', days: 'daily', prompt: 'Run your self-improve skill.', wall: false };
function app(list) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-night-')), ran = [], w = { busy: '', act: { idle: true }, last: 0, away: 9999, old: 0, log: [] };
  const put = (l) => fs.writeFileSync(path.join(dir, 'schedule.json'), JSON.stringify(l));
  put(list);
  const start = () => { const J = { P: { ROOT: root, BRAIN: dir, CONFIG: dir, STATE: dir, data: (...p) => path.join(dir, ...p) }, L: { busyNow: () => w.busy, recentActivity: () => [w.act] }, s: { earState: 'standby' }, settings: {},
    on() {}, log(l) { w.log.push(l); }, sessionUp: () => true, sessionReady: () => true, isSpeaking: () => false, person: () => ({ him: 'them', his: 'their' }), idleMode: { lastActive: () => w.last },
    side: { can: () => true, active: () => null, run: (n) => { ran.push(`${n} ${new Real(NOW).getDate()} ${new Real(NOW).toTimeString().slice(0, 5)}`); return true; } } }; S(J); return (t) => { NOW = t;
      const f = path.join(dir, 'idle.txt');       // as the activity watcher leaves it: seconds without a key or the mouse
      if (w.away === null) fs.rmSync(f, { force: true }); else { fs.writeFileSync(f, String(w.away)); fs.utimesSync(f, (t - w.old) / 1000, (t - w.old) / 1000); }
      J.schedule.tick(); return ran.length; }; };
  return { w, ran, put, start };
}
const out = {};
{ // the PC was off at night: started at nine
  const a = app([NIGHT, { name: 'Tide table', at: '04:00', prompt: 'Look at the tides.' }]); let tick = a.start(); tick(at(1, 22)); tick = a.start(); a.w.last = at(2, 9);
  const n = [tick(at(2, 9, 5))];                                            // spoken to a moment ago
  a.w.away = 5; n.push(tick(at(2, 9, 30)));                                 // they are at the PC
  a.w.away = 400; n.push(tick(at(2, 9, 32)));                               // reading: no key for some minutes is not gone
  a.w.away = null; n.push(tick(at(2, 9, 34))); a.w.away = 9999;             // nobody can tell
  a.w.act = { idle: true, fs: true, app: 'chrome' }; n.push(tick(at(2, 9, 40)));       // a film in the browser
  a.w.busy = 'full screen in a game'; a.w.act = { idle: true }; n.push(tick(at(2, 9, 50))); a.w.busy = '';
  a.w.act = { idle: true, fs: true, app: 'explorer' }; n.push(tick(at(2, 10)));        // the bare desktop is no film
  n.push(tick(at(2, 10, 1)), tick(at(2, 20)));
  a.put([{ ...NIGHT, at: '05:00' }]); n.push(tick(at(2, 20, 5)));           // its time was changed after it ran
  n.push(tick(at(3, 5, 0))); out.caught = [n, a.ran, a.w.log.filter((l) => /it ran today already/.test(l)).length];
}
{ // on time it runs as before, whoever is at the PC; past its last hour it is missed
  const a = app([NIGHT]), tick = a.start(); tick(at(1, 22)); a.w.away = 5; tick(at(2, 3, 10));
  const b = app([NIGHT]); let t2 = b.start(); t2(at(1, 22)); t2 = b.start(); t2(at(2, 21, 30)); out.edge = [a.ran, b.ran];
}
{ // the PC slept over the hour and they wake it: what was noted before it slept does not count
  const a = app([NIGHT]), tick = a.start(); tick(at(1, 22)); a.w.old = 9 * 3600e3; const n = [tick(at(2, 8, 30))];
  a.w.old = 2000; a.w.away = 4; n.push(tick(at(2, 8, 31))); a.w.away = 700; n.push(tick(at(2, 9))); out.woken = n;
}
{ // an entry's own "within"
  const w = (e) => { const [o] = S.occurrences({ at: '10:00', ...e }, new Real(2026, 11, 2, 12), 0); return (o.end - o.start) / 60e3; };
  out.within = [w({ name: 'Tides', prompt: 'x' }), w({ name: 'Tides', prompt: 'x', within: 30 }), w({ name: 'Tides', prompt: 'x', within: 300 }), w({ name: 'Self-review', prompt: 'x' }), w({ name: 'Self-review', prompt: 'x', within: 60 }), w({ name: 'Boat', run: ['a.py'] }), w({ name: 'Boat', run: ['a.py'], within: 9999 })];
}
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the schedule's clock could be tried", False, (r.stderr or r.stdout)[-400:]); return
    check("a review missed at night is caught up by day, but not while they are at the PC, watch a film, play or have just spoken to him; once, also when its time is changed; and the next night as ever",
          o["caught"] == [[0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2], ["Nightly self-review 2 10:00", "Nightly self-review 3 05:00"], 1], str(o["caught"]))
    check("a PC that was just woken is not one that was left alone", o["woken"] == [0, 0, 1], str(o["woken"]))
    check("at its own hour it asks nothing more than before, and past its last hour it is missed", o["edge"] == [["Nightly self-review 2 03:10"], []], str(o["edge"]))
    check("a routine waits as long as its own entry says; without a word two hours, the review eighteen, an exact action as before", o["within"] == [120, 30, 300, 1080, 60, 30, 720], str(o["within"]))

    # ---- the steps the review begins with, in a home of their own ----
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = {k: v for k, v in os.environ.items() if k not in ("BRAIN_HOME", "BRAIN_SETTINGS")}
        env |= {"NOTSKYNET_HOME": home, "NOTSKYNET_ROOT": ROOT, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "PYTHONUTF8": "1", "NOTSKYNET_UNATTENDED": "1", "NOTSKYNET_SELF": "1",
                "USERPROFILE": home, "HOME": home}
        go = lambda *a: subprocess.run([sys.executable, *a], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
        where = json.loads(go("-c", "import json, notskynet_paths as P; print(json.dumps([P.LOG, P.data('selfreview-latest.md'), P.data('upkeep', 'selfreview-nights.json'), P.data('selfreview-input.md')]))").stdout)
        log, report, nights, digest = where
        put = lambda f, text: (os.makedirs(os.path.dirname(f), exist_ok=True), open(f, "w", encoding="utf-8").write(text))
        day = dt.datetime.now() - dt.timedelta(hours=5)
        put(log, f"{day:%H:%M:%S} --- day {day:%Y-%m-%d}\n" + f"{day:%H:%M:%S} nudge check failed (1 in a row): tides: exit 1\n" * 2)
        look = lambda: go(os.path.join(EVOLVE, "selfreport.py"), "--no-page")
        codes = lambda text: re.findall(r"^READ, code \d of 2: (\w+)", text, re.M)
        one = look()
        c1 = codes(one.stdout)
        check("the review's first command prints the whole digest, what failed by itself in it, with a code in the middle and one at the end",
              one.returncode == 0 and len(c1) == 2 and "- program: failed 2 times" in one.stdout and "## Rates" in one.stdout and "last 2 days" in one.stdout and one.stdout.strip() == open(digest, encoding="utf-8").read().strip(), one.stdout[:300] + one.stderr[-600:])
        check("the end of it alone, or a search in it, does not give both", len(codes("\n".join(one.stdout.splitlines()[-15:]))) == 1, "")
        check("asked for again in the same run it is the same night", codes(look().stdout) == c1 and len(json.load(open(nights, encoding="utf-8"))) == 1, "")

        def earlier(days):          # the nights so far, moved back in time
            rows = json.load(open(nights, encoding="utf-8"))
            for x in rows:
                x["at"] -= days * 86400
            put(nights, json.dumps(rows))
        put(report, f"# Self-review\n{c1[1]}\n- Nothing worth changing.\n")
        earlier(3)
        two = look()
        c2 = codes(two.stdout)
        check("a night whose report holds one code of the two did not count: the next one says so and looks at its days again",
              "THE LAST REVIEW DID NOT COUNT" in two.stdout and "last 5 days" in two.stdout and c2 and c2 != c1, two.stdout[:500] + two.stderr[-300:])
        put(report, f"# Self-review ({c2[0]}, {c2[1]})\n- The tide check failed twice.\n")
        earlier(1)
        three = look()
        check("one whose report holds both counts, and the next looks back no further than it", "DID NOT COUNT" not in three.stdout and "last 2 days" in three.stdout and "The nightly review counted on 1 of 4 days" in three.stdout, three.stdout[:500])
        rows = json.load(open(nights, encoding="utf-8"))
        shown = go(os.path.join(EVOLVE, "selfreport.py")).stdout
        check("asking how he is by day shows how many nights counted, and starts none", "The nightly review counted on 1 of 4 days" in shown and "code 1 of 2" not in shown and json.load(open(nights, encoding="utf-8")) == rows, shown[-400:])
        w = [go(os.path.join(EVOLVE, f), a) for f, a in (("fixguard.py", "check"), ("fixes.py", "night"), ("openitems.py", "due"))]
        check("the other first steps work in that home too", all(x.returncode == 0 and x.stdout.strip() for x in w), str([(x.returncode, (x.stdout + x.stderr)[-200:]) for x in w]))

    skill = open(os.path.join(ROOT, "starter", "brain", "skills", "self-improve", "SKILL.md"), encoding="utf-8").read()
    watch = skill[skill.index("## 6. Watch"):]
    check("a review caught up by day never restarts him, and its first step hides nothing it printed",
          "between midnight and six" in watch and "At any other hour" in watch and "| grep" not in watch, "")

    # ---- what the digest counts ----
    import selfreport as SR
    noon, was = dt.datetime(2026, 12, 20, 12), (SR.nights, SR.counted)
    week = [{"at": (noon - dt.timedelta(days=d)).timestamp(), "codes": ["a", "b"], "done": d > 0} for d in range(6, -1, -1)]
    SR.counted = lambda rows: rows
    try:
        lines = []
        for rows in (week, week[:-1], [*week[:-1], {**week[-1], "done": True}], [{**week[-1]}] * 2):
            SR.nights = lambda rows=rows: rows
            lines.append(SR.nights_line(noon).split(" days")[0])
    finally:
        SR.nights, SR.counted = was
    check("today's review counts among the days once it is done: one that is still reading is no failed night",
          lines == ["The nightly review counted on 6 of 6"] * 2 + ["The nightly review counted on 7 of 7", ""], str(lines))
    now = dt.datetime(2026, 12, 20, 3, 10)
    say = lambda days, text, role="user": {"t": (now - dt.timedelta(days=days)).timestamp(), "role": role, "text": text}
    turns = [say(13, "I said yes, open it."), say(6, "I said, yeah, go ahead"), say(6.1, "I said yes"), say(2, "I already said yes"), say(1, "I meant Oslo, not Osaka"), say(3, "No, I like the blue one"),
             say(4, "I said the blue one"), say(5, "I said yes", "assistant"), say(20, "I meant Robin"), say(15, "I meant Sam")]
    got = SR.again_lines(iter(turns), now)
    check("the same correction on three days of two weeks is told as one that comes back; one said on a single day is not, nor ordinary speech",
          len(got) == 1 and got[0].startswith("- a yes that was not taken: they said so on 3 days of the last 14") and "already said yes" in got[0] and "blue" not in got[0], str(got))
    at = lambda days: (now - dt.timedelta(days=days)).timestamp()
    rows = [{"t": at(6)}] * 5 + [{"t": at(5), "recalled": 2}, {"t": at(4), "looked": 1}, {"t": at(3), "recalled": 1, "looked": 3}, {"t": at(2)}, {"t": at(1)}]
    got = SR.brain_lines(rows, now)
    check("how often the brain was beside an answer is a share of the week, counted from the first line that knows", got == ["- the brain in a week of answers: in 60% of 5 requests (pages came along with 2, it was looked at in 2)"]
          and SR.brain_lines(rows[:5], now) == [], str(got))
    import fixguard as FG
    check("...and no merge is judged by it", "recalled" not in open(FG.__file__, encoding="utf-8").read() and not any("brain in a week" in k for k in SR.analyse(now, now)["rates"]), "")
    long = SR.fit(["# x", *["- " + "a word " * 400] * 40, "READ, code 2 of 2: abc123. " + "z" * 300])
    check("a digest too long for one answer of a shell is cut in its longest lines, never in its codes, and says so with the file that holds them whole", sum(len(l) + 1 for l in long) < 28000 and len(long) == 43 and long[1].startswith("(40 lines are shortened") and "selfreview-input.md" in long[1] and SR.fit(["# x", "- y"]) == ["# x", "- y"] and long[-1].endswith("zzz") and "abc123" in long[-1], str(sum(map(len, long))))
