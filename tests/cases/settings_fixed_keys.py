"""25 Dec 2026: "the settings tab need an entirely full rework". Settings becomes one window on the brain screen, and
that screen is a page an AI can also drive. So what the window may change is one fixed list (app/core/engine/settings/settingsdesk.js):
each key with its kind and its limits. Anything else is refused and nothing is saved: every safety setting, the brain,
where the words go, a key nobody listed, a number outside its limits, "no limit" on the spend. And what the window is
shown is a trimmed state: hand-only things as words and counts, no key, no path, no address. Made-up content only."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# the watcher of the PC (features/presence/sentinel.js) on a stand-in: it was started off, and the light is switched on while the app runs
SENTINEL = r"""
const ROOT = process.argv[1], cp = require('child_process'), { EventEmitter } = require('events'), started = [], later = [];
cp.spawn = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.kill = () => {}; started.push(p); return p; };
global.setTimeout = (f, ms) => { later.push([f, ms]); return { unref() {} }; };
const saved = [], J = Object.assign(new EventEmitter(), { settings: { notice: false }, s: {}, P: { PY: 'py', PRESENCE: 'r', REMINDERS: 'r', RUNS: 'r', EVOLVE: 'r' }, log() {}, onSave: (f) => saved.push(f) }), save = () => saved.forEach((f) => f()), out = {};
require(ROOT + '/app/features/presence/sentinel.js')(J);
J.settings.notice = true; save(); out.beforeBoot = started.length;            // (the app is still starting: its own start comes)
J.settings.notice = false; J.emit('boot'); later.shift()[0](); out.bootOff = started.length;
save(); out.stillOff = started.length;
J.settings.notice = true; save(); save(); out.switchedOn = started.length; out.running = J.sentinel.running();
started[0].emit('exit', 1); out.waits = later.length; save(); out.notTwice = started.length;     // (it stopped: it is started again in a minute, and a save meanwhile does not start a second)
later.shift()[0](); out.again = started.length;
console.log(JSON.stringify(out)); process.exit(0);
"""


def scrubbed(profile, text):
    """What engine/guard/scrub.py finds in `text`, for a made-up person with this profile."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        os.makedirs(os.path.join(home, "config")); os.makedirs(os.path.join(home, "brain"))
        json.dump(profile, open(os.path.join(home, "config", "profile.json"), "w", encoding="utf-8"))
        open(os.path.join(home, "brain", "profile.md"), "w", encoding="utf-8").write("# Them\n")
        f = os.path.join(home, "line.txt"); open(f, "w", encoding="utf-8").write(text)
        env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "PYTHONUTF8": "1"}
        for k in ("BRAIN_HOME", "NOTSKYNET_STATE", "NOTSKYNET_CONFIG"):
            env.pop(k, None)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "scrub.py"), f], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120, cwd=home)
        try:
            return (json.loads(r.stdout.strip().splitlines()[-1]).get("found") or {}).get(f, [])
        except (ValueError, IndexError):
            return [(r.stdout + r.stderr)[-300:]]


