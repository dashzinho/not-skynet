"""Routine, low-stakes actions that need no spoken yes-check (used by guard.py):
clearing scratch files (temp folders, caches, backup copies, Assistant display pages).
Everything else risky still waits for a yes."""
import os
import re

import notskynet_paths as P

_STATE, _HOME = (re.escape(os.path.abspath(d)) + r"\\" for d in (P.STATE, P.HOME_DIR))          # (his throwaway part, wherever that is, and all of his)
# (the real temporary folders, from the root on: a folder of theirs that is only called tmp, temp or scratchpad is no scratch, C:\Temp neither;
# nor is a backup copy outside his own folders)
SAFE_PATH = re.compile(r"(?i)(^" + _STATE + r"|^\\tmp\\|^\$env:(?:te?mp|localappdata\\temp)\\|^[a-z]:\\windows\\temp\\|^[a-z]:\\users\\[^\\]+\\appdata\\local\\temp\\|\\__pycache__[\\ ]|^" + _HOME + r".*\.bak\w* $)")
# (what he remembers and his settings ask, wherever they live: a home inside a temporary folder too)
KEPT = re.compile("(?i)(?:" + "|".join(re.escape(os.path.abspath(d)) for d in (P.CONFIG, P.BRAIN, P.SHARED_HOME or P.BRAIN)) + r")(?:\\|$)(?!.*\.bak\w*$)")
DELETE = re.compile(r"(?i)\b(rm|del|erase|rmdir|rd|Remove-Item|ri)\b")
OTHER_RISK = re.compile(r"(?i)\b(git|winget|choco|scoop|pip|npm|reg|schtasks|shutdown|Stop-Computer|Restart-Computer|Format-Volume|diskpart|Clear-Disk|curl|Invoke-WebRequest|Invoke-RestMethod|Send-MailMessage)\b")


def apart(cmd):
    """The command with each thing it names standing by itself, as PowerShell reads it: "a,b" is two, and -Path:a names a. What is in
    quotes, or in the braces of a name, stays."""
    cmd = re.sub(r"(\"[^\"]*\"|'[^']*'|(?<=\S)\{[^{}\s]*\})|,", lambda m: m[1] or " ", cmd)
    return re.sub(r"(?<!\S)(-\w+):(?!\$(?:true|false)\b)", r"\1 ", cmd)


def _targets(cmd):
    """What a delete command names, one by one (a quoted name is one target, spaces and all): everything after the
    verb that is not an option."""
    toks = re.findall(r"\"[^\"]*\"|'[^']*'|\S+", apart(cmd))
    switch = r"/[aqsfp]\w?" if not re.search(r"(?i)\b(?:rm|ri|remove-item)\b", cmd) else r"(?!)"       # (cmd's own: to the others /c is a drive)
    out = []
    for t in toks[1:]:
        t = t.strip("\"'")
        if not t or t.startswith("-") or re.fullmatch(switch, t, re.I):       # -rf, -Recurse, /s /q
            continue
        out.append(t)
    return out


FULL = re.compile(r"(?i)(?:[a-z]:[\\/]|/|~[\\/]|\$\{?\w)")
_VERB = re.compile(r"(?i)(?:^|[\s\"'({&])(?:rm|del|erase|rmdir|rd|Remove-Item|ri|unlink|Clear-Content)(?=\s|$)")
_VALUED = re.compile(r"(?i)-(?:i?name|type|[acm]?time|[acm]?min|newer|maxdepth|mindepth|size|filter|include|exclude|erroraction|ea|depth|first|last|perm|links)")


def _bare(words):
    """Is one of these the name of a thing without where it is? (the value of an option such as -Exclude or -ErrorAction names nothing to delete)"""
    skip = False
    for t in re.findall(r"(?:\"[^\"]*\"|'[^']*'|[^\s\"'])+", apart(words)):          # ("$TEMP/a_"* is one name)
        if skip or t.startswith("-"):
            skip = not skip and bool(_VALUED.fullmatch(t))
            continue
        t = t.strip("\"'(){}@")
        if re.search(r"[\w*?]|^\.", t) and not FULL.match(t) and not re.match(r"\d*[<>]", t):          # (a star is everything there is, 2024 is a folder, and "." is the one the shell stands in)
            return True
    return False


