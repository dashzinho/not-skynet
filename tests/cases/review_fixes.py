"""21 Nov 2026, from going through his logs and the code:
- a silent housekeeping request (the nightly tidy, the journal before a refresh) muted him until its turn ended; a
  session that died first left him mute and fired the callback late. Now the session ending lifts it.
- with OpenCode chosen but not installed he restarted 556 times in 15 minutes: the window's terminal size messages
  started a session at once, skipping the backoff. Now they wait, and a missing harness falls back to Claude Code.
- "show me the S&P 500 and Nasdaq today on a small card" reopened an old page with old prices (the "show me the X
  card" voice command took it). Now only a short page name reopens a page.
- a stock line said "Good question", which his instructions forbid."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const L = require('./app/core/engine/run/local');
const out = {};
out.fresh = L.localIntent('Show me the S&P 500 and Nasdaq today on a small card.');
out.byName = L.localIntent('show me the budget page');
out.again = L.localIntent('Show me the FPL page again');
const lines = L.stockPhrases();
out.goodQuestion = lines.some((l) => /good question/i.test(l));
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("review fixes ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("a request for fresh data is not taken for reopening an old page", o["fresh"] is None, str(o["fresh"]))
    check("a page is still reopened by its name", (o["byName"] or {}).get("display") == "find" and (o["again"] or {}).get("arg") == "fpl", str(o))
    check("no stock line opens with Good question", not o["goodQuestion"], "")
    src = __import__("source").app_source()
    check("the session ending lifts a silent request", "J.on('session:lost', () => endSilent(false" in src and "SILENT_MAX" in src, "")
    check("a window resize never skips the restart backoff", "!pendingStart && !deaths.length) start(m.cols, m.rows)" in src, "")
    check("a harness that is not installed falls back to one that is (Claude Code first; a PC with only OpenCode gets OpenCode)", "!missing.has(id)" in src and "claude-code', ...all.keys()" in src and "/is not installed/i" in src and "fallback = to" in src, "")
