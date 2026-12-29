"""Whether a page that is full gets pages for its parts, with the AI that is set. Made up. python app/core/memory/brain/tests/bench_grow.py"""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(tmp.name) / "Brain"), str(Path(tmp.name) / "set")
from brain import feed, shape, start, store, write  # noqa: E402

PARTS = {"Engine": "The engine part {n} was cleaned and costs {n}5 francs to replace at the yard", "Sails": "Sail number {n} has a tear of {n} cm that has to be sewn before the season", "Hull": "Plank {n} of the hull was sanded and got a coat of blue paint"}
SAID = [["I bought a new impeller for the boat's engine today, 48 francs at the yard. The engine also needs 1.8 litres of oil, 15W-40.", "Noted."],
        ["The boat's engine started at the first go today. The mechanic Paul Huber says the injector should be changed every 500 hours.", "Good to know."],
        ["Correction: hull plank 7 is not blue, I painted it white.", "All right."]]


def main():
    start.start()
    write.create("me", "Boat", "The old sailing boat", ["Named Mira."], "made up", "a talk", personal=True)
    page = store.pages()["boat"]
    body = "# Boat\n\n" + "\n\n".join(f"## {h}\n\n" + "\n".join(f"- {t.format(n=n)}. (2026-08-{n:02})" for n in range(1, 29)) for h, t in PARTS.items()) + "\n"
    with write.lock():
        write.save({page.path: write.render(page.front, body)}, "brain", "made up")
    write.create("topic", "Lake", "Where the boat lies", ["See [[boat]]."], "made up", "a talk")
    shape.save({"Sailing": {"about": "The boat and the lake", "pages": {"boat", "lake"}, "finds": False}}, "made up")
    old = store.pages()["boat"].body
    print("full:", feed.full(store.pages()["boat"]), len(old), "characters")
    for n, (they, ai) in enumerate(SAID):
        at = time.time() - 3600 + n * 60
        wrote, out = feed.learn("claude-code", [{"who": "person", "text": they, "at": at}, {"who": "ai", "text": ai, "at": at + 1}], "")
        print(n + 1, wrote, "left out", out)
    pages = store.pages()
    gone = [line for line in old.splitlines() if line not in pages["boat"].body.splitlines()]
    print("lines of the old page that changed:", gone)
    print("new on it:", [line for line in pages["boat"].body.splitlines() if line not in old.splitlines()])
    for name in sorted(pages.keys() - {"boat", "lake"}):
        if pages[name].type not in ("log",) and pages[name].front.get("from") != ["the start"]:
            print("PAGE", name, pages[name].front.get("type"), "personal", pages[name].front.get("personal"), "\n" + pages[name].body)
    print({n: sorted(g["pages"]) for n, g in store.groups(pages).items()}, store.problems(pages))


if __name__ == "__main__":
    main()
