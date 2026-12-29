"""14 Dec 2026, from a week of use: every search read and split into words the whole record again (about 185 ms by
then, and more with every day he is used), inside the 400 ms a request waits for it. Now the words of each day of the
record are kept under state/index (derived: deleted or damaged, they are made again), and a day that did not change
is not split into words twice."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable

CODE = r"""
import json, os, sys, glob, shutil
sys.path.insert(0, sys.argv[1])
import search
def run(q="robot vacuum", **kw):
    n0 = getattr(search, "TOKENISED", None)
    hits = search.search(q, k=5, **kw)
    n = getattr(search, "TOKENISED", None)
    return [[h["source"], h["title"], h["text"], h.get("ids")] for h in hits], (None if n is None else n - n0), [sorted(h) for h in hits]
out = {}
search.CACHE = False
out["plain"], out["n_plain"], _ = run()
search.CACHE = True
out["cold"], out["n_cold"], _ = run()
files = sorted(glob.glob(os.path.join(os.environ["NOTSKYNET_HOME"], "state", "index", "**", "*.json"), recursive=True))
out["files"] = len(files)
out["warm"], out["n_warm"], out["keys"] = run()
out["other"], out["n_other"], _ = run("hedge lawn")
out["other_plain_same"] = None
search.CACHE = False; p, _, _ = run("hedge lawn"); search.CACHE = True
out["other_plain_same"] = p == out["other"]
# one day gets a new turn: only that day is read into words again
raw = os.path.join(os.environ["NOTSKYNET_HOME"], "brain", "raw")
last = sorted(os.listdir(raw))[-1]
turns = sum(1 for l in open(os.path.join(raw, last), encoding="utf-8") if '"kind": "turn"' in l)
with open(os.path.join(raw, last), "a", encoding="utf-8") as f:
    f.write(json.dumps({"id": "r-x", "t": __import__("time").time() - 7200, "kind": "turn", "role": "user", "text": "The robot vacuum needs a new filter"}) + "\n")
out["grown"], out["n_grown"], _ = run()
out["grown_expected"] = turns + 1
out["grown_found"] = any("new filter" in h[2] for h in out["grown"])
# a damaged file, a file of the wrong shape, and no files at all: made again, same answer
if files:
    open(files[0], "w").write("{not json")
    open(files[1], "w").write(json.dumps({"key": json.load(open(files[2]))["key"], "toks": "x"}))
    c = json.load(open(files[2])); c["toks"] = [[["bad"]]] * len(c["toks"]); open(files[2], "w").write(json.dumps(c))
out["damaged"], out["n_damaged"], _ = run()
_, out["n_mended"], _ = run()
shutil.rmtree(os.path.join(os.environ["NOTSKYNET_HOME"], "state", "index"), ignore_errors=True)
out["gone"], out["n_gone"], _ = run()
out["text_in_cache"] = any("costs twice" in open(f, encoding="utf-8").read().lower() for f in glob.glob(os.path.join(os.environ["NOTSKYNET_HOME"], "state", "index", "**", "*.json"), recursive=True))
out["pickle"] = bool(glob.glob(os.path.join(os.environ["NOTSKYNET_HOME"], "state", "index", "**", "*.p*kl*"), recursive=True))
print(json.dumps(out))
"""


def run(check):
    with tempfile.TemporaryDirectory() as d:
        raw = os.path.join(d, "brain", "raw")
        os.makedirs(raw)
        os.makedirs(os.path.join(d, "brain", "research"))
        open(os.path.join(d, "brain", "research", "vacuums.md"), "w", encoding="utf-8").write("# Robot vacuums\n\n## Compared\n- Q7: enough suction.\n- S8: twice the price.\n")
        now, total = time.time(), 0
        talk = [("user", "Which robot vacuum should I get, the Q7 or the S8?"), ("assistant", "The Q7: the S8 costs twice as much."),
                ("user", "The lawn robot got stuck under the hedge"), ("assistant", "Noted for the weekend."),
                ("user", "Book the dentist for Tuesday"), ("assistant", "Booked, ten o'clock."),
                ("user", "It's raining; don't water the hedge"), ("assistant", "I've switched the watering off.")]
        for ago in range(6, 1, -1):                       # five days, none of them today
            t = now - ago * 86400
            day = time.strftime("%Y-%m-%d", time.localtime(t))
            with open(os.path.join(raw, day + ".jsonl"), "w", encoding="utf-8") as f:
                for i, (r, x) in enumerate(talk[ago % 3:] + talk[:ago % 3]):
                    total += 1
                    f.write(json.dumps({"id": f"r-{day.replace('-', '')}-{i + 1:06d}", "t": t + i * (700 if i == 4 else 30), "kind": "turn", "role": r, "text": f"{x} (day {ago})"}) + "\n")
                f.write(json.dumps({"id": "r-p", "t": t, "kind": "page", "text": "not a turn"}) + "\n")
        env = dict(os.environ, NOTSKYNET_HOME=d, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        r = subprocess.run([PY, "-c", CODE, os.path.join(ROOT, "app", "core", "memory", "record")], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the search runs over a record of several days", False, (r.stderr or r.stdout)[-400:]); return
        check("the first search reads every day of the record into words, and keeps them", o["n_cold"] == total and o["files"] == 5, f"{o['n_cold']} of {total}, {o['files']} files")
        check("the second search does not read an unchanged day into words again", o["n_warm"] == 0 and o["n_other"] == 0, f"{o['n_warm']}, {o['n_other']}")
        check("what is found is the same with the kept words and without them", bool(o["plain"]) and o["plain"] == o["cold"] == o["warm"] and o["other_plain_same"], "")
        check("a day that grew is read again, alone, and its new turn is found", o["n_grown"] == o["grown_expected"] and o["grown_found"], f"{o['n_grown']} of {o['grown_expected']}")
        check("damaged files are made again without a word, and the answer is the same", o["n_damaged"] >= 24 and o["n_mended"] == 0 and o["damaged"] == o["grown"], f"{o['n_damaged']}, then {o['n_mended']}")
        check("deleted, they are made again, and the answer is the same", o["n_gone"] == total + 1 and o["gone"] == o["grown"], f"{o['n_gone']}")
        check("what is kept is each turn's words, sorted, in plain JSON: no sentence of his, nothing that runs when read", not o["text_in_cache"] and not o["pickle"], "")
        check("nothing of it shows in what a search returns", all(not any(k.startswith("_") for k in ks) for ks in o["keys"]), str(o["keys"][:1]))
        # forgetting something takes its words out of state as well
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "forget.py"), "lawn robot", "--yes"], capture_output=True, text=True, env=env, encoding="utf-8")
        left = ""
        for root, _d, files in os.walk(os.path.join(d, "state", "index")):
            for f in files:
                left += open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
        check("what he is told to forget does not stay behind in the kept words", "Forgot" in r.stdout and '"lawn"' not in left, r.stdout[:200] + r.stderr[-200:])
