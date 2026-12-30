"""python -m unittest discover app/core/memory/brain/tests        (made-up people and notes only)"""
import os
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from brain import checks, feed, store  # noqa: E402
from brain.search import SECTION, search, words  # noqa: E402

PAGE = "---\ntype: {type}\nsummary: {summary}\nupdated: 2026-01-02\nfrom: [test]\n---\n# {title}\n\n{body}\n"


def agrees(system, text):
    """A second reading that strikes nothing out."""
    return {str(n): feed.SAYS for n in range(1, 1 + len(re.findall(r"(?m)^\d+\. ", text.partition("\nTHE STATEMENTS\n")[2])))}


def checked(case):
    """A test's made-up reader is asked once; what checks it is `second`."""
    struck, case.second = feed._struck, agrees
    second = mock.patch.object(feed, "_struck", lambda answer, name, day, talk, ask: struck(answer, name, day, talk, lambda *a: case.second(*a)))
    second.start()
    case.addCleanup(second.stop)


class Case(unittest.TestCase):
    def setUp(self):
        checked(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        before = os.environ.get("BRAIN_HOME")
        os.environ["BRAIN_HOME"] = str(self.home)
        self.addCleanup(lambda: os.environ.pop("BRAIN_HOME") if before is None else os.environ.__setitem__("BRAIN_HOME", before))
        self.page("me/about.md", "me", "Who Sam is", "Sam", "Lives with [[robin]], likes [[sailing]].")
        self.page("people/robin.md", "person", "Sam's flatmate Robin", "Robin", "Moved in with Sam in May 2024. Back to [[about]].")
        self.page("topics/sailing.md", "topic", "Boats Sam looked at", "Sailing", "## Boats\nThe Kestrel 22 was the best.\n\n## Knots\nBowline first.")

    def page(self, where, kind, summary, title, body):
        path = self.home / where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(PAGE.format(type=kind, summary=summary, title=title, body=body), encoding="utf-8")


class Pages(Case):
    def test_sound_pages_have_no_problems(self):
        self.assertEqual(store.problems(store.pages()), [])

    def test_a_broken_link_a_lonely_page_and_a_wrong_folder_are_reported(self):
        self.page("projects/boat.md", "topic", "A boat", "Boat", "See [[nowhere]].")
        said = "\n".join(store.problems(store.pages()))
        for part in ("links to nowhere", "nothing links to it", "is a topic in the folder projects"):
            self.assertIn(part, said)

    def test_two_pages_of_one_name_are_reported_and_both_found(self):
        self.page("people/sailing.md", "person", "x", "x", "Zeppelin.")
        self.assertIn("another page is called sailing", "\n".join(store.problems(store.pages())))
        self.assertEqual(search("zeppelin")[0]["type"], "person")

    def test_the_map_names_every_page(self):
        text = store.index(store.pages())
        for page in ("about", "robin", "sailing"):
            self.assertIn(f"[[{page}]]", text)


class Search(Case):
    def test_finds_the_page_by_its_text_its_name_and_its_summary(self):
        for question in ("which boat was best", "who is Robin", "flatmate"):
            self.assertTrue(search(question), question)
        self.assertEqual(search("who is my flatmate")[0]["page"], "robin")

    def test_accents_endings_and_german_s(self):
        self.assertEqual(words("Chêne"), words("chene"))
        self.assertEqual(words("move"), words("moved"))
        self.assertEqual(words("Straße"), words("strasse"))

    def test_a_long_section_keeps_all_of_its_text(self):
        body = "\n".join(f"- item number{i}x of the list" for i in range(300))
        self.page("topics/long.md", "topic", "A long list", "Long", body)
        for i in (0, 150, 299):
            hit = search(f"number{i}x")
            self.assertTrue(hit and f"number{i}x" in hit[0]["text"], i)
            self.assertLessEqual(len(hit[0]["text"]), SECTION)

    def test_a_page_about_it_stands_before_the_days_that_mention_it(self):
        self.page("me/cooking.md", "me", "What they cook and eat", "Cooking", "- Fish on Fridays.\n" + "- A flat pan is enough, and a sharp knife from the shop in Oslo.\n" * 5)
        for day in range(1, 7):
            self.page(f"log/{date.today() - timedelta(days=day)}.md", "log", "What happened", "A day", "- 10:00 my-ai: Talked about what to cook on the boat.\n- 11:00 my-ai: Cooking was put off.")
        self.assertEqual(search("what do I cook")[0]["page"], "cooking")
        self.assertEqual(search("was cooking put off")[0]["type"], "log")        # (what only a day says is found there)

    def test_the_day_that_says_more_of_it_stands_before_the_page(self):
        self.page("topics/boat.md", "topic", "The boat and its mooring", "The boat", "- The boat lies in Oslo. The mooring of the boat is paid.")
        for day in range(1, 9):
            self.page(f"log/{date.today() - timedelta(days=day)}.md", "log", "What happened", "A day", "- 10:00 my-ai: " + ("The boat was painted, and we decided to keep the mooring." if day < 7 else "Nothing much."))
        self.assertEqual(search("what did we decide on the boat mooring")[0]["type"], "log")

    def test_the_answer_may_stand_in_the_third_piece_of_the_page(self):
        fill = "The harbour and the moorings were looked at once more. " * 20
        self.page("topics/harbour.md", "topic", "The harbour", "Harbour", "\n\n".join(f"## Part {n}\n{fill}\n- {line}" for n, line in enumerate(("Fees: harbour moorings.", "Harbour moorings.", "A mooring costs 300."), 1)))
        self.assertEqual([h["page"] for h in search("harbour moorings", 5)].count("harbour"), 3)
        self.assertIn("costs 300", "".join(h["text"] for h in search("harbour moorings", 5)))

    def test_nothing_known_is_nothing(self):
        self.assertEqual(search("zeppelin"), [])
        self.assertEqual(search("what is the"), [])

    def test_memory_questions(self):
        (self.home / "checks.jsonl").write_text('{"q": "best boat", "expect": ["Kestrel"]}\n{"q": "best boat", "expect": "Titanic"}\n', encoding="utf-8")
        asked, failed = checks.run()
        self.assertEqual((len(asked), [c["expect"] for c in failed]), (2, ["Titanic"]))


if __name__ == "__main__":
    unittest.main()
