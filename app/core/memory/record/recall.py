"""Recall: what Assistant knows about something, from his whole brain (the record of every exchange, and every note: the
profile, the journal, fact sheets and whatever else he keeps). Assistant runs it before answering anything that may have
come up before.

    PY app/core/memory/record/recall.py "street maps we compared" [--k 6] [--source conversation,journal,research,profile,note] [--days 30]
                            [--before EPOCH] [--floor N]

--before and --floor are for the search the app makes with a request (memory/record/autorecall.js): no conversation since
EPOCH (the session holds it), and only passages that hold N of the words asked for. Left out, everything is searched.

--topics: only the notes and pages the words are clearly about, for a request that does not speak of the past.

--serve stays alive and answers one search after another: a line of JSON in, {"id", "args": [as above]}, and one out,
{"id", "out": what would have been printed}. A new Python for each search took most of the time a request may wait.

Prints the best matching passages with where each came from; exchanges show their raw ids (for a note's `sources`)."""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import search as memory  # noqa: E402
from search import P, asked, search  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def answer(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="+")
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--source", default="")
    ap.add_argument("--days", type=float, default=0)
    ap.add_argument("--before", type=float, default=0)
    ap.add_argument("--floor", type=int, default=0)
    ap.add_argument("--topics", action="store_true")
    a = ap.parse_args(argv)
    q = " ".join(a.query)
    hits = memory.topics(q, a.k) if a.topics else search(q, k=a.k, sources=[s for s in a.source.split(",") if s] or None, since_days=a.days or None,
                  before=a.before or None, min_terms=max(0, a.floor))
    if not (a.topics or a.floor or a.source or a.days or a.before):      # (his own question, not what comes along with a request)
        asked(q)
    if not hits:
        return f"Nothing in the brain about: {q}"
    out = [f"{len(hits)} passages about: {q}"]
    for h in hits:
        ids = f" | {h['ids'][0]}..{h['ids'][-1]}" if h.get("ids") else ""
        via = f" | linked from {h['via']}" if h.get("via") else ""
        out.append(f"\n--- {h['source']} | {h['date']} | {h['title']}{ids}{via} (score {h['score']})")
        out.append(h["text"].strip()[:900])
    return "\n".join(out)


def _code():
    """When the programs it runs on were last written: the brain's own is brought up to date while he runs."""
    here = [os.path.dirname(os.path.abspath(__file__))] + ([os.path.join(P.SHARED_CODE, "brain"), *P.WIKI_PARTS] if P.SHARED else [])
    return [(f.path, f.stat().st_mtime) for d in here if os.path.isdir(d) for f in os.scandir(d) if f.name.endswith(".py")]


def serve():
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    mine, memory.STAY = _code(), True
    for line in sys.stdin:                 # (the app is gone: nothing comes any more, and it ends)
        ident, out = None, None
        try:
            ask = json.loads(line)
            ident, out = ask["id"], answer([str(x) for x in ask["args"]])
        except (Exception, SystemExit) as e:
            print(f"recall: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        print(json.dumps({"id": ident, "out": out}), flush=True)
        if _code() != mine:                # (the next search is made by the new code)
            return


if __name__ == "__main__":
    if sys.argv[1:] == ["--serve"]:
        serve()
    else:
        out = answer()
        print(out, flush=True)
        pages = re.findall(r"(?m)^--- [a-z]+ \| [^|\n]* \| (?:[^\n|]*[\\/])?([\w-]+)\.md\b", out)
        if pages:                          # (they light up on its screen; without an app there is nobody to tell)
            P.call_app("/skynet", {"do": "used", "name": "|".join(dict.fromkeys(pages))}, timeout=1)
