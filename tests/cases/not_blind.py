"""24 Nov 2026: "Assistant is a bit fucked: he was trying to fix himself and got some issues."
- Five messages approved the day before never went out, nor the nightly review, nor the cart check: the schedule file
  had been saved with a byte-order mark, the scheduler could not read it and said nothing for a whole day. And a
  message at ten o'clock was a request "for when he is idle, within two hours".
- The helper started to fix that was killed a minute later by a session refresh; for twenty minutes it was still
  "working" and he was told "it's running tests now". "You can't just be running blindly."
- A merge that failed its self-test was undone with a hard reset, wiping what had been edited meanwhile.
"""
import json, os, subprocess, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

SCHED = r"""const fs = require('fs'), path = require('path'), D = process.argv[1], PY = process.argv[2];
const said = [], sent = [], logs = [], hooks = {};
const J = { P: { data: (f) => path.join(D, f), PY, ROOT: D, BRAIN: D, CONFIG: D, STATE: D, person: () => ({ his: 'their' }) },
  on: (e, f) => { hooks[e] = f; }, log: (m) => logs.push(m), L: { busyNow: () => 'full screen in a game', isQuiet: () => false }, s: { thinking: false, earState: 'standby' },
  say: (t) => { said.push(t); return false; }, isSpeaking: () => false, sessionUp: () => false, sessionReady: () => false, sendRequest: (t) => sent.push(t),
  healer: { incident: () => 0 } };
const S = require('./app/core/engine/run/schedule.js'); S(J);
const now = new Date(), p2 = (n) => String(n).padStart(2, '0'), hm = (d) => `${p2(d.getHours())}:${p2(d.getMinutes())}`;
const out = {};
const marker = path.join(D, 'ran.txt');
fs.writeFileSync(path.join(D, 'touch.py'), 'import sys\nopen(sys.argv[1], "w").write("x")\n');      // (the schedule runs his own tools only: a file of the product)
// 1. a file with a byte-order mark, an exact action due now, with no session, in a game
const late = new Date(now.getTime() - 3 * 3600e3);
const list = [{ name: 'Exact now', at: hm(now), on: S.localDay(now), run: ['{PRODUCT}/touch.py', marker] },
  { name: 'A request', at: hm(now), days: 'daily', prompt: 'do it' }];
if (now.getHours() >= 4) list.push({ name: 'Exact missed', at: hm(late), on: S.localDay(now), run: ['-c', 'pass'] },
  { name: 'Added too late', at: hm(new Date(now.getTime() - 4 * 3600e3)), on: S.localDay(now), run: ['-c', 'pass'] });      // (last looked at after its start, inside its window: it was not there)
fs.writeFileSync(path.join(D, 'schedule.json'), '\uFEFF' + JSON.stringify(list));
fs.writeFileSync(path.join(D, 'schedule-state.json'), JSON.stringify({ '#alive': Date.now() - 4 * 3600e3, 'Old entry|10:00|daily@2020-01-01': 'run' }));
J.schedule.tick();
setTimeout(() => {
  out.ran = fs.existsSync(marker);
  out.requestHeld = sent.length === 0;
  J.schedule.tick();
  out.onceOnly = logs.filter((l) => /scheduled \(exact\): Exact now/.test(l)).length === 1;
  out.missedChecked = now.getHours() >= 4;
  out.addedLate = J.schedule.pending().some((l) => /Added too late/.test(l));
  out.missed = J.schedule.pending().some((l) => /missed "Exact missed"/.test(l));
  const req = { text: 'hello', prefix: [] }; if (hooks['request:compose']) hooks['request:compose'](req);
  out.beside = req.prefix.join(' '); out.note = J.schedule.take().join(' ');
  // 2. a file that cannot be read is said, once
  fs.writeFileSync(path.join(D, 'schedule.json'), '[{"name": ');
  J.schedule.tick(); J.schedule.tick();
  out.unreadable = J.schedule.pending().filter((l) => /cannot be read/.test(l)).length;
  out.other = S.dueToday({ name: 'x', at: '10:00', on: '1999-01-01', run: ['a'] }, now);
  // pure pieces: a window that crosses midnight, a day Assistant was off, two entries with one name, the tool's own reason
  const at = new Date(2026, 10, 26, 0, 5);
  const occ = S.occurrences({ name: 'Late', at: '23:50', on: '2026-11-25', run: ['a'] }, at);
  out.midnight = occ.length === 1 && occ[0].start < at.getTime() && at.getTime() < occ[0].end && occ[0].day === '2026-11-25';
  const off = S.occurrences({ name: 'Day off', at: '10:00', on: '2026-11-25', run: ['a'] }, new Date(2026, 10, 26, 8, 0));
  out.dayOff = off.length === 1 && off[0].end < new Date(2026, 10, 26, 8, 0).getTime();
  out.keys = S.occurrences({ name: 'Msg', at: '10:00', run: ['a'] }, at)[0].key !== S.occurrences({ name: 'Msg', at: '10:05', run: ['a'] }, at)[0].key;
  out.reason = S.reasonOf('{"ok": false, "error": "outside the approved window: nothing sent"}', 'x.py:3: DeprecationWarning: old\n  import x', new Error('exit 1'));
  out.pruned = !('Old entry|10:00|daily@2020-01-01' in JSON.parse(fs.readFileSync(path.join(D, 'schedule-state.json'), 'utf8')));
  out.queued = typeof J.schedule.queued === 'function';
  console.log(JSON.stringify(out)); process.exit(0);
}, 2500);"""

