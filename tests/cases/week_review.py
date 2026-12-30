"""A week of logs read back, for what could be improved:
- the nightly review was read aloud in the middle of the night, and a scheduled check said "Check both.
  Nothing needs you today, so I'm staying silent." out loud: a prompt that says "stay silent" is not silence;
- "assuming we remove the first and the last, how does the monthly rainfall look?" was taken for "hide the page";
- "So in June" and "the graph is like too zoomed in like it's too" were cut off mid-thought;
- answers beside a chart ran to a median of 73 spoken words ("can you repeat that, I wasn't following");
- charts were drawn by hand in SVG, five tries to get one right: the kit had no distinct colours, no stacked bars, no
  average or trend line, no way to cap one outlier;
- the self-test Assistant ran himself ran against the real instance (a guard test left "needs your yes" on the stage);
- two clips saved at once: "could not save a clip"; eight missed scheduled runs counted as eight repairs."""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from blank_pane_noticed import page  # noqa: E402
src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

QUIET = r"""
const hours = +process.argv[1];
Date.prototype.getHours = function () { return hours; };
function make() {
  const h = {}, said = [], logs = [];
  const J = { L: require('./app/core/engine/run/local'), settings: {}, s: { thinking: true, turnOpen: true, lastUserText: '', earState: 'standby' },
    P: { person: () => ({ He: 'They', he: 'they', him: 'them', his: 'their', s: '' }) }, log: (m) => logs.push(m), send: () => {}, setStatus: () => {}, setThinking: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); return true; }, isMuted: () => false, harness: { handleError: () => false }, lastRequest: () => ({}),
    isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null };
  J.L.isQuiet = () => false; J.L.busyNow = () => '';
  require('./app/core/mind/replies')(J);
  const feed = (ev) => (h.harness || []).forEach((f) => f(ev));
  return { J, h, said, logs, feed };
}
const out = {};
// a quiet request with nothing to tell: its narration, its stream and its answer are not spoken; its page is not shown
let A = make();
A.h.request.forEach((f) => f({ text: '[Scheduled task "Library"] ...', quiet: true }));
A.feed({ k: 'text', text: 'New: a mail from the library. Check both.', final: false });
A.feed({ k: 'text', text: 'Nothing needs him', final: false, partial: true, id: 'x' });
A.feed({ k: 'text', text: "Nothing needs him today, so I'm staying silent.", final: true, id: 'x' });
out.nothing = { said: A.said, quietPage: A.J.turn.quiet(), logged: A.logs.some((l) => /kept quiet \(scheduled\)/.test(l)) };
// a quiet request with something to tell: said by day; at night kept, for the queue
let B = make();
B.h.request.forEach((f) => f({ text: '[Scheduled task "Library"] ...', quiet: true }));
B.feed({ k: 'text', text: 'TELL: Your library book is at the front desk, collect it by Thursday.', final: true });
const req = { text: 'what time is it', prefix: [] };
(B.h['request:compose'] || []).forEach((f) => f(req));
out.tell = { said: B.said, quietPage: B.J.turn.quiet(), prefix: req.prefix.join(' '), kept: B.J.turn.takeKept().join(' ') };
// an ordinary request is spoken as before
let C = make();
C.h.request.forEach((f) => f({ text: 'how are you' }));
C.feed({ k: 'text', text: "I'm well, thanks.", final: true });
out.normal = C.said;
console.log(JSON.stringify(out)); setTimeout(() => process.exit(0), 20);
"""

