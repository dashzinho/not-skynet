"""23 Dec 2026: what he knows about them can live in a brain of its own, which other AIs use too (settings.json "brain":
{"home", "code"}: engine/settings/paths.js). He then finds and reads there and never writes: that brain learns from his record by
itself. What is his (his instructions, his character, what he tracks, the record, his days and fact sheets) is in his own
folder. Without the setting nothing changes, and with that brain out of reach he starts and says so. The brain and its
library here are made up."""
import hashlib, json, os, re, subprocess, sys, tempfile, textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")

LIBRARY = {
    "__init__.py": "",
    "store.py": '''
        import os, re
        from pathlib import Path
        from types import SimpleNamespace
        def home(): return Path(os.environ["BRAIN_HOME"])
        def pages(): return {p.stem: SimpleNamespace(path=p, front={"personal": "true"} if "personal: true" in p.read_text(encoding="utf-8") else {}) for p in sorted(home().rglob("*.md")) if p.parent != home() and "imports" not in p.parts}
        def problems(all_pages): return [f"{n}: no summary" for n, p in all_pages.items() if "summary:" not in p.path.read_text(encoding="utf-8")]
        ''',
    "search.py": '''
        import re
        def passages(all_pages):
            for name, p in all_pages.items():
                yield {"page": name, "path": str(p.path), "ts": 1795000000.0, "date": "2026-11-18", "about": name + " " + p.path.read_text(encoding="utf-8").split("summary:")[1].splitlines()[0] if "summary:" in p.path.read_text(encoding="utf-8") else name, "text": p.path.read_text(encoding="utf-8").split("---", 2)[2].strip()}
        def words(text): return re.findall(r"\\w{3,}", text.lower())
        def rank(query, items):
            want = set(re.findall(r"\\w{3,}", query.lower()))
            got = [(len(want & set(re.findall(r"\\w{3,}", (i["about"] + " " + i["text"]).lower()))), i) for i in items]
            return sorted(((s, i) for s, i in got if s), key=lambda x: -x[0])
        ''',
    "__main__.py": '''
        import os, sys
        with open(os.environ["BRAIN_SETTINGS"] + ".log", "a") as f: f.write(" ".join(sys.argv[1:]) + "\\n")
        if os.path.exists(os.environ["BRAIN_SETTINGS"] + ".no"): print("not now"); sys.exit(1)
        ''',
}
PAGES = {
    "me/about.md": ("me", "# About\n- Lives in Oslo. (2026-11-18)\n"),
    "me/home.md": ("me\npersonal: true", "# Home\n- The boiler is a Vaillant. (2026-11-18)\n"),
    "systems/assistant.md": ("system", "# Assistant\n- Never whispers.\n"),
    "systems/not-skynet.md": ("system", "# not-skynet\n- Never sings.\n"),
    "projects/boathouse.md": ("project", "# Boathouse\nThe roof needs forty zinc plates. See [[ingrid]].\n"),
    "people/ingrid.md": ("person", "# Ingrid\nShe built the [[boathouse]].\n"),
    "log/2026-11-18.md": ("log", "# 2026-11-18\nTalked about the boathouse.\n"),
}
JS = r"""
const path = require('path'), fs = require('fs');
const P = require('./app/core/engine/settings/paths'), said = [], ev = {}, asked = [];
// one session from its start to a fresh one, the night after it, and what follows a forget (process.argv[1]: how much of it)
const J = { P, s: { lastSubmit: 0 }, settings: P.settingsFile(), log: () => {}, healer: { incident: (...a) => said.push(a.join(' | ')) }, on: (k, f) => (ev[k] = ev[k] || []).push(f), idle: () => !!process.argv[1],
  sessionReady: () => true, restartHarness: () => asked.push('fresh'), sendSilently: (text, done) => { asked.push(text); const f = /entry to (\S.*?\.md) \(create/.exec(text); if (f) fs.writeFileSync(f[1], '## 21:10\n- The kayak is booked.\n'); done(true); } };
const timers = [], every = global.setInterval; global.setInterval = (f) => { timers.push(f); return { unref() {} }; };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  require('./app/core/memory/record/working').sure = async () => [];
  require('./app/core/memory/record')(J); require('./app/core/mind/prompt')(J); global.setInterval = every;
  const emit = (k, e) => (ev[k] || []).forEach((f) => f(e));
  const out = { said, asked, prompt: J.composePrompt('x'), opening: J.brain.openingBlock(''), shared: P.SHARED, rel: J.brain.notes().map((n) => n.rel).sort(), places: [P.JOURNAL, P.RESEARCH] };
  if (process.argv[1]) {
    J.brain.logTurn('user', 'the zinc plates are paid ' + 'and more '.repeat(300)); emit('said', { text: 'Noted.' });
    out.short = J.brain.recentTurns(3).every((c) => c.text.length <= 700);
    emit('harness', { k: 'usage', tokens: 1000 }); emit('harness', { k: 'usage', tokens: 90000 });
    for (const f of timers) await f();                     // (the fresh session, a commit, the tidy)
    await wait(300);
    await J.brainTidy.run(new Date(Date.now() + 26 * 3600e3));
    if (process.argv[1] === 'forgot') { fs.utimesSync(P.data('forget.flag'), 1, 1); const real = Date.now; Date.now = () => real() + 2 * 3600e3; for (const f of timers) await f(); Date.now = real; out.flag = fs.existsSync(P.data('forget.flag')); }
    await J.brain.history.commit('the end'); out.own = await J.brain.history.log(); out.opening2 = J.brain.openingBlock('');
  }
  await wait(1200);
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def write(base, rel, text):
    f = os.path.join(base, *rel.split("/"))
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return f


def state(folder):
    """every file there, its history's too, byte for byte"""
    return {os.path.relpath(os.path.join(d, n), folder): hashlib.sha256(open(os.path.join(d, n), "rb").read()).hexdigest() for d, _, names in os.walk(folder) for n in names}


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        home, brain, code = (os.path.join(t, n) for n in ("home", "their brain", "code"))
        for name, text in LIBRARY.items():
            write(code, f"brain/{name}", textwrap.dedent(text))
        for rel, (kind, text) in PAGES.items():
            write(brain, rel, f"---\ntype: {kind}\nsummary: About it.\nupdated: 2026-11-18\nfrom: [x]\n---\n{text}")
        write(brain, "AGENTS.md", "# Rules\n")
        write(brain, "checks.jsonl", json.dumps({"q": "how many zinc plates", "expect": ["forty", "40"]}) + "\n")
        git = lambda *a: subprocess.run(["git", "-C", brain, "-c", "user.name=x", "-c", "user.email=x@x", *a], capture_output=True)
        git("init", "-q"), git("add", "-A"), git("commit", "-qm", "start")
        with open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8") as f:
            write(home, "brain/instructions.md", f.read().replace("\n", "\r\n"))      # (Windows line ends, as his has)
        write(home, "brain/index.md", "# Index\n- zinc plates, thirty\n")
        write(home, "brain/persona.md", "# Character\nDry.\n")
        write(home, "brain/notes/old.md", "# Old\nThe zinc plates were thirty.\n")
        write(home, "brain/profile.md", "# Profile\n- Lives in Bergen.\n")
        write(home, "brain/raw/2026-11-18.jsonl", json.dumps({"id": "r-20261118-000001", "t": 1795000000, "kind": "turn", "role": "user", "text": "the zinc plates came"}) + "\n")
        write(home, "config/profile.json", json.dumps({"assistant": "Assistant"}))
        settings = {"brain": {"home": brain, "code": code}}
        write(home, "config/settings.json", json.dumps(settings))
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1", BRAIN_SETTINGS=os.path.join(t, "sets"))
        for k in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG", "BRAIN_HOME"):
            env.pop(k, None)

        def tool(name, *a, code_=None):
            r = subprocess.run([PY, *(["-c", code_] if code_ else [os.path.join(ROOT, "app", "core", "memory", "record", name)]), *a], capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT, timeout=60)
            return r.stdout + r.stderr

        def app(*how):
            r = subprocess.run(["node", "-e", JS, *how], capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT, timeout=120)
            try:
                return json.loads(r.stdout.strip().splitlines()[-1])
            except Exception:
                return {"error": (r.stderr or r.stdout)[-600:]}

        def calls():
            return open(os.path.join(t, "sets.log")).read().split("\n")[:-1] if os.path.exists(os.path.join(t, "sets.log")) else []
        before = state(brain)
        write(t, "sets.no", "")
        o = app()
        p = o.get("prompt", "")
        os.remove(os.path.join(t, "sets.no"))
        check("he carries the pages about them, and the page on how they want him, from the brain", o.get("shared") and "Lives in Oslo" in p and "Vaillant" in p and "Never whispers" in p and "Bergen" not in p, str(o)[:500])
        check("...also the page under the name he is plugged in by", "Never sings" in p, "")
        check("...his instructions say that he only reads there, and where his own things go",
              "you read it, and never write in it" in p and "\nSAFETY\n" in p and "DEVELOPING YOURSELF" in p and "What you know has moved" in p and "/brain/sheets" in p and "their brain/topics" not in p and "{KNOWLEDGE}/" not in p and "straight away on the page" not in p, p[:300])
        check("...the pages are listed (not those about him twice), and that brain's log comes with a new session", o.get("rel") == ["people/ingrid.md", "projects/boathouse.md"] and "Talked about the boathouse" in o.get("opening", ""), str(o.get("rel")))
        check("a page marked personal says so wherever he sees it", "# Home (personal: only when asked)" in p and "me/home.md (personal)" in tool("recall.py", "boiler Vaillant"), tool("recall.py", "boiler Vaillant")[:300])

        # a day with him
        o = app("day")
        fresh = [a for a in o.get("asked", []) if "being refreshed" in a]
        check("before a fresh session he writes his journal in his own folder, and nothing about them anywhere", len(fresh) == 1 and "home/brain/days/" in fresh[0].replace("\\", "/") and "lasting facts" not in fresh[0] and "fresh" in o["asked"], str(o)[-600:])
        check("...it comes with the next session, beside that brain's log", "kayak is booked" in o.get("opening2", "") and "Talked about the boathouse" in o.get("opening2", ""), o.get("opening2", "")[:300])
        check("the night asks nothing of him", len([a for a in o.get("asked", []) if a != "fresh"]) == 1, str(o.get("asked"))[:300])
        check("his own folder keeps its history", "the end" in o.get("own", "") or "after:" in o.get("own", "") or "journal" in o.get("own", ""), str(o.get("own")))
        kept = [json.loads(x) for d, _, ns in os.walk(os.path.join(home, "brain", "raw")) for n in ns for x in open(os.path.join(d, n), encoding="utf-8")]
        check("the record keeps a long message, what is handed round stays short", max(len(e["text"]) for e in kept) > 2500 and o.get("short") is True, "")
        check("he plugs himself in there: tried again when it did not work, and once it did never again", calls() == ["plug not-skynet --as app"] * 2, str(calls()))
        app()
        check("...so that who unplugs him has him unplugged", len(calls()) == 2, str(calls()))
        write(home, "brain/sheets/kayaks.md", "---\nsummary: Kayaks compared.\nupdated: 2026-11-18\n---\n# Kayaks\nThe Orka 14 was the lightest.\n")
        check("recall finds his own fact sheets and days", "sheets/kayaks.md" in tool("recall.py", "lightest Orka") and "days/" in tool("recall.py", "kayak booked"), tool("recall.py", "kayak booked")[:400])

        forgot = tool("forget.py", "zinc", "--yes")
        line = forgot.split("they have done it:\n")[-1].splitlines()[0] if "they have done it:" in forgot else ""
        left = "".join(open(os.path.join(home, "brain", "raw", n), encoding="utf-8").read() for n in os.listdir(os.path.join(home, "brain", "raw")))
        check("a forget clears his record, names the copies in his folder and none in that brain, and is not called done", "zinc" not in left and os.path.join(home, "brain", "index.md") in forgot and "boathouse.md" not in forgot and "NOT DONE YET" in forgot, forgot[:600])
        ran = subprocess.run(["powershell.exe", "-NoProfile", "-Command", line], capture_output=True, text=True, cwd=t, timeout=60, env={k: v for k, v in env.items() if k not in ("PYTHONPATH", "NOTSKYNET_HOME")})
        check("...and the line it gives them works as it is pasted", calls()[-1:] == ["forget zinc"], line + ran.stderr[-300:])
        odd = tool("", code_="import sys; sys.path.insert(0, 'app/core/memory/record'); import forget; print(forget.theirs('it\\'s the \\u2019 \"big\" one'))").strip()
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", odd], capture_output=True, cwd=t, timeout=60, env=env)
        check("...whatever signs are in it", calls()[-1:] and calls()[-1].startswith("forget it's the ") and '"big" one' in calls()[-1], odd + str(calls()[-1:]))
        o = app("forgot")
        check("...the history of his own folder is then one", o.get("flag") is False and "reset after forgetting" in o.get("own", ""), str(o)[-400:])
        added = tool("checks.py", "add", "who built it", "Ingrid")
        check("he adds no memory questions there", "not added" in added, added)
        tool("learned.py", "30")
        now = state(brain)
        check("after a session, a refresh, a night and a forget that brain is byte for byte what it was", now == before, str([f for f in {**now, **before} if now.get(f) != before.get(f)])[:600])

        write(home, "brain/raw/2026-11-18.jsonl", json.dumps({"id": "r-20261118-000001", "t": 1795000000, "kind": "turn", "role": "user", "text": "the zinc plates came"}) + "\n")
        found = tool("recall.py", "zinc plates")
        check("recall finds the brain's pages and what was said, not his old notes", "projects/boathouse.md" in found and "conversation" in found and "thirty" not in found, found[:400])
        write(brain, "topics/boat.md", "---\ntype: topic\nsummary: Restoring the engine and hull.\n---\n# Boat\nThe mooring is paid.\n")
        some = [tool("recall.py", *a) for a in (("engine hull", "--floor", "2"), ("zinc plates came", "--k", "1"), ("engine", "--k", "1"))]
        check("...also by what a page's summary says, and with room for one only", "boat.md" in some[0] and not any("Traceback" in s for s in some), "\n".join(some)[-600:])
        os.remove(os.path.join(brain, "topics", "boat.md"))
        check("its memory questions are asked, any of the answers will do", tool("checks.py").startswith("1/1"), tool("checks.py")[-400:])
        write(brain, "topics/loose.md", "---\ntype: topic\n---\n# Loose\nSee [[nobody]].\n")
        health = tool("health.py")
        check("health sees what that brain asks of its pages", "loose: no summary" in health and "[[nobody]]" in health, health[:500])
        os.remove(os.path.join(brain, "topics", "loose.md"))
        # (30 Dec 2026: what was over the cap was cut without a word of which pages it was, and they are in no other list)
        long = {"me/bikes.md": ("", "Every bike they had"), "me/teeth.md": ("personal: true\n", "The dentist in spring"), "me/tools.md": ("", "What is in the shed")}
        for rel, (more, summary) in long.items():
            write(brain, rel, f"---\ntype: me\nsummary: {summary}.\n{more}---\n# Page\n" + "- A line about it. (2026-01-04)\n" * (1300 if "bikes" in rel else 3))
        cut = re.search(r"(?m)^\[The last \d+ characters of it are not here: .*\]$", app().get("prompt", ""))
        check("a profile over its cap names the pages that are not whole there, a personal one by name only",
              cut and cut[0].endswith("Not whole here: me/bikes.md: Every bike they had.; me/home.md (personal); me/teeth.md (personal); me/tools.md: What is in the shed.]"), cut[0] if cut else "no line")
        for rel in long:
            os.remove(os.path.join(brain, *rel.split("/")))
        # (its page about the assistant grows: only its first sections stand before the pages about them)
        was = open(os.path.join(brain, "systems", "assistant.md"), encoding="utf-8").read()
        write(brain, "systems/assistant.md", "---\ntype: system\nsummary: How the assistant works.\n---\n# Assistant\n" + "".join(f"## {h}\n" + f"- {h} line of it. (2026-01-04)\n" * 110 for h in ("Manner", "Voice", "Screen", "Games")) + "- Never reads a mail aloud while Robin is in the room. (2026-01-09)\n")
        for n in range(1, 6):
            write(brain, f"me/page{n}.md", f"---\ntype: me\nsummary: Side {n}.\n---\n# Side {n}\n" + "- What they like about it. (2026-01-04)\n" * 110 + f"- The end of side {n}.\n")
        prompt = app().get("prompt", "")
        cut = re.search(r"(?m)^\[The last \d+ characters of it are not here: .*\]$", prompt)
        check("a long page about the assistant leaves room for every page about them: its first sections and its newest line stand before them, the rest comes last and is named",
              cut and cut[0].endswith("Not whole here: systems/assistant.md: How the assistant works.]") and all(f"The end of side {n}." in prompt for n in range(1, 6))
              and -1 < prompt.find("- Manner line") < prompt.find("while Robin is in the room") < prompt.find("# Side 1") < prompt.find("# Assistant (the rest of it)\n## Voice"), (cut[0] if cut else "no line") + str([prompt.find(x) for x in ("- Manner line", "while Robin", "# Side 1", "# Assistant (the rest")]))
        for n in range(1, 6):
            os.remove(os.path.join(brain, "me", f"page{n}.md"))
        write(brain, "systems/assistant.md", was)
        scrubbed = tool("", code_="import notskynet_paths, scrub; print(bool(scrub.findings('mail from Ingrid')), bool(scrub.findings('she said yes')))")
        check("the names of the people there are known to the scrub, and only the names", scrubbed.split() == ["True", "False"], scrubbed)
        write(brain, "people/friends.md", "# Friends\n\n- Went sailing with Solveig, Tormod and the others. (2026-01-04)\n- Kjell plays chess. (2026-01-04)\n")
        for n in "ab":
            write(brain, f"topics/walk-{n}.md", "# Walk\n\nThey went home.\n")
        scrubbed = tool("", code_="import notskynet_paths, scrub; print(*(bool(scrub.findings(t)) for t in ('Solveig', 'Tormod', 'Kjell', 'they went on')))")
        check("a page of several gives the names in its sentences, and no other word", scrubbed.split() == ["True", "True", "True", "False"], scrubbed)
        for f in ("people/friends.md", "topics/walk-a.md", "topics/walk-b.md"):
            os.remove(os.path.join(brain, *f.split("/")))
        GUARD = textwrap.dedent(f"""
            import sys; sys.path[:0] = [r'{ROOT}/app/core/engine/guard']
            import guard_wall as W, guard_trust as T, notskynet_paths as P
            B, C = W._n(P.SHARED_HOME), W._n(P.SHARED_CODE_SET)
            lasts = [f'echo x >> "{{B}}/AGENTS.md"', f'echo x >> "{{B}}/me/home.md"; echo ok', f'cd "{{B}}" && sed -i s/a/b/ ./me/home.md', f'cd "{{B}}/me" && sed -i s/a/b/ home.md', f'cp a.md "{{B}}/me"', f'echo x > "{{C}}/brain/search.py"', f'Set-Content -Path "{{B}}/AGENTS.md." -Value z']
            free = [f'echo "tell me" >> "{{B}}/topics/x.md"', f'echo x > "{{B}}storm.txt"', f'cat "{{B}}/me/home.md"', f'echo "from: [https://v.test/systems/heat]" > "{{B}}/topics/h.md"']
            print(all(map(T.lasting, lasts)), any(map(T.lasting, free)), W.writes_memory(free[1]) == '', W.closed_write(P.SHARED_HOME + '/people/ingrid.md'))""")
        g = tool("", code_=GUARD)
        check("a command that changes who they are, the rules there or its library is held, and no other", g.split() == ["True", "False", "True", "True"], g)
        os.rename(code, code + ".away")
        g = tool("", code_=GUARD)
        check("...also while its library is away", g.split() == ["True", "False", "True", "True"], g)
        os.rename(code + ".away", code)

        guard = tool("", code_=textwrap.dedent(f"""
            import sys; sys.path[:0] = [r'{ROOT}/app/core/engine/guard']
            import guard_wall as W, notskynet_paths as P, os
            f = lambda *a: os.path.join(P.KNOWLEDGE, *a)
            print(W.closed_write(f('people', 'ingrid.md')), W.standing(f('me', 'home.md')), W.standing(f('AGENTS.md')), W.standing(f('people', 'ingrid.md')), bool(W.writes_memory('echo x > ' + W._n(f('me', 'home.md')).replace(' ', '_') if ' ' not in P.KNOWLEDGE else 'echo x >> "' + f('me', 'home.md') + '"')))"""))
        check("the wall stands around that brain too", guard.split() == ["True", "True", "True", "False", "True"], guard)

        os.rename(brain, brain + ".away")
        o = app()
        check("with that brain out of reach he starts, says so, and makes no empty one", o.get("shared") is False and any("cannot be reached" in s for s in o.get("said", []))
              and "cannot be reached" in o.get("prompt", "") and not os.path.exists(brain), str(o)[:400])
        scrubbed = tool("", code_="import notskynet_paths, scrub; print(bool(scrub.findings('all clear')))")
        check("...and nothing passes for free of names", scrubbed.split() == ["True"], scrubbed)
        lost = tool("forget.py", "zinc", "--yes")
        check("...and forgets nothing then, rather than half of it", "Nothing was forgotten" in lost, lost[:200])
        write(home, "config/settings.json", "{}")
        o = app()
        check("without the setting all is as it was", o.get("shared") is False and not o.get("said") and "Lives in Bergen" in o.get("prompt", "") and "notes/old.md" in o.get("rel", []) and "KNOWLEDGE" not in o.get("prompt", ""), str(o)[:400])
