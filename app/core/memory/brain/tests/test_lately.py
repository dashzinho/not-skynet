"""What came in this week and where from: app/core/memory/read/lately.py, out of the history (made-up people and notes only)."""
import os
import subprocess
import sys
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from test_brain import ROOT
from test_framework import Framework

from brain import lately, store, write

TODAY, LONG = date.today().isoformat(), "2020-01-02"


class Week(Framework):
    """The brain of Framework began long ago; what each test commits is of now, unless it says when."""

    def setUp(self):
        super().setUp()
        self.git("-c", "user.name=sam", "-c", "user.email=s@s", "commit", "-q", "--amend", "-m", "start", when=LONG)

    def git(self, *a, when=""):
        env = {**os.environ, **({"GIT_COMMITTER_DATE": f"{when}T12:00:00", "GIT_AUTHOR_DATE": f"{when}T12:00:00"} if when else {})}
        return subprocess.run(["git", "-C", str(self.home), *a], capture_output=True, text=True, encoding="utf-8", env=env).stdout.strip()

    def came(self, days=7):
        """{the line: who brought it}"""
        return {x["line"]: x["by"] for x in lately.week(days)["lines"]}

    def put(self, name, was, now, by, why="x", when=""):
        page = store.pages()[name]
        page.path.write_text(page.path.read_text(encoding="utf-8").replace(was, now), encoding="utf-8", newline="\n")
        self.git("add", "-A")
        self.git("-c", f"user.name={by}", "-c", "user.email=ai@localhost", "commit", "-qm", why, when=when)

    def test_every_line_is_there_with_who_brought_it(self):
        write.remember("Has a red kayak.", "sailing", "my-ai", "a talk", True)
        write.remember("Plays the cello.", "robin", "claude-code", "a talk", True)
        write.create("topic", "Bread", "How Sam bakes", ["The dough rests a night.", "Rye is best."], "claude-code", "a talk")
        self.put("sailing", "- The Kestrel", "- The harbour is full in June.\n- The Kestrel", "person", "Changed by hand")
        week = lately.week()
        self.assertEqual({(x["page"], x["line"]): x["by"] for x in week["lines"]}, {("sailing", "Has a red kayak."): "my-ai", ("robin", "Plays the cello."): "claude-code",
                         ("bread", "The dough rests a night."): "claude-code", ("bread", "Rye is best."): "claude-code", ("sailing", "The harbour is full in June."): "person"})
        self.assertEqual((week["wrong"], week["began"], week["cleared"]), ("", "", False))
        kayak = next(x for x in week["lines"] if "kayak" in x["line"])
        self.assertEqual((sorted(kayak), kayak["said"]), (["by", "learnt", "line", "page", "said"], TODAY))
        self.assertLess(abs(datetime.now() - datetime.fromisoformat(kayak["learnt"])), timedelta(minutes=2))

    def test_what_is_older_than_the_week_is_not_in_it(self):
        self.put("sailing", "- The Kestrel", "- Has a dinghy.\n- The Kestrel", "my-ai", when=(date.today() - timedelta(days=9)).isoformat())
        write.remember("Has a red kayak.", "sailing", "my-ai", "a talk", True)
        self.assertEqual((list(self.came()), sorted(self.came(12))), (["Has a red kayak."], ["Has a dinghy.", "Has a red kayak."]))

    def test_a_name_at_the_keyboard_is_nobody_but_them(self):
        page = self.home / "topics/sailing.md"
        page.write_text(page.read_text(encoding="utf-8").replace("- The Kestrel", "- Has a dinghy.\n- The Kestrel"), encoding="utf-8", newline="\n")
        self.git("-c", "user.name=Sam Hale", "-c", "user.email=s@s", "commit", "-qam", "x")
        self.assertEqual(self.came(), {"Has a dinghy.": "person"})

    def test_the_newest_is_first(self):
        for n, day in enumerate((4, 2, 3)):
            self.put("sailing", "- The Kestrel", f"- Sail {n} is mended.\n- The Kestrel", "my-ai", when=(date.today() - timedelta(days=day)).isoformat())
        self.assertEqual(list(self.came()), ["Sail 1 is mended.", "Sail 2 is mended.", "Sail 0 is mended."])

    def test_a_page_with_a_new_name_brings_nothing(self):
        write.remember("Has a red kayak.", "sailing", "my-ai", "a talk", True)
        self.git("mv", "topics/sailing.md", "topics/boats.md")
        self.git("-c", "user.name=upkeep", "-c", "user.email=ai@localhost", "commit", "-qam", "sailing is called boats")
        self.assertEqual([(x["page"], x["line"], x["by"]) for x in lately.week()["lines"]], [("boats", "Has a red kayak.", "my-ai")])

    def test_a_line_that_the_upkeep_words_anew_or_moves_keeps_where_it_is_from(self):
        write.remember("Has a red kayak that leaks at the stern.", "sailing", "my-ai", "a talk", True)
        self.put("sailing", "- Has a red kayak that leaks at the stern.", "- Has a red kayak, it leaks at the stern.", "upkeep")
        self.put("sailing", "- The Kestrel 22 was the best.", "- The Kestrel 22 was the best boat.", "upkeep")
        self.assertEqual(self.came(), {"Has a red kayak, it leaks at the stern.": "my-ai"})
        line = next(x for x in self.text("sailing").splitlines() if "red kayak" in x)
        robin = store.pages()["robin"].path
        robin.write_text(robin.read_text(encoding="utf-8").rstrip() + f"\n{line}\n- The Kestrel 22 was the best boat. ({LONG})\n", encoding="utf-8", newline="\n")
        self.put("sailing", line + "\n", "", "upkeep")
        self.assertEqual({(x["page"], x["line"]): x["by"] for x in lately.week()["lines"]}, {("robin", "Has a red kayak, it leaks at the stern."): "my-ai"})

    def test_a_line_they_put_right_by_hand_is_theirs(self):
        """A figure or a "not" is most of the words again, and another fact."""
        write.remember("The mooring costs 40 a month.", "sailing", "my-ai", "a talk", True)
        self.put("sailing", "costs 40 a", "costs 90 a", "person", "Changed by hand")
        self.put("sailing", "was the best", "was not the best", "person", "Changed by hand")
        self.assertEqual(self.came(), {"The mooring costs 90 a month.": "person", "The Kestrel 22 was not the best.": "person"})

    def test_the_same_words_on_two_pages_are_two_lines(self):
        self.put("sailing", "- The Kestrel", "- Is paid.\n- The Kestrel", "my-ai")
        robin = store.pages()["robin"].path
        robin.write_text(robin.read_text(encoding="utf-8").rstrip() + "\n- Is paid.\n- The Kestrel 22 was the best.\n", encoding="utf-8", newline="\n")
        self.git("add", "-A"), self.git("-c", "user.name=claude-code", "-c", "user.email=ai@localhost", "commit", "-qm", "x")
        both = lambda: {(x["page"], x["line"]): x["by"] for x in lately.week()["lines"]}
        self.assertEqual(both(), {("sailing", "Is paid."): "my-ai", ("robin", "Is paid."): "claude-code", ("robin", "The Kestrel 22 was the best."): "claude-code"})
        self.put("robin", "- Is paid.", "- It is paid.", "upkeep")
        self.assertEqual(both()["robin", "It is paid."], "claude-code")

    def test_a_brain_without_a_first_commit_is_only_empty(self):
        new = self.home.parent / "new"
        subprocess.run(["git", "init", "-q", str(new)], capture_output=True)
        with mock.patch.dict(os.environ, BRAIN_HOME=str(new)):
            week = lately.week()
        self.assertEqual((week["lines"], week["wrong"]), ([], ""))

    def test_a_line_that_was_put_right_by_what_they_said_is_new(self):
        self.put("sailing", "- The Kestrel 22 was the best.", "- The Kestrel 24 was the best.", "my-ai")
        self.assertEqual(self.came(), {"The Kestrel 24 was the best.": "my-ai"})

    def test_what_was_taken_out_and_put_back_is_no_news(self):
        self.put("sailing", "- The Kestrel 22 was the best. (2026-01-02)", "- Nothing here.", "upkeep")
        self.put("sailing", "- Nothing here.", "- The Kestrel 22 was the best. (2026-01-02)", "person")
        self.assertEqual(self.came(), {})

    def test_a_new_day_on_a_line_is_no_news_and_a_line_over_several_is_whole(self):
        self.put("sailing", "(2026-01-02)", f"({TODAY})", "my-ai")
        self.put("sailing", "- The Kestrel", f"- Sails to the island\n  every summer. ({TODAY})\n- The Kestrel", "my-ai")
        self.assertEqual([(x["line"], x["said"]) for x in lately.week()["lines"]], [("Sails to the island every summer.", TODAY)])

    def test_a_brain_that_began_this_week_says_from_the_start(self):
        self.git("-c", "user.name=sam", "-c", "user.email=s@s", "commit", "-q", "--amend", "-m", "start")
        write.remember("Has a red kayak.", "sailing", "my-ai", "a talk", True)
        week = lately.week()
        self.assertEqual({x["line"]: x["by"] for x in week["lines"]}, {"Has a red kayak.": "my-ai", "The Kestrel 22 was the best.": "the start", "Moved in with Sam in May 2024.": "the start",
                         "Lives with [[robin]], likes [[sailing]].": "the start", "Works at the harbour.": "the start"})
        self.assertEqual((week["began"][:10], week["cleared"]), (TODAY, False))

    def test_after_a_forgetting_nobody_is_named_who_is_not_known(self):
        write.remember("Has a red kayak.", "sailing", "my-ai", "a talk", True)
        write.remember("Owes a pie to Zed.", "sailing", "my-ai", "a talk", True)
        self.assertTrue(write.forget("pie to Zed", "person", True).ok)
        write.remember("Plays the cello.", "robin", "claude-code", "a talk", True)
        week = lately.week()
        self.assertTrue(week["cleared"])
        self.assertEqual({x["line"]: (x["by"], x["learnt"][:10]) for x in week["lines"]}, {"Has a red kayak.": ("", ""), "Plays the cello.": ("claude-code", TODAY)})

    def test_a_copy_without_its_older_part_knows_no_start(self):
        write.remember("Has a red kayak.", "sailing", "my-ai", "a talk", True)
        near = self.home.parent / "near"
        subprocess.run(["git", "clone", "-q", "--depth", "1", self.home.as_uri(), str(near)], capture_output=True)
        with mock.patch.dict(os.environ, BRAIN_HOME=str(near)):
            week = lately.week()
        self.assertEqual((week["cleared"], {x["line"]: x["by"] for x in week["lines"]}), (True, {"Has a red kayak.": ""}))

    def test_without_git_or_a_history_it_says_so(self):
        with mock.patch.object(lately.subprocess, "run", side_effect=FileNotFoundError):
            week = lately.week()
        self.assertEqual(week["lines"], [])
        self.assertIn("Git is not on this computer", week["wrong"])
        with mock.patch.object(lately.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 1)):
            self.assertIn("cannot be read right now", lately.week()["wrong"])
        (self.home / ".git").rename(self.home.parent / "elsewhere")
        self.assertIn("keeps no history", lately.week()["wrong"])

    def test_a_paper_they_gave_it_is_named_as_one(self):
        self.put("sailing", "- The Kestrel", "- The policy ends in May.\n- The Kestrel", "brain", "Paper: policy")
        self.assertEqual(self.came(), {"The policy ends in May.": "papers"})

    def test_what_was_looked_up_says_so(self):
        looked = f"## Looked up: Hull paint\n\nLooked up by my-ai on {TODAY} 10:00, not said by the person (ref 0123456789ab).\n\n- Red lead costs 40.\n"
        self.put("sailing", f"{self.text('sailing').rstrip()}\n", f"{self.text('sailing').rstrip()}\n\n{looked}", "my-ai")
        self.assertEqual([(x["line"], x["looked"], x["finder"]) for x in lately.week()["lines"]], [("Red lead costs 40.", "Hull paint", "my-ai")])

    def test_a_line_that_looks_like_gits_own_is_a_line(self):
        self.put("sailing", "- The Kestrel", "-- a/x\n++ b/y\n@@ -1 +1 @@\n- Has a red kayak.\n- The Kestrel", "my-ai")
        self.put("sailing", "-- a/x\n++ b/y\n@@ -1 +1 @@\n", "", "upkeep")
        self.assertEqual(self.came(), {"Has a red kayak.": "my-ai"})

    def test_it_only_looks(self):
        write.remember("Has a red kayak.", "sailing", "my-ai", "a talk", True)
        every = lambda: {f: (f.stat().st_mtime_ns, f.stat().st_size) for f in self.home.parent.rglob("*") if f.is_file()}
        before = every()
        lately.week()
        self.assertEqual(every(), before)
        said = subprocess.run([sys.executable, "-c", "import sys; from brain import lately; lately.week(); print([m for m in sys.modules if m.startswith('brain.')])"], capture_output=True, text=True, cwd=ROOT).stdout
        self.assertEqual(said.strip(), "['brain.store', 'brain.settings', 'brain.lately']")        # (settings: where the receipts lie; nothing that writes a page)

    def test_it_is_quick_on_a_full_brain(self):
        """1,700 lines and a few hundred changes: a screen waits for it."""
        for n in range(17):
            self.page(f"topics/full-{n}.md", "topic", "Many lines", f"Full {n}", "\n".join(f"- Item {n}-{i} of the cargo is stowed below the {i * 7 % 13}th beam. ({TODAY})" for i in range(100)))
        self.git("add", "-A"), self.git("-c", "user.name=my-ai", "-c", "user.email=ai@localhost", "commit", "-qm", "x")
        for n in range(17):
            page = self.home / f"topics/full-{n}.md"
            page.write_text(page.read_text(encoding="utf-8").replace("is stowed", "lies stowed"), encoding="utf-8")
        self.git("-c", "user.name=upkeep", "-c", "user.email=ai@localhost", "commit", "-qam", "x")
        start = datetime.now()
        came = self.came()
        self.assertLess((datetime.now() - start).total_seconds(), 5)
        self.assertEqual((len(came), set(came.values())), (1700, {"my-ai"}))


del Framework        # (its own tests run where it is)

if __name__ == "__main__":
    unittest.main()
