"""1 Dec 2026: "more improvements into making this a full assistant like Assistant in the films": he tells the PC's own
loudspeakers from the person, asks "did you say ...?" when the words are unsure, has a talk key; notices what happens
on the PC without being told to watch; keeps what is left hanging between them; runs bigger jobs as missions with a
plan and progress; and his screen at rest shows what needs them and what he is doing."""
import contextlib, io, json, math, os, random, subprocess, sys, tempfile, time

from cases.stage_space import on_screen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const T = require('./app/core/mind/threads.js');
const I = require('./app/core/mind/intents.js');
const out = {};
out.promise = T.fromSaid("The tool only lets automatic sends go out when the text was approved. I'll find out when the test goes through, and I'll fix it properly if it can't.");
out.tellme = T.fromSaid('Drop them in the inbox folder. Tell me when the files are in the inbox and I will import them. Shall I open the folder for you now?');
out.small = T.fromSaid('The weather is fine. Anything else?');
out.offer = T.fromSaid("I'll fix it if you want.");
out.notLeft = ["If it isn't actually beside me now, tell me and I'll look into it properly.", "Checking the tracking mail, then I'll follow up on the calendar entry.",
  'Here is my draft: "Hi love, I will tell you when each one is delivered and I\'ll let you know." Should I send that as it is?'].map((s) => T.fromSaid(s).open.length);
