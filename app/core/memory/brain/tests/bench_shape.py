"""How the brain shapes itself over eight months of a made-up life, with the AI that is set: new themes come up, and one
grows until it is two. What belongs together is known here. Run by hand: python app/core/memory/brain/tests/bench_shape.py [seed] [wrong]
With "wrong" everything is there from the start, in groups that are wrong: two themes in one, one theme cut in two, and one
of pages that have nothing to do with each other."""
import os
import random
import sys
import tempfile
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(tmp.name) / "Brain"), str(Path(tmp.name) / "set")
from brain import measure, shape, start, store, worker, write  # noqa: E402

# theme: [(month it comes up, kind, page, what it is about)]
LIFE = {
    "boat": [(1, "project", "Boat repair", "Repairing the old sailing boat Mira"), (1, "person", "Jonas Keller", "Owns the barn where the mast lies"), (1, "topic", "Marine engines", "Which small diesel fits a 7 metre hull"),
             (2, "organisation", "Segel Meier", "Sailmaker in Thun, made the quote"), (3, "topic", "Mooring places", "Berths on the lake and what they cost")],
    "health": [(1, "me", "Knee", "The torn meniscus and the training after it"), (1, "person", "Dr. Lindt", "Orthopaedic surgeon"), (2, "topic", "Protein powders", "Which one, and how much a day"), (4, "me", "Sleep", "Waking at four, and what helped")],
    "bread": [(1, "topic", "Sourdough", "Flour, times and temperatures that worked"), (1, "topic", "Ovens", "Steam ovens compared"), (2, "organisation", "Mühle Graf", "The mill the flour comes from")],
    "move": [(3, "project", "Move to Lisbon", "Leaving Bern for Lisbon next autumn"), (3, "topic", "Lisbon flats", "Areas, rents and what was visited"), (4, "person", "Teresa Alves", "Letting agent"), (4, "topic", "Shipping furniture", "Firms and prices for one lorry"),
             (5, "me", "Portuguese", "Lessons, level and the exam")],
    "job": [(5, "me", "Job hunt", "Applications, interviews and what they pay"), (5, "organisation", "Navigraf", "Maps start-up that made an offer"), (6, "person", "Ines Prado", "Head of design there"), (6, "topic", "Salary talks", "What to ask for and how")],
    "boat club": [(5, "project", "Regatta 2027", "Organising the club's autumn race"), (5, "organisation", "Yacht Club Spiez", "The sailing club, its board and rules"), (6, "person", "Nora Feld", "Race officer"), (6, "topic", "Race rules", "Starts, protests and marks")]}


def together(groups):
    return {frozenset(x) for g in groups for x in combinations(sorted(g), 2)}


def main():
    rnd, said = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1), []
    start.start()
    began = set(shape.living(store.pages()))
    calls = 0

    def ask(system, text):
        nonlocal calls
        calls += 1
        return worker.ask(system, text)

    truth, wrong = {}, "wrong" in sys.argv
    for month in range(1, 9):
        for theme, pages in LIFE.items():
            for when, kind, title, about in pages:
                if (1 if wrong else when) == month:
                    near = [p for p in truth.get(theme, []) if rnd.random() < 0.4]
                    write.create(kind, title, about, [f"See [[{p}]]." for p in near[:2]] or ["Noted."], "made up", "a talk")
                    truth.setdefault(theme, set()).add(write.slug(title))
        if wrong and month == 1:
            of = lambda *themes: set().union(*(truth[t] for t in themes))
            boat = sorted(truth["boat"])
            shape.save({"Life changes": {"about": "The move and the job", "pages": of("move", "job"), "finds": False}, "Boat work": {"about": "The boat", "pages": set(boat[:2]), "finds": False},
                        "Boat things": {"about": "More of the boat", "pages": set(boat[2:]), "finds": False}, "Various": {"about": "Several pages", "pages": {"sourdough", "knee", "race-rules", "ovens"}, "finds": False}}, "wrong on purpose")
        there = sorted(set().union(*truth.values()))
        for _ in range(12):         # (conversations in a month that were about more than one page)
            theme = truth[rnd.choice(sorted(truth))]
            use = set(rnd.sample(sorted(theme), min(len(theme), rnd.randint(2, 4))))
            measure.used(use | {rnd.choice(there)} if rnd.random() < 0.25 else use, f"talk {rnd.random()}")
        did = []
        for _ in range(3):
            did += shape.night(ask, lambda x: None)
        now = store.groups(store.pages())
        want, have = together(truth.values()), together(g["pages"] - began for g in now.values())
        right = len(want & have)
        print(f"month {month}: {len(there)} pages, {len(now)} groups; of what belongs together {right / len(want):.0%} is, of what is together {right / max(1, len(have)):.0%} belongs. {'; '.join(did) or 'nothing changed'}")
        said.append(right)
    print(f"{calls} calls to the AI")
    for above, name in store.nested(now):
        print("  " * (len(above) + 1) + f"{name}: {', '.join(sorted(now[name]['pages']))}")


if __name__ == "__main__":
    main()
