"""23 Dec 2026, from a month of use: of 2,490 passages 2,324 are conversation, so what he wrote down lost to old talk about
the same thing: two of his own 21 recall checks failed on the whole brain and passed when only notes were searched. A
search he makes now brings the two best notes along with what it found, unless it was asked for one source."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable

CODE = r"""
import json, os, search
rel = lambda h: h["title"] if h["source"] == "conversation" else os.path.basename(h["where"])
find = lambda q, **kw: [rel(h) for h in search.search(q, k=5, **kw)]
q = "which tyre pressure for the bike"
print(json.dumps({"his": find(q), "sources": find(q, sources=["conversation"]), "request": find(q, min_terms=2), "none": find("submarine"), "note": find("tubeless sealant")}))
"""


def run(check):
    with tempfile.TemporaryDirectory() as d:
        b = os.path.join(d, "brain")
        for rel, text in {"notes/bike.md": "# The bike\n\n- Settled: 4.2 bar in front, whatever was said before. The tyre is a tubeless one, sealant twice a year. See [[shop]] and [[route]].\n" + "- The chain, the brakes and the saddle were done by the shop in autumn, and it is due again next autumn.\n" * 6,
                          "notes/shop.md": "# The shop\n\n- Open on Saturdays.\n", "notes/route.md": "# The route\n\n- Along the river.\n",
                          "notes/car.md": "# The car\n\n- " + "Kept in the garage under the house, with the winter things and the roof box beside it. " * 6 + "Its tyre pressure is on the door.\n",
                          "profile.md": "# Them\n\n- " + "Likes long walks, short meetings, strong coffee and a quiet evening with a book. " * 6 + "Rides a bike to work.\n"}.items():
            os.makedirs(os.path.dirname(os.path.join(b, rel)), exist_ok=True)
            open(os.path.join(b, rel), "w", encoding="utf-8").write(text)
        os.makedirs(os.path.join(b, "raw"))
        for i in range(50):                                # fifty short exchanges about the same words
            t = time.time() - (i + 2) * 86400
            day = time.strftime("%Y-%m-%d", time.localtime(t))
            with open(os.path.join(b, "raw", day + ".jsonl"), "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": f"r-{day.replace('-', '')}-000001", "t": t, "kind": "turn", "role": "user", "text": f"Which tyre pressure for the bike, {i}?"}) + "\n")
        env = dict(os.environ, NOTSKYNET_HOME=d, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings") + os.pathsep + os.path.join(ROOT, "app", "core", "memory", "record"))
        r = subprocess.run([PY, "-c", CODE], capture_output=True, text=True, env=env, encoding="utf-8")
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the search runs", False, (r.stderr or r.stdout)[-300:]); return
        check("the talk still comes first, as many as asked for", o["his"][:5] == ["conversation"] * 5, str(o["his"]))
        check("...and the note about it comes along, under fifty exchanges with the same words", "bike.md" in o["his"], str(o["his"]))
        check("...at most three passages more, with the notes it links to", 6 <= len(o["his"]) <= 8, str(o["his"]))
        check("a note that was found by itself is not repeated", o["note"].count("bike.md") == 1, str(o["note"]))
        check("asked for one source, it gives that source only", set(o["sources"]) == {"conversation"}, str(o["sources"]))
        check("the search made with a request is as short as before", len(o["request"]) == 5 and "bike.md" not in o["request"], str(o["request"]))
        check("nothing about it is still nothing", o["none"] == [], str(o["none"]))
