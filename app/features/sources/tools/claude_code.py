"""Claude Code: in the terminal, the desktop app or an editor. It keeps every conversation in ~/.claude/projects, a file
each, a line of JSON per message. A mark is how far a file was read. Only a person's own conversations count: those that
a program started (another assistant, a script) are not theirs, nor those of the assistant that comes with this brain: it has a
source of its own (not_skynet.py)."""
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

from . import not_skynet

STARTED_BY_A_PROGRAM = "sdk"
TAPPED = 200                    # characters an answer to tap has at most
MOST = 60_000                   # characters handed over at once
# (what the program writes itself, also where it does not say so)
OWN = re.compile(r"\s*(?:<(?:command-(?:name|message|args)|local-command-\w+|task-notification|system-reminder|bash-(?:input|stdout|stderr))\b|\[Request interrupted by user)")


def root():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def now():
    return {f.stem: f.stat().st_size for f in root().glob("*/*.jsonl")}


def _own():
    """The assistant's conversations: it writes down which they are, as it works in the person's own folder."""
    try:
        return set((not_skynet.home() / "state" / "marks" / "own-sessions.txt").read_text(encoding="utf-8").split())
    except OSError:
        return set()


def turns(marks, since):
    files, own = [], _own()
    for f in root().glob("*/*.jsonl"):
        try:
            st = f.stat()
        except OSError:
            continue
        if f.stem not in own and st.st_size > marks.get(f.stem, 0) and st.st_mtime >= since - 2:       # (a file's time is a little coarser than the clock)
            files.append((st.st_mtime, f))
    for _, f in sorted(files):
        try:
            found = _read(f, marks.get(f.stem, 0), since)
        except OSError:         # held by another program: next time
            continue
        if found:
            yield f.stem, *found


def _read(f, at, since):
    """(new mark, folder, turns) of what is new in a file; None when there is nothing yet."""
    out, folder, size = [], "", 0
    with open(f, "rb") as lines:
        lines.seek(at)
        for line in lines:
            if not line.endswith(b"\n") or size > MOST:       # (still being written, or enough for once)
                break
            said, where = _parse(line)
            at += len(line)
            folder = where or folder
            if where and any(Path(where).is_relative_to(d) for d in not_skynet.rooms()):       # (the assistant at work on itself)
                continue
            for turn in said:
                if turn["at"] >= since:
                    out.append(turn)
                    size += len(turn["text"])
    return (at, folder, out) if out else None


def _parse(line):
    if not any(kind in line for kind in (b'"user"', b'"assistant"', b'"queued_command"')):
        return [], ""
    try:
        o = json.loads(line)
        said, folder = _turns(o)
        return [{**turn, "at": datetime.fromisoformat(o["timestamp"]).timestamp() + i / 1000} for i, turn in enumerate(said)], folder
    except (ValueError, AttributeError, TypeError, KeyError):
        return [], ""


def _turns(o):
    if o.get("type") == "attachment" and o["attachment"].get("type") == "queued_command" and o["attachment"].get("commandMode") == "prompt":
        o = {**o, **o["attachment"], "type": "user", "message": {"content": o["attachment"].get("prompt")}, "timestamp": o["timestamp"]}      # typed while the AI was still at work
    if o.get("type") not in ("user", "assistant") or o.get("isSidechain") or str(o.get("entrypoint", "")).startswith(STARTED_BY_A_PROGRAM):
        return [], ""
    content = (o.get("message") or {}).get("content")
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else [b for b in content or [] if isinstance(b, dict)]
    text = "\n".join(b["text"] for b in blocks if b.get("type") == "text" and b.get("text"))
    if o["type"] == "user" and any(b.get("type") == "tool_result" for b in blocks):
        return _answered(o, blocks), o.get("cwd") or ""
    if o["type"] == "user":
        command = re.search(r"(?s)<command-name>.*<command-args>(.+?)</command-args>", text)
        text = command[1] if command else text      # (after /something: their own words too)
        # (an answer that the phone app suggested and they tapped and sent: chosen by them, though not typed. Not so elsewhere: a
        # link can fill in a message on a PC)
        tapped = o.get("clientPlatform") in ("ios", "android") and len(text) <= TAPPED
        typed = (command or (o.get("origin") or {}).get("kind") == "human") and not (o.get("isMeta") or o.get("isCompactSummary") or not tapped and (o.get("hostSaysNotTyped") or o.get("mayNotBeTyped") or o.get("textNotTyped")))
        # (a program's own words say so; what says nothing is a record of a kind that is not known here: health.py tells it)
        program = (o.get("origin") or {}).get("kind") or any(o.get(k) for k in ("isMeta", "isCompactSummary", "hostSaysNotTyped", "mayNotBeTyped", "textNotTyped")) or OWN.match(text)
        return ([{"who": "person", "text": text}] if typed and text else [{"who": "unclear", "text": "?"}] if text and not program else []), o.get("cwd") or ""
    changed = [str((b.get("input") or {}).get("file_path")) for b in blocks if b.get("type") == "tool_use" and b.get("name") in ("Write", "Edit", "NotebookEdit") and (b.get("input") or {}).get("file_path")]
    text = "\n".join(t for t in (text, f"[changed {', '.join(changed)}]" if changed else "") if t)
    return ([{"who": "ai", "text": text}] if text else []), o.get("cwd") or ""


def _answered(o, blocks):
    """What they said in a dialog: the answers to its questions, or why they refused a step. All else a tool gives back is not them, and a
    question is the AI's."""
    result = o.get("toolUseResult")
    if isinstance(result, dict) and isinstance(result.get("answers"), dict):
        return [turn for q, a in result["answers"].items() if a
                for turn in ({"who": "ai", "text": str(q)}, {"who": "person", "text": ", ".join(map(str, a)) if isinstance(a, list) else str(a)})]
    if o.get("toolDenialKind") == "user-rejected":
        for b in blocks:
            said = b.get("content") if isinstance(b.get("content"), str) else "\n".join(p.get("text", "") for p in b.get("content") or [] if isinstance(p, dict))
            if "the user said:" in said:
                return [{"who": "person", "text": said.partition("the user said:")[2].strip()}]
    return []