out.theirs = [T.fromHeard("No, so I'm going to update my recipe app later tonight and tell you."), T.fromHeard("I'm going to play a game now"), T.fromHeard('Can you dock Spotify?')];
out.intents = ['what is still open', 'what did i forget', "what's still open between us", 'how is the mission going', 'stop the mission', 'what is open in chrome'].map((s) => { const r = I.localIntent(s); return r && r.run ? r.run.slice(0, 2).map((x) => String(x).split(/[\\/]/).pop()).join(' ') : null; });
console.log(JSON.stringify(out));"""


def py(env, *args):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=ROOT, timeout=60)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-films-")
    env = dict(os.environ, NOTSKYNET_HOME=home)
    env.pop("NOTSKYNET_DISPLAY_DIR", None)

    # ---- hearing ----
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "ears"))
    import pcaudio
    random.seed(7)
    out = [max(0.0, 0.05 + 0.04 * math.sin(i / 3.0) + random.uniform(-0.01, 0.01)) for i in range(120)]
    mic_spk = [200 + 6000 * out[max(0, i - 1)] + random.uniform(-20, 20) for i in range(120)]          # the room hears the loudspeakers, a block later
    mic_him = [200 + random.choice((0, 0, 900, 1400)) + random.uniform(-30, 30) for _ in range(120)]    # a person talking, nothing to do with the output
    check("what the microphone hears rising and falling with what the PC plays is the loudspeakers; a person talking over it is not",
          pcaudio.alike(mic_spk, out) >= pcaudio.ALIKE and pcaudio.alike(mic_him, out) < 0.4, f"{pcaudio.alike(mic_spk, out):.2f} / {pcaudio.alike(mic_him, out):.2f}")
    pcaudio._mic.clear(); pcaudio._out.clear()
    for m in mic_spk:
        pcaudio._mic.append(m); pcaudio._out.append(0.0)
    check("with nothing playing, nothing is ever \"the loudspeakers\"", pcaudio.from_speakers(100)[0] is False, str(pcaudio.from_speakers(100)))
    ls = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("a wake word out of the loudspeakers is not answered, a request that is the PC's own sound is not a request, and cutting in is left alone",
          'why="speakers"' in ls and "pcaudio.feed(c)" in ls and 'trigger != "barge"' in ls and "(the PC's own sound)" in ls, "")
    ej = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    check("how sure the words are comes with them, and unsure words make him ask \"did you say ...?\" instead of answering nonsense; never a yes",
          'sure=LAST.get("sure")' in ls and "const UNSURE = -0.68" in ej and 'ask "Did you say ...?"' in ej and "Never take unclear words as a yes" in ej, "")
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "presence"))
    import talkkey as activity
    check("the talk key: ctrl+alt+j by default, any modifier with a key, never a bare key that would be taken from every app",
          activity.parse_key("ctrl+alt+j") == (3, 0x4A) and activity.parse_key("ctrl+shift+space") == (6, 0x20) and activity.parse_key("j") is None
          and activity.parse_key("alt+f9") == (1, 0x78) and activity.parse_key("") is None, str(activity.parse_key("ctrl+alt+j")))

    # ---- noticing ----
    os.environ["NOTSKYNET_HOME"] = home
    import importlib, notskynet_paths
    importlib.reload(notskynet_paths)
    import sentinel
    importlib.reload(sentinel)
    d = tempfile.mkdtemp(prefix="assistant-dl-")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        dl = sentinel.Downloads(d)
        dl.look()
        open(os.path.join(d, "movie.mkv.crdownload"), "w").write("x")
        dl.look()
        dl.coming["movie.mkv.crdownload"] -= 60
        os.rename(os.path.join(d, "movie.mkv.crdownload"), os.path.join(d, "movie.mkv"))
        dl.look()
        open(os.path.join(d, "tiny.txt.part"), "w").write("x"); dl.look()
        os.rename(os.path.join(d, "tiny.txt.part"), os.path.join(d, "tiny.txt")); dl.look()
        open(os.path.join(d, "gone.zip.crdownload"), "w").write("x"); dl.look()
        dl.coming["gone.zip.crdownload"] -= 600
        os.remove(os.path.join(d, "gone.zip.crdownload")); time.sleep(0.05)
        for f in os.listdir(d):
            os.utime(os.path.join(d, f), (time.time() - 60, time.time() - 60))
        dl.look()
        j = sentinel.Jobs(); j.running = {999999: ("ffmpeg", time.time() - 700), 999998: ("7z", time.time() - 20)}; j.look(set())
    said = [json.loads(x) for x in buf.getvalue().splitlines() if x.strip()]
    check("a download that took a while is said when it finishes, with its name; a quick small one and a cancelled one are not",
          [s["say"] for s in said if s["kind"] == "downloads"] == ["Your download finished: movie.mkv."], str(said))
    check("a long job that ended is said with how long it ran; a short one is not", [s["say"] for s in said if s["kind"] == "jobs"] == ["ffmpeg has finished, after 12 minutes."], str(said))
    sj = open(os.path.join(ROOT, "app", "features", "presence", "sentinel.js"), encoding="utf-8").read()
    nj = open(os.path.join(ROOT, "app", "features", "reminders", "nudger.js"), encoding="utf-8").read()
    check("what is noticed reaches them like a watch that came true, nothing twice, and can be turned off; a meeting in minutes is said even over a film",
          "J.announce(o.say, o.kind" in sj and "told.has(o.key)" in sj and "J.settings.notice === false" in sj and "sensible(urgent, left" in nj and "const urgent = lead <= 15 ||" in nj, "")

    # ---- threads, missions ----
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("threads load", False, (r.stderr or r.stdout)[-400:]); return
    check("what he said he would do is kept as open (\"I'll find out ... and I'll fix it properly\"), an offer is not",
          [x["kind"] for x in o["promise"]["open"]] == ["promised"] and o["offer"]["open"] == [], str(o["promise"]) + str(o["offer"]))
    check("...nor what depends on them, what he is doing as he speaks, or a sentence he is only quoting in a draft", o["notLeft"] == [0, 0, 0], str(o["notLeft"]))
    check("\"tell me when the files are in\" is theirs to do; a real question left as the last word is his question; \"anything else?\" is not",
          [x["kind"] for x in o["tellme"]["open"]] == ["theirs"] and o["tellme"]["question"].startswith("Shall I open the folder") and o["small"]["question"] == "", str(o["tellme"]))
    check("\"I'm going to update my recipe app later tonight and tell you\" is kept; \"I'm going to play a game now\" and a request are not",
          o["theirs"][0] and o["theirs"][0]["kind"] == "theirs" and o["theirs"][1] is None and o["theirs"][2] is None, str(o["theirs"]))
    check("\"how is the mission going\", \"stop the mission\" need no model; what is still open or forgotten is his to answer: the list alone said \"nothing\" over four things that waited",
          o["intents"] == [None, None, None, "mission.py show", "mission.py stop", None], str(o["intents"]))
    T = os.path.join(ROOT, "app", "core", "mind", "threads.py")
    py(env, T, "add", "asked", "Shall I open the budget inbox folder?")
    c, out2, _ = py(env, T, "add", "asked", "Shall I open the budget inbox folder for you?")
    py(env, T, "add", "theirs", "tell me when the files are in the inbox")
    c, lst, _ = py(env, T, "list")
    check("the same thing is kept once; the list opens with a line to say", "Not kept" in out2 and lst.startswith("2 things are still open between us") and "1. [asked]" in lst, lst[:200])
    for _ in range(3):
        py(env, T, "raised", "1")
    c, lst2, _ = py(env, T, "list")
    check("brought up three times and never taken up, it is let go; one that is settled is closed", lst2.startswith("1 thing is still open") and py(env, T, "close", "1", "done")[0] == 0
          and py(env, T, "list")[1].startswith("Nothing is open"), lst2[:120])
    M = os.path.join(ROOT, "app", "core", "mind", "mission.py")
    c, out3, _ = py(env, M, "start", "Find three flights to Lisbon under 200 francs", "Check the dates", "Search the airlines", "Show the best three")
    mid = json.loads(py(env, M, "json")[1])[0]["id"]
    py(env, M, "step", mid, "1", "done", "free 12 to 15 March"); py(env, M, "step", mid, "2", "doing")
    c, asked, _ = py(env, M, "ask", mid, "Morning or evening flights?")
    page = open(os.path.join(home, "state", "display", f"mission-{mid}.html"), encoding="utf-8").read()
    check("a mission has a plan and a page that follows it: what is done, what is on, and the question it waits on",
          "started" in out3 and "waiting for you: Morning or evening flights?" in asked and "Needs you:" in page and "free 12 to 15 March" in page and 'data-value="1"' in page, asked)
    py(env, M, "answer", mid, "morning")
    c, fin, _ = py(env, M, "finish", mid, "Three morning flights, the best 129 francs.")
    check("their answer sets it going again, and it ends with its result", "done. Three morning flights" in fin and py(env, M, "list")[1] == "No mission is open.", fin)
    mj = open(os.path.join(ROOT, "app", "core", "mind", "missions.js"), encoding="utf-8").read()
    dj = open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8").read()
    check("a mission waiting for them says its question once, one cut off by a restart is handed back to the mind, and its page updates in place",
          "needs you:" in mj and "left unfinished by a restart" in mj and "[Missions open:" in mj and r"/^mission(?:-|\.html$)/.test(f)" in dj, "")
    hj = open(os.path.join(ROOT, "app", "features", "screen", "home.js"), encoding="utf-8").read()
    s = on_screen("""tell({ t: 'home', h: { needs: [{ tag: 'mission', text: 'Morning or evening?' }], doing: [{ text: 'Three flights', note: 'step 2 of 3' }], ahead: [{ when: '15:00', text: 'Dentist' }], watching: { items: [{ text: 'The parcel', note: 'until Friday' }], checks: 2 } } });
      out.home = $('home').children.map((c) => c.textContent);""")
    check("his screen at rest shows what needs them, what he is working on, what is coming and what he keeps an eye on",
          all(x in hj for x in ("function needsYou()", "function doing()", "function watching()", "function ahead()")) and s.get("home") == ["Needs youMorning or evening? mission", "Working onThree flights step 2 of 3", "Coming up15:00 Dentist", "Keeping an eye onThe parcel until Friday2 checks running by themselves"], str(s))
