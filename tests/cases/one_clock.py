"""29 Dec 2026: every job that runs at a time kept its own time, in a dozen files. They hang on one clock now (app/core/engine/run/clock.js):
it alone ticks, a job that throws stops neither the others nor the clock, a PC that slept and a clock that was changed do no harm,
and it says when the brain reads (app/core/memory/read/settings.py, told_hour)."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const timers = []; let mono = 0; global.setInterval = (f, ms) => { timers.push(ms); global.look = f; return { unref() {} }; };
Object.defineProperty(performance, 'now', { value: () => mono });
const { every } = require('./app/core/engine/run/clock'), log = [], ran = {}, out = {}, J = { log: (t) => log.push(t) };
const job = (n, s, first, f) => every(J, n, s, () => { ran[n] = (ran[n] || 0) + 1; if (f) return f(); }, first), go = (s) => { for (let i = 0; i < s; i += 5) { mono += 5000; look(); } }, took = () => { const r = { ...ran }; for (const k of Object.keys(ran)) delete ran[k]; return r; };
job('bad', 10, undefined, () => { throw new Error('broke'); }); job('worse', 10, undefined, async () => { throw new Error('broke later'); }); job('odd', 60, undefined, () => Promise.reject());
job('short', 10); job('half', 30); job('minute', 60); job('day', 86400, 360);
(async () => {
  go(5); out.early = took(); go(55); out.minute = took(); go(300); out.first = took().day; await null; await null; out.log = [...new Set(log)].sort();
  mono += 8 * 3600e3; look(); out.slept = took(); go(5); out.after = took();
  const real = Date.now; Date.now = () => real() - 86400e3 * 3; go(60); out.clockBack = took().minute; Date.now = () => real() + 86400e3 * 3; go(60); out.clockAhead = took().minute; Date.now = real;
  mono += 24 * 3600e3; look(); out.nextDay = took().day; out.timers = timers;
  console.log(JSON.stringify(out)); process.exit(0);
})();"""
HOURS = r"""const { came } = require('./app/core/engine/run/clock'); console.log(JSON.stringify(JSON.parse(process.argv[1]).map(([h, at]) => came(h, new Date(at * 1000)) / 1000)));"""
SAME = r"""import json, sys
from datetime import datetime, timedelta
sys.path.insert(0, sys.argv[1])
from brain import conversations, settings, write
out, days = [], [datetime(2026, 12, 29), datetime(2027, 1, 1), datetime(2026, 3, 29), datetime(2026, 10, 25), datetime(2026, 3, 1)]
for hours in (["22:00"], ["07:30", "12:00", "23:45"], ["00:00"], ["23:59"], ["18:5", "8:00"]):
    write.put(settings.folder() / "settings.json", json.dumps({"reads": hours}))
    for day in days:
        for m in (0, 1, 449, 450, 719, 720, 1085, 1319, 1320, 1425, 1439):
            at = day + timedelta(minutes=m, seconds=20)
            out.append([hours, at.timestamp(), conversations._hour(at)[0]])
print(json.dumps(out))"""
OWNER = r"""const P = require('./app/core/engine/settings/paths'), I = require('./app/core/engine/run/instance'), fs = require('fs'), path = require('path'), dir = process.argv[1], out = [];
const Q = { ...P, SHARED: true, SHARED_CODE: '', REAL: true, brainSettings: () => dir }, said = () => JSON.parse(fs.readFileSync(path.join(dir, 'owner'), 'utf8')).hour, set = (o) => fs.writeFileSync(path.join(dir, 'settings.json'), JSON.stringify(o));
const { came } = require('./app/core/engine/run/clock'); let n = 0; const every = global.setInterval; global.setInterval = (...a) => { n++; return every(...a); };
const beat = I.keepBrain(Q); out.push(said() === came(['22:00']) / 1000); set({ reads: ['00:00'] }); beat(); out.push(said() === new Date().setHours(0, 0, 0, 0) / 1000); set({ reads: 'late' }); beat(); out.push(said(), n);
console.log(JSON.stringify(out)); process.exit(0);"""
# (jobs, each with what may still tick beside it: watch.js keeps what waits on disk)
JOBS = {"core/engine/run/schedule.js": 0, "core/engine/run/ready.js": 0, "core/engine/run/main.js": 0, "core/engine/run/cure.js": 0, "core/engine/run/newversion.js": 0, "core/engine/run/instance.js": 0, "features/reminders/nudger.js": 0,
        "features/reminders/reminders.js": 0, "features/presence/presence.js": 0, "features/presence/msgwatch.js": 0, "features/presence/focus.js": 0, "features/presence/watch.js": 1}


def run(check):
    def node(js, *a, **env):
        r = subprocess.run(["node", "-e", js, *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, **env})
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            check("the script ran", False, (r.stderr or r.stdout)[-500:])
    o = node(JS)
    if o:
        check("each job runs in its own time, the first one when it is told to", o["early"] == {} and o["minute"] == {"bad": 6, "worse": 6, "odd": 1, "short": 6, "half": 2, "minute": 1} and o["first"] == 1, str(o))
        check("one that throws, at once or later, is in the log and stops nobody", o["log"] == ["bad error broke", "odd error undefined", "worse error broke later"], str(o["log"]))
        check("after a night asleep what came due runs once, at the first look, and a day's job waits for its day", o["slept"] == {"bad": 1, "worse": 1, "odd": 1, "short": 1, "half": 1, "minute": 1} and o["after"] == {} and o["nextDay"] == 1, str(o))
        check("a clock that is put back or ahead holds nothing up and starts nothing", [o["clockBack"], o["clockAhead"]] == [1, 1], str(o))
        check("there is one timer for all of them", o["timers"] == [5000], str(o["timers"]))
    src = lambda f: open(os.path.join(ROOT, "app", f), encoding="utf-8").read()
    n = {f: len(re.findall(r"setInterval\(", src(f))) for f in JOBS}
    check("no job keeps a time of its own beside it", n == JOBS, str({f: x for f, x in n.items() if x != JOBS[f]}))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        env = {"BRAIN_HOME": os.path.join(d, "wiki"), "BRAIN_SETTINGS": os.path.join(d, "learning"), "NOTSKYNET_HOME": os.path.join(d, "his"), "APPDATA": os.path.join(d, "appdata"), "PYTHONUTF8": "1"}
        os.makedirs(env["BRAIN_SETTINGS"])
        r = subprocess.run([sys.executable, "-B", "-c", SAME, os.path.join(ROOT, "app", "core", "memory")], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, **env})
        try:
            its = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return check("the brain's own hours", False, r.stderr[-500:])
        ours = node(HOURS, json.dumps([x[:2] for x in its])) or []
        odd = [(x, y) for x, y in zip(its, ours) if x[2] != y]
        check("the clock and the brain mean the same hour, so neither reads again what the other has read", len(ours) == len(its) and not odd, str(odd[:3]))
        os.remove(os.path.join(env["BRAIN_SETTINGS"], "settings.json"))
        o = node(OWNER, env["BRAIN_SETTINGS"], **env)
        check("he tells the brain which hour has come, anew when it was changed; hours that are none he leaves to it; and he has no timer for it", o == [True, True, None, 0], str(o))
        check("...every minute, on the one clock", "every(J, 'brain', 60, J.tellBrain)" in src("core/engine/run/main.js"))
