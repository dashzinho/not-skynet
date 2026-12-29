"""21 Nov 2026: the brain grows by itself. Everything that happens goes into an append-only record (brain/raw), the
brain keeps its own git history (every change with a reason, undoable), notes can live anywhere he puts them and
recall finds them, "do you remember" checks measure recall, and forget takes something out for good: from the record,
from the notes he is told to rewrite, and from the history."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")

JS = r"""
const fs = require('fs'), path = require('path');
process.env.NOTSKYNET_HOME = process.argv[1];
const P = require('./app/core/engine/settings/paths'), raw = require('./app/core/memory/record/raw'), H = require('./app/core/memory/record/history');
(async () => {
  const out = {};
  // an older brain's logs become the record, in time order, with ids
  fs.mkdirSync(P.BRAIN, { recursive: true });
  fs.writeFileSync(path.join(P.BRAIN, 'conversation.jsonl'), [{ t: 1795000000, role: 'user', text: 'Book the dentist' }, { t: 1795000010, role: 'assistant', text: 'Booked.' }].map((e) => JSON.stringify(e)).join('\n') + '\n');
  fs.writeFileSync(P.data('feedback.jsonl'), JSON.stringify({ t: 1795000020, kind: 'too long', text: 'that was too long', about: 'Booked.' }) + '\n');
  out.imported = raw.importLegacy();
  out.oldGone = !fs.existsSync(path.join(P.BRAIN, 'conversation.jsonl'));
  const all = raw.recent(9999);
  out.kinds = all.map((e) => e.kind);
  out.feedbackWhat = (all.find((e) => e.kind === 'feedback') || {}).what;
  // new entries get the next id of their day
  const a = raw.append('turn', { role: 'user', text: 'My sister Sam lives in Porto' }), b = raw.append('turn', { role: 'assistant', text: 'Noted.' });
  out.ids = [a, b];
  out.sequential = Number(b.slice(-6)) === Number(a.slice(-6)) + 1;
  // the history: a repository, a commit with a reason, an undo
  out.repo = await H.ensure();
  fs.mkdirSync(path.join(P.BRAIN, 'people'), { recursive: true });
  fs.writeFileSync(path.join(P.BRAIN, 'people', 'sam.md'), `---\nsources: [${a}]\nupdated: 2026-11-21\n---\n# Sam\nHis sister. Lives in Porto.\n`);
  const c1 = await H.commit('after: "My sister Sam lives in Porto"');
  out.committed = !!c1;
  out.nothingToCommit = (await H.commit('nothing')) === null;
  fs.writeFileSync(path.join(P.BRAIN, 'people', 'sam.md'), '# Sam\nWrong.\n');
  const c2 = await H.commit('a bad edit');
  out.reverted = await H.revert(c2, 'test');
  out.afterRevert = fs.readFileSync(path.join(P.BRAIN, 'people', 'sam.md'), 'utf8').includes('Porto');
  out.log = await H.log(5);
  out.rawNotInHistory = fs.readFileSync(path.join(P.BRAIN, '.gitignore'), 'utf8').includes('raw/');
  console.log(JSON.stringify(out));
})();
"""

JS_SQUASH = r"""
process.env.NOTSKYNET_HOME = process.argv[1];
const H = require('./app/core/memory/record/history');
(async () => { const ok = await H.forgetHistory(); console.log(JSON.stringify({ ok, log: await H.log(10) })); })();
"""


def run(check):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home)
        r = subprocess.run(["node", "-e", JS, home], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=120)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("growing brain checks ran", False, (r.stderr or r.stdout)[-300:])
            return
        check("old logs become the record, in time order", o["imported"] == 3 and o["oldGone"] and o["kinds"][:3] == ["turn", "turn", "feedback"] and o["feedbackWhat"] == "too long", str(o))
        check("every entry has an id, one after the other within a day", all(i.startswith("r-") for i in o["ids"]) and o["sequential"], str(o["ids"]))
        check("the brain is its own repository; changes are committed with their reason", o["repo"] and o["committed"] and o["nothingToCommit"] and "My sister Sam" in o["log"], o["log"])
        check("a bad change can be undone", o["reverted"] and o["afterRevert"] and "Undo" in o["log"], o["log"])
        check("the record is not in the history (it is append-only already)", o["rawNotInHistory"], "")

        # recall finds a note wherever he put it, and shows where it is
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "recall.py"), "where does Sam live"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("recall finds notes in folders he made", "people/sam.md" in r.stdout and "Porto" in r.stdout, r.stdout[:300])

        # recall checks
        ck = os.path.join(ROOT, "app", "core", "memory", "record", "checks.py")
        subprocess.run([PY, ck, "add", "where does his sister live", "Porto"], capture_output=True, text=True, env=env)
        subprocess.run([PY, ck, "add", "what is his cat called", "Whiskers"], capture_output=True, text=True, env=env)
        r = subprocess.run([PY, ck, "--json"], capture_output=True, text=True, env=env, encoding="utf-8")
        try:
            c = json.loads(r.stdout)
        except Exception:
            c = {}
        check("recall checks count what he still remembers", c.get("passed") == 1 and c.get("total") == 2 and c["failed"][0]["expect"] == "Whiskers", r.stdout[:300] + r.stderr[-200:])

        # forget: from the record, the notes to rewrite are listed, and the history is squashed
        fg = os.path.join(ROOT, "app", "core", "memory", "record", "forget.py")
        r = subprocess.run([PY, fg, "sister Sam"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("forget shows first what it would take out", "1 raw entries" in r.stdout and "sam.md" in r.stdout, r.stdout[:300])
        r = subprocess.run([PY, fg, "sister Sam", "--yes"], capture_output=True, text=True, env=env, encoding="utf-8")
        left = "".join(open(os.path.join(home, "brain", "raw", f), encoding="utf-8").read() for f in os.listdir(os.path.join(home, "brain", "raw")))
        check("forget takes it out of the record and lists the notes to rewrite", "sister Sam" not in left and "Rewrite without it" in r.stdout and "sam.md" in r.stdout
              and os.path.exists(os.path.join(home, "state", "live", "forget.flag")), r.stdout[:300])
        r = subprocess.run(["node", "-e", JS_SQUASH, home], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=120)
        try:
            q = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            q = {"ok": False, "log": r.stderr[-200:]}
        check("after a forget no old commit keeps it", q["ok"] and len(q["log"].splitlines()) == 1 and "My sister Sam" not in q["log"], q["log"])
