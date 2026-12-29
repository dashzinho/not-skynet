"""How well the brain arranges its pages with the AI that is set, on made-up ones: lists of several things, mixed
up. Run by hand (it asks a real AI): python app/core/memory/brain/tests/bench_arrange.py"""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(tmp.name) / "Brain"), str(Path(tmp.name) / "set")
from brain import arrange, start, store, worker, write  # noqa: E402

LISTS = {("projects", "boat", "Boat repair"): {
    "engine": ["The engine is a Yanmar from 1994.", "The engine cost CHF 900.", "New oil filter in the engine.", "The engine was cooled with sea water, now with fresh water.", "Diesel is kept in the shed, for the engine."],
    "sails": ["The sails are from Segel Meier.", "The second quote for the sails was CHF 1450.", "The big sail has a tear near the top.", "Sails are washed by hand only.", "The spare sails lie in the attic."],
    "hull": ["The hull has two coats of blue paint.", "A crack in the hull was filled in May.", "The hull is 7.2 metres long.", "Sanding the hull took four days.", "The hull needs new paint every three years."]},
    ("me", "garden", "Garden"): {
    "tomates": ["Les tomates sont semées en mars.", "Les tomates cerises donnent le plus.", "Pas de tomates près des pommes de terre.", "Arroser les tomates le matin.", "Les tomates ont eu le mildiou en 2025."],
    "outils": ["Les outils sont dans la cabane.", "Le sécateur est l'outil le plus cher.", "Huiler les outils avant l'hiver.", "La bêche a été prêtée à un voisin.", "Outils à acheter: une fourche.", "Les petits outils sont dans un seau.", "Trois outils viennent du grand-père."]}}


def main():
    start.start()
    rnd, sort, made = random.Random(3), {}, {}
    for (folder, name, title), kinds in LISTS.items():
        lines = [(line, kind) for kind, of in kinds.items() for line in of]
        rnd.shuffle(lines)
        sort.update({line: (name, kind) for line, kind in lines})
        made[store.home() / folder / f"{name}.md"] = write.render({"type": store.FOLDERS[folder], "summary": title, "updated": "2026-10-01", "from": ["made up"]}, f"# {title}\n\n" + "\n".join(f"- {line} (2026-08-01)" for line, _ in lines))
    with write.lock():
        write.save(made, "brain", "made up")
    calls, began = 0, time.time()

    def ask(system, text):
        nonlocal calls
        calls += 1
        return worker.ask(system, text)
    arrange.night(ask, most=20)
    arrange.night(ask, most=20)
    pages, where = store.pages(), {}
    for p in pages.values():
        for under, _, _, text in arrange.placed(p.body):
            where[text[2:-13]] = (p.id, under[0][1].lower() if under else "")
    right = [x for x, (_, kind) in sort.items() if where[x][1] and (kind[:4] in where[x][1])]
    wrong = [(x, where[x][1]) for x, (_, kind) in sort.items() if where[x][1] and kind[:4] not in where[x][1]]
    print(f"\n{len(right)} of {len(sort)} lines under the right heading, {len(wrong)} under another, {len(sort) - len(right) - len(wrong)} left without; {calls} calls, {time.time() - began:.0f} s")
    for x in wrong:
        print("  another:", x)
    if "-v" in sys.argv:
        print(pages["boat"].body, pages["garden"].body)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
