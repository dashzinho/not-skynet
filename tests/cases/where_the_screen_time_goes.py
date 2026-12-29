"""15 Dec 2026: what a request cost on their screen could not be read anywhere: the line of a request
(app/core/mind/timing.js, logs/turns.jsonl) had its tool calls, not how many of them pressed or typed, nor how many steps a
batch made; and the same tasks could not be asked twice the same way. Now the screen tools write their own clocks
(app/features/abilities/pc/steplog.py, logs/screen-steps.jsonl: numbers and kinds only), the line of a request counts its screen
calls and steps, and tests/live/screenbench.js asks ten harmless tasks of a muted Assistant with somebody at the PC.

Here: the counting, with made-up events and lines; and the parts of the benchmark that need no Assistant (it is never
started by a test: it refuses without --attended)."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const root = process.argv[1], dir = process.argv[2];
const out = {};
const bus = new EventEmitter();
const J = { P: { data: (...p) => path.join(dir, ...p) }, s: { lastUserText: '' }, log: () => {}, on: (e, fn) => bus.on(e, fn), emit: (e, ...a) => bus.emit(e, ...a), isMuted: () => true, sessionReady: () => true, harness: { id: 'claude-code' } };
fs.mkdirSync(path.join(dir, 'logs'), { recursive: true });
const T = require(path.join(root, 'app', 'core', 'mind', 'timing.js'));
T(J);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const lines = () => fs.readFileSync(J.timing.file, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
const ask = (text) => { J.s.lastUserText = text; J.s.viaTap = Date.now(); J.emit('request:compose', { text, prefix: [], wait: [] }); J.emit('request', { text, raw: text }); J.emit('harness', { k: 'user', text }); };
const tool = (command) => J.emit('harness', { k: 'tool', name: 'Bash', input: { command }, id: String(Math.random()) });
const STEPS = path.join(dir, 'logs', 'screen-steps.jsonl');
const step = (o) => fs.appendFileSync(STEPS, JSON.stringify({ t: Date.now() / 1000, ok: true, ...o }) + '\n');
(async () => {
  out.is = ['python "C:/x/app/features/abilities/pc/elements.py" press "ZEBRA"', "python C:/x/elements.py do \"press 'a'; type 'b'\"", 'python screen.py click 10 20', 'python "C:/x/typetext.py" type "hello"', 'python screen.py key ctrl+s']
    .map((c) => T.isScreen({ input: { command: c } }));
  out.isNot = ['python elements.py list', 'python screen.py shot active', 'python screen.py changed', 'python typetext.py where', 'dir', 'python pcctl.py volume up'].map((c) => T.isScreen({ input: { command: c } })).concat([T.isScreen({ input: {} }), T.isScreen(null)]);
  step({ tool: 'press', kind: 'press', posted_ms: 5 });                       // before the request: not its
  await wait(700);
  ask('save the ZEBRAFILE and close it');
  await wait(20);
  tool('python elements.py list');
  tool("python elements.py do \"press 'ZEBRAMENU'; press 'Save as'; type 'ZEBRATEXT'\"");
  for (const k of ['press', 'press', 'type']) step({ tool: 'do', kind: k, posted_ms: 9, settled_ms: 120, step: 1 });
  step({ tool: 'do', kind: 'batch', steps: 3, run: 3, failed: 0, not_run: 0 });
  tool('python screen.py click 10 20'); step({ tool: 'click', kind: 'click', posted_ms: 400 });
  J.emit('harness', { k: 'usage', tokens: 100 });
  await wait(20);
  J.emit('harness', { k: 'end' });
  out.line = lines().slice(-1)[0];
  out.file = fs.readFileSync(J.timing.file, 'utf8');
  ask('what is the capital of ZEBRALAND'); J.emit('harness', { k: 'usage', tokens: 100 }); J.emit('harness', { k: 'end' });
  out.plain = lines().slice(-1)[0];
  ask('press it'); tool('python elements.py press 3'); J.emit('harness', { k: 'end' });
  out.refused = lines().slice(-1)[0];                                         // (the tool wrote nothing: refused)
  out.none = T.screenSteps(path.join(dir, 'nope.jsonl'), 0, Date.now());

  // ---- the benchmark's parts ----
  const B = require(path.join(root, 'tests', 'live', 'screenbench.js'));
  out.gate = [B.gate([]), B.gate(['--only', '2']), B.gate(['--attended']), B.gate(['--dry'])].map((x) => (x ? 'refused' : 'ok'));
  out.gateSays = B.gate([]);
  const fx = B.fixtures();
  out.fx = [path.dirname(fx) === path.resolve(os.tmpdir()), fs.readdirSync(fx).sort(), fs.readFileSync(path.join(fx, 'bench-note.txt'), 'utf8')];
  const form = fs.readFileSync(path.join(fx, 'form.html'), 'utf8');
  out.form = [(form.match(/<input type="text"/g) || []).length, (form.match(/type="checkbox"/g) || []).length, /https?:|<script|action=|type="submit"|<button/i.test(form)];
  const tasks = B.tasks(fx);
  out.tasks = tasks.map((t) => t.text);
  out.checks = [tasks[2].check([]), tasks[0].check(['Untitled - Notepad']), tasks[0].check(['Other']), tasks[0].check(null), tasks[3].check([]), tasks[9].check(['Mail']), tasks[9].check(['x - Notepad'])];
  fs.renameSync(path.join(fx, 'bench-note.txt'), path.join(fx, 'bench-renamed.txt'));
  out.renamed = tasks[2].check([]);
  out.pick = [B.pick(tasks, '').length, B.pick(tasks, '2,5').map((t) => t.n), B.pick(tasks, '99')];
  out.work = [B.screenWork([{ tool: 'do', kind: 'press' }, { tool: 'do', kind: 'type' }, { tool: 'do', kind: 'batch' }, { tool: 'click', kind: 'click' }]), B.screenWork([])];
  out.table = B.table([{ n: 1, text: 'x', line: { end_ms: 5400, steps: 3, tools: 2, screen: 1, screen_steps: 4 }, done: true }, { n: 2, text: 'y', line: null, done: null, note: 'no line' }]).join('\n');
  out.cleaned = [B.cleanup(fx), fs.existsSync(fx), B.cleanup(dir), fs.existsSync(dir), B.cleanup(os.tmpdir()), B.cleanup('')];
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["node", "-e", JS, ROOT, d], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("a request's line counts its screen calls and steps, and there is an attended screen benchmark (app/core/mind/timing.js, tests/live/screenbench.js)", False, (r.stdout + r.stderr)[-500:])
            return
    check("a tool call that presses, clicks or types on their screen is known by its tool and verb", all(o["is"]), str(o["is"]))
    check("...a look (a list, a screenshot, `changed`) and any other command are not counted", not any(o["isNot"]), str(o["isNot"]))
    L = o["line"]
    check("the line of a request says how many of its tool calls worked the screen, and how many steps those made (a batch is one call, several steps)",
          L.get("tools") == 3 and L.get("screen") == 2 and L.get("screen_steps") == 4, str({k: L.get(k) for k in ("tools", "screen", "screen_steps")}))
    check("...still not a word of what was asked or pressed", "ZEBRA" not in o["file"] and "Save as" not in o["file"], o["file"][-200:])
    check("a request that did not touch the screen has neither field", "screen" not in o["plain"] and "screen_steps" not in o["plain"], str(o["plain"]))
    check("a screen call whose tool wrote no clocks (refused) is counted as a call, its steps unknown", o["refused"].get("screen") == 1 and o["refused"].get("screen_steps") is None and o["none"] is None, str(o["refused"]))

    check("the benchmark refuses to start without --attended (only --dry, which sends and makes nothing, needs nobody)", o["gate"] == ["refused", "refused", "ok", "ok"] and "--attended" in o["gateSays"], str(o["gate"]))
    check("its fixtures are made in a fresh folder under the system's temp folder: a local page and an empty text file", o["fx"] == [True, ["bench-note.txt", "board.html", "board2.html", "form.html"], ""], str(o["fx"]))
    check("the page has three fields and a checkbox, no network and nothing to submit", o["form"] == [3, 1, False], str(o["form"]))
    t = o["tasks"]
    check("ten plain tasks, the first five and the last: Notepad and a sentence, Calculator's Scientific mode, a file renamed in File Explorer, a menu's first item, the local form filled, the windows closed",
          len(t) == 10 and "Notepad" in t[0] and "Scientific" in t[1] and "rename" in t[2] and "bench-renamed.txt" in t[2] and "menu" in t[3] and "first item" in t[3]
          and "form.html" in t[4] and "Do not submit" in t[4] and "without saving" in t[9], str(t)[:400])
    check("none of them asks for anything that needs a yes (a tap can never give one)",
          not any(w in " ".join(t).lower() for w in ("send", "delete", "buy", "pay ", "install", "format menu", "submit the", "shut down", "password")), "")
    check("a task is checked by a file's name or a window's title only, and says so when that tells nothing",
          o["checks"] == [False, True, False, None, None, True, False] and o["renamed"] is True, str(o["checks"]) + str(o["renamed"]))
    check("--only picks tasks by number", o["pick"] == [10, [2, 5], None], str(o["pick"]))
    check("screen calls and steps are counted from the tools' own log when it is there", o["work"] == [{"calls": 2, "steps": 3}, None], str(o["work"]))
    check("the table shows seconds, steps, tool calls, screen calls and steps, and whether it was done", all(x in o["table"] for x in ("seconds", "screen calls", "screen steps", "5.4", "yes", "n/a")), o["table"])
    check("it removes the folder it made, and no other folder", o["cleaned"] == [True, False, False, True, False, False], str(o["cleaned"]))
    src = open(os.path.join(ROOT, "tests", "live", "screenbench.js"), encoding="utf-8").read()
    check("it runs only against a muted Assistant, as a tap (never a spoken word), connected as the orb",
          "fs.existsSync(MUTED)" in src and "hello.muted !== true" in src and "{ t: 'stageask'" in src and "role=orb" in src, "")
    check("before the first task: five seconds counted down, and how to take control back", "s = 5; s >= 1" in src and "takes control back" in src and "Escape twice" in src, "")
    check("the token is never printed, and it closes no window itself", "console.log(ep" not in src and "ok.token" not in src and "taskkill" not in src and "Stop-Process" not in src and ".CloseMainWindow" not in src, "")
    self_test = open(os.path.join(ROOT, "tests", "selftest.py"), encoding="utf-8").read()
    check("it is not part of the self-test", "screenbench" not in self_test, "")
