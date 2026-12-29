"""Marks a folder as trusted in ~/.claude.json so Claude Code does not ask "do you trust this folder" on launch, and its
first run as done: 22 Dec 2026, on a new PC the session nobody sees stood at "choose the text style" and every request
was typed into that menu. (Past it, a session with no login says so, and the app tells the person.)
Usage: trust.py <folder>   (called by the Claude Code launcher before it starts claude)"""
import json, os, sys, tempfile
p = os.path.expanduser("~/.claude.json")
folder = os.path.abspath(sys.argv[1])
try:
    d = json.load(open(p, encoding="utf-8"))
except FileNotFoundError:
    d = {}                                        # Claude Code was never run here
except Exception:
    sys.exit(0)                                   # never break the launch over this
projects = d.setdefault("projects", {})
keys = {folder, folder.replace("\\", "/"), folder.replace("\\", "/").lower()}
changed = d.get("hasCompletedOnboarding") is not True
d["hasCompletedOnboarding"] = True
for k in keys:
    v = projects.setdefault(k, {})
    if v.get("hasTrustDialogAccepted") is not True:
        v["hasTrustDialogAccepted"] = True; changed = True
if changed:
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2)
    os.replace(tmp, p)
print("trusted" if changed else "already trusted", folder)
