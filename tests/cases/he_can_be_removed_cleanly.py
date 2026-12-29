"""20 Dec 2026: uninstalling was a paragraph in the README. uninstall.ps1 does it, from Windows' list of apps or a
double click: the program, his shortcuts and what can be made again go; what he learnt about the person stays unless
they say otherwise; and only what is his is touched. 23 Dec 2026: the brain is outside his folder, and other AIs use it:
it stays whatever is asked. (Every update runs this on the person's own PC, so uninstall.ps1 is never run here without a
throwaway BRAIN_HOME and BRAIN_SETTINGS.)"""
import json, os, shutil, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "uninstall.ps1")


def put(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def setup(base):
    root, home, other = os.path.join(base, "prog"), os.path.join(base, "home"), os.path.join(base, "other")
    put(os.path.join(root, "app", "core", "engine", "settings", "product.json"), "{}")
    put(os.path.join(root, "app", "core", "engine", "run", "main.js"))
    shutil.copy(os.path.join(ROOT, "app", "core", "engine", "run", "home.ps1"), os.path.join(root, "app", "core", "engine", "run"))
    put(os.path.join(home, "brain", "profile.md"), "theirs")
    put(os.path.join(home, "config", "settings.json"), "{}")
    put(os.path.join(home, "state", "voice-engines", "chatterbox", "big.bin"))
    put(os.path.join(other, "keep.txt"), "not his")
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(root, "linked"), other], capture_output=True)
    return root, home, other


def uninstall(root, home, *args):
    base = os.path.dirname(home)
    put(os.path.join(base, "Brain", "me", "about.md"), "a page")
    put(os.path.join(base, "dot-brain", "held", "1", "paper.txt"), "held back")
    env = dict(os.environ, NOTSKYNET_HOME=home, BRAIN_HOME=os.path.join(base, "Brain"), BRAIN_SETTINGS=os.path.join(base, "dot-brain"))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SCRIPT, "-Root", root, *args],
                       capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=180)
    return r.returncode, r.stdout + r.stderr


def brain_stays(check, base, out, how):
    check(f"{how}: the brain's pages and the papers it holds back stay", os.path.isfile(os.path.join(base, "Brain", "me", "about.md")) and os.path.isfile(os.path.join(base, "dot-brain", "held", "1", "paper.txt")), out[-400:])
    base = os.path.realpath(base)      # (the folder may have been given by its short name, RUNNER~1)
    said = out.replace("\n", "").replace("\r", "")
    check(f"{how}: it says where they are, and that open terminals close", "kept your brain" in said and os.path.join(base, "Brain") in said and os.path.join(base, "dot-brain") in said and "Terminals that are open" in said, out[-600:])


def one_folder(check):
    # what is theirs in one folder with the brain, by both its names; the older one is there again beside it
    with tempfile.TemporaryDirectory() as base:
        base = os.path.realpath(base)
        root = setup(base)[0]
        new = os.path.join(base, "not-skynet-brain")
        for f in ("wiki/me/a.md", "learning/held/1/paper.txt", "state/logs/a.log"):
            put(os.path.join(new, *f.split("/")))
        put(os.path.join(new, "self", "settings", "instance.json"), "{}"), put(os.path.join(new, "self", "settings", "settings.json"), json.dumps({"brain": {"home": os.path.join(new, "wiki")}}))
        put(os.path.join(base, "Brain", "settings", "owner"))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_"))}
        env.update(USERPROFILE=base, NOTSKYNET_HOME=os.path.join(base, "Brain"))
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SCRIPT, "-Root", root, "-DeleteData"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=180)
        check("in one folder with the brain: self and state go, the wiki and learning stay, and so does the older folder", sorted(os.listdir(new)) == ["learning", "wiki"] and os.path.isfile(os.path.join(new, "learning", "held", "1", "paper.txt"))
              and os.path.isfile(os.path.join(base, "Brain", "settings", "owner")) and not os.path.exists(root) and f"kept your brain ({new}," in r.stdout.replace("\n", "").replace("\r", ""), str(os.listdir(new)) + r.stdout[-600:] + r.stderr[-300:])


