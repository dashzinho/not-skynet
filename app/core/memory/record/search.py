"""Recall (docs/ARCHITECTURE.md, contract 3): what Assistant knows that matches a question, across his whole brain: the
record of every exchange and every note he keeps. One interface; the ways of finding things are backends behind it:

    from search import search
    hits = search("what did we decide last week about the maps", k=6, sources=None, since_days=None)
    # -> [{"source", "title", "date", "text", "score", "where", "ids"?, "via"?}]

  keyword   (here)          BM25 over small passages, a little weight for recent ones: exact, instant, no model
  semantic  (semantic.py)   by meaning, with a local embedding model, once one is installed; fused with keyword
  timeline  (timeline.py)   "yesterday", "last week", "in March": only that stretch is searched (in order, when the
                            question is only a time)
  links     (links.py)      the notes linked to (or from) the best hits come along, marked "via"

Every index a backend keeps is derived from the brain (state/index) and can be deleted at any time."""
import json, math, os, re, sys, time, unicodedata, zlib
from collections import Counter
from itertools import chain

import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raw  # noqa: E402

STOP = set("""a an the and or but if then so of to in on at by for with from as is are was were be been being it its this that these
those i you he she we they me him her us them my your his our their what which who whom when where why how do does did done
have has had not no yes can could would should will shall may might must just also very really about into over than too
there here up out off again once only own same some any all each few more most other such nor now get got go going like
ok okay assistant please let lets want""".split())
# the same in French and Portuguese, without accents (23 Dec 2026: rare in a mostly English record, "le" and "que" weighed
# more than what was asked about). Not the ones that are also an English word or name: pour, sur, son, main, or, car,
# comment, plus, par, ton, sans; os, era, sim, com; AI, EU, UN, NAS, DOS, CES, EST, LA, MA, mon, si, Ela, aux: a search for
# one of them alone would find nothing
STOP |= set("""le les une des du de au et ou que qui quoi quel quelle quels quelles sont etait ete avoir avait avez avons ont
nous vous il ils elle elles je tu te se ce cet cette ca cela mes tes ses notre nos votre vos leur leurs dans avec chez pas ni
mais donc alors puis quand pourquoi combien deja tres fait faire faut peut
uma um uns umas da das na em por pelo pela pelos pelas para ao aos quem qual quais quando quanto quanta quantos
quantas onde como porque nao mas mais muito muita ja ainda tambem ele eles elas voce voces meu minha meus minhas teu tua seu sua
seus suas nosso nossa isso isto esse essa este esta estes estas foi ser sao estou estao tem tenho temos tinha ter vai vou vamos
fazer faz pode posso quero quer""".split())


def words(text):
    text = str(text).lower()
    if not text.isascii():
        text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))      # "maré" is "mare"
    text = re.sub(r"'s\b", " ", text.replace("\u2019", "'"))        # "Clara's" is Clara
    text = re.sub(r"\b(?:[cdjlmnst]|qu)'", " ", text)       # "l'hotel", "qu'il"
    out = []
    for w in re.findall(r"[a-z0-9à-ÿ']+", text):
        w = w.strip("'")
        if len(w) < 2 or w in STOP:
            continue
        for suf in ("ing", "edly", "ed", "es", "s"):         # a light stem, so "maps" finds "map"
            if len(w) > len(suf) + 3 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


def _date(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))


# ---- the words of the record, kept per day ----
# 14 Dec 2026: every search read the whole record and split it into words again: about 185 ms after a few weeks of
# use, growing with every day, inside the 400 ms a request waits for its memory. The words of each day's turns (each
# turn's in alphabetical order: what it holds, not what it says) are now kept in state/index/tokens/DAY.json, valid for exactly the file they were made from (path, size, time of
# change) and this way of splitting. Derived: deleted, unreadable or of the wrong shape, a file is made again without
# a word. Plain JSON (nothing that runs when read, as a pickle would); no sentence of the record is copied out of
# the brain, and forget (memory/record/forget.py) deletes them all.
TOKENS = os.path.join(P.INDEX, "tokens")
CACHE = True            # False: nothing kept, nothing read (the cases compare the two)
STAY = False            # True in a process that stays (recall.py --serve): what has not changed since is not read again
_kept = {}
TOKENISED = 0           # turns split into words by this process (the cases count on it)
_SPLIT = [3, zlib.crc32(" ".join(sorted(STOP)).encode("utf-8"))]       # a change to words() or STOP makes every file stale