INTENTS = r"""
const I = require('./app/core/mind/intents.js');
const hide = (t) => { const r = I.localIntent(t); return !!(r && r.display === 'hide'); };
console.log(JSON.stringify({
  not: ['But, okay, now, assuming we remove like first and last, like those very dry weeks, how does the month spanning rainfall look like?',
        "I can't close it.", 'Yes, like you should take note on this, like you need to close everything when you restart them.',
        'Yes, you have my approval to force close this chord and open it again through the settings on Tornado.',
        'you can remove it from the cart', 'Add the blue kettle to the cart again and then remove it', 'Mute the tv and then close it', 'Take the milk out of the list, just remove it',
        'Remove that from my calendar', 'remove that from my calendar before Friday', 'remove it from the cart there', 'remove it from the list on the screen'].map(hide),
  yes: ['close it', 'Close the window.', 'Yeah, go ahead and close it, Assistant.', 'Okay, so can you close the tab now, like the Assistant app that you open? Close it, please.',
        'remove it', 'close that', 'clear the screen', 'take away the chart', 'remove the matches of this, please', 'remove it from the screen', 'Drop the chart, remove it from your display please', 'hide it from here', 'clear it out of my way', 'remove that from my sight', 'remove the chart from the left'].map(hide),
}));
setTimeout(() => process.exit(0), 20);
"""

SHORT = r"""
const P = require('./app/features/voice/phrasing.js');
const long = 'Comparing April to August of each year, the garden drinks about 200 more litres a week now. That is roughly 1,000 in 2025 against 1,200 in 2026. It is mostly the long dry spells. Tomatoes, beans and pumpkins account for most of the rise, then the lawn, roses and herbs. The old hedge fell away and a few other beds shrank, which softened the increase. Overall it looks like a garden that grew. Want me to break it down by quarter?';
const q = 'Overall, why has my watering increased from 2025 to 2026?';
const w = (s) => s.split(/\s+/).length;
const page = P.shorten(long, q, 1400, { page: true });
console.log(JSON.stringify({ none: w(P.shorten(long, q, 1400)), page: w(page), question: page.endsWith('quarter?'), explain: w(P.shorten(long, 'explain why my watering went up', 1400, { page: true })),
  fits: P.fits(P.sentences(long), q, 1400, { page: true }) < P.fits(P.sentences(long), q, 1400) }));
"""

# the assistant's side of the screen, told of the terminal in hand: typed in a while ago, and printing ever since
TYPED = r"""
const heard = {}, J = { P: require('./app/core/engine/settings/paths.js'), hasRole: () => true, log() {}, onConnect() {}, on() {}, route() {}, sendTo() {}, onMessage: (t, f) => { heard[t] = f; } };
require('./app/features/screen/skynet.js')(J); const stage = { role: 'stage' }, at = Date.now() - 600e3, seen = [];
heard.screenstate({ terminals: [{ name: 'web' }] }, stage);
for (const [line, typed] of [['one', at], ['two', at], ['three', at + 500e3]]) { heard.screenlines({ lines: [line], typed }, stage); seen.push([J.terminal.lines(1)[0], J.terminal.activeAt() - at]); }
console.log(JSON.stringify(seen)); process.exit(0);
"""
MISFIT = r"""
async function test() {
  await stage('full', 'long.html', '<h1>Long</h1>', 1); await from('full', { t: 'ready' }); await from('full', { t: 'misfit', tall: 3, wide: 0, zoom: .5 });
  out.told = told('stagemisfit'); out.scrolls = F.Page.docs[0].includes('html.k-overflows{overflow-y:auto!important');
}
"""


def node(js, *args):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stdout + r.stderr)[-500:]


