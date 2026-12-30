"""1 Dec 2026: "I need him to proactively check stuff and notify me. Literally like my assistant. That doesn't need
me prompting every time." "If he is muted, then he should know he is muted, and that if he needs to contact me it
should be done via WhatsApp." "He is also asking me to take screenshots and needs my authorisation." "It couldn't
dock Spotify."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path');
const { Nudger } = require('./app/features/reminders/nudger.js');
const mk = (o) => new Nudger(Object.assign({ say: () => true, isSpeaking: () => false, isMuted: () => false, isThinking: () => false, log: () => {}, present: () => true, phone: async () => true, phoneOk: () => true }, o));
const hr = new Date().getHours(), day = hr >= 8 && hr < 22;
const out = { day };
out.here = mk({}).route();
out.away = mk({ present: () => false }).route();
out.muted = mk({ isMuted: () => true }).route();       // (at the PC: never the phone, 30 Dec 2026)
out.noPhone = mk({ present: () => false, phoneOk: () => false }).route();
out.busyTalking = mk({ isThinking: () => true }).route();
console.log(JSON.stringify(out));"""


def run(check):
    env = dict(os.environ, NOTSKYNET_HOME=tempfile.mkdtemp(prefix="assistant-assist-"))
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the nudger loads", False, (r.stderr or r.stdout)[-400:]); return
    if o["day"]:
        check("what he notices is said when they are at the PC, and goes to their phone when they are away, never because he is muted",
              o["here"] == "say" and o["away"] == "phone" and o["muted"] == "", str(o))
    check("with no phone to reach, or mid-conversation, it waits instead of being lost or butting in",
          o["noPhone"] == "" and o["busyTalking"] == "", str(o))
    ab = open(os.path.join(ROOT, "app", "core", "engine", "plugs", "abilities.js"), encoding="utf-8").read()
    nt = open(os.path.join(ROOT, "app", "features", "presence", "notify.js"), encoding="utf-8").read()
    check("an ability may offer the way to their phone (\"notify\"), the tool itself decides whether it may send, and notes keep to the day",
          "function notifier()" in ab and "a.manifest.notify" in ab and "hoursOk()" in nt and "phoneNotes === false" in nt, "")
    check("muted, the mind is told so with every request, and how to reach them then", "[You are muted: nothing you say is heard" in nt and "put it on their phone" in nt, "")
    wj = open(os.path.join(ROOT, "app", "features", "presence", "watch.js"), encoding="utf-8").read()
    rp = open(os.path.join(ROOT, "app", "core", "mind", "replies.js"), encoding="utf-8").read()
    check("a watch that came true and what a scheduled task found go to the phone too when they cannot be said",
          "function toPhone()" in wj and "J.notifyPhone(line, { again: true })" in wj and "watch-untold.json" in wj and "J.notifyPhone(keep)" in rp, "")
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent
    check("\"It is okay\", \"that is fine\", \"run it\" are a yes; a question, a no or a condition still is not",
          all(consent.said_yes(t) for t in ("It is okay.", "that is fine", "run it", "Assistant, yes."))
          and not any(consent.said_yes(t) for t in ("is that okay?", "it is not okay", "fine, but not now", "alright what does it do")), "")
    gd = open(os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py"), encoding="utf-8").read()
    check("his own shipped tools are trusted by the code check (a screenshot is not \"deleting files outside his folders\")", 'os.path.join(P.ROOT, "app", "features", "abilities")]' in gd and "trusted=[P.ROOT]" not in gd, "")
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "guard"))
    import guard_code
    shot = f'{sys.executable} {os.path.join(ROOT, "app", "features", "abilities", "pc", "screen.py")} shot active'.replace("\\", "/")
    check("...so looking at their screen asks for no yes", guard_code.risky(shot, own=[ROOT + "/app"], trusted=[ROOT]) is None, str(guard_code.risky(shot, own=[ROOT + "/app"], trusted=[ROOT])))
    dk = open(os.path.join(ROOT, "app", "features", "abilities", "pc", "dock.py"), encoding="utf-8").read()
    st = open(os.path.join(ROOT, "app", "features", "screen", "stage.pyw"), encoding="utf-8").read()
    check("a docked app is looked at, not assumed: one still covered is brought over his screen, or said to be covered",
          "def on_top(e):" in dk and "covered = raise_all(items)" in dk and "something is still covering" in dk and "wintypes.HWND(-1)" in st, "")
    pr = open(os.path.join(ROOT, "app", "features", "presence", "presence.js"), encoding="utf-8").read()
    check("with \"autoBriefing\" he begins by himself on a new day; without it he waits until he is called",
          "return how === 'back' ? J.settings.autoBriefing === true :" in open(os.path.join(ROOT, "app", "features", "presence", "catchup.js"), encoding="utf-8").read() and "arrival-briefing" not in pr, "")
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("he is told to take recurring things on himself with a check that runs by itself, and can list what he keeps an eye on",
          "Be their assistant, not a tool that waits" in ins and os.path.exists(os.path.join(ROOT, "app", "features", "presence", "lookouts.py")), "")
    # what they keep asking for is found from the record, with no model, as evidence for taking it on
    home = tempfile.mkdtemp(prefix="assistant-habits-")
    raw = os.path.join(home, "brain", "raw"); os.makedirs(raw)
    import time as _t
    now = _t.time()
    rows = []
    for d in range(5):
        t = now - d * 86400 - 3600
        rows += [{"t": t, "kind": "turn", "role": "user", "text": "Can you do a quick recap of my emails?"},
                 {"t": t + 60, "kind": "turn", "role": "user", "text": "Can you play a Drake song on Spotify?"},
                 {"t": t + 90, "kind": "turn", "role": "user", "text": "I don't know, I will wait for the thing."},
                 {"t": t + 120, "kind": "turn", "role": "assistant", "text": "Here is the weather for the whole week."}]
    open(os.path.join(raw, "2026-12-01.jsonl"), "w", encoding="utf-8").write("\n".join(json.dumps(r) for r in rows) + "\n")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "evolve", "habits.py"), "--json"], capture_output=True, text=True, encoding="utf-8",
                       env=dict(os.environ, NOTSKYNET_HOME=home))
    try:
        hs = {h["subject"]: h for h in json.loads(r.stdout.strip().splitlines()[-1])["habits"]}
    except Exception:
        check("the habits are read from the record", False, (r.stderr or r.stdout)[-300:]); return
    check("a recap asked for on five days is something to KNOW that nothing covers yet; a song to play is at most a shortcut; chatter and his own words are no subject",
          [(k, v["know_days"], v["covered_by"]) for k, v in hs.items() if v["kind"] == "know"] in ([("email", 5, [])], [("recap", 5, [])])
          and [k for k, v in hs.items() if v["kind"] == "do"] in (["drake"], ["play"], ["song"], ["spotify"])
          and "weather" not in hs and "wait" not in hs and "know" not in hs, str({k: (v["kind"], v["days"]) for k, v in hs.items()}))
    sk = open(os.path.join(ROOT, "starter", "brain", "skills", "self-improve", "SKILL.md"), encoding="utf-8").read()
    dr = open(os.path.join(ROOT, "starter", "brain", "skills", "daily-round", "SKILL.md"), encoding="utf-8").read()
    check("the nightly review turns what is asked again and again into something he does himself, written down with how to stop it",
          "Take it on yourself" in sk and "habits.py" in sk and "duties.md" in sk and "stop checking X" in sk, "")
    check("the daily round runs in a helper, arms the reminders itself, never acts where a yes is needed, and tells nothing twice",
          "not** in the background" in dr and "nudge.py add" in dr and "needs your yes" in dr and "round-last.json" in dr, "")
    ls = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    sp = open(os.path.join(ROOT, "app", "features", "ears", "speaker.py"), encoding="utf-8").read()
    check("his voiceprint learns only from a clip that sounds like the voice he enrolled, of a sentence's length, and never drifts far from it (a video taught it its narrator)",
          "if float(np.dot(e, base)) < LEARN_MIN:" in sp and "LEARN_NEAR" in sp and "RATE * 1.5 <= len(v) <= RATE * 15" in ls and "if speaker.learn(v):" in ls, "")
    check("a long stretch of speech that is not the enrolled voice is not a request, whatever the learnt print says",
          "def long_and_not_him(samples):" in ls and "speaker.score_enrolled(v)" in ls and "long_and_not_him(samples):" in ls, "")
