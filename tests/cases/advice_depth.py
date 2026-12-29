"""Advice about a basket, over several answers: his answers reused Assistant's words ("want me to remove the Tripod?"
"Yes, remove the tripod.") and the echo filter threw them away, so he had to repeat himself; and the advice came from
the first source seen (often the seller's page), was redone from scratch every time he challenged it, and repeated
questions he had skipped. Now a clear voiceprint match is never stripped as echo, and the instructions ask for checked,
multi-source facts kept in a fact sheet, a verified basket, and no repeated questions."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const L = require('./app/core/engine/run/local'); const said = ['Is that fine for you? And want me to remove the Tripod?', 'Do you want me to drop the filter 3 as well?'];
console.log(JSON.stringify({
  him: L.stripEcho('Yes, remove the tripod. And is there a folding version?', said, 'followup', 0.75),
  him2: L.stripEcho('Why do you want to drop the Filter 3?', said, 'followup', 0.78),
  echo: L.stripEcho('Do you want me to drop the filter 3 as well?', said, 'barge', 0.47),
  unknown: L.stripEcho('Do you want me to drop the filter 3 as well?', said, 'followup'),
}));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("his answer in Assistant's words is kept when the voice is clearly his", o["him"].startswith("Yes, remove the tripod."), o["him"])
    check("his question in Assistant's words is kept", o["him2"] == "Why do you want to drop the Filter 3?", o["him2"])
    check("Assistant's own voice coming back is still dropped", o["echo"] == "", o["echo"])
    check("without a voice score it works as before", o["unknown"] == "", o["unknown"])
    srv = __import__("source").app_source()
    check("the server passes the voiceprint score to the echo filter", "opts.trigger, opts.voice, opts.lead, opts.after)" in srv and "E.voice = { score" in srv, "")
    check("a new session is told about its recent notes (fact sheets among them)", "Your notes (" in srv, "")
    vp = os.path.join(ROOT, "starter", "brain", "instructions.md")
    if os.path.exists(vp):
        t = open(vp, encoding="utf-8").read()
        check("advice is checked across sources, not the first thing seen", "Never rely on the first thing you see" in t and "Speed beats completeness. Use the single fastest source first." not in t, "")
        check("research is kept in a fact sheet for follow-ups", "Research once, thoroughly, and keep it" in t, "")
        check("skipped questions are not asked again", "never ask it again" in t, "")
        check("a changed basket is checked before answering", "look at the final state again" in t, "")