def fed(cmd, ps):
    """The parts that are deleted by name through a pipe, each with what it comes from. (rm in Bash reads nothing from a pipe; xargs does.)"""
    ps, out = ps or bool(re.search(r"(?i)\b(?:powershell|pwsh)\b", cmd)), []
    for line in re.split(r";|&&|\|\||\n", cmd):
        segs = line.split("|")
        out += [segs[0] for s in segs[1:] if _VERB.search(s) and re.match(r"(?i)\s*(?:sudo\s+)?xargs\b" + (r"|\s*(?:rm|del|erase|rmdir|rd|Remove-Item|ri|Clear-Content)\b" if ps else r"|\s*(?:Remove-Item|ri|Clear-Content)\b"), s)]
    return out


def loose(cmd, inside, ps=True):
    """Does a delete in it name something without saying where it is ("rm -rf $TEMP/x Documents"), or take the names from a pipe that does not
    say it? inside: it runs in a folder of his own, where a plain name is his."""
    for src in fed(cmd, ps):
        verb = re.match(r"\W*([\w-]+)(.*)", src, re.S)
        if not verb or not re.fullmatch(r"(?i)find|Get-ChildItem|gci|Get-Item|gi" + ("|ls|dir" if ps or inside else ""), verb[1]):
            return True
        if not inside and (_bare(verb[2]) or not re.search(r"[\\/]", verb[2])):
            return True
    if inside:
        return False
    for part in re.split(r";|&&|\|\||\||\n", cmd):
        m, f = _VERB.search(part), re.search(r"\bfind\s", part) if re.search(r"\s-(?:delete|exec)", part) else None
        if m and _bare(part[m.end():]) or f and _bare(re.split(r"\s-", part[f.end() - 1:], maxsplit=1)[0]):
            return True
    return False


def _one(cmd):
    """One plain command that deletes something: is it routine?"""
    if DELETE.search(cmd):
        # every single target must be scratch (one safe name at the end does not cover a real folder before it)
        for name, at in (("USERPROFILE", os.path.expanduser("~")), ("NOTSKYNET_STATE", P.STATE), ("NOTSKYNET_HOME", P.HOME_DIR)):
            cmd = re.sub(rf"(?i)(?<![\w\\/])\$env:{name}(?=[\\/])", lambda _m: os.path.abspath(at), cmd)
        paths = [t for t in _targets(cmd) if not re.fullmatch(r"(?i)-?(?:path|literalpath|recurse|force|erroraction|silentlycontinue|confirm:\$false|ea|0)", t)]
        if not paths or not all(SAFE_PATH.search(p.replace("/", "\\") + " ") and not KEPT.match(p.replace("/", "\\")) and re.match(r"(?i)[A-Za-z]:[\\/]|\$env:\w+|/tmp/", p) for p in paths):
            return False
        if re.search(r"\.\.(?=[\\/\s\"']|$)", cmd):          # no climbing out of the safe folder
            return False
        return True
    return False


def routine(cmd, ps=True):
    """Every delete in this command is routine (scratch files). It says
    nothing about the rest of the command: the guard still reads that (23 Nov 2026: "rm /tmp/a; shred ~/Documents/x"
    passed whole, because the first part was routine)."""
    if OTHER_RISK.search(cmd) or re.search(r"(?i)`|\$\(|\$env:\w+\s*=", cmd) or fed(cmd, ps):
        return False
    # a folder put in a variable first ($d = "C:/.../state/display"; Remove-Item "$d/x.html") is that folder
    for name, value in re.findall(r"""\$(\w+)\s*=\s*["']([^"'$`]+)["']""", cmd):
        if len(re.findall(rf"(?i)\$\{{?{name}\}}?\s*(?:[-+*/]?=|in\b)", cmd)) > 1:      # (given a second value: which one is deleted is not known)
            return False
        cmd = re.sub(r"\$" + name + r"(?![\w])", lambda _m: value, cmd)
    parts = [p.strip() for p in re.split(r";|&&|\|\||\||\n", cmd) if DELETE.search(p)]
    return bool(parts) and all(_one(p) for p in parts)
