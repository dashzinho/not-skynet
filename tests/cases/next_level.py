"""24 Nov 2026: "take it to a next level". What the logs and the code showed was missing, each built and measured:
a television woke him and was answered aloud (three times in one day); "are you awake?" and "restart" went to the
model for one line (three requests in a hundred); "what's on today?" could only be answered by reading the calendar
again; what he mentions unasked had no limit; a request about their screen spent a step fetching a picture of it; an
advice page had no block for the verdict and none for options side by side; nothing let them look over what he had
written down about them."""
import datetime as dt, json, os, shutil, subprocess, sys, tempfile, time, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = sys.executable


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)   # (a guard against a hang, not a speed test: nine tool starts took over ninety seconds on a slow day, 9 Dec 2026)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-400:]


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

    # ---- a television is not him ----
    import numpy as np
    import listener as L
    ev = []
    keep = (L.emit, L.save_clip, L.transcribe, sys.modules.get("speaker"), L.LAST_WAKE_VOICE, dict(L.WAKE))
    fake = types.ModuleType("speaker"); score = [0.0]; asked = []
    fake.enrolled = lambda: True
    fake.score = lambda s: (asked.append(len(s)), score[0])[1]
    try:
        L.emit = lambda e, **k: ev.append((e, k)); L.save_clip = lambda *a, **k: None; L.transcribe = lambda s: "la télévision"
        sys.modules["speaker"] = fake
        rng = np.random.default_rng(1)
        tv = (rng.standard_normal(16000 * 5) * 120).astype(np.int16)          # quiet speech across the room...
        tv[8000:8000 + 1440] = (rng.standard_normal(1440) * 6000).astype(np.int16)   # ...and one loud moment
        check("(the case) a television's quiet speech leaves almost no voice above the usual floor: it used to be let through unjudged",
              len(L.voiced_only(tv)) < 16000 * 1.2 and len(L.voiced_only(tv, floor=60.0)) >= 16000 * 4, str(len(L.voiced_only(tv))))

        def ask(wake, voice, sc):
            L.WAKE["score"], L.WAKE["at"], L.LAST_WAKE_VOICE, score[0] = wake, time.monotonic() - 1, (time.monotonic(), voice), sc
            del ev[:]; del asked[:]
            return L.speaker_ok(tv, "wake")
        check("a wake word that was neither clear nor in his voice: the request itself must be his voice (the television scored 0.35 to 0.48)",
              ask(0.38, 0.33, 0.43) is False and ask(0.35, 0.30, 0.48) is False and any(e == "rejected" for e, _ in ev), str(ev[-2:]))
        check("...and his own voice still passes (0.57 and up on his clips), judged with the quiet speech too and without it, the better counting",
              ask(0.38, 0.33, 0.57) is True and ev[-1][1].get("weak") is True and max(asked) >= 16000 * 4 and len(asked) == 2, str(ev[-1:]) + str(asked))
        check("a clear wake word, or one in his voice, is trusted as before (a short quiet request is not judged at all)",
              ask(0.80, 0.33, 0.10) is True and ask(0.38, 0.60, 0.10) is True, "")
        check("a wake word nothing like his voice is weak however clear (a programme got through at 0.56 with a voice of 0.18)", ask(0.56, 0.18, 0.39) is False, "")
        L.WAKE.update(score=0.4, at=time.monotonic()); L.LAST_WAKE_VOICE = (time.monotonic() - 60, 0.9); score[0] = 0.2
        check("the voice score of an earlier wake word is not this one's", L.speaker_ok(tv, "wake") is False, "")
        L.WAKE.update(score=0.4, at=time.monotonic() - 50); L.LAST_WAKE_VOICE = (time.monotonic() - 49, 0.9)
        check("...and a long request keeps its own (it used to expire after twenty seconds, mid-dictation)", L.speaker_ok(tv, "wake") is True, "")
        check("the rule, on the numbers measured", L.weak_wake(0.49, 0.49) and not L.weak_wake(0.5, 0.2) and not L.weak_wake(0.2, 0.5) and L.weak_wake(0.9, 0.19), "")
        ls = src("app", "features", "ears", "listener.py")
        check("the wake word's score and time are kept as he wakes", 'WAKE["score"], WAKE["at"] = score, time.monotonic()' in ls, "")
    finally:
        L.emit, L.save_clip, L.transcribe = keep[0], keep[1], keep[2]
        if keep[3] is None:
            sys.modules.pop("speaker", None)
        else:
            sys.modules["speaker"] = keep[3]
        L.LAST_WAKE_VOICE = keep[4]; L.WAKE.update(keep[5])

    # ---- a wake word that is not his is not answered at all; the report does not call it a miss ----
    check("a wake word neither clear nor anything like his voice is the television: no chime, no listening (every \"wake-up that heard nothing\" in the logs was one)",
          L.not_him(0.45, 0.14) and L.not_him(0.36, 0.24) and not L.not_him(0.45, 0.25) and not L.not_him(0.6, 0.1) and not L.not_him(0.4, None)
          and L.far_voice(0.14, 0.037) and not L.far_voice(0.14, 0.2) and not L.far_voice(0.18, 0.03) and not L.far_voice(None, 0.03), "")
    ls = src("app", "features", "ears", "listener.py").replace("\r\n", "\n")
    check("...judged before the chime, and only when a voiceprint is in use",
          'if CFG["speaker"] > 0 and (not_him(score, wv) or far):' in ls and ls.index('emit("wakeignored"') < ls.index("chime(wake_chime())") and "wake_voice(None, wv)" in ls, "")
    rep = tempfile.mkdtemp(prefix="assistant-rep-")
    try:
        os.makedirs(os.path.join(rep, "state", "logs"))
        base = dt.datetime.now() - dt.timedelta(hours=2)        # two hours ago, whatever the time is (never in the future)
        base = base.replace(minute=min(base.minute, 50), second=0, microsecond=0)
        day = base.date().isoformat()
        log = [f"{base:%H:%M}:00 --- day {day}"]
        at = lambda t: f"{base.hour:02d}:{base.minute + int(t[3:5]):02d}:{t[6:8]}"     # "10:03:01" -> three minutes and a second after base
        ear = lambda t, **e: log.append(f"{at(t)} ear " + json.dumps(e))
        ear("10:00:01", e="wake", score=0.4); ear("10:00:01", e="wakevoice", score=0.7); ear("10:00:05", e="text", text="What time is it?", trigger="wake")
        ear("10:01:01", e="wake", score=0.4); ear("10:01:01", e="wakevoice", score=0.7); ear("10:01:09", e="cancelled")          # him, and nothing heard: a miss
        ear("10:02:01", e="wake", score=0.4); ear("10:02:01", e="wakevoice", score=0.35); ear("10:02:09", e="cancelled")         # not clearly him: the television
        ear("10:03:01", e="wakeignored", score=0.4, voice=0.1)
        ear("10:04:00", e="echo", seconds=5, quieter_db=3.0, over_room_db=4.0); ear("10:05:00", e="echo", seconds=5, quieter_db=20.0, over_room_db=25.0)
        open(os.path.join(rep, "state", "logs", "assistant.log"), "w", encoding="utf-8").write("\n".join(log) + "\n")
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "evolve", "selfreport.py"), "--days", "1"], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, NOTSKYNET_HOME=rep), timeout=120)
        check("the health report counts as missed only a wake-up in his voice that heard nothing (\"16 of 115\" was 3 of 102: the rest was the television)",
              "1 of 2 wake-ups heard nothing" in r.stdout, r.stdout[:300] + r.stderr[-300:])
        check("...and a small echo cut with other sound in the room is not called a fault (all 13 \"poor\" stretches were one evening with a video on)",
              "1 under 8 dB with other sound in the room" in r.stdout and "look at those" not in r.stdout, r.stdout[:400])
    finally:
        shutil.rmtree(rep, ignore_errors=True)

    # ---- one line needs no model ----
    home = tempfile.mkdtemp(prefix="assistant-next-")
    try:
        rest(check, src, home)
    finally:
        def force(fn, path, exc):                    # (git's objects are read-only)
            try:
                os.chmod(path, 0o700); fn(path)
            except OSError:
                pass
        shutil.rmtree(home, onerror=force)


