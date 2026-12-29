"""Recall checks: "do you remember...?" questions recall must keep answering, so a reorganisation of the brain that
makes him remember worse is noticed (and undone, see memory/record/index.js).

brain/upkeep/checks.jsonl, one per line:  {"q": "which street map did we pick", "expect": "A-Z", "added": "2026-11-21"}
A check passes when `expect` (a word or phrase, case-insensitive) is in the top results recall gives for `q` from the
notes and the profile. Not from the record or the journal: a tidy changes neither, so with every note gone 13 of 21
checks still passed (23 Dec 2026).

    PY memory/record/checks.py            run them; prints "passed/total", the failures and the notes no check would miss;
                                   writes the result to state
    PY memory/record/checks.py --json     the same as JSON: {"passed", "total", "score", "failed": [...], "ok": [the questions
                                   that passed], "unwatched": [notes]}
    PY memory/record/checks.py add "question" "expected"   add one (deduplicated by question); a new one is refused when `expected`
                                                    is so common that it turns up for a third of the other questions too"""
import datetime as dt, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search import search, note_files, P  # noqa: E402
import health  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
K = 5
TIDIED = ("profile", "note", "research")       # (memory/record/search.py, _source: what a tidy may reorganise)


def load():
    out = []
    try:
        with open(P.CHECKS, encoding="utf-8") as f:
            for line in f:
                try:
                    c = json.loads(line)
                    if c.get("q") and c.get("expect"):
                        out.append(c)
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def found(q, expect):
    """The files whose passages, among the top results for q, hold `expect`."""
    any_of = [str(e).lower() for e in (expect if isinstance(expect, list) else [expect])]
    return {h["where"] for h in search(q, k=K, sources=TIDIED) if any(e in (h["title"] + "\n" + h["text"]).lower() for e in any_of)}


def run():
    checks = load()
    where = [found(c["q"], c["expect"]) for c in checks]
    failed = [c for c, w in zip(checks, where) if not w]
    watched = {next(iter(w)) for w in where if len(w) == 1}        # (held by one note alone: without it, that check fails)
    total = len(checks)
    res = {"at": dt.datetime.now().isoformat(timespec="seconds"), "passed": total - len(failed), "total": total,
           "score": round((total - len(failed)) / total, 3) if total else 1.0, "failed": failed,
           "ok": [c["q"] for c in checks if c not in failed],
           "unwatched": [health.rel(f) for f in note_files() if health.kind(f) == "note" and f not in watched]}
    try:
        os.makedirs(P.STATE, exist_ok=True)
        with open(P.data("checks-history.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({k: res[k] for k in ("at", "passed", "total", "score")}) + "\n")
    except OSError:
        pass
    return res


def add(q, expect):
    """'' when it was added, or why not."""
    if P.SHARED:
        return "that brain writes its own memory questions"
    had = load()
    checks = [c for c in had if c["q"].strip().lower() != q.strip().lower()]
    also = sum(bool(found(c["q"], expect.strip())) for c in checks)
    # ("no", "ask": such a check passes whatever is lost. Not for a corrected answer: with the old one left standing the
    # check fails, and the whole tidy that corrected the fact is undone)
    if len(checks) == len(had) and len(checks) >= 3 and also * 3 >= len(checks):
        return f'"{expect.strip()}" turns up for {also} of the {len(checks)} other questions too, so it proves nothing: expect a word or phrase only this answer has'
    checks.append({"q": q.strip(), "expect": expect.strip(), "added": dt.date.today().isoformat()})
    os.makedirs(os.path.dirname(P.CHECKS), exist_ok=True)
    with open(P.CHECKS, "w", encoding="utf-8") as f:
        for c in checks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    return ""


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["add"] and len(a) >= 3:
        why = add(a[1], a[2])
        print(f"not added: {why}" if why else "added")
    else:
        r = run()
        if "--json" in a:
            print(json.dumps(r, ensure_ascii=False))
        else:
            print(f"{r['passed']}/{r['total']} recall checks pass")
            for c in r["failed"]:
                print(f"- not found: {c['q']} (expected {c['expect']})")
            if r["unwatched"]:
                print(f"no check would miss: {', '.join(r['unwatched'][:12])}{' ...' if len(r['unwatched']) > 12 else ''}")
