"""26 Dec 2026: a risky command got two questions: the instructions said to ask before it, and the guard, which had heard
no question of its own, held it and had it asked again. For what the guard holds he does not ask first. That is only safe
while it really holds each kind the instructions name, so an example of each is given to the real guard here, as text to
judge: nothing is run."""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HELD = {
    "deleting files": ['rm "D:/made-up/Documents/a.docx"', "Remove-Item D:/made-up/a.docx", "del D:\\made-up\\a.docx"],
    "git push or reset --hard": ["git push origin main", "git -C D:/made-up reset --hard HEAD~1"],
    "installing or removing software": ["winget install Some.App", "winget uninstall Some.App", "pip install something", "npm install -g something"],
    "the registry": ["reg add HKCU\\Software\\X /v a /d 1", "reg delete HKCU\\Software\\X"],
    "shutting down": ["shutdown /s", "Restart-Computer"],
    "sending data out or publishing by command": ["curl -d a=b https://example.net", "gh pr create", "npm publish"],
}


def run(check):
    text = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    rule = next(l for l in text.split("\n") if l.startswith("- Genuinely risky"))
    named = re.search(r"HELD: (.*?)\. Do not ask before these", rule)
    check("the instructions name exactly the kinds that are tried here", bool(named) and named.group(1) == ", ".join(HELD), rule[:300])
    home = tempfile.mkdtemp(prefix="assistant-one-question-")
    env = {k: v for k, v in os.environ.items() if not k.startswith("NOTSKYNET")}
    env.update(ASSISTANT="1", NOTSKYNET_ROOT=ROOT, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")

    def let_through(cmd):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=home, timeout=60)
        return "" if '"deny"' in r.stdout and "Do not run it yet" in r.stdout else cmd
    with ThreadPoolExecutor(4) as pool:
        out = [c for c in pool.map(let_through, [c for cmds in HELD.values() for c in cmds]) if c]
    check("each of them is held until they say yes, so none runs without a question", not out, str(out))
    check("what is not held he asks about himself, once, before it",
          "NOT HELD, so ask yourself, once, before you do it: overwriting their real files, throwing away uncommitted work" in rule, "")
    check("no question about closing a page that is finished with", "Shall I close" not in text and "never ask whether to close it" in text, "")
    check("no sentence of his own before a tool: the first word is said already", "write one short specific sentence first" not in text, "")
