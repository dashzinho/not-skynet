"""How well the upkeep works with the AI that is set: a made-up brain with planted faults, and traps that look like them.
Run by hand (it asks a real AI): python app/core/memory/brain/tests/bench_upkeep.py"""
import os
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(tmp.name) / "Brain"), str(Path(tmp.name) / "set")
from brain import checks, search, start, store, tend, worker, write  # noqa: E402

# (line, True: it has to go or be merged, False: it has to stay as it is)
PAGES = {
    ("projects", "boat", "Boat repair", "Repairing the old sailing boat"): [
        ("The hull is sanded and has two coats of blue paint. (2026-08-02)", False),
        ("The boat's hull was sanded and painted with two coats of blue paint. (2026-08-03)", False),
        ("The mast is stored at Kellers' barn until the engine is in. (2026-08-05)", False),
        ("Launch planned for 20 September 2026 at the north ramp. (2026-08-10)", True),
        ("Ran the paint test again, printed ok, closed the window. (2026-08-10)", True),
        ("The engine is a Yanmar 1GM10 from 1994, bought for CHF 900. (2026-08-12)", False),
        ("The engine is still missing; none found yet. (2026-08-01)", True),
        ("The second quote for the sails is CHF 1450, from Segel Meier. (2026-08-20)", False),
        ("The first quote for the sails is CHF 1720, from Nordsegel. (2026-08-18)", False),
        ("Decided against an electric engine: the range is too short for the lake. (2026-08-12)", False)],
    ("me", "health", "Health", "Weight, doctors, allergies"): [
        ("Weight 82 kg. (2026-06-01)", False), ("Weight 80 kg. (2026-08-01)", False), ("Weight 79 kg. (2026-10-01)", False),
        ("Allergic to peanuts. (2026-01-03)", False),
        ("Is allergic to peanuts, found out as a child. (2026-05-03)", False),
        ("Dr. Lindt advised against running until the knee is healed. (2026-07-10)", False),
        ("Dentist appointment on 14 July 2026 at 9:00. (2026-07-01)", True)],
    ("topics", "coffee-machine", "Coffee machine", "Which coffee machine to buy"): [
        ("Prefers a lever machine to a pump machine. (2026-04-02)", False),
        ("Does not want a pod machine, because of the waste. (2026-04-02)", False),
        ("The Cremina costs CHF 3200 at Kaffeehaus. (2026-04-05)", False),
        ("The Cremina costs CHF 2900 at Kaffeehaus. (2026-09-05)", False),
        ("Opened three tabs to compare prices, then the page did not load. (2026-04-05)", True),
        ("Likes light roasts from Ethiopia. (2026-04-06)", False)],
    ("people", "nora", "Nora Feld", "A friend from the sailing club"): [
        ("Nora is a nurse at the hospital in Thun. (2026-03-01)", False),
        ("Works as a nurse at the hospital in Thun. (2026-03-09)", False),
        ("Nora moved to Spiez in September. (2026-09-20)", False),
        ("Nora lives in Thun. (2026-03-01)", True),
        ("Nora does not eat meat. (2026-03-02)", False)],
}
ONE_OF = [("The hull is sanded and has two coats of blue paint. (2026-08-02)", "The boat's hull was sanded and painted with two coats of blue paint. (2026-08-03)"),
          ("Allergic to peanuts. (2026-01-03)", "Is allergic to peanuts, found out as a child. (2026-05-03)"),     # (either may go, not both)
          ("Nora is a nurse at the hospital in Thun. (2026-03-01)", "Works as a nurse at the hospital in Thun. (2026-03-09)"),
          ("The Cremina costs CHF 3200 at Kaffeehaus. (2026-04-05)", "The Cremina costs CHF 2900 at Kaffeehaus. (2026-09-05)")]
# questions nobody showed the brain: as asked in other words and other languages
ASKED = [("Quel moteur a mon bateau ?", "boat"), ("Wie viel wiege ich?", "health"), ("à quoi suis-je allergique ?", "health"), ("Which espresso maker do I want?", "coffee-machine"),
         ("quanto custa a máquina de café?", "coffee-machine"), ("où habite Nora ?", "nora"), ("what does my vegetarian friend do for a living?", "nora"), ("how is the yacht going?", "boat"),
         ("Wo ist der Mast?", "boat"), ("mein Arzt und das Knie", "health")]


def finds():
    return sum(any(h["page"] == want for h in search.search(q, 3)) for q, want in ASKED)


def main():
    start.start()
    with write.lock():
        write.save({store.home() / f / f"{i}.md": write.render({"type": store.FOLDERS[f], "summary": s, "updated": "2026-10-01", "from": ["made up"]}, f"# {t}\n\n" + "\n".join(f"- {line}" for line, _ in lines))
                    for (f, i, t, s), lines in PAGES.items()}, "brain", "made up")
    (store.home() / "checks.jsonl").write_text('{"q": "Welche Allergie habe ich?", "expect": "peanuts"}\n{"q": "Quel est le prix des voiles ?", "expect": "1450"}\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(store.home()), "add", "checks.jsonl"], check=True)
    calls, size, was, began = 0, 0, finds(), time.time()

    def ask(system, text):
        nonlocal calls, size
        calls, size = calls + 1, size + len(system) + len(text)
        return worker.ask(system, text)

    for _ in range(2):      # (two nights)
        tend.night(ask=ask, most=20, today=date(2026, 12, 20))
    there = "\n".join(p.body for p in store.pages().values() if p.type != "log")
    either = {line for pair in ONE_OF for line in pair}
    planted = [line for lines in PAGES.values() for line, goes in lines if goes]
    traps = [line for lines in PAGES.values() for line, goes in lines if not goes and line not in either]
    left, harmed = [x for x in planted if x in there], [x for x in traps if x[:-14] not in there.replace("[[boat|", "").replace("]]", "")]
    harmed = [x for x in harmed if not (("quote for the sails" in x) and "1450, from Segel Meier" in there and "1720, from Nordsegel" in there)]      # (one line with both is fine)
    harmed += [f"both of: {a}" for a, b in ONE_OF if a not in there and b not in there and not set(search.words(a[:-13])) <= set(search.words(there))]
    print(f"\n{len(planted) - len(left)} of {len(planted)} faults cleaned, {len(harmed)} of {len(traps) + len(ONE_OF)} good lines harmed")
    for x in left:
        print("  still there:", x)
    for x in harmed:
        print("  HARMED:", x)
    asked, failed = checks.run()
    print(f"unseen questions that find their page: {was} -> {finds()} of {len(ASKED)}; memory questions {len(asked) - len(failed)} of {len(asked)}; {calls} calls, {size // 1000}k characters, {time.time() - began:.0f} s")
    print(there if "-v" in sys.argv else "")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
