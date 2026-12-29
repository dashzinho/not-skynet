"""1 Dec 2026: "the yes vocal authorisations are a pain, very buggy". That day: his own screenshot tool needed a yes
(only half the product was trusted); removing two of his own temporary files needed a yes ("cd state && rm ...");
"It is okay" and "I'm gonna run it" were not a yes; and a yes to a waiting question opened a briefing topic."""
import json, os, subprocess, sys, tempfile

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@spoken.with_key()
def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent
    yes = ["please", "do that", "just do it", "I already said yes", "that is a yes", "yeah sure why not", "mhm", "uh huh", "It is okay.", "yeah do that", "Yeah, go ahead.", "Assistant, yes.", "run it"]
    no = ["why not ask her first", "please do not", "do that later", "is that a yes?", "no", "yeah but like", "what does it do", "fine, but not now", "it is not okay"]
    check("the ways he really agrees are a yes (\"please\", \"do that\", \"just do it\", \"I already said yes\", \"sure, why not\", \"mhm\"); a question, a no, a later or a but is not",
          all(consent.said_yes(t) for t in yes) and not any(consent.said_yes(t) for t in no),
          str([t for t in yes if not consent.said_yes(t)]) + str([t for t in no if consent.said_yes(t)]))
    home = tempfile.mkdtemp(prefix="assistant-yes-")
    state = os.path.join(home, "state").replace("\\", "/")
    os.makedirs(os.path.join(home, "state"), exist_ok=True)
    env = {**os.environ, "ASSISTANT": "1", "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}
    docs = os.path.join(os.path.expanduser("~"), "Documents").replace("\\", "/")
    cases = [
        (f"cd {state} && rm whatsapp-pending.json ask-pending.json && ls | grep -c pending", False),      # his own temporary files
        (f"cd {state}; rm -f old.tmp", False),
        (f"cd {state} && rm *", True),                                                                   # the whole folder: asked
        (f"cd {state} && rm ../config/settings.json", True),                                             # a way out of it
        (f"cd {home.replace(chr(92), '/')}/brain && rm profile.md", True),                               # his brain always asks
        (f"cd {docs} && rm notes.txt", True),                                                            # their files always ask
        # review, 1 Dec 2026: ways out of his own folder that passed as his own
        (f"cd {state} && rm -rf ..", True),
        (f"cd {state} && rm -rf ~", True),
        (f"cd {state} && rm -rf $HOME", True),
        (f'cd {state} && rm -rf "$HOME"/Documents', True),
        (f"cd {state} && rm -rf /d/backup", True),
        (f"cd {state} && rm -rf $(cat list.txt)", True),
        (f"cd {state}/../brain && rm -rf raw", True),
        (f"rm -rf {state}/../config", True),
        (f"rm -rf {state}/../brain/raw", True),
        (f'$d="{state}/display"; Remove-Item -LiteralPath "$d/tmp.html" -Force', False),
        (f'$d="{state}/display"; Remove-Item -LiteralPath "$d/../../brain/profile.md" -Force', True),
        (f"rm -rf {state}/old/../older.tmp", False),
        # a short Windows name in the path (a user name longer than eight letters) is not "home"
        (f"cd {state}/LONGNA~1 && rm -f old.tmp", False),
        (f"cd {state} && rm -rf ~/Documents", True),
    ]
    wrong = []
    for cmd, should_block in cases:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}),
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        if ('"deny"' in r.stdout) != should_block:
            wrong.append(f"{'missed' if should_block else 'blocked'}: {cmd[-60:]!r}")
    check("tidying his own state folder needs no yes (\"cd state && rm a b\"); the whole folder, a way out of it, his brain and their files still do",
          not wrong, "; ".join(wrong))
    # "now" heard as "no", and a yes that survives a try that failed before anything was done
    heard = ["Yes, send it, no.", "Yes, please send it, no", "Go ahead. Yes, I said yes. You can do it.", "Yes, I said that.", "no problem, go ahead", "go right ahead", "proceed",
             "yes, cancel the meeting", "yes, remove it"]
    still_no = ["no", "yes, no wait", "no, send nothing", "yes but no", "Yes, no.", "not now", "Yes and no", "And Assistant, yes, and no.", "yes I heard that, no",
                "ok skip it", "okay leave it", "ok nevermind", "ok hang on", "okay let me think", "ok abort", "please shut up", "yeah nah", "yes scrap that", "sim, para", "ja nicht",
                "do it tomorrow", "send it to nobody", "you can skip it"]
    check("\"Yes, send it now\" heard as \"Yes, send it, no\" is still his yes; a real no, or a yes taken back, is not",
          all(consent.said_yes(t) for t in heard) and not any(consent.said_yes(t) for t in still_no),
          str([t for t in heard if not consent.said_yes(t)]) + str([t for t in still_no if consent.said_yes(t)]))
    import importlib, time, datetime as dt
    os.environ["NOTSKYNET_HOME"] = home
    import notskynet_paths
    importlib.reload(notskynet_paths)
    import appkit
    importlib.reload(appkit)
    brain = os.path.join(home, "brain"); os.makedirs(os.path.join(brain, "raw"), exist_ok=True)
    st = os.path.join(home, "state")
    g = appkit.Confirm("testapp", brain=brain, state=st)
    pid = g.prepare({"chat": "Sam", "text": "hello"}, ask='Send "hello" to Sam?')["prepared"]
    with open(os.path.join(brain, "raw", f"{dt.date.today().isoformat()}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(spoken.line({"t": time.time() + 1, "kind": "turn", "role": "user", "text": "Yes, send it, no."})) + "\n")
    what = g.take(pid)
    back = g.give_back()
    again = g.take(pid)                      # the same action, no second question
    back2 = g.give_back()
    check("an action he said yes to that failed before anything was done can be tried again without asking him again, once",
          what == again == {"chat": "Sam", "text": "hello"} and back and not back2 and not os.path.exists(g.file), str([back, back2]))
    # the note "approved" in the waiting file is not proof (anyone can write a file): his yes must be in the record
    g2 = appkit.Confirm("forged", brain=brain, state=st)
    pid2 = g2.prepare({"chat": "Sam", "text": "never approved"}, ask="Send?")["prepared"]
    pj = json.load(open(g2.file, encoding="utf-8"))
    pj["at"] = time.time() + 5                                   # (after the yes above: nothing was said since)
    pj.update(approved="yes", approved_at=time.time())
    json.dump(pj, open(g2.file, "w", encoding="utf-8"))
    try:
        g2.take(pid2); forged = True
    except appkit.AppError:
        forged = False
    # and a no said after the yes takes it back, also for the second try
    g3 = appkit.Confirm("takenback", brain=brain, state=st)
    pid3 = g3.prepare({"chat": "Sam", "text": "hi"}, ask="Send?")["prepared"]
    pj = json.load(open(g3.file, encoding="utf-8")); t3 = pj["at"]
    with open(os.path.join(brain, "raw", f"{dt.date.today().isoformat()}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(spoken.line({"t": t3 + 1, "kind": "turn", "role": "user", "text": "yes"})) + "\n")
    g3.take(pid3); g3.give_back()
    with open(os.path.join(brain, "raw", f"{dt.date.today().isoformat()}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(spoken.line({"t": t3 + 2, "kind": "turn", "role": "user", "text": "no, stop, don't send it"})) + "\n")
    try:
        g3.take(pid3); after_no = True
    except appkit.AppError:
        after_no = False
    check("a yes used a second time must be in the record of what he said, and a no said since takes it back", not forged and not after_no, str([forged, after_no]))
