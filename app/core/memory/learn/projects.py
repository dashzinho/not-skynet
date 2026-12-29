"""Every project in one place. A project lies with its subject: the boat they build with the sailing. So no group holds
them all, and this page does: it names each one, and by that is linked with each.

The program keeps the list and no AI has a part in it. It stands on the page as what was looked up does (store.LOOKED),
never as something the person said, and is written anew when there are other projects than before.

Where the person has a word of their own for them all, a view called so (theirs.py), that is kept in step: it gains each
project page it does not hold, and nothing is ever taken out of it or called otherwise here."""
import hashlib
from datetime import date, datetime

from . import computer, shape, store, theirs, write

TITLE = "Every project"
REF = hashlib.sha256(f"{computer.NAME} every project".encode()).hexdigest()[:12]       # (not the look's own: that takes away what it no longer finds)
SUMMARY = "A list the program keeps of every project page. Nothing is said here: each project has its own page."


def view():
    """Their own word for them all, where they have one: a view called so gains each project page that is not in it. It
    only gains. What they put there beside the projects stays, its name and the line on it stay, and a page they said
    is none of them, or took out again, is not put back. It is a change in the groups as any other, so a night makes it
    after it began (conversations.py): undo takes it back with the night. -> the pages that came into it"""
    everything = store.pages()
    was = store.groups(everything)
    name = theirs._named(store.ALL, {n: g for n, g in was.items() if "view" in g})
    if not name:
        return []
    own, no = was[name]["pages"], was[name].get("theirs", {}).get("not", set())
    new = sorted(p for p, page in shape.living(everything).items() if page.type == "project" and p not in own | no and not shape.refused("put", own, p))
    after = new and shape._answering(was, {**was, name: {**was[name], "pages": own | {*new}}}, everything)
    if not after:
        return []
    try:
        shape.save(after, f"{', '.join(new)[:200]} in {name}", was, views=True)
    except write.Busy:      # (another night)
        return []
    return new


def night():
    """-> whether the list was written anew"""
    with write.lock():
        pages = store.pages()
        page = pages.get(store.ALL)
        if page and page.type != "topic":       # (something of theirs is called so: no list is put there)
            return False
        lines = [f"- [[{p.id}]]" for p in sorted(pages.values(), key=lambda p: p.id) if p.type == "project"]
        if lines and computer.PAGE in pages:
            lines.append(f"- What of it is on this computer, and code that no page is about: [[{computer.PAGE}]]")
        own = next((m for m in store.LOOKED.finditer(page.body) if m["ref"] == REF), None) if page else None
        if not lines and not own or own and own[0].split("\n\n", 2)[2].strip() == "\n".join(lines):
            return False
        section = f"## Looked up: {TITLE}\n\nLooked up by {computer.NAME} on {datetime.now():%Y-%m-%d %H:%M}, not said by the person (ref {REF}).\n\n" + "\n".join(lines) + "\n\n" if lines else ""
        if page:
            new = {page.path: write.render(page.front, page.body.replace(own[0], section) if own else write.first(page.body, section))}
        else:
            front = {"type": "topic", "summary": SUMMARY, "updated": date.today().isoformat(), "from": ["the pages"]}
            new = {store.home() / "topics" / f"{store.ALL}.md": write.render(front, f"# Projects\n\n{section}## Known\n")}
        write.save(new, computer.NAME, "Every project on one page")
    return True
