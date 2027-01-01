"""Their assistant has another name: its page goes along. They can call it otherwise at any time, and the page on how they want it to
be goes by its name (systems/NAME.md).

    the app says the name each minute (the file "owner", app/core/engine/run/instance.js) -> another one than in named.json
    -> in one commit: the page is moved, its own text says the new name, every link and record leads to it

No AI has a part in it and no command starts it. What other pages say keeps its words: only their links change. What is still to be
done stands in named.json before it is begun, so a stop or a locked brain costs nothing: it is done at the next look (brain run).
Where the page is stands there too: the app goes by that (paths.js, selfPages)."""
import calendar
import json
import re
from dataclasses import replace
from datetime import date

from . import lately, settings, store, write

FILE = "named.json"     # {"name", "was": [the names before], "left": [those whose page may not have followed yet], "page": its name or "",
                        #  "not": [pages of its name that are on something else]}
PLUG = "not-skynet"     # what the assistant is plugged in as: where it has no page of its own name, that one is on it
KNOWN = 20              # names before this one that are remembered
TAKEN = ("working-with-me", "what-to-keep", store.SELF, *store.LISTS)       # names of pages that programs go by
DEVICE = re.compile(r"con|aux|nul|prn|(?:com|lpt)\d")       # no file on Windows is called so
OLD = re.compile(r"(?i)\b(?:formerly|previously|originally|back then|in those days)\b|^\W*(?:(?:until|in|on|before)\b[^.;,]{0,20}\b(?:19|20)\d\d\b|It was called )")


def _valid(name):
    """The same rule as assistant() in paths.js and notskynet_paths.py. (TAKEN: what forgetting leaves where a name stood)"""
    return isinstance(name, str) and name != settings.TAKEN and "_" not in name and re.fullmatch(r"[^\W\d_][\w \-]{1,23}", name) is not None


def _names(v, but=""):
    return [n for n in dict.fromkeys(v if isinstance(v, list) else []) if _valid(n) and n != but][-KNOWN:]


def _read(name):
    try:
        x = json.loads((settings.folder() / name).read_text(encoding="utf-8"))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):       # (none, or damaged: "owner" holds the names as well)
        return {}


def step(tell=lambda line: None):
    """Each time the program looks (brain/__main__.py). Without an assistant there is no name, and nothing to do."""
    owner, at = _read("owner"), _read(FILE)
    name = owner.get("name")
    if not _valid(name) or at.get("name") == name and not at.get("left"):
        return
    before = _names([*_names(at.get("left")), at.get("name")]) if _valid(at.get("name")) else _names(owner.get("was"))
    was, at = at, {"name": name, "was": _names([*_names(at.get("was")), *before], name), "left": _names(before, name), "page": str(at.get("page") or ""), "not": at["not"] if isinstance(at.get("not"), list) else []}
    if at != was:
        write.put(settings.folder() / FILE, json.dumps(at, ensure_ascii=False))
    try:
        page, others = _follow(name, at["left"], at["page"], at["not"])
    except write.Busy:          # (the next time)
        return
    write.put(settings.folder() / FILE, json.dumps({**at, "left": [], "page": page, "not": [s for s in _spots(name) if s != page.lower() and (store.home() / "systems" / f"{s}.md").exists()]}, ensure_ascii=False))
    if at["left"]:
        tell(f"The assistant has another name: {'its page and' if page else 'no page of its own, and'} {others} others went along")


# ---------- which page it is ----------
def _spots(name):
    """What its page may be called: with more behind it where something else is called so."""
    own = write.slug(name)
    return [f"{own}-assistant", own] if own else ["assistant"]


def _tool(page):
    """Whether it is on an AI that is plugged in, or was."""
    from . import feed
    came = page.front.get("from") or []
    return page.path.stem in feed.load() or "plugged in" in (came if isinstance(came, list) else [came])


def _in(name, text):
    return any(not m["not"] for m in _rx(name).finditer(text))


def _speaks(page, names):
    return any(_in(n, f"{page.front.get('summary', '')}\n{page.body}") for n in names)


