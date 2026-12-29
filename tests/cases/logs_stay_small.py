"""15 Dec 2026, a week of logs: state/logs/chatterbox.log had grown to 2.9 MB, nearly all of it the progress bars the
natural voice's libraries draw for every line it makes, and nothing ever cut it; assistant.log was only looked at when
the app started, so an app that runs for weeks grows it without end. Now the natural voice's progress bars are off,
what it still writes goes through a writer that starts a new file at 1 MB and keeps the one before, and assistant.log is
turned over at its 2 MB while the app runs, the old one kept as before (the nightly review reads both)."""
import ast, json, os, subprocess, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), fs = require('fs');
const root = process.argv[1];
const P = require(path.join(root, 'app', 'core', 'engine', 'settings', 'paths.js'));
const C = require(path.join(root, 'app', 'core', 'engine', 'run', 'context.js'));
(async () => {
  const J = C.create({ logLimit: 20000 });
  const line = 'x'.repeat(90);
  for (let i = 0; i < 1000; i++) J.log(`${i} ${line}`);
  await J.logFlush();
  const out = { size: fs.statSync(P.LOG).size, old: fs.existsSync(P.LOG_OLD) ? fs.statSync(P.LOG_OLD).size : -1 };
  const now = fs.readFileSync(P.LOG, 'utf8').split('\n').filter(Boolean), old = fs.readFileSync(P.LOG_OLD, 'utf8').split('\n').filter(Boolean);
  out.dayFirst = /--- day \d{4}-\d\d-\d\d/.test(now[0] || '');
  out.last = / 999 x/.test(now[now.length - 1] || '');
  // nothing lost between the file before and this one, and in order
  const n = (l) => Number((/^\S+ (\d+) x/.exec(l) || [])[1]);
  const a = old.map(n).filter((x) => !Number.isNaN(x)), b = now.map(n).filter((x) => !Number.isNaN(x));
  out.joined = a.length > 0 && b.length > 0 && a[a.length - 1] + 1 === b[0] && b.every((x, i) => i === 0 || x === b[i - 1] + 1);
  out.default = C.LOG_LIMIT;
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        o = None
        check("the app's log is written with a limit of the test's own", False, (r.stderr or r.stdout)[-400:])
    if o:
        check("assistant.log is turned over while the app runs: after a thousand lines it is still under its limit",
              0 < o["size"] <= 20000 + 200, str(o))
        check("...the lines before are kept in assistant.old.log (one generation), none lost between the two, in order",
              0 < o["old"] <= 20000 + 200 and o["joined"] and o["last"], str(o))
        check("...and the new file begins with the day, so each of its lines can still be dated for certain", o["dayFirst"], str(o))
        check("the limit is the one it had at start (2 MB)", o["default"] == 2000000, str(o["default"]))

    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    keep = [n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == "SmallLog"]
    if not keep:
        check("what the natural voice writes goes through a writer that keeps its file small", False, "no SmallLog in tts_daemon.py")
        return
    ns = {"os": os, "threading": threading, "re": __import__("re")}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), ns)
    tmp = tempfile.mkdtemp(prefix="assistant-logs-")
    f = os.path.join(tmp, "chatterbox.log")
    log = ns["SmallLog"](f, limit=5000)
    for i in range(2000):
        log.write(f"line {i}: something the natural voice said about itself\n")
    size, old = os.path.getsize(f), os.path.join(tmp, "chatterbox.old.log")
    check("chatterbox.log stays under its limit however much is written (2000 lines, limit 5000 bytes)", 0 < size <= 5000, str(size))
    check("...with the file before it kept, and only that one", os.path.exists(old) and os.path.getsize(old) <= 5000
          and sorted(os.listdir(tmp)) == ["chatterbox.log", "chatterbox.old.log"], str(os.listdir(tmp)))
    check("...the newest line is the last one written", open(f, encoding="utf-8").read().strip().endswith("line 1999: something the natural voice said about itself"), "")
    n = os.path.getsize(f)
    log.write("Sampling:  45%|####5     | 450/1000 [00:01<00:02, 250.11it/s]\r")
    log.write("Fetching 12 files: 100%|##########| 12/12 [00:00<00:00, 6001.87it/s]\n")
    check("a progress bar that still comes is not written", os.path.getsize(f) == n, open(f, encoding="utf-8").read()[-200:])
    log.write("RuntimeError: CUDA out of memory\n")
    check("...an error is", "CUDA out of memory" in open(f, encoding="utf-8").read(), "")
    check("its real limit is 1 MB", "CB_LOG_MAX = 1000000" in src, "")
    wk = open(os.path.join(ROOT, "app", "features", "voice", "engines", "chatterbox_worker.py"), encoding="utf-8").read()
    check("the natural voice is started with its libraries' progress bars off",
          '"TQDM_DISABLE": "1"' in src and '"HF_HUB_DISABLE_PROGRESS_BARS": "1"' in src and "TQDM_DISABLE" in wk, "")
    check("...and its errors still reach the log (its error output is read, not thrown away)", "stderr=subprocess.PIPE" in src and "CB_LOG.write" in src, "")
