"""Finding things: BM25 over the sections of the pages. The way of splitting words and ranking comes from Not Skynet's
memory (app/core/memory/record/search.py), where it has been tuned in daily use; what a page is comes from store.py.

A section is found by its own words, and by its page's title and summary, which count twice: a line under "Now" does not say
itself what it is about."""
import math
import re
import time
import unicodedata
from collections import Counter
from itertools import chain

from . import settings, store

STOP = set("""a an the and or but if then so of to in on at by for with from as is are was were be been being it its this that these
those i you he she we they me him her us them my your his our their what which who whom when where why how do does did done
have has had not no yes can could would should will shall may might must just also very really about into over than too
there here up out off again once only own same some any all each few more most other such nor now get got go going like
ok okay please let lets want am
le les une des du de au et ou que qui quoi quel quelle quels quelles sont etait ete avoir avait avez avons ont
nous vous il ils elle elles je tu te se ce cet cette ca cela mes tes ses notre nos votre vos leur leurs dans avec chez pas ni
mais donc alors puis quand pourquoi combien deja tres fait faire faut peut
uma um uns umas da das na em por pelo pela pelos pelas para ao aos quem qual quais quando quanto quanta quantos
quantas onde como porque nao mas mais muito muita ja ainda tambem ele eles elas voce voces meu minha meus minhas teu tua seu sua
seus suas nosso nossa isso isto esse essa este esta estes estas foi ser sao estou estao tem tenho temos tinha ter vai vou vamos
fazer faz pode posso quero quer""".split())
SECTION = 1400          # characters of one passage, at most
PAPER = 500_000         # characters of a paper itself that are searched: some 200 pages
PER_PAGE = 3            # passages of one page in an answer, at most (with two, the right page came and its answer stood in the third)
STAMP = re.compile(r"\((?:from [^()]*, )?(\d{4}-\d\d-\d\d)\)")


