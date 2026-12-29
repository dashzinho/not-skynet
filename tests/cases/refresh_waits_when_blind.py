"""15 Dec 2026: before the session is refreshed to keep it small, the app looks at what still runs under it, so a
command left at work in the background is not ended with it (9 Dec 2026: a self-test killed four minutes in). But
when the list of processes could not be read (PowerShell slow, an error, nothing printed) the answer was an empty
list, "nothing runs", and the refresh went ahead: the protection was gone exactly when nothing was known. Now a list
that cannot be read, or that does not even hold the app itself, means "not known", and the refresh waits (its
two-hour limit still keeps it from waiting for ever)."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path');
const sw = require(path.join(process.argv[1], 'app/core/memory/record/working.js'));
const root = 100, t0 = 1e12;
const base = [{ ProcessId: root, ParentProcessId: 1, Name: 'node.exe', At: t0, Cmd: 'node main.js' },
  { ProcessId: 200, ParentProcessId: root, Name: 'claude.exe', At: t0, Cmd: 'claude --settings claude-code-settings.json' }];
const busy = [...base, { ProcessId: 300, ParentProcessId: 200, Name: 'python.exe', At: t0 + 600e3, Cmd: 'python tests/selftest.py' }];
(async () => {
  const out = {};
  if (!sw.sure) { console.log(JSON.stringify({ none: true })); return; }
  out.rejects = await sw.sure(() => Promise.reject(new Error('powershell did not start')), root);
  out.throws = await sw.sure(() => { throw new Error('no'); }, root);
  out.nothing = await sw.sure(async () => null, root);
  out.empty = await sw.sure(async () => [], root);
  out.notUs = await sw.sure(async () => [{ ProcessId: 7, ParentProcessId: 1, Name: 'x.exe', At: t0, Cmd: 'x' }], root);
  out.idle = await sw.sure(async () => base, root);
  out.busy = await sw.sure(async () => busy, root);
  console.log(JSON.stringify(out));
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("what still runs under the session is asked", False, (r.stderr or r.stdout)[-400:])
        return
    if o.get("none"):
        check("a list of processes that cannot be read is not 'nothing runs'", False, "no sure() in memory/record/working.js")
        return
    for k, what in (("rejects", "the listing failed"), ("throws", "the listing could not even be started"), ("nothing", "it printed nothing"),
                    ("empty", "it came back empty"), ("notUs", "it does not hold the app itself")):
        check(f"{what}: not known, so the refresh waits (no restart)", len(o[k]) == 1 and "could not be read" in o[k][0], str(o[k]))
    check("a list that was read and shows nothing at work: the refresh goes ahead, as before", o["idle"] == [], str(o["idle"]))
    check("...and one that shows work under the session holds it, by its command, as before", len(o["busy"]) == 1 and "selftest" in o["busy"][0], str(o["busy"]))
    mem = open(os.path.join(ROOT, "app", "core", "memory", "record", "index.js"), encoding="utf-8").read()
    check("the refresh asks that way, and a failed listing is no longer an empty list",
          "stillWorking.sure(procs, process.pid)" in mem and "res(Array.isArray(l) ? l : [])" not in mem and "res(Array.isArray(l) ? l : null)" in mem, "")
    check("...and still not for ever", "2 * 3600e3" in mem and "the fresh session waits" in mem, "")
