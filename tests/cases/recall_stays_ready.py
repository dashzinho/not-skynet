"""26 Dec 2026: the search that comes with a request started a new Python each time, and 4 of 14 took longer than the 400 ms a
request waits. One process stays now (recall.py --serve). It finds the same, sees what changed, is started again when it is
lost, and ends with the app. And what is private does not come along unasked: only that there is something, and where."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tests", "cases"))
from recall_echoes_the_session import PY, brain, recall  # noqa: E402

JS = r"""const h = {}, log = [], cp = require('child_process'), started = [], once = [], spawn = cp.spawn, exec = cp.execFile;
cp.spawn = (...a) => { const c = spawn(...a); started.push(c); return c; };
cp.execFile = (exe, args, ...r) => { if (String(args[0]).endsWith('recall.py')) once.push(args[1]); return exec(exe, args, ...r); };
const J = { P: { APP: process.cwd() + '/app', PY: process.argv[1] }, on: (e, f) => { h[e] = f; }, log: (t) => log.push(t) };
require('./app/core/memory/record/autorecall.js')(J);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const ask = async (text) => { const req = { text, prefix: [], wait: [] }; h['request:compose'](req); await Promise.all(req.wait); return req.prefix.join(''); };
(async () => {
  await ask('Play some music'); await wait(4000);
  const said = await ask('What did we decide about the robot vacuum?'), after = once.length;
  const last = started[0]; last.kill(); if (process.platform === 'win32') exec('taskkill', ['/F', '/T', '/PID', String(last.pid)], () => {});
  await wait(1500); await ask('What did we decide about the robot vacuum?');
  const D = J.autorecall.digest, home = '3 passages about: x\n\n--- profile | 2026-11-18 | me/home.md (personal): Home (score 2.1)\nThe safe is behind the clock\n--- a line of it, code 1234\n\n--- note | undated | topics/boat.md: Boat (score 1)\nThe safe on the boat is blue';
  console.log(JSON.stringify({ said, after, started: started.length, once: once.length, log, digest: D(home, 'safe'), crlf: D(home.replace(/\n/g, '\r\n'), 'safe'), room: [1, 2, 4].map((n) => D(`x\n${Array(n).fill(`\n--- note | undated | topics/boat.md: Boat (score 1)\nThe safe ${'is blue '.repeat(200)}`).join('')}`, 'safe')) }));
})();"""


# 28 Dec 2026: a process that is there before anything is asked, is late once, and is kept; one that stays silent is not
SLOW = r"""const h = {}, cp = require('child_process'), E = require('events'), wrote = [], killed = []; let n = 0, mute = false, delay = 0, now = Date.now(); Date.now = () => now;
const real = setTimeout; global.setTimeout = (f, ms, ...a) => real(f, ms >= 8000 ? 900 : ms, ...a);
cp.spawn = () => { const c = new E(); n++; c.pid = 90 + n; c.stdin = Object.assign(new E(), { write: (l) => { const { id, args } = JSON.parse(l); wrote.push(args[0]); if (!mute) real(() => c.stdout.emit('data', JSON.stringify({ id, out: 'Nothing' }) + '\n'), delay); } }); c.stdout = new E(); c.stdout.setEncoding = () => c.stdout; c.kill = () => killed.push(c.pid); return c; };
cp.execFile = (exe, args, o, cb) => { if (exe === 'taskkill') killed.push(+args[3]); return { on() {} }; };
require('./app/core/memory/record/autorecall.js')({ P: { APP: 'none', PY: 'none' }, on: (e, f) => { h[e] = f; }, log() {} });
const wait = (ms) => new Promise((r) => real(r, ms)), ask = async () => { const r = { text: 'What did we decide about the robot vacuum?', prefix: [], wait: [] }; h['request:compose'](r); await Promise.all(r.wait); };
(async () => { const o = {}; h['session:ready'](); await wait(30); o.there = n; h['ear:state']('listening'); o.soon = wrote.length; now += 9e5; h['ear:state']('standby'); h['ear:state']('listening'); h['ear:state']('listening'); o.roused = wrote.length;
  delay = 600; await ask(); await wait(1200); o.late = [killed.length, n]; mute = true; await ask(); await wait(1100); o.stuck = killed.length; console.log(JSON.stringify(o)); process.exit(0); })();"""


def run(check):
    r = subprocess.run(["node", "-e", SLOW], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {"error": r.stderr[-400:]}
    check("it is there before anything is asked, and is roused once as they begin to speak after a quiet while", (o.get("there"), o.get("soon"), o.get("roused")) == (1, 1, 2), str(o))
    check("one late answer does not end it; one that stays silent is stopped", o.get("late") == [0, 1] and o.get("stuck") == 1, str(o))
    vac = [("user", "Which robot vacuum should I get, the Q7 or the S8?"), ("assistant", "The Q7: the S8 costs twice as much.")]
    with tempfile.TemporaryDirectory() as d:
        env = brain(d, {3 * 86400: vac})
        cut = ["--k", "3", "--before", str(int(time.time()) - 1800), "--floor", "2"]
        p = subprocess.Popen([PY, os.path.join(ROOT, "app", "core", "memory", "record", "recall.py"), "--serve"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")

        def ask(*args):
            p.stdin.write(json.dumps({"id": 7, "args": args}) + "\n"), p.stdin.flush()
            return json.loads(p.stdout.readline())
        first = ask("robot vacuum", *cut)
        check("it finds what a search of its own finds", first["id"] == 7 and first["out"].strip() == recall(env, "robot vacuum", *cut).strip() and "The Q7" in first["out"], str(first)[:300])
        brain(d, {4 * 86400: [("user", "The robot vacuum is called Doris now"), ("assistant", "Noted.")]})
        check("it sees what came since", "Doris" in ask("robot vacuum", *cut)["out"])
        for f in os.listdir(os.path.join(d, "brain", "raw")):
            os.remove(os.path.join(d, "brain", "raw", f))
        check("...and no more of what is gone", ask("robot vacuum", *cut)["out"].startswith("Nothing"))
        check("a request it cannot read stops nothing", ask("--k", "x")["out"] is None and ask("robot vacuum")["out"].startswith("Nothing"))
        p.stdin.close()
        try:
            ended = p.wait(10) == 0
        except subprocess.TimeoutExpired:
            ended = False
            p.kill()
        p.stdout.close()
        check("it ends when nobody can ask any more", ended)
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["node", "-e", JS, PY], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=brain(d, {3 * 86400: vac}), timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the app's side runs, and does not wait for it at its end", False, r.stderr[-400:])
            return
        check("a request gets its memory from the process that stays", "The Q7" in o["said"] and o["after"] == 0, str(o))
        check("...which is started again when it was lost", o["started"] == 2 and o["once"] == 1, str(o))
        sizes = [[len(p) for p in d_.split(" / ")] for d_ in o["room"]]
        check("one page that comes along has the room of all, several share it", 700 < sizes[0][0] <= 900 and len(sizes[1]) == 2 and min(sizes[1]) > 350 and len(sizes[2]) > 2 and all(sum(s) <= 900 for s in sizes), str(sizes))
        for d_ in (o["digest"], o["crlf"]):
            check("what is private is named and not told", "something private is on page home: recall it if they ask" in d_ and "clock" not in d_ and "1234" not in d_ and "blue" in d_, d_)