def _line(t):
    return f"{'He' if t.get('role') == 'user' else 'Assistant'}: {t.get('text', '')}"


def _day(name, cache):
    """The turns of one day of the record (as raw.turns gives them), each with the words of its line, sorted, as "_tok"."""
    global TOKENISED
    path = os.path.join(raw.DIR, name)
    turns = []
    try:
        st = os.stat(path)                                # (before reading: a file that grows meanwhile is stale next time, never wrongly current)
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("kind") == "turn" and e.get("via") != raw.BENCH:
                    turns.append({"id": e.get("id"), "t": e.get("t", 0), "role": e.get("role"), "text": raw.short(e)})
    except OSError:
        return []
    key = [os.path.abspath(path), st.st_size, st.st_mtime_ns, _SPLIT]
    if STAY and _kept.get(name, (None,))[0] == key:
        return _kept[name][1]
    kept = os.path.join(TOKENS, name[:10] + ".json")
    toks = None
    if cache:
        try:
            with open(kept, encoding="utf-8") as fh:
                c = json.load(fh)
            if c["key"] == key and isinstance(c["toks"], list) and len(c["toks"]) == len(turns) and all(isinstance(d, list) for d in c["toks"]):
                toks = c["toks"]
        except Exception:
            toks = None
    if toks is None:
        toks = [sorted(words(_line(t))) for t in turns]
        TOKENISED += len(turns)
        if cache:
            try:
                os.makedirs(TOKENS, exist_ok=True)
                tmp = f"{kept}.{os.getpid()}.tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump({"key": key, "toks": toks}, fh, ensure_ascii=False, separators=(",", ":"))
                os.replace(tmp, kept)
            except Exception:
                pass
    for t, d in zip(turns, toks):
        t["_tok"] = d
    if STAY:
        _kept[name] = (key, turns)
    return turns


def _record(cache):
    """The record's exchanges as passages: stretches (a gap of 10 minutes starts a new one), in windows of 6 turns."""
    out, group = [], []
    title = words("conversation")
    def flush():
        for i in range(0, len(group), 4):
            win = group[i:i + 6]
            if not win:
                continue
            text = "\n".join(_line(t) for t in win)
            tok = Counter(chain(title, *(t["_tok"] for t in win)))          # = Counter(words(title + " " + text)), as rank counts a note
            out.append({"source": "conversation", "title": "conversation", "ts": win[0].get("t", 0), "date": _date(win[0].get("t", 0)),
                        "text": text, "where": raw.DIR, "ids": [t["id"] for t in win if t.get("id")],
                        "end": max(t.get("t", 0) for t in win), "_tok": tok})
    names = raw.files()
    for name in names:
        for t in _day(name, cache):
            if group and t.get("t", 0) - group[-1].get("t", 0) > 600:
                flush(); group = []
            group.append(t)
    flush()
    for name in set(_kept) - set(names) - {"pages"}:      # (a day that was forgotten is not remembered here either)
        del _kept[name]
    if cache:                                             # a day that is no longer in the record keeps no words either
        try:
            have = {n[:10] + ".json" for n in names}
            for f in os.listdir(TOKENS):
                if f not in have:
                    os.remove(os.path.join(TOKENS, f))
        except OSError:
            pass
    return out


# what is not a note: the record, his instructions and rules, skills and abilities (they are how he works, not what he knows)
NOT_NOTES = {"raw", "skills", "abilities", "proposals", ".git"}
NOT_NOTE_FILES = {"instructions.md", "BRAIN.md", "rework-plan.md", "index.md"}      # (index.md: written by the app from the notes, memory/record/noteindex.js)


# with a brain of its own, what stays in his folder is his: his character, what he tracks, the upkeep's files, his days
# and his fact sheets
STILL_HIS = ("persona.md", "rules.md", "cloud-routines", "tracking", "upkeep", "days", "sheets")