HELP = r"""const fs = require('fs'), path = require('path'), D = process.argv[1];
const hooks = {}, logs = [];
const sub = path.join(D, 'sess', 'subagents'); fs.mkdirSync(sub, { recursive: true });
fs.writeFileSync(path.join(sub, 'agent-abc.meta.json'), JSON.stringify({ description: 'Fix the timed sends', requestShape: 'background' }));
fs.writeFileSync(path.join(sub, 'agent-abc.jsonl'), JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { content: [{ type: 'tool_use', id: 't1', name: 'Bash', input: { command: 'pytest', description: 'Run the tests' } }] } }) + '\n');
const J = { P: { data: (f) => path.join(D, f), ROOT: 'C:\\J', fwd: (p) => String(p).split(path.sep).join('/') }, L: { statusOf: () => '' },
  on: (e, f) => { (hooks[e] = hooks[e] || []).push(f); }, emit: () => {}, log: (m) => logs.push(m) };
let sess = { transcript: () => path.join(D, 'sess.jsonl') };
Object.defineProperty(J, 'harness', { get: () => sess, configurable: true });
require('./app/core/mind/helpers.js')(J);
J.helpers.scan();
const out = { active: J.helpers.active().length };
let req = { text: 'how is it going', prefix: [] }; hooks['request:compose'].forEach((f) => f(req)); out.working = req.prefix.join(' ');
const F = path.join(sub, 'agent-abc.jsonl');
const line = (content, stop) => JSON.stringify({ type: 'assistant', timestamp: new Date().toISOString(), message: { content, stop_reason: stop } }) + '\n';
fs.appendFileSync(F, line([{ type: 'text', text: 'Let me check the logs first.' }], 'tool_use')); J.helpers.scan();
out.talk = J.helpers.active().length;                      // still working: that was not its last word
const age = (min) => { const t = new Date(Date.now() - min * 60e3); fs.utimesSync(F, t, t); J.helpers.scan(); return J.helpers.list()[0].state; };
out.aged = [age(6), age(6), age(40)];                      // quiet, still quiet, then stopped (it used to stay quiet for six hours)
out.activeAfterStop = J.helpers.active().length;
fs.appendFileSync(F, line([{ type: 'tool_use', id: 't2', name: 'Bash', input: { command: 'x', description: 'Back at it' } }], 'tool_use')); J.helpers.scan();
out.revived = J.helpers.list()[0].state;
// a second helper that finished just before the session went: finished, not cut off
fs.writeFileSync(path.join(sub, 'agent-fin.meta.json'), JSON.stringify({ description: 'Count the tests' }));
fs.writeFileSync(path.join(sub, 'agent-fin.jsonl'), line([{ type: 'text', text: 'All 40 tests pass.' }], 'end_turn'));
sess = null;                                               // (the session is already let go when the event comes)
hooks['session:lost'].forEach((f) => f());
out.finished = (J.helpers.list().find((h) => h.id === 'fin') || {}).state;
out.afterLost = J.helpers.active().length; out.say = J.helpers.say();
req = { text: 'still not done?', prefix: [] }; hooks['request:compose'].forEach((f) => f(req)); out.lost = req.prefix.join(' ');
req = { text: 'ok', prefix: [] }; hooks['request:compose'].forEach((f) => f(req)); out.again = req.prefix.join(' ');
out.file = JSON.parse(fs.readFileSync(path.join(D, 'helpers.json'), 'utf8')).helpers[0];
console.log(JSON.stringify(out)); process.exit(0);"""