def rest(check, src, home):
    env = dict(os.environ, NOTSKYNET_HOME=home)
    o, err = node(r"""const I = require('./app/core/mind/intents.js');
const k = (t) => { const r = I.localIntent(t); return !r ? null : r.presence ? 'presence:' + r.presence : r.restart ? 'restart' : r.agenda ? 'paused' + (r.alt ? '|' + r.alt.run.slice(1).join(' ') : '')
  : r.run ? require('path').basename(r.run[0]) + ' ' + r.run.slice(1).join(' ') + (r.page ? '>' + r.page : '') : Object.keys(r)[0]; };
const t = ['Are you awake?', 'Hey Assistant.', 'Hey, Assistant.', 'Can you hear me now?', 'Are you awake, Assistant?', 'Can you speak French?', 'Assistant, how long?', 'Speak again.', 'Can you say something?',
  'Restart.', 'Uh, restart, please.', 'Go ahead and restart yourself.', 'restart discord', 'Go ahead and restart them.', 'restart it', 'just restart it', 'reboot',
  "What's on today?", 'Anything on tomorrow?', "When's my next meeting?", "What's on this week?", "What's today?", 'What is the weather today', "what's next", "what's the schedule today", 'carry on',
  'What did you learn about me this week?', 'What do you know about me?', 'what did you learn', 'what have you noted'];
console.log(JSON.stringify(t.map(k))); setTimeout(() => process.exit(0), 50);""", env=env)
    want = ["presence:here", "presence:here", "presence:here", "presence:hearing", "presence:here", None, None, None, None,
            "restart", "restart", "restart", None, None, None, None, None,
            "agenda.py today>agenda.html", "agenda.py tomorrow>agenda.html", "agenda.py next>agenda.html", "agenda.py week>agenda.html", "speak", "cached", "paused|next", None, "paused",
            "learned.py >learned.html", None, None, None]
    check("\"are you awake?\", \"can you hear me?\" and a bare \"hey Assistant\" are answered here; \"speak again\" (he is comparing voices) and a question that only starts the same are the mind's",
          o is not None and o[:9] == want[:9], err or str(o and o[:9]))
    check("\"restart\" is Assistant himself: never an app that is named, never \"restart it\" (the thing just talked about), never \"reboot\"",
          o is not None and o[9:17] == want[9:17], err or str(o and o[9:17]))
    check("\"what's on today?\", \"anything on tomorrow?\", \"my next meeting\" go to the calendar he read, with its page; \"what's next\" too unless a presentation is paused; "
          "the date, the weather and \"the schedule\" stay what they were", o is not None and o[17:26] == want[17:26], err or str(o and o[17:26]))
    check("\"what did you learn about me?\" shows it here; without \"about me\" it is a question for the mind", o is not None and o[26:] == want[26:], err or str(o and o[26:]))
    # the actions themselves, run with a stand-in for the app
    modes = {}
    for m in ("ok", "loading", "helper", "job", "fail", "stale", "paused"):
        modes[m], e2 = node(r"""const said = [], sent = [], own = [], ran = [];
const cp = require('child_process'); cp.execFile = (cmd, args, opts, cb) => { ran.push(cmd + ' ' + args[args.length - 1].replace(/\\/g, '/').split('/').pop()); if (process.argv[1] === 'fail') cb(new Error('ENOENT')); };
const L = { ...require('./app/features/voice/phrasing'), runPy: (run, cb) => { ran.push(run.slice(1).join(' ')); cb(process.argv[1] === 'stale' ? new Error('exit 3') : null, 'Today you have Dentist at four.'); }, spokenOutput: (o) => o };
const J = { L, P: require('./app/core/engine/settings/paths'), s: { thinking: false, turnOpen: false }, brain: { logTurn() {} }, log() {}, setThinking() {}, say: (t) => { said.push(t); return true; }, sendRequest: (t) => sent.push(t),
  running: { say: () => (process.argv[1] === 'loading' ? 'My voice is still loading.' : '') }, helpers: { scan() {}, active: () => (process.argv[1] === 'helper' ? [1] : []), list: () => [1, 2] },
  jobsRunning: () => (process.argv[1] === 'job' ? 1 : 0), ownPage: (n) => own.push('+' + n), disownPage: (n) => own.push('-' + n), resumeAgenda: () => process.argv[1] === 'paused' };
require('./app/core/mind/local-actions.js')(J);
const I = require('./app/core/mind/intents.js');
for (const t of ['are you awake', 'restart', "what's on today", "what's next"]) J.runLocal(I.localIntent(t), t);
setTimeout(() => { console.log(JSON.stringify({ said, sent, own, ran })); process.exit(0); }, 60);""", m, env=env)
        err = e2 or err
    ph = json.loads(src("app", "features", "voice", "phrases.json"))["en"]
    ok = modes["ok"] or {}
    check("asked whether he is there, he says so; while a part is still loading, he says that instead",
          bool(ok) and ok["said"][0] in ph["here"] and (modes["loading"] or {}).get("said", [""])[0] == "My voice is still loading.", err or str(ok))
    check("\"restart\" restarts him at once with a word first...", bool(ok) and ok["said"][1] in ph["restart"] and ok["ran"][0] == "powershell.exe restart.ps1" and not ok["sent"], err or str(ok))
    check("...unless a helper or a background job is still working: then the mind decides (a helper that has finished does not count)",
          all((modes[m] or {}).get("sent", [None])[0] == "restart" and "powershell.exe restart.ps1" not in (modes[m] or {}).get("ran", []) for m in ("helper", "job")), err or str(modes["helper"]))
    check("...and a restart that did not start is said, not left as \"Restarting\"", any("didn't start" in s for s in (modes["fail"] or {}).get("said", [])), err or str(modes["fail"]))
    check("the calendar answer is spoken with its page shown at once (a page written outside an answer was otherwise never shown)",
          bool(ok) and "Today you have Dentist at four." in ok["said"] and ok["own"][:1] == ["+agenda.html"] and "today" in " ".join(ok["ran"]) and "next" in " ".join(ok["ran"]), err or str(ok))
    st = modes["stale"] or {}
    check("...and a calendar not read today hands the request to the mind, the page given back", "what's on today" in st.get("sent", []) and "-agenda.html" in st.get("own", []), err or str(st))
    check("\"what's next\" with a presentation paused carries that on, not the calendar", bool(modes["paused"]) and "next" not in " ".join(modes["paused"]["ran"]), err or str(modes["paused"]))

    # ---- their calendar, kept at hand ----
    ag = os.path.join(ROOT, "app", "features", "presence", "agenda.py")
    today = dt.date.today(); tom = today + dt.timedelta(days=1)
    clock = lambda h, m=0: dt.datetime.combine(today, dt.time(h, m))
    aenv = lambda h, m=0: dict(env, NOTSKYNET_AGENDA_NOW=clock(h, m).isoformat())
    a = lambda *args, stdin=None, at=(10, 0): subprocess.run([PY, ag, *args], input=None if stdin is None else stdin.encode("utf-8"), capture_output=True, env=aenv(*at), timeout=60)
    out = lambda r: r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    iso = lambda d, h, m=0: dt.datetime.combine(d, dt.time(h, m)).astimezone().isoformat()
    events = [{"title": "Dentist", "start": iso(today, 10, 50), "end": iso(today, 11, 20), "where": "Rue du Lac 4"},
              {"title": "TODO: Pick up parcel", "start": today.isoformat(), "end": tom.isoformat()},
              {"title": "DONE: Pay rent", "start": today.isoformat()},
              {"summary": "Café ☕ with René", "start": {"dateTime": iso(today, 20, 0)}, "end": {"dateTime": iso(tom, 0, 0)}, "location": "Chez <Zoé>"},
              {"title": "Flight", "start": iso(tom, 7, 5)},
              {"start": {"date": tom.isoformat()}}]
    os.makedirs(os.path.join(home, "brain"), exist_ok=True)
    dfile = os.path.join(home, "brain", "tracking", "deadlines.json")
    with open(dfile, "w") as f:
        json.dump([{"text": "Hand in report", "due": clock(12).timestamp(), "lead": [60, 10], "fired": []},
                   {"text": "Old meeting", "due": clock(13).timestamp(), "lead": [15], "fired": [], "src": "agenda"}, "junk"], f)
    check("a calendar not read today is not answered from: the request goes to the mind (exit 3)", a("today").returncode == 3, "")
    bad = a("set", stdin=json.dumps(events + [{"title": "No date"}]))
    check("an event he cannot place is refused aloud, not dropped (a calendar read in the wrong shape answered \"nothing on today\")",
          bad.returncode == 1 and "nothing kept" in out(bad) and a("today").returncode == 3 and a("set", stdin='{"x": 1}').returncode == 1, out(bad))
    r1 = a("set", "--from", today.isoformat(), "--through", tom.isoformat(), stdin=json.dumps(events))
    check("what he listed is kept, in his own shape or the calendar's (summary, start.dateTime, location); a settled to-do is left out; an event with no title is \"Busy\"",
          r1.returncode == 0 and "kept: 5 events" in out(r1), out(r1))
    r2, r3, r4 = a("today"), a("next"), a("tomorrow")
    check("\"what's on today?\": the timed events with their time as it is said, the to-dos named as such, accents whole",
          r2.returncode == 0 and "Today you have Dentist at ten to eleven and Café ☕ with René at eight in the evening." in out(r2) and "Also today: Pick up parcel." in out(r2) and "Pay rent" not in out(r2), out(r2))
    check("\"what's next?\": the next timed event, how soon, and where", "Next is Dentist, today at ten to eleven, in 50 minutes. It's at Rue du Lac 4." in out(r3), out(r3))
    check("\"anything on tomorrow?\": an evening that runs to midnight is today's, not tomorrow's", "Tomorrow you have Flight at five past seven. Also tomorrow: Busy." in out(r4), out(r4))
    pg = os.path.join(home, "state", "display", "agenda.html")
    a("today")
    page = open(pg, encoding="utf-8").read() if os.path.exists(pg) else ""
    check("...each with its page, a timeline, nothing of an event run as markup", '<ol class="timeline">' in page and "Chez &lt;Zoé&gt;" in page and "Flight" not in page, page[:300])
    dl = json.load(open(dfile))
    check("a timed event of the next day is announced a quarter of an hour before; what he set by voice is untouched, an earlier read's events are replaced",
          sorted(d["text"] for d in dl) == ["Café ☕ with René", "Dentist", "Flight", "Hand in report"] and all(d["lead"] == [15] for d in dl if d.get("src") == "agenda")
          and next(d for d in dl if d["text"] == "Hand in report")["lead"] == [60, 10], str(dl))
    next(d for d in dl if d["text"] == "Dentist")["fired"] = [15]
    json.dump(dl, open(dfile, "w"))
    r5 = a("set", "--from", tom.isoformat(), stdin=json.dumps([{"title": "Flight", "start": iso(tom, 9, 30)}]), at=(10, 30))
    dl = json.load(open(dfile))
    check("setting one day again changes that day only (a re-read of another day used to wipe today), and an event already announced stays announced",
          r5.returncode == 0 and "Today you have Dentist" in out(a("today", at=(10, 2))) and "Flight at half past nine" in out(a("tomorrow", at=(10, 30)))
          and "Busy" not in out(a("tomorrow", at=(10, 30))) and next(d for d in dl if d["text"] == "Dentist")["fired"] == [15]
          and round(next(d for d in dl if d["text"] == "Flight")["due"]) == round(dt.datetime.combine(tom, dt.time(9, 30)).timestamp()), out(r5) + str(dl))
    check("an event that has begun is not announced, nor one that left the calendar",
          (lambda d: "Dentist" not in d)([x["text"] for x in (a("set", stdin=json.dumps(events[3:4]), at=(11, 0)), json.load(open(dfile)))[1]]), "")
    only = dict(env, NOTSKYNET_HOME=os.path.join(home, "only-today"), NOTSKYNET_AGENDA_NOW=clock(12).isoformat())
    b = lambda *args, stdin=None: subprocess.run([PY, ag, *args], input=None if stdin is None else stdin.encode("utf-8"), capture_output=True, env=only, timeout=60)
    b("set", stdin=json.dumps(events[:1]))
    shift = a("set", "--from", tom.isoformat(), stdin=json.dumps([{"title": "Night shift", "start": iso(today, 22), "end": iso(tom, 6)}, {"title": "Flight", "start": iso(tom, 9, 30)}]), at=(11, 30))
    check("an event that began before the days named (a night shift) is left out, not a reason to refuse them; \"as of\" is the read of the day asked about, not of another",
          shift.returncode == 0 and "kept: 1 event" in out(shift) and out(a("tomorrow", at=(11, 32))).startswith("Tomorrow you have Flight")
          and out(a("today", at=(12, 45))).startswith("As of eleven this morning"), out(shift) + out(a("tomorrow", at=(11, 45))) + out(a("today", at=(12, 45))))
    check("a day that was not read is not answered for, and \"next\" does not say nothing is coming when it only knows today",
          a("week").returncode == 3 and "next is Flight, tomorrow at half past nine." in out(a("next", at=(23, 0)))
          and b("today").returncode == 0 and b("tomorrow").returncode == 3 and b("next").returncode == 3, out(a("next", at=(23, 0))) + out(b("next")))
    check("not read just now, and no app there to read it again, the answer says when", out(a("today", at=(11, 20))).startswith("As of eleven this morning, ") and out(a("today", at=(15, 0))).startswith("As of eleven this morning, today you have"), out(a("today", at=(15, 0))))
    ng = src("app", "features", "reminders", "nudger.js")
    check("the deadlines are written whole on both sides, and a heads-up never comes for what has begun",
          "os.replace(tmp, path)" in src("app", "features", "presence", "agenda.py") and "fs.renameSync(f + '.tmp', f)" in ng and "left <= lead && left > 0 &&" in ng, "")

    # ---- what he mentions unasked stays rare ----
    ab = os.path.join(home, "brain", "abilities", "chatty")
    os.makedirs(ab, exist_ok=True)
    open(os.path.join(ab, "chat.py"), "w").write("import time\nprint('Something new', time.time())\n")
    json.dump({"name": "chatty", "description": "t", "tools": ["chat.py"], "default": True,
               "nudges": [{"run": ["chat.py"], "every": 5, "hours": [0, 24], "repeatHours": 1}]}, open(os.path.join(ab, "ability.json"), "w"))
    o, err = node(r"""const { Nudger } = require('./app/features/reminders/nudger.js');
(async () => {
  const said = [], logs = []; let mute = true;
  const mk = () => { const n = new Nudger({ say: (t) => { if (mute) return false; if (!/^Heads up/.test(t)) said.push(t); return true; }, isSpeaking: () => false, isMuted: () => false, isThinking: () => false, log: (m) => logs.push(m), cap: () => 2, checks: () => [], showPage: () => {} }); n.sensible = () => true; return n; };
  let n = mk();
  for (let i = 0; i < 3; i++) { n.ranAt = {}; await n.tick(); }
  const unsaid = n.state.said || 0; mute = false;
  for (let i = 0; i < 4; i++) { n.ranAt = {}; await n.tick(); }
  const first = said.length;
  n = mk(); n.ranAt = {}; await n.tick();                         // a restart: the day's count is kept
  const afterRestart = said.length;
  n.state.day = 'yesterday'; n.ranAt = {}; await n.tick();
  console.log(JSON.stringify({ unsaid, first, afterRestart, nextDay: said.length, held: logs.filter((l) => /wait for tomorrow/.test(l)).length > 0 }));
  process.exit(0);
})();""", env=env)
    check("no more than so many things a day are mentioned unasked (settings: nudgesPerDay); only what was really said counts; a restart does not start the count again, a new day does",
          o == {"unsaid": 0, "first": 2, "afterRestart": 2, "nextDay": 3, "held": True}, err or str(o))
    check("...his own deadlines, reminders and calendar are never counted; the limit is a setting, kept within bounds", "nudgesPerDay: [3, 0, 12]" in src("app", "core", "engine", "settings", "settings.js")
          and ng.index("this.state.said || 0) >= cap") > ng.index("// 2. what enabled abilities ask to mention") and "Math.max(0, Math.min(12, n))" in src("app", "features", "presence", "presence.js"), "")

    # ---- seeing what they see ----
    o, err = node(r"""const K = require('./app/features/screen/look.js');
const yes = ['Check my main screen', 'look at my second screen', 'Take a look at the chart in TradingView on my main screen', "What's on my screen right now?", "What's this error?", 'What am I looking at?',
  'Translate this page', 'what does this say', 'Hey Assistant, check my screen', 'Can you see this?'];
const no = ['that image you showed', 'this article you found', 'send that picture to my mum', 'Yes, that error is gone now', 'is it on my screen?', 'why is nothing on my screen', 'leave it on my screen',
  "don't look at my screen", 'Can you see that I added a reminder?', "look at that, it's snowing", 'what are we looking at for the weather tomorrow', 'read that', 'Tell me more about that one',
  'Show the match on my screen', 'Put a fireplace on YouTube in my screen', 'close that window', 'read that email from Maria and reply', '[Scheduled task] look at my screen', 'check my mail'];
const s = K.parseShot('C:\\Temp\\assistant-screen-1.png (1280x720 of a 1920x1080 screen; click and zoom take this image\'s coordinates)');
const b = K.parseShot('C:\\Temp\\x.png (1280x720 of a 1920x1080 screen; ...). NOTE: the PC is locked, so this is the lock screen (other screens black)');
console.log(JSON.stringify({ yes: yes.map(K.screenAsked), no: no.filter(K.screenAsked), s, note: K.note(s), locked: K.note(b) }));""")
    check("asked to look at their screen the way he asks (\"check my main screen\", \"look at my second screen\"), a picture of that screen is taken as he speaks",
          o is not None and o["yes"] == ["primary", "second", "primary"] + ["active"] * 7, err or str(o and o["yes"]))
    check("...never for talk about what Assistant himself showed, for \"is it on my screen?\", \"leave it there\" or \"don't look\"", o is not None and o["no"] == [], err or str(o and o["no"]))
    check("...the picture is offered, never pushed (it costs tokens once read, and is their private screen), and a locked or black screen is said, not shown",
          o is not None and o["s"] == {"file": "C:/Temp/assistant-screen-1.png", "size": "1280x720", "note": ""} and "Read it if the request is about what they see" in o["note"] and "otherwise leave it" in o["note"]
          and "could not show it" in o["locked"] and "locked" in o["locked"], err or str(o))
    o, err = node(r"""const cp = require('child_process'); const calls = []; let fail = true;
cp.execFile = (cmd, args, opts, cb) => { calls.push(args.slice(1).join(' ')); setTimeout(() => cb(fail ? new Error('timed out') : null, 'C:\\T\\assistant-screen-2.png (1280x720 of a 1920x1080 screen; x)'), 5); };
const hs = {}; const J = { on: (e, f) => { hs[e] = f; }, settings: {}, abilities: { tool: () => 'screen.py' }, P: { PY: 'py' }, log() {} };
require('./app/features/screen/look.js')(J);
(async () => {
  const go = async (text) => { const req = { text, prefix: [], wait: [] }; hs['request:compose'](req); await Promise.all(req.wait); return req.prefix.length; };
  const a = await go('check my second screen'); const b = await go('check my main screen'); fail = false;
  console.log(JSON.stringify({ a, b, calls })); process.exit(0);
})();""")
    check("...of the screen he names, and a picture that did not come in time is not waited for again for a while (1.3 s of silence each time)",
          o == {"a": 0, "b": 0, "calls": ["shot second"]}, err or str(o))
    sc = src("app", "features", "abilities", "pc", "screen.py")
    check("...never Assistant's own stage or windows; pictures of the screen older than an hour are removed (59 had gathered)",
          "'../../../features/screen/look'," in src("app", "core", "engine", "run", "main.js") and '"stage.pyw", "orb.pyw", "popup.pyw", "--app=http://127.0.0.1"' in sc and "def sweep(keep=3600):" in sc and "    sweep()\n    im.save(p)" in sc.replace("\r\n", "\n"), "")

    # ---- the verdict, and options side by side ----
    o, err = node(r"""const src = require('fs').readFileSync('app/features/screen/web/kit.js', 'utf8');
const grab = (re) => { const m = re.exec(src); if (!m) throw new Error('missing ' + re); return m[0]; };
const code = [grab(/const TONE = .*;/), grab(/const \$\$ = .*;/), grab(/const h = .*;/), grab(/function firstNum\(t\) \{[\s\S]*?\n  \}/), grab(/function verdict\(el\) \{[\s\S]*?\n  \}/), grab(/function compare\(el\) \{[\s\S]*?\n  \}/)].join('\n');
class El { constructor(tag) { this.tagName = tag; this.children = []; this._t = ''; this.dataset = {}; this.className = ''; const s = this; this.style = { p: {}, setProperty(k, v) { this.p[k] = v; } };
    this.classList = { add: (c) => { s.className = (s.className + ' ' + c).trim(); }, contains: (c) => s.className.split(/\s+/).includes(c) }; }
  get textContent() { return this.children.length ? this.children.map((c) => c.textContent).join('') : this._t; } set textContent(v) { this.children = []; this._t = String(v); }
  append(...xs) { this.children.push(...xs); } querySelectorAll(sel) { const m = /^:scope > \[data-(\w+)\]$/.exec(sel); return this.children.filter((c) => m[1] in c.dataset); } }
const { verdict, compare, firstNum } = new Function('document', code + '\nreturn { verdict, compare, firstNum };')({ createElement: (t) => new El(t) });
const mk = (pick, opts, rows) => { const el = new El('div'); if (pick != null) el.dataset.pick = pick;
  for (const o of opts) { const c = new El('div'); c.dataset.option = o; el.append(c); }
  for (const [label, best, text] of rows) { const c = new El('div'); c.dataset.row = label; if (best) c.dataset.best = best; c.textContent = text; el.append(c); } compare(el); return el; };
const best = (el) => { const g = el.children[0], n = g.style.p['--n'], out = []; for (let i = 1 + n; i < g.children.length; i += 1 + n) out.push(g.children.slice(i + 1, i + 1 + n).findIndex((c) => c.classList.contains('k-best'))); return out; };
const A = mk(' b ', ['A', 'B', 'C'], [['Price', 'low', "CHF 1,299 | CHF 999 | 1'050 CHF"], ['Tie', 'high', '5 | 5 | 3'], ['Rating', 'high', '4.8 (95) | 4.8 (2,100) | 4.7 (9,000)'], ['Wifi', 'high', 'Wi-Fi 6E | Wi-Fi 5 | Wi-Fi 7'],
  ['Post', 'low', 'Free | CHF 5 | CHF 9'], ['Mine', '3', 'x | y | z'], ['Gone', 'low', '– | 3 | 5'], ['None', '', 'a | b']]);
const g = A.children[0], heads = g.children.slice(1, 4);
const five = mk('E', ['A', 'B', 'C', 'D', 'E'], [['x', 'high', '1|2|3|4|9']]), one = mk('A', ['A'], [['x', 'high', '1']]);
const x = mk(null, ['<script>alert(1)</script>', 'T & "J"'], []);
const v = new El('div'); Object.assign(v.dataset, { answer: 'Hold <b>', why: 'w', catch: 'c', tone: 'good' }); verdict(v); verdict(v);
console.log(JSON.stringify({ best: best(A), pick: heads.map((c) => c.classList.contains('k-pick')), lit: heads.map((c) => c.dataset.title), pad: g.children[g.children.length - 1].textContent,
  five: five.children[0].style.p['--n'], one: one.children.length, text: x.children[0].children[1].children[0].textContent, nums: ['4.6 of 5 (2,100)', '1.299,00 €', '999,00 €', 'USB-C 3.2', '-3.5%', 'None', '$999', '1 299 €', '0.980 kg', '12.5k', '-$120', '-CHF 120', 'Wi-Fi 6E'].map(firstNum),
  verdict: v.children.map((c) => c.className + '=' + c.textContent) }));""")
    check("options side by side: the winner of a row is found on the first number of each value (\"4.8 (95)\" against \"4.8 (2,100)\" is a tie, \"Wi-Fi 7\" beats \"Wi-Fi 5\", "
          "1,299 and 1'050 are thousands, free is nothing), a tie is nobody's, a missing value never wins",
          o is not None and o["best"] == [1, -1, -1, 2, 0, 2, 1, -1] and o["nums"] == [4.6, 1299, 999, 3.2, -3.5, None, 999, 1299, 0.98, 12500, -120, -120, 6], err or str(o))
    check("...his pick is lit whatever the case or spaces, a column lights up when he speaks of what it wins, four options at most, one alone is left as it was, a short row is padded",
          o is not None and o["pick"] == [False, True, False] and o["lit"] == ["A Post", "B Price Gone", "C Wifi Mine"] and o["pad"] == "–" and o["five"] == 4 and o["one"] == 2, err or str(o))
    check("...and nothing in it or in the verdict is ever markup",
          o is not None and o["text"] == "<script>alert(1)</script>" and o["verdict"] == ["k-vlabel=Verdict", "k-answer=Hold <b>", "k-why=w", "k-catch=The catchc"], err or str(o))
    kj, kc, sk = src("app", "features", "screen", "web", "kit.js"), src("app", "features", "screen", "web", "kit.css"), src("app", "features", "screen", "web", "stage-kit.css")
    check("both are built with every page, in both looks, and fit a narrow floater",
          "$$('.verdict').forEach(verdict);" in kj and "$$('.compare').forEach(compare);" in kj and ".verdict .k-answer" in kc and "body.k-stage .verdict .k-answer" in sk
          and "body.k-floater .k-cmp-price" in kc and "body.k-stage .k-cmp-name" in sk and ".k-cmp-price { font: 600 22px/1.2 var(--num); letter-spacing: -.01em; margin-top: auto;" in kc, "")
    ins = src("starter", "brain", "instructions.md")
    check("he is told of both blocks, of the calendar he must hand over (whole days, never a search), of the picture in a request and of the page of what he learned",
          'verdict: <div class="verdict"' in src("docs", "screen-kit.md") and 'compare: <div class="compare"' in src("docs", "screen-kit.md")      # (the page kit, since 14 Dec 2026: he reads it before a first page)
          and "{PRODUCT}/docs/screen-kit.md" in ins and "opens with the kit's verdict block" in ins and "agenda.py set --from YYYY-MM-DD --through YYYY-MM-DD" in ins and "never from a keyword search" in ins
          and "[Screen: ...]" in ins and "app/core/memory/record/learned.py [days]" in ins and "a removal through forget.py" in ins, "")

    # ---- what he learned about them, for them to look over ----
    brain = os.path.join(home, "brain")
    g = lambda *args, **kw: subprocess.run(["git", "-C", brain, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args], capture_output=True, text=True, **kw)
    with open(os.path.join(brain, "profile.md"), "w", encoding="utf-8") as f:
        f.write("# Sam\n\n## Basics\n- Lives in Lyon. (2026-11-01)\n\n## Health & fitness\n- Runs twice a week. (2026-11-01)\n\n## Notes\n- Likes lists. (2026-11-01)\n")
    old = dict(os.environ, GIT_AUTHOR_DATE="2026-01-01T10:00:00", GIT_COMMITTER_DATE="2026-01-01T10:00:00")
    g("init", "-q"); g("add", "profile.md"); g("commit", "-q", "-m", "start", env=old)
    with open(os.path.join(brain, "profile.md"), "w", encoding="utf-8") as f:
        f.write("# Sam\n\n## Basics\n- Lives in Lyon. (2026-11-01)\n- Works nights on Fridays. (2026-11-20)\n\n## Health & fitness\n- Runs three times a week. (2026-11-21)\n"
                "- Allergic to nuts <b>. (2026-11-22)\n\n## Notes\n- Likes lists. (2026-11-01)\n- Hates \"pop-ups\". (2026-11-22)\n")
    os.makedirs(os.path.join(brain, "research"), exist_ok=True); os.makedirs(os.path.join(brain, "journal"), exist_ok=True)
    open(os.path.join(brain, "research", "gravel bikes.md"), "w", encoding="utf-8").write("---\nsources: [r-1]\nupdated: 2026-11-22\n---\n# Gravel bikes\n- Two under 1500.\n")
    open(os.path.join(brain, "journal", "2026-11-22.md"), "w", encoding="utf-8").write("# day\n- talked\n")
    g("add", "-A"); c = g("commit", "-q", "-m", "learned")
    le = os.path.join(ROOT, "app", "core", "memory", "record", "learned.py")
    lr = lambda *args, e=env: subprocess.run([PY, le, *args], capture_output=True, text=True, encoding="utf-8", env=e, timeout=60)
    r = lr()
    lp = os.path.join(home, "state", "display", "learned.html")
    page = open(lp, encoding="utf-8").read() if os.path.exists(lp) else ""
    check("what he wrote down about them lately, read from the brain's own history: the new and changed facts, the notes, never the journal",
          "I noted 4 things about you and worked on 1 note" in r.stdout and "Works nights on Fridays." in page and "Runs three times a week." in page
          and "Lives in Lyon" not in page and "Gravel bikes" in page and "New, 1 line" in page and "talked" not in page, r.stdout + r.stderr + c.stderr)
    o, err = node(r"""const G = require('./app/features/screen/glance'); let got = null;
const J = { L: require('./app/core/engine/run/local'), on() {}, log() {}, say() {}, settings: {} };
const S = { page: () => ({ html: require('fs').readFileSync(process.argv[1], 'utf8') }), open: (p) => { got = got || p.html; return 1; }, close() {}, isOpen: () => true, G, popupsOn: () => true };
const X = require('./app/features/screen/explore.js')(J, S) || J.explore; const ok = J.explore.start('learned.html');
const html = require('fs').readFileSync(process.argv[1], 'utf8');
const opens = [...html.matchAll(/data-open="([^"]+)"/g)].map((m) => m[1]), details = [...html.matchAll(/data-detail="([^"]+)"/g)].map((m) => m[1]);
console.log(JSON.stringify({ ok, opens, details, chips: [...String(got).matchAll(/class="k-topic[^"]*" data-open="[^"]*">([^<]*)</g)].map((m) => m[1]) }));""", lp, env=env)
    check("...as an overview the app explores: a topic per part of the profile, each with its own key (a part called Notes, or two that read alike, still open), its name said as written",
          o is not None and o["ok"] is True and o["opens"] == o["details"] and len(set(o["details"])) == 4 and "Health &amp; fitness" in o["chips"] and "Notes" in o["chips"], err or str(o))
    check("...each line one tap from being put right, nothing of theirs run as markup",
          "That is not right." in page and "Allergic to nuts &lt;b&gt;." in page and "Hates &quot;pop-ups&quot;" in page, page[-400:])
    n1 = lr("--nudge")
    os.remove(lp) if os.path.exists(lp) else None
    stamp = os.path.join(home, "state", "marks", "learned.last")
    check("offered by himself once a week at most: nothing in the first week", n1.stdout.strip() == "" and os.path.exists(stamp), n1.stdout + n1.stderr)
    open(stamp, "w").write(str(time.time() - 12 * 86400))
    n2, n3 = lr("--nudge"), lr("--nudge")
    check("...then one line with its page, covering everything since the last offer, and not again that week",
          "what I learned about you lately" in n2.stdout and "4 things" in n2.stdout and os.path.exists(lp) and n3.stdout.strip() == "", n2.stdout + n2.stderr + n3.stdout)
    check("no git, or no history: nothing to show, never a crash",
          lr(e=dict(env, PATH=os.path.dirname(PY))).returncode == 0 and "nothing new" in lr(e=dict(env, PATH=os.path.dirname(PY))).stdout, lr(e=dict(env, PATH=os.path.dirname(PY))).stderr[-200:])
    check("...only while he can be spoken to, its page shown as he says the line, and it counts as one of the day's remarks",
          "if (n.whenSensible && this.route() !== 'say') continue;" in ng and "whenSensible: true, page: 'learned.html' }" in ng
          and "fs.utimesSync(f, now, now)" in src("app", "features", "presence", "presence.js"), "")
    json.dump(["junk", None, {"text": "No time"}, {"text": "Call", "due": time.time() + 600, "lead": [15], "fired": []}], open(os.path.join(home, "brain", "tracking", "deadlines.json"), "w"))
    o, err = node(r"""const { Nudger } = require('./app/features/reminders/nudger.js'), fs = require('fs'), P = require('./app/core/engine/settings/paths');
(async () => {
  const said = [], own = [];
  const n = new Nudger({ say: (t) => { said.push(t); return true; }, isSpeaking: () => false, isMuted: () => false, isThinking: () => false, log() {}, cap: () => 5, checks: () => [], showPage() {}, ownPage: (p) => own.push(p) });
  n.sensible = () => true;
  await n.tick();
  const first = own.length;                       // (learned.py --nudge has nothing to say in its first week: its page is not claimed)
  console.log(JSON.stringify({ heads: said.filter((s) => /^Heads up\. In \d+ minutes: Call\.$/.test(s)).length, first, left: JSON.parse(fs.readFileSync(P.data('deadlines.json'), 'utf8')).length }));
  process.exit(0);
})();""", env=env)
    check("one bad entry among the deadlines stops nothing (it used to stop every nudge); a page is claimed as his own only when its line is said",
          o == {"heads": 1, "first": 0, "left": 1}, err or str(o))
    b2 = a("set", "--from", today.isoformat(), stdin=json.dumps([{"title": "Far", "start": iso(today + dt.timedelta(days=3), 9)}]))
    b3 = a("set", "--from=" + tom.isoformat(), stdin=json.dumps([{"title": "Flight", "start": iso(tom, 9, 30)}]))
    check("events that are not on the days named are refused aloud (a week listed but one day named answered \"nothing on today\"); --from=DATE is understood; nothing piped in is not \"an empty day\"",
          b2.returncode == 1 and "nothing kept" in out(b2) and b3.returncode == 0 and a("set", stdin="").returncode == 1 and a("set", "--form", today.isoformat(), stdin="[]").returncode == 1, out(b2) + out(b3))
