"""How the brain stands, for a screen that shows it (`brain counts`): numbers and yes or no, the name of the AI that reads,
and nothing else. It writes nothing, and anyone may ask (made-up people and papers only; no AI is called)."""
import contextlib
import hashlib
import io
import json
import time
from pathlib import Path
from unittest import mock

from test_framework import Framework

from brain import __main__ as command
from brain import intake, settings, store, write

# what must never be in the answer: names of pages, of papers and of folders, and what was asked or said
SAID = ("sam", "robin", "sailing", "kestrel", "harbour", "lease", "payslip", "which boat", "about")


class Counts(Framework):
    def setUp(self):
        super().setUp()
        self.papers = self.home.parent / "harbour-papers"
        self.papers.mkdir()
        write.put(settings.folder() / "settings.json", json.dumps({"papers": True, "looks": True, "tends": True, "reads": ["13:00", "22:00"], "worker": "ollama", "model": "fennel-small",
                                                                   "sources": {"documents": "nightly"}, "folders": [str(self.papers)]}))
        about = self.home / "me/about.md"
        about.write_text(about.read_text(encoding="utf-8").replace("type: me", "type: me\npersonal: true"), encoding="utf-8")
        (self.home / "checks.jsonl").write_text(json.dumps({"q": "Which boat was the best?", "expect": "Kestrel 22"}) + "\n" + json.dumps({"q": "Who repaired the sail?", "expect": "Nobody at all"}) + "\n", encoding="utf-8")
        settings.note(json.dumps({"at": round(time.time()) - 86400 * 2, "read": 9, "pages": 9, "looked": 9, "tended": True}), "nights.jsonl")
        settings.note(json.dumps({"at": round(time.time()) - 3600, "read": 3, "pages": 5, "looked": 8, "tended": True}), "nights.jsonl")
        for where, name, state in ((intake.files(), "lease-harbour-homes.pdf", "filed"), (intake.files(), "sailing-club.pdf", "filed"), (intake.files(), "robin-letter.pdf", "failed"), (intake.held(), "payslip-sam.pdf", "held")):
            write.put(where / name[:5] / "item.json", json.dumps({"id": name[:5], "name": name, "state": state, "added": "2026-01-02"}))

    def ask(self):
        """What the command prints, and what it gave back."""
        with mock.patch.object(command, "at_keyboard", lambda: False), contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")) as out:
            code = command.main(["counts"])
            out.flush()
        return out.buffer.getvalue().decode("utf-8"), code

    def everything(self):
        """Every file of the pages and of the settings: where it is, when it was changed and what is in it."""
        return {str(f): (f.stat().st_mtime_ns, hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(Path(self.home.parent).rglob("*")) if f.is_file()}

    def test_it_counts_and_anyone_may_ask(self):
        said, code = self.ask()
        self.assertEqual((code, len(said.splitlines())), (0, 1))
        c = json.loads(said)
        self.assertEqual(sorted(c), ["check", "groups", "last", "looks", "next", "pages", "papers", "reader", "running"])
        self.assertEqual({k: c["last"][k] for k in ("read", "pages", "tidied")}, {"read": 3, "pages": 5, "tidied": 8})
        self.assertLess(time.time() - c["last"]["at"], 4000)
        self.assertTrue(0 < c["next"] - time.time() <= 86400)
        self.assertEqual(c["papers"], {"on": True, "filed": 2, "held": 1})
        self.assertEqual((c["looks"], c["running"]), ({"on": True}, False))
        self.assertEqual(c["pages"], {"all": len(store.pages()), "personal": 1, "projects": sum(p.type == "project" for p in store.pages().values())})
        self.assertEqual(c["check"], {"asked": 2, "answered": 1})
        self.assertEqual(c["reader"], {"name": "fennel-small, on this PC", "leaves": False, "meanwhile": False})

    def test_a_night_that_only_read_tidied_nothing(self):
        settings.note(json.dumps({"at": round(time.time()), "read": 1, "pages": 2, "looked": 4, "tended": False}), "nights.jsonl")
        self.assertEqual(json.loads(self.ask()[0])["last"]["tidied"], 0)

    def test_a_brain_that_never_read_and_reads_elsewhere_for_now(self):
        (settings.folder() / "nights.jsonl").unlink()
        write.put(settings.folder() / "settings.json", json.dumps({"worker": "claude", "meanwhile": {"worker": "ollama", "model": "fennel-small"}}))
        c = json.loads(self.ask()[0])
        self.assertIsNone(c["last"])
        self.assertEqual((c["papers"]["on"], c["looks"]["on"]), (False, False))
        self.assertEqual(c["reader"], {"name": "fennel-small, on this PC", "leaves": False, "meanwhile": True})

    def test_it_tells_numbers_and_no_name_of_anything(self):
        said = self.ask()[0]

        def walk(value, key=""):
            if isinstance(value, dict):
                for k, v in value.items():
                    walk(v, k)
            else:       # (the one word in it is who reads: an AI, never a page or a paper)
                self.assertTrue(key == "name" or value is None or isinstance(value, (bool, int, float)), (key, value))
        walk(json.loads(said))
        for word in (*SAID, *store.pages(), self.papers.name, str(self.home.parent).lower()):
            self.assertNotIn(word.lower(), said.lower())

    def test_it_writes_nothing(self):
        before = self.everything()
        self.ask(), self.ask()
        self.assertEqual(self.everything(), before)
