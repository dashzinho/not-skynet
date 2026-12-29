"""27 Dec 2026: job 21 left fixes, finished but not put in, in a folder of its own beside its page (proposal/), and the
clean-up after its report deleted them with the page folder. What a job leaves that is not on the display is moved
beside its notes (worknotes/N-files) and named in them; the page folder still goes, and the oldest of what was kept
goes when there is too much of it."""
import json, os, shutil, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs');
const P = require(path.join(process.argv[1], 'app/core/engine/settings/paths.js'));
fs.mkdirSync(P.DISPLAY, { recursive: true }); fs.mkdirSync(P.RUN, { recursive: true });
const PAGES = P.data('workpages'), NOTES = P.data('worknotes');
const put = (f, t) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, t); };
const get = (...f) => { try { return fs.readFileSync(path.join(...f), 'utf8'); } catch { return null; } };
const there = (...f) => fs.existsSync(path.join(...f));
function app() {
  const hs = {}, runs = [];
  const J = { L: {}, P, settings: {}, log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, route: () => {}, say: () => {},
    writeRoutinePrompt: () => 'x', tray: { result: () => {}, pages: () => [] },
    harness: { id: 'fake', side: (a) => { runs.push(a); return { stop: () => a.onDone({ ok: false, started: true, why: 'stopped' }) }; } } };
  require(path.join(process.argv[1], 'app/core/mind/workers.js'))(J);
  return { W: J.workers, runs, note: () => { const r = { prefix: [] }; hs['request:compose'].forEach((f) => f(r)); return r.prefix.join(' '); } };
}
const BRIEF = 'Look at the page that was wrong, write the fix for it and leave it ready in your folder, with a page about it.';
const out = {};
let c = app();
const job = (name, files) => {
  const s = c.W.start({ name, brief: BRIEF }), run = c.runs[c.runs.length - 1], dir = run.env.NOTSKYNET_DISPLAY_DIR;
  for (const [f, t] of Object.entries(files)) put(path.join(dir, f), t);
  return { id: s.id, run, dir };
};
const ok = (j, page) => j.run.onDone({ ok: true, text: `It is done.${page ? `\nPAGE: ${page}` : ''}`, calls: 1, tokens: 1 });

// a job with a page, a picture for it, notes, and work it did not put in
let j = job('Page fix', { 'fix.html': '<h1>Fix</h1>', 'chart.png': 'png', 'notes.md': 'What I found.', 'proposal/app/a.js': 'fixed', 'patch.diff': 'diff', '__pycache__/a.pyc': 'x' });
ok(j, 'fix.html');
const kept = path.join(NOTES, '1-files'), n = get(NOTES, '1.md') || '';
out.kept = [get(kept, 'proposal/app/a.js') === 'fixed', get(kept, 'patch.diff') === 'diff'];
out.named = [n.startsWith('What I found.'), n.includes(P.fwd(kept)), /proposal/.test(n), c.note().includes(P.fwd(kept))];
out.cleaned = [there(j.dir), there(P.DISPLAY, 'fix.html'), there(P.DISPLAY, 'chart.png'), fs.readdirSync(kept).sort()];

// an ordinary job leaves nothing but its page and notes
j = job('Plain page', { 'plain.html': '<h1>Plain</h1>', 'notes.md': 'Plain.', 'empty/x/.keep': '' });
fs.rmSync(path.join(j.dir, 'empty/x/.keep'));
ok(j, 'plain.html');
out.plain = [there(j.dir), there(NOTES, '2-files'), get(NOTES, '2.md')];

// a job without notes, one that failed, and one they stopped
j = job('No notes', { 'proposal/b.js': 'b' }); ok(j);
out.noNotes = [get(NOTES, '3-files', 'proposal/b.js'), /3-files/.test(get(NOTES, '3.md') || ''), there(j.dir)];
j = job('It breaks', { 'proposal/c.js': 'c' }); j.run.onDone({ ok: false, started: true, why: 'it broke' });
out.failed = [get(NOTES, '4-files', 'proposal/c.js'), there(j.dir)];
j = job('Stopped job', { 'proposal/d.js': 'd', 'notes.md': 'Half way.' }); c.W.stop(j.id);
out.stopped = [get(NOTES, '5-files', 'proposal/d.js'), /^Half way\./.test(get(NOTES, '5.md') || ''), there(j.dir)];

// cut short by a restart; and a folder no job on the list has
j = job('Cut short', { 'proposal/e.js': 'e' });
put(path.join(PAGES, '900', 'f.js'), 'f');
c = app();
out.restart = [get(NOTES, '6-files', 'proposal/e.js'), get(NOTES, '900-files', 'f.js'), fs.readdirSync(PAGES)];

// no more than twenty: the oldest go, the newest and the notes stay
const old = (f, days) => { const t = new Date(Date.now() - days * 864e5); fs.utimesSync(f, t, t); };
for (let i = 100; i < 125; i++) { put(path.join(NOTES, `${i}-files`, 'x.js'), 'x'); old(path.join(NOTES, `${i}-files`), 200 - i); }
put(path.join(NOTES, '100.md'), 'Old notes.');
j = job('One more', { 'proposal/g.js': 'g' }); ok(j);
const dirs = () => fs.readdirSync(NOTES).filter((f) => /-files/.test(f));
out.count = [dirs().length, there(NOTES, `${j.id}-files`, 'proposal/g.js'), there(NOTES, '100-files'), there(NOTES, '1-files'), there(NOTES, '100.md')];

// nor too large together (a file of 301 MB that takes no room to write)
const big = path.join(NOTES, '50-files'); put(path.join(big, 'big.bin'), '');
fs.truncateSync(path.join(big, 'big.bin'), 301 * 1048576); old(big, 300);
for (const f of dirs().slice(0, 5)) if (f !== '50-files') fs.rmSync(path.join(NOTES, f), { recursive: true });
j = job('Last one', { 'proposal/h.js': 'h' }); ok(j);
out.large = [there(big), there(NOTES, `${j.id}-files`, 'proposal/h.js'), dirs().length > 5];
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-job-leaves-")
    try:
        r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120,
                           env={**os.environ, "NOTSKYNET_HOME": home})
    finally:
        shutil.rmtree(home, ignore_errors=True)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test of what a job leaves ran", False, (r.stdout + r.stderr)[-900:])
        return
    check("work a job left in its folder and did not put in is kept beside its notes", o["kept"] == [True, True], str(o["kept"]))
    check("where it went is in the job's notes, under what the job wrote, and told to the mind", o["named"] == [True] * 4, str(o["named"]))
    check("the page folder still goes, and what the display has is not kept twice", o["cleaned"] == [False, True, True, ["patch.diff", "proposal"]], str(o["cleaned"]))
    check("a job that left nothing but its page keeps its notes only, as they were", o["plain"] == [False, False, "Plain."], str(o["plain"]))
    check("a job that wrote no notes gets a line that names the files", o["noNotes"] == ["b", True, False], str(o["noNotes"]))
    check("what a failed or a stopped job left is kept too", o["failed"] == ["c", False] and o["stopped"] == ["d", True, False], str([o["failed"], o["stopped"]]))
    check("so is that of a job cut short by a restart, and of a folder whose job is off the list", o["restart"] == ["e", "f", []], str(o["restart"]))
    check("twenty such folders at most: the oldest go, never a job's notes", o["count"] == [20, True, False, True, True], str(o["count"]))
    check("and not too large together: the oldest go first", o["large"] == [False, True, True], str(o["large"]))