def _find(pages, name, left, known, no):
    """Its page, by what was noted, by a name it had, or by the one it has now; or None. Of the last it is only sure when that page
    speaks of a name before: something else may be called so."""
    own = {p.path.stem.lower(): p for p in pages.values() if p.path.parent == store.home() / "systems"}
    if known.lower() in own:
        return own[known.lower()]
    for former in reversed(left):
        for spot in _spots(former):
            if spot in own and spot not in no and not _tool(own[spot]):
                return own[spot]
    return next((own[s] for s in _spots(name) if s in own and not _tool(own[s]) and (not left or s != write.slug(name) or _speaks(own[s], left))), None)


def _same(page, name, left):
    """Whether it says itself that the one of this name had a name before. (A pump of the same name may speak of the assistant too)"""
    lines = [re.sub(r"\[\[|\]\]", "", x) for x in (str(page.front.get("summary")), *page.body.splitlines())]
    return any(_in(name, x) and _in(old, x) and (_named(name, x) or _named(old, x)) for x in lines for old in left)


def _target(pages, page, name, left):
    """(the name its page gets, a page that is there already and is on the assistant too, or None)"""
    own = write.slug(name)
    there = pages.get(own)
    if there and there is not page and there.path.parent == page.path.parent and not _tool(there) and _same(there, name, left):
        return own, there
    free = lambda n: n and n not in TAKEN and not DEVICE.fullmatch(n) and (n not in pages or pages[n] is page)
    more = f"{own}-assistant" if own else "assistant"
    return next(n for n in (own, more, *(f"{more}-{i}" for i in range(2, 1000))) if free(n)), None


# ---------- the words ----------
def _rx(name):
    """The name as a word of its own, as it is written; not in a link, a path, an address or code."""
    own = r"[ -]".join(map(re.escape, re.split(r"[ -]+", name)))
    return re.compile(rf"(?P<not>\[\[[^\]\n]*\]\]|`[^`\n]*`|\S*(?:://|[\\/@])\S*)|(?<![\w.#-])(?:{own}|{own[:1].upper()}{own[1:]})(?![\w-]|\.\w)")


def _common(names, pages):
    """{name: what else it is to these pages: a day or a month; a word of every day, that stands there more often in small letters; or ""}"""
    said = re.sub(r"(?m)^#.*$", "", store.LINK.sub(" ", "\n".join(p.body for p in pages.values())))
    count = lambda w: len(re.findall(rf"(?<![\w./\\@-]){re.escape(w)}(?![\w/\\@-])", said))
    return {n: "day" if n.capitalize() in (*calendar.day_name, *calendar.month_name) else "word" if count(n.lower()) > count(n) else "" for n in names}


def _naming(name, line):
    """Whether a line is about the name itself, or plainly tells what was."""
    return OLD.search(write.STAMP.sub("", line)) or _named(name, line)


def _named(name, line):
    own = re.escape(name)
    return re.search(
        rf"(?i)\b(?:names?|named|naming|(?:re|nick)named?|called|known as|formerly|calls? (?:him|her|it|them|you)|(?:the|wake) word|pronounced?)\W+(?:\w+\W+){{0,2}}{own}(?!\w)"
        rf"|[\"“‘']{own}[\"”’']"
        rf"|(?<!\w){own}\W+(?:(?:is|was|as|became|got)\W+)?(?:(?:a|the|his|her|its)\W+)?(?:(?:old|new|first|own)\W+)?(?:(?:nick)?name|(?:re)?named|called|wake word|means|stands for)\b", line)


def _swap(line, former, name, anyway=False):
    """A line of its own page with the new name in it. Where the old one is part of a longer name (Nova Scotia), or may be no name
    (Will at the start of a sentence, where "will" is a word; a Friday), it stays. former: _common()"""
    for old in sorted(former, key=len, reverse=True):
        if not anyway and (former[old] == "day" or _naming(old, line)):
            continue

        def new(m, line=line, old=old):
            before, then = line[:m.start()], line[m.end():]
            after, ahead = re.match(r" (?:(\d)|([^\W_])\w)", then), re.search(r"[\w,] ([^\W\d_])\w+ $", before)
            longer = after and (after[1] or after[2].isupper()) or ahead and ahead[1].isupper()
            word = former[old] and not anyway and re.search(r"(?:^|[.:;!?])\W*$", before) and then[:1] not in ("'", "’")
            return m[0] if m["not"] or longer or word else name
        was, line = line, _rx(old).sub(new, line)
        if line != was and old[-1:] in "sS":        # (Atlas' is Clio's)
            line = re.sub(rf"({re.escape(name)}['’])(?=\s)", r"\1" if name[-1:] in "sS" else r"\1s", line)
    return line


