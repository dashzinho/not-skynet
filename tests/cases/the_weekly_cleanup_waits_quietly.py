"""30 Dec 2026: the week's cleanup looked whether the PC was busy before it looked whether it was due, so the log said every
half hour of a game that it waited, days before there was anything to do. And it put up a page of command counts, said aloud:
that page is gone, the cleanup stays."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), path = require('path'), cp = require('child_process');
const home = process.argv[1], ran = [], out = {};
cp.spawn = (exe, a) => { ran.push(path.basename(a[0])); return { unref() {} }; }; cp.execFile = (exe, a) => { ran.push(path.basename(a[0])); };
global.setTimeout = () => ({ unref() {} });
const put = (f, t) => fs.writeFileSync(path.join(home, f), t), DAY = 86400e3;
function boot(days, game) {
  put('cleanup.last', String((Date.now() - days * DAY) / 1000)); put('resources.json', JSON.stringify({ at: Date.now() / 1000, game }));
  const logs = []; ran.length = 0;
  require('./app/core/engine/run/housekeeping.js')({ P: { data: (f) => path.join(home, f), RUNS: 'runs', EVOLVE: 'evolve', PY: 'py', PYW: 'pyw' }, log: (m) => logs.push(m), on: (e, fn) => { if (e === 'boot') fn(); } });
  return [ran.slice(), logs.length];
}
out.notDue = boot(3, true); out.busy = boot(8, true); out.due = boot(8, false);
console.log(JSON.stringify(out));
"""


def run(check):
    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", JS, home], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=30)
    o = json.loads(r.stdout) if r.returncode == 0 else {}
    check("in a week that is not over nothing waits and nothing is logged, also while the PC is busy", o.get("notDue") == [[], 0], r.stderr[-300:] or str(o))
    check("when it is due it waits for a busy PC, and then only the cleanup runs", o.get("busy") == [[], 1] and o.get("due") == [["cleanup.py"], 0], str(o))
