"""27 Dec 2026: "Okay, can you go on idle again?" cost thirteen seconds and "I haven't got one", and "Uh, go to sleep." was no command
for its "uh". He goes idle however they say it, and a sound before a command is no part of it."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDLE = ["Okay, can you go on idle again?", "Uh, go to sleep.", "Go to sleep", "go idle", "idle mode", "Can you go in idle mode please?", "Assistant, go back to idle", "switch to idle mode",
        "you can go idle now", "Um, okay, can you go to sleep?", "turn on idle mode", "go into standby", "you can go to sleep", "sleep now"]
NOT = ["go to sleep mode on my pc", "put my pc to sleep", "put the computer to sleep", "is he idle", "I want to go to sleep", "what is idle mode", "why did you go idle", "how do I go to sleep earlier",
       "don't go to sleep", "do not go idle", "stay awake", "remind me to go to sleep", "idle", "Uh, yes.", "Uh, yes, go ahead.", "go on"]
SAME = [["Uh, volume up", "volume up"], ["Um, close it", "close it"], ["Uh, low power mode", "low power mode"], ["Ah, okay, can you pause the music?", "pause the music"], ["Hmm, what time is it?", "what time is it?"]]
JS = "const { localIntent } = require(process.argv[1] + '/app/core/mind/intents.js'), a = JSON.parse(process.argv[2]); console.log(JSON.stringify(a.map((t) => localIntent(t)))); process.exit(0);"


CALLED = ["No Nova, go to sleep please.", "Nova, Nova, go to sleep.", "Go to sleep Nova.", "Nova, go on sleep mode", "don't need to load up. No, don't do that. Just go idle, please.", "Okay Nova, just go to sleep", "Thank you Nova. Go to sleep now.",
          "Hey Nova, go to sleep, go to sleep, please.", "Go to sleep. Go to sleep.", "Nova, go idle, go idle"]
UNCALLED = ["No Nova, don't go to sleep.", "Nova, did you go to sleep?", "Play the next song. Then go to sleep.", "Nova, why did you go to sleep?", "No Nova.", "Nova", "I told Nova to go to sleep", "Put my PC to sleep, Nova", "Go to sleep, go to sleep, said the wolf"]
NAMED = "require(process.argv[1] + '/app/core/engine/settings/paths.js').assistant = () => 'Nova'; " + JS


def run(check):
    said = IDLE + NOT + ["go on low mode", "low mode", "switch to low mode please", "Uh, can you go on low power mode?", "go on auto mode", "Can you go back to auto mode?", "switch to automatic mode", "go on full power"] + [x for p in SAME for x in p]
    r = subprocess.run(["node", "-e", JS, ROOT, json.dumps(said)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    try:
        o = dict(zip(said, json.loads(r.stdout.strip().splitlines()[-1])))
    except (ValueError, IndexError):
        return check("the intents ran", False, (r.stderr or r.stdout)[-400:])
    idle = {"pcmode": "idle"}
    check("he goes idle however it is said", [t for t in IDLE if o[t] != idle] == [], str({t: o[t] for t in IDLE if o[t] != idle}))
    check("...and not for a word about it, a no, the PC, or a yes", [t for t in NOT if o[t] == idle] == [], str([t for t in NOT if o[t] == idle]))
    modes = {"low": ["go on low mode", "low mode", "switch to low mode please", "Uh, can you go on low power mode?"], "auto": ["go on auto mode", "Can you go back to auto mode?", "switch to automatic mode"], "max": ["go on full power"]}
    wrong = {t: o[t] for m, l in modes.items() for t in l if o[t] != {"pcmode": m}}
    check("...and into its other modes, said the same ways", not wrong, str(wrong))
    check("a sound before a command changes nothing", [p for p in SAME if o[p[0]] != o[p[1]] or not o[p[1]]] == [], str({p[0]: (o[p[0]], o[p[1]]) for p in SAME if o[p[0]] != o[p[1]] or not o[p[1]]}))
    r = subprocess.run(["node", "-e", NAMED, ROOT, json.dumps(CALLED + UNCALLED)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    try:
        o = dict(zip(CALLED + UNCALLED, json.loads(r.stdout.strip().splitlines()[-1])))
    except (ValueError, IndexError):
        return check("the intents ran, with a name of his own", False, (r.stderr or r.stdout)[-400:])
    check("he goes with his name anywhere in it, and with a no before it", [t for t in CALLED if o[t] != idle] == [], str({t: o[t] for t in CALLED if o[t] != idle}))
    check("...but not for a no to it, a question, or something else asked first", [t for t in UNCALLED if o[t] == idle] == [], str([t for t in UNCALLED if o[t] == idle]))
    # what he looks up by himself, with nobody there, puts nothing on their screen
    code = "import sys, os; sys.path[:0] = [sys.argv[1] + '/app/core/engine/settings', sys.argv[1] + '/app/core/mind']; import agenda; n = []; agenda.load = lambda: []; agenda.page = lambda *a, **k: n.append(1); agenda.main(['list']); print(len(n))"
    seen = [subprocess.run([sys.executable, "-c", code, ROOT], capture_output=True, text=True, timeout=30, env={**{k: v for k, v in os.environ.items() if k != "NOTSKYNET_UNATTENDED"}, **e}).stdout.split()[-1:] for e in ({}, {"NOTSKYNET_UNATTENDED": "1"})]
    check("his list of plans comes on the screen when they ask, never for a round of his own", seen == [["1"], ["0"]], str(seen))
