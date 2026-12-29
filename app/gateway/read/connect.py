"""The other half of plugging in: an AI that looks things up in the brain. The tool itself writes the entry, by its own
command, so nothing here edits another program's settings. And it is tried at once: a plug that is not proven is none.

A tool that is not in the list takes `entry` in its own settings for MCP servers."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from . import gate, settings, store

# what adds a server for all of a tool's projects, up to the name of it; how it is given a variable; what takes it out again
TOOLS = {
    "claude-code": ("claude", ["mcp", "add", "--scope", "user"], "-e", ["mcp", "remove", "--scope", "user"]),
    "opencode": ("opencode", ["mcp", "add", "--global"], "--env", None),
    "codex": ("codex", ["mcp", "add"], "--env", ["mcp", "remove"]),
}
ROOT = Path(sys.modules[__package__].__file__).resolve().parents[1]
PRODUCT = Path(__file__).resolve().parents[3]
HELLO = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}, {"method": "notifications/initialized"},
         {"id": 2, "method": "tools/call", "params": {"name": "status", "arguments": {}}}]


def python():
    """The Python that whoever is outside starts the brain with: the product's own, whatever this runs in."""
    own = PRODUCT / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(own) if own.is_file() else sys.executable.replace("pythonw.exe", "python.exe")


def away():
    """Where the pages are, when nobody would look for them there; else ""."""
    return "" if store.home() == store.home("") else str(store.home())


def typed(rest):
    """What they can type, as it works in any folder."""
    there = away().replace("'", "''")
    return (f"$env:BRAIN_HOME='{there}'; " if there else "") + f"{'& ' if os.name == 'nt' else ''}\"{python()}\" -m brain {rest}"


def command(name):
    return [python(), "-m", "brain", "mcp", "--as", name]


def given(key=None):
    """What the plug must be told, as the tool may start it with nothing of this: where the program is, that no file of the
    project it is started in stands in for a part of it, and the brain, where that is not in its usual place. key: it may also hand things
    over to be done (gate.py)."""
    return {**gate.told(key), "PYTHONPATH": str(ROOT), "PYTHONSAFEPATH": "1", **{k: v for k, v in (("BRAIN_HOME", away()), ("BRAIN_SETTINGS", os.environ.get("BRAIN_SETTINGS"))) if v}}


def entry(name, key=None):
    first, *rest = command(name)
    return json.dumps({"mcpServers": {"brain": {"command": first, "args": rest, "env": given(key)}}})


def how(name, out=False, key=None, old=None):
    """The tool's own command that connects it, or takes the connection out again; None when it has none here. old: an entry
    it had (_entry), to be put back as it was."""
    exe, add, env, remove = TOOLS.get(name, ("", None, "", None))
    found = exe and shutil.which(exe)
    if not found or out and not remove:
        return None
    asks, told = old or (() if out else command(name), {} if out else given(key))
    what = [found, *remove, "brain"] if out else [found, *add, "brain", *(x for k, v in told.items() for x in (env, f"{k}={v}")), "--", *asks]
    if found.lower().endswith((".cmd", ".bat")) and any(c in x for x in what for c in "&|<>^%"):       # (the shell would read these as its own)
        return None
    return what


