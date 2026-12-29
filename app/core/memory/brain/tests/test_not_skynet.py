"""What is said with the assistant fills the brain: read from its own record (made-up people only; no AI is called)."""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from test_framework import Framework

from brain import conversations, feed, settings, store, write
from brain.tools import not_skynet


class NotSkynet(Framework):
    def setUp(self):
        super().setUp()
        self.instance = self.home.parent / "instance"
        self.set("NOTSKYNET_HOME", str(self.instance))
        self.n = 0
        self.noon = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0) + timedelta(days=1)      # (after it was plugged in, and never over midnight)

    def record(self, *said, end="\n"):
        """(role, text, minutes after noon[, what else is on the line])"""
        for role, text, minutes, *more in said:
            self.n += 1
            when = self.noon + timedelta(minutes=minutes)
            o = {"id": f"r-{when:%Y%m%d}-{self.n:06}", "at": when.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"), "t": int(when.timestamp()), "kind": "turn", "role": role, "text": text,
                 **({"sig": "ab"} if role == "user" else {}), **(more[0] if more else {})}
            f = self.instance / "brain/raw" / f"{when:%Y-%m-%d}.jsonl"
            f.parent.mkdir(parents=True, exist_ok=True)
            with open(f, "a", encoding="utf-8", newline="\n") as out:
                out.write(json.dumps({k: v for k, v in o.items() if v is not None}, ensure_ascii=False) + end)
        return f

    def waits(self):
        """{conversation: [(who, text)]} of what waits for the night"""
        conversations.gather()
        return {f.stem[9:]: [(t["who"], t["text"]) for t in map(json.loads, f.read_text(encoding="utf-8").splitlines())] for f in sorted((self.home / "conversations/not-skynet").glob("*.jsonl"))}

    def test_a_talk_with_the_assistant_fills_the_brain(self):
        self.record(("user", "An old secret plan from before", -60 * 48))
        feed.plug("not-skynet")
        self.record(("user", "I like red paint on boats. My password is hunter2hunter", 0), ("assistant", "Good choice.", 1))
        conversations.gather()
        self.assertNotIn("hunter2", "".join(f.read_text(encoding="utf-8") for f in (self.home / "conversations").rglob("*.jsonl")))
        sent = []
        conversations.night(lambda line: None, lambda system, text: sent.append(text) or {"facts": [{"page": "sailing", "fact": "Likes red paint on boats.", "quote": "I like red paint on boats"}]})
        self.assertIn("red paint", self.text("sailing"))
        self.assertNotIn("old secret plan", "".join(sent))
        self.assertEqual(self.git("log", "-1", "--format=%an"), "not-skynet")
        self.assertEqual(self.waits(), {})

    def test_only_what_they_said_is_theirs(self):
        feed.plug("not-skynet")
        self.record(("user", "Mine", 0), ("assistant", "His", 1), ("user", "About what you noted: \"wrong\"", 2, {"via": "tap", "sig": None}), ("user", "from a script", 3, {"via": "api", "sig": None}),
                    ("user", "from a test", 4, {"via": "bench"}), ("assistant", "to a test", 4, {"via": "bench"}), ("user", "slipped in", 5, {"sig": None}), ("user", "no talk", 6, {"kind": "feedback"}))
        talk = self.waits()["1200"]
        self.assertEqual([t for t in talk if t[0] != "did"], [("person", "Mine"), ("ai", "His")])
        self.assertEqual([t[1].partition(": ")[0] for t in talk if t[0] == "did"], ["asked for by a press or a program"] * 2)     # (nobody's words: they prove nothing about them)

    def test_half_an_hour_of_silence_ends_a_conversation(self):
        feed.plug("not-skynet")
        self.record(("user", "One", 0), ("assistant", "Two", 30))
        self.assertEqual(self.waits(), {"1200": [("person", "One"), ("ai", "Two")]})
        self.record(("user", "Three", 59), ("user", "Four", 90))
        self.assertEqual(self.waits(), {"1200": [("person", "One"), ("ai", "Two"), ("person", "Three")], "1330": [("person", "Four")]})
        self.record(("user", "Another day", 60 * 24))
        self.assertEqual(self.waits()["1200"], [("person", "Another day")])       # (the same hour, another conversation)

    def test_a_line_half_written_comes_when_it_is_whole(self):
        feed.plug("not-skynet")
        f = self.record(("user", "Whole", 0))
        line = f.read_bytes().replace(b"Whole", b"Later").replace(b"000001", b"000002")
        with open(f, "ab") as out:
            out.write(line[:40])
        self.assertEqual(self.waits(), {"1200": [("person", "Whole")]})
        with open(f, "ab") as out:
            out.write(line[40:] + b"no json\n[1]\n{}\n")
        self.assertEqual(self.waits(), {"1200": [("person", "Whole"), ("person", "Later")]})

    def test_a_record_that_was_written_again_loses_and_repeats_nothing(self):
        feed.plug("not-skynet")
        f = self.record(("user", "The herring", 0), ("user", "One", 5), ("assistant", "Two", 6), ("user", "herring again", 7))
        self.waits()
        lines = f.read_text(encoding="utf-8").splitlines(True)
        f.write_text("".join(line for line in lines if "herring" not in line), encoding="utf-8")       # (forget: the first and the last are gone)
        self.assertEqual([len(t) for t in self.waits().values()], [4])
        self.n = 3                          # (the highest number still there goes on from: one is given out twice)
        self.record(("user", "Three", 8))
        self.assertEqual([t for _, t in sum(self.waits().values(), [])], ["The herring", "One", "Two", "herring again", "Three"])
        self.record(("user", "The clock was put back", 2))
        self.assertIn(("person", "The clock was put back"), sum(self.waits().values(), []))

    def test_a_very_long_day_is_handed_over_in_order(self):
        feed.plug("not-skynet")
        self.record(*(("user", f"{i:03} " + "x" * 3900, i) for i in range(40)), ("user", "the end", 100))
        given = list(not_skynet.turns(feed.load()["not-skynet"]["marks"], feed.load()["not-skynet"]["since"]))
        self.assertEqual(len(given), 1)     # (a stretch, and nothing past it before the rest was read)
        got = self.waits()
        self.assertEqual([t[:3] for _, t in got["1200"]], [f"{i:03}" for i in range(40)])
        self.assertEqual(got["1340"], [("person", "the end")])

    def test_the_program_that_reads_knows_whose_assistant_it_is(self):
        feed.plug("not-skynet")             # (plugged in by the assistant, read by a program that has nothing of it)
        self.record(("user", "Mine", 0))
        self.set("NOTSKYNET_HOME", str(self.home.parent / "another"))
        self.assertEqual(self.waits(), {"1200": [("person", "Mine")]})

    def test_a_home_that_was_moved_is_read_on_in_its_new_place(self):
        root = self.home.parent / "person"
        old, new = root / "Brain", root / "not-skynet-brain"
        write.put(old / "self/settings/instance.json", "{}")
        with mock.patch.object(Path, "home", lambda: root):
            self.set("NOTSKYNET_HOME", str(old))
            self.assertEqual(not_skynet.home(), old)
            marks = not_skynet.now()
            old.rename(new)
            self.assertEqual((not_skynet.home(), not_skynet._where(marks)), (new, new))     # (what they were started with is the old name)
            write.put(old / "state/x", "x")                      # (a stray program)
            write.put(old / "self/raw/2026-01-01.jsonl", "x")
            self.assertEqual((not_skynet.home(), not_skynet._where(marks)), (new, new))
            rooms = not_skynet.rooms()
            self.assertLessEqual({new / "self", new / "state", old / "self", old / "state", root / ".notskynet"}, set(rooms))
            self.assertFalse({new, old, new / "wiki"} & set(rooms))                       # (the pages' folder is not his workplace)

    def test_nothing_is_read_twice_when_nothing_is_new(self):
        feed.plug("not-skynet")
        self.record(("user", "Mine", 0))
        self.waits()
        read, was = [], not_skynet._read
        not_skynet._read = lambda f: read.append(f) or was(f)
        self.addCleanup(setattr, not_skynet, "_read", was)
        conversations.gather()
        self.assertEqual(read, [])

    def test_its_sessions_are_not_taken_for_theirs(self):
        feed.plug("claude-code")
        for name, folder in (("his", "C:/work"), ("mine", "C:/work"), ("at-work", str(self.instance / "state/work/x"))):
            f = self.home.parent / "claude/projects/p" / f"{name}.jsonl"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "type": "user", "entrypoint": "cli", "cwd": folder, "origin": {"kind": "human"}, "message": {"content": f"from {name}"}}) + "\n", encoding="utf-8")
        (self.instance / "state/marks").mkdir(parents=True)
        (self.instance / "state/marks/own-sessions.txt").write_text("his\n", encoding="utf-8")
        conversations.gather()
        self.assertEqual([f.stem for f in (self.home / "conversations/claude-code").glob("*.jsonl")], ["mine"])