def _library():
    """The other brain's own library (its pages, cut into passages): the same for every AI that uses it."""
    if P.SHARED_CODE not in sys.path:
        sys.path.append(P.SHARED_CODE)
    os.environ["BRAIN_HOME"] = P.KNOWLEDGE
    from brain import search as library, store
    return library, store


def asked(query):
    """The brain learns from what it is asked, by him as by any other AI: that he did, and what it could hardly answer. A
    trial beside the real assistant leaves no trace there."""
    if not P.SHARED or not os.environ.get("BRAIN_SETTINGS") and not P.REAL:
        return
    try:
        library, store = _library()
        from brain import measure, tend
        measure.seen("not-skynet", "asked", "there")
        if library.vague(query, list(library.passages(store.pages()))):
            tend.missed(query)
    except Exception:
        pass


def _stamp(library, store):
    """Changes with every page, group and paper of the brain of its own, and with the day."""
    root, out = str(store.home()), [time.strftime("%Y-%m-%d"), library]
    for top in (*store.FOLDERS, "files"):
        for folder, _, files in os.walk(os.path.join(root, top)):
            out += [(e.path, e.stat().st_size, e.stat().st_mtime_ns) for e in os.scandir(folder) if e.name.endswith(".md")]
    try:
        st = os.stat(os.path.join(root, "groups.jsonl"))
        return [*out, (st.st_size, st.st_mtime_ns)]
    except OSError:
        return out


def _pages():
    """The passages of the brain of its own."""
    library, store = _library()
    stamp = _stamp(library, store) if STAY else None
    if STAY and _kept.get("pages", (None,))[0] == stamp:
        return _kept["pages"][1]
    pages, out = store.pages(), []
    for p in library.passages(pages):
        personal = " (personal)" if p.get("personal", pages[p["page"]].personal) else ""
        title = f"{P.brain_rel(p['path'])}{personal}: {p['text'].strip().splitlines()[0].lstrip('# ')[:80]}"
        out.append({"source": _source(p["path"]), "title": title, "ts": p["ts"], "date": p["date"], "text": p["text"], "where": p["path"],
                    "_page": p})
    if STAY:
        _kept["pages"] = (stamp, out)
    return out


def note_files():
    """Every note in the brain, wherever he put it (any .md outside the record, skills and abilities)."""
    if not P.SHARED:
        return _own_files()
    pages = [str(p.path) for p in _library()[1].pages().values()]
    return sorted(pages + [f for f in _own_files() if P.brain_rel(f).split("/")[0] in STILL_HIS])


def _own_files():
    out = []
    for root, dirs, files in os.walk(P.BRAIN):
        rel = os.path.relpath(root, P.BRAIN)
        if rel != "." and rel.split(os.sep)[0] in NOT_NOTES:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in NOT_NOTES and os.path.join(root, d) != P.CONFIG]
        for f in files:
            if f.endswith(".md") and not (rel == "." and f in NOT_NOTE_FILES):
                out.append(os.path.join(root, f))
    return sorted(out)


def _source(path):
    rel = P.brain_rel(path)
    if P.SHARED:
        return {"me": "profile", "log": "journal", "topics": "research"}.get(rel.split("/")[0], "profile" if path in P.self_pages() else "note") if P.in_shared(path) else {"days": "journal", "sheets": "research"}.get(rel.split("/")[0], "own")
    if rel == "profile.md":
        return "profile"
    top = rel.split("/")[0]
    return {"days": "journal", "sheets": "research"}.get(top, top if top in ("journal", "research") else "note")


def _dated(path, front):
    """The day a note is about: a journal page's name, else its `updated:` line; None when it says neither. (23 Dec 2026:
    the file's time is when it was last written or moved, and the tidy writes a day's page in the next night.)"""
    m = (re.match(r"(\d{4}-\d\d-\d\d)\.md$", os.path.basename(path)) if _source(path) == "journal" else None) \
        or re.search(r"(?m)^updated:\s*[\"']?(\d{4}-\d\d-\d\d)", front)
    try:
        return time.mktime(time.strptime(m[1], "%Y-%m-%d")) if m else None
    except (ValueError, OverflowError):
        return None


