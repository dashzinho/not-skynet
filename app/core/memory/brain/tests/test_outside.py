"""What is changed in the pages past the program (outside.py): made-up people, no AI."""
import contextlib
import io
import json
import os
import time
from unittest import mock

import test_framework
from test_framework import Framework

from brain import __main__ as command
from brain import conversations, feed, health, outside, settings, store, write

del test_framework          # (its own tests are not run here once more)


class Outside(Framework):
    def setUp(self):
        super().setUp()
        self.told = []
        outside.step(self.told.append)
        self.start = self.text("sailing")

    def edit(self, name, text, old=True):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        if old:
            os.utime(path, (time.time() - 300,) * 2)
        return path

    def kept(self):
        return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(outside.folder().glob("*.json"))]

    def waits(self):
        return "".join(f.read_text(encoding="utf-8") for f in (self.home / "conversations/outside").glob("*.jsonl"))

    def clean(self):
        return [line for line in self.git("status", "--porcelain").splitlines() if "conversations" not in line]

    def test_a_changed_page_goes_back_whole_is_kept_and_what_is_new_waits_to_be_read(self):
        self.edit("topics/sailing.md", self.start + "- The Tern 30 costs CHF 9000. (2026-01-03)\n")
        outside.step(self.told.append)
        self.assertEqual(self.text("sailing"), self.start)
        self.assertEqual(self.clean(), [])
        self.assertIn("Tern 30", self.kept()[0]["after"])
        self.assertIn("Tern 30", self.waits())
        self.assertNotIn("Kestrel", self.waits())                # only what is new
        self.assertNotIn("Tern", " ".join(self.told))            # the log has no word of it
        self.assertNotIn("Tern", self.git("log", "--all", "-p"))
        self.assertEqual([p["name"] for p in health.plugs()], [])
        self.assertFalse([w for w in health.state()["wrong"] if "outside" in w])

    def test_nobody_signed_it_so_it_is_never_taken_for_their_word(self):
        self.edit("me/about.md", self.text("about") + "- Is allergic to nuts. (2026-01-03)\n")
        self.edit("topics/sailing.md", self.start + "- The Tern 30 has a new mast. (2026-01-03)\n")
        outside.step(self.told.append)

        def ask(system, text):
            return {"facts": [{"page": "about", "fact": "Is allergic to nuts.", "quote": "Is allergic to nuts."}, {"page": "sailing", "fact": "The Tern 30 has a new mast.", "quote": "The Tern 30 has a new mast."}]}
        conversations.night(self.told.append, ask)
        self.assertNotIn("nuts", self.text("about"))
        self.assertIn("The Tern 30 has a new mast.", self.text("sailing"))
        self.assertEqual(self.git("log", "-1", "--format=%an", "--", "topics/sailing.md"), "outside")
        self.assertIn("nuts", json.dumps(self.kept()))           # it is not lost
        self.assertEqual(self.waits(), "")
        self.assertNotIn("person", self.git("log", "--format=%an"))

    def test_a_page_taken_away_comes_back_and_a_new_one_goes_through_the_reading(self):
        (self.home / "people/robin.md").unlink()
        self.edit("topics/knots.md", "---\ntype: topic\nsummary: Knots\nupdated: 2026-01-03\nfrom: [x]\n---\n# Knots\n\n- Bowline first.\n")
        outside.step(self.told.append)
        self.assertIn("Robin", self.text("robin"))
        self.assertNotIn("knots", store.pages())
        self.assertIn("Bowline", self.waits())
        self.assertEqual(self.clean(), [])
        self.assertEqual({x["page"] for x in self.kept()}, {"people/robin.md", "topics/knots.md"})

    def test_what_another_program_committed_is_taken_back_and_the_programs_own_stays(self):
        write.remember("The harbour opens at 7.", "sailing", "my-ai", "a talk")
        self.edit("topics/sailing.md", self.text("sailing") + "- The Tern 30 is sold. (2026-01-03)\n")
        self.git("-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qam", "tidy")
        outside.step(self.told.append)
        self.assertIn("The harbour opens at 7.", self.text("sailing"))
        self.assertNotIn("Tern", self.text("sailing"))
        self.assertIn("Tern 30 is sold", self.waits())
        self.assertEqual(self.clean(), [])
        head = self.git("rev-parse", "HEAD")
        outside.step(self.told.append)                           # once
        self.assertEqual((self.git("rev-parse", "HEAD"), len(self.kept())), (head, 1))

    def test_the_program_does_not_write_over_or_into_such_a_change(self):
        self.edit("topics/sailing.md", self.start + "- The Tern 30 leaks. (2026-01-03)\n", old=False)
        outside.step(self.told.append)                           # (somebody may still be writing in it)
        self.assertIn("Tern", self.text("sailing"))
        with self.assertRaises(write.Busy):
            write.remember("The harbour opens at 7.", "sailing", "my-ai", "a talk")
        self.assertEqual(self.text("sailing"), self.start)
        self.assertTrue(write.remember("The harbour opens at 7.", "sailing", "my-ai", "a talk").ok)
        self.assertNotIn("Changed by hand", self.git("log", "--format=%s"))
        self.assertEqual(len(self.kept()), 1)

    def test_before_a_night_nobodys_last_minute_is_waited_for(self):
        self.edit("topics/sailing.md", self.start + "- The Tern 30 leaks. (2026-01-03)\n", old=False)
        outside.step(self.told.append, at_once=True)
        self.assertEqual(self.text("sailing"), self.start)

    def test_what_is_there_the_first_time_and_what_is_no_page_is_left_alone(self):
        (settings.folder() / "outside.json").unlink()
        self.edit("topics/sailing.md", self.start + "- From before.\n")
        write.save({self.home / "topics/other.md": self.start.replace("# Sailing", "# Other")}, "brain", "x")
        outside.step(self.told.append)
        self.assertIn("From before", self.text("sailing"))
        self.edit(".obsidian/app.json", "{}")
        self.edit("notes.txt", "mine")
        outside.step(self.told.append)
        self.assertTrue((self.home / ".obsidian/app.json").exists() and (self.home / "notes.txt").exists())

    def test_a_private_paper_pasted_in_is_kept_and_shown_to_no_ai(self):
        self.edit("topics/sailing.md", self.start + "Bank statement\nBalance CHF 12\n")
        outside.step(self.told.append)
        self.assertEqual(self.waits(), "")
        self.assertIn("Balance", self.kept()[0]["after"])

    def test_after_forgetting_nothing_of_it_is_left_there_and_the_new_history_is_no_change(self):
        self.edit("topics/sailing.md", self.start + "- The Zanzibar trip is off. (2026-01-03)\n")
        outside.step(self.told.append)
        self.assertTrue(write.forget("Zanzibar", "person", True).ok)
        everything = "".join(f.read_text(encoding="utf-8", errors="replace") for d in (settings.folder(), self.home / "conversations") for f in d.rglob("*") if f.is_file())
        self.assertNotIn("Zanzibar", everything)
        n = len(self.kept())
        outside.step(self.told.append)
        self.assertEqual(len(self.kept()), n)
        self.assertEqual(self.clean(), [])

    def test_the_night_and_its_undo_leave_nothing_to_take_back(self):
        feed.plug("my-ai")
        write.put(self.home / "conversations/my-ai/a.jsonl", json.dumps({"at": time.time(), "who": "person", "text": "The Tern 30 is mine now"}) + "\n")
        with mock.patch.object(command.settings, "resting", lambda: False):
            conversations.night(self.told.append, lambda s, t: {"facts": [{"page": "sailing", "fact": "The Tern 30 is mine now.", "quote": "The Tern 30 is mine now"}]})
        self.assertIn("Tern", self.text("sailing"))
        outside.step(self.told.append)
        conversations.undo()
        self.assertNotIn("Tern", self.text("sailing"))
        outside.step(self.told.append)
        self.assertEqual(self.kept(), [])

    def test_it_can_be_looked_up(self):
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with contextlib.redirect_stdout(out):
            command.main(["outside"])
            self.edit("topics/sailing.md", self.start + "- The Tern 30 leaks. (2026-01-03)\n")
            outside.step(self.told.append)
            command.main(["outside"])
        out.flush()
        said = out.buffer.getvalue().decode("utf-8")
        self.assertIn("Nothing was changed from outside.", said)
        self.assertIn("topics/sailing.md: 1 new line, waits for tonight", said)
