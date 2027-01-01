"""What code would do when a command runs an interpreter: the safety guard's eyes inside `python -c "..."`,
`python - <<EOF ... EOF`, `node -e`, `powershell -Command`, and the script files a command runs.

The guard reads shell commands and skips the text they carry (a heredoc or a quoted string is usually a message or a
file being written). But text handed to an interpreter is code that runs: `python -c "shutil.rmtree(...)"` deletes
just like `rm -rf`. Found on 22 Nov 2026 (a Python one-liner could delete a Documents folder or upload a file without
his yes). This module finds that code and says what is risky in it:

    import guard_code
    guard_code.risky(cmd, own=[...])   # -> "delete files outside Assistant's folders" / "send data out" / ... or None"""
import os
import re

INTERP = r"(?:[\w:/\\.-]*[\\/])?(?:python(?:3|w)?(?:\.exe)?|py(?:\.exe)?|node(?:\.exe)?|pwsh(?:\.exe)?|powershell(?:\.exe)?)"

DELETE = re.compile(r"shutil\.rmtree|os\.(?:remove|unlink|rmdir|removedirs)\s*\(|\.(?:unlink|rmdir)\s*\(|"
                    r"\.(?:rmSync|unlinkSync|rmdirSync)\s*\(|\bfs(?:\.promises)?\.(?:rm|unlink|rmdir)\s*\(|\bRemove-Item\b|\[System\.IO\.(?:File|Directory)\]::Delete")
RECURSIVE = re.compile(r"shutil\.rmtree|removedirs|recursive\s*:\s*true|-Recurse\b|rmdir\s*\([^)]*True|Directory\]::Delete\([^)]*\$true")
SEND = re.compile(r"requests\.(?:post|put|patch|delete)\s*\(|httpx\.(?:post|put|patch|delete)\s*\(|"
                  r"urlopen\([^)]*\bdata\s*=|Request\([^)]*(?:\bdata\s*=|method\s*=\s*['\"](?:POST|PUT|PATCH|DELETE))|"
                  r"method\s*:\s*['\"](?:POST|PUT|PATCH|DELETE)|\.request\(\s*['\"](?:POST|PUT|PATCH|DELETE)|\bsmtplib\b|"
                  r"Invoke-(?:WebRequest|RestMethod)[^\n]*-Method\s*['\"]?(?:Post|Put|Patch|Delete)|Send-MailMessage|"
                  r"\.(?:sendall|send)\s*\(\s*(?:open|data|payload)", re.I)
# what the code does is hidden from a reader: a name built at run time, code decoded and run, a script fetched and run
HIDDEN = re.compile(r"getattr\(\s*(?:os|shutil|pathlib|subprocess)\s*,|__import__\(\s*['\"](?:ctypes)['\"]|__import__\(\s*(?!['\"])|"
                    r"\b(?:exec|eval)\(\s*(?:base64|codecs|bytes|zlib|compile|__import__|requests|urllib|urlopen)|"
                    r"(?:iex|Invoke-Expression)\b[^\n]*(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod|DownloadString|DownloadFile|FromBase64String)|"
                    r"(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod|DownloadString)\b[^\n]*\|\s*(?:iex|Invoke-Expression)", re.I)
# shell commands written inside code only matter when the code runs a shell (a print or a comment that mentions
# "git push" is just text)
RUNS_SHELL = re.compile(r"\bsubprocess\b|os\.(?:system|popen|startfile)|child_process|execSync|spawnSync|\bspawn\(|\bexec\(|"
                        r"Start-Process|Invoke-Expression|\biex\b|ShellExecute", re.I)
SHELL_IN_CODE = re.compile(r"(?:^|['\"\s\[,])(?:Format-Volume|diskpart|bcdedit|"
                           r"netsh\s+(?:adv)?firewall|Set-ExecutionPolicy|Set-MpPreference|git\s+push|git\s+reset\s+--hard|winget|choco|pip[\d.]*['\",\s]+(?:un)?install|npm\s+publish)\b", re.I)
SHELL_DELETE = re.compile(r"(?:^|['\"\s\[,])(?:rm\s+-\w*r|rmdir\s+/s|rd\s+/s|del\s+/[sq]|Remove-Item)\b", re.I)


LOCAL_URL = re.compile(r"^(?:https?://)?(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?(?:/|$)", re.I)
URL = re.compile(r"https?://[^\s'\"<>)]+", re.I)
PATHLIT = re.compile(r"""['"]((?:[a-zA-Z]:[\\/]|/c/|~[\\/]|\$HOME[\\/]|\$env:\w+[\\/]|%\w+%[\\/]|/tmp/|\\\\)[^'"\n]*)['"]""")