def passages():
    """Every piece of the brain as a small passage: {source, title, date, ts, text, where, ids}."""
    # the record's exchanges (with their words, kept per day: above). Kept words that do not add up (a file someone
    # wrote into) are not an error: they are all thrown away and the record is read once more, which keeps them anew.
    try:
        out = _record(CACHE)
    except Exception:
        try:
            import shutil
            shutil.rmtree(TOKENS, ignore_errors=True)
            out = _record(CACHE)
        except Exception:
            out = _record(False)
    # every note: split on headings
    def split_md(path, source):
        try:
            text = open(path, encoding="utf-8").read()
            ts = os.path.getmtime(path)
        except Exception:
            return
        front = ""
        if text.startswith("---"):                         # front matter (sources, updated) is not content
            end = text.find("\n---", 3)
            if end > 0:
                front, text = text[:end], text[end + 4:]
        day = _dated(path, front)
        ts, date = (ts, _date(ts)) if day is None else (day, _date(day)[:10])
        parts = re.split(r"\n(?=#{1,3} )", "\n" + text)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            head = part.splitlines()[0].lstrip("# ").strip()[:80]
            for j in range(0, len(part), 1200):            # long sections in pieces
                out.append({"source": source, "title": f"{P.brain_rel(path)}: {head}", "ts": ts, "date": date,
                            "text": part[j:j + 1400], "where": path})
    if P.SHARED:
        out += _pages()
    for f in [f for f in _own_files() if not P.SHARED or P.brain_rel(f).split("/")[0] in STILL_HIS]:
        if not P.in_shared(f):
            split_md(f, _source(f))
    return out


def rank(query, items, k):
    """BM25 over the passages, plus a small boost for recent ones. Swap this for an embedding search later."""
    q = words(query)
    if not q or not items:
        return []
    docs = [it["_tok"] if "_tok" in it else Counter(words(it["title"] + " " + it["text"])) for it in items]     # (the record's are kept: _day)
    n = len(docs)
    avg = sum(sum(d.values()) for d in docs) / max(1, n)
    df = Counter(chain.from_iterable(docs))               # (each doc gives each of its words once)
    now = time.time()
    scored = []
    for it, d in zip(items, docs):
        L = sum(d.values()) or 1
        s = 0.0
        for w in set(q):
            if w not in d:
                continue
            idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
            tf = d[w]
            s += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * L / avg))
        if s <= 0:
            continue
        age_days = max(0.0, (now - (it.get("ts") or now)) / 86400)
        s *= 1 + 0.3 / (1 + age_days / 14)                # recent things count a little more
        scored.append((s, it))
    scored.sort(key=lambda x: -x[0])
    return [dict(_plain(it), score=round(s, 2)) for s, it in scored[:k]]


def _rank_pages(query, items):
    """[(score, item)] of the pages of a brain of its own, as its library ranks them: every AI that asks it finds the
    same. (The two scores are on no one scale, so these and the conversations are fused by rank: _fuse.)"""
    pages = {id(i["_page"]): i for i in items if "_page" in i}
    return [(round(s, 2), pages[id(p)]) for s, p in _library()[0].rank(query, [i["_page"] for i in pages.values()])] if pages else []


def _plain(it):
    """a passage as it is returned: without what only the ranking uses"""
    return {k_: v for k_, v in it.items() if k_ not in ("_tok", "_page", "end")}


def _holds(hit, query, need):
    """A floor for what is handed over unasked (14 Dec 2026: the search for a request always returned three
    passages, however little they matched, and a wrong memory in a request is worse than none). A BM25 score has no
    fixed scale: it grows with the size of the brain and the rarity of the word, and there is no set of judged
    questions to fit a number to. So the floor is in words: the passage holds at least `need` different words of
    the question (all of them when the question has fewer). "conversation", the title of every exchange, is not
    one of its words."""
    n, of = _held(hit, query)
    return n >= min(need, of)


