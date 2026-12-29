"""23 Dec 2026, from a month of the record: "yesterday" often missed yesterday's journal page, because a page was dated by
its file's time and the nightly tidy writes it at three in the morning of the next day (16 of 29 pages). "The day before
yesterday" was read as yesterday. And the search made with a request threw the time away before asking ("what did we
decide yesterday about the car" went out as "car"), so it looked at every day there is.
Now a page is of the day it is named after, a note of the day in its `updated:` line, and the time goes with the request."""
import datetime as dt, json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable
TODAY = dt.date.today()
YDAY, BEFORE = TODAY - dt.timedelta(days=1), TODAY - dt.timedelta(days=2)


def py(home, code, *args):
    env = dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings") + os.pathsep + os.path.join(ROOT, "app", "core", "memory", "record"))
    r = subprocess.run([PY, "-c", code, *args], capture_output=True, text=True, env=env, encoding="utf-8")
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-300:]


def run(check):
    o, err = py(tempfile.gettempdir(), r"""
import datetime as dt, json, timeline
t = dt.date(2026, 12, 23)
day = lambda q: [str(dt.date.fromtimestamp(timeline.when(q, t)[0])), timeline.when(q, t)[2]]
hour = lambda q: [str(dt.datetime.fromtimestamp(x)) for x in timeline.when(q, t)[:2]]
print(json.dumps([day("what did we do the day before yesterday"), day("what did we do yesterday"), hour("what did we decide last night")]))""")
    check('"the day before yesterday" is two days ago, and yesterday is still yesterday', o and o[:2] == [["2026-12-21", "what did we do"], ["2026-12-22", "what did we do"]], err or str(o))
    check('"last night" runs from the evening into the morning', o and o[2] == ["2026-12-22 17:00:00", "2026-12-23 06:00:00"], str(o))

    with tempfile.TemporaryDirectory() as d:
        b = os.path.join(d, "brain")

        def note(rel, text, when):
            f = os.path.join(b, rel)
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "w", encoding="utf-8").write(text)
            os.utime(f, (when, when))
        now = time.time()
        # yesterday's page, last written by the tidy at night (today), and the page of the day before, written yesterday
        note(f"journal/{YDAY}.md", "## 18:00\n- The garage quoted for the blue car: too much, wait for spring.\n", now)
        note(f"journal/{BEFORE}.md", "## 18:00\n- The garage opens on Monday, ask about the red car.\n", now - 86400)
        # an old note in a folder that was moved yesterday, and one with a date that is none
        note("notes/winter.md", "---\nsources: [r-1]\nupdated: 2026-01-10\n---\n# Winter tyres\n\n- The garage keeps the tyres of the car.\n", now - 86400)
        note("notes/odd.md", "---\nsources: [r-1]\nupdated: 2026-13-45\n---\n# Odd\n\n- The garage door code changed.\n", now - 86400)
        # a decision of last month in a note the tidy has touched since, and one said after midnight
        note("notes/pump.md", f"---\nsources: [r-1]\nupdated: {TODAY}\n---\n# Heating pump\n\n- The heating pump: decided on the ground one.\n", now)
        midnight = time.mktime(TODAY.timetuple())
        note(f"raw/{TODAY}.jsonl", json.dumps({"id": "r-1", "t": midnight + 2400, "kind": "turn", "role": "user", "text": "The boat mooring: we take the north one."}) + "\n", now)
        o, err = py(d, r"""
import json, os, search
find = lambda q: [[os.path.basename(h["where"]), h["date"]] for h in search.search(q, k=6)]
print(json.dumps({k: find(q) for k, q in {"yday": "what did we say yesterday about the garage", "before": "the garage the day before yesterday",
  "only": "what did we do yesterday", "all": "garage", "month": "what did we decide last month about the heating pump",
  "night": "what did we decide last night about the boat mooring"}.items()} | {"days": [[os.path.basename(h["where"]), h["date"]] for h in search.search("garage", k=6, since_days=1)]}))""")
        if o is None:
            check("the search runs", False, err); return
        names = {k: [n for n, _ in v] for k, v in o.items()}
        check("yesterday's page is found under yesterday, whenever it was last written", f"{YDAY}.md" in names["yday"] and f"{YDAY}.md" in names["only"], str(o))
        check("...and the page of another day is not", f"{BEFORE}.md" not in names["yday"] and f"{YDAY}.md" not in names["before"] and f"{BEFORE}.md" in names["before"], str(o))
        check("a note is of the day it says it was updated, not of the day its folder was moved", "winter.md" not in names["yday"] and ["winter.md", "2026-01-10"] in o["all"], str(o))
        check("the last day (--days 1) holds the whole of yesterday, and nothing before it", f"{YDAY}.md" in names["days"] and f"{BEFORE}.md" not in names["days"] and "winter.md" not in names["days"], str(o))
        check("a note touched since the time asked about is still looked at: that is when it was last written, not when it happened", "pump.md" in names["month"], str(o["month"]))
        check("what was said after midnight is found under last night", "raw" in names["night"], str(o["night"]))
        evening = midnight - 3 * 3600
        note(f"raw/{YDAY}.jsonl", json.dumps({"id": "r-2", "t": evening, "kind": "turn", "role": "user", "text": "The fence is painted green."}) + "\n", now)
        note(f"journal/{YDAY}.md", "".join(f"## {h}:00\n- Morning matters {h}.\n" for h in range(6, 14)), now)
        o2, err = py(d, "import json, search; print(json.dumps([h['source'] for h in search.search('what did we talk about last night', k=6)]))")
        check("asked for last night only, the talk of the evening comes before the page of the whole day", o2 and o2[:2] == ["conversation"] * 2 and len(o2) == 6, err or str(o2))
        check("...and of its file's time when what it says is no date", "odd.md" in names["yday"], str(o))

    # the search made with a request: the time goes with the words
    js = r"""const h = {}, asked = []; const J = { P: { RECORD: process.argv[1] + '/memory', PY: process.execPath }, on: (e, f) => { h[e] = f; }, log: () => {} };
require('./app/core/memory/record/autorecall.js')(J);
(async () => { for (const text of JSON.parse(process.argv[2])) { const req = { text, prefix: [], wait: [] }; h['request:compose'](req); await Promise.all(req.wait);
  asked.push(req.wait.length ? ((req.prefix[0] || '').match(/ASKED (.*?) END/) || [])[1] || 'no answer' : null); } console.log(JSON.stringify(asked)); })();"""
    with tempfile.TemporaryDirectory() as app:
        os.makedirs(os.path.join(app, "memory"))
        open(os.path.join(app, "memory", "recall.py"), "w").write(          # (run by node, standing in for python: it says what it was asked)
            "console.log('1 passages about: x\\n\\n--- note | 2026-12-01 | a.md (score 3)\\nASKED ' + process.argv[2] + ' END');")
        says = ["What did we decide yesterday about the car?", "What did we do the day before yesterday?", "What did you find last week about the winter tyres?",
                "What did we say three days ago about the garage?", "What did we decide about the garage quote?",
                "Did you find anything in the last month about the heat pump?", "What have we decided over the last week about the garden fence?",
                "What did we decide yesterday about today's meeting?", "What did we decide last week about yesterday's match and tonight?"]
        r = subprocess.run(["node", "-e", js, app, json.dumps(says)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the search made with a request runs", False, r.stderr[-300:]); return
        check("a request that names a time is searched for in that time", o[:4] == ["car yesterday", "the day before yesterday", "find winter tyres last week", "say garage three days ago"], str(o))
        check("...and one that names none is as before", o[4] == "garage quote", str(o))
        check('"the last week" and "the last month" run up to now: not searched for as the week or month before', o[5] == "find anything heat pump" and o[6] == "over garden fence", str(o))
        check("a second time in the request does not take the place of the one asked about", o[7:] == ["meeting yesterday", "match last week"], str(o))