def bodies(cmd, trusted=()):
    """The code an interpreter in this command would run: [(source, code)]. Script files inside a trusted folder (the
    product, which changes only through the change gate) are not read."""
    trusted = [t.replace("\\", "/").lower().rstrip("/") + "/" for t in trusted if t]
    out = []
    import guard_io
    lines, found = guard_io.heredocs(cmd)
    for first, last, tag, col in found:
        if re.search(INTERP + r"\b", lines[first][:col], re.I):
            out.append(("heredoc", "\n".join(lines[first + 1:last])))
    for m in re.finditer(INTERP + r"\s+(?:(?!-c\b|-e\b|--eval\b|-command\b)-\S+(?:\s+(?![-'\"@])\S+)?\s+)*(?:-c|-e|--eval|-Command|-command)\s+(\"(?:[^\"\\]|\\.)*\"|'[^']*'|@'.*?'@|@\".*?\"@)", cmd, re.S | re.I):
        q = m.group(1)
        out.append(("inline", q[2:-2] if q.startswith("@") else q[1:-1]))
    for m in re.finditer(INTERP + r"\s+(?:-[A-Za-z]\w*\s+)*(?:-File\s+)?[\"']?([^\s\"'|;&<>]+\.(?:py|pyw|js|mjs|cjs|ps1))", cmd, re.I):
        p = os.path.expandvars(os.path.expanduser(m.group(1)))
        p = re.sub(r"^/([a-z])/", lambda x: x.group(1) + ":/", p)
        if any(os.path.abspath(p).replace("\\", "/").lower().startswith(t) for t in trusted):
            continue
        try:
            if os.path.isfile(p) and os.path.getsize(p) < 300_000:
                out.append(("file " + os.path.basename(p), open(p, encoding="utf-8", errors="replace").read()))
        except OSError:
            pass
    return out


LOCKED = re.compile(r"CryptUnprotect|NOTSKYNET_CONNECT_TRIAL|(?:run_path|exec|compile|spec_from_file_location)\b[^\n]{0,200}\bconnect\.py|\bbrain\.locked\b|\bsources\.locked\b|\bfrom\s+[\w.]*(?:brain|sources)\s+import\s[^\n;]*\blocked\b|(?:not-skynet-brain|BRAIN_SETS|learning)[^\n]{0,80}[\\/\"', ]+locked\b", re.I)


def opens_locked(cmd, trusted=()):
    """Does it go to what is kept for the person: their keys by the name of that file, a browser that is at
    work with a sign-in of theirs, or the locked part from a script of his own?"""
    return bool(re.search(r"(?<![\w-])keys\.json\b|NOTSKYNET_CONNECT_TRIAL|\bBRAIN_SETTINGS\b[\"']?\]?\s*=|(?:127\.0\.0\.1|localhost|\[::1\]):[^\s\"']{1,12}/(?:json/(?:new|list|version|close|activate)|devtools/)|(?:run_path|exec|compile|spec_from_file_location)\b[^\n]{0,200}\bconnect\.py", cmd, re.I)) or any(LOCKED.search(code) for _, code in bodies(cmd, trusted))


def _norm_path(p, home, temps):
    q = p.replace("\\", "/").lower()
    q = re.sub(r"^/c/", "c:/", q)
    q = re.sub(r"^(\$home|~)/", home + "/", q)
    q = re.sub(r"^(\$env:temp|%temp%)/", (temps[0] if temps else "/tmp") + "/", q)
    return q


def risky(cmd, own, home=None, temps=None, trusted=()):
    """The first of reasons(), or None."""
    return next(reasons(cmd, own, home, temps, trusted), None)


def reasons(cmd, own, home=None, temps=None, trusted=()):
    """Each thing that is risky in the code this command runs, as a short phrase: code that sends and deletes is asked about as both.
    own: folders where deleting is routine (Assistant's own folder, the instance's state, temp)."""
    home = (home or os.path.expanduser("~")).replace("\\", "/").lower()
    temps = [t.replace("\\", "/").lower() for t in (temps if temps is not None else [os.environ.get("TEMP") or "", "/tmp"]) if t]
    own = [o.replace("\\", "/").lower().rstrip("/") for o in own if o] + [t.rstrip("/") for t in temps]
    for src, code in bodies(cmd, trusted):
        # __import__('os') with the name written out is the module by another spelling: read as that module, so that
        # what it does with it is judged like any other code (a read-only look into a notes file,
        # "if __import__('os').path.exists(...)", was stopped as "code that hides what it does", and a question he
        # never heard stood waiting on his screen)
        code = re.sub(r"__import__\(\s*['\"](os|shutil|subprocess|pathlib)['\"]\s*\)", r"\1", code)
        if HIDDEN.search(code):
            yield "run code that hides what it does, or was fetched from the internet"
        if SEND.search(code):
            urls = URL.findall(code)
            import guard_local                       # (its sends may all go to this PC, whatever web page it reads besides)
            if (not urls or not all(LOCAL_URL.match(u) for u in urls)) and SEND.search(guard_local.without_local_sends(code)):
                yield "send data out of this PC"
        if RUNS_SHELL.search(code) and SHELL_IN_CODE.search(code):
            yield "install something, wipe a disk, publish something or switch off a protection"
        if RUNS_SHELL.search(code) and SHELL_DELETE.search(code):
            yield "delete files through a shell command"
        if DELETE.search(code):
            paths = [_norm_path(p, home, temps) for p in PATHLIT.findall(code)]
            outside = [p for p in paths if not any(p.startswith(o + "/") for o in own)]
            if outside:
                yield "delete files outside Assistant's own folders"
            elif RECURSIVE.search(code) and not paths:
                yield "delete a whole folder"
