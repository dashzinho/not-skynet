"""29 Dec 2026: the wiki listed the calendar at night, the daily round morning and evening, each in a way of its own. The core
reads it once for everybody (app/core/engine/plugs/incoming.js): the wiki's program asks it, the days ahead are put at hand
(features/presence/agenda.py). The real incoming.js, server.js, agenda.py and app/core/memory/learn/worker.py; only the account is made up."""
import datetime as dt, json, os, subprocess, sys, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const fs = require('fs'), path = require('path');
const P = { ...require('./app/core/engine/settings/paths'), PLUGS: process.argv[1] };
const hs = {}, logs = []; let off = [];
const base = { P, settings: {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).forEach((f) => f(a)), log: (m) => logs.push(m), accountsOff: () => off };
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require('./app/core/engine/run/server.js')(J); require('./app/core/engine/plugs/incoming.js')(J);
J.server.listen(0, '127.0.0.1', () => { fs.mkdirSync(path.dirname(P.ENDPOINT), { recursive: true }); fs.writeFileSync(P.ENDPOINT, JSON.stringify({ port: J.server.address().port, token: J.TOKEN, pid: process.pid })); console.log(JSON.stringify({ at: P.ENDPOINT, read: J.incoming.key })); });
process.stdin.on('data', (d) => { for (const c of String(d).trim().split('\n')) { if (c === 'off') off = ['claude_ai_Google_Calendar']; if (c === 'on') off = []; if (c === 'changed') J.emit('harness', { k: 'tool', name: 'mcp__claude_ai_Google_Calendar__create_event' }); if (c === 'logs') { console.log(JSON.stringify(logs)); continue; } console.log('ok'); } });
"""


def run(check):
    home, core, sets = (tempfile.mkdtemp(prefix=f"assistant-incoming-{n}-") for n in ("home", "core", "set"))
    today = dt.date.today()
    day = lambda n: (today + dt.timedelta(days=n)).isoformat()
    events = [{"summary": "Choir", "start": {"dateTime": f"{day(1)}T19:00:00+00:00"}, "end": {"dateTime": f"{day(1)}T20:00:00+00:00"}, "location": "Town hall"},
              {"summary": "TODO: Renew the library card", "start": {"date": day(-5)}, "end": {"date": day(-4)}}, {"summary": "TODO: Water the plants", "start": {"date": day(2)}, "end": {"date": day(3)}},
              {"summary": "Old lunch", "start": {"dateTime": f"{day(-3)}T11:00:00+00:00"}, "end": {"dateTime": f"{day(-3)}T12:00:00+00:00"}}, {"summary": "Far away", "start": {"date": day(40)}, "end": {"date": day(41)}},
              {"status": "cancelled", "id": "x"}]
    count = os.path.join(core, "count.txt")
    # (in the place of incoming.py: how often the account is asked, and what it holds)
    with open(os.path.join(core, "incoming.py"), "w", encoding="utf-8") as f:
        f.write(f"import json,sys,time\nw=json.load(sys.stdin)['what']\nopen({count!r},'a').write(w+'\\n')\ntime.sleep(1.2)\n"
                f"print(json.dumps({{'ok':True,'data':json.loads({json.dumps(events)!r}) if w=='calendar' else {{'threads':[{{'id':'t'}}],'older':False}}}}))\n")
    env = {**{k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_KEY", "NOTSKYNET_UNATTENDED", "BRAIN_DIRECT")}, "NOTSKYNET_HOME": home, "BRAIN_HOME": tempfile.mkdtemp(), "BRAIN_SETTINGS": sets, "PYTHONUTF8": "1", "PYTHONPATH": os.path.join(ROOT, "app", "core", "memory") + os.pathsep + os.path.join(ROOT, "app", "core", "engine", "settings")}
    p = subprocess.Popen(["node", "-e", JS, core], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env)

    def tell(c):
        p.stdin.write(c + "\n"); p.stdin.flush()
        return p.stdout.readline().strip()
    asked = lambda: open(count).read().split() if os.path.exists(count) else []
    agenda = lambda *a, **e: subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "presence", "agenda.py"), *a], capture_output=True, text=True, encoding="utf-8", env={**env, **e}, timeout=60)
    wiki = lambda what: subprocess.run([sys.executable, "-c", f"import json\nfrom brain import worker\ntry:\n    print(json.dumps(worker.shared({what!r})))\nexcept worker.Unavailable as e:\n    print('refused:', e)"], capture_output=True, text=True, encoding="utf-8", env=env, cwd=home, timeout=60).stdout.strip()
    try:
        gate = json.loads(p.stdout.readline() or "{}")
        write = lambda **m: open(os.path.join(sets, "owner"), "w", encoding="utf-8").write(json.dumps({"pid": 1, "off": [], "gate": {**gate, "keys": "k", **m}}))
        write()
        r = agenda("refresh", NOTSKYNET_UNATTENDED="1")
        check("a routine looks at the calendar in one step, also when nobody attends it", r.returncode == 0 and "Choir, Town hall" in r.stdout and "Water the plants" in r.stdout and "Still open" in r.stdout and "library card" in r.stdout, r.stdout + r.stderr[-400:])
        check("...with nothing that is over or far away", "Old lunch" not in r.stdout and "Far away" not in r.stdout, r.stdout)
        check("the day ahead is at hand after it", "Choir" in agenda("tomorrow").stdout, agenda("tomorrow").stdout)
        got = json.loads(wiki("calendar"))
        check("the wiki gets the same reading, whole, and the account was asked once", len(got) == len(events) and asked() == ["calendar"], str(asked()))
        check("mail comes the same way", json.loads(wiki("mail")) == {"threads": [{"id": "t"}], "older": False} and json.loads(wiki("mail"))["older"] is False and asked().count("mail") == 1, str(asked()))
        agenda("refresh")
        check("a second round soon after asks nobody again", asked().count("calendar") == 1, str(asked()))
        tell("changed"); agenda("refresh")
        check("...but once he changed something there it is read anew, and --now always is", asked().count("calendar") == 2 and agenda("refresh", "--now").returncode == 0 and asked().count("calendar") == 3, str(asked()))
        # a change of his while a reading is under way: that reading is made again
        n = asked().count("calendar"); tell("changed"); late = threading.Timer(0.6, lambda: tell("changed")); late.start()
        slow = agenda("refresh", "--now"); late.join()
        check("a reading that a change of his overtook is made again", slow.returncode == 0 and asked().count("calendar") == n + 2, str(asked()))
        # the quick answer to "what's on tomorrow?" looks for itself when the picture is not of just now; a look that fails hides nothing that was read before
        n = asked().count("calendar"); tell("changed"); said = agenda("tomorrow").stdout
        check("\"what's on tomorrow?\" is read again first, and not when it was read a moment ago", said.startswith("Tomorrow you have Choir") and asked().count("calendar") == n + 1 and "Choir" in agenda("tomorrow").stdout and asked().count("calendar") == n + 1, said + str(asked()))
        reader = os.path.join(core, "incoming.py"); good = open(reader, encoding="utf-8").read(); open(reader, "w", encoding="utf-8").write("print('{}')")
        r = agenda("refresh", "--now"); open(reader, "w", encoding="utf-8").write(good)
        check("a look that fails says so, and gives what was read before with its hour", r.returncode == 3 and r.stdout.startswith("not read:") and "as it stood at " in r.stdout and "Choir, Town hall" in r.stdout, r.stdout + r.stderr[-300:])
        write(read="0" * 48)
        check("without the key nothing is handed out", wiki("calendar") == "null", wiki("calendar"))
        write()
        tell("off"); r = agenda("refresh")
        check("switched off, it is read for nobody, not even what was read before", r.returncode == 3 and "switched off" in r.stdout and "yourself" not in r.stdout and wiki("calendar").startswith("refused:") and "Choir" not in r.stdout and asked().count("calendar") == 6, r.stdout + wiki("calendar"))
        tell("on"); logs = tell("logs")
        check("what stands there is in no log", "Choir" not in logs and "library" not in logs, logs[:300])
        p.kill(); p.wait()
        check("no core there: the wiki reads by itself, as ever", wiki("calendar") == "null", wiki("calendar"))
        sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "guard"))
        import guard_trust
        check("what a look at the calendar brings counts as read from outside", guard_trust.outside("Bash", {"command": "python D:/made-up/app/features/presence/agenda.py refresh"}) == "agenda" and not guard_trust.outside("Bash", {"command": "python agenda.py today"}), "")
    finally:
        p.kill()
