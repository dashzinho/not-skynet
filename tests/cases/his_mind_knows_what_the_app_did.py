"""Asked for a reminder in twenty minutes, the app set it by itself, and "no, make it forty" was answered with "forty what?": his
mind had never heard of it. What the app does is told with the next request, once; and a reminder is confirmed with its time."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), root = process.argv[1], realNow = Date.now; let shift = 0; Date.now = () => realNow() + shift;
const h = {}, said = [];
const J = { L: { runPy: (run, cb) => cb(null, 'set for 18:20'), ack: (c) => `ack ${c}`, spokenOutput: () => '' }, P: { SHARED_CODE: '' }, brain: { logTurn: () => {} }, log: () => {}, on: (e, f) => { (h[e] = h[e] || []).push(f); },
  say: (t) => said.push(t), sendRequest: () => {} };
require(path.join(root, 'app/core/mind/local-actions.js'))(J);
const next = (text, quiet) => { const r = { text, quiet, prefix: [] }; (h['request:compose'] || []).forEach((f) => f(r)); return r.prefix.join(' '); };
const set = (a, b, text) => J.runLocal({ run: ['remind.py', 'add', 'call Robin', a, b], cat: 'remind' }, text, true);
const out = {};
set('--in', '20m', 'Remind me in 20 minutes to call Robin.');
out.own = next('[Scheduled task: x]'); out.first = next('No, make it forty.'); out.second = next('Thank you.');
set('--in', '1h', 'Remind me in an hour to call Robin.'); shift = 6 * 60e3; out.late = next('Make it forty.');
set('--at', '18:20', 'Remind me at 18:20 to call Robin.');
J.runLocal({ run: ['pcctl.py', 'open', 'x'], cat: 'open' }, 'Open the "lamp" [app].', true); out.other = next('No, the other one.');
out.said = said.slice();
// what the app looks up by itself and takes its time over: one look however often it is asked, a stop or a "wait" is for it, and it is said that he looks
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), W = { cbs: [], said: [], thinking: [], hs: {} };
const K = { L: { runPy: (run, cb) => W.cbs.push(cb), ack: (c, t, tool) => `${c} ${!!tool}`, isQuiet: () => false, spokenOutput: (o) => o }, P: { SHARED_CODE: '', PRESENCE: '/app/presence' }, s: {}, brain: { logTurn: () => {} }, log: () => {}, on: (e, f) => { (W.hs[e] = W.hs[e] || []).push(f); },
  say: (t, o) => { W.said.push(t); W.cuts = o.interrupt; }, setThinking: (v) => W.thinking.push(v), isSpeaking: () => false, sendRequest: () => W.said.push('sent') };
require(path.join(root, 'app/core/mind/local-actions.js'))(K);
const look = () => K.runLocal({ run: ['/app/presence/agenda.py', 'today'], cat: 'agenda', speakOut: true }, "What's on today?", true);
(async () => {
  look(); look(); out.looks = [W.cbs.length, K.localLooking(), W.thinking[0]]; await wait(1700); out.lookLine = W.said.slice(); W.cbs[0](null, 'The choir at four.'); out.cuts = [W.cuts]; out.looked = [W.said.slice(1), K.localLooking(), W.thinking.slice(-1)[0]];
  look(); W.hs.cancelled.forEach((f) => f()); const n = W.said.length; out.stopped = K.localLooking(); W.cbs[1](null, 'The choir at four.'); out.afterStop = W.said.length - n;
  look(); K.dropLooking(true); W.cbs[2](null, 'The choir at four.'); const r = { text: 'No, tomorrow I mean.', prefix: [] }; W.hs['request:compose'].forEach((f) => f(r)); out.dropped = [W.said.length - n, K.localLooking(), r.prefix.join(' ')];
  look(); W.cbs[3](null, 'The choir at four.'); out.cuts.push(W.cuts);
console.log(JSON.stringify(out));
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the script ran", False, r.stderr[-400:]); return
    check("his mind hears once, with the next thing they say, what the app did by itself",
          "Remind me in 20 minutes to call Robin." in o["first"] and "set for 18:20" in o["first"] and o["own"] == "" and o["second"] == "", str(o))
    check("...not minutes later, and never with brackets or quotes of its own", o["late"] == "" and "Open the lamp app." in o["other"], str(o))
    check("a reminder is confirmed with its time as it was understood", o["said"] == ["I'll remind you in 20 minutes.", "I'll remind you in 1 hour.", "I'll remind you at 18:20.", "ack open"], str(o["said"]))
    check("a look of the app's own is one look, is shown, and says what it does when it takes long", o["looks"] == [1, "What's on today?", True] and o["lookLine"] == ["working true"] and o["looked"] == [["The choir at four."], "", False], str(o))
    check("...its answer waits for that line, and comes at once when there was none", o["cuts"] == [False, True], str(o["cuts"]))
    check("...corrected, its answer is not said, and his mind hears what is corrected", o["dropped"][:2] == [0, ""] and "What's on today?" in o["dropped"][2], str(o["dropped"]))
    check("...stopped, its answer is not said", o["stopped"] == "" and o["afterStop"] == 0, str(o))
