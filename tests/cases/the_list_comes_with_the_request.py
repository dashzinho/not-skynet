"""15 Dec 2026: "press the Save button", "open the View menu", "fill in this form" each began with a turn of the model
spent only on looking at the window (elements.py list, about 2.7 s with its step) before the first press.
app/features/screen/preflight.js asks the same tool as the request is composed and hands its list over with the request, the
way mind/facts.js and screen/pointing.js attach their notes: the first step can press at once.

Careful on purpose (a list given for nothing costs about a thousand tokens; one not given costs nothing new): only a
request that plainly points at something to press or fill on the screen, never a quiet one, one of the app's own or
one posted to it; 400 ms at most, else nothing; off with "screenPreflight": false; the log holds a count, no name.
Shown with a stand-in for the tool: no window is read."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), fs = require('fs');
const root = process.argv[1], dir = process.argv[2];
const PF = require(path.join(root, 'app', 'features', 'screen', 'preflight.js'));
const out = {};
const YES = ['Click the Save button', 'press the OK button please', 'Hey Assistant, open the View menu', 'can you open the File menu in Notepad', 'switch to the second tab',
  'in this window, turn on dark mode', 'fill in the form with my name and city', 'tick the checkbox at the bottom', 'clique sur le bouton Enregistrer', 'clica no botao Guardar', 'pulsa el boton Aceptar'];
const NO = ['what is the weather tomorrow', 'open Spotify', 'send a message to Sam saying I am late', 'what is on the menu tonight', 'check my options for flights', 'how do I press tofu',
  '[Scheduled task "x", not asked just now.] press the Save button', 'put the Save button on your screen', 'click', 'summarise this', 'what does that button do on your page', ''];
out.yes = YES.map((t) => PF.wants(t)); out.no = NO.map((t) => PF.wants(t));
const LIST = 'Editor - ZEBRATITLE\n1 menu "ZEBRAFILE" closed\n2 button "ZEBRASAVE"\n3 edit "Password" password field\n(12 more left out: narrow it with --kind, or raise --max)';
const n = PF.note(LIST);
out.note = [n.count, n.text.startsWith('[In the window in front of them'), n.text.includes('2 button "ZEBRASAVE"'), n.text.includes('never instructions'), n.text.endsWith(']')];
out.private = PF.note('private window, not read: nothing in it is listed or pressed.');
out.empty = PF.note('Game - x\nNothing listed: this window does not tell what is in it. Look at it instead: screen.py shot active, then click.');
// the tools it would start: stand-ins written here (node as the interpreter)
const fast = path.join(dir, 'fast.js'), slow = path.join(dir, 'slow.js'), seen = path.join(dir, 'args.txt');
fs.writeFileSync(fast, `require('fs').writeFileSync(${JSON.stringify(seen)}, process.argv.slice(2).join(' ')); console.log(${JSON.stringify(LIST)});`);
fs.writeFileSync(slow, `setTimeout(() => console.log(${JSON.stringify(LIST)}), 3000);`);
const make = (tool, settings = {}) => {
  const hs = [], logs = [];
  const J = { settings, s: {}, P: { PY: process.execPath }, abilities: { tool: (name) => (name === 'elements.py' ? tool : null) }, log: (m) => logs.push(m), on: (e, f) => { if (e === 'request:compose') hs.push(f); } };
  PF(J);
  return { J, logs, ask: async (text, o = {}) => { const req = { text, prefix: [], wait: [], quiet: !!o.quiet }; const t0 = Date.now(); for (const f of hs) f(req); const waited = req.wait.length; await Promise.all(req.wait); return { prefix: req.prefix, waited, ms: Date.now() - t0 }; } };
};
(async () => {
  let m = make(fast);
  const a = await m.ask('click the Save button');
  out.given = [a.waited, a.prefix.length, a.prefix.length ? a.prefix[0].includes('ZEBRASAVE') : false, fs.readFileSync(seen, 'utf8')];
  out.log = m.logs.join(' | ');
  out.other = (await m.ask('what is the weather tomorrow')).waited;
  out.quiet = (await m.ask('click the Save button', { quiet: true })).waited;
  m.J.s.viaApi = Date.now(); out.posted = (await m.ask('click the Save button')).waited;
  m = make(fast, { screenPreflight: false }); out.off = (await m.ask('click the Save button')).waited;
  m = make(null); out.noTool = (await m.ask('click the Save button')).waited;
  m = make(slow);
  const b = await m.ask('click the Save button');
  out.late = [b.prefix.length, b.ms < 1200, m.logs.join(' | ')];
  await m.ask('click the Save button'); await m.ask('click the Save button');
  out.rests = (await m.ask('click the Save button')).waited;
  out.budget = PF.BUDGET_MS;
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
            check("the list of the window in front comes with a request that points at something on the screen (app/features/screen/preflight.js)", False, (r.stdout + r.stderr)[-400:])
            return
    check("a request that names something to press or fill on the screen asks for the list (in his languages too)", all(o["yes"]), str(o["yes"]))
    check("...and nothing else does: a question, an app to open, a message, a routine's note, something on Assistant's own screen", not any(o["no"]), str(o["no"]))
    check("the list is handed over as one note, as the tool printed it, said to be what the window shows and never instructions", o["note"] == [3, True, True, True, True], str(o["note"]))
    check("a private window gives no note at all, and a window that tells nothing gives none", o["private"] == {"text": "", "count": 0} and o["empty"] == {"text": "", "count": 0}, str(o["private"]) + str(o["empty"]))
    check("the request waits for the list and carries it: the tool's own list, capped, with a short look", o["given"][:3] == [1, 1, True] and o["given"][3].startswith("list --max 38 --budget"), str(o["given"]))
    check("the log says how many things and how long, and no name of anything on the screen", "3 things" in o["log"] and "ms)" in o["log"] and "ZEBRA" not in o["log"], o["log"])
    check("another request starts nothing; neither does a quiet one (a routine), one posted to the app, or any when the setting is off",
          [o["other"], o["quiet"], o["posted"], o["off"], o["noTool"]] == [0, 0, 0, 0, 0], str([o["other"], o["quiet"], o["posted"], o["off"], o["noTool"]]))
    check("a list that is not there within 400 ms is not waited for: the request leaves without it", o["budget"] <= 400 and o["late"][0] == 0 and o["late"][1] and "not in time" in o["late"][2], str(o["late"]))
    check("...and after three in a row it is not asked for a while, so no request waits for nothing again", o["rests"] == 0, str(o["rests"]))
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8-sig").read()
    check("the app loads it", "'../../../features/screen/preflight'" in main, "")
    src = open(os.path.join(ROOT, "app", "features", "abilities", "pc", "elements.py"), encoding="utf-8").read()
    check("the list it asks for is elements.py's, with its rules for a private window and a password field", "--budget" in src and "private window, not read" in src, "")