def run(check):
    day, err = node(QUIET, "12")
    if not day:
        check("the quiet scheduled-task logic loads", False, err); return
    check("a scheduled task with nothing to tell says nothing at all: not its narration, not its stream, not \"I'm staying silent\", and its page is not put up",
          day["nothing"]["said"] == [] and day["nothing"]["quietPage"] is True and day["nothing"]["logged"], str(day["nothing"]))
    check("...one whose answer begins with TELL: is said, by day, and its page shown",
          day["tell"]["said"] == ["Your library book is at the front desk, collect it by Thursday."] and day["tell"]["quietPage"] is False and day["tell"]["prefix"] == "", str(day["tell"]))
    check("...an ordinary request is spoken as before", day["normal"] == ["I'm well, thanks."], str(day["normal"]))
    night, err = node(QUIET, "3")
    if night:
        check("in the middle of the night even a TELL: is not said: it is kept, for a pause",
              night["tell"]["said"] == [] and "library book" in night["tell"]["kept"] and night["tell"]["prefix"] == "" and night["nothing"]["said"] == [], str(night["tell"]))
    sch = src("app", "core", "engine", "run", "schedule.js")
    check("the schedule sends its requests as quiet ones, telling the mind about TELL:", "{ quiet: true }" in sch and "begins with TELL:" in sch, "")
    req = src("app", "core", "mind", "requests.js")
    check("a quiet request says no \"working on it\" lines", "if (!opts.quiet && !opts.noWait) slowTimer" in req and "quiet: !!req.quiet" in req, "")

    it, err = node(INTENTS)
    if not it:
        check("the intents load", False, err); return
    check("a question, a can't, a rule for later or an approval or something taken out of a cart, a list or a calendar is not \"hide the page\" (such a question about a chart was never answered)",
          it["not"] == [False] * 12, str(it["not"]))
    check("...real \"close it\" commands still close it", it["yes"] == [True] * 15, str(it["yes"]))

    ls = src("app", "features", "ears", "listener.py")
    i, j = ls.index("import re\n# Words a sentence"), ls.index("STOP_RE = re.compile")
    ns = {}
    exec(ls[i:j], ns)
    tl = ns["turn_limit"]
    check("\"So in June\" and a sentence ending on \"too\" wait for him to finish; a short complete question still does not",
          tl("So in June", 2.0) >= 3.0 and tl("The graph is like too zoomed in like it's too", 2.0) >= 3.0 and tl("What time is it?", 2.0) < 1.0
          and tl("Do the Daily Briefing", 2.0) < 3.0, "")

    sh, err = node(SHORT)
    if sh:
        check("beside a page the spoken answer is the headline (60 words, not 120), and keeps its closing question; \"explain\" is still told in full",
              sh["page"] <= 60 < sh["none"] and sh["question"] and sh["explain"] == sh["none"] and sh["fits"], str(sh))

    kit = src("app", "features", "screen", "web", "kit.js")
    a, b = kit.index("  // ---------- chart helpers (pure) ----------"), kit.index("  // ---------- end of chart helpers ----------")
    js = kit[a:b] + r"""
const s = [{ values: [100, 200, 300] }, { values: [50, null, 25] }];
const tr = trendOf([1000, 1100, 1200, 1300]);
console.log(JSON.stringify({ totals: stackTotals(s, 3), slope: Math.round(tr.slope), first: Math.round(tr.at(0)), capped: capped([1500, 9000, 900], 3000), avg: average([1, 2, null, 3]) }));"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8")
    try:
        k = json.loads(r.stdout.strip())
    except Exception:
        check("the chart helpers load", False, r.stderr[-300:]); k = None
    if k:
        check("stacked bars add up their columns, the trend is a straight line through the points, one outlier is cut at the cap",
              k == {"totals": [150, 200, 325], "slope": 100, "first": 1000, "capped": [1500, 3000, 900], "avg": 2}, str(k))
    check("several series each get their own colour (not shades of one blue), and the chart options are there: stack, cap, avg, trend",
          "const CAT = [" in kit and "CAT[i % CAT.length]" in kit and "yes(d.stack)" in kit and "num(d.cap)" in kit and "yes(d.avg)" in kit and "yes(d.trend)" in kit
          and ".charts {" in src("app", "features", "screen", "web", "kit.css"), "")
    ins = src("starter", "brain", "instructions.md")
    # (14 Dec 2026: the chart options are in the page kit he reads before a first page; "never by hand" stays in what he always reads)
    check("his instructions: the chart options, and never a chart drawn by hand",
          'data-stack="true"' in src("docs", "screen-kit.md") and "{PRODUCT}/docs/screen-kit.md" in ins and "never draw one yourself in SVG" in ins and "never draw one yourself in SVG" in src("docs", "screen-kit.md"), "")

    st = src("tests", "selftest.py")
    check("the self-test always runs in a throwaway home, even when Assistant runs it himself (his processes carry his real NOTSKYNET_HOME)",
          'os.environ.pop(_k, None)' in st and "NOTSKYNET_SELFTEST_HOME" in st and st.index('os.environ.pop(_k, None)') < st.index("tempfile.mkdtemp"), "")
    # (15 Dec 2026: this looked for "with PRUNE_LOCK:" and for an except clause with its twelve spaces of indentation.
    # The pruning is run instead: two at once, and with a clip in the list that is already gone.)
    import glob as _glob, tempfile as _tempfile, threading as _threading, time as _time
    import listener as _L
    _keep = _L.CLIPS, _L._prune, _glob.glob
    try:
        with _tempfile.TemporaryDirectory() as _d:
            _L.CLIPS = _d
            for _i in range(6):
                for _ext in (".wav", ".json"):
                    open(os.path.join(_d, f"c{_i}-ok{_ext}"), "w").close()
                os.utime(os.path.join(_d, f"c{_i}-ok.wav"), (1000 + _i, 1000 + _i))
            _glob.glob = lambda pat: _keep[2](pat) + [os.path.join(_d, "gone-ok.wav")]      # (another pruning deleted it a moment ago)
            _err = ""
            try:
                _L.prune_clips(keep_ok=3, keep_other=3)
            except Exception as _e:
                _err = repr(_e)
            _glob.glob = _keep[2]
            _left = sorted(f for f in os.listdir(_d))
            check("a clip already gone is no error when clips are pruned, and the oldest go with their notes",
                  not _err and _left == [f"c{i}-ok{e}" for i in (3, 4, 5) for e in (".json", ".wav")], f"{_err} {_left}")
            _in, _most = [0], [0]

            def _slow(*a):
                _in[0] += 1; _most[0] = max(_most[0], _in[0]); _time.sleep(0.05); _in[0] -= 1
            _L._prune = _slow
            _ts = [_threading.Thread(target=_L.prune_clips) for _ in range(4)]
            [t.start() for t in _ts]; [t.join(5) for t in _ts]
            check("...and clips are pruned one at a time", _most[0] == 1, str(_most[0]))
    finally:
        _L.CLIPS, _L._prune, _glob.glob = _keep
    check("requests for the mind missed while Assistant was off are one log line, never one repair each", "missedQuiet.push(" in sch and "missed while not running:" in sch, "")
    seen, err = node(TYPED)
    check("terminal output does not count as him working, only typing does (a dev server printing all day must not keep Assistant from going idle)",
          seen == [["one", 0], ["two", 0], ["three", 500000]], str(seen or err))
    br = src("starter", "brain", "skills", "arrival-briefing", "SKILL.md")
    check("the briefing is gathered by a background helper, so its mail and calendar never sit in the conversation; follow-ups read its notes",
          "How to run it: in a helper" in br and "briefing-notes.md" in br and br.index("How to run it") < br.index("## Gather"), "")
    check("the health report judges echo only on stretches long enough for the canceller to adapt (four seconds)", "over >= 15 and s >= 4" in src("app", "core", "evolve", "selfreport.py"), "")
    kit2, disp = src("app", "features", "screen", "web", "kit.js"), src("app", "features", "screen", "display.js")
    fit, err = page(MISFIT)
    fit = fit or {"told": err, "scrolls": False}
    check("a page is scaled on what is really drawn, in width as well as height (a hand-made chart wider than the pane was cut off)",
          "function extent()" in kit2 and "e.right <= innerWidth + 3" in kit2 and "svg, img, canvas, table, pre" in kit2, "")
    check("a page too long for the pane is never cut: it is shown at a readable size and scrolls",
          "k-overflows" in kit2 and fit["scrolls"], "")
    check("a page that did not fit is logged and told to the mind with the next request, so the next one fits first try",
          "t: 'misfit'" in kit2 and fit["told"] == [{"t": "stagemisfit", "pane": "full", "id": "long.html", "tall": 3, "wide": 0, "zoom": 0.5}] and "J.onMessage('stagemisfit'" in disp and "Your last page did not fit their screen" in disp, str(fit["told"]))
    check("a docked app that will not go small enough is said, not left sticking out in silence", "layout.sticks" in src("app", "features", "abilities", "pc", "dock.py"), "")
    sk = src("starter", "brain", "skills", "self-improve", "SKILL.md")
    check("his self-review never adds a mishearing rule for an ordinary word on its own (\"delivery\" became \"daily brief\" everywhere)", "ordinary word on its own" in sk, "")
