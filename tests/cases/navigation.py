"""21 Nov 2026: navigation layers behind recall (Phase 4). Kept behind the one recall interface, every layer is derived
from the brain and rebuildable:

  timeline  "what did we talk about yesterday" searches only that stretch, in order
  links     a note links to another with [[name]]; its backlinks are found from the notes themselves
  keyword   BM25 finds passages by their words
  semantic  by meaning, only once a local model is installed (off here: no model, no crash)

Everything must work from a plain brain (raw record + markdown notes) with nothing to keep in sync."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")

DRIVER = r'''
import datetime as dt, json, os, sys, time
sys.path.insert(0, os.path.join(os.environ["NOTSKYNET_ROOT"], "app", "core", "engine", "settings"))
sys.path.insert(0, os.path.join(os.environ["NOTSKYNET_ROOT"], "app", "core", "memory", "record"))
import timeline, links, search, semantic, raw

out = {}
rel = lambda f: os.path.relpath(f, search.P.BRAIN).replace(os.sep, "/")

# --- timeline: a time in the question becomes a range, and is taken out of the words ---
today = dt.date.today()
for key, q in [("yesterday", "what did we decide yesterday about the car"),
               ("lastweek", "what happened last week"),
               ("march", "in March we talked about the trip"),
               ("notime", "what is my favourite food"),
               ("dated", "on 2026-03-04 we agreed")]:
    since, until, rest = timeline.when(q, today=today)
    out[key] = {"has": since is not None, "rest": rest,
                "days": None if since is None else round((until - since) / 86400, 2)}
out["only_time"] = timeline.only_time("what did we talk about")
out["has_topic"] = timeline.only_time("the paints")
out["yday_is_one_day"] = out["yesterday"]["days"] == 1.0
out["week_is_seven"] = out["lastweek"]["days"] == 7.0

# --- links: notes point at each other, backlinks come from the notes, broken links are named ---
files = search.note_files()
g, back = links.graph(files, search.P.BRAIN)
out["links"] = {rel(k): sorted(rel(x) for x in v["out"]) for k, v in g.items()}
out["backlinks"] = {rel(k): sorted(rel(x) for x in v) for k, v in back.items()}
out["broken"] = sorted(b for v in g.values() for b in v["broken"])
out["neighbours"] = list(links.neighbours(links.find("sam", files, search.P.BRAIN), files, search.P.BRAIN))

# --- keyword search, and links expanding the hits (marked "via") ---
hits = search.search("his sister", k=4)
out["kw"] = [{"where": rel(h["where"]), "score": h["score"], "via": h.get("via"), "text": h["text"][:60]} for h in hits]
# "his sister" matches only sam.md, so porto.md can only arrive through the link
out["via"] = [{"where": rel(h["where"]), "via": h.get("via")} for h in search.search("his sister", k=4)]

# --- semantic: no model installed -> off, empty, no crash ---
out["sem_available"] = semantic.available()
out["sem_rank"] = semantic.rank("anything at all", search.passages(), 3)

# --- timeline limits what recall searches: yesterday vs today, and order for a time-only question ---
yday = search.search("what did we talk about yesterday", k=6)
out["yday"] = [h["text"][:60] for h in yday]
_joined = " ".join(h["text"] for h in yday).lower()
out["yday_only"] = bool(yday) and "paint" in _joined and "primer" in _joined
out["yday_topic"] = [h["text"][:60] for h in search.search("what did we decide yesterday about the paints", k=6)]
out["car_today"] = [h["text"][:60] for h in search.search("what did we decide today about the car", k=6)]
out["car_yesterday"] = [h["text"][:60] for h in search.search("what did we decide yesterday about the car", k=6)]
print(json.dumps(out))
'''


def _raw(day, offset_s, role, text):
    t = time.mktime(day.timetuple()) + offset_s
    return json.dumps({"id": f"r-{day.strftime('%Y%m%d')}-{int(t) % 100000:06d}", "at": "", "t": t, "kind": "turn",
                       "role": role, "text": text})


# build timestamps in the test process, so the driver and the record agree on "today" and "yesterday"
import datetime as dt
import time
_TODAY = dt.date.today()
_YDAY = _TODAY - dt.timedelta(days=1)
RAW = "\n".join([
    _raw(_YDAY, 12 * 3600, "user", "What paints should I buy?"),
    _raw(_YDAY, 12 * 3600 + 10, "assistant", "Blue paint and primer."),
    _raw(_TODAY, 12 * 3600, "user", "Book the car service"),
    _raw(_TODAY, 12 * 3600 + 10, "assistant", "Booked for Friday."),
]) + "\n"

NOTES = {
    "people/sam.md": "---\nsources: [r-1]\nupdated: 2026-11-21\n---\n# Sam\nHis sister. Lives in Porto. See [[Porto]].\n",
    "places/porto.md": "---\nsources: [r-1]\nupdated: 2026-11-21\n---\n# Porto\nA city by the sea. See [[Sam]].\n",
    "misc/broken.md": "---\nsources: [r-2]\nupdated: 2026-11-21\n---\n# Broken\nPoints at [[Nowhere]] which does not exist.\n",
    "misc/orphan.md": "---\nsources: [r-3]\nupdated: 2026-11-21\n---\n# Orphan\nNobody links here.\n",
}


def run(check):
    with tempfile.TemporaryDirectory() as home:
        brain = os.path.join(home, "brain")
        os.makedirs(os.path.join(brain, "raw"))
        with open(os.path.join(brain, "raw", _TODAY.isoformat() + ".jsonl"), "w", encoding="utf-8") as f:
            f.write(RAW)
        for rel, text in NOTES.items():
            p = os.path.join(brain, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        driver = os.path.join(home, "driver.py")
        with open(driver, "w", encoding="utf-8") as f:
            f.write(DRIVER)
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT)
        r = subprocess.run([PY, driver], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("navigation checks ran", False, (r.stdout + r.stderr)[-500:])
            return

        # timeline
        check("timeline: a time becomes a range", o["yesterday"]["has"] and o["lastweek"]["has"] and o["march"]["has"] and o["dated"]["has"], str(o))
        check("timeline: yesterday and last week are one and seven days", o["yday_is_one_day"] and o["week_is_seven"], str(o))
        check("timeline: the time is taken out of the words", o["yesterday"]["rest"] == "what did we decide about the car", o["yesterday"]["rest"])
        check("timeline: no time leaves the question whole", not o["notime"]["has"] and o["notime"]["rest"] == "what is my favourite food")
        check("timeline: a question that is only a time", o["only_time"] and not o["has_topic"])

        # links
        check("links: [[name]] links a note to another", o["links"].get("people/sam.md") == ["places/porto.md"], str(o["links"]))
        check("links: backlinks come from the notes", o["backlinks"].get("places/porto.md") == ["people/sam.md"], str(o["backlinks"]))
        check("links: broken links are named", o["broken"] == ["Nowhere"], str(o["broken"]))
        check("links: neighbours are the note's links and backlinks",
              sorted(os.path.basename(x) for x in o["neighbours"][0]) == ["porto.md"]
              and sorted(os.path.basename(x) for x in o["neighbours"][1]) == ["porto.md"], str(o["neighbours"]))

        # keyword + expansion
        check("keyword: finds a note by its words", any(h["where"] == "people/sam.md" for h in o["kw"]), str(o["kw"]))
        check("links: a linked note comes along, marked via",
              any(h["where"] == "places/porto.md" and h.get("via") == "people/sam.md" for h in o["via"]), str(o["via"]))

        # semantic off
        check("semantic: off until a model is installed, and empty not crashing", o["sem_available"] is False and o["sem_rank"] == [], str(o))

        # timeline-limited recall
        check("recall: 'yesterday' searches only that stretch, in order", o["yday_only"], str(o["yday"]))
        check("recall: a time plus a topic narrows to that day", bool(o["yday_topic"]) and all("paint" in h.lower() for h in o["yday_topic"]), str(o["yday_topic"]))
        check("recall: today finds what happened today", bool(o["car_today"]) and all("car" in h.lower() or "booked" in h.lower() for h in o["car_today"]), str(o["car_today"]))
        check("recall: yesterday does not return today's turn", o["car_yesterday"] == [], str(o["car_yesterday"]))
