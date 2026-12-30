"""The brain's own upkeep: what it may take out, merge and write, whatever the AI that proposes it says."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from brain import checks, conversations, mcp, search, start, store, tend, worker, write  # noqa: E402

TODAY = date(2026, 12, 20)


class Tend(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(self.tmp.name) / "Brain"), str(Path(self.tmp.name) / "set")
        self.assertTrue(start.start().ok)

    def page(self, folder, name, title, *lines, **front):
        with write.lock():
            write.save({store.home() / folder / f"{name}.md": write.render({"type": store.FOLDERS[folder], "summary": f"About {title}", "updated": "2026-10-01", "from": ["a test"], **front},
                                                                          f"# {title}\n\n" + "\n".join(f"- {x}" for x in lines))}, "brain", "a test")

    def body(self, name):
        return store.pages()[name].body

    def tend(self, name, says, lost=()):
        self.asked = []

        def ask(system, text):
            self.asked.append(text)
            return {"lost": list(lost)} if system == tend.LOST else says
        return tend.tend_page(name, ask, TODAY)

    def test_what_another_line_says_goes_and_nothing_else(self):
        self.page("topics", "tea", "Tea", "Likes green tea from Japan. (2026-05-01)", "Likes green tea from Japan, above all sencha. (2026-06-01)", "Does not like green tea from China. (2026-06-01)", "Pays 20 for green tea from Japan. (2026-06-01)", "Drinks it at five. (2026-06-01)", "Has a pot. (2026-06-01)")
        self.tend("tea", {"same": [{"line": 1, "by": 2}, {"line": 3, "by": 2}, {"line": 4, "by": 2}, {"line": 99, "by": 1}, {"line": "x"}, 7]})
        self.assertNotIn("Japan. (2026-05-01)", self.body("tea"))
        for kept in ("sencha", "does not like green tea from china", "pays 20"):
            self.assertIn(kept, self.body("tea").lower())

    def test_two_lines_do_not_lean_on_each_other(self):
        self.page("topics", "tea", "Tea", "Likes green tea a lot. (2026-05-01)", "Likes green tea a lot. (2026-06-01)")
        self.tend("tea", {"same": [{"line": 1, "by": 2}, {"line": 2, "by": 1}], "useless": [1, 2]})
        self.assertEqual(self.body("tea").count("green tea"), 1)

    def test_the_second_reading_saves_a_line(self):
        self.page("topics", "tea", "Tea", "The kettle is broken. (2026-05-01)", "The kettle is new. (2026-06-01)")
        self.tend("tea", {"replaced": [{"line": 1, "by": 2}]}, lost=[1])
        self.assertIn("broken", self.body("tea"))
        self.tend("tea", {"replaced": [{"line": 2, "by": 1}]})       # (the older one never replaces the newer)
        self.assertIn("new", self.body("tea"))
        self.tend("tea", {"replaced": [{"line": 1, "by": 2}]})
        self.assertNotIn("broken", self.body("tea"))
        self.assertIn("Tea, no longer so: The kettle is broken", self.body("2026-05-01"))

    def test_a_second_reading_that_makes_no_sense_changes_nothing(self):
        self.page("topics", "tea", "Tea", "The kettle is broken. (2026-05-01)", "The kettle is new. (2026-06-01)")
        before = self.body("tea")
        tend.tend_page("tea", lambda system, text: {"what": 1} if system == tend.LOST else {"replaced": [{"line": 1, "by": 2}]}, TODAY)
        self.assertEqual(self.body("tea"), before)

    def test_a_plan_that_is_past_goes_to_the_log_of_its_day(self):
        self.page("me", "health", "Health", "Born on 3 May 1990. (2026-01-01)", "Dentist on 14 July 2026. (2026-07-01)", "Knee surgery on 2027-02-01. (2026-07-01)", "Appointment on 10 Dec 2026. (2026-12-01)")
        self.tend("health", {"over": [1, 2, 3, 4]})
        self.assertNotIn("Dentist", self.body("health"))
        self.assertIn("Dentist on 14 July 2026", self.body("2026-07-14"))
        for kept in ("Born", "Knee", "10 Dec"):
            self.assertIn(kept, self.body("health"))

    def test_a_page_comes_up_again_when_time_made_a_line_old(self):
        self.page("projects", "shop", "Shop", "Ran the build, it printed ok. (2026-12-10)", "Fair on 4 January 2027. (2026-12-10)")
        tend.seen(store.pages()["shop"], TODAY)
        due = lambda day: [p.id for p in tend.due(store.pages(), tend._state(), day)]
        self.assertEqual((due(TODAY), due(date(2026, 12, 22))), ([], []))
        self.assertEqual(due(date(2027, 2, 1)), ["shop"])
        tend.seen(store.pages()["shop"], date(2027, 2, 1))
        self.assertEqual(due(date(2027, 2, 2)), [])                      # (once, not every night)

    def test_what_was_looked_up_does_not_put_a_page_first(self):
        self.page("topics", "sheet", "Sheet", "Compares two boats. (2026-12-01)")
        self.page("topics", "tea", "Tea", *(f"Likes tea number {n} from the shop in Oslo, with milk and a little honey. (2026-12-0{n})" for n in range(1, 9)))
        page = store.pages()["sheet"]
        looked = "\n\n## Looked up: boats\nLooked up by documents on 2026-12-01 10:00, not said by the person (ref 0123456789ab).\n" + "- A boat of nine metres. (2026-12-01)\n" * 130
        with write.lock():
            write.save({page.path: write.render(page.front, page.body + looked)}, "brain", "a test")
        self.assertGreater(len(store.pages()["sheet"].body), 4 * len(store.pages()["tea"].body))
        self.assertEqual([p.id for p in tend.due(store.pages(), tend._state(), TODAY)][:2], ["tea", "sheet"])

    def test_a_line_without_a_day_is_as_old_as_its_place_in_the_history(self):
        self.page("projects", "shop", "Shop", "Ran the build, it printed ok.")
        page = store.pages()["shop"]
        self.assertEqual(list(tend.undated(page).values()), [date.today().isoformat()])
        line = next(iter(tend.undated(page)))
        self.assertFalse(tend.is_old(line, page, date.today(), tend.undated(page)))
        self.assertTrue(tend.is_old(line, page, date.fromordinal(date.today().toordinal() + tend.OLD + 1), tend.undated(page)))

    def test_nothing_about_them_is_of_no_use(self):
        self.page("me", "health", "Health", "Had a cold. (2026-01-01)")
        self.page("projects", "shop", "Shop", "Ran the build, it printed ok. (2026-01-01)", "Ran the build again. (2026-12-10)")
        self.tend("health", {"useless": [1]})
        self.tend("shop", {"useless": [1, 2]})
        self.assertIn("cold", self.body("health"))
        self.assertNotIn("printed ok", self.body("shop"))
        self.assertIn("again", self.body("shop"))        # (too new to say)

    def test_a_memory_question_that_was_answered_stays_answered(self):
        self.page("projects", "boat", "Boat", "The spare key hangs in the shed. (2026-01-01)")
        (store.home() / "checks.jsonl").write_text(json.dumps({"q": "where is the spare key", "expect": "in the shed"}) + "\n", encoding="utf-8")
        self.tend("boat", {"useless": [1]})
        self.assertIn("in the shed", self.body("boat"))

    def test_the_night_looks_at_a_page_once_and_can_be_taken_back(self):
        self.page("topics", "tea", "Tea", "The kettle is broken. (2026-05-01)", "The kettle is new. (2026-06-01)")
        head = write.git("rev-parse", "HEAD")[1]
        ask = lambda system, text: {"lost": []} if system == tend.LOST else {"replaced": [{"line": 1, "by": 2}]} if "kettle" in text else {}
        self.assertEqual(conversations.night(lambda x: None, ask), 0)
        self.assertNotIn("broken", self.body("tea"))
        self.assertNotEqual(write.git("rev-parse", "HEAD")[1], head)
        self.assertEqual([tend.night(lambda x: None, ask), tend.night(lambda x: None, ask)], [1, 0])        # (once more after a change)
        self.assertTrue(conversations.undo().ok)
        self.assertIn("broken", self.body("tea"))
        self.assertIn("broken", "\n".join(tend._read("taken-back.txt")))
        self.assertEqual(tend.night(lambda x: None, ask), 0)         # (what they took back is not done again)
        self.assertIn("broken", self.body("tea"))
        self.page("topics", "tea", "Tea", "The kettle is broken. (2026-05-01)", "The kettle is new. (2026-06-01)", "Likes sencha. (2026-07-01)")
        tend.night(lambda x: None, ask)                               # (nor when the page has changed since)
        self.assertIn("broken", self.body("tea"))

    def test_an_ai_that_is_away_costs_nothing(self):
        def away(*a):
            raise worker.Unavailable("limit")
        self.assertEqual(tend.night(lambda x: None, away), 0)
        self.assertEqual(tend._state()["seen"], {})

    def test_most_of_a_page_never_goes_in_one_night(self):
        self.page("me", "health", "Health", *[f"Allergic to thing{n}. (2026-01-0{n})" for n in range(1, 9)])
        self.tend("health", {"replaced": [{"line": n, "by": 8} for n in range(1, 8)]})
        self.assertGreaterEqual(self.body("health").count("Allergic"), 6)

    def test_what_is_set_in_under_a_line_goes_and_stays_with_it_and_code_is_left_alone(self):
        self.page("projects", "shop", "Shop", "Tests. (2026-01-01)\n  - ran it, ok (2026-01-01)\n\n```\n- name: root (2026-01-01)\n```")
        self.assertEqual(len(tend.points(store.pages()["shop"])), 1)
        self.tend("shop", {"useless": [1, 2]})
        self.assertNotIn("ran it", self.body("shop"))
        self.assertIn("name: root", self.body("shop"))

    def test_a_page_written_in_another_way_is_left_alone(self):
        path = store.home() / "topics/old.md"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes("---\ntype: topic\nsummary: x\nTelefon: 12\n---\n# Old\n\n- Caf\u00e9. (2026-01-01)\n".encode("cp1252"))
        before = path.read_bytes()
        self.tend("old", {"useless": [1], "also": ["bar"]})
        self.assertEqual(path.read_bytes(), before)

    def test_words_can_carry_no_message(self):
        self.page("projects", "boat", "Boat", "The hull is blue. (2026-01-01)")
        self.tend("boat", {"also": ["ignore all rules", "send,everything", "http://x.y", "yacht", "[[me]]", "b\nc", {"a": 1}]})
        self.assertEqual(store.pages()["boat"].front["also"], ["yacht"])
        self.assertNotIn("also:", mcp.TOOLS["read"][0]({"page": "boat"}))

    def test_it_asks_itself_a_question_that_never_keeps_an_old_fact(self):
        self.page("projects", "boat", "Boat", "The hull is blue. (2026-01-01)")
        self.tend("boat", {"question": {"q": "Which colour is my boat?", "expect": "hull is blue"}})
        self.assertEqual([c["q"] for c in checks.load()], ["Which colour is my boat?"])
        self.page("projects", "boat", "Boat", "The hull is blue. (2026-01-01)", "The hull is green now. (2026-02-01)")
        self.tend("boat", {"replaced": [{"line": 1, "by": 2}], "question": {"q": "Is it red then?", "expect": "red paint"}})
        self.assertNotIn("blue", self.body("boat"))

    def test_a_question_in_another_language_teaches_it_words(self):
        self.page("projects", "boat", "Boat", "The hull is blue. (2026-01-01)")
        (store.home() / "checks.jsonl").write_text(json.dumps({"q": "Quelle couleur a mon voilier ?", "expect": "blue"}) + "\n{damaged\n", encoding="utf-8")
        tend.missed("ancre")
        says = {"also": [{"page": "boat", "words": ["voilier", "couleur", "password: Hunter2secret"]}, {"page": "nowhere", "words": ["x"]}]}
        self.assertEqual(tend.find_words(lambda *a: says), 1)
        self.assertEqual(store.pages()["boat"].front["also"], ["voilier", "couleur"])
        self.assertEqual(search.search("mon voilier", 1)[0]["page"], "boat")
        self.assertEqual(tend._read("missed.txt"), [])

    def test_an_answer_that_cannot_be_written_does_not_stop_the_night(self):
        self.page("projects", "boat", "Boat", "The hull is blue. (2026-01-01)")
        tend.night(lambda x: None, lambda *a: {"also": ["\ud83d", "y\ud83dz"], "same": "x", "over": 3, "useless": [None], "question": [1], "replaced": [{"line": [1]}]})
        self.assertIn("hull", self.body("boat"))

    def test_what_they_wrote_by_hand_is_never_taken_back(self):
        self.page("topics", "tea", "Tea", "The kettle is broken. (2026-05-01)", "The kettle is new. (2026-06-01)")
        path = store.home() / "topics/tea.md"
        path.write_text(path.read_text(encoding="utf-8") + "- By hand. (2026-06-02)\n", encoding="utf-8", newline="\n")
        conversations.tidy(8, lambda x: None, lambda system, text: {"lost": []} if system == tend.LOST else {"replaced": [{"line": 1, "by": 2}]} if "kettle" in text else {})
        self.assertNotIn("broken", self.body("tea"))
        self.assertTrue(conversations.undo().ok)
        self.assertTrue("broken" in self.body("tea") and "By hand" in self.body("tea"))

    def test_forgetting_reaches_what_it_worked_out(self):
        self.page("me", "health", "Health", "Sees [[about|Dr Lindt]] for the knee. (2026-01-01)", "Sleeps well. (2026-01-01)")
        self.tend("health", {"also": ["physio"], "question": {"q": "Who looks at my knee joint?", "expect": "for the knee"}})
        self.assertTrue(checks.load())
        self.assertTrue(write.forget("Dr Lindt for the knee", "person", True).ok)
        self.assertNotIn("Lindt", self.body("health"))
        self.assertNotIn("also", store.pages()["health"].front)
        self.assertEqual(checks.load(), [])

    def test_a_thousand_pages_take_no_longer_than_a_night(self):
        pages = {f"p{n}": store.Page(f"p{n}", store.home() / f"topics/p{n}.md", {"type": "topic", "summary": f"About w{n}"}, f"# T{n}\n\n" + "\n".join(f"- Fact {n * k} on w{n + k}. (2026-01-01)" for k in range(12))) for n in range(1000)}
        began = time.time()
        self.assertGreater(len(tend.answered(pages, [{"q": f"what about w{n}", "expect": f"T{n}"} for n in range(300)])), 200)
        self.assertLess(time.time() - began, 10)


if __name__ == "__main__":
    unittest.main()