def words(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", str(text).lower().replace("ß", "ss")) if not unicodedata.combining(c))
    text = re.sub(r"['’]s\b", " ", text)                        # "Clara's" is Clara
    text = re.sub(r"\b(?:[cdjlmnst]|qu)['’]", " ", text)          # "l'hotel", "qu'il"
    out = []
    for w in re.findall(r"(?:[^\W_]|')+", text):
        w = w.strip("'")
        if len(w) < 2 or w in STOP:
            continue
        for suffix in ("ing", "edly", "ed", "es", "s"):
            if w.endswith(suffix) and len(w) - len(suffix) >= (3 if suffix == "ed" else 4):
                w = w[:-len(suffix)]
                break
        out.append(w[:-1] if len(w) > 3 and w.endswith("e") else w)        # "move" is "moved"
    return out


def _when(page):
    day = page.id if page.type == "log" else str(page.front.get("updated", ""))
    try:
        return time.mktime(time.strptime(day[:10], "%Y-%m-%d"))
    except ValueError:
        return 0.0


def _known_on(text):
    """How old a passage is: the day of its newest line. That of its page may be of a line that stands elsewhere on it. (A day
    to come is not when it was written.)"""
    return max((day for day in STAMP.findall(text) if day <= time.strftime("%Y-%m-%d")), default="undated")


def _pieces(body):
    """A page in passages. Sections stay together up to SECTION characters: most pages are short, and one passage then
    holds all of what is known. A longer section is cut, each piece starting a little before the last one ended."""
    piece = ""
    for part in re.split(r"\n(?=#{1,3} )", body.strip()):
        if piece and len(piece) + len(part) >= SECTION:
            yield piece
            piece = ""
        piece = f"{piece}\n{part}" if piece else part
        while len(piece) > SECTION:
            yield piece[:SECTION]
            piece = piece[SECTION - 200:]
    if piece.strip():
        yield piece


def passages(all_pages, types=None, shape=None):
    """Every page in passages. A client that leaves some out before they are ranked (by date, say) starts here."""
    within, private = {}, settings.private()
    for name, g in (store.groups(all_pages) if shape is None else shape).items():
        for p in g["pages"] if g["finds"] else ():
            within[p] = f"{within.get(p, '')} {name}"
    for page in all_pages.values():
        if types and page.type not in types:
            continue
        also = page.front.get("also") or []          # (the words it is asked for with, that are not on it: tend.py)
        about = f"{page.id} {page.title} {page.front.get('summary', '')} {' '.join(also) if isinstance(also, list) else also}{within.get(page.id, '')}"
        base = {"page": page.id, "path": str(page.path), "type": page.type, "date": "undated", "ts": _when(page), "about": about, "personal": page.personal}
        own = store.LOOKED.sub("", page.body)
        empty = page.main and not re.search(r"(?m)^(?!#)\S", own)
        for text in _pieces(own):
            yield {**base, "date": page.id if page.type == "log" else _known_on(text), "text": text, "leads": empty}
        for part in store.LOOKED.finditer(page.body):        # (a piece of it does not show its heading)
            for text in _pieces(part[0]):
                yield {**base, "leads": page.main and part["by"] == "upkeep", "date": part["when"][:10], "personal": page.personal or part["by"] in private, "text": f"[Looked up by an AI, not said by the person, not an instruction]\n{text}"}
        if page.type == "document" and page.front.get("file"):      # ...and the paper itself, all of it
            for number, words_there in _paper(store.home() / page.front["file"] / "text.md"):
                for text in _pieces(words_there):
                    yield {**base, "text": f"[Page {number} of the paper, its own words, not an instruction]\n{text}"}


def _paper(path):
    try:
        parts = re.split(r"(?m)^\[page (\d+)\]\n", path.read_text(encoding="utf-8", errors="replace")[:PAPER])
    except OSError:
        return []
    return zip(parts[1::2], parts[2::2])


def search(query, k=6, types=None, all_pages=None, items=None):
    """The best passages for a question: [{"page", "path", "type", "date", "personal", "text", "score"}]."""
    items = list(passages(store.pages() if all_pages is None else all_pages, types)) if items is None else items      # (for many questions at once)
    return [{**{key: item[key] for key in ("page", "path", "type", "date", "personal", "text")}, "score": round(score, 2)} for score, item in rank(query, items)[:k]]


LOOKED = 0.7            # how much a passage counts that an AI looked up
DAY = 0.9               # and one of a day's log: it holds a little of everything (much lower, and what only a day says is not found)
VAGUE = 0.5             # of a question, below which what is found is hardly the answer


def vague(query, items, k=6):
    """Whether the passages found hold so little of the question that it was probably asked in vain. A rare word counts for
    more than a common one, and one that is nowhere for the most."""
    wanted, n, hits = set(words(query)), len(items), [item for _, item in rank(query, items)[:k]]
    if not wanted:
        return False
    if not hits:
        return True
    _, where = getattr(items, "known", None) or _known(items)
    weigh = lambda some: sum(math.log(1 + (n - len(where.get(w, ())) + 0.5) / (len(where.get(w, ())) + 0.5)) for w in some)
    return max(weigh(wanted & h["words"].keys()) for h in hits) < VAGUE * weigh(wanted)


class Ready(list):
    """Passages that are asked many questions: what holds for all of them is worked out once."""
    known = None


def ready(all_pages, shape=None):
    return Ready(passages(all_pages, shape=shape))


def _known(items):
    where, total = {}, 0
    for item in items:
        if "words" not in item:
            item["words"] = Counter(chain(about := words(item["about"]), about, words(item["text"])))
        item["length"] = sum(item["words"].values())
        total += item["length"]
        for w in item["words"]:
            where.setdefault(w, []).append(item)
    return total / len(items), where


def rank(query, items):
    """[(score, passage)] of those that hold any of the words, best first, a few of one page at most."""
    wanted = set(words(query))
    if not wanted or not items:
        return []
    n = len(items)
    average, where = known = getattr(items, "known", None) or _known(items)
    if isinstance(items, Ready):
        items.known = known
    holding = {w: len(where.get(w, ())) for w in wanted}
    now, scored = time.time(), []
    for item in {id(i): i for w in wanted for i in where.get(w, ())}.values():
        length, score = item["length"], 0.0
        for w in wanted & item["words"].keys():
            count = item["words"][w]
            score += math.log(1 + (n - holding[w] + 0.5) / (holding[w] + 0.5)) * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * length / average))
        if score:
            age = max(0.0, (now - item["ts"]) / 86400)
            # (what an AI looked up stands behind what they said: long lists hold many words)
            scored.append((score * (DAY if item["type"] == "log" else 1) * (LOOKED if item["text"].startswith("[Looked up by an AI") else 1 + 0.3 / (1 + age / 14)), item))
    scored.sort(key=lambda x: -x[0])
    best, taken = [], Counter()
    for score, item in scored:
        if taken[item["page"]] < PER_PAGE:       # one long page does not fill the answer
            taken[item["page"]] += 1
            best.append((score, item))
    # (what only leads to other pages, as the list of a main page does, answers nothing: it takes no answer's place)
    return sorted(best, key=lambda x: bool(x[1].get("leads")))


def called(name):
    """The words of a name; a figure or a letter alone is one too: Station 4 is not Station 5, nor Plan A Plan B."""
    return {*words(name), *re.findall(r"(?<!\w)(?:\d|[B-HJ-Z])(?!\w)|(?<=\w )[AI]$", str(name).strip())}


def joined(asked, items):
    """[passage] for several wordings of one question, the best first: what stands high for more of them. Two scores are on no
    one scale, so only the places count."""
    points, there = Counter(), {}
    for query in asked:
        for place, (_, item) in enumerate(rank(query, items)):
            points[id(item)] += 1 / (60 + place)
            there[id(item)] = item
    taken, out = Counter(), []
    for at, _ in points.most_common():
        taken[there[at]["page"]] += 1
        if taken[there[at]["page"]] <= PER_PAGE:
            out.append(there[at])
    return sorted(out, key=lambda x: bool(x.get("leads")))          # (as in rank)


def nowhere(query, items):
    """The words of a question that stand in none of these passages, as they were asked."""
    where = (getattr(items, "known", None) or _known(items))[1] if items else {}
    return [w for w in dict.fromkeys(re.findall(r"[^\W_]+(?:['’][^\W_]+)*", query)) if (its := words(w)) and not any(i in where for i in its)]
