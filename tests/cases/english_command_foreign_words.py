"""15 Dec 2026, review: an English command with words of another language in it ("Translate je ne sais pas ce que je
veux", "Text Marie je suis en retard de dix minutes") was taken as a request made in that language "beyond doubt", and
the mind was asked to answer in French or Portuguese. A request that begins with an English command verb is English,
whatever it carries; a request really made in the other language keeps its note."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), root = process.argv[1];
const G = require(path.join(root, 'app/core/engine/settings/languages.js'));
const en = ['Translate je ne sais pas ce que je veux', 'Text Marie je suis en retard de dix minutes', 'Spell je ne sais quoi', 'Message Ana: não te esqueças do pão',
  'Hey Assistant, translate je ne sais pas ce que je veux', 'Assistant, send Marie je suis en retard de dix minutes'];
const other = ['Quel temps fait-il demain à Paris', 'Assistant, je ne sais pas ce que je veux', 'Je suis en retard de dix minutes'];
console.log(JSON.stringify({ en: en.map(G.sure), other: other.map(G.sure) }));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    for said, got in zip(["Translate je ne sais pas ce que je veux", "Text Marie je suis en retard de dix minutes", "Spell je ne sais quoi", "Message Ana: nao te esquecas do pao",
                          "Hey Assistant, translate ...", "Assistant, send Marie ..."], o["en"]):
        check(f"\"{said}\" is an English command: no language is sure", got == "", repr(got))
    check("a request made in French is still French, with or without his name first", o["other"] == ["fr", "fr", "fr"], str(o["other"]))
