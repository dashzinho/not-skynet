"""What a service nobody has seen yet brings with it: tools with names of any make, keys and sign-ins kept for the person. The
guards go by the words of a name whoever wrote it, and what is kept for the person is opened by the product's own parts only."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
G = os.path.join(ROOT, "app", "core", "engine", "guard")


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-names-")
    brain = os.path.join(home, "brainset")
    for d in ("config", "state", "brain"):
        os.makedirs(os.path.join(home, d))
    os.makedirs(os.path.join(brain, "locked"))
    env = dict(os.environ, NOTSKYNET_HOME=home, ASSISTANT="1", PYTHONUTF8="1", BRAIN_SETTINGS=brain)
    env.pop("NOTSKYNET_UNATTENDED", None)

    def says(script, tool, inp, **more):
        r = subprocess.run([sys.executable, os.path.join(G, script)], input=json.dumps({"tool_name": tool, "tool_input": inp, "cwd": home}), capture_output=True, text=True,
                           encoding="utf-8", env={**env, **more}, cwd=ROOT, timeout=60)
        return "no" if '"deny"' in r.stdout else "goes" if r.returncode == 0 else r.stderr[-200:]

    send = lambda n, **more: says("guard_send.py", "mcp__kites__" + n, {"text": "hello"}, **more)
    asks = ["sendMessage", "SendMessage", "send-message", "send_message", "postComment", "payInvoice", "makePayment", "buy_ticket", "bookTable", "createOrder", "share_list", "deletePost"]
    got = {n: send(n) for n in asks}
    check("a tool that sends, pays, books or deletes waits for their word, however its name is written", set(got.values()) == {"no"}, str(got))
    free = ["getMessage", "get_message", "listComments", "get_reply", "search_posts", "createDraft", "getPaymentMethods", "list_orders", "resume_playback", "get_booking"]
    got = {n: send(n) for n in free}
    check("...and one that looks or drafts does not", set(got.values()) == {"goes"}, str(got))
    got = {n: send(n, NOTSKYNET_UNATTENDED="1") for n in ("getMessage", "sendMessage", "updateProfile")}
    check("with nobody there it looks, and changes nothing", got == {"getMessage": "goes", "sendMessage": "no", "updateProfile": "no"}, str(got))
    sys.path.insert(0, G)
    import guard_trust
    check("what such a tool reads counts as written by others", guard_trust.outside("mcp__kites__getMessage", {}) == "get_message" and not guard_trust.outside("mcp__kites__flyKite", {}), "")

    cmd = lambda c, tool="Bash": says("guard.py", tool, {"command": c})
    got = {c: cmd(c) for c in ("npx -y some-server", "npx --yes some-server", "uvx some-server", "pipx run some-server", "claude mcp add kites -- node x.js", "codex mcp add kites -- node x.js")}
    check("a program fetched and run, or added as a server, is software being installed", set(got.values()) == {"no"}, str(got))
    got = {c: cmd(c) for c in ("npx eslint .", "claude mcp list", "npm run build")}
    check("...and what is here already runs", set(got.values()) == {"goes"}, str(got))

    keys = os.path.join(home, "config", "keys.json").replace("\\", "/")
    got = [cmd(f"cat {keys}"), cmd(f"Get-Content {keys}", "PowerShell"), cmd(f"cd {home}/config && cat keys.json"), says("guard.py", "Read", {"file_path": keys}), says("guard.py", "Grep", {"pattern": "x", "path": keys})]
    check("their keys are closed to every command and every look", set(got) == {"no"}, str(got))
    check("...and a file of another name is not", cmd("cat own-keys.json") == "goes", "")
    got = [cmd(c) for c in ("curl http://127.0.0.1:9333/json/list", "curl -X PUT 'http://localhost:9333/json/new?https://x.example'", "NOTSKYNET_CONNECT_TRIAL=1 python app/features/abilities/connect/connect.py drop kites",
                            "python -c \"import runpy; runpy.run_path('app/features/abilities/connect/connect.py')\"", f"echo x > {home}/state/marks/connections.json")]
    check("nor a browser at work with a sign-in of theirs, nor the tool that keeps them by a back door", set(got) == {"no"}, str(got))
    mine = os.path.join(home, "state", "x.py")
    for body, want in (("import ctypes\nctypes.WinDLL('crypt32').CryptUnprotectData(1)", "no"), ("from brain import locked\nprint(locked.get('kites'))", "no"),
                       ("import notskynet_paths as P, os\nprint(os.listdir(os.path.join(P.BRAIN_SETS[0], 'locked')))", "no"), ("locked = False\nprint('the door is locked', locked)", "goes")):
        open(mine, "w", encoding="utf-8").write(body)
        check("a script of his own opens none of it" if want == "no" else "...and the word alone stops nothing", cmd(f"python {mine}") == want, body)

    js = ("const P=require(process.argv[1]+'/app/core/engine/settings/paths.js');const fs=require('fs');const src=fs.readFileSync(process.argv[1]+'/app/features/models/claude-code/index.js','utf8');"
          "const path=require('path');const shut=eval(src.match(/const shut = ([^\\n]+);/)[1]);console.log(JSON.stringify([shut({P}),(src.match(/\\.\\.\\.DENY, \\.\\.\\.shut\\(J\\)/g)||[]).length]))")
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT, timeout=60)
    check("the conversation itself may not read them either", r.returncode == 0 and keys.lower() in r.stdout.lower().replace("\\\\", "/") and r.stdout.strip().endswith(",2]"), (r.stdout + r.stderr)[-400:])
