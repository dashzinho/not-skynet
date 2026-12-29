"""How the person sees it. Their word on a group decides, and the way they speak of their things makes groups too.

There are two ways pages belong together. A group of one subject shows in what comes up together (shape.py). A view lies
across those: pages that are the same sort of thing to the person, whatever they are about. A page stays in the group of
its subject and is in the view as well; there is one page, and both only name it.

A view comes from their own words, or an AI proposes one. Either way it is on trial: when they do not speak of it again,
and its pages do not come up together more than chance would make them, it goes. What they ask for stays until they say
otherwise: a line in groups.jsonl then holds "theirs", the name and the pages that are not to be changed at night. A name
they only use ("word" in the view) is not changed for another by an AI either. What an AI may give a group they named is
the line that says what its pages have in common, where there is none yet (about)."""
import json
import random
from datetime import date, timedelta

from . import checks, measure, shape, store, tend, write
from .search import words

TRIAL, REST = 45, 180   # days a view has to show that it is one, and that one which did may lie unused
OPEN = 3                # views on trial at a time, of those an AI proposed
AGAIN = 7               # days after which it is noted anew that one is in use
NO_LINE = "What they call "         # how the line on a group begins that they named, until something says what its pages have in common


def _day(text):
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return date.min


def _named(name, groups):
    """The group that is called so, also in the plural or with a capital."""
    want = sorted(words(name))
    return next((n for n in groups if n.lower() == name.lower()), None) or next((n for n in groups if want and sorted(words(n)) == want), None)


def alike(a, b):
    return len(a & b) > len(a | b) / 2


def _bare(groups, page, but=()):
    """Takes a page out of the groups of a subject it is in. The newest word counts, so what was said of it before goes too."""
    for n, g in list(groups.items()):
        if n in but or "view" in g or page not in g["pages"]:
            continue
        said = g.get("theirs")
        groups[n] = {**g, "pages": g["pages"] - {page}, **({"theirs": {**said, "pages": said["pages"] - {page}}} if said else {})}


def heard(said, day):
    """What they said of their groups, proven by the reader: [{"group", "instead_of", "pages", "not", "gone", "wish", "quote"}]
    -> the names of the groups that are others now"""
    done = []
    for x in said[:6]:
        everything = store.pages()
        pages, was = shape.living(everything), store.groups(everything)
        name, after = _after(x, pages, dict(was), day) or ("", was)
        after = {n: g for n, g in after.items() if len(g["pages"]) > 1}
        if after == was:
            continue
        after = _found(name, was, after, everything)
        shape.save(after, name, was, views=True, mark=shape.SAID if x.get("wish") is True else shape.MARK)
        new = {n: g["pages"] for n, g in after.items() if n not in was}
        for n, own in new.items():      # (their word brings back what was not to be made again)
            tend.again(n, own)
        for n, g in was.items():        # (and what goes by it, and is not only called something else, is not made again)
            if n not in after and not any(alike(g["pages"], own) for own in new.values()):
                stays = any(alike(g["pages"], s["pages"]) for s in shape.subjects(after).values())
                tend.never("view" if stays else "made", sorted(g["pages"]))
                if x.get("gone") is True:
                    tend.never("names", tend.key(n))
                for p in {*g.get("theirs", {}).get("not", ()), *(_ids(x, "not", pages) if n == name else ())}:
                    tend.never("apart", [p, tend.key(n)])
        done.append(name)
    return done


def _found(name, was, groups, everything):
    """With its name as a word to find its pages by, if that puts no answer lower."""
    if name not in groups or groups[name]["finds"]:
        return groups
    finds = {**groups, name: {**groups[name], "finds": True}}
    return finds if shape.findable(was, finds, everything, checks.load()) else groups


def _ids(x, k, pages):
    return {p for p in (write.slug(str(v)) for v in (x.get(k) if isinstance(x.get(k), list) else [])) if p in pages}


