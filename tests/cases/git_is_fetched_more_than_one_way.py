"""20 Dec 2026: the first PC the one-line install met that had no git ended with "install it yourself". winget was
the only way tried, what it said was thrown away, and a git that was installed but not yet on that window's path
counted as missing."""
import os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    src = open(os.path.join(ROOT, "get.ps1"), encoding="utf-8").read()
    check("winget is asked from its own source, so a broken Store source does not stop it", "--source winget" in src and "--source winget" in open(os.path.join(ROOT, "install.ps1"), encoding="utf-8").read(), "")
    check("for this user when for everyone did not work", "'--scope', 'user'" in src and "foreach ($forUser in $false, $true)" in src, "")
    check("then git's own installer, from its project", "api.github.com/repos/git-for-windows/git/releases/latest" in src and "/VERYSILENT" in src, "")
    check("a failure says what was tried, not only where to go", "$tried | ForEach-Object" in src and "exit code $LASTEXITCODE" in src, "")
    check("and nothing winget says is thrown away unseen", "winget install --id Git.Git" in src and not re.search(r"winget install --id Git\.Git[^\n]*Out-Null", src), "")
    # a git that is installed where the installers put it, but not on the path, is found
    m = re.search(r"function FindGit \{.*?\n\}\n", src, re.S)
    check("the search for git is one function", bool(m), "")
    if not m:
        return
    with tempfile.TemporaryDirectory() as d:
        cmd = os.path.join(d, "Programs", "Git", "cmd"); os.makedirs(cmd)
        open(os.path.join(cmd, "git.exe"), "w").close()
        ps = "function Has($c) { return $false }\n" + m.group(0) + "$env:LOCALAPPDATA = '%s'; $env:ProgramFiles = 'Z:\\none'; if (FindGit) { 'found:' + ($env:Path -split ';')[0] } else { 'missing' }\n" % d
        f = os.path.join(d, "t.ps1"); open(f, "w", encoding="utf-8").write(ps)
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", f], capture_output=True, text=True, timeout=60)
        check("a git that is installed but not on the path is found and used", r.stdout.strip() == "found:" + cmd, r.stdout[-200:] + r.stderr[-200:])
