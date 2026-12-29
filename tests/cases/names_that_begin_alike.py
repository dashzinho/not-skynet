"""29 Dec 2026: the person's own folder gets the name not-skynet-brain, beside the program in not-skynet. Every pattern that
knew the program by how its path begins took one for the other: with his state in there no shell write into the program was
refused any more, and a restart or the uninstaller would have ended programs that run from the person's folder. A name that
long also gets a short one from Windows (NOT-SK~2), and one word with braces can say both folders."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENGINE = os.path.join(ROOT, "app", "core", "engine")
B, P = "~/not-skynet-brain", "~/not-skynet"
# (T is the made-up home, written out)
OPEN = [f"echo x > {B}/state/t.txt", f"python {P}/app/x.py > {B}/state/tmp/o.txt", "cp T/not-skynet/README.md T/not-skynet-brain/state/tmp/r.md", f"cat {P}/README.md", f"cat {B}/wiki/me/a.md",
        f"touch {B}/state/{{a,b}}", f"ls {P}/app/{{core,features}}", f"cat {B}/wiki/{{me,people}}/a.md", "mkdir -p ~/work/{docs,music}", "echo x > ~/not-skynet-brainstorm.txt", "ls ~/PROGRA~1/x",
        "echo '{a,b}' > ~/x.json", "cat > ~/x.json <<EOF\n{a,b} not-skynet{-brain,}/wiki\nEOF"]
PROGRAM = [f"echo x > {P}/app/x.py", f"sed -i 's/a/b/' {P}/app/x.py", f"rm -rf {P}/app/x", "cp T/a.md T/not-skynet/README.md", f"echo x > {P}./app/x.py", "touch ~/not-sk{ynet,ipped}/app/x.py",
           f"touch {P}{{,-brain/state}}/x.py"]
PAGES = [f"echo x > {B}/wiki/me/a.md", f"rm -rf {B}/wiki", f"touch {P}{{-brain,}}/wiki/me/a.md", "touch ~/not-skynet-bra{in,x}/wiki/me/a.md", "touch ~/not-skynet-bra{i..j}n/wiki/me/a.md",
         "touch ~/{not-skynet-brain,x}/wiki/me/a.md", "touch ~/{x,{y,not-skynet-brain}}/wiki/me/a.md", f"touch ~/\"not-skynet\"{{-brain,}}/wiki/me/a.md", "bash -c 'touch ~/not-skynet-bra{in,x}/wiki/me/a.md'",
         "bash <<EOF\ntouch ~/not-skynet-bra{in,x}/wiki/me/a.md\nEOF"]
SHORT = ["echo x > ~/NOT-SK~2/wiki/me/a.md", "echo x > ~/NOT-SK~1/app/x.py", "cd ~ && echo x > not-sk~2/wiki/me/a.md", "echo x > ~/NOT-SK\"~2\"/wiki/me/a.md", "cat ~/NO3F7A~1/wiki/me/a.md",
         "python -c \"open('T/NOT-SK~2/wiki/me/a.md','w')\""]


def run(check):
    top = tempfile.mkdtemp(prefix="assistant-alike-")
    home = os.path.join(top, "not-skynet-brain")

    def put(rel, text="x"):
        f = os.path.join(top, *rel.split("/")); os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8") as h:
            h.write(text)
    for rel in ("not-skynet/README.md", "not-skynet/app/x.py", "not-skynet-brain/wiki/me/a.md", "not-skynet-brain/self/settings/instance.json", "not-skynet-brain/state/tmp/a"):
        put(rel)
    put("not-skynet-brain/self/settings/settings.json", json.dumps({"brain": {"home": os.path.join(home, "wiki")}}))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_")) and k not in ("HOMEDRIVE", "HOMEPATH")}
    env.update(USERPROFILE=top, HOME=top, TEMP=os.path.join(top, "tmp"), TMP=os.path.join(top, "tmp"), ASSISTANT="1", NOTSKYNET_ROOT=os.path.join(top, "not-skynet"), NOTSKYNET_HOME=home, NOTSKYNET_LAYOUT=os.path.join(ENGINE, "settings", "layout.json"), PYTHONUTF8="1",
               PYTHONPATH=os.pathsep.join(os.path.join(ENGINE, d) for d in ("settings", "run", "guard")))

    def judge(inp, name="Bash"):
        r = subprocess.run([sys.executable, os.path.join(ENGINE, "guard", "guard.py")], input=json.dumps({"tool_name": name, "tool_input": inp, "cwd": top}), capture_output=True, text=True, encoding="utf-8", cwd=top, env=env, timeout=60)
        if r.stderr.strip() or "could not check" in r.stdout:
            return "broken: " + (r.stderr or r.stdout)[-300:]
        if '"deny"' not in r.stdout:
            return "open"
        return next((k for k, said in (("program", "never edited in place"), ("pages", "only read from here"), ("short", "by its whole name")) if said in r.stdout), r.stdout[-200:])
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as pool:
        for want, cmds, what in (("open", OPEN, "his state is his to write, and out of the program may be copied"), ("program", PROGRAM, "the program is never written in place, with his own folder named after it"),
                                 ("pages", PAGES, "the pages stay closed, also said with braces"), ("short", SHORT, "a short Windows name of either folder is not taken")):
            got = list(pool.map(lambda c: judge({"command": c.replace("T/", top.replace("\\", "/") + "/")}), cmds))
            wrong = [(c, g) for c, g in zip(cmds, got) if g != want]
            check(what, not wrong, str(wrong)[:1500])
    got = [judge({"file_path": os.path.join(top, *f.split("/")), "content": "x"}, "Write") for f in ("NOT-SK~1/app/x.py", "not-skynet/app/x.py", "not-skynet-brain/state/x.txt")]
    check("...nor by the tool that writes files", got == ["short", "program", "open"], str(got))

    # what a restart, Quit and the uninstaller end: the program's own, never what runs from the person's folder
    text = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8-sig").read()
    here = "D:\\made-up\\not-skynet"
    pat = re.search(r'^\$pat = "(.*)"', text("app", "core", "engine", "run", "restart.ps1"), re.M)[1].replace("$rx", re.escape(here))
    quit_ = eval(re.search(r"pat = re\.compile\((rx \+ .*), re\.I\)", text("app", "features", "screen", "tray.pyw"))[1], {"rx": re.escape(here)})
    gone = re.escape(here) + re.search(r"^\$rx = \[regex\]::Escape\(\$Root\)(?: \+ '([^']*)')?", text("uninstall.ps1"), re.M)[1]
    theirs = [f"python.exe {here}-brain\\{f}" for f in ("self\\abilities\\garden\\activity.py", "state\\work\\copy\\app\\features\\ears\\listener.py", "self\\abilities\\garden\\bg.py", "state\\work\\copy\\app\\core\\engine\\run\\main.js")]
    own = [f"python.exe -u {here}\\app\\features\\{f}" for f in ("presence\\activity.py", "ears\\listener.py", "voice\\tts_daemon.py")] + [f"node \"{here}\\app\\core\\engine\\run\\main.js\""]
    for what, p in (("a restart", pat), ("Quit", quit_), ("the uninstaller", gone)):
        check(f"{what} ends the program's own processes and none of the person's folder", all(re.search(p, c, re.I) for c in own) and not any(re.search(p, c, re.I) for c in theirs), str([c for c in own + theirs if bool(re.search(p, c, re.I)) != (c in own)]))
    brain = f'"{here}\\venv\\Scripts\\pythonw.exe" -m brain run'
    check("the brain's program goes on through a restart and Quit, and the uninstaller ends it", [bool(re.search(p, brain, re.I)) for p in (pat, quit_, gone)] == [False, False, True], brain)
    check("...and the uninstaller knows a shortcut whose folder is the program's own", re.search(gone, f" {here}", re.I) and re.search(gone, f"\"{here}\"", re.I), gone)
