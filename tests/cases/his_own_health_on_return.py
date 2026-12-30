"""15 Dec 2026, a week of logs: the login ran out while he was away, every routine after it ended in a second, and
on his return he was welcomed back as if nothing had happened; he learned of it when he asked for something. Whether
Assistant's own health is worth a word on a return is decided by the app, from the record of his repairs (heal.jsonl,
the kind of each row only, never its text), not by the mind, which cannot work then. Here: one plain fact ("My login
expired at 11:40, and 3 routines did not run since."), worth saying by itself however short the absence, said by the
app with the welcome, once per outage, between 8 and 22 only, and not when he has already heard of it or it is over."""
import datetime as dt, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME = os.path.join(ROOT, "app", "features", "presence", "homecoming.py")

JS = r"""const path = require('path'), fs = require('fs');
const { mock } = require('node:test');
const root = process.argv[1];
const at = (h, m) => new Date(2026, 11, 15, h, m).getTime();
mock.timers.enable({ apis: ['Date'], now: at(14, 0) });
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const N = require(path.join(root, 'app/features/reminders/nudger.js'));
const st = { muted: false, heard: 0 }, said = [], logs = [], sent = [], marked = [];
const J = { L: { ...N, isQuiet: () => false, busyNow: () => '' }, P, settings: {}, s: { earState: 'standby', lastSubmit: 0 }, log: (m) => logs.push(m), on: () => {},
  say: (t) => { if (st.muted) return false; said.push(t); return true; }, isSpeaking: () => false, isMuted: () => st.muted, sessionUp: () => true, sessionReady: () => true, offer: () => {},
  sendRequest: (t) => sent.push(t), ear: {}, tts: {}, browserExists: () => true, harnessDescribe: () => 'x', showPage: () => {},
  mindFailure: { told: () => st.heard, mark: (k) => marked.push(k) } };
require(path.join(root, 'app/features/presence/presence.js'))(J);
const H = J.homecoming.sayHealth, key = Math.round(at(11, 40) / 1000);
const fact = { line: 'My login expired at 11:40, and 3 routines did not run since.', key, kind: 'auth' };
const out = {};
mock.timers.setTime(at(3, 10));
out.night = [H(fact), said.length];
mock.timers.setTime(at(14, 0));
st.muted = true; out.muted = [H(fact), said.length]; st.muted = false;
out.nothing = [H(null), H({ line: '', key: 0, kind: '' }), said.length];
out.first = [H(fact), said.slice(), marked.slice(), sent.length];
out.again = [H(fact), said.length];
mock.timers.setTime(at(18, 0));
out.later = [H({ ...fact, line: 'My login expired at 11:40, and 7 routines did not run since.' }), said.length];
// the next outage is told again; one he has already heard of ("my login has expired", said to him during it) is not
const key2 = Math.round(at(17, 30) / 1000);
st.heard = at(17, 45);
out.heard = [H({ ...fact, key: key2 }), said.length];
st.heard = 0;
out.heardStays = [H({ ...fact, key: key2 }), said.length];
out.next = [H({ line: 'The account has had a billing problem since 17:50.', key: key2 + 1200, kind: 'billing' }), said[said.length - 1]];
const src = fs.readFileSync(path.join(root, 'app/features/presence/presence.js'), 'utf8');
out.wired = /gather\(\['health'\]\)\.then\(\(hl\) => \{ if \(!sayHealth\(hl\)\) greet\(\)/.test(src) && /J\.homecoming\.sayHealth\(f\.health\)\) return;/.test(fs.readFileSync(path.join(root, 'app/features/presence/catchup.js'), 'utf8'));
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-health-")
    logs = os.path.join(home, "state", "logs")
    os.makedirs(logs, exist_ok=True)
    now = dt.datetime(2026, 12, 15, 14, 0)
    ts = lambda h, m, day=15: int(dt.datetime(2026, 12, day, h, m).timestamp())

    def back(rows, unattended=(), at=now, away="60", what="back"):
        with open(os.path.join(logs, "heal.jsonl"), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
        with open(os.path.join(logs, "unattended.jsonl"), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in unattended))
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_NOW=at.isoformat())
        args = [sys.executable, HOME, what] + (["--away", away] if what == "back" else []) + ["--json"]
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=ROOT, timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            return {"error": (r.stderr or r.stdout)[-300:]}

    routine = lambda t, name: {"t": t, "part": "routine", "why": f'"{name}" did not finish beside the conversation: the sign-in for the example account ran out', "action": "not done this time"}
    auth = lambda t: {"t": t, "part": "session", "why": 'Claude could not work (auth): "Inbox watch" could not run', "action": "waiting for them to sign in again"}
    outage = [{"t": ts(9, 5), "part": "voice", "why": "the voice engine stopped", "action": "restarted"}, routine(ts(11, 40) - 1, "Inbox watch"), auth(ts(11, 40)), routine(ts(12, 30), "Parcel tracking"), routine(ts(13, 30), "Inbox watch")]
    before = [{"t": ts(9, 30), "name": "Inbox watch", "text": "Nothing new.", "told": "quiet"}]

    b = back(outage, before)
    h = b.get("health") or {}
    check("a login that ran out while he was away is worth a word on his return by itself, as one plain fact with its time and what did not run",
          b.get("worth") is True and h.get("line") == "My login expired at 11:40, and 3 routines did not run since." and h.get("kind") == "auth" and h.get("key") == ts(11, 40), str(b)[:400])
    check("...read from the kinds in the record only: nothing of a row's text is in it, and the facts carry it as his own health",
          "example account" not in json.dumps(b) and "sign-in" not in json.dumps(b) and "HEALTH (your own" in b.get("text", "") and b.get("found") == 0, str(b)[:400])
    quiet = back([{"t": ts(9, 5), "part": "voice", "why": "the voice engine stopped", "action": "restarted"}], before)
    check("a day with only ordinary repairs is not: nothing to say, and the welcome is not made worth it", quiet.get("worth") is False and (quiet.get("health") or {}).get("line") == "", str(quiet)[:300])
    night = back(outage, before, at=dt.datetime(2026, 12, 16, 3, 10))
    check("nothing of it at 03:10", night.get("worth") is False and (night.get("health") or {}).get("line") == "" and "HEALTH" not in night.get("text", ""), str(night)[:300])
    over = back(outage, before + [{"t": ts(13, 45), "name": "Inbox watch", "text": "Nothing new.", "told": "quiet"}])
    check("nor once it is over (a routine has brought a result since)", (over.get("health") or {}).get("line") == "", str(over)[:300])
    old = back(outage, before, at=dt.datetime(2026, 12, 16, 15, 0))
    check("nor from a record older than a day", (old.get("health") or {}).get("line") == "", str(old)[:300])
    kinds = back([{"t": ts(22, 15, 14), "kind": "billing", "part": "session", "why": "x", "action": "told them"}], before[:0], what="health")
    check("a row that carries its kind is read by it, and the day is said when it was not today", kinds.get("line") == "The account has had a billing problem since yesterday at 22:15." and kinds.get("kind") == "billing", str(kinds))
    later = back(outage + [auth(ts(13, 50))], before, what="health")
    check("the same outage keeps the time it began, so it is told once however often it is recorded", later.get("key") == ts(11, 40), str(later))

    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the return runs", False, (r.stderr or r.stdout)[-500:])
        return
    check("on his return the app says it itself, with the welcome and what it needs, and asks the mind for nothing",
          o["first"] == [True, ["Welcome back. My login expired at 11:40, and 3 routines did not run since. It needs renewing before I can think again."], ["auth"], 0], str(o["first"]))
    check("...once per outage: not on the next return, not when more routines have failed since", o["again"] == [False, 1] and o["later"] == [False, 1], str([o["again"], o["later"]]))
    check("...never at 03:10, not while he is muted, and nothing when there is nothing", o["night"] == [False, 0] and o["muted"] == [False, 0] and o["nothing"] == [False, False, 0], str([o["night"], o["muted"], o["nothing"]]))
    check("an outage he has already been told of is not told again on his return; the next one is", o["heard"] == [False, 1] and o["heardStays"] == [False, 1] and o["next"] == [True, "Welcome back. The account has had a billing problem since 17:50."], str([o["heard"], o["heardStays"], o["next"]]))
    check("...on a short absence as on a long one", o["wired"] is True, "")