def _own_words(body, former, name):
    """Its own text: not what was looked up, nor code."""
    out, at = "", 0
    for m in [*store.LOOKED.finditer(body), None]:
        code = False
        for line in body[at:m.start() if m else len(body)].splitlines(True):
            code ^= (fence := line.lstrip().startswith(("```", "~~~")))
            out += line if code or fence else _swap(line, former, name)
        if m:
            out, at = out + m[0], m.end()
    return out


def _linked(text, olds, new):
    return re.sub(rf"\[\[(\s*)(?:{'|'.join(map(re.escape, olds))})(?=\s*[\]|#])", rf"[[\g<1>{new}", text) if olds else text


def _marked(text, was, now, page, new):
    """The list a main page keeps has a mark of its lines (store.ref): one that fitted fits again."""
    for a, b in zip(store.LOOKED.finditer(was), store.LOOKED.finditer(now)):
        if a["by"] == "upkeep" and a["ref"] == store.ref(page, store.listed(a[0])):
            text = text.replace(b[0], b[0].replace(f"(ref {a['ref']})", f"(ref {store.ref(new, store.listed(b[0]))})", 1))
    return text


def _points(text):
    """Its lines, those that go on over the next ones in one."""
    lines, at = text.splitlines(), 0
    while at < len(lines):
        end = write.whole(lines, at)
        yield "\n".join(lines[at:end])
        at = end


def _joined(page, there):
    """Both pages on the one: no line of either is lost."""
    from . import arrange
    has = {lately._bare(point)[0] for point in _points(page.body)}
    rest = [line for line in _points(re.sub(r"\A\s*# .*\n?", "", there.body).strip("\n")) if not line.startswith("- ") or lately._bare(line)[0] not in has]
    said = str(there.front.get("summary") or "")
    both = [str(w) for p in (page, there) for v in [p.front.get("also") or []] for w in (v if isinstance(v, list) else [v])]
    front = {**page.front, **({"also": list(dict.fromkeys(both))} if both else {}), **({"personal": "true"} if there.personal else {})}
    return replace(page, front=front, body="\n".join([page.body.rstrip(), "", f"## {arrange.LOOSE}", "", *([f"- {said}"] if said else []), *rest]) + "\n")


def _rewritten(page, former, name, links, title=True, tells=True):
    """Its page under the new name. title: whether it is called by the name; tells: whether the name before is noted on it. -> the text of the file"""
    from .search import words
    body = links(page.body)
    head = re.search(r"(?m)^# .*$", body)
    if head:
        now = _swap(head[0], former, name, True)
        body = f"{body[:head.start()]}\0{body[head.end():]}"
    elif title:
        now, body = "", f"\0\n\n{body.lstrip()}"
    body = _own_words(body, former, name)
    if head or title:
        body = body.replace("\0", now if now and (not title or _in(name, now)) else f"# {name}", 1)
    summary = page.front.get("summary") or ""
    summary = links(_swap(summary, former, name)) if isinstance(summary, str) else summary
    there = page.front.get("also") or []
    there = there if isinstance(there, list) else [there]
    own, also = words(f"{body} {summary}"), there
    was = f"It was called {' and '.join(former)} until "
    if tells:
        also = list(dict.fromkeys([*(w for n in (*former, name) for w in n.lower().split() if words(w) and (n != name or words(w)[0] not in own)), *there]))
    if tells and (body != page.body or was not in body):
        body = f"{body.rstrip()}{write._below(replace(page, body=body))}- {write._dated(f'{was}{date.today().isoformat()}.')}"
    front = {**page.front, "summary": summary, **({"also": also} if also else {})}
    if body != page.body or front != page.front:
        front["updated"] = date.today().isoformat()
    # (a head that is written in another way than ours loses nothing: only these lines of it change)
    raw = page.path.read_bytes().decode("utf-8", "replace").lstrip("\ufeff").replace("\r\n", "\n")
    lines = raw[4:].partition("\n---\n")[0].split("\n") if page.front else []
    for key in ("summary", "updated", "also", "personal"):
        if key in front and front[key] != page.front.get(key):
            at = next((i for i, x in enumerate(lines) if x.startswith(f"{key}:")), len(lines))
            lines[at:at + 1] = [f"{key}: [{', '.join(front[key])}]" if isinstance(front[key], list) else f"{key}: {front[key]}"]
    return "---\n" + "\n".join(lines) + "\n---\n" + body.strip("\n") + "\n"