def _held(hit, query):
    """(how many of the question's words it holds, of how many). A page of a brain of its own: as its library reads it."""
    if "_page" in hit:
        split, text = _library()[0].words, hit["_page"]["about"] + " " + hit["text"]
    else:
        split, text = words, hit["text"] if hit.get("source") == "conversation" else hit["title"] + " " + hit["text"]
    want = set(split(query))
    return len(want & set(split(text))), len(want)


def _fuse(lists, k):
    """reciprocal rank fusion of several ranked lists of (score, item)"""
    agg = {}
    for lst in lists:
        for r, (sc, it) in enumerate(lst):
            key = (it["where"], it["title"], it.get("ts") if P.SHARED else None, it["text"][:80])
            prev = agg.get(key, (0.0, it, sc))
            agg[key] = (prev[0] + 1 / (60 + r), it, max(prev[2], sc))
    best = sorted(agg.values(), key=lambda x: -x[0])[:k]
    return [dict(it, score=round(sc, 2)) for _, it, sc in best]


def _expand(hits, items, k_more=2):
    """the notes linked to or from the best note hits, once each, after them"""
    import links
    files = note_files()
    first = {}
    for it in items:
        first.setdefault(it["where"], it)
    have = {h["where"] for h in hits}
    extra = []
    for h in hits[:3]:
        if h["where"] not in files:
            continue
        outs, backs = links.neighbours(h["where"], files, P.KNOWLEDGE)
        for f in outs + backs:
            if f in have or f not in first or len(extra) >= k_more:
                continue
            have.add(f)
            extra.append(dict(first[f], score=round(h["score"] * 0.5, 2), via=P.brain_rel(h["where"])))
    return hits + extra


EXTRA = 3        # passages a search he makes may bring beyond the k asked for: the best notes, then what they link to


def _with_notes(hits, ranked):
    """The two best notes of the ranking come along, after the hits, when they are not among them (23 Dec 2026: 2,324 of
    2,490 passages were conversation, and what he wrote down about something lost its place to old talk about it)."""
    have = {(h["where"], h["text"]) for h in hits}
    notes = [it for it in ranked if it["source"] not in ("conversation", "journal")][:2]
    return hits + [it for it in notes if (it["where"], it["text"]) not in have]


CLEAR = 0.3        # of a request, weighed by how rare its words are: what a page must hold to come along with it unasked


def topics(query, k=2):
    """The notes and pages a request is clearly about, for one that does not speak of the past (28 Dec 2026: he looked into
    his brain for 4 of 236 requests). Not the days and the talk: any word stands somewhere in those. A page comes along when
    its name holds a word of the request and it holds another, or what is said of it in a line holds two of them, or it three
    (those two only with half of what is rare in the request)."""
    items = [i for i in passages() if i["source"] not in ("conversation", "journal")]
    paged = any("_page" in i for i in items)
    split = _library()[0].words if paged else words
    want = set(split(query))
    if not want or not items:
        return []
    ranked = _rank_pages(query, items) if paged else [(i["score"], i) for i in rank(query, items, len(items))]
    named = lambda i: set(split(os.path.basename(i["where"])[:-3].replace("-", " ") + " " + i["title"].split(": ", 1)[-1]))
    held = {id(i): set(split(i["_page"]["about"] + " " + i["text"] if "_page" in i else i["title"] + " " + i["text"])) for _, i in ranked}
    n = len(items)
    rare = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w in want for d in [sum(w in h for h in held.values())]}
    out, whole = {}, sum(rare.values())
    for score, i in ranked:
        have, name = want & held[id(i)], want & named(i)
        part, line = sum(rare[w] for w in have) / whole, want & set(split(i["_page"]["about"])) if "_page" in i else name
        if i["where"] in out or part < CLEAR or not (name and (len(have) > 1 or part >= 0.5) or part >= 0.5 and (len(line) > 1 or len(have) > 2)):
            continue
        out[i["where"]] = dict(_plain(i), score=round(score * (1.6 if name else 1), 2))
    return sorted(out.values(), key=lambda i: -i["score"])[:k]


