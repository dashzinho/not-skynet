"""22 Nov 2026: "In which mode are you running?" got an answer about Claude models. It is his PC mode: answered
here, at once, with the voice he is on."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = r"""
const I = require('./app/core/mind/intents.js'); const f = I.localIntent || I;
const qs = ['which mode are you running assistant', 'in which mode are you running', 'what mode are you in', "what's your mode"];
const h = {}, settings = {}, J = { settings, P: { data: () => require('os').tmpdir() + '/assistant-test-mode.json' }, save() {}, log() {},
  on: (e, fn) => { h[e] = fn; }, voiceName: () => 'Emma', chosenVoice: () => 'chatterbox:kokoro-emma' };
require('./app/core/engine/run/pcmode.js')(J);
const a = J.pcmode.describe();
h['pc:engine']({ name: 'kokoro', why: 'a game needs the graphics card' }); h['pc:resources']({ game: 'game.exe' }); settings.resourceMode = 'low'; const word = J.pcmode.set('game'), after = settings.resourceMode || 'auto'; settings.resourceMode = 'low';
const b = J.pcmode.describe();
console.log(JSON.stringify({ q: qs.map((q) => f(q)), other: [f('game mode'), f('what mode is this song')], a, b, word, after }));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("loads", False, r.stderr[-300:]); return
    check("asking his mode is the mode question", all((x or {}).get("pcmode") == "which" for x in o["q"]), str(o["q"]))
    check("setting a mode still sets it; other 'mode' questions go to the mind", o["other"][0] == {"pcmode": "game"} and o["other"][1] is None)
    check("normal: automatic, natural voice, as Emma", "automatic mode" in o["a"] and "as Emma" in o["a"], o["a"])
    check("\"game mode\" (gone 27 Dec 2026) gives automatic, and says it does that by itself", o["after"] == "auto" and "on my own" in o["word"], str((o["after"], o["word"])))
    check("in a game: says the mode, the backup voice and why", "low power mode" in o["b"] and "backup voice" in o["b"] and "game" in o["b"], o["b"])
