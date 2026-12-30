"""More of what the safety guard stops until his yes (guard.py reads this), and two things it needs to see them.

23 Nov 2026, an adversarial test of the guard found whole families it let through, because each rule knew one
spelling of one command: `pip` but not `pip3`, `Invoke-WebRequest` but not `iwr`, `gh pr create` but not
`gh -R x pr create`, `Remove-Item` but not `.Delete()`; and two holes that undid every rule at once: a harmless
delete in front ("rm /tmp/a; shred ~/Documents/x" passed as routine), and a wrapper whose body is a quoted string
(`bash -c "rm -rf ~/Documents"` was read as a message). So:

  inner(cmd)       the text inside a wrapper's quotes (bash -c, cmd /c, powershell -Command, sudo, eval ...), which
                   runs and is read like the command itself
  only_local(cmd)  a transfer whose every address is this PC itself (the app, a local server): not "out"
  MORE             the rules, by what they do, each matching the command however its options are ordered

Deliberately not here: plain overwrites and moves of his files (his everyday work; every file he edits through the
edit tools is copied first), and local project installs (npm install in a project)."""
import re

WRAPPER = re.compile(r"(?i)(?:^|[\s;&|(])(?:bash|sh|zsh|dash|cmd|powershell|pwsh|wsl|sudo|eval|xargs|iex|Invoke-Expression|Start-Process|env)(?:\.exe)?(?=\s)"
                     r"|\b(?:vscode(?:\.py)?[\"']?\s+terminal-run|terminal(?:\.py)?[\"']?\s+type)\b")       # (our own tools that type into a terminal)


def inner(cmd):
    """What a wrapper in this command would run: the command with its quotes opened (heredoc bodies stay closed:
    they are text handed to a program, and guard_code reads them when that program is an interpreter)."""
    if not WRAPPER.search(cmd):
        return ""
    import guard_io
    lines, found = guard_io.heredocs(cmd)
    out, at = [], 0
    for first, last, tag, col in found:
        out.extend(lines[at:first])
        out.append(lines[first][:col] + " " + lines[last][len(tag):])
        at = last + 1
    c = "\n".join(out + lines[at:])
    return re.sub(r"[\"'`]", " ", c)


LOCAL_URL = re.compile(r"(?i)(?:https?://)?(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?(?:/[^\s\"']*)?")


_FETCH = re.compile(r"(?i)^(?:\S*/)?(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod|Start-BitsTransfer)(?:\.exe)?\s")
_INTO = re.compile(r"(?i)\s(?:-[a-z]*o|--output|--output-document|-OutFile|-Destination)[\s=]+[\"']?([^\s\"';&|]+)")
_RUNS = re.compile(r"(?i)^(?:&\s*|sudo\s+|\.\s+|(?:cmd(?:\.exe)?\s+/c|start|start-process|(?:ba|z|da)?sh|python[\d.]*|py|node|powershell|pwsh|msiexec|chmod|source)(?:\.exe)?\s+)*(?:(?:-\w+|/\w+|bypass|\"\")\s+)*[\"']?([^\s\"']+)")
_CODE = re.compile(r"(?i)^(?:(?:ba|z|da)?sh|python[\d.]*|py|node|powershell|pwsh|source|\.)(?:\.exe)?\s")
_PROGRAM = re.compile(r"(?i)\.(?:exe|msi|bat|cmd|ps1|sh|vbs|com|scr|py|js|mjs|pl|rb)$|(?:^|/)[^.]+$")


def fetched_and_run(cmd):
    """a file that this line fetches from the internet and then runs, or ''"""
    got = set()
    for part in re.split(r"&&|\|\||[;&|\n]", cmd):
        part = part.strip()
        if _FETCH.match(part):
            into = [f.split("?")[0].split("#")[0] for f in _INTO.findall(part) + re.findall(r"https?://[^\s\"']+", part)]
            got |= {re.split(r"[\\/]", f)[-1].lower() for f in into}
            continue
        m = _RUNS.match(part)
        name = re.split(r"[\\/]", m[1])[-1].lower() if m else ""
        if name in got and name and (_CODE.match(part) or _PROGRAM.search(name)) and not part.lower().startswith("chmod"):
            return name
    return ""