def node(js, *args):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), r.stderr
    except Exception:
        return None, (r.stdout + r.stderr)[-400:]


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-sched-")
    o, err = node(SCHED, d, PY)
    if not o:
        check("the scheduler loads", False, err); return
    check("a schedule file saved with a byte-order mark is read, and an action at an exact time runs by itself: no session, no model, in a game",
          o["ran"] is True, str(o))
    check("...once, while a request for the mind still waits for a free moment", o["onceOnly"] and o["requestHeld"], str(o))
    if o["missedChecked"]:
        check("an exact action whose time passed is not run late: he is told it was missed, from the queue and not beside his next request",
              o["missed"] and "missed" in o["note"] and "missed" not in o["beside"], str(o))
        check("...but not of one written after its own time while the app was looking", o["addedLate"] is False, str(o))
    check("a schedule file that cannot be read is said, once, not swallowed for a day", o["unreadable"] == 1, str(o))
    check("an entry for one date does nothing on another day", o["other"] is None, str(o))
    check("a window that crosses midnight is still open after it, and a message due on a day Assistant was off is found the next day (to be told as missed)",
          o["midnight"] and o["dayOff"], str(o))
    check("two entries with one name are two entries; the reason for a failure is the tool's own, not a warning beside it; old state is forgotten",
          o["keys"] and "outside the approved window" in o["reason"] and o["pruned"] and o["queued"], str(o))

    d2 = tempfile.mkdtemp(prefix="assistant-help-")
    h, err = node(HELP, d2)
    if not h:
        check("the helpers module loads", False, err); return
    check("a working helper is named to the mind with its id and the way to look inside it",
          h["active"] == 1 and "(id abc)" in h["working"] and "helperctl.py show" in h["working"] and "never guess" in h["working"], h["working"])
    check("a helper ends with the session that started it: it is no longer called working",
          h["afterLost"] == 0 and "cut off" in h["say"] and "not finished" in h["say"], h["say"])
    check("a line a helper says between two steps is not its end; a quiet one becomes stopped after 25 minutes and no longer blocks anything; writing again brings it back",
          h["talk"] == 1 and h["aged"] == ["quiet", "quiet", "stopped"] and h["activeAfterStop"] == 0 and h["revived"] == "working", str(h))
    check("a helper that had just finished when the session went is finished, not \"cut off\"", h["finished"] == "done" and "Count the tests" not in h["lost"], str(h["finished"]) + " | " + h["lost"])
    check("...and the mind is told so with his next request, once", "NOT finished" in h["lost"] and "Fix the timed sends" in h["lost"] and h["again"] == "", h["lost"] + " | " + h["again"])
    check("the helper's transcript is kept in the record, for a look inside", str(h["file"].get("file", "")).endswith("agent-abc.jsonl") and h["file"].get("ended") == "session", str(h["file"]))
    r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "mind", "helperctl.py"), "show", "timed"], capture_output=True, text=True, encoding="utf-8",
                       env=dict(os.environ, NOTSKYNET_HOME=d2, NOTSKYNET_STATE=d2), timeout=60)
    mem = src("app", "core", "memory", "record", "index.js")
    check("no session is refreshed while one of its helpers works (the refresh killed the fix a minute in)",
          "J.sessionReady() && J.idle() && !helping()" in mem and "!J.idle() || helping()" in mem, "")
    ctl = src("app", "core", "mind", "helperctl.py")
    check("helperctl shows a helper's last steps with what each returned, and how to stop or steer it",
          "no result yet: this step is still running" in ctl and "TaskStop" in ctl and "SendMessage" in ctl, r.stdout[-200:] + r.stderr[-200:])
    ins = src("starter", "brain", "instructions.md")
    check("his instructions: never run a helper blind; exact times go in the schedule as actions, written without a byte-order mark",
          "Never run a helper blind" in ins and "helperctl.py show" in ins and '"run"' in ins and "byte-order mark" in ins, "")
    fg = src("app", "core", "evolve", "fixguard.py")
    check("a failed merge is undone without losing what was edited meanwhile (put aside, then brought back)",
          fg.index('"stash", "push", "--include-untracked"') < fg.index('git("reset", "--hard", before)') < fg.index('"stash", "pop"')
          and "conflict markers" in fg and "NOT UNDONE" in fg, "")