def run(check):
    r = subprocess.run(["node", os.path.join(ROOT, "tests", "cases", "settings_desk.js")], capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the desk loads and answers", False, (r.stderr or r.stdout)[-400:]); return
    yes = lambda w: w == ""
    no = lambda w: isinstance(w, str) and len(w) > 3

    # ---- the list ----
    safety = ["developer", "speaker", "takeBack", "clickMarker", "screenPreflight", "secondLook", "escapeStop"]
    brain_and_words = ["brain", "harness", "local", "localBefore", "claude-code", "opencode", "codex", "voiceEngine", "hearingEngine", "laneModel", "lookModel", "pilotModel"]
    check("every safety setting, the brain and where the words go are named as hand-only", all(k in o["hand"] for k in safety + brain_and_words), str(o["hand"]))
    check("nothing hand-only is also on the list of what the window may write", o["both"] == [], str(o["both"]))
    check("a hand-only key is refused whatever the value, and so is a part of one", all(all(no(w) for w in ws) for ws in o["handRefused"].values()),
          str({k: ws for k, ws in o["handRefused"].items() if not all(no(w) for w in ws)}))
    check("the refusal of a hand-only key says whose hand", all("hand" in ws[0] for ws in o["handRefused"].values()), str(list(o["handRefused"].values())[:1]))
    check("a key nobody listed is refused: unknown, empty, not a word, an object's own names, the old window's keys", all(no(w) for w in o["unknown"]), str(o["unknown"]))

    # ---- the limits ----
    lim = o["limits"]
    check("the numbers are there with their limits", all(k in lim for k in ("silence", "startTimeout", "followTimeout", "openMinutes", "sensitivity", "volume", "speed", "maxChars", "nudgesPerDay",
                                                                         "idleAfter", "dailyBudget", "messageWatch")), str(sorted(lim)))
    check("a tuned number has the limits of the tuning table, not its own", all(v["lim"] == v["tuned"] for v in lim.values() if v["tuned"]), str({k: v for k, v in lim.items() if v["tuned"] and v["lim"] != v["tuned"]}))
    check("a number outside its limits is refused, not pulled inside", all(no(v["under"]) and no(v["over"]) for v in lim.values()), str({k: (v["under"], v["over"]) for k, v in lim.items()}))
    check("a number on a limit is taken", all(yes(v["low"]) and yes(v["high"]) for v in lim.values()), str({k: (v["low"], v["high"]) for k, v in lim.items()}))
    check("what is not a number is refused", all(all(no(w) for w in v["odd"]) for k, v in lim.items()), str({k: v["odd"] for k, v in lim.items()}))
    check("the spend never goes to no limit", all(no(w) for w in o["noLimit"][:3]) and yes(o["noLimit"][3]), str(o["noLimit"]))
    check("looking for messages: off or a number of minutes in its limits", [yes(w) for w in o["watch"]] == [True, True, False, False], str(o["watch"]))
    plain = {k: ws for k, ws in o["flags"].items() if k not in ("lookAtScreen", "pointing")}      # (those two go off only: below)
    check("a light takes true or false and nothing like them", len(plain) > 12 and all([yes(w) for w in ws] == [True, True, False, False, False, False] for ws in plain.values()),
          str({k: ws for k, ws in plain.items() if [yes(w) for w in ws] != [True, True, False, False, False, False]}))
    check("a choice takes its own words only", all(all(yes(w) for w in v["all"]) and all(no(w) for w in v["bad"]) for v in o["choices"].values()), str(o["choices"]))
    check("the PC's notices: some of the six, each once", [yes(w) for w in o["some"]] == [True, True, False, False, False, False], str(o["some"]))
    check("an app is switched on or off by a plain press, both ways, when there is one of that name", [yes(w) for w in o["app"]] == [True, False, False, False, False, False, False, False] and [yes(w) for w in o["barred"]["off"]] == [True, True], str(o["app"]))
    check("an app that cannot work here is not switched on from the window, and the reason is in words: not for their country, or its program is missing",
          o["barred"]["map"] == {"railtime": "Not for your country.", "ferrymap": "It cannot work on this PC."} and o["barred"]["on"] == ["Not for your country.", "It cannot work on this PC."], str(o["barred"]))
    ow = o["oneWay"]
    check("what it may see goes off from the window and never on: on is for their own hand", [yes(w) for w in ow["see"]] == [True, False, True, False] and "hand" in ow["see"][1], str(ow["see"]))
    check("how hard it thinks is taken only where it is read", yes(ow["effort"][0]) and no(ow["effort"][1]), str(ow["effort"]))
    check("the briefing set to \"any hour\" in the file is not changed by a press, either way", yes(ow["anyHour"][0]) and no(ow["anyHour"][1]) and no(ow["anyHour"][2]), str(ow["anyHour"]))
    check("a voice is one of this PC's, never an address", [yes(w) for w in o["voice"]] == [True, False, False], str(o["voice"]))
    check("a connected account can only be switched off: one that is on, by its own name; never one that is off, never the one the browser needs", [yes(w) for w in o["account"]] == [True, False, False, False, False, False]
          and all(no(w) for w in o["account"][1:]), str(o["account"]))
    check("the name it calls them is one word of letters", [yes(w) for w in o["text"]["you"]] == [True, True, False, False, False, False, False, False] and all(no(w) for w in o["text"]["you"][2:]), str(o["text"]["you"]))
    check("the city is a few words of letters, or empty for none: never an address or a path", [yes(w) for w in o["text"]["city"]] == [True, True, True, False, False, False, False], str(o["text"]["city"]))
    check("the accounts as they ride along: left out when chosen so or long unused, and the browser's own is fixed", o["accountList"] == [
          {"name": "claude-in-chrome", "label": "The browser", "on": True, "fixed": True}, {"name": "claude_ai_Daybook", "label": "Daybook", "on": False, "fixed": False, "idle": True},
          {"name": "claude_ai_Ledgerline", "label": "Ledgerline", "on": False, "fixed": False}, {"name": "claude_ai_Postbox", "label": "Postbox", "on": True, "fixed": False}], str(o["accountList"]))

    check("what they switched off themselves is off for the brain; what is only unused is not", o["ownerOff"] == [["claude_ai_Ledgerline", "claude_ai_Unseen"], [], []], str(o["ownerOff"]))

    # ---- what the window is shown ----
    v = o["view"]
    check("the view holds no key, no path and no address", o["leaks"] == [] and "\\\\" not in json.dumps(v) and "sk-" not in json.dumps(v) and "://" not in json.dumps(v), str(o["leaks"]))
    check("what it shows as changeable is on the list, and nothing else of the file is", o["setOutside"] == [] and o["handOutside"] == [] and not any(k in v for k in ("settings", "tuning", "abilities")),
          str((o["setOutside"], o["handOutside"])))
    s = v["set"]
    check("the choices as they are: the three ways to talk, the tuned numbers, the day's lights", s["talk"] == "follow" and s["silence"] == 3 and s["wake"] is True and s["colleague"] is True
          and s["autoBriefing"] is True and s["dictation"] == "light" and s["pcmode"] == "auto" and s["effort"] == "medium" and s["messageWatch"] == 40 and s["dailyBudget"] is None
          and s["voice"] == "lark" and s["speaks"] is True and s["quiet"] == "off" and s["idleAfter"] == 15, str(s))
    check("the notices that are off: the known ones, and downloads when the older key silenced them", sorted(s["noticeOff"]) == ["disk", "downloads"], str(s["noticeOff"]))
    check("the limits come with the numbers", v["lim"]["silence"] == [0.8, 10] and v["lim"]["dailyBudget"][0] > 0, str(v["lim"]))
    h = v["hand"]
    check("hand-only things are words and counts", h["developer"] == {"on": True, "weak": True} and h["takeBack"] == {"on": False, "weak": True} and h["clickMarker"] == {"on": True, "weak": False}
          and h["speaker"] == {"on": True, "weak": False} and h["secondLook"]["weak"] is False and h["screenPreflight"]["on"] is True and h["escapeStop"] == {"on": True, "weak": False}, str(h))
    check("the connected accounts are shown by name, on or off", [(a["label"], a["on"], a["fixed"]) for a in v["accounts"]] == [("Postbox", True, False), ("Daybook", False, False), ("The browser", True, True)], str(v["accounts"]))
    check("the PC's state is four words, and an app that watches for messages is marked", v["pc"] == {"idle": False, "game": True, "short": False, "busy": False} and v["watches"] is True
          and [a["watches"] for a in v["apps"]] == [False, False, False, False, True] and "you" not in s and "city" not in s and "account" not in s, str((v["pc"], v["watches"])))
    k = v["kept"]
    check("what is kept closed: a yes, a count, a count", k == {"ownSetup": True, "startFlags": 2, "leftOut": 4}, str(k))
    apps = {a["name"]: a for a in v["apps"]}
    check("the apps: name, what it does, on or off, why it is off, learnt here and when; never where it is", set(apps) == {"railtime", "weather", "chatline", "ferrymap", "ledger"} and apps["ferrymap"]["why"] == "the program Ferrymap is not on this PC" and apps["railtime"]["on"] is False
          and apps["railtime"]["why"] == "Not for your country" and apps["railtime"]["reminds"] is True and apps["ledger"]["own"] is True and apps["ledger"]["learnt"] == "2026-12-02"
          and all(set(a) == {"name", "about", "on", "own", "why", "reminds", "watches", "learnt"} for a in v["apps"]), str(v["apps"]))
    parts = {p["part"]: p for p in v["parts"]}
    check("where the words go, as here or outside: a service is never named by its address, a key is found or not", parts["hearing"] == {"part": "hearing", "label": "Hearing", "here": True, "key": ""}
          and parts["voice"]["here"] is False and parts["lane"] == {"part": "lane", "label": parts["lane"]["label"], "here": False, "key": "found"}, str(v["parts"]))
    check("what it thinks with is shown as a name, with whether they are signed in to it", v["thinks"] == {"with": "Halden Code", "local": False, "model": "fennel-small", "signed": "yes", "canSign": True, "needs": "a paid plan"}, str(v["thinks"]))
    check("the names, the place, the version", (v["name"], v["you"], v["city"], v["version"], v["brain"]) == ("Mira", "Sam", "Larkhaven", "9.9.9", True), str([v[x] for x in ("name", "you", "city", "version", "brain")]))
    hl = v["health"]
    check("the health check as the window shows it: how many checks are well, and what is wrong in words, with no path, no address and no \"him\"",
          hl == {"well": 2, "wrong": [{"what": "The brain's history", "why": "the folder \u201cwiki\u201d has no .git folder, and nothing is written there without one", "fix": "install git from git-scm.example, then restart it from the tray icon", "self": False},
                                      {"what": "The brain's own program", "why": "it is not running, so nothing new is read", "fix": "", "self": True}]}, str(hl))
    check("the daily times: what comes back every day or on some days, by its time; never what is for one date, and nothing of what it is told to do",
          [r["id"] for r in v["runs"]] == ["at:news", "brain", "check:tide"], str(v["runs"]))
    check("whether how hard it thinks applies, whether a new version is known, the briefing's third state", (v["effort"], v["update"], v["anyHour"]) == (True, "none", False), str((v["effort"], v["update"], v["anyHour"])))
    check("the voices by their names", v["voices"] == [{"id": "lark", "label": "Lark"}, {"id": "wren", "label": "wren"}], str(v["voices"]))

    # ---- a press ----
    check("only the brain screen is answered: another window that asks or presses gets nothing and changes nothing",
          o["notTheStage"]["open"] == 0 and o["notTheStage"]["press"]["told"] is None and o["notTheStage"]["press"]["same"], str(o["notTheStage"]))
    check("opening sends the state to the stage", o["opened"][0] == ["stage", "settings", "t,v"], str(o["opened"]))
    oh = o["health"]
    check("opening runs the health check once, and its answer is shown: well, wrong, nothing that names a place", oh["runs"] == 1 and oh["shown"]["well"] == 2 and len(oh["shown"]["wrong"]) == 2 and oh["leak"] is False, str(oh))
    check("...with the daily times from their schedule (one line per time), whether a new version is ready, and whether how hard it thinks applies",
          [r["id"] for r in oh["runs2"]] == ["at:news", "brain", "check:tide"] and oh["update"] == "ready" and oh["effort"] is True, str(oh))
    bad = o["refused"]
    check("a refused press saves nothing, changes nothing, hands nothing on, and says why", all(x["saved"] == 0 and x["same"] and x["handed"] == [] and x["told"] and x["told"]["ok"] is False
          and no(x["told"]["why"]) and x["told"]["view"] for x in bad.values()), str({k: x for k, x in bad.items() if x["saved"] or not x["same"] or x["handed"]}))
    check("after all those presses the safety settings, the brain and where the words go are as they were", o["safeAfter"] == {"developer": True, "takeBack": False, "brain": {"home": "C:\\Users\\you\\not-skynet-brain\\wiki"},
          "harness": "claude-code", "voiceEngine": "server:https://tts.larkhaven.example/v1#m@v"}, str(o["safeAfter"]))
    ok = o["lands"]
    good = lambda x: x["told"] and x["told"]["ok"] is True and x["told"]["why"] == "" and x["told"]["view"]
    check("a plain light lands and is saved", good(ok["colleague"]) and ok["colleague"]["saved"] == 1 and ok["colleagueNow"] is False, str(ok["colleague"]))
    check("the spend lands inside its limits", good(ok["budget"]) and ok["budgetNow"] == 2.5, str(ok["budget"]))
    check("the briefing by itself, switched off, goes back to being offered", good(ok["briefingOff"]) and ok["briefingGone"] is True, str(ok["briefingOff"]))
    check("how hard it thinks lands, and what it thinks with is untouched", good(ok["effort"]) and ok["effortNow"] == "high" and ok["providerKept"] == "halden", str(ok["effort"]))
    check("an app goes off and another comes on, each by one press", good(ok["appOff"]) and good(ok["appOn"]) and ok["abilities"] == {"railtime": False, "chatline": True, "weather": False}, str(ok["abilities"]))
    check("the notices land, and downloads switched on clears the older key that silenced them", good(ok["notices"]) and ok["noticesNow"] == [["battery"], False], str(ok["noticesNow"]))
    check("looking for messages goes off", good(ok["watchOff"]) and ok["watchNow"] is False, str(ok["watchNow"]))
    check("quiet for half an hour, and off again", good(ok["quiet"]) and ok["quietNow"] == 30 and good(ok["quietOff"]) and ok["quietThen"] is None, str((ok["quietNow"], ok["quietThen"])))
    rt = o["routed"]
    hand = lambda x: [m for m, _ in x["handed"]]
    check("what has a handler today goes to it, as the stage", hand(rt["wake"]) == [{"t": "set", "key": "wake", "value": False}] and hand(rt["silence"]) == [{"t": "tune", "key": "silence", "value": 3.5}]
          and hand(rt["speaks"]) == [{"t": "mute", "on": True}] and hand(rt["dictation"]) == [{"t": "dictationtidy", "value": "model"}] and hand(rt["pcmode"]) == [{"t": "pcmode", "mode": "low"}]
          and hand(rt["stage"]) == [{"t": "set", "key": "stage", "value": False}] and hand(rt["hush"]) == [{"t": "hush"}] and hand(rt["restart"]) == [{"t": "restart"}]
          and all(who == "stage" for x in rt.values() for _, who in x["handed"]), str({k: x["handed"] for k, x in rt.items()}))
    check("a voice goes to the one way a voice is changed; the three ways to talk set the listening after a reply too", good(rt["voice"]) and good(rt["talk"])
          and hand(rt["talk"]) == [{"t": "set", "key": "follow", "value": True}], str((rt["voice"], rt["talk"])))
    check("open conversation refused where it is decided: the reason is passed on, nothing else is touched", o["talkRefused"]["told"]["ok"] is False and o["talkRefused"]["told"]["why"] == "It must know your voice first. Say \u201clearn my voice\u201d." and " I " not in o["talkRefused"]["told"]["why"]
          and o["talkRefused"]["handed"] == [] and o["talkRefused"]["same"], str(o["talkRefused"]))

    pr = o["profile"]
    check("the name it calls them lands in their profile, and the rest of the name and of the file stays", good(pr["you"]) and good(pr["city"]) and pr["now"] == {"name": "Robin Larkin", "assistant": "Mira", "city": "Port Elm", "scrubAlso": ["Sam", "Larkhaven"]}
          and pr["shown"] == ["Robin", "Port Elm"], str((pr["now"], pr["shown"])))
    check("an emptied city is taken out; a name that is no single word is refused and the file is as it was", good(pr["none"]) and pr["then"] == {"name": "Robin Larkin", "assistant": "Mira", "scrubAlso": ["Sam", "Larkhaven", "Port", "Elm"]}
          and pr["bad"]["told"]["ok"] is False and no(pr["bad"]["told"]["why"]) and pr["after"] == pr["then"], str((pr["then"], pr["bad"])))
    br = o["broken"]
    check("a profile that cannot be read as it is, is not written over: the press is refused and says to mend it; only a missing file starts anew",
          all(x["told"]["ok"] is False and "mend" in x["told"]["why"] for x in (br["you"], br["city"])) and br["file"] is True and br["list"] == [False, "[1]"] and br["none"] == [True, {"name": "Alder"}], str(br))
    m = o["may"]
    check("what it may do: each of the three rows goes to \"asks first\" and back by a press, into its own line of trust.json and nowhere else; back, the line is gone",
          good(m["missing"]) and m["made"] == {"rows": {"mail": "ask"}} and m["ways"] == [[True, "ask", "ask", True, False, "act", 0]] * 3, str(m))
    check("...what else that file holds is kept", m["kept"] == m["other"], str(m["kept"]))
    check("...a file that cannot be read as it is, is not written over, the press says so, and all three show as asking, as the guard takes it", all(t["ok"] is False and "mend" in t["why"] for t in m["broken"][:2]) and m["broken"][2:] == ['{ "rows": { "play": ', ["ask"] * 3]
          and m["list"] == [False, "[1]"] and m["odd"] == [True, ["ask", "act", "act"], {"rows": {"calendar": "ask"}, "seen": 7}], str((m["broken"], m["list"], m["odd"])))
    check("...an empty value asks, as the guard takes it", m["blank"] == ["ask", "ask", "act"], str(m["blank"]))
    check("...changed elsewhere, by voice, it is told again, once", m["pushed"] == [1, "ask"], str(m["pushed"]))
    r = scrubbed({"name": "Robin Larkin", "assistant": "Mira", "scrubAlso": ["Sam", "Larkhaven", "Port", "Elm"]}, "Sam lives in Larkhaven.\nA walk to Port Elm.\nRobin said so.\nA plain line.\n")
    check("the privacy scrub still stops the name and the city that were there before the two presses, and the new name", sorted(int(x.split("line ")[1].rstrip(")")) for x in r) == [1, 2, 2, 3] or
          sorted({int(x.split("line ")[1].rstrip(")")) for x in r}) == [1, 2, 3], str(r))
    ac = o["accounts"]
    check("a connected account that is on is switched off by a press, where accounts are kept", good(ac["off"]) and ac["offed"] == ["claude_ai_Postbox"] and ac["off"]["same"]
          and [a["on"] for a in ac["shown"]] == [False, False, True], str(ac["off"]))
    check("no press switches one on: off already, left out, or the browser's own, each is refused and nothing is handed on", all(x["told"]["ok"] is False and no(x["told"]["why"]) and x["same"] and x["saved"] == 0
          for x in (ac["again"], ac["on"], ac["fixed"])) and ac["offedAfter"] == ["claude_ai_Postbox"], str(ac))
    check("what widens is refused as a press: an app that cannot work here, looking at the screen and pointing switched on", all(bad[k]["told"]["ok"] is False for k in ("barred", "seeOn", "pointOn")), "")
    sg = o["signin"]
    check("whether they are signed in is asked once, as the window opens, and shown as a word", o["looked"] == 1 and sg["looks"] == 1 and sg["shown"]["signed"] == "no" and sg["shown"]["canSign"] is True, str((o["looked"], sg["shown"])))
    check("\"Sign in\" is handed to the part that opens that program's own window, and changes no setting", good(sg["press"]) and sg["opened"] == 1 and sg["press"]["same"] and sg["press"]["saved"] == 0 and sg["press"]["handed"] == [], str(sg["press"]))
    check("...where there is no sign-in to open it is refused, and nothing is opened", sg["none"]["told"]["ok"] is False and no(sg["none"]["told"]["why"]) and sg["openedNone"] == 0 and sg["shownNone"]["signed"] == "" and sg["shownNone"]["canSign"] is False, str(sg["none"]))
    te = o["teach"]
    check("\"Teach it an app\" starts one sentence in the conversation, as a tap and not as their spoken word", good(te["press"]) and len(te["said"]) == 1 and "app" in te["said"][0] and te["tap"] is True
          and te["press"]["same"], str(te))
    check("each light of what it does by itself, what this PC tells and what it may see lands as off and is saved once", all(x == [True, 1, False, False] for x in o["lights"].values()) and len(o["lights"]) == 8, str(o["lights"]))
    nb = o["numbers"]
    check("the numbers land: idle after, the minutes between looks; what it may bring up goes the tuned way; the briefing by itself is switched on", good(nb["idle"]) and nb["idleNow"] == 20
          and [m for m, _ in nb["nudges"]["handed"]] == [{"t": "tune", "key": "nudgesPerDay", "value": 2}] and good(nb["watch"]) and nb["watchNow"] == 30 and good(nb["briefing"]) and nb["briefingNow"] is True, str(nb))
    check("the PC's state is pushed once when it changes, in words with no program's name, and not when it is the same", o["pcPushed"] == {"n": 1, "pc": {"idle": False, "game": True, "short": False, "busy": True}, "leak": False}
          and o["pcSame"] == 0, str((o["pcPushed"], o["pcSame"])))

    a = o["acts"]
    check("\"Check again\" runs the health check once more; \"Start it\" hands the brain's own program to the doctor's cure", good(a["check"]) and a["runs"] == 2 and good(a["start"]) and a["healed"] == [["brain-run"]]
          and a["check"]["same"] and a["start"]["same"], str(a))
    eo = o["effortOther"]
    check("with a program that does not read how hard it thinks, the choice is not offered and a press changes nothing", eo["press"]["told"]["ok"] is False and no(eo["press"]["told"]["why"]) and eo["shown"] is False and eo["now"] == "high", str(eo))
    ah = o["anyHour"]
    check("the briefing at any hour (false in the file) is shown as that and is not changed by a press", ah["press"]["told"]["ok"] is False and ah["shown"] == [True, False] and ah["now"] is False, str(ah))
    r = subprocess.run(["node", "-e", SENTINEL, ROOT.replace("\\", "/")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        sn = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        sn = {"error": (r.stderr or r.stdout)[-300:]}
    check("\"A word when something happens on this PC\", switched on while the app runs, starts the watcher then and not at the next start: once, and never beside one that is waiting to start",
          sn == {"beforeBoot": 0, "bootOff": 0, "stillOff": 0, "switchedOn": 1, "running": True, "waits": 1, "notTwice": 1, "again": 2}, str(sn))
    check("quiet that could not be set is said, not shown as done", o["quietNotTaken"]["told"]["ok"] is False and "Quiet" in o["quietNotTaken"]["told"]["why"], str(o["quietNotTaken"]))

    # ---- told again ----
    check("a change made elsewhere is pushed to the stage, once for two saves", o["pushed"] == {"n": 1, "popups": False, "role": "stage"}, str(o["pushed"]))
    check("a save that changes nothing shown is not pushed", o["notShownNotPushed"] == 0, str(o["notShownNotPushed"]))
    check("the log holds no key, path or address, nor the name and the city that were typed", o["logLeaks"] == [], str(o["logLeaks"]))
    src = open(os.path.join(ROOT, "app", "core", "engine", "settings", "settingsdesk.js"), encoding="utf-8").read()
    check("the desk never touches the brain's own settings, the keys file or a password", not any(w in src for w in ("brainSettings", "BRAIN_SETTINGS", "keys.json", "password", "setKey")), "")
