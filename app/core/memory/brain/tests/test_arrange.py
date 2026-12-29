"""What the brain may do when it arranges its pages, whatever the AI says: lines move, and none is lost or said anew."""
import json
import os
import random
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from brain import arrange, conversations, feed, start, store, tend, worker, write  # noqa: E402

ENGINE = [f"The engine part {n} costs {n * 10}. (2026-08-0{n})" for n in range(1, 8)]
SAILS = [f"The sails in size {n} are blue. (2026-08-0{n})" for n in range(1, 8)]


class Arrange(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(self.tmp.name) / "Brain"), str(Path(self.tmp.name) / "set")
        self.assertTrue(start.start().ok)

    def raw(self, folder, name, body, **front):
        with write.lock():
            write.save({store.home() / folder / f"{name}.md": write.render({"type": store.FOLDERS[folder], "summary": f"About {name}", "updated": "2026-10-01", "from": ["a test"], **front}, body)}, "brain", "a test")

    def page(self, folder, name, title, *lines, **front):
        self.raw(folder, name, f"# {title}\n\n" + "\n".join(f"- {x}" for x in lines), **front)

    def body(self, name):
        return store.pages()[name].body

    def night(self, groups=(), wrong=()):
        self.asked = []

        def ask(system, text):
            self.asked.append(system)
            return {"wrong": list(wrong)} if system == arrange.READ else {"groups": list(groups)}
        return arrange.night(ask)

    def lines(self):
        return sorted(line for p in store.pages().values() for line in p.body.splitlines() if line.startswith(("- ", "  ")))

    BOTH = [{"name": "Engine", "lines": list(range(1, 8))}, {"name": "sails", "lines": list(range(8, 15))}]

    def test_a_new_fact_never_stands_under_a_heading_about_something_else(self):
        self.page("topics", "shed", "Shed", "It has a green door.")
        self.raw("projects", "boat", "# Boat\n\n- It is red.\n\n## Where the papers are\n\n- In the drawer.")
        for page in ("shed", "boat"):
            for fact in ("The roof was mended by Miller in spring", "A second key hangs behind the clock"):
                self.assertTrue(write.remember(fact, page, "cli", "said", anyway=True, day="2026-12-01").ok)
        self.assertNotIn("##", self.body("shed"))
        self.assertTrue(self.body("boat").endswith("- In the drawer.\n\n## Known\n\n- The roof was mended by Miller in spring (2026-12-01)\n- A second key hangs behind the clock (2026-12-01)\n"), self.body("boat"))

    def test_a_long_list_gets_headings_and_a_new_fact_goes_to_the_end(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS, "Kept at the north ramp. (2026-08-09)")
        before = self.lines()
        self.assertEqual(self.night(self.BOTH), 1)
        self.assertEqual(self.lines(), before)
        body = self.body("boat")
        self.assertLess(body.index("## Engine"), body.index("## Sails"))
        self.assertLess(body.index("## Sails"), body.index("## Known"))
        self.assertLess(body.index("## Known"), body.index("north ramp"))
        self.assertTrue(write.remember("The anchor weighs 8 kg", "boat", "x", "a test").ok)
        self.assertGreater(self.body("boat").index("anchor"), self.body("boat").index("north ramp"))
        self.assertEqual(self.night(self.BOTH), 0)

    def test_a_heading_says_nothing_of_its_own(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        for bad in ("Broken engine", "No engine", "Engine\n- He sold it", "[[me]]", "The engine costs too much", "", "Known", "Where it stands", "2026", None, 7, ["Engine"]):
            before = self.body("boat")
            self.night([{"name": bad, "lines": list(range(1, 8))}, {"name": "x", "lines": [1]}])
            self.assertEqual(self.body("boat"), before, bad)
            (Path(os.environ["BRAIN_SETTINGS"]) / "tend.json").unlink(missing_ok=True)

    def test_answers_that_make_no_sense_change_nothing(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        before = self.body("boat")
        for groups in ("x", [1, None], [{"name": "Engine", "lines": "1"}], [{"name": "Engine", "lines": [99, -1, True, "2"]}], [{}]):
            arrange.night(lambda s, t: {"groups": groups, "wrong": []})
            (Path(os.environ["BRAIN_SETTINGS"]) / "tend.json").unlink(missing_ok=True)
        arrange.night(lambda s, t: {"groups": self.BOTH})                   # (the second reading said nothing)
        self.assertEqual(self.body("boat"), before)

    def test_the_second_reading_leaves_a_line_where_it_was(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        answers = iter([[3], []])
        self.assertEqual(arrange.night(lambda s, t: {"wrong": next(answers)} if s == arrange.READ else {"groups": self.BOTH}), 1)
        self.assertGreater(self.body("boat").index("part 3"), self.body("boat").index("## Known"))

    def test_a_second_reading_that_cannot_be_read_stops_it(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        self.assertEqual(self.night(self.BOTH, wrong=["8"]), 0)

    def test_what_has_no_heading_never_slips_under_a_smaller_one(self):
        self.raw("projects", "boat", "# Boat\n\n" + "\n".join(f"- {x}" for x in ENGINE + SAILS) + "\n\n## Miller\n\n- Came by. (2026-01-01)\n\n### Claim\n\n- Rejected. (2026-01-01)\n\n## Known\n\n- The hull is dry. (2026-01-01)")
        self.assertTrue(write.forget("Miller", "person", True).ok)
        self.assertEqual(self.night(self.BOTH), 1)
        self.assertLess(self.body("boat").index("hull is dry"), self.body("boat").index("### Claim"))

    def test_a_line_that_speaks_of_the_one_before_goes_with_it(self):
        self.page("projects", "boat", "Boat", *ENGINE[:3], "It is loud. (2026-08-04)\n  and smells", *ENGINE[3:], *SAILS)
        self.assertFalse(arrange.LEANS.match("- The second quote for the sails"))
        self.assertEqual(self.night(self.BOTH), 1)
        self.assertIn(f"- {ENGINE[2]}\n- It is loud. (2026-08-04)\n  and smells\n", self.body("boat"))

    def test_what_has_its_place_keeps_it(self):
        sail = "\n".join(f"- {x}" for x in SAILS)
        self.raw("projects", "boat", "# Boat\n\n" + "\n".join(f"- {x}" for x in ENGINE) + f"\n\n## Where it stands\n\n- Afloat. (2026-08-01)\n- Folder: C:/boat\n\n## Sails\n\n- One is torn. (2026-01-01)\n\n### Old\n\n- Sold. (2026-01-01)\n\n## Known\n\n{sail}")
        before = store.pages()["boat"]
        self.assertEqual(self.night(self.BOTH), 1)
        body = self.body("boat")
        self.assertIn("## Where it stands\n\n- Afloat. (2026-08-01)\n- Folder: C:/boat\n", body)
        self.assertIn(f"- One is torn. (2026-01-01)\n{sail}\n\n### Old\n\n- Sold. (2026-01-01)", body)
        self.assertEqual(sorted(t for *_, t in arrange.placed(before.body)), sorted(t for *_, t in arrange.placed(body)))
        self.assertTrue(write.stands("boat", "Boat", "x", ["In the shed."], "", "x", "a test").ok)
        self.assertIn("## Engine", self.body("boat"))
        self.assertNotIn("Afloat", self.body("boat"))

    def test_a_list_with_a_sentence_a_table_or_code_in_it_is_left_as_it_is(self):
        engine, sails = "\n".join(f"- {x}" for x in ENGINE), "\n".join(f"- {x}" for x in SAILS)
        for between in ("Still to buy:", "- Turned down, too dear: (2026-01-01)", "- **Sold:**", "**Old boat, sold in May**", "\n  Refused, too dear.", "but not before June.", "```\nturn key\n```", "| a | b |\n|---|---|", "1. first", "# Caravan", "```npm run dev```\n\n```yaml\n- engine: on\n```", "- The engine is for sale,\u2028but not to Tom."):
            for body in (f"# Boat\n\n{engine}\n\n{between}\n{sails}\n", f"# Boat\n\n{engine}\n{sails}\n{between}\n", f"# Boat\n\n{between}\n\n{engine}\n{sails}\n"):
                self.raw("projects", "boat", body)
                before = self.body("boat")
                self.assertEqual(self.night(self.BOTH), 0, between)
                self.assertEqual(self.body("boat"), before)
        self.raw("projects", "boat", f"# Boat\n\n{engine}\n{sails}\n\n## Engine\n\nStill to buy:\n- glue\n")          # (nor is anything put into one)
        self.night(self.BOTH)
        self.assertTrue(self.body("boat").rstrip().endswith("- glue") or "Still to buy:\n\n- glue\n\n##" in self.body("boat"))

    def test_the_proof_sees_what_the_code_would_get_wrong(self):
        body = "# Boat\n\n- Blue. (2026-01-01)\n\n## Engine\n\n- Valve 3 was fine. (2026-01-01)\n\n### Fuel\n\n- Diesel. (2026-01-01)\n\n## Sails\n\n- Torn. (2026-01-01)\n\nTo buy:\n\n- glue\n\n## Known\n"
        self.assertTrue(arrange.proven(body, body, []))
        for old, new in (("- Blue. (2026-01-01)\n", ""), ("Valve 3", "Valve 4"), ("- Diesel. (2026-01-01)", "- Diesel. (2026-01-01)\n- Diesel. (2026-01-01)"), ("- glue", "- glue\n- Blue. (2026-01-01)"),
                         ("## Sails", "## Mast"), ("### Fuel", "## Fuel"), ("## Sails\n", ""), ("- Blue.", "- Blue"), ("## Known", "- He sold it.\n\n## Known"), ("## Known", "See [[about]].\n\n## Known"), ("To buy:\n\n- glue", "- glue\n\nTo buy:")):
            self.assertIn(old, body)
            self.assertFalse(arrange.proven(body, body.replace(old, new, 1), ["Engine", "Sails"]), old)
        moved = lambda to: body.replace("- Blue. (2026-01-01)\n", "").replace(to, f"{to}\n- Blue. (2026-01-01)")
        self.assertTrue(arrange.proven(body, moved("- Torn. (2026-01-01)"), ["Sails"]))
        for to, chosen in (("- Torn. (2026-01-01)", ["Engine"]), ("- glue", ["Sails"]), ("- Diesel. (2026-01-01)", ["Engine", "Fuel"])):
            self.assertFalse(arrange.proven(body, moved(to), chosen), to)

    def test_any_page_comes_through_whole_or_not_at_all(self):
        rnd, bits = random.Random(5), ["- Fact {n} on engine. (2026-01-01)", "- It is {n}. (2026-01-01)\n  - more {n}\n  more", "Text {n}.", "Then {n}:", "```\n- code {n}\n## no\n```", "* Star {n} engine",
                                       "## Head {n}", "## Head", "### Sub {n}", "## Known", "1. first {n}", "| a | {n} |\n|---|---|", "- [ ] open {n}", "---", "- [[about]] is sails {n}", "- "]
        lists = [b for b in bits if b.startswith(("-", "*", "#")) and b != "---"]
        odd = ["# Second {n}", "~~~\nx {n}", "####### deep {n}", "See [[boat]]."]
        changed = 0
        for turn in range(3000):
            body = "# Boat engine sails\n\n" + rnd.choice(["\n", "\n\n"]).join(rnd.choice(odd if rnd.random() < 0.01 else bits if turn % 2 else lists).format(n=rnd.randrange(30)) for _ in range(rnd.randrange(5, 60)))
            page = store.Page("boat", store.home() / "projects/boat.md", {"type": "project", "summary": "s", "updated": "2026-01-01", "from": ["x"]}, body + "\n")
            n = len(arrange.units(arrange.sections(body)))
            pick = [rnd.sample(range(1, n + 1), n // 3) if n else [] for _ in range(2)]
            made = arrange.group(page, lambda s, t: {"wrong": []} if s == arrange.READ else {"groups": [{"name": "Engine", "lines": pick[0]}, {"name": "Sails", "lines": pick[1]}]})
            if made and arrange.proven(body, *made):
                changed += 1
                strip = lambda b: sorted(line for line in b.splitlines() if line.strip() and not line.startswith("#"))
                self.assertEqual(strip(body), strip(made[0]), body)
        self.assertGreater(changed, 200)

    def test_a_memory_question_that_was_answered_stays_answered(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        real = tend.answered
        try:
            tend.answered = lambda pages, asked: set() if "## Engine" in pages["boat"].body else {"is the boat blue"}
            self.assertEqual(self.night(self.BOTH), 0)
        finally:
            tend.answered = real
        self.assertNotIn("## Engine", self.body("boat"))

    def test_what_changes_every_day_is_not_asked_about_every_day(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        self.night()
        self.assertEqual(sorted(self.asked), [arrange.GROUP.format(few=arrange.FEW)])
        for n in range(1, 3):
            write.remember(f"Something{n} new{n} came{n} up{n}", "boat", "x", "a test", anyway=True)
            self.night()
            self.assertEqual(self.asked, [])
        write.remember("A third thing of its own", "boat", "x", "a test", anyway=True)
        self.night()
        self.assertEqual(len(self.asked), 1)

    def test_what_they_took_back_is_left_as_it_is_for_good(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        before = {n: p.body for n, p in store.pages().items()}
        ask = lambda s, t: {"wrong": []} if s == arrange.READ else {"groups": self.BOTH} if s.startswith("You sort") else {}
        conversations.tidy(8, lambda x: None, ask)
        self.assertNotEqual({n: p.body for n, p in store.pages().items()}, before)
        self.assertTrue(conversations.undo().ok)
        # (the list of every project is no part of the upkeep: the program keeps it, as it keeps the index)
        self.assertEqual({n: p.body for n, p in store.pages().items() if n != store.ALL}, before)
        self.assertEqual(tend._read("taken-back.txt"), [])
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS, "Another line. (2026-09-01)")
        self.assertEqual(arrange.night(ask), 0)

    def test_a_page_named_by_hand_is_left_alone_too_once_they_took_it_back(self):
        self.page("projects", "Old boat", "Old boat", *ENGINE, *SAILS)
        ask = lambda s, t: {"wrong": []} if s == arrange.READ else {"groups": self.BOTH} if s.startswith("You sort") else {}
        conversations.tidy(8, lambda x: None, ask)
        self.assertIn("## Engine", self.body("Old boat"))
        self.assertTrue(conversations.undo().ok)
        self.assertEqual(arrange.night(ask), 0)

    def test_forgetting_a_heading_leaves_its_lines_under_no_other(self):
        self.raw("me", "health", "# Health\n\n## Engine\n\n- Loud. (2026-01-01)\n\n## Miller\n\n- A visit costs 80. (2026-01-01)\n")
        self.assertTrue(write.forget("Miller", "person", True).ok)
        self.assertIn("## Known\n\n- A visit costs 80", self.body("health"))

    def test_of_a_long_page_the_ai_sees_what_the_talk_was_about(self):
        lines = [f"- Fact {n} about valve{n} and nothing else at all, really. (2026-01-01)" for n in range(120)]
        page = store.Page("boat", store.home() / "x.md", {}, "# Boat\n\n## Engine\n\n" + "\n".join(lines))
        shown = feed._shown(page, "what about valve7 and valve119?")
        self.assertLess(len(shown), feed.SHOWN + 60)
        for seen in ("## Engine", lines[7], lines[119], lines[118], "not all lines"):
            self.assertIn(seen, shown)
        self.assertIn("- Next: ask Tom", feed._shown(replace(page, body=page.body.replace("## Engine", "## Where it stands\n\n- Next: ask Tom\n\n## Engine")), "valve7"))
        table = "| part | price |\n|---|---|\n" + "\n".join(f"| valve{n} | {n} and so on |" for n in range(300))
        self.assertIn("| valve42 | 42", feed._shown(replace(page, body=f"# Boat\n\n{table}"), "what does valve42 cost"))
        self.assertEqual(feed._shown(replace(page, body="# Boat\n\n- One."), "x"), "# Boat\n\n- One.")

    def test_two_loose_parts_become_one_only_when_nothing_leads_into_the_other(self):
        self.raw("projects", "boat", "# Boat\n\n" + "\n".join(f"- {x}" for x in ENGINE + SAILS) + "\n\n## Known\n\n- Still to buy:\n- glue\n\n## Known\n\n- The hull is dry. (2026-01-01)")
        self.assertEqual(self.night(self.BOTH), 0)
        self.assertFalse(arrange.proven("# B\n\n- Buy:\n- glue\n\n## Known\n\n- Dry.", "# B\n\n- Buy:\n- glue\n- Dry.", []))

    def test_what_is_written_was_read_as_it_stands(self):
        self.page("projects", "boat", "Boat", *ENGINE, "The anchor hangs at the bow. (2026-08-01)", *SAILS)
        groups = [self.BOTH[0], {"name": "sails", "lines": list(range(9, 16))}]
        for answers, made in (([[3], [4]], 0), ([[8]], 0), ([[3], []], 1)):          # (still wrong; a line that stays reads wrongly; right after one was taken back)
            (Path(os.environ["BRAIN_SETTINGS"]) / "tend.json").unlink(missing_ok=True)
            answers = iter(answers)
            self.assertEqual(arrange.night(lambda s, t: {"wrong": next(answers)} if s == arrange.READ else {"groups": groups}), made)
        self.assertTrue(arrange.LEANS.match("- Sold it to Tom for 40."))

    def test_a_new_line_on_an_arranged_page_does_not_keep_the_night_from_being_taken_back(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        self.page("topics", "tea", "Tea", "The kettle is broken. (2026-05-01)", "The kettle is new. (2026-06-01)")
        ask = lambda s, t: {"wrong": []} if s == arrange.READ else {"lost": []} if s == tend.LOST else {"groups": self.BOTH} if s.startswith("You sort") else {"replaced": [{"line": 1, "by": 2}]} if "kettle" in t else {}
        conversations.tidy(8, lambda x: None, ask)
        self.assertNotIn("broken", self.body("tea"))
        self.assertTrue(write.remember("The anchor weighs 8 kg", "boat", "x", "a test").ok)
        done = conversations.undo()
        self.assertTrue(done.ok and "headings" in done.say, done)
        self.assertIn("broken", self.body("tea"))
        self.assertIn("anchor", self.body("boat"))
        self.assertIn("boat", tend._state()["theirs"])

    def undone_after(self, *lines, then):
        """Boat gets headings in a night, `then` happens, the night is taken back."""
        self.page("projects", "boat", "Boat", *lines)
        ask = lambda s, t: {"wrong": []} if s == arrange.READ else {"groups": self.BOTH} if s.startswith("You sort") else {}
        conversations.tidy(8, lambda x: None, ask)
        self.assertIn("## Engine", self.body("boat"))
        then()
        return conversations.undo()

    def test_a_line_taken_out_since_does_not_come_back_with_the_undo(self):
        line = ENGINE[2]
        done = self.undone_after(*ENGINE, *SAILS, then=lambda: self.assertTrue(write.correct("boat", line.split(" (")[0], "", "x", "a test").ok))
        self.assertNotIn(line, self.body("boat"))
        self.assertIn("## Engine", self.body("boat"))
        self.assertIn("They stay", done.say)

    def test_headings_go_with_the_undo_when_nothing_came_since(self):
        self.assertTrue(self.undone_after(*ENGINE, *SAILS, then=lambda: None).ok)
        self.assertNotIn("## Engine", self.body("boat"))

    def test_a_page_the_night_wrote_on_gets_no_headings_that_night(self):
        self.page("projects", "boat", "Boat", *ENGINE, "The kettle is broken. (2026-05-01)", *SAILS, "The kettle is new. (2026-06-01)")
        n = len(ENGINE)
        ask = lambda s, t: {"wrong": []} if s == arrange.READ else {"lost": []} if s == tend.LOST else {"groups": self.BOTH} if s.startswith("You sort") else {"replaced": [{"line": n + 1, "by": n + len(SAILS) + 2}]}
        before = self.body("boat")
        conversations.tidy(8, lambda x: None, ask)
        self.assertNotIn("broken", self.body("boat"))
        self.assertNotIn("## Engine", self.body("boat"))
        write.remember("The anchor weighs 8 kg", "boat", "x", "a test")
        done = conversations.undo()
        self.assertTrue(done.ok or "changed again" in done.say, done)
        conversations.tidy(8, lambda x: None, lambda s, t: {} if not s.startswith("You sort") and s != arrange.READ else ask(s, t))
        self.assertIn("## Engine", self.body("boat"))          # (the next quiet night)

    def test_headings_they_take_out_by_hand_do_not_come_back(self):
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)
        self.assertEqual(self.night(self.BOTH), 1)
        path = store.pages()["boat"].path
        path.write_text(path.read_text(encoding="utf-8").replace("## Engine\n", "").replace("## Sails\n", ""), encoding="utf-8", newline="\n")
        self.assertEqual([self.night(self.BOTH), self.night(self.BOTH), self.asked], [0, 0, []])

    def test_a_line_is_shown_with_what_it_hangs_on(self):
        show = lambda body, said: feed._shown(store.Page("x", store.home() / "x.md", {}, body), said)
        filler = "\n".join(f"- Something else {n} that nobody asked about at all today. (2026-01-01)" for n in range(80))
        cars = show(f"# Shopping\n\n## Cars\n\nTurned down, never buy:\n\n- Volvo V25\n- Took it for a drive\n\n## Other\n\n{filler}", "the volvo, a drive")
        self.assertTrue("Turned down, never buy:\n- Volvo V25\n- Took it for a drive" in cars and "## Cars" in cars, cars)
        table = show("# T\n\n| part | price |\n|---|---|\n" + "\n".join(f"| valve{n} | {n} and so on |" for n in range(300)), "valve42")
        self.assertTrue("| part | price |\n|---|---|\n" in table and "| valve42 |" in table)
        self.assertIn("Lent to Sam5,", show("# Books\n\n" + "\n\n".join(f"## A book with quite a long title, number {n}\n\n- Lent to Sam{n}, not back" for n in range(110)), "Sam5 gave it back"))
        self.assertIn("lives in Rome", show("# Life\n\n" + "word " * 700 + "Her aunt lives in Rome. " + "more " * 300, "my aunt in Rome"))

    def test_the_pages_every_ai_knows_and_an_ai_that_is_away(self):
        self.page("me", "working-with-me", "Working with me", *ENGINE, *SAILS)
        self.assertEqual(self.night(self.BOTH), 0)
        self.assertEqual(self.asked, [])
        self.page("projects", "boat", "Boat", *ENGINE, *SAILS)

        def away(*a):
            raise worker.Unavailable("limit")
        self.assertRaises(worker.Unavailable, arrange.night, away)
        self.assertEqual(tend._state().get("arranged", {}), {})
        conversations.tidy(8, lambda x: None, away)


if __name__ == "__main__":
    unittest.main()
