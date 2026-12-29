"""26 Dec 2026: "I've asked him to do some stuff and I have 0 clue what he is doing." A clean-up of many minutes held the
conversation; "what's the status?" got "Noted", and the screen said "Running a command". Now a long command goes on in
the background by itself (Claude Code moves it after BASH_MAX_TIMEOUT_MS), it is one of the things he says are running,
and the step in progress is told in its own words."""
import datetime, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path'), root = process.argv[1], out = {};
const L = require(path.join(root, 'app/core/engine/run/local.js')), P = require(path.join(root, 'app/core/engine/settings/paths.js')), { StreamMapper } = require(path.join(root, 'app/features/models/claude-code/stream.js'));
const st = (subtype, o) => ({ type: 'system', subtype, ...o }), m = new StreamMapper();
const start = (id, what, type = 'local_bash') => st('task_started', { task_id: id, description: what, task_type: type, is_backgrounded: false }), up = (id, patch) => st('task_updated', { task_id: id, patch });
const evs = [start('a', 'Clear old files'), up('a', { is_backgrounded: true }), up('a', { is_backgrounded: true })].flatMap((x) => m.feed(x));
out.moved = evs;
out.quick = [start('b', 'List a folder'), up('b', { status: 'completed' })].flatMap((x) => m.feed(x));
out.agent = [start('c', 'Look into it', 'local_agent'), up('c', { is_backgrounded: true })].flatMap((x) => m.feed(x));
const hs = {}, J = { L, P, s: {}, log: () => {}, on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).forEach((f) => f(a)), turn: { currentTool: () => null }, sessionLogDir: () => null, harness: null };
require(path.join(root, 'app/core/mind/helpers.js'))(J);
const H = J.helpers; out.idle = H.say();
evs.forEach((e) => J.emit('harness', e)); H.scan();
out.running = [H.active().length, H.say()];
J.turn.currentTool = () => ({ name: 'Bash', input: { command: 'x', description: 'Compare the two folders.' }, at: Date.now() - 125e3 });
out.both = H.say(); J.turn.currentTool = () => null;
out.end = m.feed(up('a', { status: 'completed' })); out.end.forEach((e) => J.emit('harness', e));
out.after = [H.active().length, H.say()];
J.emit('harness', { k: 'task', id: 'd', what: 'Copy the album', state: 'working' }); J.emit('harness', { k: 'tool', name: 'TaskStop', input: { task_id: 'd' } }); J.emit('harness', { k: 'task', id: 'd', state: 'stopped' });
out.stopped = [H.active().length, H.say()];
J.emit('harness', { k: 'task', id: 'e', what: 'Move the photos', state: 'working' }); J.emit('session:lost');
out.lost = [H.active().length, /move the photos was cut off/.test(H.say())];
const yes = ["so what's the status of what you're doing", 'what are you doing', 'wtf are you doing', 'what the hell are you doing', 'ok what are you up to', 'how far are you', "what's taking so long", 'what are you doing right now', 'where are you at'];
const no = ['what are you doing tomorrow', "what's the status of my order", 'where are you from', 'how far is Larkhaven', 'what is the status of the game', 'what are you doing with my files'];
const n = (k) => { const r = { text: 'hello', prefix: [] }; for (let i = 0; i < k; i++) J.emit('harness', { k: 'task', id: `n${Math.random()}`, what: 'Sort a folder', state: 'working' }); J.emit('request:compose', r); return r.prefix.join(' '); };
out.many = n(4).includes('the most at once');
out.words = [yes.filter((t) => !(L.localIntent(t) || {}).helpers), no.filter((t) => (L.localIntent(t) || {}).helpers)];
out.step = [L.statusOf('PowerShell', { command: 'x', description: 'Clear the download cache' }), L.statusOf('Bash', { command: 'x' })];
console.log(JSON.stringify(out)); process.exit(0);"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-at-")
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=60, env=dict(os.environ, NOTSKYNET_HOME=home, PYTHONUTF8="1"))
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stdout + r.stderr)[-700:]); return
    check("a command that went on in the background is told once, by its name; a quick one and a helper are not", o["moved"] == [{"k": "task", "id": "a", "what": "Clear old files", "state": "working"}] and o["quick"] == [] and o["agent"] == [], str(o["moved"]))
    check("...and it is one of the things running, said by name", "Nothing" in o["idle"] and o["running"][0] == 1 and "clear old files" in o["running"][1], str(o["running"]))
    check("asked in the middle of a step, he says that step, for how long, and what else runs", o["both"].startswith("Right now: compare the two folders, 2 minutes so far.") and "clear old files" in o["both"], o["both"])
    check("when it is done it is no longer running, and said as finished", o["end"][0]["state"] == "done" and o["after"][0] == 0 and "finished" in o["after"][1], str(o["after"]))
    check("one he stopped is said as stopped by him, one that went with its session as cut off", o["stopped"][0] == 0 and "I stopped the copy the album" in o["stopped"][1] and o["lost"] == [0, True], str(o["stopped"] + o["lost"]))
    check("commands in the background take no helper's place", o["many"] is False)
    check("asked the way people ask, and only then", o["words"] == [[], []], str(o["words"]))
    check("the step on the screen is in his own words, where he gave them", o["step"] == ["Clear the download cache", "Running a command"], str(o["step"]))
    # ---- long work is not his: after a few steps it is sent to a helper ----
    now = datetime.datetime.now(datetime.timezone.utc)
    def hook(steps, secs, asked="sort out my old photos", tool="Bash", **more):
        at = (now - datetime.timedelta(seconds=secs)).isoformat().replace("+00:00", "Z"); f = os.path.join(home, "talk.jsonl")
        rows = [{"type": "user", "timestamp": at, "message": {"content": asked}}]
        for i in range(steps):
            rows += [{"type": "assistant", "timestamp": at, "message": {"content": [{"type": "tool_use", "id": f"t{i}", "name": "Bash", "input": {}}]}},
                     {"type": "user", "timestamp": at, "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": "ok"}]}}]
        with open(f, "w", encoding="utf-8") as h:
            h.write("\n".join(json.dumps(x) for x in rows))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "models", "claude-code", "foreground.py")], input=json.dumps({"tool_name": tool, "tool_input": {"command": "x"}, "transcript_path": f, **more}), capture_output=True,
                           text=True, encoding="utf-8", timeout=30, env=dict(os.environ, ASSISTANT="1"))
        return "hand the rest over" in r.stdout
    check("a fifth step after fifteen seconds is sent to a helper, whatever the tool", hook(5, 40) and hook(9, 200, tool="mcp__shop__search"))
    check("...not a short answer, and not a quick one of many steps", not hook(4, 40) and not hook(8, 5))
    check("...not inside the helper itself, nor where nobody waits, nor the call that hands it over", not hook(9, 90, agent_id="a1") and not hook(9, 90, "[Scheduled task \"night\"] go") and not hook(9, 90, "<task-notification>done") and not hook(9, 90, tool="Agent"))
    ix = open(os.path.join(ROOT, "app", "features", "models", "claude-code", "index.js"), encoding="utf-8").read()
    check("the conversation's session moves a long command after fifteen seconds, a run beside it does not", ix.count("BASH_MAX_TIMEOUT_MS = '15000'") == 1 and ix.index("BASH_MAX_TIMEOUT_MS") > ix.index("if (streaming()) {"))