def _after(x, pages, groups, day):
    """(name, the groups after what they said), or None when it says nothing."""
    try:
        name = write.one_line(str(x.get("group") or ""), 40, "a name")
    except write.Refused:
        return None
    wish, own, out, quote = x.get("wish") is True, _ids(x, "pages", pages), _ids(x, "not", pages), set(words(x["quote"]))
    there, old = _named(name, groups), _named(str(x.get("instead_of") or ""), groups)
    # (the groups that lie in it, by their word: all that is in them is in it)
    under = [n for n in dict.fromkeys(_named(v, groups) for v in x["over"][:8] if isinstance(v, str)) if n and n != there and "view" not in groups[n]] if wish and isinstance(x.get("over"), list) else []
    if under and old and not there and "view" not in groups[old] and old not in under and set(words(name)) and set(words(name)) <= quote:
        groups[name] = groups.pop(old)
        there = name
    if under:
        return _stand_over(name, there, under, own, out, groups, quote)
    plain = {p for p in own if quote & {*words(pages[p].title), *words(p.replace("-", " "))}}      # (what they named themselves)
    if x.get("gone") is True:
        if not wish or not there:
            return None
        del groups[there]
        return there, groups
    called = not there or wish and old == there and name != there      # (they give it a name now, if only another spelling)
    if called:
        if not set(words(name)) or not set(words(name)) <= quote:         # (a name is their word, or it is none)
            return None
        own -= tend.apart(name) - plain
        # (who asks for a group beside one that is much like it wants two)
        same = old or next((n for n, g in groups.items() if "view" in g and (g["pages"] == own if wish else alike(g["pages"], own))), None)
        # (what they do not want, or took back, takes more than the word in passing)
        if not wish and (tend.key(name) in tend.no("names") or same and shape.refused("called", groups[same]["pages"])):
            return None
        if same and (wish or not groups[same].get("theirs", {}).get("name")):
            groups[name] = groups.pop(same)
            there = name
        elif same:
            there = same
        elif len(own) < (2 if wish else 3):
            return None
        else:
            groups[name] = {"about": f"{NO_LINE}{name}", "pages": own, "finds": False, "view": {"since": day, "seen": "", "word": True}}
            there = name
    before = groups[there].get("theirs") or {"name": False, "pages": set(), "not": set()}
    held = (before["not"] | out) - (plain - out)        # (what does not belong, until they name it as something that does)
    own -= held
    g = {**groups[there], "pages": set(groups[there]["pages"])}
    if "view" in g:
        g["pages"] |= own
        g["view"] = {**g["view"], "word": g["view"]["word"] or set(words(there)) <= quote}
        if g["view"]["since"] != day:
            g["view"]["seen"] = max(day, g["view"]["since"], g["view"]["seen"])
    elif not wish:
        return None             # (they only spoke of a subject)
    else:
        own &= plain
        g["pages"] |= own
        around = {n for n in groups if there == n or groups[there]["pages"] < groups[n]["pages"] and "view" not in groups[n]}
        within = {n for n in groups if groups[n]["pages"] < groups[there]["pages"]}
        for p in own - groups[there]["pages"]:
            _bare(groups, p, around | within)
            for n in around - {there}:
                if p not in groups[n].get("theirs", {}).get("not", ()):
                    groups[n] = {**groups[n], "pages": groups[n]["pages"] | {p}}
    if wish:
        g["pages"] -= out
        g["theirs"] = {"name": before["name"] or called or bool(own) and len(plain) < 2, "pages": (before["pages"] | plain) - out, "not": held}
        if not any(g["theirs"].values()):
            del g["theirs"]
    groups[there] = g
    return there, groups


