"""The AI that reads a paper. It gets text and gives text back: it has no tools, sees nothing else, and what it says is
checked by code before a word of it is written. Any model can be it."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.request
from pathlib import Path

from . import settings


class Unavailable(Exception):
    """The AI cannot be reached now: what was to be read waits, however long it takes."""


class Unclear(Exception):
    """It answered, but not in the form asked for: worth a few more tries."""


def _set():
    s = settings.load()
    return {**s, **s["meanwhile"]}


def who():
    return [_set()["worker"], _set()["model"]]


def there(ask):
    """Whether the AI answers at all: then what it failed at is the fault of what it was given."""
    try:
        ask('Answer with this and nothing else: {"here": true}', "Are you there?")
    except Unavailable:
        return False
    except Unclear:
        pass
    return True


def ask(system, text):
    s = _set()
    said = {"claude": _claude, "codex": _codex, "ollama": _ollama, "local": _local}[s["worker"]](system, text, s)
    found = re.search(r"\{.*\}", said, re.S)
    try:
        out = json.loads(found[0]) if found else None
    except ValueError:
        out = None
    if not isinstance(out, dict):
        if "{" not in said and re.search(r"(?i)limit|log ?in|overloaded|try again", said[:300]):
            raise Unavailable(said.strip()[:200])
        raise Unclear("its answer was not in the form asked for")
    return out


def claude():
    """Where Claude Code is, or ""."""
    exe = shutil.which("claude.exe") or shutil.which("claude")
    if exe and not exe.lower().endswith(".exe"):       # (the npm shim goes through a shell, which drops empty arguments)
        real = Path(exe).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
        exe = str(real) if real.exists() else exe
    return exe or ""


def connector(tool, args):
    """One answer of a service they connected to their Claude, as the service gave it: read here by code, never as an AI tells it.
    It may call this one tool and no other, with these words and no others, and is ended when the answer is there."""
    if settings.switched_off(tool.split("__")[1]):
        raise Unavailable("it is switched off")
    exe = claude()
    if not exe:
        raise Unavailable("Claude Code is not installed")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))} | {"MCP_CONNECTION_NONBLOCKING": "0", "ENABLE_TOOL_SEARCH": "true", "MAX_MCP_OUTPUT_TOKENS": "200000"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty:
        try:
            p = subprocess.Popen([exe, "-p", "--model", "haiku", "--output-format", "stream-json", "--verbose", "--max-turns", "3", "--tools", "ToolSearch", "--allowedTools", f"ToolSearch,{tool}",
                                  "--setting-sources", "", "--no-session-persistence"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                 errors="replace", cwd=empty, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            raise Unavailable(type(e).__name__) from e
        late = threading.Timer(90, p.kill)
        late.start()
        try:
            p.stdin.write(f"Call ToolSearch with the query select:{tool} and then call that tool once, with exactly this input: {json.dumps(args)}. Say nothing.")
            p.stdin.close()
            return _answer(p.stdout, tool, args)
        except OSError as e:
            raise Unavailable(type(e).__name__) from e
        finally:
            late.cancel()
            p.kill()
            p.stdout.close()
            p.wait()


def shared(what):
    """What the assistant's core read of that account (app/core/engine/plugs/incoming.js), so that it is read once for everybody. None
    where there is no core to ask: then it is read here."""
    gate = settings.gate()
    if os.environ.get("BRAIN_DIRECT") or not gate.get("read"):
        return None
    try:
        with open(gate["at"], encoding="utf-8") as f:
            at = json.load(f)
        ask = urllib.request.Request(f"http://127.0.0.1:{int(at['port'])}/incoming?t={at['token']}", json.dumps({"what": what}).encode(), {"Content-Type": "application/json", "X-Brain-Key": gate["read"]})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(ask, timeout=960) as r:
            said = json.load(r)
    except TimeoutError as e:
        raise Unavailable("the assistant did not answer") from e
    except (OSError, ValueError, KeyError, TypeError):      # (it does not run, or is one that knows nothing of this)
        return None
    if not said.get("ok"):
        raise Unavailable(str(said.get("why")))
    return said.get("data")


def _answer(lines, tool, args):
    calls = set()
    for line in lines:
        try:
            said = json.loads(line)
        except ValueError:
            continue
        parts = (said.get("message") or {}).get("content") if said.get("type") in ("assistant", "user") else None
        for c in parts if isinstance(parts, list) else ():
            if c.get("type") == "tool_use" and c.get("name") == tool and c.get("input") == args:
                calls.add(c.get("id"))
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in calls:
                text = c.get("content")
                text = text if isinstance(text, str) else "".join(x.get("text", "") for x in text or ())
                try:
                    out = None if c.get("is_error") else json.loads(text)
                except ValueError:
                    out = None
                if isinstance(out, dict):
                    return out
                raise Unclear("the service gave no answer that can be read")
    raise Unavailable("the service is not connected, or did not answer")


def _claude(system, text, s):
    exe = claude()
    if not exe:
        raise Unavailable("Claude Code is not installed")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    with tempfile.TemporaryDirectory() as empty:
        try:
            r = subprocess.run([exe, "-p", "--model", s["model"], "--tools", "", "--strict-mcp-config", "--disallowedTools", "mcp__*", "--setting-sources", "", "--no-session-persistence",
                                "--system-prompt", system], input=text, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               cwd=empty, env=env, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Unavailable(type(e).__name__) from e
    if r.returncode:
        raise Unavailable((r.stdout or r.stderr).strip()[:200] or "it stopped")
    return r.stdout


def _ollama(system, text, s):
    body = {"model": s["model"], "stream": False, "format": "json", "options": {"num_ctx": 32768, "temperature": 0},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}]}
    try:
        with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=900) as r:
            return json.load(r)["message"]["content"]
    except (OSError, KeyError, ValueError) as e:
        raise Unavailable(f"Ollama: {type(e).__name__}") from e


def _local(system, text, s):
    """Any other server on this PC that speaks the OpenAI protocol: "url" is its address, up to /v1."""
    if not re.match(r"https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?(?:/|$)", s["url"]):
        raise Unavailable("its address is not on this PC")
    body = {"model": s["model"], "temperature": 0, "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}]}
    try:
        with urllib.request.urlopen(urllib.request.Request(s["url"].rstrip("/") + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=900) as r:
            return json.load(r)["choices"][0]["message"]["content"]
    except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
        raise Unavailable(f"the local server: {type(e).__name__}") from e


def _codex(system, text, s):
    """Codex has no way to be without tools: it runs in an empty folder, in its sandbox that only reads,
    without their settings and the tools named there, and keeps no record of it."""
    exe, pre = shutil.which("codex.exe"), []
    if not exe and (shim := shutil.which("codex")):
        script = Path(shim).parent / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
        exe, pre = (shutil.which("node"), [str(script)]) if script.exists() else (shim, [])
    if not exe:
        raise Unavailable("Codex is not installed")
    with tempfile.TemporaryDirectory() as empty, tempfile.TemporaryDirectory() as out:
        said, rules = Path(out) / "said.txt", Path(out) / "rules.md"
        rules.write_text(system, encoding="utf-8")
        try:
            r = subprocess.run([exe, *pre, "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check", "-C", empty, "-s", "read-only", "-c", 'approval_policy="never"', "-c", f"model_instructions_file='{rules.as_posix()}'",
                                *(["-m", s["model"]] if s["model"] else []), "-o", str(said), "-"], input=text, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               cwd=empty, timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Unavailable(type(e).__name__) from e
        if r.returncode or not said.exists():
            raise Unavailable((r.stderr or r.stdout).strip()[-200:] or "it stopped")
        return said.read_text(encoding="utf-8", errors="replace")
