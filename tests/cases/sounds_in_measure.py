"""17 Dec 2026: his sounds, as he asked for them. First "one reply in three" with a cap in the app; then, the same day,
his word: at least one in every reply. So the instructions say every reply carries one, the one that fits its mood,
and the app holds only the ceiling: two a reply, whatever is written.

Later that day, from the record of 36 replies: every longer reply opened with one sound and then ran four flat
sentences, the one-line replies had none, and four of the twelve sounds were "[thinking]", which his voice does not
have. His word: "not enough". So: a one-line reply too, a longer one about every second sentence, four at most, and
a sound that does not exist is taken out before it is read aloud as a word."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const t = require('./app/core/engine/settings/text');
const r = t.soundRhythm(), out = [];
const reply = (...parts) => { const o = parts.map((p) => r.pass(p)); r.next(); return o; };
out.push(reply('[chuckle] That is the third time. [sigh] Anyway.', '[laugh] Fine.', '[groan] No.', '[gasp] Oh.'));   // four a reply, across its sentences too
out.push(reply('[chuckle] Again?'));                                                        // every reply may have one
out.push(reply('[sigh] Right.'));
out.push(reply('[surprised] Wait, what?'));
out.push(reply('Plain [1] too.'));
out.push(reply('[thinking] Let me see. [pondering deeply] Hm. See [the note] and [Monday].'));   // a sound he made up
out.push([t.noTags('[thinking] Let me see. [chuckle] Fine [draft].')]);
console.log(JSON.stringify(out));"""


def run(check):
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the measure of his sounds can be asked", False, r.stderr[-300:]); return
    check("four sounds a reply at most, the first four, in whichever sentence", o[0] == ["[chuckle] That is the third time. [sigh] Anyway.", "[laugh] Fine.", "[groan] No.", "Oh."], str(o[0]))
    check("every reply may have one, the same as before too", o[1:4] == [["[chuckle] Again?"], ["[sigh] Right."], ["[surprised] Wait, what?"]], str(o[1:4]))
    check("what is not a sound is left alone", o[4] == ["Plain [1] too."], str(o[4]))
    check("a sound his voice does not have is not read out as a word; other brackets stay", o[5] == ["Let me see. Hm. See [the note] and [Monday]."], str(o[5]))
    check("the screen and the other voices do not get it either", o[6] == ["Let me see. Fine [draft]."], str(o[6]))
    sp = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("what he says goes through it, reply by reply", "sounds.pass(" in sp and "sounds.next()" in sp and "'turn:end'" in sp, "")
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    line = next((l for l in ins.split("\n") if l.startswith("- Your natural voice makes real sounds")), "")
    check("he is told: one in every reply, a one-line reply too, a longer one every second sentence, four at most, and when none",
          "Every reply carries at least one" in line and "a one-line reply too" in line and "every second sentence" in line and "fits its mood" in line
          and "four at most" in line and "no others" in line and "except in a sad or serious moment" in line, line[-330:])
