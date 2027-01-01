"""15 Dec 2026: "self-repairs" counted things that are not repairs. Every row of heal.jsonl was one, and most rows are
reports: a page that did not fit his screen, entries of the schedule missed while the PC was off, a routine that did
not finish. That rate is one a merged fix is judged by (evolve/fixguard.py), so a week of travelling could undo a merge;
and three pages that did not fit made him say "The display keeps failing". Here: each row says whether it was a repair,
those three are reports, the health report counts repairs only (rows from before the field as they were), a part
"keeps failing" out loud only for repairs, and the reports stay in the file for the nightly review."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const { Healer, STORM } = require(path.join(process.argv[1], 'app/core/engine/run/heal.js'));
const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-heal-')), 'heal.jsonl');
let now = 1e12; const said = [], logs = [];
const H = new Healer({ file, log: (m) => logs.push(m), say: (t) => { said.push(t); return true; }, now: () => now });
for (let i = 0; i < STORM + 2; i++) { now += 1000; H.incident('display', `page-${i} did not fit the stage (too tall)`, 'told to the mind', { repair: false }); }
const reports = { said: said.slice(), count: H.count('display'), resting: H.resting('display') };
for (let i = 0; i < 3; i++) { now += 1000; H.incident('voice', 'the voice engine stopped (exit code 1)', 'restarted it'); }
const repairs = { said: said.slice(reports.said.length), count: H.count('voice') };
now += 1000; H.incident('mic', 'default microphone changed', 'switched to it', { tell: 'Switched to the headset.', repair: false });
const rows = fs.readFileSync(file, 'utf8').trim().split('\n').map((l) => JSON.parse(l));
console.log(JSON.stringify({ reports, repairs, tell: said[said.length - 1], rows: rows.map((r) => [r.part, r.repair]), last: rows[0] }));"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the healer ran", False, (r.stderr or r.stdout)[-400:]); return
    check("a report (repair: false) is written down, but is no failing part: nothing is said, nothing counts, nothing rests",
          o["reports"] == {"said": [], "count": 0, "resting": 0} and o["rows"][:10] == [["display", False]] * 10 and o["last"]["why"].startswith("page-0 did not fit"), str(o)[:300])
    check("a repair is one as before: the third in an hour is said (\"keeps failing\"), and its row says repair: true",
          o["repairs"]["count"] == 3 and len(o["repairs"]["said"]) == 1 and "keeps failing, 3 times" in o["repairs"]["said"][0] and ["voice", True] in o["rows"], str(o["repairs"]))
    check("...and a line a caller asks to be said is still said, report or not", o["tell"] == "Switched to the headset.", str(o["tell"]))
    src = {f: open(os.path.join(ROOT, *f.split("/")), encoding="utf-8").read() for f in ("app/features/screen/display.js", "app/core/engine/run/schedule.js", "app/core/mind/side.js")}
    check("a page that did not fit, a missed entry of the schedule and a routine that did not finish are reports",
          "'told to the mind', { repair: false })" in src["app/features/screen/display.js"] and "J.healer.incident('schedule', why, action, { repair: false })" in src["app/core/engine/run/schedule.js"]
          and "'not done this time', { repair: false })" in src["app/core/mind/side.js"], "")

    home = tempfile.mkdtemp(prefix="assistant-reports-")
    env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    where = subprocess.run([sys.executable, "-c", "import notskynet_paths as P; print(P.data('heal.jsonl'))"], capture_output=True, text=True, env=env, encoding="utf-8").stdout.strip()
    if not where:
        check("the health report ran", False, "no place for heal.jsonl"); return
    os.makedirs(os.path.dirname(where), exist_ok=True)
    t = int(time.time()) - 600
    rows = [{"t": t, "part": "voice", "why": "the voice engine stopped", "action": "restarted it", "repair": True},
            {"t": t, "part": "hearing", "why": "the listener stopped", "action": "restarted it"},                      # from before the field
            {"t": t, "part": "display", "why": "page did not fit the stage", "action": "told to the mind", "repair": False},
            {"t": t, "part": "schedule", "why": "3 entries were missed while the PC was off", "action": "said", "repair": False},
            {"t": t, "part": "routine", "why": "\"Morning\" did not finish beside the conversation", "action": "not done this time", "repair": False}]
    with open(where, "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(x) for x in rows) + "\n")
    code = ("import notskynet_paths, datetime as dt, json\nimport selfreport as S\na = S.analyse(dt.datetime.now() - dt.timedelta(days=1))\n"
            "print(json.dumps({'tot': a['tot']['self-repairs'], 'heals': len(a['heals'])}))")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    try:
        a = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        check("the health report ran", False, (p.stderr or p.stdout)[-400:]); return
    check("the health report counts as self-repairs only what was repaired (a row from before the field counts as it did): 2 of 5",
          a["tot"] == 2, str(a))
    check("...and the reports stay in what the nightly review reads", a["heals"] == 5, str(a))
    # 15 Dec 2026, the round after: the day report ("what did you do today?") still counted every row, and a routine
    # that could not read what it needs was still written down as a repair (mind/side.js, mind/replies.js).
    env["PYTHONPATH"] = os.pathsep.join([os.path.join(ROOT, "app", "core", "engine", "settings"), os.path.join(ROOT, "app", "features", "presence")])
    code = ("import json, datetime as dt\nimport dayreport as D\n"
            f"g = D.gather(dt.datetime.fromtimestamp({t}).strftime('%Y-%m-%d'))\n"
            "print(json.dumps({'parts': sorted(r['part'] for r in g['repairs']), 'words': D.words(g)}))")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    try:
        d = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        check("the day report ran", False, (p.stderr or p.stdout)[-400:]); return
    check("the day report lists only what was repaired, and what he puts right in himself is not counted out loud",
          d["parts"] == ["hearing", "voice"] and "of my own" not in str(d["words"]), str(d)[:300])
    code = ("import sys, dayreport as D\nD.P.page = lambda *a: None\nD.page = lambda g: ''\nD.gather = lambda d: {}\nout = []\n"
            "for line in ('Today it was only what you asked me for.', 'Today I ran 2 scheduled jobs on my own.'):\n"
            "    D.words = lambda g, line=line: (line, 'Nothing is waiting on you.'); out += [D.main(['today', '--or-mind']), D.main(['today'])]\n"
            "print(out)")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    check("a day of nothing but what they asked for is told by the mind, not by an empty line", p.stdout.strip().endswith("[1, 0, 0, 0]") and p.stdout.count("only what you asked") == 1, (p.stdout + p.stderr)[-300:])
    src = {f: open(os.path.join(ROOT, *f.split("/")), encoding="utf-8").read() for f in ("app/core/mind/side.js", "app/core/mind/replies.js")}
    check("a routine that could not read what it needs is a report too, wherever it ran",
          all("'they are told, once', { repair: false })" in s for s in src.values()), "")
