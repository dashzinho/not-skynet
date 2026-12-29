"""27 Dec 2026: Windows made a headset its microphone, and he followed it; they want to have both, the webcam's and the
headset's, and to say which. It is chosen in Settings or by voice, kept, and falls back to the one Windows uses while the
chosen one is not plugged in."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const fs = require('fs'), path = require('path'), root = process.argv[1], src = fs.readFileSync(root + '/app/features/ears/ear.js', 'utf8');
const cut = src.slice(src.indexOf('  const KINDS = {'), src.indexOf('  J.setTalk = (how)')), short = /  const shortDevice = .*/.exec(src)[0];
const E = { mics: ['Headset mic (Acme 7', 'Microphone (Acme Webcam'] }, settings = {}, told = [], tellEar = (c) => told.push(c); let saves = 0; const J = { save: () => saves++, log: () => {} };
eval(short + cut + ';0');
const out = { choices: J.micChoices(), cam: J.setMic('webcam'), now: settings.mic, head: J.setMic('headset'), now2: settings.mic, plain: J.setMic(''), now3: settings.mic, none: J.setMic('Not there'), now4: settings.mic, told, saves };
E.mics = ['Line in']; out.gone = J.setMic('webcam');
const { localIntent } = require(root + '/app/core/mind/intents.js'); const say = (t) => { const r = localIntent(t); return r && 'mic' in r ? r.mic : null; };
out.said = ['use the webcam mic', 'Can you switch to my headset microphone, please?', 'use the default microphone', 'use the webcam', 'my headset microphone is broken', 'is the webcam microphone on'].map(say);
console.log(JSON.stringify(out)); process.exit(0);"""


def run(check):
    import listener as L
    P = L.P
    keep = P.settings, L.sd, L.emit, dict(L.mic)
    said, opened = [], []

    class Stream:
        def __init__(self, **k): opened.append(k.get("device"))
        def start(self): pass
        def close(self): pass

    class Sd:
        InputStream = Stream
        there = [{"name": n, "hostapi": h, "max_input_channels": c} for n, h, c in
                 (("Microsoft Sound Mapper - Input", 0, 2), ("Headset", 0, 1), ("Webcam", 0, 2), ("Speakers", 0, 0), ("Webcam", 2, 2))]
        @classmethod
        def query_devices(cls, kind=None): return cls.there[1] if kind else cls.there
        @staticmethod
        def _terminate(): pass
        @staticmethod
        def _initialize(): pass
    want = {"mic": ""}
    P.settings, L.sd, L.emit = lambda: want, Sd, lambda e, **d: said.append((e, d))
    try:
        L.open_mic(); want["mic"] = "Webcam"; L.open_mic(); want["mic"] = "Unplugged"; L.open_mic()
    finally:
        P.settings, L.sd, L.emit = keep[:3]
        L.mic.clear(); L.mic.update(keep[3])
    check("nothing chosen: the one Windows uses; chosen: that one; chosen and not there: the one Windows uses again", opened == [None, 2, None], str(opened))
    check("...and he says which he hears through and which there are", [d.get("name") for _, d in said] == ["Headset", "Webcam", "Headset"] and all(d.get("all") == ["Headset", "Webcam"] for _, d in said), str(said))
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=30)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return check("the app's side ran", False, (r.stderr or r.stdout)[-400:])
    check("picked by what they call it, kept, and the listener is told", o["now"] == "Microphone (Acme Webcam" and o["now2"] == "Headset mic (Acme 7" and o["now3"] == "" and o["told"] == ["mic"] * 3 and o["saves"] == 3, str(o))
    check("one that is not there is said, and nothing is changed", not o["none"]["ok"] and o["now4"] == "" and not o["gone"]["ok"] and "webcam microphone" in o["gone"]["say"], str(o))
    check("said out loud: the webcam's, the headset's, the default one; the webcam itself, or a word about a microphone, is something else", o["said"] == ["webcam", "headset", "", None, None, None], str(o["said"]))
