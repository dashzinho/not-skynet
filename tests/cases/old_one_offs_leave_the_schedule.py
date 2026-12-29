"""15 Dec 2026: an entry of the schedule for one date ("on": "2026-12-06") was still in the file nine days later,
read on every tick: nothing ever took a one-off out once its day had passed. Here: when the schedule loads (and once
a day), entries that are provably for one day long past are taken out of the file and named in the log, once. Nothing
else is touched: not a recurring entry, not one for today or the last days (a missed one is still to be told), not
one whose date cannot be read, and the file keeps its shape. A file that cannot be read is left alone."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), fs = require('fs'), os = require('os');
const root = process.argv[1];
const S = require(path.join(root, 'app/core/engine/run/schedule.js'));
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-oneoff-'));
const now = new Date(2026, 11, 15, 10, 0);
const day = (n) => S.localDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() + n));
const list = [
  { name: 'Old send', at: '10:00', on: day(-9), run: ['{PRODUCT}/app/features/reminders/remind.py', 'list'] },
  { name: 'Old ask', at: '09:00', on: day(-30), prompt: 'Look at the tickets.' },
  { name: 'Yesterday', at: '10:00', on: day(-1), run: ['{PRODUCT}/app/features/reminders/remind.py', 'list'] },
  { name: 'Three days ago', at: '10:00', on: day(-3), prompt: 'x' },
  { name: 'Today', at: '23:00', on: day(0), prompt: 'x' },
  { name: 'Next week', at: '10:00', on: day(7), prompt: 'x' },
  { name: 'Daily', at: ['09:30', '18:30'], days: 'daily', prompt: 'Run the inbox skill.' },
  { name: 'Ended', at: '08:00', days: 'weekdays', until: day(-20), prompt: 'x' },
  { name: 'Odd date', at: '08:00', on: 'last tuesday', prompt: 'x' },
  { name: 'Date and time', at: '08:00', on: day(-9) + 'T08:00', prompt: 'x' },
];
const out = {};
const f = path.join(dir, 'schedule.json');
fs.writeFileSync(f, '\uFEFF' + JSON.stringify(list, null, 2).replace(/\n/g, '\r\n') + '\r\n');
const gone = S.prune(f, now);
const text = fs.readFileSync(f, 'utf8');
out.gone = gone;
out.left = JSON.parse(text.replace(/^\uFEFF/, '')).map((e) => e.name);
out.shape = [/\r\n  \{\r\n    "name"/.test(text), /\r\n$/.test(text), !/[^\r]\n/.test(text), fs.existsSync(f + '.tmp')];
out.readable = S.read(f)[1] === '' && S.read(f)[0].length === 9;
out.again = S.prune(f, now).length;
// one line as it was, a broken file, a missing one, something that is not a list
const f2 = path.join(dir, 'compact.json');
fs.writeFileSync(f2, JSON.stringify(list));
S.prune(f2, now);
out.compact = !/\n/.test(fs.readFileSync(f2, 'utf8')) && JSON.parse(fs.readFileSync(f2, 'utf8')).length === 8;
const f3 = path.join(dir, 'broken.json');
fs.writeFileSync(f3, '[{"name": "Old send", "on": "2020-01-01", ');
const f4 = path.join(dir, 'object.json');
fs.writeFileSync(f4, JSON.stringify({ name: 'Old', on: '2020-01-01' }));
out.safe = [S.prune(f3, now).length, fs.readFileSync(f3, 'utf8').length, S.prune(path.join(dir, 'none.json'), now).length, S.prune(f4, now).length, fs.existsSync(path.join(dir, 'none.json'))];
// the schedule itself: at its first look, and said in the log once
const logs = [], said = [];
const J = { P: { data: (...p) => path.join(dir, 'live', ...p), ROOT: root, BRAIN: dir, CONFIG: dir, STATE: dir, PY: 'python', person: () => ({ him: 'them', his: 'their' }) }, L: { isQuiet: () => false, busyNow: () => '' },
  s: { earState: 'standby' }, log: (m) => logs.push(m), on: () => {}, say: (t) => { said.push(t); return true; }, isMuted: () => false, isSpeaking: () => false, sessionUp: () => false, sessionReady: () => false, sendRequest: () => {} };
fs.mkdirSync(path.join(dir, 'live'));
const stale = new Date(Date.now() - 20 * 86400e3), soon = new Date(Date.now() + 86400e3);
fs.writeFileSync(J.P.data('schedule.json'), JSON.stringify([{ name: 'Long ago', at: '10:00', on: S.localDay(stale), prompt: 'x' }, { name: 'Tomorrow', at: '10:00', on: S.localDay(soon), prompt: 'x' }, { name: 'Daily', at: '04:00', prompt: 'x' }], null, 2));
S(J);
J.schedule.tick(); J.schedule.tick();
out.live = { left: JSON.parse(fs.readFileSync(J.P.data('schedule.json'), 'utf8')).map((e) => e.name), logged: logs.filter((l) => /for a day long past taken out of the file: "Long ago"/.test(l)).length, said: said.length, pending: J.schedule.pending().length };
console.log(JSON.stringify(out));
process.exit(0);
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the schedule runs", False, (r.stderr or r.stdout)[-500:])
        return
    check("entries for one day that is long past are taken out, and named", [g["name"] for g in o["gone"]] == ["Old send", "Old ask"] and all(len(g["on"]) == 10 for g in o["gone"]), str(o["gone"]))
    check("nothing else is: not the last days' (a missed one is still to be told), today's or a later one, a recurring one, or one whose date cannot be read for certain",
          o["left"] == ["Yesterday", "Three days ago", "Today", "Next week", "Daily", "Ended", "Odd date", "Date and time"], str(o["left"]))
    check("the file keeps its shape (indentation, line ends), is written whole, and still reads", o["shape"] == [True, True, True, False] and o["readable"] and o["compact"], str(o["shape"]))
    check("a second look takes nothing more out", o["again"] == 0, str(o["again"]))
    check("a file that cannot be read, is missing or is not a list is left exactly as it is", o["safe"][0] == 0 and o["safe"][1] == 42 and o["safe"][2:] == [0, 0, False], str(o["safe"]))
    lv = o["live"]
    check("the schedule does it at its first look, says so in the log once, and says nothing aloud", lv == {"left": ["Tomorrow", "Daily"], "logged": 1, "said": 0, "pending": 0}, str(lv))
