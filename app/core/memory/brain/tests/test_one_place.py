"""29 Dec 2026: the brain's program is in the product's folder alone. An AI that was plugged in through an older place gets
today's, with its key; and new code there is gone on with only after the assistant was started anew, when it loads. (Made-up
settings and a stand-in for the AIs' own tools.)"""
import contextlib
import io
import json
import os
import time
from pathlib import Path
from unittest import mock

from test_framework import Framework

from brain import __main__ as command
from brain import connect, conversations, gate, settings, store, write


class Replug(Framework):
    def setUp(self):
        super().setUp()
        self.t = self.home.parent
        self.set("USERPROFILE", str(self.t / "someone")), self.set("HOME", str(self.t / "someone")), self.set("CODEX_HOME", str(self.t / "codex"))
        self.pages = self.t / "Brain" / "pages"
        self.home.rename(self.t / "was"), self.pages.parent.mkdir(), (self.t / "was").rename(self.pages)
        os.environ["BRAIN_HOME"] = str(self.pages)
        self.engine = self.pages.parent / "engine"
        self.product = self.t / "product"
        self.ran, self.fails = [], ()
        for on, name, what in ((connect, "PRODUCT", self.product), (connect.shutil, "which", lambda n: n + ".exe"), (connect, "run", self.tool), (connect, "works", lambda: True)):
            p = mock.patch.object(on, name, what)
            p.start(), self.addCleanup(p.stop)

    @property
    def file(self):
        return Path(os.environ["CLAUDE_CONFIG_DIR"]) / ".claude.json"

    def has(self, entry):
        write.put(self.file, json.dumps({"other": 1, "mcpServers": {"notes": {"command": "x"}, **({"brain": entry} if entry else {})}}))

    def tool(self, what):
        """What `claude mcp add` and `remove` do."""
        self.ran.append(what[2])
        if len(self.ran) in self.fails:
            return False, "no: " + " ".join(what)
        at = json.loads(self.file.read_text(encoding="utf-8"))
        if what[2] == "remove":
            del at["mcpServers"]["brain"]
        elif "brain" in at["mcpServers"]:
            return False, "brain already exists"
        else:
            n = what.index("--")
            at["mcpServers"]["brain"] = {"command": what[n + 1], "args": what[n + 2:], "env": dict(v.split("=", 1) for f, v in zip(what[:n], what[1:n]) if f == "-e")}
        write.put(self.file, json.dumps(at))
        return True, ""

    def old(self, **env):
        return {"command": str(self.engine / "venv" / "Scripts" / "python.exe"), "args": ["-m", "brain", "mcp", "--as", "claude-code"], "env": {"PYTHONPATH": str(self.engine), "PYTHONSAFEPATH": "1", **env}}

    def now(self):
        at = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertIn("notes", at["mcpServers"])
        return at["mcpServers"].get("brain")

    def owner(self):
        write.put(settings.folder() / "owner", json.dumps({"pid": 1, "gate": {"at": str(self.t / "endpoint.json"), "keys": str(self.t / "gateway.json")}}))

    def test_an_old_entry_is_made_anew_once_and_holds_no_key(self):
        self.has(self.old())
        said = connect.replug()
        self.assertEqual((len(said), self.ran), (1, ["remove", "add"]))
        self.assertEqual((self.now()["command"], self.now()["env"]["PYTHONPATH"]), (connect.python(), str(connect.ROOT)))
        self.assertNotIn(gate.KEY, self.now()["env"])
        self.assertEqual((connect.replug(), len(self.ran)), ([], 2))

    def test_the_key_goes_along_and_is_never_told(self):
        self.owner()
        key = gate.new()
        gate.keep("claude-code", key)
        self.has(self.old(BRAIN_ACT_KEY=key, BRAIN_CORE="D:/made-up/endpoint.json"))
        said = " ".join(connect.replug())
        self.assertEqual(self.now()["env"][gate.KEY], key)
        self.assertNotIn("BRAIN_CORE", self.now()["env"])
        self.assertNotIn(key, said)
        self.has(self.old(BRAIN_ACT_KEY="f" * 64))         # (one they took back)
        self.assertIn("only looks", " ".join(connect.replug()))
        self.assertNotIn(gate.KEY, self.now()["env"])

    def test_one_that_cannot_be_added_gets_its_old_entry_back(self):
        self.owner()
        key = gate.new()
        gate.keep("claude-code", key)
        self.has(old := self.old(BRAIN_ACT_KEY=key))
        self.fails = (2,)
        said = " ".join(connect.replug())
        self.assertEqual((self.ran, self.now()), (["remove", "add", "add"], old))
        self.assertIn("its old way in", said)
        self.assertIn("plug claude-code --act", said)
        self.assertNotIn(key, said)
        self.ran.clear()
        self.fails = (1, 2)                                 # (it could not even be taken out)
        self.assertIn("its old way in", " ".join(connect.replug()))
        self.assertEqual((self.ran, self.now()), (["remove", "add"], old))

    def test_what_is_not_ours_or_is_right_is_left_alone(self):
        for entry in (None, {"command": "npx", "args": ["brain"]}, {**self.old(), "command": "D:/made-up/engine/venv/Scripts/python.exe", "env": {"PYTHONPATH": "D:/made-up/engine"}}, self.old(BRAIN_HOME="D:/made-up/pages")):
            self.has(entry)
            connect.replug()
            self.assertEqual(self.now(), entry)
        with mock.patch.object(connect, "works", lambda: False):       # (the new place does not answer)
            self.has(self.old())
            self.assertIn("no AI was connected", " ".join(connect.replug()))
        write.put(self.product / ".git", "gitdir: D:/made-up")           # (a work copy)
        self.assertEqual(connect.replug(), [])
        self.assertEqual(self.ran, [])

    def test_codex_and_an_ai_connected_by_hand(self):
        line = lambda s: json.dumps(str(s))
        write.put(Path(os.environ["CODEX_HOME"]) / "config.toml", f"model = \"x\"\n[mcp_servers.brain]\ncommand = {line(self.engine / 'venv/Scripts/python.exe')}\nargs = [\"-m\", \"brain\", \"mcp\", \"--as\", \"codex\"]\n[mcp_servers.brain.env]\nPYTHONPATH = {line(self.engine)}\n")
        self.assertTrue(connect._old(*connect._entry("codex")))
        (Path(os.environ["CODEX_HOME"]) / "config.toml").unlink()
        write.put(settings.folder() / "plugs.json", json.dumps({"opencode": {"there": 1}, "not-skynet": {"there": 1}}))
        self.assertEqual(connect.replug(), [])
        (self.engine / "brain").mkdir(parents=True)
        said = connect.replug()
        self.assertEqual(len(said), 1)
        self.assertIn("plug opencode", said[0])

    def test_only_the_app_asks_for_it(self):
        with mock.patch.object(command, "at_keyboard", lambda: False), mock.patch.object(connect, "replug", lambda: ["done"]), contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")) as said:
            self.assertEqual((command.main(["replug"]), command.main(["replug", "--as", "app"])), (1, 0))
            self.has(self.old())              # (the old program is not cleared while one goes by it: the app is told)
            self.assertEqual(command.main(["replug", "--as", "app"]), 3)
            said.flush()
        self.assertIn("plug claude-code", connect.lags()[0])
        self.assertIn(b"done", said.buffer.getvalue())

    def test_an_entry_names_the_brain_only_where_it_is_not_in_its_usual_place(self):
        self.assertEqual(connect.given()["BRAIN_HOME"], str(self.pages))
        self.assertIn(f"$env:BRAIN_HOME='{self.pages}'", connect.typed("map"))
        self.set("USERPROFILE", str(self.t)), self.set("HOME", str(self.t))
        self.assertEqual(store.home(""), self.pages)
        self.assertNotIn("BRAIN_HOME", connect.given())
        self.assertNotIn("BRAIN_HOME", connect.typed("map"))


