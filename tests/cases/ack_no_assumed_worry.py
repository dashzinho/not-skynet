"""Dec 2026: "On it. Try not to worry." was one of the English "working" acknowledgements, picked at random for ordinary
requests ("go ahead, send it", "close the app"), three times in one day: it told the person they were worried when
nothing suggested it. Stock acknowledgements, in every language, say what Assistant is doing, not how the person feels."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FEELING = re.compile(r"worr|don't panic|relax|calm down|stress|inqui[eè]t|t'en fais|preocup|tranquil|preoccup|sorge", re.I)


def run(check):
    with open(os.path.join(ROOT, "app", "features", "voice", "phrases.json"), encoding="utf-8") as f:
        P = json.load(f)
    bad = [(lang, cat, line) for lang, cats in P.items() if isinstance(cats, dict)
           for cat, lines in cats.items() if isinstance(lines, list) for line in lines if isinstance(line, str) and FEELING.search(line)]
    check("no stock line tells the person how they feel (worry, panic, stress)", not bad, str(bad))
    check("English still has several working acknowledgements", len(P["en"]["working"]) >= 4, str(P["en"]["working"]))