def run(what):
    """-> (whether it went well, what it said)"""
    try:
        r = subprocess.run(what, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, type(e).__name__
    return r.returncode == 0, " ".join((r.stdout + " " + r.stderr).split())[-300:]


def join(name, key=None):
    """The connection made, or made anew where an older one of that name stands. -> (whether, what was said)"""
    fine, said = run(how(name, key=key))
    if not fine and "already exists" in said:
        if not how(name, True):
            return False, "an older server called brain is in its settings. Take that out there first."
        run(how(name, True))
        fine, said = run(how(name, key=key))
    return fine, said


def works():
    """Whether the plug answers as a tool would start it: in a folder with a program of the same name, knowing only what it
    is given."""
    env = {k: v for k, v in os.environ.items() if k not in ("BRAIN_HOME", "BRAIN_SETTINGS", "PYTHONPATH")}
    with tempfile.TemporaryDirectory() as project:
        (Path(project) / "brain.py").write_text("raise SystemExit(1)\n")
        try:
            r = subprocess.run(command("check"), input="".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in HELLO), capture_output=True, text=True, encoding="utf-8", errors="replace",
                               cwd=project, env={**env, **given()}, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            said = next(m["result"] for m in map(json.loads, r.stdout.splitlines()) if m.get("id") == 2)
        except (OSError, ValueError, KeyError, StopIteration, subprocess.TimeoutExpired):
            return False
    return not said.get("isError", True) and not said["content"][0]["text"].startswith("0 pages")


def _entry(name):
    """(command, env) of the server called brain in a tool's own settings, only looked at; None where none is found."""
    try:
        if name == "claude-code":
            at = json.loads((Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()) / ".claude.json").read_text(encoding="utf-8-sig"))["mcpServers"]["brain"]
        else:
            at = tomllib.loads((Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml").read_text(encoding="utf-8-sig"))["mcp_servers"]["brain"]
        return [at["command"], *at.get("args", [])], dict(at.get("env") or {})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _left():
    """The places it was run from before: beside the pages, and in other folders of this product."""
    return [store.home().parent / "engine", Path.home() / "Brain" / "engine", Path.home() / "not-skynet-brain" / "engine", PRODUCT / "app" / "wiki", PRODUCT / "brain"]


def _old(what, env):
    """Whether an entry is this brain's, and starts it from one of those places."""
    plain = lambda p: os.path.normcase(os.path.abspath(p))
    if what[1:4] != ["-m", "brain", "mcp"] or env.get("BRAIN_HOME") and plain(env["BRAIN_HOME"]) not in map(plain, (store.home(), store.home().parent, Path.home() / "Brain", Path.home() / "Brain" / "pages")):
        return False
    return any(p and plain(p) != plain(now) and any((plain(p) + os.sep).startswith(plain(d) + os.sep) for d in _left()) for p, now in ((what[0], python()), (env.get("PYTHONPATH"), ROOT)))


def lags():
    """[a line for each AI whose entry still starts the brain from an older place, with what they can type]"""
    return [f"{name} still goes to the brain by its old place. Type: {typed(f'plug {name}' + (' --act' if at[1].get(gate.KEY) else ''))}"
            for name in ("claude-code", "codex") if (at := _entry(name)) and _old(*at)]


def replug():
    """29 Dec 2026: the brain's program is in the product's folder alone. Each AI whose entry still starts it from an older
    place gets today's, with the key it may act by: that is nowhere but in the entry, so it is read first, and an entry that
    cannot be made anew is put back. -> what there is to say, a line each, never the key"""
    if (PRODUCT / ".git").is_file():        # (a work copy: its folder is gone one day)
        return []
    said, there = [], {name: _entry(name) for name in ("claude-code", "codex")}
    old = {name: at for name, at in there.items() if at and _old(*at)}
    if old and not works():
        return ["The brain does not answer from its new place, so no AI was connected anew."]
    for name, (what, env) in old.items():
        key = env.get(gate.KEY)
        lost = bool(key and settings.gate() and not gate.fits(name, key))
        back, out, new = how(name, old=(what, env)), how(name, True), how(name, key=None if lost else key)
        by_hand = f"Type: {typed(f'plug {name}' + (' --act' if key and not lost else ''))}"
        if not (back and out and new):
            said.append(f"{name} still goes to the brain by its old place. {by_hand}")
            continue
        run(out)
        fine, why = run(new)
        if fine:
            said.append(f"{name} is connected anew: open a new conversation there." + (" Its key to act was not one of yours any more, so it only looks." if lost else ""))
        else:
            kept = _entry(name) or run(back)[0]
            said.append(f"{name} could not be connected anew ({why.replace(key or chr(0), '(its key)')}): it has {'its old way in' if kept else 'none now'}. {by_hand}")
    if any((d / "brain").is_dir() for d in _left()[:2]):
        said += [f"{name} may still go to the brain by its old place, which is not used any more. Type: {typed(f'plug {name}')}" for name in sorted(settings.read("plugs.json", {})) if name not in ("not-skynet", "outside") and not there.get(name)]
    return said