class NewCode(Framework):
    def goes_on(self, steps, loads=True, owner=True):
        """run() with a stand-in for the code's files; after each look one of steps happens. -> (looks it took, tried, what was started)"""
        code, tried, started, looks = [("a.py", 1.0)], [], [], []
        its = settings.folder() / "owner"
        if owner:
            write.put(its, json.dumps({"pid": 1}))

        def sleep(_):
            looks.append(1)
            if len(looks) > len(steps):
                return write.put(settings.folder() / "stop", "")
            if steps[len(looks) - 1] == "code":
                code[:] = [("a.py", code[0][1] + 1)]
            elif steps[len(looks) - 1] == "start":
                write.put(its, json.dumps({"pid": 1 + len(looks)}))
                os.utime(its, (time.time() + len(looks),) * 2)
        with mock.patch.object(command, "_code", lambda: list(code)), mock.patch.object(command, "_loads", lambda: (tried.append(1), loads)[1]), mock.patch.object(command, "_on", lambda: (started.append(1), 0)[1]), \
             mock.patch.object(command.time, "sleep", sleep), mock.patch.object(conversations, "gather"), mock.patch.object(conversations, "due", lambda: False), contextlib.redirect_stdout(io.StringIO()):
            command.run()
        return len(looks), len(tried), len(started)

    def test_it_goes_on_with_new_code_only_after_a_restart(self):
        self.assertEqual(self.goes_on(["code", "", ""]), (4, 0, 0))                  # (merged, not tested yet)
        self.assertEqual(self.goes_on(["start", "", ""]), (4, 0, 0))                 # (nothing new)
        self.assertEqual(self.goes_on(["code", "", "start", ""])[1:], (1, 1))
        self.assertEqual(self.goes_on(["start", "code", ""])[1:], (0, 0))            # (that start was before the update)

    def test_code_that_does_not_load_is_not_gone_on_with(self):
        self.assertEqual(self.goes_on(["code", "start", "", "code", "", "start", ""], loads=False), (8, 2, 0))

    def test_without_an_assistant_it_follows_nothing(self):
        self.assertEqual(self.goes_on(["code", "", ""], owner=False), (4, 0, 0))

    def test_what_is_here_loads(self):
        self.assertTrue(command._loads())
