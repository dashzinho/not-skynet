"""15 Dec 2026, review: Claude Code's notice said the usage limit resets in three days; then a turn failed at the
limit with a text no reset time could be read from, and "an hour on" replaced the three days. Every hour the routines
were sent into the limit again. A reset time that is not known never replaces one that is known and still ahead."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), root = process.argv[1], dir = process.argv[2];
function world(name) {
  const hs = {};
  const J = { P: { data: (f) => path.join(dir, name + '-' + f) }, log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)) };
  require(path.join(root, 'app/features/models/usage.js'))(J);
  return J;
}
const T = Date.now(), D3 = T + 3 * 86400e3, H = 3600e3, out = {};
const near = (a, b) => Math.abs(a - b) < 5000;
{ const J = world('a'); J.usage.limit(D3, { from: 'event' }); const r = J.usage.limit(NaN); out.kept = [near(J.usage.state().until, D3), near(r.until, D3), J.usage.out()]; }
{ const J = world('b'); J.usage.limit(D3, { from: 'event' }); J.usage.limit(undefined); J.usage.limit(T - 5000); out.keptAgain = near(J.usage.state().until, D3); }
{ const J = world('c'); const r = J.usage.limit(NaN); out.unknownFirst = [near(J.usage.state().until, T + H), r.first]; }
{ const J = world('d'); J.usage.limit(D3, { from: 'event' }); J.usage.limit(T + 2 * H); out.knownReplaces = near(J.usage.state().until, T + 2 * H); }
{ const J = world('e'); J.usage.limit(D3, { from: 'event' }); J.usage.ok(); J.usage.limit(NaN); out.afterOk = near(J.usage.state().until, T + H); }
console.log(JSON.stringify(out));
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-usage-")
    r = subprocess.run(["node", "-e", JS, ROOT, d], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    check("a reset three days away, then a failure that names no time: the three days stay", o["kept"] == [True, True, True], str(o["kept"]))
    check("...also when the time given has passed or is missing", o["keptAgain"] is True, str(o["keptAgain"]))
    check("with nothing known, an unknown reset is an hour on, as before", o["unknownFirst"] == [True, True], str(o["unknownFirst"]))
    check("a reset time that IS known replaces the one held", o["knownReplaces"] is True, str(o["knownReplaces"]))
    check("after the limit was over, an unknown one is an hour on again", o["afterOk"] is True, str(o["afterOk"]))
