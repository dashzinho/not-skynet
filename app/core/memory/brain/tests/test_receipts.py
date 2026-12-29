"""A receipt for every line that was made of a conversation, and the brief an AI gets when it connects (made-up people, no AI)."""
import contextlib
import io
import json
import os
import random
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from test_framework import Framework

from brain import __main__ as command
from brain import brief, feed, lately, mcp, settings, shape, store, write

STEPS = int(os.environ.get("RECEIPT_STEPS", 30))


class Receipts(Framework):
    def setUp(self):
        super().setUp()
        self.said = {}          # {the mark of a message: its words}
        self.at = time.time() - 3600

    def learn(self, text, answer, who="person", at=None):
        self.at += 1
        turn = {"who": who, "text": text, "at": at or self.at, "in": ""}
        self.said[feed.ident(turn)] = text
        write_to = store.home() / "conversations/my-ai/read/a.jsonl"
        write_to.parent.mkdir(parents=True, exist_ok=True)
        with open(write_to, "a", encoding="utf-8") as f:
            f.write(json.dumps(turn) + "\n")
        return feed.learn("my-ai", [turn], "", lambda system, sent: {"untrue": []} if system == feed.ELSEWHERE else answer)

    def lines(self):
        """[(page, line, its receipt or None)]"""
        kept = lately.receipts()
        return [(p.id, line, lately.receipt(kept, p.id, line)) for p in store.pages().values() for _, line, _ in lately._lines(p)]

    def test_every_kind_of_line_leads_to_its_message(self):
        before = {(p, line) for p, line, _ in self.lines()}
        self.learn("The Kestrel leaks at the stern. My sister Ada keeps two goats. The hull is sanded now.", {
            "facts": [{"page": "sailing", "fact": "The Kestrel leaks at the stern.", "quote": "Kestrel leaks at the stern"}],
            "new_pages": [{"type": "person", "title": "Ada", "summary": "Sister", "part_of": "", "facts": [{"fact": "Keeps two goats.", "quote": "Ada keeps two goats"}]}],
            "projects": [{"page": "", "title": "Hull work", "summary": "The hull", "stands": [{"line": "The hull is sanded.", "quote": "The hull is sanded now"}]}],
            "log": [{"line": "Sanded the hull.", "quote": "The hull is sanded now"}]})
        self.learn("No wait, the Kestrel leaks at the bow.", {"corrections": [{"page": "sailing", "old": "The Kestrel leaks at the stern.", "new": "The Kestrel leaks at the bow.", "quote": "the Kestrel leaks at the bow"}]})
        new = [x for x in self.lines() if x[:2] not in before]
        self.assertEqual({p for p, *_ in new}, {"sailing", "ada", "hull-work", str(date.fromtimestamp(self.at))})
        self.assertEqual([x for x in new if not x[2]], [])
        self.assertEqual({p: self.said[x["msg"]][:2] for p, _, x in new}, {"sailing": "No", "ada": "Th", "hull-work": "Th", str(date.fromtimestamp(self.at)): "Th"})
        text = (settings.folder() / "receipts.jsonl").read_text(encoding="utf-8")
        self.assertFalse(any(w in text for w in ("Kestrel", "goats", "sanded")))
        with mock.patch.object(command, "at_keyboard", lambda: False), contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())) as out:
            self.assertEqual(command.main(["where", "bow"]), 1)
        out.flush()
        self.assertNotIn(b"wait", out.buffer.getvalue())
        self.assertIn("You: No wait, the Kestrel leaks at the bow.", command._where("leaks at the bow"))
        self.assertIn("origin not kept", command._where("Kestrel 22"))

    def test_the_week_goes_by_the_receipt_also_without_the_history(self):
        long_ago = time.time() - 40 * 86400
        self.learn("The Kestrel leaks at the stern.", {"facts": [{"page": "sailing", "fact": "The Kestrel leaks at the stern.", "quote": "Kestrel leaks at the stern"}]}, at=long_ago)
        write.remember("Has a dinghy.", "robin", "x", "a talk", True)
        self.assertTrue(write.forget("dinghy", "person", True).ok)
        week = {x["line"]: x for x in lately.week()["lines"]}
        self.assertEqual((week["The Kestrel leaks at the stern."]["by"], week["The Kestrel leaks at the stern."]["said"]), ("my-ai", time.strftime("%Y-%m-%d", time.localtime(long_ago))))
        path = settings.folder() / "receipts.jsonl"
        path.write_text(path.read_text(encoding="utf-8").replace(f'"learnt": "{date.today()}', '"learnt": "2020-01-01'), encoding="utf-8")
        self.assertNotIn("The Kestrel leaks at the stern.", [x["line"] for x in lately.week()["lines"]])
        path.write_bytes(b'{"k": "cut o')
        self.assertEqual(lately.receipts(), {})
        lately.week()

    def test_no_receipt_stands_beside_a_wrong_line(self):
        dice, facts, n = random.Random(7), {}, 0        # {a line: the message it is from}
        for _ in range(STEPS):
            step, n = dice.choice(("say", "say", "say", "correct", "move", "hand", "forget", "undo")), n + 1
            its = [line for p, line, x in self.lines() if p == "sailing" and x]
            one = lately._bare(dice.choice(its))[0] if its else ""
            text = f"Crate {n} weighs {n * 7} kilos and is painted {dice.choice(('red', 'green', 'white'))}."
            if step == "say":
                self.learn(f"Listen: {text}", {"facts": [{"page": "sailing", "fact": text, "quote": text}]})
                facts[text] = f"Listen: {text}"
            elif step == "correct" and one:
                self.learn(f"In fact: {text}", {"corrections": [{"page": "sailing", "old": one, "new": text, "quote": text}]})
                facts[text] = f"In fact: {text}"
            elif step == "forget" and one:
                write.forget(one, "person", True)
                self.assertEqual({x["k"] for x in lately.receipts().values()} - {lately.key(p, line) for p, line, _ in self.lines()}, set())
            elif step == "undo" and one:
                self.git("-c", "user.name=person", "-c", "user.email=ai@localhost", "revert", "--no-edit", "HEAD"), self.git("revert", "--abort")
            elif one:
                page = store.pages()["sailing"]
                body = page.body.splitlines()
                at = next(i for i, line in enumerate(body) if one in line)
                body = [*body[:at], *body[at + 1:], body[at]] if step == "move" else [*body[:at], body[at].replace("kilos", "stone"), *body[at + 1:]]
                with write.lock():
                    write.save({page.path: write.render(page.front, "\n".join(body))}, "upkeep" if step == "move" else "person", "x")
            for p, line, x in self.lines():
                if x:
                    self.assertEqual(self.said[x["msg"]], facts[lately._bare(line)[0]], (step, line))