def _stand_over(name, there, under, own, out, groups, quote):
    """(name, the groups with this one over those), or None where that cannot be."""
    if not there and (not set(words(name)) or not set(words(name)) <= quote):
        return None
    said = groups[there].get("theirs") if there else None
    was = groups[there]["pages"] if there else set()
    if any(groups[n]["pages"] >= was | own and was for n in under):        # (it lies in that one itself)
        return None
    pages = was.union(own, *(groups[n]["pages"] for n in under)) - out
    if any(not groups[n]["pages"] < pages for n in under):
        return None
    above = [n for n in groups if there and groups[there]["pages"] < groups[n]["pages"] and "view" not in groups[n]]
    for n in under:         # (the newest word counts: it lies in the one it was put in before no more)
        for m, g in list(groups.items()):
            if m not in (*under, there, *above) and "view" not in g and groups[n]["pages"] < g["pages"] and not g["pages"] >= pages:
                rest, held = g["pages"] - groups[n]["pages"], g.get("theirs")
                groups[m] = {**g, "pages": rest, **({"theirs": {**held, "pages": held["pages"] - groups[n]["pages"]}} if held else {})}
    there = there or name
    said = said or {"name": False, "pages": set(), "not": set()}
    base = {k: v for k, v in groups.get(there, {"about": f"{NO_LINE}{name}", "finds": False}).items() if k != "view"}
    groups[there] = {**base, "pages": pages, "theirs": {"name": True, "pages": (said["pages"] | pages) - out, "not": (said["not"] | out) - own}}
    for m in above:
        groups[m] = {**groups[m], "pages": groups[m]["pages"] | pages}
    return there, groups


# ---------- in the night ----------
def _across(use, own, groups):
    """Whether two pages of a view came up together that share no subject."""
    subjects = [g["pages"] for g in groups.values() if "view" not in g]
    both = sorted(use & own)
    return any(not any(a in g and b in g for g in subjects) for i, a in enumerate(both) for b in both[i + 1:])


def in_use(own, uses, groups, pages):
    """Whether its pages come up together, across the subjects, more often than as many others do that are spoken of as
    much. A stray page is in many conversations, so some always do."""
    count = lambda some: sum(_across(u, some, groups) for u in uses)
    times = {p: sum(p in u for u in uses) for p in pages}
    ranked, hits, rnd = sorted(pages, key=lambda p: (times[p], p)), count(own), random.Random(7)
    if hits < 2:
        return False
    chance = []
    for _ in range(100):
        some = set()
        for p in sorted(own):
            at = ranked.index(p)
            some.add(rnd.choice([q for q in ranked[max(0, at - 6):at + 7] if q not in some | own] or [p]))
        chance.append(count(some))
    return hits > sorted(chance)[96]


def _over(view, today):
    """Whether a view had its time."""
    since, seen = _day(view["since"]), _day(view["seen"])
    return today - seen > timedelta(REST) if view["seen"] else today - since > timedelta(TRIAL)


def night(proposed, today=None):
    """What use says of the views there are, then what the AI proposes. -> what was changed, a line each"""
    today, everything, told = today or date.today(), store.pages(), []
    pages, was = shape.living(everything), store.groups(everything)
    gone, left = [], []         # (views that had their time, and what an AI left behind: it does not go back to that)
    groups, talks = dict(was), measure.uses(shape.living(everything))
    for n, g in was.items():
        if "view" not in g:
            continue
        begins = max(_day(g["view"]["since"]), _day(g["view"]["seen"]))
        if today - begins >= timedelta(AGAIN) and in_use(g["pages"], [u for at, u in talks if date.fromtimestamp(at) > begins], was, pages):
            groups[n] = {**g, "view": {**g["view"], "seen": today.isoformat()}}
        elif _over(g["view"], today) and not g.get("theirs") and not shape.refused("dropped", g["pages"]):
            del groups[n]
            gone.append(n)
            told.append(f"no more {n}: it was not used")
    for change in shape.given(proposed, {n: g for n, g in groups.items() if "view" in g}, pages)[:2]:
        # (their view of every project only gains: projects.py would put back the next night what goes here)
        every = _named(store.ALL, {n: g for n, g in groups.items() if "view" in g})
        if every in change["out"] and any(p in pages and pages[p].type == "project" for p in groups[every]["pages"] - set().union(*(g["pages"] for g in change["in"] if g["name"] == every))):
            continue
        new = _better(change, groups, today)
        if new and shape.findable(groups, new, everything, checks.load()):
            for g in change["in"]:
                new = _found(g["name"], groups, new, everything)
            left += [_mark(n, groups[n]) for n in change["out"]]
            groups = new
            told.append(" and ".join(g["name"] for g in change["in"]) + (f" instead of {', '.join(change['out'])}" if change["out"] else ""))
    if groups != was:
        shape.save(groups, "; ".join(told) or "a view", was, views=True, mark=shape.MARK if told else "in use: ")
        for n in gone:
            tend.never("view", sorted(was[n]["pages"]))
        for mark in left:
            tend._note("views", mark, True)
    return told