def run(check):
    one_folder(check)
    with tempfile.TemporaryDirectory() as base:
        root, home, other = setup(base)
        code, out = uninstall(root, home, "-KeepData")
        check("the program's folder is removed", code == 0 and not os.path.exists(root), out[-300:])
        check("what he learnt about the person is kept, and they are told where it is", os.path.isfile(os.path.join(home, "brain", "profile.md")) and "kept what he learnt" in out, out[-300:])
        check("his natural voice goes either way: it is large and can be made again", not os.path.exists(os.path.join(home, "state", "voice-engines")), out[-300:])
        check("a folder that was only linked from his is not emptied", os.path.isfile(os.path.join(other, "keep.txt")), out[-300:])
        check("what stays on the PC is said", "git, Node.js, uv" in out, out[-300:])
        brain_stays(check, base, out, "keeping his memory")
    with tempfile.TemporaryDirectory() as base:
        root, home, other = setup(base)
        code, out = uninstall(root, home, "-DeleteData")
        check("asked to, his memory and settings go too", code == 0 and not os.path.exists(home) and not os.path.exists(root), out[-300:])
        brain_stays(check, base, out, "deleting his memory")
    with tempfile.TemporaryDirectory() as base:
        root, home, other = setup(base)
        inside = os.path.join(home, "pages", "mine")
        put(os.path.join(inside, "me", "about.md"), "a page")
        put(os.path.join(home, "config", "settings.json"), json.dumps({"brain": {"home": inside.replace("\\", "/")}}))
        code, out = uninstall(root, home, "-DeleteData")
        check("a brain that the settings put inside his folder stays, and the rest of the folder goes", os.path.isfile(os.path.join(inside, "me", "about.md")) and os.listdir(home) == ["pages"] and os.listdir(os.path.join(home, "pages")) == ["mine"] and not os.path.exists(root), out[-400:])
    with tempfile.TemporaryDirectory() as base:
        root, home, other = setup(base)
        code, out = uninstall(root, home)
        check("with nobody there to ask, nothing they did not ask for is deleted: the memory stays", code == 0 and os.path.isfile(os.path.join(home, "brain", "profile.md")), out[-300:])
        brain_stays(check, base, out, "nobody to ask")
    with tempfile.TemporaryDirectory() as base:
        root, home, other = setup(base)
        inside = os.path.join(home, "theirs")
        put(os.path.join(inside, "pages", "me", "about.md"), "a page"), put(os.path.join(inside, "settings", "held", "1", "paper.txt"), "held back")
        put(os.path.join(home, "config", "settings.json"), json.dumps({"brain": {"home": os.path.join(inside, "pages")}}))
        code, out = uninstall(root, home, "-DeleteData")
        check("...with the settings and the papers it holds back that lie beside its pages", os.path.isfile(os.path.join(inside, "pages", "me", "about.md")) and os.path.isfile(os.path.join(inside, "settings", "held", "1", "paper.txt")) and not os.path.exists(root), out[-400:])
        check("...and it says that no AI can ask it until this is installed again", "no AI can ask it" in out, out[:400])
    with tempfile.TemporaryDirectory() as base:
        put(os.path.join(base, "docs", "letter.txt"), "mine")
        code, out = uninstall(os.path.join(base, "docs"), os.path.join(base, "nohome"), "-DeleteData")
        check("a folder that is not his is never removed", code == 1 and os.path.isfile(os.path.join(base, "docs", "letter.txt")), out[-300:])
    src = open(SCRIPT, encoding="utf-8").read()
    check("a shortcut is removed only when it starts this folder's program", "-match $rx) { Remove-Item -LiteralPath $lnk" in src, "")
    check("folders go with rd, which never follows a link", "cmd /c rd /s /q" in src and "Remove-Item -LiteralPath $dir" not in src and "Remove-Item -Recurse" not in src.replace("Remove-Item -LiteralPath $key -Recurse", ""), "")
    ins = open(os.path.join(ROOT, "install.ps1"), encoding="utf-8").read()
    check("the installer lists him among Windows' apps, with this as the way out", "CurrentVersion\\Uninstall\\NotSkynet" in ins and "uninstall.ps1" in ins and "if (-not $env:NOTSKYNET_HOME)" in ins, "")
    check("and there is a file to double-click", os.path.isfile(os.path.join(ROOT, "uninstall.cmd")) and "uninstall.cmd" in open(os.path.join(ROOT, "README.md"), encoding="utf-8").read(), "")
