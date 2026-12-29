"""22 Nov 2026: Assistant hears and speaks French, Portuguese, Spanish and Italian, but his stock lines ("On it.",
"One moment.") were English only, so a French request got an English "On it." before a French answer. Now the
lines come from app/features/voice/phrases.json per language, chosen by the language of the request; the voice reads each stock
line's language there (a three-word line is too short to tell); only the person's languages are warmed; and the word
lists that tell languages apart are one file shared by the Python and app sides."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const L = require('./app/features/voice/phrasing'), G = require('./app/core/engine/settings/languages'), P = require('./app/features/voice/phrases.json');
const pick = (t, c) => L.ack(c, t);
const out = {
  fr: pick("Est-ce que tu peux ouvrir mes mails et le calendrier", 'working'),
  pt: pick("Podes ver os meus emails e o calendário?", 'working'),
  en: pick("open my mail", 'working'),
  enOnly: pick("Est-ce que tu peux le mettre plus fort", 'volume'),
  warm: [L.stockPhrases().length, L.stockPhrases(['pt', 'fr']).length],
  guess: ["Est-ce que tu peux ouvrir Spotify", "open spotify", "Puedes ver el correo y la agenda"].map(G.guess),
  code: ['Portuguese', 'Français', 'klingon'].map(G.code),
};
out.inFr = P.fr.working.concat(P.fr.checking).includes(out.fr);
out.inPt = P.pt.working.concat(P.pt.checking).includes(out.pt);
out.inEn = P.en.working.includes(out.en);
out.enVolume = P.en.volume.includes(out.enOnly);
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the phrasing ran", False, (r.stderr or r.stdout)[-300:]); return
    check("a request in French or Portuguese is acknowledged in it", o["inFr"] and o["inPt"], f"{o['fr']} / {o['pt']}")
    check("English requests keep the English lines; categories with no translation stay English", o["inEn"] and o["enVolume"], str(o))
    check("only English and the person's own languages are warmed", o["warm"][1] > o["warm"][0], str(o["warm"]))
    check("languages named as he says them map to codes", o["code"] == ["pt", "fr", None], str(o["code"]))
    py = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'app/core/engine/settings'); import languages as L, json; "
                         "print(json.dumps([L.guess(t) for t in ['Est-ce que tu peux ouvrir Spotify', 'open spotify', 'Puedes ver el correo y la agenda']]))"],
                        capture_output=True, text=True, cwd=ROOT, encoding="utf-8").stdout.strip()
    check("the app and the Python parts tell languages apart the same way (one shared word list)", json.loads(py or "[]") == o["guess"] == ["fr", "en", "es"], f"{py} vs {o['guess']}")
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    lst = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("the voice pronounces a stock line in its own language, and the ears hear it in that language (22 Nov: his own "
          "'Je vérifie.' was heard as English garble and taken for someone cutting in)",
          "languages.of_line(text)" in src and "self.lang = languages.of_line(text)" in lst, "")
    ol = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'app/core/engine/settings'); import languages as L; "
                         "print([L.of_line(t) for t in ['Je vérifie.', 'Já vou.', 'On it.', 'Est-ce que tu peux ouvrir Spotify']])"],
                        capture_output=True, text=True, cwd=ROOT, encoding="utf-8").stdout.strip()
    check("a stock line's language comes from phrases.json, anything else is guessed", ol == "['fr', 'pt', 'en', 'fr']", ol)
