"""Main pages the brain makes by itself: app/core/memory/learn/mains.py. No AI is asked."""
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
from brain import checks, conversations, feed, links, mains, search, settings, shape, store, tend, write  # noqa: E402
from test_framework import Framework  # noqa: E402

PARTS = {"hull": "The hull and its paint", "rig": "Mast and sails", "motor": "The small diesel", "papers": "Berth and insurance"}


class Mains(Framework):
    def setUp(self):
        super().setUp()
        for p, about in PARTS.items():
            self.page(f"topics/{p}.md", "topic", about, about, f"- Belongs to what they do on the water: [[sailing]]. Noted on the {p}. (2026-01-02)")
        self.page("me/plans.md", "me", "What Sam plans", "Plans", "- Thinks of a week in Porto Nova, by train. (2026-01-03)\n- Did not choose a flat for Porto Nova yet. (2026-01-09)")
        self.page("log/2026-01-03.md", "log", "A day", "2026-01-03", "- 10:00 x: Asked what a week in Porto Nova costs")
        self.page("log/2026-01-09.md", "log", "A day", "2026-01-09", "- 10:00 x: Looked at flats in Porto Nova")
        shape.save({"Kestrel": self.group(*PARTS), "Spare time": self.group(*PARTS, "sailing", "plans")}, "t")

    @staticmethod
    def group(*pages):
        return {"about": "What it is", "pages": set(pages), "finds": False}

    def night(self, *titles, abouts=("A boat they look after",) * 2, times=2):
        self.asked, answers = [], iter(abouts)

        def ask(system, text):
            self.asked.append(text)
            number = {n: int(i) for i, n in re.findall(r"(?m)^\[(\d+)\] (.+?), (?:a group|named)", text)}
            about = next(answers, "x")
            return {"main": [{"thing": number[t], "title": t, "about": about} for t in titles if t in number] if len(self.asked) <= times else []}
        return mains.night(ask, lambda line: None)

    def test_a_group_with_no_page_of_its_own_gets_one_that_leads_to_all_of_it(self):
        self.assertEqual(self.night("Kestrel"), ["kestrel"])
        page = store.pages()["kestrel"]
        self.assertEqual((page.title, page.front["summary"], page.main, page.type), ("Kestrel", "A boat they look after", True, "topic"))
        self.assertEqual(sorted(page.ties), sorted([*PARTS, "sailing"]))          # (its parts, and what they all hang on)
        self.assertIn("- It belongs to [[sailing]]", page.body)
        self.assertEqual({n for n, g in store.groups(store.pages()).items() if "kestrel" in g["pages"]}, {"Kestrel", "Spare time"})
        self.assertEqual({p: self.text(p).count("Noted on the") for p in PARTS}, dict.fromkeys(PARTS, 1))          # (no line went anywhere)
        self.assertEqual(self.git("log", "-1", "--format=%an"), tend.BY)
        self.assertEqual([p for p in store.problems(store.pages()) if p.startswith("kestrel")], [])
        # nothing changed: nothing written, and it stands for its group
        head = self.git("rev-parse", "HEAD")
        self.night("Kestrel"), self.assertEqual(mains.refresh(), 0)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertNotIn("] Kestrel", "".join(self.asked))

    def test_a_name_spoken_of_on_several_pages_and_days_gets_one(self):
        self.assertEqual(self.night("Porto Nova", abouts=["A town they think of going to"] * 2), ["porto-nova"])
        self.assertIn("plans: - Did not choose a flat", self.asked[0])
        page = store.pages()["porto-nova"]
        self.assertEqual(page.ties, ["plans"])
        self.assertIn("porto-nova", store.groups(store.pages())["Spare time"]["pages"])
        # what comes on it later is under it, what only names it is not in the way
        self.page("topics/flats.md", "topic", "Flats", "Porto Nova flats", "- Two by the river. (2026-01-10)")
        self.assertEqual(mains.refresh(), 1)
        self.assertEqual(store.pages()["porto-nova"].ties, ["flats", "plans"])

    def test_too_little_is_no_thing(self):
        (self.home / "log/2026-01-09.md").unlink()
        self.assertNotIn("Porto Nova", mains.spoken(store.pages()))       # (two pages)
        self.page("log/2026-01-03.md", "log", "A day", "2026-01-03", "- 10:00 x: Asked what a week in Porto Nova costs")
        self.page("topics/a.md", "topic", "x", "x", "- By Porto Nova. (2026-01-03)")
        self.page("me/plans.md", "me", "x", "Plans", "- A week in Porto Nova. (2026-01-03)")
        self.assertNotIn("Porto Nova", mains.spoken(store.pages()))       # (one day)
        self.page("topics/a.md", "topic", "x", "x", "- By Porto Nova. (2026-01-04)")
        self.assertIn("Porto Nova", mains.spoken(store.pages()))
        self.page("topics/b.md", "topic", "x", "Porto Nova by train", "- Runs daily. (2026-01-04)")
        self.assertNotIn("Porto Nova", mains.spoken(store.pages()))       # (a page is called by it)

    def test_what_was_only_looked_up_makes_no_page(self):
        found = "## Looked up: Towns\n\nLooked up by x on 2026-01-05 10:00, not said by the person (ref 0123456789ab).\n\n- Lago Verde is near. (2026-01-0{})\n\n"
        for i in range(3):
            self.page(f"topics/t{i}.md", "topic", "Towns", f"Towns {i}", found.format(i + 1))
        self.assertNotIn("Lago Verde", mains.spoken(store.pages()))

    def test_only_what_is_said_twice_is_made_and_the_rest_is_not_asked_again_until_there_is_more(self):
        self.assertEqual(self.night("Kestrel", "Porto Nova", times=1), [])
        self.assertEqual(len(self.asked), 2)
        self.night("Kestrel")
        self.assertEqual(self.asked, [])
        for i in range(3):
            self.page(f"topics/n{i}.md", "topic", "x", f"Note {i}", "- Of Porto Nova. (2026-01-11)")
        self.assertEqual(self.night("Porto Nova"), ["porto-nova"])
        self.assertNotIn("Porto", (settings.folder() / "tend.json").read_text(encoding="utf-8"))          # (no name is kept there)

    def test_one_that_is_gone_is_not_made_again(self):
        self.night("Kestrel")
        (self.home / "topics/kestrel.md").unlink()
        self.assertEqual(self.night("Kestrel"), [])
        self.assertNotIn("kestrel", store.pages())

    def test_a_line_that_hides_an_answer_is_not_taken(self):
        write.put(self.home / "checks.jsonl", json.dumps({"q": "What does the insurance cost", "expect": "x"}) + "\n")
        fine = lambda pages, asked: {"q"} if not any("insurance cost" in p.front.get("summary", "") for p in pages.values()) else set()
        with mock.patch.object(tend, "answered", fine):
            self.assertEqual(self.night("Kestrel", abouts=["The insurance cost"] * 2), ["kestrel"])
        self.assertEqual(store.pages()["kestrel"].front["summary"], "All there is on Kestrel.")

    def test_it_says_nothing_that_was_not_shown_and_a_private_part_makes_it_private(self):
        self.page("topics/papers.md", "topic", "Berth", "Papers", "- Paid. (2026-01-02)")
        path = self.home / "topics/papers.md"
        path.write_text(path.read_text(encoding="utf-8").replace("---\n#", "personal: true\n---\n#", 1), encoding="utf-8")
        self.assertTrue(store.pages()["papers"].personal)
        self.night("Kestrel", abouts=["A boat worth 48000"] * 2)
        page = store.pages()["kestrel"]
        self.assertEqual((page.personal, page.front["summary"]), (True, "All there is on Kestrel."))

    def test_the_list_follows_the_pages_and_what_is_said_on_it_stays(self):
        self.night("Kestrel")
        write.remember("Sam calls her Kes.", "kestrel", "x", "a test", True)
        (self.home / "topics/motor.md").unlink()
        groups = store.groups(store.pages())
        shape.save({"Our boat": groups["Kestrel"], "Spare time": groups["Spare time"]}, "called otherwise", views=True)
        self.night()
        self.assertEqual((mains.refresh(), mains.refresh()), (1, 0))
        page = store.pages()["kestrel"]
        self.assertEqual(sorted(page.ties), ["hull", "papers", "rig", "sailing"])
        self.assertIn("Sam calls her Kes.", page.body)
        self.assertNotIn("] Our boat", "".join(self.asked))         # (it stands for that group under any name)
        self.assertEqual(len([p for p in store.pages().values() if p.main]), 1)

    def test_the_list_is_no_proof_and_an_empty_one_is_not_put_in_order(self):
        self.night("Kestrel")
        pages = store.pages()
        self.assertEqual([u for u in shape.evidence(pages) if "kestrel" in u], [])
        self.assertNotIn("kestrel", [p.id for p in tend.due(pages, tend._state())])
        self.assertIn("- kestrel (topic)", feed.known([], "")[1])
        asked = []
        links.night(lambda system, text: asked.append(text) or {"links": []}, lambda line: None)
        self.assertNotIn("kestrel (topic, Kestrel, Spare time, linked to nothing)", asked[0])
        write.remember("Sam calls her Kes.", "kestrel", "x", "a test", True)
        self.assertIn("kestrel", [p.id for p in tend.due(store.pages(), tend._state())])

    def test_it_does_not_come_back_under_another_name_and_is_not_made_twice(self):
        self.night("Kestrel")
        self.assertTrue(settings.read("tend.json", {})["mains"])
        (self.home / "topics/kestrel.md").unlink()
        for name in ("Our boat", "Kestrel 22"):
            shape.save({name: self.group(*PARTS)}, "t", views=True)
            self.assertEqual(self.night(name), [], name)
        for i in range(3):
            self.page(f"topics/n{i}.md", "topic", "x", f"Note {i}", f"- Saw the Kestrel 22 again. (2026-01-1{i})")
        self.assertEqual(self.night("Kestrel 22"), [])

    def test_two_names_of_one_thing_in_one_night_are_one_page(self):
        for i in range(3):
            self.page(f"topics/n{i}.md", "topic", "x", f"Note {i}", f"- Saw the Kestrel 22 again. (2026-01-1{i})")
        self.assertEqual(self.night("Kestrel", "Kestrel 22"), ["kestrel"])

    def test_a_figure_makes_another_thing(self):
        for i in range(3):
            self.page(f"topics/a{i}.md", "topic", "x", f"Note {i}", f"- Went to Station 4 today. (2026-01-1{i})")
            self.page(f"topics/b{i}.md", "topic", "x", f"Paper {i}", f"- Went to Station 5 today. (2026-01-1{i})")
        self.assertEqual(sorted(self.night("Station 4", "Station 5")), ["station-4", "station-5"])
        self.assertEqual(store.pages()["station-5"].ties, ["b0", "b1", "b2"])

    def test_nothing_private_is_shown_for_a_page_that_is_not(self):
        self.page("log/2026-01-09.md", "log", "A day", "2026-01-09", "- 10:00 x: Porto Nova has the clinic")
        self.page("topics/knee.md", "topic", "The torn knee", "Knee", "- Hurts. (2026-01-02)")
        path = self.home / "topics/knee.md"
        path.write_text(path.read_text(encoding="utf-8").replace("---\n#", "personal: true\n---\n#", 1), encoding="utf-8")
        self.night("Porto Nova")
        self.assertFalse(store.pages()["porto-nova"].personal)
        self.assertNotIn("clinic", self.asked[0])
        self.assertIn("- Knee\n", self.asked[0] + "\n")
        self.assertNotIn("torn", self.asked[0])

    def test_what_only_private_pages_speak_of_makes_a_private_page(self):
        path = self.home / "me/plans.md"
        path.write_text(path.read_text(encoding="utf-8").replace("---\n#", "personal: true\n---\n#", 1), encoding="utf-8")
        self.night("Porto Nova")
        self.assertTrue(store.pages()["porto-nova"].personal)

    def test_what_the_ai_writes_leads_nowhere_and_says_no_figure_of_another_thing(self):
        for about in ("See https://made-up.example/x", "Look <img src=x>", "Of [[robin]]", "Bought by 2 friends"):
            (self.home / "topics/kestrel.md").unlink(missing_ok=True)
            tend._note("mains", mains._key("Kestrel"), 0)
            self.assertEqual(self.night("Kestrel", abouts=[about] * 2), ["kestrel"])
            self.assertEqual(store.pages()["kestrel"].front["summary"], "All there is on Kestrel.", about)
        shape.save({"C# | [[robin]]": self.group(*PARTS, "robin")}, "t", views=True)
        self.night()
        self.assertNotIn("robin]]", "".join(self.asked))

    def test_what_somebody_wrote_into_the_list_stays(self):
        self.night("Kestrel")
        path = self.home / "topics/kestrel.md"
        path.write_text(path.read_text(encoding="utf-8").replace("- [[hull]]", "- [[hull]] (needs a new keel)\n- Sold the trailer").replace("\n\n- [[", "\n- [[", 1), encoding="utf-8")
        self.assertEqual((mains.refresh(), mains.refresh()), (1, 0))
        text = self.text("kestrel")
        for line in ("- [[hull]]\n", "- [[hull]] (needs a new keel)\n", "- Sold the trailer\n"):
            self.assertEqual(text.count(line), 1, line)
        self.assertGreater(text.index("Sold the trailer"), text.index("## Known"))
        # one written in another way than ours is left alone
        path.write_text(path.read_text(encoding="utf-8").replace("main: true\n", "main: true\ntags:\n  - boat\n"), encoding="utf-8")
        (self.home / "topics/motor.md").unlink()
        self.assertEqual(mains.refresh(), 0)
        self.assertIn("  - boat", path.read_text(encoding="utf-8"))

    def test_a_page_somebody_puts_in_the_list_stays_on_it(self):
        self.page("me/robin.md", "person", "A friend", "Robin", "- Sails too. (2026-01-02)")
        self.night("Kestrel")
        path = self.home / "topics/kestrel.md"
        path.write_text(self.text("kestrel").replace("- [[hull]]", "- [[hull]]\n- [[robin]]"), encoding="utf-8")
        self.assertEqual((mains.refresh(), mains.refresh()), (1, 0))
        self.assertEqual(self.text("kestrel").count("- [[robin]]"), 1)
        # what the program itself no longer lists does not stay
        shape.save({"Kestrel": self.group("hull", "rig", "papers")}, "t", views=True)
        mains.refresh()
        self.assertNotIn("- [[motor]]", self.text("kestrel"))

    def test_forgetting_takes_no_line_of_somebodys_and_no_page_for_its_summary(self):
        self.night("Kestrel", "Porto Nova", abouts=["A boat they share with Tobias"] * 2)
        path = self.home / "topics/porto-nova.md"
        path.write_text(self.text("porto-nova").replace("\n- It comes up", "\n- Sam sold the trailer\n- It comes up", 1), encoding="utf-8")
        write.forget("Porto Nova", "person", True)
        self.assertIn("Sam sold the trailer", self.text("porto-nova"))
        self.assertIn("Tobias", self.text("kestrel"))
        self.assertTrue(write.forget("Tobias", "person", True).ok)
        self.assertEqual(store.pages()["kestrel"].front["summary"], "All there is on Kestrel.")
        self.assertIn("- [[hull]]", self.text("kestrel"))

    def test_another_thing_with_a_word_of_the_same_name_gets_its_own(self):
        for a, b in (("Lantern", "Lantern Code"), ("Plan A", "Plan B")):
            for i in range(4):
                self.page(f"topics/{write.slug(a)}{i}.md", "topic", "x", f"Q{i}", "- a")
                self.page(f"topics/{write.slug(b)}-z{i}.md", "topic", "x", f"R{i}", "- b")
            shape.save({a: self.group(*(f"{write.slug(a)}{i}" for i in range(4))), b: self.group(*(f"{write.slug(b)}-z{i}" for i in range(4)))}, "t", views=True)
            self.assertEqual(sorted(self.night(a, b)), [write.slug(a), write.slug(b)])

    def test_nothing_of_a_private_thing_is_said_of_another(self):
        self.page("me/ana.md", "person", "x", "Ana", "- Is ill. (2026-01-02)")
        shape.save({"Kestrel": self.group(*PARTS), "Harbour friends": {**self.group("ana", "sailing", "hull"), "about": "Ana has influenza"}}, "t", views=True)
        self.night("Kestrel", abouts=["The boat, sold as Ana has influenza"] * 2)
        self.assertEqual(store.pages()["kestrel"].front["summary"], "All there is on Kestrel.")

    def test_an_ai_that_asks_for_it_by_name_is_told_of_it(self):
        from brain import mcp
        self.night("Kestrel")
        for i in range(8):
            self.page(f"topics/n{i}.md", "topic", "x", f"Note {i}", f"- About the Kestrel sail {i}. (2026-01-02)")
        mains.refresh()
        said = mcp._search({"question": "Kestrel"})
        self.assertIn("[[kestrel]]", said.partition("MORE: ")[2].partition("\n")[0])
        self.assertNotIn("[[kestrel]]", mcp._search({"question": "Kestrel", "types": ["person"]}))

    def test_asked_in_several_wordings_it_takes_no_place_either(self):
        self.night("Porto Nova")
        items = list(search.passages(store.pages()))
        hits = [h.get("leads", False) for h in search.joined(["Porto Nova week", "going to Porto Nova", "a trip to Porto Nova"], items)]
        self.assertTrue(hits[-1])
        self.assertEqual(hits, sorted(hits, key=bool))

    def test_a_page_that_only_leads_on_takes_no_place_of_an_answer(self):
        self.night("Porto Nova")
        hits = [h["page"] for h in search.search("Porto Nova week", 9)]
        self.assertEqual(hits[-1], "porto-nova")
        self.assertLess(hits.index("plans"), hits.index("porto-nova"))
        write.remember("A week in Porto Nova is booked for May.", "porto-nova", "x", "a test", True)
        self.assertLess([h["page"] for h in search.search("Porto Nova week", 9)].index("porto-nova"), 3)

    def test_a_list_that_would_hide_an_answer_stays_as_it_was(self):
        self.night("Kestrel")
        (self.home / "topics/motor.md").unlink()
        fine = lambda pages, asked: {"q"} if "[[motor]]" in pages["kestrel"].body else set()
        with mock.patch.object(tend, "answered", fine):
            self.assertEqual(mains.refresh(), 0)
        self.assertEqual(mains.refresh(), 1)

    def test_what_is_forgotten_takes_its_page_with_it_and_leaves_no_name(self):
        self.night("Kestrel", "Porto Nova")
        done = write.forget("Porto Nova", "person", True)
        self.assertTrue(done.ok, str(done))
        self.assertNotIn("porto-nova", store.pages())
        self.assertNotIn("porto", (settings.folder() / "tend.json").read_text(encoding="utf-8").lower())
        self.assertIn("kestrel", store.pages())
        write.remember("Sam calls her Kes.", "kestrel", "x", "a test", True)
        self.assertFalse(write.forget("Kestrel", "person", True).ok)          # (somebody said something there: as with any page)
        self.assertIn("Sam calls her Kes.", self.text("kestrel"))

    def test_a_night_is_taken_back_with_its_pages_and_a_list_kept_in_step_does_not_hide_it(self):
        start = self.git("rev-parse", "HEAD")
        conversations._keep({**conversations._night(), "from": start, "by": [tend.BY]})
        self.night("Kestrel")
        self.page("topics/lamp.md", "topic", "x", "Kestrel lamp", "- Green. (2026-01-12)")
        self.git("add", "-A"), self.git("-c", "user.name=sam", "-c", "user.email=s@s", "commit", "-qm", "more")
        self.night("Porto Nova")
        self.assertEqual(mains.refresh(), 1)
        self.assertNotEqual(self.git("log", "-1", "--format=%an"), tend.BY)
        self.assertTrue(conversations.undo().ok)
        self.assertNotIn("porto-nova", store.pages())
        self.assertIn("kestrel", store.pages())         # (changed since: it stays, and holds up nothing)
        self.assertEqual(self.night("Porto Nova"), [])

    def test_the_picture_knows_what_a_main_page_stands_over(self):
        self.night("Kestrel", "Porto Nova")
        pages = store.pages()
        self.assertEqual(store.over(pages["kestrel"]), (sorted(PARTS), "sailing"))
        self.assertEqual(store.over(pages["porto-nova"]), ([], ""))

    def test_it_is_a_part_of_the_night(self):
        self.assertLess(conversations.PARTS.index("shape"), conversations.PARTS.index("mains"))
        self.assertEqual(checks.load(), [])


if __name__ == "__main__":
    unittest.main()
