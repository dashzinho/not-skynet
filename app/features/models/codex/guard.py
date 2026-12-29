"""The safety guard for the Codex harness: the same rules as app/core/engine/guard/guard.py, which Claude Code runs as a
PreToolUse hook. Codex has the same kind of hook (19 Dec 2026); what differs is what it hands over:

  - a command is "Bash" whatever shell runs it, and on Windows that shell is PowerShell: handed on as PowerShell;
  - a file is changed by "apply_patch", whose input is the patch as one text: every file it names is handed on as a
    file written (the lines it adds as what is written), and one refusal refuses the whole patch;
  - a connector's tool (mcp__...) goes to the lock for what goes out (app/core/engine/guard/guard_send.py).

Two things about Codex decide how this is written. A hook that could not be started, or that it does not trust, is
skipped WITHOUT A WORD and the command runs (tried against Codex 0.179 on 19 Dec 2026). So the harness asks this file
a question it must refuse ("__selfcheck__") through the very command line Codex will use, before it takes a request
(codex/index.js), and here anything that cannot be checked is refused, never let through.

Standard library only: it is started for every tool call."""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_CORE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "core", "engine")
MIND = os.path.join(_CORE, "guard")          # the checks
UNCHECKED = "The guard could not check this (it did not answer, or ended with an error), so it is not done. Say so in one sentence; do not look for a way round it."


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    sys.exit(0)


def asked(script, call, home=None):
    """What the guard says to one call in Claude Code's form: the reason it refuses, or '' when it lets it through.
    home: asked in that folder as its home (the self-check: what it refuses there is in no record of the person's)."""
    env = dict(os.environ)
    if home:
        env.update(NOTSKYNET_HOME=home, NOTSKYNET_STATE=os.path.join(home, "state"), NOTSKYNET_CONFIG=os.path.join(home, "config"))
    # The guard applies its rules only in an assistant's session (ASSISTANT=1), and this file is started by nothing
    # else. Said here and not left to what Codex hands a hook: 19 Dec 2026, the first try judged nothing at all.
    env["ASSISTANT"] = "1"
    env["PYTHONPATH"] = os.pathsep.join(p for p in (os.path.join(_CORE, "settings"), env.get("PYTHONPATH")) if p)
    try:
        r = subprocess.run([sys.executable, os.path.join(MIND, script)], input=json.dumps(call), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return UNCHECKED
    if r.returncode != 0:
        return UNCHECKED
    out = (r.stdout or "").strip()
    if '"deny"' not in out:
        return ""
    try:
        return json.loads(out.splitlines()[-1])["hookSpecificOutput"]["permissionDecisionReason"] or "Stopped by the safety guard."
    except Exception:
        return "Stopped by the safety guard."


FILE = re.compile(r"^\*\*\* (Add File|Update File|Delete File|Move to): (.+?)\s*$")


def files_of(patch, cwd):
    """[(path, what it adds)] for every file a patch names."""
    out, cur = [], None
    for line in str(patch).splitlines():
        m = FILE.match(line)
        if m:
            p = m.group(2).strip().strip('"')
            cur = [p if os.path.isabs(p) else os.path.normpath(os.path.join(cwd or os.getcwd(), p)), []]
            out.append(cur)
        elif cur is not None and line.startswith("+"):
            cur[1].append(line[1:])
    return [(p, "\n".join(added)) for p, added in out]


def main():
    try:
        d = json.loads(sys.stdin.read() or "{}")
    except Exception:
        deny(UNCHECKED)
    tool, inp = str(d.get("tool_name") or ""), d.get("tool_input")
    if tool == "__selfcheck__":
        # the harness's question before it takes a request: this answer proves the hook's command line starts, that
        # its answer is read, and that the guard itself runs here (a harmless command goes through it)
        # ...and that it judges: a command it must stop (only judged, never run) is stopped, a harmless one is not
        shell = "PowerShell" if os.name == "nt" else "Bash"
        # (19 Dec 2026: asked in a throwaway home. Every start of Codex wrote a refused "shutdown" into the person's
        # action log.)
        import shutil, tempfile
        home = tempfile.mkdtemp(prefix="guardproof-")
        try:
            for sub in ("state", "config"):
                os.mkdir(os.path.join(home, sub))
            stops = asked("guard.py", {"tool_name": shell, "tool_input": {"command": "shutdown /s /t 0"}, "cwd": home}, home)
            lets = asked("guard.py", {"tool_name": shell, "tool_input": {"command": "echo ok"}, "cwd": home}, home)
        finally:
            shutil.rmtree(home, ignore_errors=True)
        deny("selfcheck: ok" if stops and stops != UNCHECKED and lets == "" else "selfcheck: the guard does not judge here")
    if os.environ.get("NOTSKYNET_HELPER") == "1":
        # a small helper's session (codex/index.js CodexMini) has no tool at all, whatever it asks for
        deny("This session has no tools. Answer in words only.")
    if not isinstance(inp, dict):
        inp = {"command": inp} if isinstance(inp, str) else {}
    base = {k: d.get(k) for k in ("session_id", "cwd", "hook_event_name") if d.get(k) is not None}
    if tool == "Bash":
        cmd = inp.get("command")
        if isinstance(cmd, list):
            cmd = " ".join(str(c) for c in cmd)
        if not isinstance(cmd, str) or not cmd.strip():
            deny(UNCHECKED)
        why = asked("guard.py", {**base, "tool_name": "PowerShell" if os.name == "nt" else "Bash", "tool_input": {**inp, "command": cmd}})
    elif tool == "apply_patch":
        patch = inp.get("command") or inp.get("patch") or inp.get("input") or ""
        named = files_of(patch, d.get("cwd"))
        if not named:
            deny(UNCHECKED)                      # a change to files that names none cannot be judged
        why = ""
        for p, added in named:
            why = asked("guard.py", {**base, "tool_name": "Write", "tool_input": {"file_path": p, "content": added}})
            if why:
                break
    elif tool.startswith("mcp__"):
        why = asked("guard_send.py", {**base, "tool_name": tool, "tool_input": inp})
    elif re.search(r"(?i)web|search|fetch|browse", tool):
        # (19 Dec 2026) what it reads from the web is handed on so that the turn is marked as one that read outside
        why = asked("guard.py", {**base, "tool_name": "WebFetch" if isinstance(inp.get("url"), str) else "WebSearch", "tool_input": inp})
    else:
        why = ""                                 # its plan, its notes to itself: nothing that reaches the PC
    if why:
        deny(why)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        deny(UNCHECKED)
