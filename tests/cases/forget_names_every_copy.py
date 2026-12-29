"""23 Dec 2026: "forget it" looked in the record and in the notes only. The recall checks (a question and its answer), what
he keeps track of and his own instructions could still hold it, and nobody was told; the phrase itself went into the
message of the commit that was made to forget it; and the privacy page said nothing else holds a copy, while Claude
Code keeps the transcripts of its sessions."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable


def run(check):
    with tempfile.TemporaryDirectory() as d:
        b = os.path.join(d, "brain")

        def put(rel, text):
            f = os.path.join(b, rel)
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "w", encoding="utf-8").write(text)
            return f
        day = time.strftime("%Y-%m-%d")
        put(f"raw/{day}.jsonl", json.dumps({"id": "r-1", "t": time.time(), "kind": "turn", "role": "user", "text": "The Café Zebra lease ends in May"}) + "\n"
            + json.dumps({"id": "r-2", "t": time.time(), "kind": "event", "text": "From the web\u2028Café Zebra\x85closes"}, ensure_ascii=False) + "\n" + json.dumps({"id": "r-3", "text": "Something\u2028else"}, ensure_ascii=False) + "\n")
        put("notes/lease.md", "# Lease\n\n- The café Zebra lease ends in May.\n")
        put("notes/other.md", "# Other\n\n- Nothing about it.\n")
        checks = put("upkeep/checks.jsonl", json.dumps({"q": "when does the café zebra lease end", "expect": "May"}) + "\n" + json.dumps({"q": "what is the cat called", "expect": "Whiskers"}) + "\n")
        threads = put("tracking/threads.json", json.dumps([{"id": "t1", "text": "Call Café Zebra"}]))           # (é written as \u00e9, as json does)
        put("tracking/watches.json", "[]")
        put("instructions.md", "# Instructions\n\n- Never bring up Café Zebra at breakfast.\n")
        put("abilities/lease/data.json", json.dumps({"place": "Café Zebra"}, ensure_ascii=False))
        put("abilities/lease/lease.py", "PLACE = 'Café Zebra'\n")
        put("abilities/lease/rent.csv", "place,rent\nCafé Zebra,900\n")
        put("abilities/lease/lease.py.bak", "PLACE = 'Café Zebra'\n")
        open(os.path.join(b, "abilities", "lease", "sign.png"), "wb").write(b"\x89PNG\0\0" + "Café Zebra".encode())
        os.makedirs(os.path.join(d, ".claude", "projects"))
        env = dict(os.environ, NOTSKYNET_HOME=d, USERPROFILE=d, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        forget = lambda *a: subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "forget.py"), *a], capture_output=True, text=True, env=env, encoding="utf-8")
        copies = ("lease.md", "threads.json", "instructions.md", "data.json", "lease.py", "rent.csv", "lease.py.bak")
        r = forget("café zebra")
        check("asked what would be forgotten, it names every file of the brain that holds it", all(c + "\n" in r.stdout for c in copies) and "other.md" not in r.stdout and "watches.json" not in r.stdout, r.stdout + r.stderr[-200:])
        check("...and leaves out what is not text", "sign.png" not in r.stdout, r.stdout)
        check("...counts the recall checks about it, and changes nothing yet", "1 recall checks" in r.stdout and "zebra" in open(checks, encoding="utf-8").read(), r.stdout)
        r = forget("café zebra", "--yes")
        left = open(checks, encoding="utf-8").read()
        kept = [json.loads(line)["id"] for line in open(os.path.join(b, "raw", f"{day}.jsonl"), encoding="utf-8")]
        check("...and what they said, and a report from the web with line ends of its own, are gone from the record; the rest of it is whole", kept == ["r-3"], str(kept))
        check("forgotten, the recall checks about it are gone and the others stay", "zebra" not in left.lower() and "Whiskers" in left, left)
        check("...the files still to rewrite are named, and none was changed", all(f"Rewrite without it: {b}" in r.stdout and c in r.stdout for c in copies) and "Zebra" in open(threads, encoding="utf-8").read(), r.stdout)
        flag = subprocess.run([PY, "-c", "import notskynet_paths as P; print(P.data('forget.flag'))"], capture_output=True, text=True, env=env).stdout.strip()
        put("notes/lease.md", "# Lease\n\n- Ends in May.\n"); os.utime(os.path.join(b, "notes", "lease.md"), (time.time() + 5,) * 2)
        forget("quokka", "--yes")
        waits = open(flag, encoding="utf-8").read()
        check("a second forget still waits for the notes of the first that are not rewritten, and for no others", "threads.json" in waits and "instructions.md" in waits and "lease.md" not in waits, waits)
        check("...and he is told of the transcripts Claude Code keeps, which are left alone", os.path.join(".claude", "projects") in r.stdout and "tell them" in r.stdout, r.stdout)
    with tempfile.TemporaryDirectory() as d:
        js = r"""const every = []; global.setInterval = (f) => { every.push(f); return 0; };
