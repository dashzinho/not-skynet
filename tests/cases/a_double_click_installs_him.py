"""20 Dec 2026: installing meant pasting a line into a terminal. A setup program does the same with a double click:
it runs the one installer there is with no terminal window, says each step in plain words, and ends with the
installer's own result. It is built with the compiler Windows has, and CI hangs it on every release."""
import os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()


def run(check):
    src = read("setup", "Setup.cs")
    check("it runs the tested one-line install, and holds no copy of the product", "/stable/get.ps1" in src and "irm " in src, "")
    check("nothing is asked in a terminal nobody sees", "StandardInput.Close()" in src and "CreateNoWindow = true" in src, "")
    ins = read("install.ps1")
    check("the installer takes the window's answer about what he thinks with", "NOTSKYNET_INSTALL_HARNESS" in ins and "NOTSKYNET_INSTALL_HARNESS" in src, "")
    check("and opens the sign-in window for a person who has no terminal", "$env:NOTSKYNET_SETUP -eq '1'" in ins and '"NOTSKYNET_SETUP"' in src, "")
    get = read("get.ps1")
    check("the one line leaves a failure where the setup program reads it", get.count("$global:LASTEXITCODE = 1") == 2, str(get.count("$global:LASTEXITCODE = 1")))
    wf = read(".github", "workflows", "test.yml")
    check("CI builds it for a release and hangs it there", "setup\\build.cmd" in wf and "NotSkynetSetup.exe" in wf and "gh release" in wf, "")
    check("the README offers it before the terminal line", "releases/latest/download/NotSkynetSetup.exe" in read("README.md") and read("README.md").find("NotSkynetSetup.exe") < read("README.md").find("| iex"), "")
    if os.name != "nt":
        return
    with tempfile.TemporaryDirectory() as tmp:
        b = subprocess.run(["cmd", "/c", os.path.join(ROOT, "setup", "build.cmd"), tmp], capture_output=True, text=True, timeout=120)
        exe = os.path.join(tmp, "NotSkynetSetup.exe")
        check("it builds with the compiler Windows has", b.returncode == 0 and os.path.exists(exe), (b.stdout + b.stderr)[-300:])
        if not os.path.exists(exe):
            return
        check("it is small: a starter, not a bundle", os.path.getsize(exe) < 300_000, str(os.path.getsize(exe)))
        for code in (0, 3):
            ps = os.path.join(tmp, f"standin{code}.ps1")
            mark = os.path.join(tmp, f"ran{code}.txt")
            open(ps, "w", encoding="utf-8").write(f"Write-Host '4. Installing what is missing'\nSet-Content -LiteralPath '{mark}' -Value \"$env:NOTSKYNET_SETUP $env:NOTSKYNET_INSTALL_HARNESS\"\nexit {code}\n")
            env = dict(os.environ, NOTSKYNET_SETUP_SCRIPT=ps, NOTSKYNET_INSTALL_HARNESS="codex", TEMP=tmp, TMP=tmp)
            r = subprocess.run([exe, "/quiet"], env=env, timeout=120)
            said = open(mark, encoding="utf-8-sig").read().strip() if os.path.exists(mark) else ""
            check(f"it ends as the installer did ({code}), having told it who is there and what was chosen", r.returncode == code and said == "1 codex", f"{r.returncode} {said!r}")
        log = os.path.join(tmp, "NotSkynetSetup.log")
        check("what the installer wrote is kept for when something goes wrong", os.path.exists(log) and "Installing what is missing" in open(log, encoding="utf-8-sig").read(), "")
