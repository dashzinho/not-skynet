"""24 Dec 2026: "terminal.py type /letter" run from Git Bash typed "C:/Program Files/Git/letter": the shell turns a word
that begins with "/" into a path under its own folder before the tool sees it. The tools that type give it back
(app/core/engine/run/msys.py), and leave every real path alone."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
# each tool started as from a command line, with the app or the keyboard made up: what it would have typed
TERMINAL = """
import runpy, sys
import notskynet_paths as P
P.call_app = lambda path, q=None, body=None, **k: print("GOT " + body["text"]) or {"ok": True}
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
TYPETEXT = """
import runpy, sys
from unittest.mock import MagicMock
T, K, U, H = (MagicMock() for _ in range(4))
T.is_private.return_value = K.password_focused.return_value = K.held_modifiers.return_value = False
T.proc_of.return_value, T.title_of.return_value, H.Stopped, K.STOPPED = "a.exe", "a", RuntimeError, ""
K.type_text.side_effect = lambda text, *a, **k: print("GOT " + text) or len(text)
sys.modules.update(pointed=T, typing_keys=K, undo=U, hands=H)
sys.argv = sys.argv[1:] + ["--json"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def run(check):
    # a made-up Git folder, with a space in its name and the folders the real one has
    git = os.path.join(tempfile.mkdtemp(prefix="assistant-msys-"), "Program Files", "Git")
    for d in ("bin", "etc", os.path.join("usr", "bin")):
        os.makedirs(os.path.join(git, d))
    root = git.replace("\\", "/")
    bash = {"MSYSTEM": "MINGW64", "EXEPATH": os.path.join(git, "bin")}
    try:
        from msys import typed_args
    except ImportError as e:
        check("there is a way back from a rewritten argument", False, str(e))
    else:
        def back(arg, env=bash):
            return typed_args([arg], env)[0]
        got = [back(root + "/letter"), back(root + "/letter to Bob, about a/b"), back(root + "/skill:name x")]
        check("an argument Git Bash rewrote is given back as it was written", got == ["/letter", "/letter to Bob, about a/b", "/skill:name x"], str(got))
        envs = [{"MSYSTEM": "MINGW64", "EXEPATH": git}, {"MSYSTEM": "MINGW64", "EXEPATH": git + "\\cmd"}, {"MSYSTEM": "MSYS", "SHELL": git + "\\usr\\bin\\bash.exe"},
                {"MSYSTEM": "MINGW64", "SHELL": git + "\\bin\\bash.exe"}, {"MSYSTEM": "MINGW64", "EXEPATH": git + "\\mingw64\\bin"}]
        got = [back(root + "/letter", e) for e in envs]
        check("the Git folder is found however the shell was started", got == ["/letter"] * 5, str(got))
        same = [root + "/bin/bash.exe", root + "/bin/bash.exe --version", root + "/etc", root + "/usr/bin/ls -l", root, root + "/", root + "-other/letter", "C:/other/letter",
                "see " + root + "/letter", git + "\\letter", "/letter", "//letter", "plain words", ""]
        wrong = [(a, back(a)) for a in same if back(a) != a]
        check("a real path is left alone: what is in the Git folder, a folder beside it, one elsewhere, one with backslashes, one inside a sentence", not wrong, str(wrong))
        off = [{}, {"EXEPATH": bash["EXEPATH"]}, {**bash, "MSYS_NO_PATHCONV": "1"}, {**bash, "MSYS2_ARG_CONV_EXCL": "*"}, {"MSYSTEM": "MINGW64"},
               {"MSYSTEM": "MINGW64", "EXEPATH": "C:\\"}, {"MSYSTEM": "MINGW64", "SHELL": "/bin/bash"}]
        wrong = [e for e in off if back(root + "/letter", e) != root + "/letter" or back("C:/letter", e) != "C:/letter"]
        check("nothing is changed outside Git Bash, where its rewriting is off, or where its folder is not known", not wrong, str(wrong))

    env = {k: v for k, v in os.environ.items() if k not in ("MSYS_NO_PATHCONV", "MSYS2_ARG_CONV_EXCL", "NOTSKYNET_UNATTENDED")}
    env.update(bash, NOTSKYNET_HOME=tempfile.mkdtemp(prefix="assistant-slash-"), PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
    for tool, code in (("terminal.py", TERMINAL), ("typetext.py", TYPETEXT)):
        r = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "app", "features", "abilities", "pc", tool), "type", root + "/letter"],
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        check(f"{tool} types /letter as it was written", "GOT /letter" in r.stdout.splitlines(), json.dumps((r.stdout + r.stderr)[-400:]))
