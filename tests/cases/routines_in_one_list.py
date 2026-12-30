"""28 Dec 2026: "at some point I won't even know what is running or not". What runs by itself is one list (app/core/engine/run/runs.js,
Settings, Routines): the schedule, the small checks, the brain's evening reading; when each runs, when it last did, a light for
on and off, and Erase. And nothing of it runs on the PC without him: the brain's program ends a few minutes after he is gone."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const fs = require('fs'), path = require('path'), ROOT = process.cwd(), P = require(ROOT + '/app/core/engine/settings/paths.js'), out = {}, logs = [];
const read = (f) => JSON.parse(fs.readFileSync(f, 'utf8')), FILE = P.data('schedule.json'), day = require(ROOT + '/app/core/engine/run/schedule.js').localDay(new Date());
fs.mkdirSync(path.dirname(FILE), { recursive: true }); fs.mkdirSync(path.dirname(P.data('schedule-state.json')), { recursive: true });
fs.writeFileSync(FILE, '\uFEFF' + JSON.stringify([{ name: 'Harbour news', at: ['07:30', '12:30'], days: 'weekdays', prompt: 'PRIVATE words' }, { name: 'Tide look', at: '18:00', prompt: 'x' }, { name: 'Old one', at: '10:00', on: '2020-01-01', prompt: 'x' }]));
fs.writeFileSync(P.data('schedule-state.json'), JSON.stringify({ '#last': { 'Tide look': 5000 }, [`Tide look|18:00|daily@${day}`]: 'missed', 'Harbour news|7:30|weekdays@2020-01-02': 'run' }));
const own = path.join(P.data('abilities'), 'lobster'); fs.mkdirSync(own, { recursive: true }); fs.writeFileSync(own + '/lobster.py', ''); fs.writeFileSync(own + '/ability.json', JSON.stringify({ name: 'lobster', description: 'x', default: true, tools: ['lobster.py'], nudges: [{ run: ['lobster.py', '--nudge'], every: 90, hours: [9, 21] }] }));
fs.writeFileSync(P.data('settings.json'), JSON.stringify({ abilities: { lobster: true } }));
const J = { P, settings: read(P.data('settings.json')), save: () => fs.writeFileSync(P.data('settings.json'), JSON.stringify(J.settings)), log: (t) => logs.push(t) };
require(ROOT + '/app/core/engine/run/runs.js')(J);
const L = () => J.runs.list(), get = (n) => L().find((r) => r.name === n), N = 'Lobster check';
out.list = L().map((r) => [r.kind, r.name, r.when, r.on, r.last > 0, r.note]); out.leak = JSON.stringify(L()).includes('PRIVATE');
out.off = [J.runs.change(get('Harbour news').id, 'off'), get('Harbour news').on, read(FILE)[0].off]; const S = require(ROOT + '/app/core/engine/run/schedule.js');
out.due = S.dueToday({ name: 'x', at: '10:00', off: true }, new Date()); out.back = [J.runs.change(get('Harbour news').id, 'on'), 'off' in read(FILE)[0]];
out.erase = [J.runs.change(get('Tide look').id, 'erase'), !!get('Tide look'), read(FILE).map((e) => e.name), read(path.join(path.dirname(FILE), 'schedule-erased.json')).map((e) => e.name)];
out.found = [(J.runs.find('the lobster') || {}).name, J.runs.find('the harbour'), J.runs.find('the submarine'), J.runs.find('the')].map((x) => (x && x.name) || x);
const { Nudger, OWN, checkId } = require(ROOT + '/app/features/reminders/nudger.js'); out.named = OWN.every((n) => n.name);
out.often = [get(N).when, J.runs.change(get(N).id, 'more'), get(N).when, J.runs.change(get(N).id, 'less'), J.runs.change(get(N).id, 'less'), get(N).when];
{ const h = get('Harbour news'), st = () => read(P.data('schedule-state.json')); J.runs.change(h.id, 'less'); const mon = read(FILE)[0].days; J.runs.change(h.id, 'more'); J.runs.change(h.id, 'more'); const daily = read(FILE)[0].days, no = J.runs.change(h.id, 'more');
  J.runs.change(h.id, 'later'); const at = read(FILE)[0].at; J.runs.change(h.id, 'earlier'); out.times = [mon, daily, no !== '', at, read(FILE)[0].at, get('Harbour news').id === h.id];
  // moved after it ran today: it is not run again today; moved behind the clock: not run at once
  const now = new Date(), hm = (d) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`, near = `${String(now.getHours()).padStart(2, '0')}:00`;
  if (now.getHours() > 0 && now.getHours() < 23) { const all = read(FILE); all.push({ name: 'Buoy', at: near, prompt: 'x' }); fs.writeFileSync(FILE, JSON.stringify(all)); fs.writeFileSync(P.data('schedule-state.json'), JSON.stringify({ [`Buoy|${near}|daily@${day}`]: 'run' }));
    J.runs.change('at:Buoy', 'later'); const t = read(FILE).at(-1).at; const ran = st()[`Buoy|${t}|daily@${day}`]; fs.writeFileSync(P.data('schedule-state.json'), '{}'); J.runs.change('at:Buoy', 'earlier'); J.runs.change('at:Buoy', 'earlier'); out.again = [ran, st()[`Buoy|${read(FILE).at(-1).at}|daily@${day}`]]; } else out.again = ['run', 'skipped']; }
// what the review of 29 Dec 2026 found: two times half an hour apart; what ran late yesterday; the brain's damaged settings; its hour moved after it read
{ const st = P.data('schedule-state.json'), ds = (d) => S.localDay(d), n = new Date(), y = new Date(n.getFullYear(), n.getMonth(), n.getDate() - 1), all = read(FILE);
  all.push({ name: 'Twin', at: ['07:30', '08:00'], prompt: 'x' }, { name: 'Late', at: '23:00', prompt: 'x' }); fs.writeFileSync(FILE, JSON.stringify(all));
  fs.writeFileSync(st, JSON.stringify({ [`Twin|07:30|daily@${ds(y)}`]: 'run', [`Late|23:00|daily@${ds(y)}`]: 'run' }));
  J.runs.change('at:Twin', 'later'); J.runs.change('at:Late', 'later'); const s = read(st);
  out.twice = [s[`Twin|08:00|daily@${ds(y)}`], s[`Twin|08:30|daily@${ds(y)}`], s[`Late|23:30|daily@${ds(y)}`]];
  const box = path.join(P.STATE || path.dirname(st), 'made-up-brain'), f = path.join(box, 'settings.json'), pad = (x) => String(x).padStart(2, '0'), hm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`; fs.mkdirSync(box, { recursive: true });
  const Q = { ...J, P: { ...P, SHARED: true, brainSettings: () => box } }; require(ROOT + '/app/core/engine/run/runs.js')(Q);
  fs.writeFileSync(f, '{"worker": "ollama",'); out.damaged = [Q.runs.change('all', 'off') !== '', Q.runs.change('brain', 'off') !== '', fs.readFileSync(f, 'utf8'), 'runsOff' in J.settings];
  const m = n.getHours() * 60 + n.getMinutes(); if (m > 5 && m < 1400) { const was = new Date(+n - 5 * 6e4), to = new Date(+was); to.setSeconds(0, 0); to.setMinutes(to.getMinutes() + 30);
    fs.writeFileSync(f, JSON.stringify({ worker: 'ollama', reads: hm(was) })); fs.writeFileSync(path.join(box, 'night.json'), JSON.stringify({ done: Date.now() / 1000 - 60 })); Q.runs.change('brain', 'later'); const v = read(f); out.after = [v.worker, v.reads === hm(to), v.readsAfter * 1000 === +to];
  } else out.after = ['ollama', true, true]; }
out.all = [J.runs.change('all', 'off'), J.settings.runsOff, J.runs.allOff(), get('Harbour news').on, J.runs.change('all', 'erase') !== '', J.runs.change('all', 'on'), 'runsOff' in J.settings];
out.check = [J.runs.change(get(N).id, 'off'), get(N).on]; const key = J.settings.runs; out.key = Object.keys(key);
out.gone = [J.runs.change(get(N).id, 'erase'), !!get(N), J.runs.change('check:nosuch', 'off')];
console.log(JSON.stringify(out)); process.exit(0);"""
OWNED = r"""import json, os, sys, time
sys.path.insert(0, sys.argv[1])
from brain.__main__ import Owned
from brain import settings
f, out = settings.folder() / "owner", {}
settings.folder().mkdir(parents=True, exist_ok=True)
Owned.LOOKS = 3
old = lambda: os.utime(f, (time.time() - 900,) * 2)
def looks(o, n=6): return [o.left() for _ in range(n)][-1]
out["alone"] = looks(Owned())
f.write_text("1"); o = Owned(); out["with him"] = looks(o)
old(); out["asleep"] = o.left(); out["gone"] = looks(o)
out["left from before"] = looks(Owned())
print(json.dumps(out))"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        env = {**os.environ, "NOTSKYNET_HOME": d}
        r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return check("the list is made", False, (r.stderr or r.stdout)[-500:])
        rows = {x[1]: x for x in o["list"]}
        check("the schedule is in it in words, with when it last ran and what became of today's; what is long past is not",
              rows.get("Harbour news") == ["at", "Harbour news", "Monday to Friday at 07:30 and 12:30", True, True, ""] and rows.get("Tide look") == ["at", "Tide look", "Every day at 18:00", True, True, "missed today"] and "Old one" not in rows, str(o["list"]))
        check("so are the small checks, an app's and his own", rows.get("Lobster check", [0] * 3)[2] == "Every 90 minutes, 9:00 to 21:00" and "Bills and renewals" in rows and o["named"], str(o["list"]))
        check("nothing of what a routine is told to do is shown", not o["leak"])
        check("off keeps it and never runs it; on brings it back", o["off"] == ["", False, True] and o["due"] is None and o["back"] == ["", False], str([o["off"], o["due"], o["back"]]))
        check("erased is gone from the schedule, and kept aside", o["erase"] == ["", False, ["Harbour news", "Old one"], ["Tide look"]], str(o["erase"]))
        check("how often: a check goes by steps, a routine by its days, and by half an hour earlier or later; no further than there is",
              o["often"][0].startswith("Every 90 minutes") and o["often"][2].startswith("Every hour") and o["often"][5].startswith("Every 3 hours") and o["times"] == ["mon", "daily", True, ["08:00", "13:00"], ["07:30", "12:30"], True], str([o["often"], o["times"]]))
        check("a changed time is for the next time: what ran today does not run again, and one behind the clock is not run at once", o["again"] == ["run", "skipped"], str(o["again"]))
        check("two times half an hour apart are not taken for each other, and what ran late yesterday does not run again after midnight", o["twice"] == ["run", "skipped", "run"], str(o["twice"]))
        check("settings of the brain that cannot be read are not written over, and nothing is half switched", o["damaged"] == [True, True, '{"worker": "ollama",', False], str(o["damaged"]))
        check("the brain's hour, moved after it read, does not count again today", o["after"] == ["ollama", True, True], str(o["after"]))
        check("everything off, and on again, each with its own light kept", o["all"] == ["", True, True, True, True, "", False], str(o["all"]))
        src = lambda *p: open(os.path.join(ROOT, "app", *p), encoding="utf-8").read()
        check("...and then nothing starts by itself: the schedule, the checks, new messages, getting ready, the close of the day, the briefing, what is fetched ahead", "allOff && !e.on" in src("core", "engine", "run", "schedule.js")
              and "set.runsOff === true ? []" in src("features", "reminders", "nudger.js") and "runsOff" in src("features", "presence", "msgwatch.js") and "runsOff" in src("core", "engine", "run", "ready.js") and src("features", "presence", "presence.js").count("runsOff") == 1 and "if (how === 'back' && J.settings.runsOff === true) return false;" in src("features", "presence", "catchup.js") and "runsOff !== true) J.prefetch" in src("core", "engine", "run", "main.js") and src("core", "engine", "run", "main.js").count("J.prefetch.tick") == 1)
        check("a check is switched off and erased too", o["check"] == ["", False] and len(o["key"]) == 1 and o["gone"][:2] == ["", False] and o["gone"][2], str([o["check"], o["key"], o["gone"]]))
        check("a spoken name finds the one it means, and nothing else", o["found"][:1] == ["Lobster check"] or o["found"][0] == "Lobster check", str(o["found"]))
        check("...a name that is none of them finds none", o["found"][1] == "Harbour news" and o["found"][2:] == [None, None], str(o["found"]))
        nud = open(os.path.join(ROOT, "app", "features", "reminders", "nudger.js"), encoding="utf-8").read()
        check("the checks that are off are not run", "if (off[checkId(n)]) continue;" in nud)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        env = {**os.environ, "BRAIN_HOME": os.path.join(d, "pages"), "BRAIN_SETTINGS": os.path.join(d, "settings"), "PYTHONUTF8": "1"}
        r = subprocess.run([sys.executable, "-B", "-c", OWNED, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return check("the brain knows whose it is", False, r.stderr[-500:])
        check("the brain's program ends when the assistant it belongs to is gone, not for a PC that slept, and runs on where there is none",
              o == {"alone": False, "with him": False, "asleep": False, "gone": True, "left from before": False}, str(o))
    js = r"""const I = require('./app/core/mind/intents.js'), f = I.localIntent || I; console.log(JSON.stringify(process.argv.slice(1).map((t) => f(t)))); process.exit(0);"""
    says = ["Show me my routines", "What runs by itself?", "Turn off the tide look routine", "turn the tide look routine off", "resume the lobster check", "stop", "turn off the light", "Turn off all my routines", "stop everything that runs by itself", "turn all routines back on", "run the tide look less often", "turn everything off"]
    o = json.loads(subprocess.run(["node", "-e", js, *says], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60).stdout.strip().splitlines()[-1])
    check("it is asked for and switched by voice", o == [{"settings": True, "at": "routines"}] * 2 + [{"routine": {"to": "off", "name": "the tide look"}}] * 2 + [{"routine": {"to": "on", "name": "the lobster"}}, o[5], None] + [{"routine": {"to": t, "all": True}} for t in ("off", "off", "on")] + [{"routine": {"to": "less", "name": "the tide look"}}, o[11]] and not (o[11] or {}).get("routine") and not (o[5] or {}).get("routine"), str(o))
