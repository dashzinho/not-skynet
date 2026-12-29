"""23 Dec 2026: asked in French or Portuguese, recall mostly found the few exchanges in that language, whatever they were
about: only English had a list of words that carry no meaning ("le", "de", "que" are rare in an English record, so they
weighed the most). And "marée" did not find "maree". The English words that look like one of them still count."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable

CODE = r"""
import json, search
first = lambda q: (search.search(q, k=3, expand=False) or [{"text": ""}])[0]["text"]
print(json.dumps({"fr": first("qu'est-ce que nous avons dit de l'hôtel de Bergen"), "pt": first("o que é que nós decidimos para o hotel de Bergen"), "en": first("what did we say about the hotel in Bergen"),
  "accent": first("e a maré?"), "plain": first("e a mare?"),
  "kept": search.words("Pour the car oil on the main road, comment on the son of the driver, AI in the EU"),
  "names": [search.words(w) for w in ("NAS", "DOS", "Ela", "SIM", "CES", "EST", "UN", "LA", "MA", "Mon", "si", "com")], "nas": first("what did we say about the NAS"), "gone": search.words("le chat que nous avons, uns gatos que não são da casa")}))
"""

TALK = ["Is the hotel in Bergen booked for June?", "The tide table is on the desk.", "Water the plants on Friday.", "The printer needs a black cartridge.", "Send the invoice to the plumber.",
        "Que dis-tu de ce que nous avons vu dans le jardin, est-ce que c'est de la mousse?", "O que é que nós vamos fazer para o jantar de sábado, e a que horas?", "A maré sobe ao meio-dia.", "The NAS is full."] + [
        f"The train number {n} is on time." for n in range(30)]


def run(check):
    with tempfile.TemporaryDirectory() as d:
        raw = os.path.join(d, "brain", "raw")
        os.makedirs(raw)
        for i, text in enumerate(TALK):
            t = time.time() - (i + 2) * 86400
            day = time.strftime("%Y-%m-%d", time.localtime(t))
            with open(os.path.join(raw, day + ".jsonl"), "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": f"r-{day.replace('-', '')}-000001", "t": t, "kind": "turn", "role": "user", "text": text}, ensure_ascii=False) + "\n")
        env = dict(os.environ, NOTSKYNET_HOME=d, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings") + os.pathsep + os.path.join(ROOT, "app", "core", "memory", "record"))
        r = subprocess.run([PY, "-c", CODE], capture_output=True, text=True, env=env, encoding="utf-8")
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the search runs", False, (r.stderr or r.stdout)[-300:]); return
        check("asked in English, it finds the exchange", "Bergen" in o["en"], str(o))
        check("asked in French, it finds the same one", "Bergen" in o["fr"], str(o))
        check("asked in Portuguese, too", "Bergen" in o["pt"], str(o))
        check("a word is found with its accents or without them", "maré" in o["accent"] and "maré" in o["plain"], str(o))
        check("English words that are also one of theirs still count", all(w in o["kept"] for w in ("pour", "car", "main", "comment", "son", "ai", "eu")), str(o["kept"]))
        check("...and so do the names and short words that are one of theirs", all(o["names"]) and "NAS" in o["nas"], str(o["names"]) + o["nas"])
        check("the small words of the two languages do not", o["gone"] == ["chat", "gato", "casa"], str(o["gone"]))