def search(query, k=6, sources=None, since_days=None, expand=True, before=None, min_terms=0):
    """What _search finds. "driving Saturday" can be about the Saturday to come, said on another day: when nothing that was
    said on the last one holds it, the same words are looked for in all that was said."""
    import timeline
    hits, said = _search(query, k, sources, since_days, expand, before, min_terms), ("conversation", "journal")
    if (not any(h["source"] in said for h in hits) and re.search(r"(?<!last )\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b", query.lower())
            and not timeline.only_time(timeline.when(query)[2])):
        more = [h for h in _search(query, k, sources, since_days, expand, before, min_terms, timed=False) if not hits or h["source"] in said][:k if not hits else max(1, k // 2)]
        if more:                                           # (what is linked to a hit may stand beyond k: left as it is with nothing to add)
            hits = hits[:max(1, k - len(more))] + more
    return hits


def _search(query, k=6, sources=None, since_days=None, expand=True, before=None, min_terms=0, timed=True):
    """before (epoch seconds): no conversation that reaches past it (for a request, the session holds that stretch;
    notes are kept: what he wrote down a minute ago is not in the session). min_terms: see _holds; the notes linked
    to a hit do not come along then, nothing says they hold what was asked."""
    import timeline
    items = passages()
    if sources:
        items = [i for i in items if i["source"] in sources]
    if before:
        items = [i for i in items if not (i["source"] == "conversation" and (i.get("end") or i.get("ts") or 0) >= before)]
    since, until, rest = timeline.when(query) if timed else (None, None, query)
    if since_days:
        # (from the start of that day: a note and a journal page carry a day, not an hour)
        since = max(since or 0, time.mktime(time.localtime(time.time() - since_days * 86400)[:3] + (0, 0, 0, 0, 0, -1)))
    if since is not None:
        until = until or float("inf")
        # A journal page carries a day, not an hour. A note is dated by when it was last touched, not by when what it says
        # happened: only one untouched since before that time cannot hold it (the tidy touches November's in December).
        day = time.mktime(time.localtime(since)[:3] + (0, 0, 0, 0, 0, -1))
        items = [i for i in items if (since if i["source"] == "conversation" else day) <= (i.get("ts") or 0)
                 and ((i.get("ts") or 0) < until or i["source"] not in ("conversation", "journal"))]
        if timeline.only_time(rest):       # "what did we talk about yesterday": that stretch, in order
            seq = sorted((i for i in items if i["source"] in ("conversation", "journal")), key=lambda i: (since > day and i["source"] == "journal", i.get("ts") or 0))      # (a page of the whole day after the talk of that part of it)
            return [dict(_plain(i), score=1.0) for i in seq[:k]]
    q = rest if rest.strip() else query
    ranked = rank(q, [i for i in items if "_page" not in i], len(items))
    kw = [(it["score"], it) for it in ranked[:k * 3]]
    pages = _rank_pages(q, items)[:k * 3]
    ranked = [dict(it, score=s) for s, it in pages] + ranked
    if pages and kw:                                       # (fused by rank, the best of a list that matches badly would count as much as the best of the other)
        part = lambda it: _held(it, q)[0] / max(1, _held(it, q)[1])
        floor = max(part(it) for _, it in pages + kw) / 2
        pages, kw = ([(s, it) for s, it in lst if part(it) >= floor] for lst in (pages, kw))
    try:
        import semantic
        sem = semantic.rank(q, items, k * 3)
    except Exception:
        sem = []
    if min_terms:                                          # (before the cut to k: a weak passage does not take a good one's place)
        kw = [(s, it) for s, it in kw if _holds(it, q, min_terms)]
        sem = [(s, it) for s, it in sem if _holds(it, q, min_terms)]
        pages = [(s, it) for s, it in pages if _holds(it, q, min_terms)]
    hits = _fuse([pages, kw, sem], k) if sem or pages else [it for _, it in kw[:k]]
    if expand and hits and not min_terms:
        found = len(hits)
        if not sources:
            hits = _with_notes(hits, ranked)
        try:
            hits = _expand(hits, items, min(2, EXTRA - (len(hits) - found)))
        except Exception:
            pass
    return [_plain(h) for h in hits]
