"""Brain health: is the brain well kept? Measured by code, no model, in a fraction of a second, so the nightly tidy
gets a list of real problems to fix and is judged on whether it left the brain better or worse (memory/record/index.js).

What counts against it (each with a weight; the score is their sum, lower is better, 0 is clean):
  duplicate   two notes about the same thing (same words, or similar names and overlapping words)       3
              ...unless they link to each other: linking is how he says "related, but not the same"
  repeated    the same sentence written in two notes (or near-verbatim in the profile and a note)       1
  broken      a [[link]] that points to no note                                                         2
  unsourced   a note without front matter (sources:, updated:); journal pages are exempt               1
  long        a note over 8,000 characters (split it by subject)                                        1
  empty       a note with almost nothing in it                                                          1
  profile     the profile over 9,000 characters: every session carries all of it, and past 14,000
              (memory/record/index.js) he no longer has the end of it in his head                              3
Only for information (never scored): notes nothing links to, notes at the top level. Neither is a problem by the
brain's own rules (BRAIN.md: links where they help, folders allowed, not required), and scoring them would push the
tidy to add junk links and shuffle files.

What it cannot see: the same fact in different words (paraphrase, or another language). Without the semantic model
(not installed by default) that is left to the tidy's own reading; the nightly prompt says so.

    PY memory/record/health.py               the report
    PY memory/record/health.py --json        {"score", "counts", "issues": [...], "info": {...}}
    PY memory/record/health.py --similar F   notes that look like note F (the change gate, when he starts a new note)

Standard library only: the change gate runs it with the plain interpreter."""
import json, math, os, re, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search import _library, _source, note_files, P  # noqa: E402
import links  # noqa: E402

WEIGHT = {"duplicate": 3, "repeated": 1, "broken": 2, "unsourced": 1, "long": 1, "empty": 1, "profile": 3, "page": 1}
PROFILE_KEPT = 20000 if P.SHARED else 9000             # what the tidy keeps the profile under (a session carries more: memory/record/index.js PROFILE_MAX)
LONG = 8000
DUP_COS = 0.45                  # word overlap alone (tf-idf cosine) that makes two notes one subject
DUP_COS_NAMED = 0.22            # ...when their names already say the same thing
CONTAINED = 0.75                # the shorter note's words almost all in the other one (and it has at least 8)
CONTAINED_NAMED = 0.5           # ...or half of them, when the names say the same thing
REPEAT_J = 0.6                  # sentence shingle overlap between two notes
REPEAT_J_PROFILE = 0.8          # ...between the profile and a note (a summary there and detail in a note is the design)
STOP = set("""the and for with that this from have has had was were are not but you your his her their they them there
what which when where who how why its it's into over than then also just very about more most some any all each other
such only own same can could would should will may might must been being does did done one two per out off our ours
him she he we us me my mine yes no use used using get got like make made via""".split())


def rel(f):
    return P.brain_rel(f)


def body(text):
    """The note without its front matter."""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            return text[end + 4:]
    return text


def has_front_matter(text):
    if not text.startswith("---"):
        return False
    end = text.find("\n---", 3)
    fm = text[3:end] if end > 0 else ""
    return bool(re.search(r"(?m)^sources:\s*\S", fm)) and bool(re.search(r"(?m)^updated:\s*\S", fm))


def stem(w):
    for suf in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[:-len(suf)] + ("y" if suf == "ies" else "")
    return w


def toks(text):
    return [stem(w) for w in re.findall(r"[a-zà-ÿ0-9]+", text.lower()) if len(w) >= 3 and w not in STOP and not w.isdigit()]


def name_toks(path):
    n = os.path.splitext(os.path.basename(path))[0].lower()
    return {stem(w) for w in re.split(r"[^a-zà-ÿ0-9]+", n) if len(w) >= 2 and not w.isdigit()} - {"vs", "and", "the", "notes", "note"}


def title_toks(text):
    m = re.search(r"(?m)^#\s+(.+)$", text)
    return set(toks(m.group(1))) if m else set()


# files with a job of their own, kept by the product (not memory notes): never scored
WORKING_FILES = {"selfreview-latest.md", "upkeep/selfreview-latest.md", "upkeep/routines.md", "tracking/duties.md"}
_owned = None


def skill_owned():
    """Files and folders of the brain a skill or ability reads by path ({BRAIN}/cloud-routines/...): reference
    material with a fixed shape that the skill depends on, so the tidy must not reshape it."""
    global _owned
    if _owned is None:
        _owned = set()
        for d in ("skills", "abilities"):
            for root, _dirs, files in os.walk(os.path.join(P.BRAIN, d)):
                for f in files:
                    if f.lower().endswith(".md"):
                        try:
                            t = open(os.path.join(root, f), encoding="utf-8").read()
                        except OSError:
                            continue
                        for m in re.finditer(r"\{BRAIN\}/([\w.-]+(?:/[\w.-]+)*)", t):
                            _owned.add(m.group(1).rstrip("/.").lower())
    return _owned


