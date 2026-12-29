"""26 Dec 2026: "send that to the back", "bring Spotify forward", "show me all the docked apps": done at once, for a docked
app or a window of the screen itself, and never heard in an ordinary sentence. And what the screen is told of the back.
The apps, and what is docked, are made up; nothing is started."""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FAR = {"name": "Spotify", "away": True, "back": 100}
NONE, BOTH, ONE_FAR, ALL_FAR = [], ["Spotify", "Chrome"], [FAR, "Chrome"], [FAR, {"name": "Chrome", "away": True, "back": 200}]
SAID = [
    (ONE_FAR, {"Bring it to the front": "front", "Bring that forward": "front", "Bring Spotify forward": "front spotify", "Bring Spotify back to the front": "front spotify", "Pull Spotify to the front please": "front spotify", "Swap them": "front spotify --back chrome", "Switch them around": "front spotify --back chrome",
               "Bring Spotify forward and send Chrome to the back": "front spotify --back chrome", "Show me all the docked apps": "front all", "Bring everything to the front": "front all + screen front all", "Bring all my apps to the front": "front all", "Bring them all to the front": "front all + screen front all",
               "Send this window to the back": "back", "Send the page to the back": "screen back", "Bring it to the front ": "screen front", "Undock everything": "off"}),
    (ALL_FAR, {"Bring it to the front": "front", "Send it to the back": "screen back", "Swap them": "mind", "Bring Chrome to the front": "front chrome"}),
    (BOTH, {"Send that to the back": "back", "Put it in the background, please": "back", "Can you push this to the back?": "back", "Push Spotify to the back": "back spotify", "Send Chrome and Spotify to the back": "back chrome spotify", "Put the Spotify window in the background": "back spotify",
            "Put this in the background and dock Discord": "put discord --back", "Send Spotify to the back and dock Discord": "put discord --back spotify", "Dock Discord and put Spotify in the background": "put discord --back spotify", "Bring Spotify to the front": "put spotify",
            "Send everything to the back": "back all + screen back all", "Push all the apps to the back": "back all", "Send the budget page to the back": "screen back budget", "Put that chart in the background": "screen back", "Show me all the docked apps": "list", "Swap them": "mind"}),
    (NONE, {"Send that to the back": "screen back", "Bring it to the front": "screen front", "Send the chart to the back": "screen back chart", "Bring the budget page to the front": "screen front budget", "Bring everything to the front": "screen front all", "Put this in the background and dock Chrome": "put chrome + screen back"}),
]
ORDINARY = ["I'm back", "I am back now", "Play it in the background", "Play some music in the background", "Go back", "Go back to the start", "Back to the briefing", "Bring me the news", "Put the music in the background", "Put some music on in the background", "Do it in the background", "Run it in the background",
    "Work on that in the background", "Bring it back", "Bring that back", "Send it back", "Push it back an hour", "Push the meeting back", "Push the meeting back to Friday", "Move the meeting forward", "Move the briefing forward", "Move everything forward a week", "Bring the briefing forward to eight", "Bring the car to the front",
    "Send the letter to the back office", "Put that to the back of my mind", "Put it at the back of the queue", "Move me to the front of the queue", "Put the milk at the back of the fridge", "Put the milk at the back", "Send an email to the front desk", "Bring my mum to the front", "What is in the background?", "Change the background",
    "Put a mountain in the background of the picture", "Make the background darker", "Who was in the front?", "The back of the house is wet", "My back hurts", "Swap the first and the last word", "Swap seats with Sam", "Switch the lights around", "Show me all the apps that use the microphone", "Show me all the emails",
    "Move forward", "Fast forward", "I look forward to it", "Forward it to Sam", "Send that forward to Sam", "Get back to me", "Get to the front page of the paper", "Is it in the background?", "Don't send that to the back", "Why did you send it to the back?", "Put your back into it", "Take a step back", "Put the kettle on and come back",
    "Read it from the back to the front", "Bring everyone to the front", "Send them back to the shop"]