def only_local(cmd):
    """Every address this transfer names is this PC. Anything that could hide another one makes it "out": a second
    host (with or without http://), a comment, --next, a config file, a value built by a sub-command."""
    if re.search(r"#|--next\b|\s-K\b|--config\b|\$\(|`", cmd) or not LOCAL_URL.search(cmd):
        return False
    rest = LOCAL_URL.sub(" ", cmd)
    for tok in re.split(r"\s+", rest):
        t = tok.strip("\"'")
        if not t or t.startswith(("-", "@")) or "=" in t and "@" in t:      # options, @files, form fields
            continue
        if re.search(r"(?i)^(?:[a-z][a-z0-9+.-]*://)", t) or re.match(r"(?i)^(?:[\w-]+\.)+[a-z]{2,}(?:[:/]|$)", t) and not re.search(r"(?i)\.(?:txt|json|md|csv|log|pdf|png|jpg|zip|html?|xml|ya?ml|py|js)$", t):
            return False
    return True


SEG = r"[^|;&\n]*"          # the rest of one command (not past a pipe or a separator)
MORE = [
    # ---- his data leaving this PC ----
    (r"(?i)\b(?:curl|wget)(?:\.exe)?(?=\s)" + SEG + r"(?:\$\(|`|\s-K\b|--config\b|\s-b\s|--cookie\b|--url-query\b|\s-H\s" + SEG + r"\$\()", "send data out"),
    (r"(?i)\b(?:iwr|irm|curl|wget|Invoke-WebRequest|Invoke-RestMethod)\b" + SEG + r"-(?:InFile|Body|Form)\b|\b(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b" + SEG + r"-Method\s+[\"']?(?:Post|Put|Patch|Delete)", "send data out"),
    (r"(?i)\.Upload(?:File|String|Data|Values)(?:Async)?\s*\(|\.(?:Post|Put|Send)Async\s*\(|Start-BitsTransfer\b" + SEG + r"Upload|bitsadmin\b" + SEG + r"/upload", "send data out"),
    (r"(?i)(?:^|[\s;&|(])(?:nc|ncat|netcat|socat)(?:\.exe)?\s+\S+|/dev/tcp/|\|\s*ssh\b|\bssh\b" + SEG + r"<\s*\S|\b(?:pscp|psftp)(?:\.exe)?\s|\brclone\s+(?:copy|sync|move)\b|"
     r"\baws\s+s3\s+(?:cp|sync|mv)\b|\bgsutil\s+(?:cp|rsync|mv)\b|\baz\s+storage\b" + SEG + r"upload", "send data out"),
    (r"(?i)\bpython\w*(?:\.exe)?\s+-m\s+http\.server\b" + SEG + r"(?:0\.0\.0\.0|--bind\s+(?!127\.|localhost))", "serve their files to the network"),
    (r"(?i)\b(?:Copy-Item|cp|copy|xcopy|robocopy)\b" + SEG + r"\\\\\\\\(?:[\w-]+\.)+[a-z]{2,}\\\\", "send data out"),
    # ---- acting online in their name ----
    (r"(?i)\bgh\b" + SEG + r"\b(?:pr|issue|release|repo|gist|secret|workflow|variable)\b" + SEG + r"\b(?:create|merge|close|comment|review|edit|ready|reopen|delete|upload|rename|archive|sync|set|run|fork)\b"
     r"|\bgh\b" + SEG + r"\bapi\b" + SEG + r"(?:\s-X\b|--method\b|\s-[fF]\b|--field\b|--raw-field\b|--input\b)", "publish or change something online in their name"),
    (r"(?i)\b(?:npm|pnpm|yarn|bun)(?:\.cmd)?\b" + SEG + r"\b(?:publish|unpublish)\b|\b(?:cargo|poetry|uv|flit|twine|vsce)\b" + SEG + r"\b(?:publish|upload)\b|\bgem\s+push\b|\bnuget\b" + SEG + r"\bpush\b|"
     r"\b(?:docker|podman)\b" + SEG + r"(?:\bpush\b|--push\b)|\b(?:vercel|netlify|firebase|wrangler)\b" + SEG + r"(?:\bdeploy\b|--prod\b)", "publish or change something online in their name"),
    # ---- code fetched or hidden, run unseen ----
    (r"(?i)\|\s*(?:sudo\s+|env\s+)?(?:\S*/)?(?:ba|da|z|k)?sh\b|\|\s*source\b|<\(\s*(?:curl|wget)\b|\beval\s+\$\(|base64\s+(?:-d|--decode)\b" + SEG + r"\|\s*(?:\S*/)?(?:ba|da|z)?sh\b", "run code that was fetched or hidden, unseen"),
    (r"(?i)\b(?:iex|Invoke-Expression)\b[^\n]*(?:\biwr\b|\birm\b|Invoke-WebRequest|Invoke-RestMethod|DownloadString|DownloadFile|FromBase64String)|\|\s*(?:Out-String\s*\|\s*)?(?:iex|Invoke-Expression)\b|"
     r"scriptblock\]::Create|\bcertutil\b" + SEG + r"-urlcache\b|\bbitsadmin\b" + SEG + r"/transfer\b", "run code that was fetched or hidden, unseen"),
    # ---- a program from the Downloads folder ----
    (r"(?i)Downloads\b" + SEG + r"(?:&&|;)\s*\.[\\/]\S+\.(?:exe|msi|bat|cmd|ps1|sh)\b|\b(?:java\s+-jar|bash|sh|rundll32|Add-AppxPackage|msiexec" + SEG + r")\s+\S*[\\/]Downloads[\\/]", "run a program that was downloaded"),
    # ---- deleting or wiping without the usual words ----
    (r"(?i)\bfind\b" + SEG + r"\s-delete\b|(?:^|[\s;&|(])unlink\s|::Delete\s*\(|\)\s*\.Delete\s*\(|\$_\.Delete\s*\(|\bClear-RecycleBin\b|\bClear-Content\b", "delete files"),
    (r"(?i)\btruncate\b" + SEG + r"(?:-s\s*0|--size[= ]0)\b|\bvssadmin\s+delete\b|(?:^|[\s;&|(])format(?:\.com)?\s+[a-z]:|\bfsutil\s+file\s+setzerodata\b|\bxcopy\b" + SEG + r"\bnul\b", "wipe files"),
    # ---- installing software ----
    (r"(?i)(?:^|[\s;&|(])pip[\d.]*(?:\.exe)?\s+(?:-\S+\s+)*install\b|\bpython\w*(?:\.exe)?\s+-m\s+pip\s+(?:-\S+\s+)*install\b|\b(?:npm|pnpm|bun)(?:\.cmd)?\b" + SEG + r"\s(?:-g|--global)\b|\byarn\s+global\s+add\b|"
     r"\b(?:cargo|gem|pipx|conda|mamba)\s+install\b|\bgo\s+install\b|\buv\s+tool\s+install\b|(?:^|[\s;&|(])uvx\s|\beasy_install\b|\bsetup\.py\s+install\b", "install or remove software"),
    # ---- the system and its protection ----
    (r"(?i)\b(?:Set|Add)-MpPreference\b|\bNew-LocalUser\b|\bnet\s+(?:user|localgroup)\b" + SEG + r"/add\b|\bAdd-LocalGroupMember\b|\bNew-NetFirewallRule\b", "switch off a protection"),
]
