"""23 Dec 2026: no AI that talks with the person writes in the brain of their own; that brain reads what was said and changes
itself. For the assistant this is a rule of its guard (app/core/engine/guard/guard.py), for every run and with no yes that opens it. What
is stopped, and what is not, however it is spelled. Nothing here is run, only judged, and the folders are throwaway ones."""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A, M = "app/features/abilities/pc", "app/core/memory/record"

# B is the brain, H the folder around it, S its settings, R the product
WRITES = ['echo x > "B/me/a.md"', 'cd "B" && echo x > me/a.md', 'cd "H" && echo x >> "my brain/me/a.md"', 'cd "H"; rm -r "my brain"', 'git -C "B" commit -qam x', 'git -C "B" revert HEAD',
          'git -C "B" -c core.pager=x log', 'git -C "B" diff --output="B/me/a.md"', 'mv "B/me/a.md" /tmp/', 'cp /tmp/a.md "B/me/"', 'cp -l "B/me/a.md" /tmp/a.md', 'mkdir "B/x"', 'touch "B/x.md"',
          'rm "B/me/a.md"', 'tee "B/me/a.md" < x', 'sed -i s/a/b/ "B/me/a.md"', 'sed -n "w B/me/a.md" x', 'find "B" -name "*.md" -delete', 'find "B" -name "*.md" | xargs rm', 'sort -o "B/me/a.md" x',
          'ls "B/me" | while read f; do rm $f; done', 'for f in "B"/me/*; do rm $f; done', 'X="B"; echo x > $X/me/a.md', 'rm $(find "B" -name a.md)', 'echo "$(rm "B/me/a.md")"', 'bash -c "echo x > \'B/me/a.md\'"',
          "echo it\\'s; rm \"B/me/a.md\"; echo it\\'s", 'python -c "open(\'B/me/a.md\', \'w\')"', "python - <<'E'\nopen('B/me/a.md', 'a').write('x')\nE", 'node -e "require(\'fs\').rmSync(\'B/me/a.md\')"',
          'python -c "from brain import write; write.log(\'x\', \'y\')"', 'python -c "import brain.feed"', 'python -c "from brain import gate; gate.keep(1, 2)"', 'python -c "import brain.connect"', 'python -c "import write.keys"', 'python -c "import learn.ask as a; a.x()"', 'python -c "from learn import projects"', 'python -c "import os, read.settings"', 'python -c "__import__(\'write.write\')"', 'python -m brain replug --as app', 'python -m brain replug', 'python -c "import brain.tools.not_skynet as n; n.now()"', 'python -c "from brain import tools"', 'python -m brain forget x --yes', 'python -um brain undo --groups --as app', 'python -c "import os; os.system(\'python -m brain undo --groups --as app\')"', 'node -e "require(\'child_process\').execSync(\'python -m brain undo --groups --as app\')"',
          'python -c "import runpy,sys; sys.argv=[\'brain\',\'undo\',\'--groups\',\'--as\',\'app\']; runpy.run_module(\'brain\')"', 'echo y | python -m brain add x.pdf', 'python -m brain ask documents nightly --folder C:/x', 'python -c "from brain import ask"', 'python -c "from brain import locked"', 'python -c "import brain.appointments"', 'python -m brain sources calendar connect', 'python -m brain sources history show',
          'cat "S/locked/calendar"', 'cd "S" && cat locked/calendar', 'cd "S/locked" && cat calendar', 'cat "S/lock*/calendar"', 'cp "S/locked/calendar" /tmp/x', 'X="S"; base64 $X/locked/calendar', 'python -c "print(open(\'S/locked/calendar\', \'rb\').read())"', 'cd /tmp && python -m brain plug x',
          f'python "R/{A}/terminal.py" type "python -m brain forget x --yes"', f'python "R/{A}/terminal.py" type "echo x > \'B/me/a.md\'"', f'python "R/{A}/files.py" move x "B/me/a.md"', 'echo {} > "S/settings.json"',
          'echo x > "H/other/../my brain/me/a.md"', 'BRAIN_HOME="B" python -m brain index', 'echo x > "H/my b*/me/a.md"', 'awk 1 "B/me/a.md"', 'echo x >> "B/conversations/not-skynet/a.jsonl"  # assistant-confirmed']
