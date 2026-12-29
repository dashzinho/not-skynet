"""23 Nov 2026: the nightly review was working blind, and so was the guard that judges merged fixes. The health report
said "0 requests in the last 2 days" over about 270 turns: log lines carry only a time of day, and every line a second
out of order (two writers) was taken for midnight (25 backward steps in the log, 2 real ones), so two days of requests
were dated weeks back. Since then: the log writes the date as its own line, the report dates every line from it (and
old stretches from real jumps only); what a night found and could not settle is carried to the next one; the app
health report leaves out its own test runs and wrong calls; a repair keeps its cause, a part that keeps failing rests,
and a part that has grown heavy while idle is as broken as one that stopped."""
import datetime as dt, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-300:]


def py(home, *args, stdin=None):
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "PYTHONUTF8": "1"}
    r = subprocess.run([PY, *args], capture_output=True, text=True, encoding="utf-8", env=env, input=stdin, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"_raw": (r.stdout + r.stderr)[-300:]}


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    import selfreport as SR

    # ---- dating the log ----
    day = dt.date(2026, 11, 22)
    # the real shape: two writers a few seconds apart, all one day
    lines = ["10:00:00 --- server start", "10:00:05 submit (session up): one", "10:00:03 ear {}", "16:21:09 submit (session up): two",
             "16:21:05 running: x", "17:26:49 submit (session up): three", "17:26:46 claude started", "23:10:00 submit (session up): four"]
    got = SR.dated(lines, day)
    check("lines a few seconds out of order are not midnights (the whole day stays one day)",
          len(got) == len(lines) and {d.date() for d, _ in got} == {day}, str(sorted({str(d.date()) for d, _ in got})))
    # a real midnight in an old log without markers: counted back from the file's last day
    old = ["22:00:00 submit: a", "23:59:50 submit: b", "00:00:10 submit: c", "09:00:00 submit: d"]
    got = SR.dated(old, day)
    check("a real midnight still rolls the day (dated back from the file's last change)",
          [str(d.date()) for d, _ in got] == ["2026-11-21", "2026-11-21", "2026-11-22", "2026-11-22"], str([str(d) for d, _ in got]))
    # the date lines the app writes now decide, even after days with the PC off
    marked = ["21:00:00 --- day 2026-11-18", "21:00:01 submit: a", "08:00:00 --- day 2026-11-22", "08:00:02 submit: b", "08:00:01 ear {}",
              "00:00:00 --- day 2026-11-23", "00:00:03 submit: c"]
    got = SR.dated(marked, dt.date(2026, 11, 30))
    check("a date line dates what follows for certain (days off in between, lines out of order)",
          [str(d.date()) for d, _ in got] == ["2026-11-18", "2026-11-22", "2026-11-22", "2026-11-23"] and all("--- day" not in t for _, t in got),
          str([str(d) for d, _ in got]))
    # the stretch before the first date line (the upgrade night) is counted back from it
    mixed = ["23:50:00 submit: old", "00:10:00 submit: old2", "09:00:00 --- day 2026-11-23", "09:00:01 submit: new"]
    got = SR.dated(mixed, dt.date(2026, 11, 23))
    check("lines from before the first date line are dated back from it",
          [str(d.date()) for d, _ in got] == ["2026-11-22", "2026-11-23", "2026-11-23"], str([str(d) for d, _ in got]))
    # the swarm's cases (23 Nov 2026)
    dst = ["01:30:00 --- day 2026-10-25", "01:30:01 a", "02:59:59 b", "02:00:00 c (the clock went back an hour)", "12:00:00 d"]
    check("once the log carries date lines, a clock set back never adds a day (it dated a whole day as tomorrow)",
          {str(d.date()) for d, _ in SR.dated(dst, dt.date(2026, 10, 25))} == {"2026-10-25"}, "")
    odd = ["10:00:00 --- day 2026-11-22", "10:00:02 tts stderr Traceback", "03:14:15 INFO a line of that message with its own time", "99:99:99 junk", "10:00:03 submit x",
           "10:00:04 --- day 2026-13-45", "10:00:05 --- day 1999-01-01 is what he said", "10:00:06 last"]
    got = SR.dated(odd, dt.date(2026, 11, 22))
    check("a message's own lines, a line that is not a time and a wrong or quoted date line move nothing",
          {str(d.date()) for d, _ in got} == {"2026-11-22"} and len(got) == 6, str([(str(d), t[:12]) for d, t in got]))
    late = ["12:00:00 a", "23:59:58 b", "00:00:00 c", "23:59:59 late (written just before midnight)", "00:00:01 d", "09:00:00 e"]
    got = [str(d.date()) for d, _ in SR.dated(late, dt.date(2026, 11, 23))]
    check("an old stretch: one late line across midnight is one midnight, not two", got == ["2026-11-22", "2026-11-22", "2026-11-23", "2026-11-22", "2026-11-23", "2026-11-23"], str(got))
    o, err = node(r"""const fs = require('fs'), os = require('os'), path = require('path');
process.env.NOTSKYNET_HOME = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-log3-'));
const J = require('./app/core/engine/run/context').create(); J.log('tts stderr Traceback\n  File "x.py", line 3\n03:14:15 RuntimeError');
setTimeout(() => console.log(JSON.stringify(fs.readFileSync(J.P.LOG, 'utf8').trim().split('\n').length)), 300);""")
    check("a message of several lines is written as one log line", o == 2, str(o or err))
    check("the weekly clean-up no longer cuts the log the review reads to 200 lines", "trim(P.LOG" not in src("app", "core", "engine", "run", "cleanup.py"), "")
    import fixguard as FG
    thin, full = {"requests": 0, "wakes": 0, "wake miss %": 0.0, "rejected %": 0.0}, {"requests": 272, "wakes": 87, "wake miss %": 8.0, "rejected %": 10.2}
    check("a merge is not judged worse against a baseline taken on too little use (a trimmed log, a fresh instance)", FG.worse(thin, full) == [], str(FG.worse(thin, full)))
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as td:
        g = lambda *a: subprocess.run(["git", "-C", td, "-c", "user.name=t", "-c", "user.email=nobody", *a], capture_output=True, text=True).stdout.strip()
        def put(path, text, msg):
            os.makedirs(os.path.dirname(os.path.join(td, path)), exist_ok=True)
            open(os.path.join(td, path), "w").write(text)
            g("add", "-A"); g("commit", "-q", "-m", msg)
            return g("rev-parse", "HEAD")
        g("init", "-q")
        c0 = put("app/core/mind/a.py", "1", "start")
        c1 = put("app/core/evolve/selfreport.py", "2", "a change to the report only")
        put("tests/cases/x.py", "2", "and its test")
        c2 = g("rev-parse", "HEAD")
        c3 = put("app/features/ears/listen.py", "3", "a change to the ears")
        c4 = put("app/features/voice/say.py", "4", "someone else changed the voice later")
        root, FG.ROOT = FG.ROOT, td
        try:
            bad = ["rejected % 0 -> 18.2", "corrections /100 3.4 -> 10.9"]
            check("a change to the health report and a test is not blamed for wake-ups rejected or for corrections", FG.cause({"before": c0, "after": c2}, bad, c2) == ([], []), str(FG.cause({"before": c0, "after": c2}, bad, c2)))
            check("a change to the ears can be, when nothing else that can was changed since", FG.cause({"before": c2, "after": c3}, bad, c3) == (bad, []), str(FG.cause({"before": c2, "after": c3}, bad, c3)))
            check("and is not undone by itself once something else that can move the rate landed after it", FG.cause({"before": c2, "after": c3}, bad, c4) == ([], bad), str(FG.cause({"before": c2, "after": c3}, bad, c4)))
        finally:
            FG.ROOT = root
    fgs = open(os.path.join(os.path.dirname(FG.__file__), "fixguard.py"), encoding="utf-8").read()
    check("an undo after which the self-test fails is taken back", 'git("reset", "--keep", head)' in fgs and "so I took the undo back" in fgs, "")
    check("nor on one missed wake-up of two", FG.worse({"requests": 60, "wakes": 40, "wake miss %": 8.8}, {"requests": 12, "wakes": 2, "wake miss %": 50.0}) == [], "")
    check("two false cut-ins in forty requests are not a rate that undoes a release", FG.worse({"requests": 116, "wakes": 35, "false cut-ins /100": 0.0}, {"requests": 42, "wakes": 30, "false cut-ins /100": 4.8}) == [], "")
    check("ten of them in a hundred are", FG.worse({"requests": 116, "wakes": 35, "false cut-ins /100": 0.0}, {"requests": 100, "wakes": 30, "false cut-ins /100": 10.0}) != [], "")
    check("a merge that changed the safety checks is never undone by the night run", "if safety or went:" in fgs and FG.MOVES[0] == "app/core/engine/run/moved.js" and "app/core/engine/guard/guard" in str(FG.SAFETY) and fgs.index("if safety or went:") < fgs.index('git("revert", "--no-edit", "-m"'), "")
    check("a real worsening is still seen", FG.worse({"requests": 60, "wakes": 40, "wake miss %": 5.0}, {"requests": 60, "wakes": 40, "wake miss %": 30.0}) != [], "")
    # counting: only what the listener or the app itself reports
    home = tempfile.mkdtemp(prefix="assistant-count-")
    os.makedirs(os.path.join(home, "state", "logs"))
    # (yesterday's date: lines stamped 09:00 today were in the future, and not counted, on any run before nine)
    today = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    L = [f"09:00:00 --- day {today}", '09:00:01 ear {"e": "wake", "score": 0.5}', '09:00:01 ear {"e": "state", "s": "listening"}', '09:00:02 ear {"e": "idle", "on": false}',
         '09:00:02 ear {"e": "model", "device": "gpu"}', '09:00:03 ear {"e": "level"}', '09:00:03 ear {"e": "x"}', '09:00:04 ear {"e": "wakevoice", "score": 0.08}', '09:00:05 ear {"e": "cancelled"}',
         '09:01:00 ear {"e": "rejected", "score": 0.2, "text": "not him"}', '09:01:00 ear {"e": "clip", "id": "c1", "kind": "rejected", "text": "not him"}',
         '09:02:00 ear {"e": "text", "text": "Why was that a false cut-in and a reply not spoken?", "trigger": "wake"}', "09:02:00 submit (session up): Why was that a false cut-in and a reply not spoken?",
         "09:02:03 reply: There was no false cut-in; the ear exited once and a leftover session was closed, API Error or not.", "09:03:00 false cut-in, resuming: the weather"]
    open(os.path.join(home, "state", "logs", "assistant.log"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    r = subprocess.run([PY, "-c", "import notskynet_paths; import selfreport as S, datetime as d, json; a = S.analyse(d.datetime.now() - d.timedelta(days=2)); print(json.dumps(dict(a['tot'])))"],
                       capture_output=True, text=True, encoding="utf-8", env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")})
    try:
        tot = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        tot = {"_": (r.stdout + r.stderr)[-300:]}
    check("a wake that was not his voice is a false wake, also when the voice score comes several lines later", tot.get("false wakes (not his voice)") == 1 and not tot.get("wakes") and not tot.get("wake heard nothing"), str(tot))
    check("a rejection is counted once (its kept clip is not a second one)", tot.get("rejected as not him") == 1, str(tot))
    check("talking about a failure is not the failure: only what the app itself reports counts",
          tot.get("requests heard") == 1 and tot.get("false cut-ins") == 1 and not tot.get("replies not spoken") and not tot.get("listener restarts") and not tot.get("leftover sessions") and not tot.get("Claude errors"), str(tot))

    o, err = node(r"""const fs = require('fs'), os = require('os'), path = require('path');
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-log-')); process.env.NOTSKYNET_HOME = home;
const J = require('./app/core/engine/run/context').create();
J.log('first'); J.log('second');
setTimeout(() => { const t = fs.readFileSync(J.P.LOG, 'utf8').trim().split('\n'); console.log(JSON.stringify(t)); }, 300);""")
    check("the log writes the date once, as its own line, before the first line of a day",
          o is not None and len(o) == 3 and " --- day 20" in o[0] and o[1].endswith(" first") and o[2].endswith(" second"), str(o or err))

    o, err = node(r"""const fs = require('fs'), os = require('os'), path = require('path');
process.env.NOTSKYNET_HOME = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-log2-'));
const J = require('./app/core/engine/run/context').create();
for (let i = 0; i < 200; i++) J.log('n' + i);
setTimeout(() => { const t = fs.readFileSync(J.P.LOG, 'utf8').trim().split('\n').slice(1).map((l) => +l.split(' n')[1]); console.log(JSON.stringify({ n: t.length, inOrder: t.every((v, i) => v === i) })); }, 900);""")
    check("log lines are written in the order they were logged (appends used to land in any order)", o is not None and o["n"] == 200 and o["inOrder"], str(o or err))

    # ---- the digest: where the waiting goes ----
    lines = SR.cost_lines([{"file": "abc", "start": dt.datetime(2026, 11, 22, 10), "prompts": 4, "calls": 9, "ctx_start": 65000, "ctx_end": 70000,
                            "written": 60000, "read": 500000, "out": 900, "rebuilds": [], "tools": __import__("collections").Counter({"ToolSearch": 3, "Skill": 2, "Bash": 4}),
                            "waits": [(1.2, False), (1.6, False), (7.0, True), (12.0, True)], "reqs": [], "runs": []}])
    text = "\n".join(lines)
    check("first words are split: answers that needed no tool, answers after tools",
          "needed no tool: median 1.4 s (2)" in text and "after tools: median 9.5 s (2)" in text, text[-400:])
    check("model calls spent only on loading tools are counted", "tool loads (ToolSearch): 3" in text and "skill loads (Skill): 2" in text, "")
    check("a session that starts too heavy is called out", "over budget: a session starts at 65k tokens" in text, "")
    hl = SR.heard_lines([(dt.datetime.now(), 'ear {"e": "text", "text": "x", "waited": 1.5}'), (dt.datetime.now(), 'ear {"e": "text", "text": "y", "waited": 0.9}'),
                         (dt.datetime.now(), 'ear {"e": "text", "text": "old line without it"}')])
    check("how long he waits after his last word is reported", len(hl) == 1 and "1.2 s" in hl[0] and "2 requests" in hl[0], str(hl))
    now = dt.datetime.now().timestamp()
    turns = [{"v": 2, "t": now, "waited_ms": 1000, "sound_ms": 600}, {"v": 2, "t": now, "waited_ms": 1400, "sound_ms": 2600}, {"v": 2, "t": now, "waited_ms": 900, "sound_ms": 500},
             {"v": 2, "t": now, "waited_ms": None, "sound_ms": 90000}, {"v": 2, "t": now, "waited_ms": 90000, "sound_ms": None}, {"t": now, "sound_ms": 90000}, {"v": 2, "t": now - 9 * 86400, "waited_ms": 90000, "sound_ms": 1}]
    fl = SR.silence_lines(turns, dt.datetime.now() - dt.timedelta(days=1))
    check("the silence he sits through, from his last word to the first sound: spoken requests of the period that have both, never an older line",
          len(fl) == 1 and "sound: 1.6 s" in fl[0] and "4.0 s" in fl[0] and "3 requests" in fl[0] and SR.silence_lines([], dt.datetime.now()) == [], str(fl))
    ls = src("app", "features", "ears", "listener.py")
    check("the listener reports that wait with every request", 'LAST["waited"], LAST["ended"] = round(quiet, 2)' in ls and 'waited=LAST.get("waited")' in ls, "")
    check("...and how long writing it down took after that", 'written=round(time.monotonic() - LAST["ended"], 2)' in ls and "J.emit('heard', m.text, m.waited + m.written)" in src("app", "features", "ears", "ear.js"), "")

    # ---- what a night could not settle is carried to the next ----
    home = tempfile.mkdtemp(prefix="assistant-open-")
    oi = os.path.join(ROOT, "app", "core", "evolve", "openitems.py")
    a = py(home, oi, "seen", "Guard chained Bash", "the guard blocks a harmless chained command", "--evidence", "twice on 22 Nov")
    b = py(home, oi, "seen", "guard-chained-bash", "")                       # the same night again: not counted twice
    check("a problem is noted once a night under one key", a.get("nights") == 1 and b.get("nights") == 1 and b.get("key") == "guard-chained-bash", f"{a} {b}")
    import importlib, notskynet_paths
    f = os.path.join(home, "brain", "tracking", "open-items.json")
    items = json.load(open(f, encoding="utf-8"))
    items[0]["nights"] = ["2026-11-20", "2026-11-21"]
    json.dump(items, open(f, "w", encoding="utf-8"))
    c = py(home, oi, "seen", "guard-chained-bash", "", "--evidence", "again")
    check("the third night it must not wait any longer", c.get("nights") == 3 and c.get("due") is True and "failing test" in c.get("say", ""), str(c))
    d = py(home, oi, "seen", "idle-after-5", "he asked for idle after five minutes", "--needs", "him")
    due = py(home, oi, "due")
    check("what waits for his decision is due at once", d.get("due") is True and {x["key"] for x in due.get("due", [])} == {"guard-chained-bash", "idle-after-5"}, str(due))
    e = py(home, oi, "close", "idle-after-5", "--how", "asked", "he said yes")
    left = py(home, oi, "list")
    check("answered or fixed, it is closed", e.get("ok") and [x["key"] for x in left.get("open", [])] == ["guard-chained-bash"], str(left))
    g = py(home, oi, "seen", "idle-after-5", "it came back")
    back = [x["key"] for x in py(home, oi, "list").get("open", [])]
    for i in range(8):
        subprocess.Popen([PY, oi, "seen", f"conc-{i}", f"problem {i}"], env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import time as _t
    for _ in range(60):
        _t.sleep(0.25)
        if sum(1 for x in py(home, oi, "list").get("open", []) if x["key"].startswith("conc-")) == 8:
            break
    check("calls at the same moment lose nothing", sum(1 for x in py(home, oi, "list").get("open", []) if x["key"].startswith("conc-")) == 8, "")
    home2 = tempfile.mkdtemp(prefix="assistant-open2-")
    py(home2, oi, "seen", "a", "first problem")
    open(os.path.join(home2, "brain", "tracking", "open-items.json"), "w").write('[{"key": "a", "problem": "first problem", ')
    bad = py(home2, oi, "list")
    check("a list that cannot be read is kept aside and said so, never taken for empty and overwritten",
          bad.get("ok") is False and any(f.startswith("open-items.json.unreadable") for f in os.listdir(os.path.join(home2, "brain", "tracking"))), str(bad))
    k5 = py(home, oi, "seen", "k5", "p five", "--needs", "--evidence", "ev five")
    check("its options are read in any order, and an unknown one is an error, not silence",
          k5.get("due") is True and py(home, oi, "seen", "k6", "p", "--wrong").get("ok") is False and py(home, oi, "seen", "newkey", "").get("ok") is False, str(k5))
    check("a closed problem that comes back is the same problem again (open, no longer waiting for him)",
          "idle-after-5" in back and g.get("due") is False, f"{g} {back}")
    sk = src("starter", "brain", "skills", "self-improve", "SKILL.md")
    check("the review skill records what it could not settle, and acts on what is due",
          "openitems.py seen" in sk and "openitems.py due" in sk and "must not wait any longer" in sk, "")
    check("the digest carries the open items by itself", "Open from earlier nights" in src("app", "core", "evolve", "selfreport.py"), "")

    # ---- the app health report: real failures, not its own tests ----
    home = tempfile.mkdtemp(prefix="assistant-apph-")
    ab = os.path.join(home, "brain", "abilities", "chat")
    os.makedirs(ab); os.makedirs(os.path.join(home, "state", "apps"))
    json.dump({"name": "chat", "tools": ["chat.py"], "app": {"name": "Chat"}}, open(os.path.join(ab, "ability.json"), "w"))
    now = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    rows = [{"cmd": "no-such-command", "ok": False, "code": 2, "error": "unknown command 'no-such-command'"},
            {"cmd": "info", "ok": False, "code": 1, "error": "Friends has no season 99", "check": True},
            {"cmd": "search", "ok": False, "code": 1, "error": "nothing in the catalog for 'zzqqxxnotatitle'"},
            {"cmd": "open-chat", "ok": False, "code": 1, "error": "'Mum' did not open"}, {"cmd": "open-chat", "ok": False, "code": 1, "error": "'Mum' did not open"},
            {"cmd": "read", "ok": False, "code": 1, "error": "no single chat called 'Sam'"},
            {"cmd": "read", "ok": True, "code": 0, "error": ""},
            {"cmd": "volume", "ok": False, "code": 2, "error": "bad arguments"},
            {"cmd": "send", "ok": False, "code": 4, "error": "KeyError: 'x'"},
            {"cmd": "play", "ok": True, "code": 0, "error": "", "fallback": [{"selector": "play", "used": 1}]}]
    with open(os.path.join(home, "state", "apps", "chat.jsonl"), "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps({"at": now, "ms": 10, **r}) + "\n")
    h = py(home, os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py"), "health")
    app = (h.get("apps") or [{}])[0]
    rep, mis = app.get("repair", {}), app.get("misuse", {})
    check("the check's own deliberate failures are left out", "no-such-command" not in rep and "info" not in rep and "search" not in rep and app.get("runs") == 7, str(app)[:300])
    check("the same refusal twice is a command to repair; once is the app saying no",
          rep.get("open-chat", {}).get("repeated") == {"'Mum' did not open": 2} and "read" not in rep, str(rep))
    check("a bug and a selector that only worked through a fallback are repairs", rep.get("send", {}).get("bugs") == 1 and rep.get("play", {}).get("fallbacks") == 1, str(rep))
    check("a wrong call is the usage line's fault, not the code's", mis.get("volume", {}).get("times") == 1 and "volume" not in rep, str(mis))
    ak = src("app", "features", "abilities", "apps", "appkit.py")
    check("a check run is marked in the run log, and --help answers like commands",
          'entry["check"] = True' in ak and 'cmd in ("--help", "-h", "help")' in ak and '"NOTSKYNET_APP_CHECK": "1"' in src("app", "features", "abilities", "apps", "onboard.py"), "")

    # ---- self-healing: the cause is kept, a storm rests, a heavy part is a broken part ----
    o, err = node(r"""const H = require('./app/core/engine/run/heal'), F = require('./app/core/engine/run/footprint'), fs = require('fs'), os = require('os'), path = require('path');
const f = path.join(os.tmpdir(), 'heal-storm-' + Date.now() + '.jsonl');
let t = 1e12; const said = []; const h = new H.Healer({ file: f, log: () => {}, say: (x) => { said.push(x); return true; }, now: () => t });
h.note('voice', 'Traceback (most recent call last):\n  File "tts_daemon.py", line 12\nRuntimeError: CUDA out of memory');
h.incident('voice', 'the voice engine stopped (exit code 1)', 'restarted it');
const first = JSON.parse(fs.readFileSync(f, 'utf8').trim().split('\n')[0]);
t += 200e3; h.note('voice', 'an old line'); t += 200e3; h.incident('voice', 'stopped again', 'restarted it');
const second = JSON.parse(fs.readFileSync(f, 'utf8').trim().split('\n')[1]);
const rests = [];
for (let i = 0; i < 9; i++) { t += 5000; rests.push(h.resting('session')); h.incident('session', 'did not start', 'trying again'); }
const afterStorm = h.resting('session'); t += H.REST_MS + 1000; const later = h.resting('session');
const rows = fs.readFileSync(f, 'utf8').trim().split('\n').map((l) => JSON.parse(l)).filter((r) => r.part === 'session');
const over = F.over({ stage: { mb: 2156, cpu: 40.1 }, orb: { mb: 50, cpu: 1 }, voice: { mb: 3400, cpu: 0 }, app: { mb: 267, cpu: 1 } });
console.log(JSON.stringify({ first, second, rests, afterStorm, later, stormLines: rows.filter((r) => /rests 15 minutes/.test(r.action)).length, other: h.resting('voice'), over }));""")
    if o is None:
        check("self-healing ran", False, err)
    else:
        check("a repair keeps what the part said before it failed", "CUDA out of memory" in o["first"].get("detail", ""), str(o["first"]))
        check("...but not what it said long before", "detail" not in o["second"], str(o["second"]))
        check("a part repaired eight times in an hour rests (one try per quarter of an hour, not hundreds)",
              o["rests"][:8] == [0] * 8 and o["rests"][8] > 0 and o["afterStorm"] > 14 * 60e3 and o["later"] == 0 and o["stormLines"] == 1, str(o)[:300])
        check("and only that part", o["other"] == 0, "")
        check("a window that grew heavy while idle is over its budget; his models are not judged here",
              [x["part"] for x in o["over"]] == ["stage"] and "2156 MB" in o["over"][0]["why"] and "40%" in o["over"][0]["why"], str(o["over"]))
    for f, what in (("app/features/voice/speech.js", "J.healer.resting('voice')"), ("app/features/ears/ear.js", "J.healer.resting('hearing')"), ("app/core/engine/plugs/harness.js", "J.healer.resting('session')"),
                    ("app/features/screen/desktop.js", "J.healer.resting('stage')")):
        check(f"{f.split('/')[-1]}: its restarts respect the rest", what in src(*f.split("/")), "")
    o, err = node(r"""const F = require('./app/core/engine/run/footprint'), fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-fp-')); process.env.NOTSKYNET_HUD_NO_FOOTPRINT = '1';
const real = cp.execFile; let starts = 0; const incidents = [];
cp.execFile = (exe, args, opts, cb) => { if (typeof opts === 'function') cb = opts; if (String(args[0]).endsWith('parts.py')) return cb(null, JSON.stringify({ parts: { stage: { mb: 1300, private_mb: 1500, cpu: 2, pids: [] } }, mb: 1300, cpu: 2, commit_gb: 45.1, commit_limit_gb: 52.9 })); if (cb) cb(null, ''); };
delete require.cache[require.resolve('./app/core/engine/run/footprint')];
const J = { P: { data: (...p) => path.join(home, ...p), PY: 'py', RUNS: 'core' }, s: { lastSubmit: 0, thinking: false, turnOpen: false, earState: 'standby' }, isSpeaking: () => false, log: () => {},
  healer: { incident: (part, why, action) => incidents.push([part, action]), resting: () => 0 }, startStage: () => { starts++; } };
fs.mkdirSync(path.join(home, 'logs'), { recursive: true });
require('./app/core/engine/run/footprint')(J);
let n = 0; const next = () => { if (n++ >= 12) { setTimeout(() => console.log(JSON.stringify({ starts, incidents, row: J.footprint.last() })), 2700); return; } J.footprint.sample(() => next()); };
next();""")
    check("a window still over its budget after a restart is not restarted again and again (it was, every ten minutes): once, then reported",
          o is not None and o["starts"] == 1 and [a for _, a in o["incidents"]].count("restarted it") == 1 and any("reported" in a for _, a in o["incidents"]), str(o or err))
    check("its line has what each part holds and has reserved, and how much of the PC's memory is promised away",
          o is not None and o["row"]["parts"]["stage"] == {"mb": 1300, "private_mb": 1500, "cpu": 2} and o["row"].get("commit_gb") == 45.1 and o["row"].get("commit_limit_gb") == 52.9, str(o and o["row"]))
    o, err = node(r"""const fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-fpc-')); process.env.NOTSKYNET_HUD_NO_FOOTPRINT = '1'; let starts = 0; const incidents = [];
cp.execFile = (exe, args, opts, cb) => { if (typeof opts === 'function') cb = opts; if (String(args[0]).endsWith('parts.py')) return cb(null, JSON.stringify({ parts: { stage: { mb: 600, cpu: 42, pids: [] } } })); if (cb) cb(null, ''); };
fs.mkdirSync(path.join(home, 'logs'), { recursive: true });
const run = (left) => new Promise((done) => { delete require.cache[require.resolve('./app/core/engine/run/footprint')];
  const J = { P: { data: (...p) => path.join(home, ...p), PY: 'py', RUNS: 'core' }, s: { lastSubmit: 0, earState: 'standby' }, isSpeaking: () => false, log: () => {}, healer: { incident: (part, why, action, o) => incidents.push([action, o]), resting: () => 0 }, startStage: () => { starts++; } };
  require('./app/core/engine/run/footprint')(J); const next = () => (left-- ? J.footprint.sample(next) : done()); next(); });
run(5).then(() => run(5)).then(() => setTimeout(() => console.log(JSON.stringify({ starts, incidents })), 2700));""")
    check("processor use alone restarts nothing: it is reported once a day, also when the app starts again in between, and not as a repair",
          o is not None and o["starts"] == 0 and o["incidents"] == [["reported for the nightly review", {"repair": False}]], str(o or err))
    fp = src("app", "core", "engine", "run", "footprint.js")
    check("the footprint is sampled, logged for the review, and a window twice over its idle budget is restarted",
          "parts.jsonl" in fp and "streak[o.part] < 2" in fp and "J.healer.incident(o.part" in fp and "'./footprint'" in src("app", "core", "engine", "run", "main.js"), "")
    pl = SR.parts_lines.__doc__ or ""
    home = tempfile.mkdtemp(prefix="assistant-parts-")
    os.makedirs(os.path.join(home, "state", "logs"))
    with open(os.path.join(home, "state", "logs", "parts.jsonl"), "w") as fh:
        for i in range(3):
            fh.write(json.dumps({"t": int(dt.datetime.now().timestamp()) - i * 300, "idle": True, "parts": {"stage": {"mb": 2100, "cpu": 40}, "voice": {"mb": 3400, "cpu": 0}}, "over": ["stage"]}) + "\n")
        fh.write(json.dumps({"t": int(dt.datetime.now().timestamp()), "idle": False, "parts": {"stage": {"mb": 9000, "cpu": 300}}}) + "\n")
    r = subprocess.run([PY, "-c", "import notskynet_paths; import selfreport as S, datetime as d; print('\\n'.join(S.parts_lines(d.datetime.now() - d.timedelta(days=1))))"],
                       capture_output=True, text=True, encoding="utf-8", env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")})
    check("the review reads what each part took while idle, and which were over budget",
          "while idle (3 samples): 5.4 GB" in r.stdout and "stage 2100 MB 40%" in r.stdout and "stage (3 samples, last " in r.stdout, (r.stdout + r.stderr)[-300:])
