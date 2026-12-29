"""Routine, low-stakes actions that need no spoken yes-check (used by guard.py):
clearing scratch files (temp folders, caches, backup copies, Assistant display pages) and closing everyday apps.
Everything else risky still waits for a yes."""
import os
import re

import notskynet_paths as P

_STATE = re.escape(os.path.abspath(P.STATE)) + r"\\"          # (his throwaway part, wherever that is)
SAFE_PATH = re.compile(r"(?i)(^[\"']?" + _STATE + r"|\\temp\\|/tmp/|\\scratchpad\\|__pycache__|\.bak\w*$|\.bak\w*[\"' ]|\\assistant\\(?:hud|data)\\display\\|\$env:temp|\\appdata\\local\\temp\\)")
SAFE_APPS = r"(notepad|calc|calculatorapp|mspaint|spotify|discord|whatsapp|stremio|snippingtool|taskmgr|winword|excel|powerpnt)"
DELETE = re.compile(r"(?i)\b(rm|del|erase|rmdir|rd|Remove-Item|ri)\b")
KILL = re.compile(r"(?i)\b(Stop-Process|taskkill)\b")
OTHER_RISK = re.compile(r"(?i)\b(git|winget|choco|scoop|pip|npm|reg|schtasks|shutdown|Stop-Computer|Restart-Computer|Format-Volume|diskpart|Clear-Disk|curl|Invoke-WebRequest|Invoke-RestMethod|Send-MailMessage)\b")
NOT_APPS = re.compile(r"(?i)\b(explorer|powershell|pwsh|node|python|pythonw|claude|cmd|wscript|msedge|chrome)\b")


# What runs a script or a server and holds no work of theirs: never an app they write in
RUNNERS = {"cmd.exe", "python.exe", "pythonw.exe", "py.exe", "node.exe", "powershell.exe", "pwsh.exe", "java.exe", "ruby.exe", "php.exe", "deno.exe", "bun.exe", "uvicorn.exe"}
BY_ID = re.compile(r"(?i)^\s*(?:taskkill(?:\.exe)?((?:\s+//?(?:F|T))*)\s+//?PID\s+(\d+)((?:\s+//?(?:F|T))*)|Stop-Process\s+(?:-Id\s+)?(\d+)((?:\s+-(?:Force|Confirm:\$false))*))\s*$")


def own_start(cmd, log_file, product):
    """This closes one script or server, by its number, that Assistant started himself: the log of his actions has the
    command, seconds before the program began, with the very file it runs. (26 Dec 2026: he started their app's little
    server, was told to close it, and asked four times whether he may.) Anything not plainly so: False, and it asks."""
    m = BY_ID.match(cmd)
    if not m:
        return False
    try:
        import ast, datetime as dt, psutil
        p = psutil.Process(int(m.group(2) or m.group(4)))
        if p.name().lower() not in RUNNERS:
            return False
        flat = lambda s: re.sub(r"[\\/]+", "/", s).lower()
        files = {flat(f) for f in re.findall(r"[A-Za-z]:[\\/](?:(?![A-Za-z]:[\\/])[^\"'<>|*?])+?\.(?:bat|cmd|ps1|py|pyw|js|mjs|cjs|ts|jar|rb|php)\b", " ".join(p.cmdline()))}
        root = flat(product).rstrip("/") + "/"
        if not files or any(f.startswith(root) for f in files):      # (never a part of himself)
            return False
        born = p.create_time()
        with open(log_file, encoding="utf-8") as fh:
            lines = fh.read().splitlines()[-2000:]
        for line in reversed(lines):
            e = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)  (?:Bash|PowerShell)[~*]?  (.*)$", line)
            if not e:
                continue
            t = dt.datetime.strptime(e.group(1), "%Y-%m-%d %H:%M:%S").timestamp()
            if t < born - 60:
                break
            if t <= born + 1 and any(f in flat(ast.literal_eval(e.group(2))) for f in files):
                return True
    except Exception:
        pass
    return False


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
    """One plain command that deletes or closes something: is it routine?"""
    if KILL.search(cmd):
        if DELETE.search(cmd) or NOT_APPS.search(cmd) or re.search(r"(?i)\s/PID\b|-Id\s", cmd):
            return False
        return bool(re.search(r"(?i)(-Name\s+|/IM\s+|\s)[\"']?" + SAFE_APPS + r"(\.exe)?\b", cmd))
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
    """Every delete and every closing of a program in this command is routine (scratch files, everyday apps). It says
    nothing about the rest of the command: the guard still reads that (23 Nov 2026: "rm /tmp/a; shred ~/Documents/x"
    passed whole, because the first part was routine)."""
    if OTHER_RISK.search(cmd) or re.search(r"`|\$\(", cmd):
        return False
    # a folder put in a variable first ($d = "C:/.../state/display"; Remove-Item "$d/x.html") is that folder
    for name, value in re.findall(r"""\$(\w+)\s*=\s*["']([^"'$`]+)["']""", cmd):
        cmd = re.sub(r"\$" + name + r"(?![\w])", lambda _m: value, cmd)
    parts = [p.strip() for p in re.split(r";|&&|\|\||\||\n", cmd) if DELETE.search(p) or KILL.search(p)]
    return bool(parts) and all(_one(p) for p in parts)