def kind(path):
    r = rel(path)
    if P.in_shared(path):
        return {"profile": "profile", "journal": "journal"}.get(_source(path), "note")
    if r == "profile.md":
        return "profile"
    if r.startswith("journal/"):
        return "journal"
    if r.startswith("archive/"):
        return "archive"     # history, like the journal: not compared with what is live
    low = r.lower()
    if low in WORKING_FILES or any(low == o or low.startswith(o + "/") for o in skill_owned()):
        return "working"
    return "note"


def load():
    out = {}
    for f in note_files():
        try:
            out[f] = open(f, encoding="utf-8-sig").read()
        except OSError:
            pass
    return out


def vectors(docs):
    """tf-idf vectors {path: {word: weight}} (smoothed idf: steady with only a handful of notes)."""
    tfs = {f: Counter(toks(body(t))) for f, t in docs.items()}
    df = Counter(w for c in tfs.values() for w in c)
    n = max(1, len(tfs))
    vec = {}
    for f, c in tfs.items():
        v = {w: (1 + math.log(k)) * math.log(1 + n / df[w]) for w, k in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vec[f] = {w: x / norm for w, x in v.items()}
    return vec


def cos(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def name_sim(fa, fb, ta, tb):
    """Do their names say the same thing? One file name inside the other ("vacuums" / "robot-vacuums") -> 1.0;
    otherwise the overlap of file name and title words (Jaccard: "...under 300 (Oslo)" on two different
    subjects must not count as the same name)."""
    na, nb = name_toks(fa), name_toks(fb)
    if na and nb and (na <= nb or nb <= na):
        return 1.0
    files = len(na & nb) / min(len(na), len(nb)) if na and nb else 0.0     # "robot-vacuums" / "vacuum-choice": 0.5
    a, b = title_toks(ta), title_toks(tb)
    return max(files, len(a & b) / len(a | b) if a and b else 0.0)


def containment(a, b):
    """How much of the shorter note's vocabulary (a set of words) the other one already holds (a short note repeating
    part of a long one: its tf-idf cosine is diluted by everything else the long one says)."""
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return (len(small & big) / len(small), len(small)) if small else (0.0, 0)


def linked(g, back, a, b):
    return b in g.get(a, {}).get("out", set()) or a in g.get(b, {}).get("out", set()) or b in back.get(a, set())


def duplicates(docs, g, back, only=None):
    """[(a, b, cosine, name similarity)] for notes that look like one subject (not journal pages, not the profile)."""
    notes = {f: t for f, t in docs.items() if kind(f) == "note"}
    vec = vectors(notes)
    words = {f: set(vec[f]) for f in notes}
    fs = sorted(notes)
    out = []
    for i, a in enumerate(fs):
        for b in fs[i + 1:]:
            if only and only not in (a, b):
                continue
            c, ns = cos(vec[a], vec[b]), name_sim(a, b, notes[a], notes[b])
            ct, nsmall = containment(words[a], words[b])
            same = (c >= DUP_COS or (ns >= 0.5 and (c >= DUP_COS_NAMED or ct >= CONTAINED_NAMED))
                    or (ct >= CONTAINED and nsmall >= 8))
            if same and not linked(g, back, a, b):
                out.append((a, b, round(max(c, ct), 2), round(ns, 2)))
    return out


def sentences(text):
    out = []
    for line in body(text).splitlines():
        line = re.sub(r"^\s*(?:[-*+]|\d+[.)]|#+)\s*", "", line).strip()
        for s in re.split(r"(?<=[.!?;])\s+", line):
            w = toks(s)
            if len(w) >= 8:
                out.append((s.strip(), w))
    return out


def shingles(w):
    return {" ".join(w[i:i + 3]) for i in range(len(w) - 2)}


def repeats(docs):
    """[(file a, file b, sentence)] the same sentence in two notes (or near-verbatim in the profile and a note)."""
    items, index = [], {}
    for f, t in docs.items():
        if kind(f) in ("journal", "working", "archive"):
            continue                     # a dated log repeats what the notes hold by design; working files have their own shape
        for s, w in sentences(t):
            sh = shingles(w)
            idx = len(items)
            items.append((f, s, sh))
            for x in sh:
                index.setdefault(x, []).append(idx)
    seen, out = set(), []
    for i, (f, s, sh) in enumerate(items):
        cand = Counter(j for x in sh for j in index.get(x, ()) if j > i)
        for j, n in cand.items():
            g, s2, sh2 = items[j]
            if g == f or (f, g, s) in seen:
                continue
            jac = n / max(1, len(sh | sh2))
            need = REPEAT_J_PROFILE if "profile" in (kind(f), kind(g)) else REPEAT_J
            if jac >= need:
                seen.add((f, g, s))
                out.append((f, g, s if len(s) <= 140 else s[:137] + "..."))
                break
    return out


def report():
    docs = load()
    files = list(docs)
    g, back = links.graph(files, P.KNOWLEDGE)
    issues = []
    size = sum(len(body(t).strip()) if P.SHARED else len(t) for f, t in docs.items() if kind(f) == "profile")

    def add(k, fs, detail, fix):
        if P.SHARED and any(rel(f).startswith("documents/") for f in fs):      # (papers: not the tidy's to change)
            return
        issues.append({"kind": k, "files": [rel(f) for f in fs], "detail": detail, "fix": fix, "weight": WEIGHT[k]})

    for a, b, c, ns in duplicates(docs, g, back):
        add("duplicate", [a, b], f"{rel(a)} and {rel(b)} look like one subject (word overlap {c}, names {ns})",
            "if they are one subject, merge them into the better-named note and delete the other (fix links to it); "
            "if they are different, link them to each other with [[...]] so this is not reported again")
    for a, b, s in repeats(docs):
        add("repeated", [a, b], f'"{s}" is in both {rel(a)} and {rel(b)}', "keep it in one place and link to it from the other")
    for f, v in g.items():
        for name in v["broken"]:
            add("broken", [f], f"{rel(f)} links to [[{name}]], which is no note", "point it at the right note, or remove the link")
    too_long = lambda fs: add("profile", fs, f"the profile is {size} characters, over the {PROFILE_KEPT} it is kept under (every session carries it)",
                              "condense it: lasting facts only, details into notes")
    if P.SHARED and size > PROFILE_KEPT:
        too_long([f for f in docs if kind(f) == "profile"])
    for f, t in docs.items():
        k, b = kind(f), body(t).strip()
        if k == "note" and not P.SHARED and not has_front_matter(t):
            add("unsourced", [f], f"{rel(f)} has no front matter with sources: and updated:", "add it (sources: where it came from, updated: the date)")
        if k in ("working", "archive"):
            continue
        if k == "profile" and not P.SHARED and size > PROFILE_KEPT:
            too_long([f])
        if k != "profile" and len(t) > LONG:
            add("long", [f], f"{rel(f)} is {len(t)} characters", "split it by subject into linked notes")
        if k != "profile" and len(re.sub(r"\s+", " ", b)) < 80:
            add("empty", [f], f"{rel(f)} has almost nothing in it", "fill it in or delete it (fix links to it)")
    if P.SHARED:                                             # what that brain asks of its own pages, by its own check
        store = _library()[1]
        pages = store.pages()
        for line in store.problems(pages):
            page = pages.get(line.split(": ")[0])
            if ": links to " not in line and "nothing links to it" not in line:      # (the first are found above, the second is no fault: "unlinked" below)
                add("page", [str(page.path)] if page else [], line, "put it right (the rules are in AGENTS.md there)")
    counts = Counter(i["kind"] for i in issues)
    orphans = [rel(f) for f in files if kind(f) == "note" and not g.get(f, {}).get("out") and not back.get(f)]
    loose = [rel(f) for f in files if kind(f) == "note" and "/" not in rel(f)]
    return {"score": sum(i["weight"] for i in issues), "counts": dict(counts), "issues": issues,
            "info": {"notes": sum(kind(f) == "note" for f in files), "journal_days": sum(kind(f) == "journal" for f in files),
                     "working_files": sorted(rel(f) for f in files if kind(f) == "working"),
                     "profile_chars": size, "unlinked": orphans, "top_level": loose}}


def similar(path, text=None):
    """Existing notes that look like the note at `path` (new, or just written): [(rel path, cosine, name sim)]."""
    docs = load()
    path = os.path.abspath(path)
    if text is not None:
        docs[path] = text
    if path not in docs or kind(path) != "note":
        return []
    g, back = links.graph(list(docs), P.KNOWLEDGE)
    return [(rel(b if a == path else a), c, ns) for a, b, c, ns in duplicates(docs, g, back, only=path)]


def as_prompt(r, limit=10):
    """The report as the list the nightly tidy works through."""
    if not r["issues"]:
        return "The brain health check found nothing to fix."
    top = sorted(r["issues"], key=lambda i: -i["weight"])[:limit]
    more = len(r["issues"]) - len(top)
    return (f"The brain health check (score {r['score']}, lower is better) found: " +
            " ".join(f"({n}) {i['detail']}: {i['fix']}." for n, i in enumerate(top, 1)) +
            (f" And {more} more of the same kinds." if more > 0 else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = sys.argv[1:]
    if a[:1] == ["--similar"] and len(a) > 1:
        print(json.dumps(similar(a[1])))
    elif "--json" in a:
        r = report()
        r["prompt"] = as_prompt(r)
        print(json.dumps(r, ensure_ascii=False))
    elif "--prompt" in a:
        print(as_prompt(report()))
    else:
        r = report()
        print(f"Brain health: score {r['score']} ({'clean' if not r['score'] else ', '.join(f'{v} {k}' for k, v in r['counts'].items())}); "
              f"{r['info']['notes']} notes, {r['info']['journal_days']} journal days, profile {r['info']['profile_chars']} characters.")
        for i in r["issues"]:
            print(f"- [{i['kind']}] {i['detail']}\n    fix: {i['fix']}")
        if r["info"]["unlinked"]:
            print(f"(for information: {len(r['info']['unlinked'])} notes nothing links to)")