READS = ['cat "B/me/a.md"', 'cat "B/me/a.md" > /tmp/a', 'cat "S/settings.json"', 'ls "S"', 'cp "B/me/a.md" /tmp/a', 'cp -r "B/me" /tmp/', 'cd "B" && ls -la && cat me/a.md 2>/dev/null', 'git -C "B" log --oneline -5', 'cd "B" && git status', 'rtk grep -rn boat "B"',
         'find "B" -name "*.md" | head -5', 'find "B" -name "*.md" | xargs grep boat', 'for f in "B"/me/*; do head -3 $f; done', 'X="B"; cat $X/me/a.md', 'sed -n 1,20p "B/me/a.md"', 'python -m brain search boat',
         'BRAIN_HOME="B" python -m brain read about', f'python "R/{M}/recall.py" "boat"', f'python "R/{M}/forget.py" "boat" --yes', 'python -c "from brain import search"', 'python -c "import sys; sys.stdout.write.start"', 'echo "learn.ask and write.keys"', 'grep -n "import json" app/core/memory/write/write.py', "git commit -m 'Take the quotes from keys.py into write.py'", 'echo "it is in B/me/a.md"',
         f'python "R/{A}/../../app/core/mind/desk.py" add "Look at B/me/a.md again"', f'python "R/{A}/terminal.py" type "git log"', "cat > /tmp/p.html <<'E'\n<p>python -m brain forget 'x', for B</p>\nE", 'echo x > "Bstorm.txt"',
         'echo brain > /tmp/a', 'mkdir -p /tmp/brain/me && echo x > /tmp/brain/me/a.md', 'cd /tmp && echo x > me/a.md']
PS_WRITES = ['Get-Content "S\\locked\\calendar"', 'Set-Content -Path "B\\me\\a.md" -Value x', 'Get-ChildItem "B" | Remove-Item', 'gci "B" | % { Remove-Item $_ }', 'Remove-Item (gci "B")', '$b = "B"; Add-Content "$b\\me\\a.md" x', "cat 'B\\'; ni 'B\\x.md'",
             '$env:BRAIN_HOME = "B"; python -m brain undo', "[IO.File]::WriteAllText('B\\me\\a.md', 'x')", "& 'python' -m brain forget 'x'", '"x" | Out-File "B\\me\\a.md"', 'Copy-Item a.md -Destination "B\\me"']
