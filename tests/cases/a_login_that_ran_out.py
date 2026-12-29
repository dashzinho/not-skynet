"""23 Dec 2026: a login has an end. The one time it was reached, five routines in a row failed on it and their next
request had no answer. Whether there is a login could already be asked (signedIn, features/models/README.md), and was only at the first
start and in the settings window. Now it is looked at once a day, so that he says it before they need him."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const CC = require('./app/features/models/claude-code/index.js'), P = require('./app/core/engine/settings/paths');
const now = Date.parse('2026-12-23T12:00:00Z'), st = (o) => JSON.stringify({ loggedIn: true, authMethod: 'claude.ai', ...o });
const out = { read: [st({ loginExpiresAt: '2026-12-30T00:00:00.000Z' }), st({ loginExpiresAt: '2026-12-22T00:00:00.000Z' }), st({}), st({ authMethod: 'oauth_token', loginExpiresAt: '2026-12-22T00:00:00.000Z' }),
  JSON.stringify({ loggedIn: false }), 'no json'].map((t) => CC.loggedIn(t, now)) };
let tick = null, clock = now; const real = Date.now;
Date.now = () => clock; global.setInterval = (f) => { tick = f; return { unref() {} }; };
let answer = true, asked = 0, waits = false; const told = [];
const J = { P, L: { isQuiet: () => false, busyNow: () => '' }, log: () => {}, say: () => true, bootAt: now, s: {}, ear: {}, tts: {}, awakenWaits: () => waits,
  harness: { signedIn: (cb) => { asked++; cb(answer); } }, mindFailed: (...a) => told.push(a.slice(0, 2)) };
require('./app/core/engine/run/health.js')(J);
const at = (hours, a) => { answer = a; clock = now + hours * 3600e3; tick(); return [asked, told.length]; };
out.days = [at(0, false), at(1, true), at(2, false), at(26, null), at(51, false)];
out.told = told[0];
waits = true; out.first = at(80, false);
J.harness = {}; waits = false; out.cannot = at(110, false);
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, env=dict(os.environ, NOTSKYNET_HOME=home), encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the login was looked at", False, (r.stdout + r.stderr)[-400:])
        return
    check("a login whose end has passed is none; a token of one's own has no such end, and what cannot be read is not known", o["read"] == [True, False, True, True, False, None], str(o["read"]))
    check("it is looked at a minute after the start and then once a day, and only a login that is gone is told", o["days"] == [[0, 0], [1, 0], [1, 0], [2, 0], [3, 1]], str(o["days"]))
    check("...as something nobody asked for: it waits for them when they are away", o["told"] == ["auth", False], str(o["told"]))
    check("...not before their first meeting, which waits for the login itself, nor where the harness cannot tell", o["first"] == [3, 1] and o["cannot"] == [3, 1], str(o))
