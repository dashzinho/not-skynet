"""30 Dec 2026: a watch on a score. After a muted evening every score that had been overtaken was read out in a row; a line was
said aloud while the same line was being typed to the phone; and the watch was checked for a day after the match had
ended, to end with "it did not happen". Now the newest state takes the place of the older one, a line on its way to the
phone is not said as well (and not lost when it does not get there), and a repeating watch ends when its command says
so (--done), or without a word. Results that piled up are not all read out either: the newest two are said, all of them are
shown, and the others are still there when they ask. All made up."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path'), fs = require('fs'), { mock } = require('node:test'), root = process.argv[1], cp = require('child_process');
mock.timers.enable({ apis: ['setInterval', 'setTimeout', 'Date'], now: new Date(2026, 11, 15, 14, 0).getTime() });
let ticks = ''; cp.execFile = (exe, a, o, cb) => cb(null, ticks);
const P = require(path.join(root, 'app/core/engine/settings/paths')), out = {};
fs.mkdirSync(path.dirname(P.data('watches.json')), { recursive: true }); fs.writeFileSync(P.data('watches.json'), '[{"name": "x"}]');
const soon = async () => { for (let i = 0; i < 9; i++) await Promise.resolve(); };
function world() {
  try { fs.rmSync(P.data('watch-untold.json')); } catch {}
  const w = { said: [], shown: [], sent: [], here: true, muted: false };
  w.J = { P, L: { isQuiet: () => false, busyNow: () => '' }, s: { earState: 'standby' }, settings: {}, log() {}, on() {}, emit: (e, x) => { if (e === 'reply') w.shown.push(x.text); }, isMuted: () => w.muted, isSpeaking: () => false,
    say: (t) => { w.said.push(t); return true; }, present: () => w.here, phoneAvailable: () => !w.here, notifyPhone: (t) => new Promise((ok, no) => w.sent.push({ t, ok, no })) };
  require(path.join(root, 'app/features/presence/watch.js'))(w.J);
  w.tick = (...l) => { ticks = l.map((o) => JSON.stringify(o)).join('\n'); w.J.watch.tick(); ticks = ''; }; return w;
}
const line = (name, say, more) => ({ name, say, kind: 'command', repeat: true, ...more });
(async () => {
  let w = world(); w.muted = true;
  w.tick(line('Reds v Blues', 'One nil.'), line('the temperature', 'Nine degrees.')); w.tick(line('Reds v Blues', 'Two nil.')); w.tick(line('Reds v Blues', 'Full time: two one.'));
  w.tick(line('new scans', 'a.pdf is there.', { kind: 'file-appears' }), line('new scans', 'b.pdf is there.', { kind: 'file-appears' }));
  w.tick(line('one', 'Said once.', { repeat: undefined }), line('one', 'Said once more.', { repeat: undefined }));
  w.muted = false; w.tick(); out.latest = w.said;
  // on its way to the phone when they come back: not said, nor shown, unless it does not arrive
  const fly = async (end, muted) => { const w = world(); w.here = false; w.tick(line('Reds v Blues', 'One nil.')); mock.timers.tick(61e3); w.tick(); w.here = true; w.muted = !!muted; w.tick(line('the bell', 'Somebody rang.'));
    const during = [w.sent.length, w.said.join(' '), w.shown.join(' ')]; end(w.sent[0]); await soon(); w.muted = false; w.tick(); return [...during, w.said.join(' ')]; };
  out.arrives = await fly((s) => s.ok(true)); out.refused = await fly((s) => s.ok(false)); out.breaks = await fly((s) => s.no(new Error('x'))); out.muted = await fly((s) => s.ok(true), true);
  // away, and it changes every half a minute: the phone still hears of it
  w = world(); w.here = false; for (let i = 0; i < 20; i++) { w.tick(line('the price', `Price ${i}.`)); mock.timers.tick(30e3); w.sent.forEach((s) => s.ok(true)); await soon(); }
  out.fast = w.sent.length;
  // six results of four watches at once: two said and a count, all on one page, the four not said still theirs to ask for
  const six = (over) => { const w = world(); w.pages = []; w.J.showNow = (n, h) => w.pages.push([n, h]); w.J.screenSeen = () => true; Object.assign(w.J, over); w.muted = true;
    w.tick(line('Reds v Blues', 'Reds one nil.'), line('Oslo v Bergen', 'Oslo two nil.'), line('scans', 'a.pdf is there.', { kind: 'file-appears' }), line('scans', 'b <b>.pdf is there.', { kind: 'file-appears' }));
    w.tick(line('the bell', 'Somebody rang.', { repeat: undefined }), line('the oven', 'The oven is warm', { repeat: undefined })); return w; };
  w = six(); w.J.announce('Drink water', 'reminder', { phone: true }); w.tick(line('the door', 'Shall I open the door?')); w.muted = false; w.tick(); w.tick();
  out.pile = [w.said, w.pages.length, (w.pages[0][1].match(/<li>/g) || []).length, /^<!--assistant-inert-->/.test(w.pages[0][1]) && w.pages[0][1].includes('b &lt;b&gt;.pdf'), w.J.watch.pending(), w.J.watch.left(), w.J.watch.left(true).length];
  mock.timers.tick(20 * 60e3);
  { const J = { ...w.J }; require(path.join(root, 'app/features/presence/watch.js'))(J); out.restarted = [J.watch.left(), J.watch.left(true).length]; }     // (a restart does not bring them up either)
  out.asked = [w.J.watch.take(true), w.J.watch.left(true).length];
  w = six(); w.muted = false; w.tick(); mock.timers.tick(25 * 3600e3); out.nextDay = w.J.watch.left(true).length;
  // a word in passing does not make them news again; a plain question does
  { const w = six(), on = {}; w.J.on = (e, f) => { (on[e] = on[e] || []).push(f); }; w.J.route = () => {}; w.J.L = { ...require(path.join(root, 'app/core/engine/run/local.js')), ...w.J.L }; require(path.join(root, 'app/core/mind/tray.js'))(w.J); w.muted = false; w.tick();
    const ask = (text) => { (on['request:compose'] || []).forEach((f) => f({ text, prefix: [] })); return [w.J.tray.list().length, w.J.watch.left(true).length]; };
    out.passing = [ask('Is the parcel still waiting at the post office?'), ask('What else is there?')]; }
  w = six({ screenSeen: () => false }); w.muted = false; w.tick(); out.unseen = [w.said.length, w.pages.length];
  w = six(); w.J.watch.take(true); w.said.length = 0; w.tick(line('Reds v Blues', 'Two nil.'), line('the bell', 'Somebody rang.'), line('the oven', 'The oven is warm.')); w.muted = false; w.tick(); out.three = [w.said.length, w.pages.length];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e).slice(0, 700) })); process.exit(0); });
"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONUTF8="1", PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60, env=env)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            o = {"error": (r.stderr or r.stdout)[-600:]}
        if o.get("error"):
            check("the watches run", False, o["error"]); return
        check("of a state that is read again only the newest is told; separate events, and one-off watches, are all told",
              o["latest"] == ["Nine degrees.", "Full time: two one.", "a.pdf is there.", "b.pdf is there.", "Said once.", "Said once more."], str(o["latest"]))
        check("a line on its way to the phone is not said as well when they come back; the others are", o["arrives"] == [1, "Somebody rang.", "", "Somebody rang."], str(o["arrives"]))
        check("...nor shown, when they are muted", o["muted"][:3] == [1, "", "Somebody rang."] and "One nil" not in o["muted"][3], str(o["muted"]))
        check("...and is said after all when the note did not go through, or broke", all("One nil." in o[k][3] and "One nil." not in o[k][1] for k in ("refused", "breaks")), str((o["refused"], o["breaks"])))

        check("a state that changes every half a minute reaches the phone of somebody who is away", o["fast"] >= 5, str(o["fast"]))

        check("six results at once: the newest two are said with a count, all six are on one page, and what is no watch's, or asks something, is said as ever",
              o["pile"][0] == ["Somebody rang. The oven is warm. And 4 more, on your screen.", "Drink water", "Shall I open the door?"] and o["pile"][1:4] == [1, 6, True], str(o["pile"]))
        check("...the four not said do not come up again by themselves, after a restart either, and are told, with their time, when they ask",
              o["pile"][4:] == [[], [], 4] and o["restarted"] == [[], 4] and len(o["asked"][0]) == 4 and o["asked"][0][0].startswith("At 14:") and o["asked"][1] == 0 and o["nextDay"] == 0, str((o["pile"][4:], o["restarted"], o["asked"], o["nextDay"])))
        check("...a request that only holds the word waiting does not bring them back, one that asks what else there is does", o["passing"] == [[0, 4], [1, 0]], str(o["passing"]))
        check("...with no screen to see, or three of them, each is said", o["unseen"] == [6, 0] and o["three"] == [3, 0], str((o["unseen"], o["three"])))

        tool = os.path.join(ROOT, "app", "features", "presence", "watch.py")
        py = lambda *a: subprocess.run([sys.executable, tool, *a], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        f = os.path.join(home, "brain", "tracking", "watches.json"); score = os.path.join(home, "score.txt").replace("\\", "/")
        read = lambda: json.load(open(f, encoding="utf-8"))
        put = lambda x: open(score, "w", encoding="utf-8").write(x)

        def tick(**more):
            json.dump([{**w, "last": 0, **more} for w in read()], open(f, "w", encoding="utf-8"))
            p = py("tick"); return [json.loads(x) for x in p.stdout.splitlines() if x.strip()]
        json.dump([], open(f, "w")); put("Reds 0, Blues 0")
        add = lambda name, *a: py("add", name, "command", f'cat "{score}"', *a)
        a = add("the match", "changes", "--say", "{out}", "--repeat", "--done", "full time")
        b = add("a goal", "contains", "Reds 1", "--say", "A goal!", "--repeat", "--done", "full time")
        check("a repeating watch takes the words that end it", a.returncode == 0 and 'until it says "full time"' in a.stdout and b.returncode == 0 and all("seen" not in w for w in read()), a.stdout + b.stdout + a.stderr[-300:])
        put("Reds 1, Blues 0"); one = tick()
        check("it tells what it is for, says that it repeats, and stays", sorted(x["say"] for x in one) == ["A goal!", "Reds 1, Blues 0"] and all(x["repeat"] for x in one) and len(read()) == 2 and all("seen" not in w for w in read()), str(one))
        put("Full time: Reds 1, Blues 0\nthanks for watching"); two = tick()
        check("the end is told once more, also where it was true before, and the watch is gone", sorted(x["say"] for x in two) == ["A goal: Full time: Reds 1, Blues 0.", "Full time: Reds 1, Blues 0"] and read() == [], str(two))
        no = [add("late", "changes", "--repeat", "--done", "full time"), add("once", "changes", "--done", "full time"), py("add", "f", "file-appears", score + "x", "--repeat", "--done", "x")]
        check("one that is over already, or would end by itself, is not set, with the reason", [p.returncode for p in no] == [1, 1, 1] and "over already" in no[0].stdout and "repeating command" in no[1].stdout + no[2].stdout and read() == [], str([p.stdout for p in no]))
        add("the match", "changes", "--repeat"); add("the parcel", "changes"); add("a third goal", "contains", "Reds 3", "--repeat"); put("Reds 2, Blues 0"); tick()
        add("the parcel", "changes")
        end = tick(until=time.time() - 1)
        check("a repeating watch that told something ends without a word; one that never came true says so", sorted(x.get("expired", "") for x in end) == ["a third goal", "the parcel"] and read() == [], str(end))
