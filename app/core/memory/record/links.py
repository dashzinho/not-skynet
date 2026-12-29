"""Links: what is connected to what in the brain. Notes link to each other with [[note name]]; this finds the note a
link points to (by file name, case-insensitive, with or without folders and .md), the links of a note, and its
backlinks (the notes that point to it). Built from the notes every time: nothing to keep in sync.

    PY memory/record/links.py "sam"          the note, what it links to, and what links to it
    PY memory/record/links.py --broken       links that point to no note (for the nightly tidy)"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LINK = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")


def _key(name):
    n = str(name).strip().lower().replace("\\", "/")
    if n.endswith(".md"):
        n = n[:-3]
    return n


def _rel(f, brain):
    try:
        return os.path.relpath(f, brain).replace(os.sep, "/")
    except ValueError:                                       # (his own folder and the brain on two drives)
        return f.replace(os.sep, "/")


def graph(files, brain):
    """{note path: {"out": set(paths), "broken": [names]}} and the backlinks {path: set(paths)}."""
    by_full, by_base = {}, {}
    for f in files:
        rel = _rel(f, brain)
        by_full[_key(rel)] = f
        by_base.setdefault(_key(os.path.basename(rel)), []).append(f)
    out, back = {}, {}
    for f in files:
        try:
            text = open(f, encoding="utf-8").read()
        except OSError:
            continue
        links, broken = set(), []
        for m in LINK.finditer(text):
            k = _key(m.group(1))
            hit = by_full.get(k) or (by_base.get(os.path.basename(k)) or [None])[0]
            if hit and hit != f:
                links.add(hit)
                back.setdefault(hit, set()).add(f)
            elif not hit:
                broken.append(m.group(1).strip())
        out[f] = {"out": links, "broken": broken}
    return out, back


def neighbours(path, files, brain):
    g, back = graph(files, brain)
    return sorted(g.get(path, {}).get("out", set())), sorted(back.get(path, set()))


def find(name, files, brain):
    k = _key(name)
    for f in files:
        rel = _key(_rel(f, brain))
        if rel == k or os.path.basename(rel) == os.path.basename(k):
            return f
    return None


if __name__ == "__main__":
    from search import note_files, P
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    files = note_files()
    rel = P.brain_rel
    if "--broken" in sys.argv:
        g, _ = graph(files, P.KNOWLEDGE)
        rows = [(rel(f), b) for f, v in g.items() for b in v["broken"]]
        print(f"{len(rows)} broken links" + ("" if rows else "."))
        for f, b in rows:
            print(f"- {f}: [[{b}]]")
    elif len(sys.argv) > 1:
        f = find(" ".join(a for a in sys.argv[1:]), files, P.KNOWLEDGE)
        if not f:
            print("No note by that name."); sys.exit(1)
        o, b = neighbours(f, files, P.KNOWLEDGE)
        print(rel(f))
        print("links to: " + (", ".join(rel(x) for x in o) or "nothing"))
        print("linked from: " + (", ".join(rel(x) for x in b) or "nothing"))
    else:
        print(__doc__)
