"""22 Nov 2026: Chatterbox Turbo makes real sounds from its own tags ([chuckle], [sigh], ...): a sigh, not the word.
Only the English natural voice gets them; Kokoro, the other-language model, the Windows voice, the ear and the screen
get the line without them, or they would read "bracket sigh" out."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = r"""const t = require('./app/core/engine/settings/text');
console.log(JSON.stringify([t.noTags('Honestly? [chuckle] That is it. [Sigh] ok [1]'), t.hasTags('a [laugh]'), t.hasTags('see [1]')]));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("text.js loads", False, r.stderr[-200:]); return
    check("his sounds are taken out, other brackets stay", o[0] == "Honestly? That is it. ok [1]", o[0])
    check("a sound is told from a footnote", o[1] is True and o[2] is False)
    d = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    m = re.search(r"TAGS_RX = re\.compile\((.*?)\)\n", d)
    ns = {"re": re}
    exec("TAGS_RX = re.compile(" + m.group(1) + ")\n" + re.search(r"def no_tags\(text\):.*?\n\n", d, re.S).group(0), ns)
    check("the daemon takes them out too", ns["no_tags"]("[sigh] Well, ok. [Laugh] Fine [2]") == "Well, ok. Fine [2]")
    check("only English Chatterbox gets them", 'said = tagged if lang == "en" else text' in d and "CB.make(said, lang)" in d)
    js_tags = re.search(r"const TAGS = \[(.*?)\]", open(os.path.join(ROOT, "app", "core", "engine", "settings", "text.js"), encoding="utf-8").read()).group(1)
    check("the same sounds in both places", sorted(re.findall(r"'([^']+)'", js_tags)) == sorted(m.group(1).split("(?:")[1].split(")")[0].split("|")))
    sp = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("speech sends them only to the natural voice", "text: settings.voiceEngine === 'chatterbox' ? tagged : text" in sp)