const fs = require('fs'), path = require('path'), P = require('./app/core/engine/settings/paths'), H = require('./app/core/memory/record/history');
let idle = false, helpers = []; const J = { helpers: { active: () => helpers }, P, log: () => {}, settings: {}, on: () => {}, s: {}, emit: () => {}, idle: () => idle, healer: { incident: () => {} } };
require('./app/core/memory/record')(J);
(async () => {
  const note = path.join(P.BRAIN, 'a.md'), index = path.join(P.BRAIN, 'index.md'), flag = P.data('forget.flag');
  fs.writeFileSync(note, 'the zebra lease ends'); J.brain.promptBlock(); const listed = /zebra/.test(fs.readFileSync(index, 'utf8')); await H.commit('after: "about the zebra"');
  fs.mkdirSync(path.dirname(flag), { recursive: true }); fs.writeFileSync(flag, ''); await every[0]();
  let waits = fs.existsSync(flag);
  idle = true; helpers = ['the notes']; await every[0](); waits = waits && fs.existsSync(flag);              // (a helper is rewriting it)
  helpers = []; fs.writeFileSync(flag, note); await every[0](); waits = waits && fs.existsSync(flag);        // (nobody is, and it is still as it was)
  await new Promise((r) => setTimeout(r, 30)); fs.writeFileSync(note, 'rewritten since then'); idle = true; await every[0]();
  const all = require('child_process').execFileSync('git', ['-C', P.BRAIN, 'log', '-p', '--all'], { encoding: 'utf8' });
  console.log(JSON.stringify({ listed, waits, done: !fs.existsSync(flag), clean: /rewritten/.test(all) && !/zebra/.test(all) })); process.exit(0);
})();"""
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, env=dict(os.environ, NOTSKYNET_HOME=d), encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            o = {}
        check("the brain's history is squashed once he has rewritten the notes, not while he or a helper is at it or before", o.get("waits") and o.get("done"), str(o) + r.stderr[-200:])
        check("...and nothing in it holds what was forgotten, the index of the notes included", o.get("listed") and o.get("clean"), str(o))
    with tempfile.TemporaryDirectory() as d:                # after a forget and a restart, an id of that day was given out twice
        env = dict(os.environ, NOTSKYNET_HOME=d, USERPROFILE=d, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        say = lambda *texts: subprocess.run(["node", "-e", "const r = require('./app/core/memory/record/raw'); console.log(process.argv.slice(1).map((text) => r.append('turn', { role: 'user', text })).join(' '))", *texts],
                                            capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8").stdout.split()
        forget = lambda what: subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "forget.py"), what, "--yes"], capture_output=True, text=True, env=env, encoding="utf-8")
        ids = say("the plumber comes at nine", "buy bread", "the birthday is on the fourth of May")
        forget("plumber")
        ids += say("Zed called")
        check("an id is given out once, a forget and a restart between them or not", len(set(ids)) == 4, str(ids))
        raw = os.path.join(d, "brain", "raw", os.listdir(os.path.join(d, "brain", "raw"))[0])
        lines = open(raw, encoding="utf-8").read().replace(ids[3], ids[2])            # (a day of an older version, with an id twice)
        open(raw, "w", encoding="utf-8").write(lines)
        forget("Zed")
        left = open(raw, encoding="utf-8").read()
        check("...and only what mentions it is taken out, whatever shares its id", "Zed" not in left and "birthday" in left and "bread" in left, left)
    page = open(os.path.join(ROOT, "docs", "PRIVACY.md"), encoding="utf-8").read()
    check("the privacy page names the transcripts too", "~/.claude/projects" in page and "Nothing else holds a copy" not in page, "")