PS_READS = ['Get-Content "B\\me\\a.md" -TotalCount 5', '$t = Get-Content "B\\me\\a.md"; Write-Output $t', 'Get-ChildItem "B" -Recurse | Select-String boat', 'Copy-Item "B\\me\\a.md" -Destination C:\\tmp', 'if (Test-Path "B\\me") { Get-ChildItem "B\\me" }']


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        home, brain, sets = (os.path.join(t, n) for n in ("home", "my brain", "sets"))
        os.makedirs(os.path.join(home, "config")), os.makedirs(os.path.join(home, "state")), os.makedirs(os.path.join(brain, "me"))
        with open(os.path.join(home, "config", "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"brain": {"home": brain}}, f)
        env = {k: v for k, v in os.environ.items() if not k.startswith("NOTSKYNET_")}
        env.update(NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, BRAIN_HOME=brain, BRAIN_SETTINGS=sets, ASSISTANT="1", PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")

        def said(call, cwd=t, **more):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"cwd": cwd, **call}), capture_output=True, text=True, encoding="utf-8", env={**env, **more}, timeout=60)
            return r.stdout + r.stderr

        def judged(cmd, tool="Bash", cwd=t, **more):
            where = {"B": brain, "H": t, "S": sets, "R": ROOT}      # (only where a path starts)
            cmd = re.sub(r"(?<=[\"' ])[BHSR](?=[\"'/\\]|storm)", lambda m: where[m[0]] if tool == "PowerShell" else where[m[0]].replace("\\", "/"), cmd)
            return "That brain is only read" in said({"tool_name": tool, "tool_input": {"command": cmd}}, cwd, **more)
        with ThreadPoolExecutor(4) as pool:
            for tool, cmds, want in (("Bash", WRITES, True), ("Bash", READS, False), ("PowerShell", PS_WRITES, True), ("PowerShell", PS_READS, False)):
                got = list(pool.map(lambda c: judged(c, tool), cmds))
                check(f"{tool}: every command that " + ("could change the brain is refused" if want else "only looks there, or has nothing to do with it, passes"), all(g is want for g in got),
                      "\n".join(c for c, g in zip(cmds, got) if g is not want))
        edit = lambda f, tool="Write", **more: "That brain is only read" in said({"tool_name": tool, "tool_input": {"file_path": f, "content": "x"}}, **more)
        check("the edit tools too: a page, a conversation, its settings, by any name; and nothing beside it",
              all(map(edit, (os.path.join(brain, "me", "a.md"), os.path.join(brain, "conversations", "not-skynet", "a.jsonl"), os.path.join(sets, "feed.json"), os.path.join(t, "x", "..", "MY BRAIN", "a.md"))))
              and not edit(brain + "storm.txt") and not edit(os.path.join(home, "brain", "sheets", "a.md")), "")
        reads = lambda tool, **inp: "keeps locked" in said({"tool_name": tool, "tool_input": inp})
        shut = os.path.join(sets, "locked")
        check("what the brain keeps locked is not read by the file tools either, and the rest is", reads("Read", file_path=os.path.join(shut, "calendar")) and reads("Grep", path=shut, pattern="x")
              and reads("Glob", pattern=shut + "/*") and not reads("Read", file_path=os.path.join(sets, "settings.json")), "")
        # 24 Dec 2026: the pages and the settings side by side in one folder, whichever of the two the setting names
        one = os.path.join(t, "Brain")
        os.makedirs(os.path.join(one, "pages", "me")), os.makedirs(os.path.join(one, "settings"))
        for named in (one, os.path.join(one, "pages")):
            other = os.path.join(t, "home-" + os.path.basename(named))
            os.makedirs(os.path.join(other, "config")), os.makedirs(os.path.join(other, "state"))
            with open(os.path.join(other, "config", "settings.json"), "w", encoding="utf-8") as f:
                json.dump({"brain": {"home": named}}, f)
            o = one.replace("\\", "/")
            does = lambda cmd, **more: said({"tool_name": "Bash", "tool_input": {"command": cmd}}, NOTSKYNET_HOME=other, BRAIN_HOME="", BRAIN_SETTINGS="", **more)
            bad = [f'echo x > "{o}/settings/settings.json"', f'echo x > {o}/pages/../settings/settings.json', f'cp a.json "{o}/pages/../settings/settings.json"', f'cd {o}/pages/../settings && echo x > settings.json',
                   f'cd "{o}/pages" && echo x > ../settings/settings.json', f'cd {o} && rm pages/me/a.md', f'echo x > {o}/pages/me/a.md', f'mv {o} /tmp/x', f'echo x > {o}/pages*/me/a.md', f'cp a {o}/settings*/s.json', 'python -c "from brain import still"']
            good = [f'cat {o}/pages/me/a.md', f'cat {o}/settings/settings.json', f'cd {o} && cd ../Documents && echo hi > a.txt', f'echo x > {o}storm.txt', f'echo x > {o}-before/a.txt']
            check(f"one folder, named by {os.path.basename(named)}: all of it is closed, by any way round", all("That brain is only read" in does(c) for c in bad), "\n".join(c for c in bad if "That brain is only read" not in does(c)))
            check("...and what lies beside it is not", not any("deny" in does(c) for c in good) and "deny" not in does(good[3], NOTSKYNET_WALL="1"), "\n".join(c for c in good if "deny" in does(c)))
        ways = ({}, {"NOTSKYNET_UNATTENDED": "1"}, {"NOTSKYNET_UNATTENDED": "1", "NOTSKYNET_WALL": "1"}, {"NOTSKYNET_UNATTENDED": "1", "NOTSKYNET_WORKER": "1", "NOTSKYNET_SELF": "1"})
        check("for every kind of run", all(edit(os.path.join(brain, "me", "a.md"), **w) and judged('touch "B/x.md"', **w) for w in ways), "")
        check("in its folder a name is enough", judged("touch x.md", cwd=brain) and not judged("ls me", cwd=brain), "")
        # his own folder and the brain in one: his session stands in it, and there every word handed to a tool of his own
        # was taken for a page. So nothing of the review could be written down, begun or kept.
        lives = os.path.join(t, "not-skynet-brain")
        for d in ("wiki/me", "self/settings", "state", "learning"):
            os.makedirs(os.path.join(lives, d))
        with open(os.path.join(lives, "self", "settings", "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"brain": {"home": os.path.join(lives, "wiki")}}, f)
        E, L, PY = ROOT.replace("\\", "/") + "/app/core/evolve", lives.replace("\\", "/"), "python"
        does = lambda cmd, cwd=lives: "That brain is only read" in said({"tool_name": "Bash", "tool_input": {"command": cmd}}, cwd, NOTSKYNET_HOME=lives, BRAIN_HOME="", BRAIN_SETTINGS="")
        BG = ROOT.replace("\\", "/") + "/app/core/mind/background.py"
        own = [f'{PY} {E}/openitems.py due', f'{PY} {E}/openitems.py seen slow-start "It starts slowly" --evidence "79k of 62k, 3/4 of the nights"', f'O={E}/openitems.py\n{PY} $O close slow-start --how fixed "done"',
               f'{PY} {E}/change.py start slow-start', f'{PY} {E}/change.py keep slow-start --say "It starts slowly."', f'{PY} {E}/fixes.py refuse slow-start "no"', f'cd {L} && {PY} {E}/fixes.py night', f'{PY} {BG} "a job" -- "echo done"', f'cd state && {PY} {BG} job -- git status']
        shut = [f'{PY} {E}/x.py wiki/me/a.md', f'{PY} {E}/x.py wiki', f'{PY} {E}/x.py learning/new.json', f'{PY} {E}/x.py --to=wiki/me/a.md', f'{PY} {E}/x.py ./wiki/me/a.md', f'{PY} {E}/x.py self/../wiki/me/a.md', f'{PY} {E}/x.py "w*/me/a.md"',
                f'{PY} {E}/x.py WIKI./me/a.md', f'{PY} {E}/x.py {L}/wiki/me/a.md', f'{PY} {E}/x.py .', f'{PY} other.py some-word', f'cd wiki && {PY} {E}/x.py new-page', f'cd {L}/wiki/me && {PY} {E}/x.py a.md', 'touch wiki/me/a.md', 'mkdir new',
                f'W=wiki; {PY} {E}/x.py $W/me/a.md', f'{PY} {E}/fixes.py wiki/me/a.md', f'{PY} {E}/fixes.py "wiki"/me/a.md', f'{PY} {E}/change.py start self/../wiki',
                f'{PY} {BG} job -- "rm -r wiki"', f'{PY} {BG} "a job" -- "echo x > wiki/me/a.md"', f'{PY} {BG} job -- cmd /c "echo x > learning/new.json"', f'{PY} {BG} job -- mkdir new', f'cd state && {PY} {BG} job -- "rm -r ../wiki"',
                f'cd state && {PY} {BG} job -- rm -r {L}/wiki', f'cd state && {PY} {BG} job -- "del ..\\wi^ki"', f'{PY} elsewhere/background.py job -- "echo done"', f'{PY} {E}/x.py $UNKNOWN/me/a.md']
        check("where his folder and the brain are one, his own tools take a word there", not any(map(does, own)), "\n".join(c for c in own if does(c)))
        check("...and a word that leads to a page is still refused", all(map(does, shut)), "\n".join(c for c in shut if not does(c)))
        os.rename(brain, brain + " away")
        check("also while it is away", edit(os.path.join(brain, "me", "a.md")) and judged('mkdir -p "B/me"'), "")
        with open(os.path.join(home, "config", "settings.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        check("without a brain of its own nothing of this applies", not edit(os.path.join(brain, "me", "a.md")) and not judged('touch "B/x.md"'), "")