def about(lines):
    """What an AI says the pages of a group have in common, where nothing says it yet (NO_LINE): [{"group", "about"}].
    The name they gave it stays and so do its pages, a line there is is never changed this way, and each group gets
    one once: where they took it back, it is not written again. -> the names of the groups that have one now"""
    everything = store.pages()
    was, done = store.groups(everything), tend._state().get("about", {})
    groups = dict(was)
    for x in lines[:shape.MOST] if isinstance(lines, list) else []:
        try:
            name, line = x["group"], write.one_line(x["about"], 150, "what it is about")
        except (KeyError, TypeError, write.Refused):
            continue
        if isinstance(name, str) and name in groups and groups[name]["about"].startswith(NO_LINE) and not line.startswith(NO_LINE) and tend.key(name) not in done:
            groups[name] = {**groups[name], "about": line}
    names = [n for n in groups if groups[n] != was[n]]
    if not names or not shape.findable(was, groups, everything, checks.load()):
        return []
    shape.save(groups, f"what {' and '.join(names)} {'are' if len(names) > 1 else 'is'} about", was, views=True)
    for n in names:
        tend._note("about", tend.key(n), True)
    return names


def _mark(name, g):
    return tend._mark(json.dumps([name.lower(), sorted(g["pages"])]))


def _better(change, groups, today):
    """The groups after what the AI proposes for the views, or None when it may not be."""
    left, every = {n: g for n, g in groups.items() if n not in change["out"]}, [g["pages"] for g in shape.subjects(groups).values()]
    views, tops = {n: g for n, g in groups.items() if "view" in g}, [s for s in every if not any(s < t for t in every)]
    if not change["in"] or any(g["name"].lower() in map(str.lower, left) for g in change["in"]) or shape.refused_change(change, views, ("made", "view")):
        return None
    for n in change["out"]:         # (it goes on in another one, or it does not go)
        old, said = groups[n], groups[n].get("theirs") or {"name": False, "pages": set(), "not": set()}
        new = max(change["in"], key=lambda g: len(g["pages"] & old["pages"]))
        named = new["name"] != n and (said["name"] or old["view"]["word"])
        if named or "view" in new or not alike(new["pages"], old["pages"]) or said["pages"] - new["pages"] or said["not"] & new["pages"]:
            return None
        new.update({"view": old["view"], "finds": old["finds"] and new["name"] == n, **({"theirs": said} if "theirs" in old else {})})
    if any(_mark(g["name"], g) in tend._state().get("views", {}) or n == g["name"] and v["pages"] == g["pages"] for g in change["in"] for n, v in views.items()):
        return None                 # (as it is, or as it was before an AI made it better)
    there = [*every, *(g["pages"] for n, g in left.items() if "view" in g)]
    for g in sorted(change["in"], key=lambda g: "view" not in g):
        own = g["pages"]
        if "view" not in g:
            inside = any(own < v for v in [*there[len(every):], *(x["pages"] for x in change["in"])])
            spread = sum(1 for s in tops if s & own) + len(own - set().union(*tops))
            if len(own) < (2 if inside else 3) or spread < 2 or any(alike(own, p) for p in there):
                return None
            g["view"] = {"since": today.isoformat(), "seen": "", "word": False}
        there.append(own)
        left[g["name"]] = {"finds": False, **{k: v for k, v in g.items() if k != "name"}}
    waiting = lambda some: sum("view" in g and not g["view"]["seen"] and not g.get("theirs") for g in some.values())
    return left if waiting(left) <= max(OPEN, waiting(groups)) else None
