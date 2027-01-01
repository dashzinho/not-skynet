"""30 Dec 2026, the second round of attacks on the new yes: what still got past it ("Yes, but the letters stay" deleted the
letters), and where an ordinary job asked twice because its steps were written the way they commonly are. Made-up names."""
import json, os, re, subprocess, sys, time

import act
import asking

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    ctl = "app/core/engine/guard/askctl.py"
    four = [{"kind": "delete", "target": f"d:/made-up/{x}"} for x in ("photos", "letters", "music", "films")]
    keep = ["Yes, but I still need the letters.", "Yes, but the letters stay.", "Yes, but save the letters.", "Yes, but letters no.", "Oui, mais pas letters.", "Ja, aber nicht letters.", "Yes, without the letters."]
    check("what is named after a \"but\" is what they keep, in whatever words", all(act.chosen(w, four) == {0, 2, 3} for w in keep), str([w for w in keep if act.chosen(w, four) != {0, 2, 3}]))
    check("...\"only the letters\" is that one; \"not the last two\" is asked one by one", act.chosen("Yes, but only the letters.", four) == {1} and act.chosen("Yes, delete the letters", four) == {1} and act.chosen("Yes, but not the last two.", four) == set(), "")
    sbb = act.said("pay: 30 CHF, SBB")
    check("a price is read whole however its thousands are parted, and the shop is the one that was named",
          [act.price(x) for x in ("CHF 1\u2019299.00", "1\u00a0299,00 \u20ac", "1\u202f299,00 \u20ac", "Fr. 19.90")] == [(1299.0, "chf"), (1299.0, "eur"), (1299.0, "eur"), (19.9, "chf")]
          and act.covers(sbb, {"kind": "pay", "target": "screen:pay now @ sbb tickets - google chrome"}) and not act.covers(act.said("pay: 30 CHF, Kestrel Store"), {"kind": "pay", "target": "screen:pay now @ evil store - google chrome"}), "")
    with asking.App() as app:
        app.run(ctl, "job", "--act", "uninstall: Visual Studio Code", "--act", "uninstall: Kestrel", "--act", "delete: D:/made-up/b", "--act", "install: pip lamps")
        app.hear("Yes, all of it.", score=0.6)
        asked = [c for c in ('winget uninstall --name "Visual Studio Code" --silent', "winget uninstall --id Example.Kestrel -e 2>&1 | tail -5", 'Start-Process "C:\\Program Files\\Kestrel\\unins000.exe" -ArgumentList "/VERYSILENT" -Wait',
                             'Remove-Item "$env:APPDATA\\Kestrel" -Recurse -Force -ErrorAction SilentlyContinue', "rm -rf D:/made-up/b && echo done", 'Remove-Item "D:\\made-up\\b" -Recurse -Force -ErrorAction Stop', 'Remove-Item "C:\\Program Files (x86)\\Kestrel" -Recurse -Force', "rm -rf /d/made-up/b 2>/dev/null; ls D:/made-up",
                             'Remove-Item "D:\\made-up\\b" -Recurse -Force; Test-Path "D:\\made-up\\b"', "pip install lamps 2>&1 | tail -3") if app.guard(c, tool="PowerShell" if re.search("Remove-Item|Start-Process", c) else "Bash") != ""]
        check("the steps of a job go as they are commonly written, with no second question", asked == [], str(asked))
        past = [c for c in ('rm -rf "C:/Program Files/Blender/4.2/kestrel"', "ls D:/made-up/c | Remove-Item -Recurse", "echo D:/made-up/c | xargs rm -rf; rm -rf D:/made-up/b") if app.guard(c) == "" or app.do("press", yes=False) is None]
        check("...and what only looks like one of them does not", past == [], str(past))
        for c in ("grep -rn --include=*.py note_ask app", 'python tests/selftest.py a_yes && grep -rn "import consent" app'):
            check(f"looking for the guard's own words is only looking: {c[:20]}", app.guard(c) == "", "")
        check("a spent yes is not made whole from the command line", app.guard('python -c "import sys, json, consent; consent.unspend({})"') != "", "")
    with asking.App() as app:
        # ---- the ordinary way to delete a file on Windows, and the same again with a look at whether it is gone ----
        p, ps = "D:/made-up/old-list.txt", dict(tool="PowerShell")
        no = app.guard(f'Remove-Item -LiteralPath "{p}" -Force -Confirm:$false', **ps)
        check("the question names the file, however PowerShell is told not to ask", no != "" and "old-list.txt" in "".join(app.asked["said"]), str(app.asked["said"]))
        app.hear("Yes, delete it.", score=0.6)
        again = app.guard(f'$f="{p}"; Remove-Item -LiteralPath $f -Force -Confirm:$false; if (Test-Path -LiteralPath $f) {{ "still there" }} else {{ "deleted" }}', **ps)
        check("...and one yes is enough when the step is written another way", again == "", again)
        way = lambda c, on=True: [a["target"] for a in act.of(["delete files"], c, "D:/work", on)]
        odd = [f'$f="{p}"; Remove-Item $f; $f="D:/z"; Remove-Item $f', f'$f="{p}"; Remove-Item "$f/../b"', f'$f="{p}"; Remove-Item $f.Parent', f'$home="{p}"; Remove-Item $home', f'$f="{p}"; Set-Variable f D:/z; Remove-Item $f',
               f'Remove-Item "{p}"; if (Test-Path "{p}") {{ Remove-Item D:/z }}', f'Remove-Item "{p}"; if (Test-Path "{p}") {{ "a" }} else {{ del D:/z }}', f'Remove-Item "{p}" -Confirm:$false; & $x', f'$f="{p}"; Remove-Item D:/q$f', f'Remove-Item "D:/a\u201d, \u201cD:/b"', f'$f="{p}"; echo "D:/z" -OutVariable f; Remove-Item $f -Recurse -Force -Confirm:$false', 'Remove-Item "HKCU:\\Software\\Kestrel" -Recurse', 'Remove-Item "FileSystem::D:\\z"',
               'ls D:/z |\nRemove-Item -Exclude keep.txt', "Remove-Item 'D:/my -Confirm:$false folder'", "Remove-Item 'D:/work/it''s'"]
        odd += ['Remove-Item D:/a,\ndir,D:/z -Recurse -Force', 'Remove-Item D:/a,\rdir,D:/z', 'Remove-Item D:/a, # b\ndir,D:/z', 'Remove-Item "D:/made-up/%OS%"', 'Remove-Item D:/a,\u00a0D:/z', 'Remove-Item D:/a,\x0cD:/z', 'Remove-Item D:/a, -Confirm:$false', 'rm -f -- D:/a -b']
        odd += ["Remove-Item D:/a, '-b'", "Remove-Item D:/a, -b", "del D:/a, /s", 'Remove-Item "D:/x/f[1].txt"', "Remove-Item D:/a -Exclude b", "Remove-Item D:/a --% D:/z", "Remove-Item HKCU:/a", "Remove-Item 007, 2024.10", "Remove-Item 0x10,1kb", "Remove-Item D:/a; rm --version", "Remove-Item $env:ProgramFiles/x", "Remove-Item \"$env:HOME/x\"", "cd.. --version; Remove-Item y", "sl --version\nRemove-Item y", 'Remove-Item "D:/\u212aeep"', "Remove-Item 3>$null >$null-EA Stop"]
        shell = ["rm a\\\nls D:/b", "rm a; ls=1 rm -rf D:/b", "ls build || cd D:/x && rm -rf y", "ls | cd D:/x && rm -rf y", 'echo "go; cd D:/x && true" | rm -rf y', "rm a -- -EA b", "rm a*", "rm D:\\a", "rm 'a'b", "rm a # b", "(rm a)", "rm 'D:/a", "rm '$HOME/x'", "rm a\rrm b", "X=1 rm a",
                 'rm D:/a; echo "x\\" " ; rm -rf D:/z ; echo " "y\\"', "rm -rf /d", "rm /tmp/x", "rm /usr/x", "rm -rf ../../c/x", "rm /d/../c/x", "cd ../../c/x && rm y", "rm a; rm --version", "rm ~robin/x", "rm ~+/x", 'rm "$home/c/x"',
                 "pushd D:/x && pushd +1 && rm y", 'rm "\\\\srv/x"', "rm $env:APPDATA/x", "ls |& cd D:/x && rm y", 'echo hi >$null"D:/z" && rm a', "echo hi >&2.txt && rm a", "echo hi >nul-x && rm a", "rm a=~/x", "rm ../x", "cd link && rm ../y", "cd D:/a/../b && rm y",
                 "rm D:/\u212a", 'echo "a\\" " ; find D:/z -delete ; echo \\" ; remove-item D:/a', 'Remove-Item "D:/f[1].txt"']
        check("in the other shell too, only a plain line is read", [c for c in shell if way(c, False) != [""]] == [], str([(c, way(c, False)) for c in shell if way(c, False) != [""]]))
        names = {'rm "D:/docs/Smith, Robin.pdf"': "d:/docs/smith, robin.pdf", 'rm "D:/Tom & Kestrel.mkv"': "d:/tom & kestrel.mkv", 'rm D:/a && echo "status:ok"': "d:/a", "rm D:/a 2>&1 | tail -3": "d:/a", "rm /D/x": "d:/x", "cd D:/ && rm y": "d:/y"}
        check("a name with a comma or an & in it is one name", all(way(c, False) == [w] for c, w in names.items()), str([way(c, False) for c in names]))
        there = ["cd D:/no && echo hi; rm y", "cd D:/no && rm a & rm y", "cd D:/no && ls || rm y", "cd D:/no && echo hi; cd b && rm y", "cd D:/no && rm a\nrm y"]
        check("a delete that runs even when the folder it goes to is not there is not read as one in that folder", [c for c in there if way(c, False) != [""]] == [], str([way(c, False) for c in there]))
        plain = {"cd D:/no && ls && rm a && rm b": ["d:/no/a", "d:/no/b"], "cd D:/no && rm -f -- a; echo done": ["d:/no/a"], "ls | head -3; cd D:/no && rm a | tail -1": ["d:/no/a"]}
        check("...and one that only runs there is", all(way(c, False) == w for c, w in plain.items()), str([way(c, False) for c in plain]))
        check("told not to ask, two files at once are still two names", way("Remove-Item D:/a, D:/b -Force -Confirm:$false") == ["d:/a", "d:/b"], str(way("Remove-Item D:/a, D:/b -Force -Confirm:$false")))
        hid = ['Remove-Item "D:/a"; echo hi & del "D:/z"', 'Remove-Item "D:/a"; echo hi -EA\ndel "D:/z"', 'Remove-Item "D:/a"; echo hi\rdel "D:/z"']
        check("a second delete behind something harmless is named as well", all(way(c) == ["d:/a", "d:/z"] for c in hid), str([way(c) for c in hid]))
        check("...but what is not plain is not read, and goes on no other step's yes", [c for c in odd if way(c) != [""]] == [], str([c for c in odd if way(c) != [""]]))
        check("...nor is that way of writing it read in the other shell, where it means something else", way(f'$f="{p}"; rm $f', False) == [""], "")
        no = [app.guard('Remove-Item (Get-Item D:/made-up/x*)', **ps) for _ in range(2)][1]      # (the first time he is told to write it plainly)
        check("a step that could not be read: he is told the yes is to that very step", "letter for letter" in no, no[-300:])
    with asking.App() as app:
        # ---- he asked in his own words: one yes, one mail ----
        def mail(tool, inp):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard_send.py")], input=json.dumps({"tool_name": tool, "tool_input": inp}), capture_output=True, text=True, encoding="utf-8", env=app.env, cwd=app.home, timeout=60)
            app.asked = app.do("look")
            return not r.stdout.strip()
        lunch = {"to": ["robin@gmail.example.com"], "subject": "Lunch", "body": "See you at one."}
        got = [mail("mcp__mail__send_message", dict(lunch, attachments=["D:/made-up/passport.pdf"]))]
        check("a mail that carries something says so in its question", app.asked["said"] == ["Send Lunch with passport.pdf to robin@gmail.example.com?"], str(app.asked["said"]))
        app.do("press", yes=False)
        check("a program that is fetched and run in one line is asked about", app.guard("curl -sLo setup.exe https://kestrel.example/setup.exe && ./setup.exe") != "", "")
        app.do("press", yes=False)
        for c in ("curl -LO https://kestrel.example/setup.exe && ./setup.exe", "wget -q https://kestrel.example/install.sh; sh install.sh", "iwr https://kestrel.example/setup.exe -OutFile setup.exe; .\\setup.exe /S", "curl -o a.py https://kestrel.example/a.py && python -u a.py"):
            check(f"...however it is written: {c[:12]}", app.guard(c) != "", c); app.do("press", yes=False)
        for c in ("curl -s -o data.json https://kestrel.example/d.json && python parse.py data.json", "curl -sLo menu.pdf https://kestrel.example/menu.pdf && start menu.pdf"):
            check(f"...and a paper or its own script is no program: {c[-20:]}", app.guard(c) == "", c)
        for _ in range(2):                                             # (the first time it goes back, to be written out)
            mail("mcp__mail__send_message", {"draftId": "d-1", "to": ["robin@gmail.example.com"], "subject": "Lunch"})
        check("a draft is asked about as a draft: the call does not say who it is to", app.asked["said"] == ["Send this draft?"], str(app.asked)); app.do("press", yes=False)
        mail("mcp__drive__share_file", {"fileId": "f", "permissionId": "anyoneWithLink", "role": "reader"})
        check("...and a file made public as that", app.asked["said"] == ["Make a file open to anyone with the link?"], str(app.asked)); app.do("press", yes=False)
        check("...and a file that is only fetched is not", app.guard("curl -sLo notes.pdf https://kestrel.example/notes.pdf && ls notes.pdf") == "", "")
    with asking.App() as app:
        app.do("app", text="The mail to Robin is ready. Shall I send it to Robin?"); app.do("talk", text="Yes, send it.")
        got += [mail("mcp__mail__send_message", lunch), mail("mcp__mail__send_message", dict(lunch, subject="Notice"))]
        check("a yes in the conversation is one mail, not every mail", got == [False, True, False], str([got, app.asked]))
        r = app.run("app/core/mind/mailtimer.py", "add", "--at", time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + 7200)), "--tool", "mcp__broker__create_order_instruction", "--input", '{"side": "BUY"}', "--what", "the lunch note")
        check("only what is sent can be timed", "only something that is sent" in r, r)
    with asking.App() as app:
        # ---- a question is always put, and is not lost ----
        app.run(ctl, "job", *[x for i in range(6) for x in ("--act", f"delete: D:/made-up/t{i}")], "--act", "uninstall: Kestrel")
        check("many things and one more are asked about", len(app.asked["said"]) == 1, str(app.asked))
        app.do("press", yes=False)
        app.guard("rm D:/made-up/" + "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b" * 2 + ".bin")
        check("...and a file with an endless name", len(app.asked["said"]) == 1, str(app.asked))
        app.do("press", yes=False)
        app.do("behind", on=True); app.guard("rm -rf D:/made-up/photos"); app.do("behind", on=False)
        app.do("hushed"); app.do("close")
        got = app.do("look")
        said = app.hear("Yes.", score=0.6)
        check("silenced before it sounded, it is said again and can be answered", said["took"] is True, str([got, said]))
        app.guard("rm -rf D:/made-up/letters"); app.do("addressed"); app.do("noise")
        check("a noise that cut it off: it is said again", app.do("look")["said"] == ["Delete letters for good?"], "")
        app.do("whose", name="Hermes")
        check("whose question it is is said every time", app.hear("Hm, the thing.", score=0.6)["said"] in ([], ["I didn't catch that. Hermes asks: Delete letters for good?"]) and app.hear("Maybe.", score=0.6)["said"][-1:] != ["I didn't catch that. Delete letters for good?"], "")
        app.do("app", text="Shall I put the lights on?")
        check("a yes typed to a later question is to that one", app.do("typed", text="Yes please")["took"] == "other", "")
        app.do("typed", text="Skip this song.")
        check("...and a typed request ends no question", app.do("look")["ask"] is not None, "")