# ---------- all that names it ----------
def _records(olds, new, here, former, name):
    """{path: text} of the records that name a page. here: (its text before, and now)."""
    one, out = lambda some: list(dict.fromkeys(new if p in olds else p for p in some)), {}

    def group(g):
        less = lambda x: {**x, **{k: one(x[k]) for k in ("pages", "not") if isinstance(x.get(k), list)}}
        return {**less(g), **({"theirs": less(g["theirs"])} if isinstance(g.get("theirs"), dict) else {})}

    def link(x):
        pair = sorted(one(map(str, x["pages"])))
        return {**x, "pages": pair} if len(pair) == 2 else None     # (between its two pages that became one)

    def question(c):
        # (an answer that only its page gave, in words that are changed there)
        wants = c["expect"] if isinstance(c["expect"], list) else [c["expect"]]
        now = [_swap(e, former, name, True) if e.lower() in here[0].lower() and e.lower() not in here[1].lower() else e for e in map(str, wants)]
        now = now if c.get("by") == "upkeep" else list(dict.fromkeys([*wants, *now]))           # (it may stand on another page as well)
        return {**c, **({"page": new} if c.get("page") in olds else {}), **({"expect": now if len(now) > 1 or isinstance(c["expect"], list) else now[0]} if now != wants else {})}
    for file, of in (("groups.jsonl", group), ("links.jsonl", link), ("checks.jsonl", question)):
        path = store.home() / file
        was = path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []
        now = []
        for line in was:
            try:
                x = json.loads(line)
                y = of(x)
                now += [line] if y == x else [json.dumps(y, ensure_ascii=False)] if y else []
            except (ValueError, KeyError, TypeError, AttributeError):       # (a damaged line stays as it is)
                now.append(line)
        if now != was:
            out[path] = "".join(line + "\n" for line in now)
    return out


def _notes(olds, new):
    """What is noted beside the pages by their names. (What is done twice here changes nothing more.)"""
    for file in ("used.jsonl", "account.jsonl"):
        path = settings.folder() / file
        was = path.read_text(encoding="utf-8", errors="replace").splitlines(True) if path.exists() else []
        now = []
        for line in was:
            try:
                x = json.loads(line)
                there = x["pages"]
                line = json.dumps({**x, "pages": list(dict.fromkeys(new if p in olds else p for p in there))}, ensure_ascii=False) + "\n" if olds & {*there} else line
            except (ValueError, KeyError, TypeError):
                pass
            now.append(line)
        if now != was:
            write.put(path, "".join(now))


