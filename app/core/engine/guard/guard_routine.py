"""Routine, low-stakes actions that need no spoken yes-check (used by guard.py):
clearing scratch files (temp folders, caches, backup copies, Assistant display pages).
Everything else risky still waits for a yes."""
import os
import re

import notskynet_paths as P

_STATE = re.escape(os.path.abspath(P.STATE)) + r"\\"          # (his throwaway part, wherever that is)
SAFE_PATH = re.compile(r"(?i)(^[\"']?" + _STATE + r"|\\temp\\|/tmp/|\\scratchpad\\|__pycache__|\.bak\w*$|\.bak\w*[\"' ]|\\assistant\\(?:hud|data)\\display\\|\$env:temp|\\appdata\\local\\temp\\)")
DELETE = re.compile(r"(?i)\b(rm|del|erase|rmdir|rd|Remove-Item|ri)\b")
OTHER_RISK = re.compile(r"(?i)\b(git|winget|choco|scoop|pip|npm|reg|schtasks|shutdown|Stop-Computer|Restart-Computer|Format-Volume|diskpart|Clear-Disk|curl|Invoke-WebRequest|Invoke-RestMethod|Send-MailMessage)\b")


def _targets(cmd):
    """What a delete command names, one by one (a quoted name is one target, spaces and all): everything after the
    verb that is not an option."""
    toks = re.findall(r"\"[^\"]*\"|'[^']*'|\S+", cmd)
    out = []
    for t in toks[1:]:
        t = t.strip("\"'")
        if not t or t.startswith("-") or re.fullmatch(r"/[a-zA-Z]{1,2}", t):       # -rf, -Recurse, /s /q
            continue
        out.append(t)
    return out


def _one(cmd):
    """One plain command that deletes something: is it routine?"""
    if DELETE.search(cmd):
        # every single target must be scratch (one safe name at the end does not cover a real folder before it)
        for name, at in (("USERPROFILE", os.path.expanduser("~")), ("NOTSKYNET_STATE", P.STATE), ("NOTSKYNET_HOME", P.HOME_DIR)):
            cmd = re.sub(rf"(?i)(?<![\w\\/])\$env:{name}(?=[\\/])", lambda _m: os.path.abspath(at), cmd)
        paths = [t for t in _targets(cmd) if not re.fullmatch(r"(?i)-?(?:path|literalpath|recurse|force|erroraction|silentlycontinue|confirm:\$false|ea|0)", t)]
        if not paths or not all(SAFE_PATH.search(p + " ") and re.match(r"(?i)[A-Za-z]:[\\/]|\$env:\w+|/tmp/", p) for p in paths):
            return False
        if re.search(r"\.\.(?=[\\/\s\"']|$)", cmd):          # no climbing out of the safe folder
            return False
        return True
    return False


def routine(cmd):
    """Every delete in this command is routine (scratch files). It says
    nothing about the rest of the command: the guard still reads that (23 Nov 2026: "rm /tmp/a; shred ~/Documents/x"
    passed whole, because the first part was routine)."""
    if OTHER_RISK.search(cmd) or re.search(r"`|\$\(", cmd):
        return False
    # a folder put in a variable first ($d = "C:/.../state/display"; Remove-Item "$d/x.html") is that folder
    for name, value in re.findall(r"""\$(\w+)\s*=\s*["']([^"'$`]+)["']""", cmd):
        cmd = re.sub(r"\$" + name + r"(?![\w])", lambda _m: value, cmd)
    parts = [p.strip() for p in re.split(r";|&&|\|\||\||\n", cmd) if DELETE.search(p)]
    return bool(parts) and all(_one(p) for p in parts)
