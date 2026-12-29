"""python tests/screen/test_screen.py   (made-up pages, in a folder of their own)"""
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
HOME = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["NOTSKYNET_HOME"] = HOME.name
sys.path.insert(0, str(ROOT / "app" / "features" / "screen" / "os"))
import client  # noqa: E402
import server  # noqa: E402  (finds the brain's code)
import reader  # noqa: E402

PAGE = """---
type: {type}
summary: {summary}
updated: 2026-05-02
from: [test]
---
# {title}

{body}
"""


class Pages(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.home = Path(self.dir.name)
        os.environ["BRAIN_HOME"] = self.dir.name
        self.write("projects", "boat-shed", "project", "Boat shed", "- The [[robin|roof man]] helped. (2026-05-01)\n- Larch boards\n  arrive **Friday**. (2026-05-02)\n\n## Later\n\n| a | [[robin]] |\n|---|---|\n| 1 | [[gone]] |")
        self.write("people", "robin", "person", "Robin", "- <img src=x onerror=alert(1)> plays the cello")
        self.write("log", "2026-05-02", "log", "2 May", "- Worked on [[boat-shed]].")

    def tearDown(self):
        self.dir.cleanup()

    def write(self, folder, name, kind, title, body):
        (self.home / folder).mkdir(exist_ok=True)
        (self.home / folder / f"{name}.md").write_text(PAGE.format(type=kind, summary=f"About {title}", title=title, body=body), encoding="utf-8")


class Reader(Pages):
    def test_blocks(self):
        got = reader.Brain().fresh().page("boat-shed")["blocks"]
        self.assertEqual(got[0], {"kind": "point", "when": "2026-05-01", "text": ["The ", {"to": "robin", "text": "roof man"}, " helped."]})
        self.assertEqual(got[1], {"kind": "point", "when": "2026-05-02", "text": ["Larch boards arrive ", {"b": "Friday"}, "."]})
        self.assertEqual(got[2], {"kind": "head", "text": ["Later"]})
        self.assertEqual([b["cells"] for b in got[3:]], [[["a"], [{"to": "robin", "text": "Robin"}]], [["1"], ["gone"]]])

    def test_map_links_both_ways(self):
        pages = {p["id"]: p for p in reader.Brain().fresh().map()["pages"]}
        self.assertEqual(pages["robin"]["near"], ["boat-shed"])
        self.assertEqual(pages["boat-shed"]["near"], ["2026-05-02", "robin"])
        self.assertEqual(pages["boat-shed"]["latest"], "Larch boards arrive Friday.")

    def test_a_line_that_only_lists_pages_ties_nothing(self):
        for name in ("mika", "sam", "kim"):
            self.write("people", name, "person", name.title(), "- Sails")
        self.write("topics", "crew", "topic", "Crew", "- Meets [[robin]] on Mondays\n\nMore: [[mika]], [[sam]], [[kim]]")
        pages = {p["id"]: p for p in reader.Brain().fresh().map()["pages"]}
        self.assertEqual([pages["crew"]["near"], pages["mika"]["near"]], [["robin"], []])

    def test_the_page_on_the_person_is_there_and_tied_to_nothing(self):
        self.write("me", "about", "me", "About them", "- Has a [[boat-shed]]")
        self.write("people", "robin", "person", "Robin", "- Knows [[about]]")
        pages = {p["id"]: p for p in reader.Brain().fresh().map()["pages"]}
        self.assertEqual([pages["about"]["near"], pages["robin"]["near"]], [[], ["boat-shed"]])

    def test_a_change_is_seen(self):
        brain = reader.Brain().fresh()
        before = brain.version
        self.assertEqual(brain.fresh().version, before)
        self.write("people", "mika", "person", "Mika", "- New here, sails")
        self.assertNotEqual(brain.fresh().version, before)
        self.assertIn("mika", brain.pages)

    def test_a_page_is_in_the_closest_of_its_groups(self):
        brain = reader.Brain().fresh()
        before = brain.version
        self.write("people", "mika", "person", "Mika", "- Sails")
        lines = [{"name": "All", "about": "x", "pages": ["robin", "boat-shed", "mika"]}, {"name": "Shed", "about": "x", "pages": ["robin", "boat-shed"]}]
        (self.home / "groups.jsonl").write_text("\n".join(json.dumps(g) for g in lines), encoding="utf-8")
        self.assertEqual({p["id"]: p["group"] for p in brain.fresh().map()["pages"]}, {"robin": "Shed", "boat-shed": "Shed", "mika": "All", "2026-05-02": ""})
        self.assertEqual({p["within"] for p in brain.fresh().map()["pages"] if p["group"]}, {"All"})
        now = brain.version
        (self.home / "groups.jsonl").unlink()
        self.assertNotIn(brain.fresh().version, (now, before))

    def test_a_group_in_a_wider_one_stands_for_itself_while_there_is_room(self):
        tree = {"Fun": (), "Games": ("Fun",), "Chess": ("Fun", "Games"), "Ball": ("Fun",), "Work": (), "Body": (), "Pills": ("Body",)}
        homes = {"Games": 5, "Chess": 7, "Ball": 3, "Work": 5, "Body": 1, "Pills": 3}
        small = reader.regions(tree, homes)
        self.assertEqual(small, {"Fun": "Fun", "Games": "Games", "Chess": "Chess", "Ball": "Ball", "Work": "Work", "Body": "Body", "Pills": "Body"})        # (nothing of a single page is left over)
        more = {f"New {i}": () for i in range(6)}
        full = reader.regions({**tree, **more}, {**homes, **{n: 4 for n in more}})
        self.assertEqual([full[n] for n in ("Games", "Chess", "Ball", "Work")], ["Games", "Games", "Ball", "Work"])        # 10 of 10: chess is a part of the games again
        more = {f"New {i}": () for i in range(20)}
        full = reader.regions({**tree, **more}, {**homes, **{n: 4 for n in more}})
        self.assertEqual({full[n] for n in ("Games", "Chess", "Ball")}, {"Fun"})
        self.assertEqual(reader.regions({}, {}), {})
        # a group opens too where a small part and what lies in none are left: they keep its name
        tree = {"Fun": (), "Games": ("Fun",), "Ball": ("Fun",), "Films": ("Fun",), "Tech": (), "Voice": ("Tech",), "Boxes": ("Tech",)}
        homes = {"Fun": 1, "Games": 6, "Ball": 7, "Films": 2, "Voice": 9, "Boxes": 9}
        self.assertEqual(reader.regions(tree, homes), {"Fun": "Fun", "Games": "Games", "Ball": "Ball", "Films": "Fun", "Tech": "Tech", "Voice": "Voice", "Boxes": "Boxes"})
        # where there is room for one only, the one whose parts have less to do with each other opens, not the larger
        more = {f"New {i}": () for i in range(6)}
        full = reader.regions({**tree, **more}, {**homes, **{n: 4 for n in more}}, [("Voice", "Boxes")] * 9 + [("Games", "Ball")])
        self.assertEqual([full[n] for n in ("Games", "Ball", "Films", "Voice", "Boxes")], ["Games", "Ball", "Fun", "Tech", "Tech"])
        colors = re.search(r"COLORS = \[(.*?)\]", (Path(reader.__file__).parent / "web" / "base.js").read_text(encoding="utf-8"))[1]
        self.assertEqual(len(set(colors.split(", "))), reader.ROOM)          # a colour for each

    def test_a_list_the_program_keeps_links_but_ties_nothing(self):
        head = "## Looked up: every project\n\nLooked up by the-brain on 2026-12-20 10:00, not said by the person (ref 0123456789ab).\n"
        self.write("systems", "projects", "system", "Projects", f"- Talks of [[robin]]\n\n{head}\n\n- [[boat-shed]]\n- [[robin]]\n")
        pages = {p["id"]: p for p in reader.Brain().fresh().map()["pages"]}
        self.assertEqual((pages["projects"]["near"], pages["projects"]["listed"], pages["projects"]["list"]), (["boat-shed", "robin"], ["boat-shed"], True))
        self.assertEqual((pages["boat-shed"]["listed"], pages["robin"]["listed"], pages["robin"]["list"]), (["projects"], [], False))

    def test_what_the_brain_drew_is_a_link_with_its_reason(self):
        brain = reader.Brain().fresh()
        before = brain.version
        self.write("people", "mika", "person", "Mika", "- Sails")
        brain.fresh()
        (self.home / "links.jsonl").write_text(json.dumps({"pages": ["mika", "robin"], "why": "They sail together", "said": False}) + "\n{half", encoding="utf-8")
        pages = {p["id"]: p for p in brain.fresh().map()["pages"]}
        self.assertNotEqual(brain.version, before)
        self.assertIn("mika", pages["robin"]["near"])
        self.assertEqual((pages["mika"]["near"], pages["mika"]["drawn"]), (["robin"], {"robin": "They sail together"}))
        self.assertEqual(pages["boat-shed"]["drawn"], {})
        (self.home / "links.jsonl").unlink()

    def test_a_page_without_a_type_is_what_its_folder_says(self):
        (self.home / "people" / "untitled.md").write_text("Some words", encoding="utf-8")
        self.write("people", "odd", "persn", "Odd", "- Misspelt")
        self.assertEqual({p["type"] for p in reader.Brain().fresh().map()["pages"] if p["id"] in ("untitled", "odd")}, {"person"})

    def test_search_shows_the_line(self):
        self.assertEqual(reader.Brain().fresh().search("cello")[0]["id"], "robin")
        self.assertIn("cello", reader.Brain().fresh().search("cello")[0]["text"])
        self.assertEqual(reader.Brain().fresh().search("the"), [])


class Week(Pages):
    """What came in this week, as the screen gets it: a made-up history, no word of a private page in it."""

    def setUp(self):
        super().setUp()
        beside = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(beside.cleanup)
        self.beside = Path(beside.name)
        p = mock.patch.dict(os.environ, {"BRAIN_SETTINGS": beside.name})
        p.start()
        self.addCleanup(p.stop)
        self.git("init", "-q", "-b", "main")
        self.commit("sam", "2020-01-02T12:00:00", "sam@example.org")

    def git(self, *a, **env):
        subprocess.run(["git", "-C", str(self.home), "-c", "core.autocrlf=false", *a], capture_output=True, env={**os.environ, **env})

    def commit(self, by, at="", address="ai@localhost"):
        self.git("add", "-A")
        self.git("-c", f"user.name={by}", "-c", f"user.email={address}", "commit", "-qm", "x", **({"GIT_COMMITTER_DATE": at, "GIT_AUTHOR_DATE": at} if at else {}))

    def add(self, folder, name, *lines, by):
        with open(self.home / folder / f"{name}.md", "a", encoding="utf-8", newline="\n") as f:
            f.write("".join(f"{line}\n" for line in lines))
        self.commit(by)

    def week(self):
        return reader.week(reader.Brain().fresh().pages)

    def test_an_empty_week_and_no_history_are_told_apart(self):
        self.assertEqual(self.week(), {"wrong": "", "began": "", "cleared": False, "total": 0, "from": []})
        (self.home / ".git").rename(self.beside / "git")
        self.assertIn("keeps no history", self.week()["wrong"])

    def test_it_is_grouped_by_where_it_is_from(self):
        self.add("projects", "boat-shed", "", "- The gate is green, says [[robin]]. (2026-01-02)", by="my-ai")
        self.add("projects", "boat-shed", "- The lock is new.", by="person")
        self.write("projects", "kite", "project", "Kite", "- Flies high.")
        self.commit("my-ai")
        got = self.week()
        self.assertEqual({f["name"]: f["count"] for f in got["from"]}, {"My Ai": 2, "Your own hand": 1})
        self.assertEqual(got["total"], 3)
        its = next(f for f in got["from"] if f["name"] == "My Ai")["came"]
        gate = next(x for x in its if x["page"] == "boat-shed")
        self.assertEqual((gate["text"], gate["title"], gate["said"]), (["The gate is green, says ", {"to": "robin", "text": "Robin"}, "."], "Boat shed", "2026-01-02"))

    def test_of_a_private_page_only_the_number_goes_out(self):
        self.add("people", "robin", "- Is afraid of geese.", "- Snores.", by="my-ai")
        self.add("log", "2026-05-02", "- Cried at the film.", by="my-ai")
        self.write("topics", "knee", "topic", "Knee", "- Hurts on stairs.")
        page = self.home / "topics/knee.md"
        page.write_text(page.read_text(encoding="utf-8").replace("---\n", "---\npersonal: true\n", 1), encoding="utf-8")
        self.commit("other-ai")
        self.add("projects", "boat-shed", "", "## Looked up: documents", "", "Looked up by documents on 2026-05-02 10:00, not said by the person (ref 0123456789ab).", "", "- The deed is signed. (deed.pdf, page 2) (#0123abcd)", by="documents")
        self.add("projects", "boat-shed", "", "## Looked up: Paint", "", "Looked up by my-ai on 2026-05-02 10:00, not said by the person (ref 0123456789ab).", "", "- Red lead costs 40.", "- Tar costs 9.", by="my-ai")
        got = self.week()
        for word in ("geese", "Snores", "film", "stairs", "deed", "Red lead"):
            self.assertNotIn(word, json.dumps(got))
        by = {f["name"]: f for f in got["from"]}
        self.assertEqual({(x["page"], x["lines"], x.get("looked")) for x in by["My Ai"]["came"]}, {("robin", 2, None), ("boat-shed", 2, "Paint")})
        self.assertEqual((by["My Ai"]["days"], by["My Ai"]["count"]), (1, 5))
        self.assertEqual([(x["page"], x["lines"]) for x in by["Other Ai"]["came"] + by["Your documents"]["came"]], [("knee", 1), ("boat-shed", 1)])

    def test_what_is_only_online_is_said_where_the_documents_are(self):
        (self.beside / "lookup.json").write_text('{"documents": {"there": {"online": 469}}}', encoding="utf-8")
        self.assertEqual([(f["name"], f["says"], f["count"]) for f in self.week()["from"]], [("Your documents", "469 documents are only online and are not read.", 0)])
        (self.beside / "lookup.json").write_text('{"documents": ', encoding="utf-8")
        self.assertEqual(self.week()["from"], [])

    def test_the_start_is_last(self):
        self.git("commit", "-q", "--amend", "-m", "start", "--reset-author", "--no-edit", GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")
        self.add("projects", "boat-shed", "- The lock is new.", by="my-ai")
        self.assertEqual([f["name"] for f in self.week()["from"]], ["My Ai", "From the start"])


class Server(Pages):
    def setUp(self):
        super().setUp()
        server.Handler.brain, server.Handler.key = reader.Brain(), "made-up"
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        super().tearDown()

    def ask(self, path, method="GET", known=True, wait=5, **headers):
        if known:
            headers["Cookie"] = f"other=1; screen{self.port}=made-up"
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=wait)
        c.request(method, path, headers={k.replace("_", "-"): v for k, v in headers.items()})
        r = c.getresponse()
        got = r.status, r.read()
        c.close()
        return got

    def test_only_a_page_opened_with_the_key_gets_an_answer(self):
        for path in ("/", "/api/brain", "/api/terminals", "/look.css", "/?k=wrong", "/?k="):
            self.assertEqual(self.ask(path, known=False)[0], 403, path)
        self.assertEqual(self.ask("/api/brain", known=False, Cookie=f"screen{self.port}=wrong")[0], 403)
        self.assertEqual([self.ask(path)[0] for path in ("/who", "/end")], [403, 403])
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", "/?k=made-up&assistant")
        r = c.getresponse()
        self.assertEqual((r.status, r.getheader("Location")), (303, "/?assistant"))
        self.assertIn("HttpOnly; SameSite=Strict", r.getheader("Set-Cookie"))
        c.close()

    def test_other_sites_get_nothing(self):
        self.assertEqual(self.ask("/api/brain")[0], 200)
        self.assertEqual(self.ask("/api/brain", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("/api/brain", Sec_Fetch_Site="cross-site")[0], 403)

    def test_only_its_own_files(self):
        for path in ("/../server.py", "/server.py", "/%2e%2e/reader.py", "/api/nothing", "/api/page?id=../../x"):
            self.assertEqual(self.ask(path)[0], 404, path)
        self.assertEqual(self.ask("/")[0], 200)

    def test_nothing_new_is_said_in_a_word(self):
        have = json.loads(self.ask("/api/brain")[1])["version"]
        self.assertEqual(self.ask(f"/api/brain?have={have}"), (204, b""))

    def test_where_the_pages_lie_is_kept_for_every_browser(self):
        here, at = f"http://127.0.0.1:{self.port}", {"pages": {"robin": [0, 1, 0, ":person", 0]}, "groups": {}}
        with mock.patch.object(server, "PLACES", self.home / "state" / "screen-places.json"):
            self.assertNotIn("places", json.loads(self.ask("/api/brain")[1]))

            def put(body, **headers):
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
                c.request("POST", "/api/places", json.dumps(body), {"Content-Type": "application/json", "Origin": here, "Cookie": f"screen{self.port}=made-up", **headers})
                r = c.getresponse()
                r.read(), c.close()
                return r.status
            self.assertEqual((put(at, Origin="http://evil.example"), put(at, Cookie="x=1"), put({"pages": 1}), put([])), (403, 403, 400, 400))
            self.assertFalse(server.PLACES.exists())
            self.assertEqual(put(at), 204)
            self.assertEqual(json.loads(self.ask("/api/brain")[1])["places"], at)

    def send(self, body, **headers):
        """What the page has the brain ask them. Nothing is asked here: what would be run is noted down."""
        run = []
        here = f"127.0.0.1:{self.port}"
        headers = {"Content-Type": "application/json", "Origin": f"http://{here}", "Cookie": f"screen{self.port}=made-up", **headers}
        with mock.patch.object(server, "told", lambda *words, **_: run.append(words) or {"ok": False, "say": "Left as it is."}):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            c.request("POST", "/api/ask", body if isinstance(body, str) else json.dumps(body), headers)
            r = c.getresponse()
            r.read(), c.close()
        return r.status, run

    def test_the_page_can_only_have_the_brain_ask(self):
        folder = "C:\\Made\\Up" if os.name == "nt" else "/made/up"
        self.assertEqual(self.send({"turn": "nightly", "old": True, "folders": [folder]}), (200, [("ask", "documents", "nightly", "--old", f"--folder={folder}")]))
        self.assertEqual(self.send({"turn": "folder"}), (200, [("ask", "folder")]))
        self.assertEqual(self.send({"turn": "nightly", "name": "calendar"}), (200, [("ask", "calendar", "nightly")]))
        self.assertEqual(self.send({"turn": "once", "name": "mail"}), (200, [("ask", "mail", "once")]))
        for wrong in ({"turn": "connect", "name": "calendar"}, {"turn": "once", "name": "photos"}, {"turn": "once", "name": ["calendar"]}, {"turn": "folder", "name": "calendar"}, {"turn": "once", "name": "calendar", "folders": [folder]}):
            self.assertEqual(self.send(wrong), (400, []), wrong)
        for wrong in ({"turn": "release"}, {"turn": "once", "folders": ["\\\\far\\away"]}, {"turn": "once", "folders": ["--old"]}, {"turn": "once", "folders": "C:\\"}, [], "{"):
            self.assertEqual(self.send(wrong), (400, []), wrong)
        for name, value in (("Origin", "null"), ("Origin", "http://evil.example"), ("Host", "evil.example"), ("Content-Type", "text/plain"), ("Cookie", "other=1"), ("Content-Length", "70000")):
            self.assertEqual(self.send({"turn": "off"}, **{name: value}), (403, []), name)
        with server.Handler.asking:
            self.assertEqual(self.send({"turn": "off"}), (409, []))

    def test_the_counts_are_the_brains_own_numbers_and_name_nothing(self):
        """The brain's own program is asked (brain counts), on these made-up pages and with settings of nobody."""
        mark = lambda: {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in self.home.rglob("*") if p.is_file()}
        with tempfile.TemporaryDirectory() as beside, mock.patch.dict(os.environ, {"BRAIN_SETTINGS": beside}):
            before = mark()
            self.assertEqual(self.ask("/api/counts", known=False)[0], 403)
            self.assertEqual(self.ask("/api/counts", "POST")[0], 501)
            status, body = self.ask("/api/counts", wait=120)
            self.assertEqual((status, mark(), os.listdir(beside)), (200, before, []))
        found = json.loads(body)
        self.assertEqual(sorted(found), ["check", "groups", "last", "looks", "next", "pages", "papers", "reader", "running"])
        self.assertEqual((found["pages"], found["last"], found["running"], found["papers"]["on"], found["looks"]["on"]), ({"all": 3, "personal": 0, "projects": 1}, None, False, False, False))
        for word in ("robin", "boat", "cello", "larch", "2 may", self.home.name.lower()):
            self.assertNotIn(word, body.decode("utf-8").lower())

    def test_the_week_is_told_to_who_opened_it(self):
        self.assertEqual(self.ask("/api/week", known=False)[0], 403)
        status, body = self.ask("/api/week")
        self.assertEqual((status, json.loads(body)["from"]), (200, []))
        self.assertIn("keeps no history", json.loads(body)["wrong"])
        self.assertEqual(self.ask("/week.js")[0], 200)
        self.assertEqual(self.ask("/writing.js")[0], 200)

    def test_it_cannot_write(self):
        mark = lambda: {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in self.home.rglob("*") if p.is_file()}
        before = mark()
        for path in ("/", "/api/brain", "/api/page?id=robin", "/api/search?q=cello", "/api/week"):
            self.ask(path)
            for method in ("POST", "PUT", "DELETE", "PATCH"):
                self.assertEqual(self.ask(path, method)[0], 501)
        self.assertEqual(mark(), before)
        self.assertNotIn("brain.write", sys.modules)


class Program(Pages):
    """The program itself, started as the assistant's window starts it."""

    def setUp(self):
        super().setUp()
        self.there = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.there.cleanup)
        self.state = Path(self.there.name) / "state"

    def start(self):
        env = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_HOME", "BRAIN_HOME")}
        p = subprocess.Popen([sys.executable, str(ROOT / "app/features/screen/os/server.py"), "--home", self.there.name, "--brain", self.dir.name], stdout=subprocess.PIPE, text=True, env=env)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        return p, p.stdout.readline()

    def test_it_is_found_kept_to_one_and_comes_back_where_it_was(self):
        client.keep(self.state, {"port": 80000, "key": "k"})
        first, said = self.start()
        at = client.state(self.state)
        self.assertIn(str(at["port"]), said)
        self.assertEqual(client.who(self.state), {"built": client.built(), "terminals": 0})
        self.assertIn("already", self.start()[1])
        with urllib.request.build_opener(urllib.request.HTTPCookieProcessor()).open(client.page(at, assistant=True)) as r:
            self.assertTrue(r.url.endswith("/?assistant"))
            self.assertIn(b"<canvas", r.read())
        self.assertTrue(client._call(self.state, "end"))
        self.assertEqual(first.wait(10), 0)
        self.assertIsNone(client.who(self.state))
        self.start()
        self.assertEqual({**client.state(self.state), "pid": 0}, {**at, "pid": 0})

    def test_an_older_one_is_replaced_unless_terminals_are_open_in_it(self):
        self.addCleanup(lambda: client._call(self.state, "end"))
        self.start()
        self.addCleanup(setattr, client, "_call", client._call)
        real, asked = client._call, []
        client._call = lambda folder, what: asked.append(what) or {**(real(folder, what) or {}), "built": 1, "terminals": 2}
        self.assertIn("?k=", client.running(self.there.name, self.state, 2))
        self.assertNotIn("end", asked)
        client._call = real
        self.assertIn("?k=", client.running(self.there.name, self.state, 2))
        self.assertIsNotNone(client.who(self.state))


if __name__ == "__main__":
    unittest.main()