def _follow(name, left, page, no):
    """All of it. -> (the name of its page or "", how many other pages changed)"""
    from . import tend
    if not left:
        own = _find(store.pages(), name, left, page, no)
        return own.path.stem if own else "", 0
    with write.lock(1):
        pages = store.pages()
        own, plug = _find(pages, name, left, page, no), pages.get(PLUG)
        plug = plug if plug and plug.type == "system" and plug is not own else None
        if not own and not plug:
            return "", 0
        former, changed, olds, new, twin, bodies, here = _common(left, pages), {}, set(), "", None, {}, ["", ""]
        if own:
            new, twin = _target(pages, own, name, left)
            new = own.id if new.lower() == own.path.stem.lower() else new
            olds = {own.id, own.path.stem, *(s for n in left for s in _spots(n))} - {new, *(n for n, p in pages.items() if p is not own)}
        links = lambda text: _linked(text, olds, new)
        for p in filter(None, (own, plug)):
            whole = _joined(p, twin) if p is own and twin else p
            text = _rewritten(whole, former, name, links, p is own, p is own or not own)
            body, at = store.split_front(text)[1], p.path.with_name(f"{new}.md") if p is own and new != own.id else p.path
            here = [here[0] + whole.body, here[1] + body]
            if at != p.path or text != p.path.read_bytes().decode("utf-8", "replace"):
                changed[at], bodies[p.id] = text, (p.body, body)
            if at != p.path:
                changed[p.path] = None
        for p in pages.values():
            raw = "" if p is own or p is plug or p is twin else p.path.read_bytes().decode("utf-8", "replace")
            if raw and (text := links(raw)) != raw:
                body = links(p.body)
                changed[p.path] = text = _marked(text, p.body, body, p.id, p.id)
                bodies[p.id] = (p.body, store.split_front(text)[1])
        others = len({*bodies} - {own and own.id})
        changed |= _records(olds, new, here, former, name)
        if changed:
            _signed({n: p for n, p in pages.items() if n in bodies or p is twin}, own, new, lambda p, line: links(_swap(line, former, name) if p is own or p is plug else line))
        # (what is beside the pages first, for it is in no history: after a stop here all of it is done once more, and comes out the same)
        tend.renamed(olds, new, bodies)
        _notes(olds, new)
        if changed:
            write.save(changed, "brain", f"{new or PLUG}: another name, the page and what leads to it went along")
    return new.rpartition("/")[2], others


def _signed(pages, own, new, now):
    """Where a line is from is known by its words and its page (lately.key): once more, for those it has now."""
    kept = lately.receipts()
    for p in pages.values():
        for _, line, _ in lately._lines(p):
            x, its = kept.get(lately.key(p.id, line)), new if p is own else p.id
            if x and (k := lately.key(its, now(p, line))) not in kept:
                kept[k] = x
                settings.note(json.dumps({**x, "k": k, "page": its}), "receipts.jsonl")


# ---------- for the AI that reads (feed.py) ----------
def _stands(pages):
    """(what was noted, the name of the page on the assistant or "")"""
    at = _read(FILE)
    page = next((n for n in (at.get("page"), PLUG) if n in pages and pages[n].type == "system"), "") if _valid(at.get("name")) else ""
    return at, page


def told(pages):
    """What the reader is told of the names, or nothing."""
    at, page = _stands(pages)
    was = _names(at.get("was"))
    return f"THEIR ASSISTANT is called {at['name']}" + (f", and was called {' and '.join(was)} before. Both are the same one, unless they plainly speak of somebody or something else of that name" if was else "") \
        + f". How they want it to be stands on the page {page}: what is new on that goes there, under whichever name they call it, and it gets no other page." if page else ""


def lead(answer, pages):
    """What the reader put on a page of a name before goes to the one there is. A new page called so is one on the assistant when its
    words name it as it is called now; else it is on something else of that name."""
    at, page = _stands(pages)
    olds = {s for n in _names(at.get("was")) for s in _spots(n)} - {*pages} if page else set()
    some = lambda k: [x for x in answer[k] if isinstance(x, dict)] if isinstance(answer.get(k), list) else []
    one = lambda p: page if isinstance(p, str) and p.strip("[] ").removesuffix(".md") in olds else p
    if not olds:
        return
    for x in (x for k in ("facts", "corrections") for x in some(k)):
        x["page"] = one(x.get("page"))
    for x in (x for k in ("groups", "links") for x in some(k)):
        x.update({k: list(map(one, x[k])) for k in ("pages", "not") if isinstance(x.get(k), list)})
    for x in some("new_pages"):
        facts = [f for f in x["facts"] if isinstance(f, dict)] if isinstance(x.get("facts"), list) else []
        if write.slug(x.get("title") or "") in olds and x.get("type") not in ("person", "organisation") and _in(at["name"], " ".join(map(str, (x.get("title"), x.get("summary"), *(f.get("fact") for f in facts))))):
            answer["new_pages"] = [y for y in answer["new_pages"] if y is not x]
            answer["facts"] = [*some("facts"), *({**f, "page": page} for f in facts)]