class Brief(Framework):
    def setUp(self):
        super().setUp()
        self.page("me/working-with-me.md", "me", "How they like it", "Working with me", "- Short answers, no lists. (2026-01-02)\n- Robin wants long ones. (2026-01-02)\n- Metric units. (2026-01-02)")
        for n in range(6):
            folder = self.home.parent / f"work-{n}"
            folder.mkdir()
            self.page(f"projects/boat-{n}.md", "project", f"Restoring boat {n}", f"Boat {n}", f"## Where it stands\n\n- Waits for [[robin]].\n- The hull {n} is primed. (2026-01-02)\n- Folder: {folder}\n\n## Known\n")
            path = self.home / f"projects/boat-{n}.md"
            path.write_text(path.read_text(encoding="utf-8").replace("updated:", f"stood: 2026-01-0{n + 1}\nupdated:"), encoding="utf-8")
        self.old = date.today() - timedelta(days=1)

    def test_it_says_how_to_answer_and_what_is_live_and_nothing_private(self):
        self.page("projects/affair.md", "project", "A secret", "Affair", "x")
        path = self.home / "projects/affair.md"
        path.write_text(path.read_text(encoding="utf-8").replace("updated: 2026-01-02", "updated: 2026-01-09\nstood: 2026-01-09\npersonal: true"), encoding="utf-8")
        shape.save({"Boats": {"about": "x", "pages": {"boat-1", "boat-2"}, "finds": False}, "Home life": {"about": "x", "pages": {"robin", "sailing"}, "finds": False}}, "t")
        said = brief.text(store.pages())
        self.assertIn("- Short answers, no lists.\n- Metric units.", said)
        self.assertEqual([n for n in range(6) if f"boat-{n}" in said], [2, 3, 4, 5])
        self.assertIn("The hull 5 is primed", said)
        self.assertIn("stands as of 6 Jan", said)
        self.assertIn("folder changed", said)
        self.assertIn("Boats", said)
        for word in ("Robin", "robin", "ffair", "secret", "Home life", "harbour", str(self.home.parent)):
            self.assertNotIn(word, said)

    def test_with_the_rules_it_stays_short_and_a_private_page_stays_out(self):
        for n in range(6):
            path = self.home / f"projects/boat-{n}.md"
            path.write_text(path.read_text(encoding="utf-8").replace(f"Restoring boat {n}", "Restoring " + "a very old boat " * 9), encoding="utf-8")
        path = self.home / "me/working-with-me.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n".join(f"- Wants thing {n} done in a careful and orderly way." for n in range(40)), encoding="utf-8")
        opening = mcp.answer({"id": 1, "method": "initialize", "params": {}})["result"]["instructions"]
        self.assertLess(len(opening), 1900)
        self.assertGreater(len(opening), 1500)
        self.assertIn("more on that page", opening)
        path.write_text(path.read_text(encoding="utf-8").replace("updated:", "personal: true\nupdated:"), encoding="utf-8")
        self.assertNotIn("Short answers", brief.text(store.pages()))
        with mock.patch.object(brief, "text", side_effect=ValueError("x")), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(mcp.answer({"id": 1, "method": "initialize", "params": {}})["result"]["instructions"], mcp.rules())

    def test_the_tool_has_the_rules_in_full(self):
        write.put(self.home / "AGENTS.md", "# Using this brain\n\nThe whole of it.\n")
        said = mcp.answer({"id": 1, "method": "tools/call", "params": {"name": "brief"}})["result"]["content"][0]["text"]
        self.assertIn("BRIEF, ", said)
        self.assertIn("The whole of it.", said)


if __name__ == "__main__":
    unittest.main()