JS = r"""
const P = require('./app/core/engine/settings/paths.js'), fs = require('fs'), sent = [], ran = [], heard = {}, routes = {}, timers = []; let composed;
require('child_process').execFile = (exe, args) => { ran.push(args.slice(1).join(' ')); };
global.setInterval = (f) => { timers.push(f); return { unref() {} }; };
const J = { P, settings: {}, hasRole: () => true, log() {}, abilities: { tool: (f) => f }, onConnect() {}, on: (t, f) => { if (t === 'request:compose') composed = f; }, onMessage: (t, f) => { heard[t] = f; }, route: (p, f) => { routes[p] = f; },
  sendTo: (r, m) => { sent.push(m); if (m.n) heard.screendone({ n: m.n, ok: true }, { role: 'stage' }); } };
require('./app/features/screen/skynet.js')(J);
let n = 0; const put = (d) => { P.writeJson(P.data('docked.json'), d); fs.utimesSync(P.data('docked.json'), new Date(), new Date(Date.now() + ++n * 5000)); timers[0](); };
const far = { hwnd: 7, name: 'Song', away: true, back: 5, from: [.1, .2, .5, .9] }, near = { hwnd: 8, name: 'Page' }, stage = { role: 'stage' };
fs.mkdirSync(P.data('depth'), { recursive: true }); fs.writeFileSync(P.data('depth/7.jpg'), 'abc');
put([{ ...far, going: true }, near]); put([far, near]); put([far, { ...near, title: 'Other' }]); put([far, { ...near, away: true, back: 6, from: [0, 0, 1, 1] }]); const told = sent.splice(0);
const req = { text: 'hello', prefix: [] }; composed(req); ran.length = 0;
heard.front({ id: '7' }, stage); heard.front({ id: '9' }, stage); heard.front({ id: '7' }, { role: 'hud' }); const front = ran.splice(0);
const res = { writeHead() { return this; }, end() { return this; } };
for (const q of ['do=depth&back=1&name=budget', 'do=depth&back=0', 'do=depth&back=0&all=1']) routes['/skynet']({}, res, new URL('http://x/skynet?' + q));
console.log(JSON.stringify({ told, note: req.prefix.join(''), front, asked: sent.filter((m) => m.do === 'depth').map(({ n, t, ...m }) => m) })); process.exit(0);
"""


def node(js, given=""):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        r = subprocess.run(["node", "-e", js], cwd=ROOT, input=given, capture_output=True, text=True, encoding="utf-8", timeout=90, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"crashed": (r.stdout + r.stderr)[-600:]}


def run(check):
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    from docking_words import JS as HEAR
    sets = [(d, list(w)) for d, w in SAID] + [(d, ORDINARY) for d in (NONE, BOTH, ONE_FAR)]
    o = node(HEAR, json.dumps({"sets": sets, "look": [], "more": []}))
    if "heard" not in o:
        check("the sentences are heard", False, str(o)); return
    heard = iter(o["heard"])
    for d, w in SAID:
        for said, want in w.items():
            got = next(heard); check(f"docked {d}: {said}", got == want, f"{got!r}, not {want!r}")
    for d in (NONE, BOTH, ONE_FAR):
        for said in ORDINARY:
            got = next(heard); check(f"docked {d}, an ordinary sentence: {said}", got.split(" ")[0] not in ("back", "front", "screen", "put", "off", "list"), got)
    o = node(JS); told = o.get("told") or []
    check("the screen is told what is at the back, with its picture, once for one change", len(told) == 2 and told[0]["names"] == ["Page"] and told[0]["back"] == [{"id": "7", "name": "Song", "from": [.1, .2, .5, .9], "pic": "data:image/jpeg;base64,YWJj"}], str(o))
    check("...and one without a picture says so", told[-1:] and told[-1]["names"] == [] and [x["pic"] for x in told[-1]["back"]][1:] == [""], str(told))
    check("the note says at the back, not minimised", "at the back" in o.get("note", "") and "minimised" not in o["note"], o.get("note"))
    check("a picture that is clicked brings that window, only a docked one, only from the screen", o.get("front") == ["front #7"], str(o.get("front")))
    check("the tool's way to it", o.get("asked") == [{"do": "depth", "back": True, "name": "budget"}, {"do": "depth", "back": False}, {"do": "depth", "back": False, "all": True}], str(o.get("asked")))
