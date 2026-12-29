"""22 Nov 2026: changing his voice worked only in the app's own list. Said out loud ("switch to Emma"), it changes at
once and the next line is already in the new voice; the mind can do it too (voices.py use NAME -> /voice-pick); the PC
modes keep their own words ("go back to normal", "use your best voice").
25 Dec 2026: the list is in Settings on the brain's screen now, and its press goes through the same setVoice."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = r"""
const I = require('./app/core/mind/intents.js'); const f = I.localIntent || I;
const s = ['switch to emma', "use george's voice", 'change your voice to lily', 'go back to your own voice', 'talk like fable',
  'use your best voice', 'go back to normal', 'switch to claude', 'use game mode', 'what voices do you have'];
console.log(JSON.stringify(s.map((x) => f(x))));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("intents load", False, r.stderr[-300:]); return
    check("a voice by name is a voice change", [x.get("voice") for x in o[:5]] == ["emma", "george's voice", "lily", "your own voice", "fable"], str(o[:5]))
    check("the PC modes and harness keep their words", o[5].get("pcmode") == "max" and o[6].get("pcmode") == "auto"
          and o[7].get("switchTo") == "claude" and o[8].get("pcmode") == "game", str(o[5:9]))
    check("'what voices do you have' lists them", o[9].get("voices") is True)
    sp = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    la = open(os.path.join(ROOT, "app", "core", "mind", "local-actions.js"), encoding="utf-8").read()
    desk = open(os.path.join(ROOT, "app", "core", "engine", "settings", "settingsdesk.js"), encoding="utf-8").read()
    check("one setVoice for Settings, voice and mind; Settings is told when it changed elsewhere", "put: (J, v) => (J.setVoice(v) ? '' : 'That voice is not on this PC.')" in desk
          and "J.setVoice(k);" in la and "J.route('/voice-pick'" in sp and "J.emit('voice:changed'" in sp and re.search(r"for \(const e of \[[^\]]*'voice:changed'[^\]]*\]\) J\.on\(e, changed\)", desk) is not None)
    check("an unknown name goes to the mind, not a wrong voice", "if (!k) { J.sendRequest(text); return; }" in la)
    import glob
    bad = [f for f in glob.glob(os.path.join(ROOT, "app", "**", "*.*"), recursive=True) if "node_modules" not in f
           and f.endswith((".js", ".py", ".html")) and "\x08" in open(f, encoding="utf-8", errors="replace").read()]
    check("no source has a stray backspace (a '\b' written by a script, 22 Nov twice)", not bad, ", ".join(bad))
