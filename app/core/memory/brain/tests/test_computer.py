"""What the brain sees of a computer by looking itself: exact, on the right page, and nothing that is nobody's business."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from brain import computer, conversations, settings, start, store, tend, write  # noqa: E402

AT = "@"            # (an address in one piece would be taken for somebody's)


class Computer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.at = Path(self.tmp.name).resolve()
        os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(self.at / "Brain"), str(self.at / "set")
        self.assertTrue(start.start().ok)
        self.code, self.papers = self.at / "code", self.at / "papers"
        self.code.mkdir(), self.papers.mkdir()
        self.set(looks=True, projects=str(self.code))
        for name, what in (("programs", ["Paint Box"]), ("games", ["Boat Race (Steam, last played 2026-12-01)"]), ("shelves", [self.papers])):
            p = mock.patch.object(computer, name, lambda what=what: what)
            p.start(), self.addCleanup(p.stop)

    def set(self, **more):
        write.put(settings.folder() / "settings.json", json.dumps(more))

    def page(self, name, body, **front):
        with write.lock():
            write.save({store.home() / "projects" / f"{name}.md": write.render({"type": "project", "summary": f"About {name}", "updated": "2026-10-01", "from": ["test"], **front}, body)}, "test", "page")

    def other(self, folder, name, title, **front):
        with write.lock():
            write.save({store.home() / folder / f"{name}.md": write.render({"type": store.FOLDERS[folder], "summary": f"About {title}", "updated": "2026-10-01", "from": ["test"], **front}, f"# {title}\n\n## Known\n\n- x")}, "test", "page")

    def body(self, name):
        return store.pages()[name].body

    def linked(self):
        """{what stands on a line of the page on this computer: the page that line links to}"""
        lines = (line[2:].partition(": [[") for line in self.body("this-computer").splitlines() if line.startswith("- "))
        return {name: to.removesuffix("]]") for name, _, to in lines}

    def repo(self, name, remote=f"https://sam:ghp_{'0123456789' * 2}{AT}github.com/sam/boat.git", readme="# Boat\n\n![x](y.png)\n\nPlans the building of a small boat."):
        d = self.code / name
        d.mkdir()
        (d / "README.md").write_text(readme, encoding="utf-8")
        for args in (["init", "-q"], ["remote", "add", "origin", remote], ["add", "."], ["-c", "user.name=s", "-c", "user.email=s", "commit", "-qm", "a"]):
            subprocess.run(["git", "-C", str(d), *args], check=True, capture_output=True)
        return d

    def look(self):
        self.told = []
        return computer.look(self.told.append)

    def test_a_project_page_says_where_it_is_and_what_they_said_is_untouched(self):
        d = self.repo("small-boat")
        self.page("small-boat", "# Small boat\n\n## Where it stands\n\n- The keel is laid. (2026-12-01)\n\n## Known\n\n- Oak only. (2026-11-01)")
        self.assertEqual(self.look(), 2)
        body = self.body("small-boat")
        self.assertIn(f"- In {d}\n- Online: https://github.com/sam/boat\n- Last changed on 20", body)
        self.assertIn("Its README says: Plans the building of a small boat.", body)
        self.assertNotIn("ghp_", body)
        self.assertTrue(body.index("keel") < body.index("Looked up") < body.index("## Known") < body.index("Oak only"))
        self.assertEqual(store.LOOKED.sub("", body).count("- "), 2)
        self.assertEqual(self.look(), 0)            # (nothing new: nothing written)
        write.remember("The mast is on order at the yard", "small-boat", "cli", "said")
        self.assertNotIn("mast", next(store.LOOKED.finditer(self.body("small-boat")))[0])

    def test_a_folder_goes_to_the_one_page_that_is_about_it_or_to_none(self):
        a, b, c, d = (self.repo(n) for n in ("one", "Second Thing", "tests", "stray"))
        self.page("engine", "# Engine\n\n## Known\n\n- x", path=str(a).replace("\\", "/"))
        self.page("second-thing", f"# Second\n\n## Known\n\n- Its tests are in {c}", path=str(b))
        self.page("engine-room", "# Engine room\n\n## Known\n\n- x", path=str(b)), self.page("second-thing-too", "# Too\n\n## Known\n\n- x", path=str(d)), self.page("stray-too", "# Too\n\n## Known\n\n- x", path=str(d))
        self.page("other", f"# Other\n\n## Known\n\n- Not {a}-old, nor {d}\n")
        self.page("another", f"# Another\n\n## Known\n\n- Beside {d}")
        self.look()
        self.assertIn(f"- In {a}\n", self.body("engine"))
        self.assertIn(f"- In {b}\n", self.body("second-thing"))
        self.assertIn(f"- In {c}\n", self.body("second-thing"))
        self.assertNotIn("Looked up", self.body("other") + self.body("another"))
        self.assertIn(f"- {d}, online: https://github.com/sam/boat", self.body("this-computer"))

    def test_documents_are_named_never_read_and_what_is_secret_not_even_named(self):
        for name in ("lease.pdf", "Passwords.docx", "recovery codes.txt", "api-key.txt", "my secrets/list.txt", "photo.jpg", "~$lease.docx", "deep/plan.md", "node_modules/x/notes.md", "tool/.git/x", "tool/manual.pdf"):
            (self.papers / name).parent.mkdir(parents=True, exist_ok=True)
            (self.papers / name).write_text("the hidden sentence", encoding="utf-8")
        with mock.patch("builtins.open", side_effect=AssertionError("opened")):
            places, names = computer.documents()
        self.assertEqual([n.rpartition(" (")[0] for n in sorted(names)], [f"{self.papers}: 1, the newest: lease.pdf", f"{self.papers / 'deep'}: 1, the newest: plan.md"])
        self.assertIn(": 6 documents (", places[0])
        self.look()
        self.assertTrue(store.pages()["this-computer"].personal)
        self.assertNotIn("hidden sentence", self.body("this-computer"))
        for title in ("### Games", "- Boat Race", "### Programs", "- Paint Box", "lease.pdf"):
            self.assertIn(title, self.body("this-computer"))

    def test_folders_are_told_and_no_number_of_an_account(self):
        for name in ("U00000000_20260101.pdf", "CH9300762011623852957.pdf", "trips/rome/hotel.pdf", "trips/oslo/ferry.pdf", "game/prefs.txt", *(f"jobs/firm {n}/cv.pdf" for n in range(9))):
            (self.papers / name).parent.mkdir(parents=True, exist_ok=True)
            (self.papers / name).write_text("x", encoding="utf-8")
        told = "\n".join(sorted(computer.documents()[1]))
        for there in (f"{self.papers / 'jobs'}: 9, the", f"{self.papers / 'trips' / 'rome'}: 1,", f"{self.papers / 'trips' / 'oslo'}: 1,", "U[number]_20260101.pdf"):
            self.assertIn(there, told)
        for no in ("0000000", "0076", "prefs"):
            self.assertNotIn(no, told)

    def test_what_is_gone_goes_and_what_could_not_be_seen_stays(self):
        d = self.repo("small-boat")
        self.page("small-boat", "# Small boat\n\n## Known\n\n- Oak only.")
        self.look()
        with mock.patch.object(computer, "programs", side_effect=OSError):
            self.look()
        self.assertIn("Paint Box", self.body("this-computer"))
        self.assertIn("Programs (OSError)", self.told[0])
        d.rename(self.at / "elsewhere")
        self.look()
        self.assertEqual(self.body("small-boat").split(), "# Small boat ## Known - Oak only.".split())
        self.page("mast", f"# Mast\n\n## Where it stands\n\n- Sawn. (2026-12-01)\n- Folder: {self.at / 'gone'}\n- Folder: {self.papers}\n\n## Known\n")
        self.look()
        self.assertNotIn("gone", self.body("mast"))
        self.assertIn(f"- Folder: {self.papers}", self.body("mast"))

    def test_it_is_linked_to_the_pages_on_what_it_lists(self):
        d, e = self.repo("small-boat"), self.repo("stray")
        self.page("small-boat", "# Small boat\n\n## Known\n\n- Oak only.")
        self.other("topics", "boat-race", "Boat race"), self.other("organisations", "harbour-ledger", "Harbour Ledger")
        with mock.patch.object(computer, "programs", lambda: ["Harbour Ledger Desktop", "Paint Box"]):
            self.assertEqual(self.look(), 2)
            body = self.body("this-computer")
            self.assertTrue(body.index("### Projects") < body.index(f"- {d}: [[small-boat]]") < body.index("### Code that no page is about") < body.index(f"- {e}, online:"))
            self.assertEqual({k: v for k, v in self.linked().items() if v}, {str(d): "small-boat", "Boat Race (Steam, last played 2026-12-01)": "boat-race", "Harbour Ledger Desktop": "harbour-ledger"})
            self.assertEqual(sorted(store.pages()["this-computer"].ties), ["boat-race", "harbour-ledger", "small-boat"])
            self.assertEqual(self.look(), 0)            # (nothing new: nothing written)
            with write.lock():
                write.save({store.pages()["boat-race"].path: None}, "test", "gone")
            self.assertEqual(self.look(), 1)
        self.assertNotIn("boat-race", self.body("this-computer"))
        self.assertIn("- Boat Race (Steam, last played 2026-12-01)\n", self.body("this-computer"))
        self.assertEqual([p for p in store.problems(store.pages()) if "does not exist" in p], [])

    def test_a_name_links_only_the_one_page_that_is_about_it(self):
        for folder, name, title, also in (
                ("topics", "marina-profile", "Marina profile", []), ("topics", "quayside-notes", "Quayside notes", []), ("topics", "quayside-plans", "Quayside plans", []),
                ("topics", "bookkeeping", "Bookkeeping", ["ledgerly", "accounts"]), ("topics", "mooring", "Mooring", ["anchor"]), ("organisations", "tide-tables", "Tide Tables", ["anchor", "tdtb"]),
                ("topics", "rowing", "Rowing", []), ("topics", "rowing-manager", "Rowing Manager", []), ("topics", "sculling", "Sculling", []), ("organisations", "kestrel", "Kestrel", []),
                ("topics", "trade", "Trade", []), ("people", "paint-box", "Paint Box", []), ("organisations", "harbour", "Harbour", []), ("organisations", "harbour-ledger", "Harbour Ledger", []),
                ("topics", "knot-board", "Knot board (2026)", []), ("topics", "steam", "Steam", []), ("topics", "games", "Games", ["steam"]), ("topics", "deck-plans", "Deck Plan (how to)", []), ("topics", "projects", "Projects", []),
                ("topics", "halyard-in-winter-storms", "Halyard in winter storms", []), ("topics", "signal-lamps", "Signal lamps of the coast", []), ("projects", "buoy", "Buoy", ["floatwatch"]),
                ("organisations", "pier-brokers", "Pier Brokers (PBKR)", []), ("systems", "night-rounds", "Night rounds", ["pbkr", "console"]), ("topics", "varnish", "Varnish (VRN)", ["lacquer"]),
                ("organisations", "osprey-works", "Osprey Works", ["kestrel"])):
            self.other(folder, name, title, **({"also": also} if also else {}))
        expect = {"Marina": "marina-profile",               # the start of the one page's name
                  "Quayside": "",                           # of two
                  "Knot": "",                               # too short a word to go by
                  "Ledgerly": "",                           # a word a subject is found by is no name: it may be any everyday word
                  "Ledgerly Sync Tool": "",
                  "Console": "",                            # nor is one a system is found by
                  "Floatwatch": "",                         # or a project
                  "TDTB": "tide-tables",                    # a firm is asked for by the name of what it makes
                  "TDTB Desktop": "tide-tables",
                  "Anchor": "",                             # but not by a word that another page is found by too
                  "Steam": "steam",                         # called so, before the one that is only found by it
                  "Rowing Manager": "rowing-manager",       # not the subject it is a part of
                  "Sculling Coach": "",                     # a subject is not about a program that has its word in its name
                  "Kestrel Navigator": "kestrel",           # the firm that makes it: a name comes before a word another is found by
                  "Trading Desk": "",                       # another word
                  "Paint Box": "",                          # a person is not a program
                  "Harbour Ledger Desktop": "harbour-ledger",       # the longer name of two
                  "DECK-PLAN": "deck-plans",                # by its title, however it is written, without what stands in brackets
                  "How to": "",                             # which is no name of it,
                  "2026": "",                               # and neither is a number
                  "VRN": "varnish",                         # but one word there is its short name
                  "VRN Studio": "",                         # (of a subject, and that is still not about every program with its word)
                  "Projects": "",                           # the page that only lists the projects
                  "Halyard": "",                            # one word begins many a name: only one of two words is about it
                  "Signal": "",                             # and each of its names has to be so
                  "Buoy Tracker": "",                       # a project is no firm
                  "PBKR": "pier-brokers",
                  "PBKR Desktop": "pier-brokers",           # the firm by its short name, not the system that is found by that word
                  "Lacquer Studio": ""}                     # a subject is found by everyday words
        with mock.patch.object(computer, "programs", lambda: list(expect)), mock.patch.object(computer, "games", lambda: []):
            self.look()
        self.assertEqual({k: v for k, v in self.linked().items() if k in expect}, expect)

    def test_no_name_from_outside_carries_a_link(self):
        self.repo("small-boat", readme="# Boat\n\nPlans the building of a small boat, as [[robin]] and [[about]] wanted it.")
        self.repo("[[robin]]")
        self.page("small-boat", "# Small boat\n\n## Known\n\n- Oak only.")
        self.other("people", "robin", "Robin")
        with mock.patch.object(computer, "programs", lambda: ["[[robin]] Tool", "Tool: [[about]]"]):
            self.look()
        for name in ("this-computer", "small-boat"):
            self.assertEqual([t for t in store.pages()[name].links if t != "small-boat"], [], name)
        self.assertIn("- robin Tool\n", self.body("this-computer"))

    def test_an_address_holds_no_name_and_no_key(self):
        for given, is_ in {f"git{AT}github.com:sam/boat.git": "https://github.com/sam/boat", f"ssh://git{AT}host.org:22/sam/boat": "https://host.org/sam/boat", "https://github.com/sam/boat/": "https://github.com/sam/boat",
                           f"https://x:y{AT}github.com/sam/boat.git": "https://github.com/sam/boat", "C:/other/boat": "", "": "", "file:///c/boat": ""}.items():
            self.assertEqual(computer.address(given), is_, given)

    def test_it_looks_at_night_only_when_they_want_it(self):
        with mock.patch.object(computer, "look") as look, mock.patch.object(tend, "night", lambda *a: 0):
            for on in (False, True):
                self.set(looks=on, tends=False)
                write.put(settings.folder() / "night.json", json.dumps({"closed": 1}))
                conversations.night(lambda line: None, lambda *a: {})
                self.assertEqual(look.called, on)
        self.assertFalse(settings.DEFAULT["looks"])


if __name__ == "__main__":
    unittest.main()
