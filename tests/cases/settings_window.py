"""25 Dec 2026: "the settings tab need an entirely full rework". Settings is one window on the brain's screen
(app/features/screen/os/web/settings.js), and every way in leads to it: "open your settings" said aloud, the tray, the small
light's menu and a double click on it, --open and a second start. The brain is brought up for it where it was put away,
and where it was switched off too, for this once: the saved choice stays off (26 Dec 2026, review: every way in, a
double click on the small light among them, had written it to on). The window says the way back, and has the word that
does it. No small browser window is started for it any more.
Stand-ins and made-up names only: no window, no browser, no assistant is started."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

# the app's side: screen/desktop.js on a stand-in, with the brain's screen shown, put away, switched off, and still starting
DESK = r"""
const ROOT = process.argv[1], cp = require('child_process'), started = [], later = [];
cp.spawn = (exe, args) => { started.push([String(exe).split(/[\\/]/).pop(), ...args.map(String)].join(' ')); return { unref() {} }; };
cp.execFile = () => {};
let clock = Date.now(); Date.now = () => clock;
global.setInterval = () => ({ unref() {} }); global.setTimeout = (f, ms) => { const t = { f, ms, unref() {} }; later.push(t); return t; }; global.clearTimeout = (t) => { if (t) t.dead = true; };
const roles = new Set(['stage']), sent = [], asked = [], handled = [], settings = { stage: true, popups: true }; let answers = [];
const J = new Proxy({ settings, L: { recentActivity: () => [], isQuiet: () => false }, P: { DESKTOP: 'd', PRESENCE: 'r', REMINDERS: 'r', RUNS: 'r', EVOLVE: 'r', PY: 'py', PYW: 'pyw', data: (...a) => a.join('/') }, bootAt: 0, s: {}, ear: {}, clients: new Set(),
  hasRole: (r) => roles.has(r), hasMain: () => false, sendTo: (r, m) => sent.push([r, m.t, m.show]), healer: { resting: () => false, incident() {} }, onConnect() {}, abilities: { tool: () => null }, log() {}, emit() {},
  url: (p) => 'http://127.0.0.1:1' + p, handle: (m) => { handled.push([m.t, m.key, m.value]); if (m.key === 'stage') { settings.stage = m.value; J.stage.show(m.value); } },
  skynet: { ask: async (m) => { asked.push(m); return answers.length ? answers.shift() : { ok: true }; } } },
  { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/desktop.js')(J);
const rest = () => new Promise((r) => setImmediate(r)), wins = () => sent.filter(([r, t]) => r === 'stage' && t !== 'state').map(([, t, s]) => (t === 'stagewin' ? `${t} ${s}` : t));
const go = async () => { sent.length = asked.length = handled.length = started.length = later.length = 0; const said = J.openSettings(); await rest(); return { said, wins: wins(), asked: asked.slice(), handled: handled.slice(), started: started.slice() }; };
const again = () => later.filter((t) => t.ms === 2000 && !t.dead).map((t) => t.f);
(async () => {
  const out = {};
  out.shown = await go();
  J.stage.show(false); out.hidden = await go();
  settings.stage = false; J.stage.show(false); roles.delete('stage'); out.off = await go(); out.offNow = [settings.stage, J.stage.once()];
  // it is up for this once: the screen that connects is not told to quit; put away again, it ends, as a brain that is switched off does
  roles.add('stage'); sent.length = 0; J.stage.show(true); out.once = wins(); sent.length = 0; J.stage.show(false); out.away = [wins(), J.stage.once(), settings.stage];
  settings.stage = true; J.stage.show(true);
  // a screen that is neither off nor put away, and not there (it fell, it is still starting): started
  roles.delete('stage'); out.gone = await go(); roles.add('stage');
  // a screen that is still starting does not answer yet: it is asked again until it does
  answers = [null, null]; out.slow = await go(); out.waits = again().length;
  again()[0](); await rest(); out.second = [asked.length, again().length]; again()[1](); await rest(); out.third = [asked.length, again().length];
  // asked twice while the screen does not answer: one question waits, not two; and after twenty seconds it is given up
  answers = [null, null, null, null]; await go(); const first = again().length; J.openSettings(); await rest(); out.twice = [first, again().length];
  clock += 21000; again().pop()(); await rest(); out.givenUp = again().length - out.twice[1];
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""

# what is said aloud: mind/intents.js finds it, mind/local-actions.js does it and says where the settings are
SAID = r"""
const ROOT = process.argv[1], I = require(ROOT + '/app/core/mind/intents.js'), find = I.localIntent || I, out = { said: {} };
let up = '', said = [];
const J = { L: {}, P: {}, brain: { logTurn() {} }, log() {}, on() {}, abilities: { tool: () => null }, say: (t) => said.push(t), openSettings: () => up };
require(ROOT + '/app/core/mind/local-actions.js')(J);
out.found = ['open settings', 'open your settings', 'show me your settings', 'open the assistant app', 'settings', 'what are your settings like for the voice'].map((q) => find(q));
for (up of ['', 'hidden', 'off']) { said = []; for (let i = 0; i < 8; i++) J.runLocal({ settings: true }, 'open your settings'); out.said[up || 'shown'] = [...new Set(said)].sort(); }
const shows = []; let once = true; J.settings = { stage: false }; J.stage = { show: (on) => shows.push(on), once: () => once };
said = []; J.runLocal({ stage: false }, 'give me the screen back'); out.back = [shows.slice(), said.filter((t) => /off in settings/.test(t))];
once = false; said = []; J.runLocal({ stage: false }, 'give me the screen back'); out.offStill = said.slice();
console.log(JSON.stringify(out)); process.exit(0);
"""

# the brain's screen: told to, it opens the window, and says the way back when it came up for it
PAGE = r"""
const text = (e) => e.textContent.replace(/\s+/g, ' ').trim(), W = () => ids.wins.children.find((e) => e.all().some((x) => x.classList.contains('parts')));
const done = (n) => sent.filter((m) => m.t === 'screendone' && m.n === n).map((m) => m.ok), opened = () => sent.filter((m) => m.t === 'settingsopen').length;
out.before = !!W();
await app({ t: 'screen', n: 7, do: 'settings', raised: '' }); out.open = [!!W(), text(W().all().find((e) => e.tagName === 'H1')), done(7), opened()];
out.plain = text(W()).includes('give me the screen back');
const way = () => W().all().find((e) => e.classList.contains('way'));
await app({ t: 'screen', n: 8, do: 'settings', raised: 'hidden' }); out.hidden = [ids.wins.children.length, text(way()), done(8), opened(), way().classList.contains('line')];
await app({ t: 'screen', n: 9, do: 'settings', raised: 'off' }); out.off = text(way());
const n0 = sent.length; way().all().find((e) => e.tagName === 'BUTTON' && text(e) === 'Put it away again').onclick({}); await rest(); out.put = sent.slice(n0).filter((m) => m.t === 'setting').map((m) => [m.key, m.value]);
await app({ t: 'screen', n: 10, do: 'settings', raised: 'something else' }); out.other = [text(W()).includes('something else'), done(10)];
"""


def node(js):
    r = subprocess.run(["node", "-e", js, ROOT.replace("\\", "/")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except (ValueError, IndexError):
        return None, (r.stderr or r.stdout)[-500:]


def run(check):
    rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

    o, err = node(SAID)
    if not o:
        check("what is said about settings is understood", False, err); return
    check("\"open your settings\" (and \"open the assistant app\") opens them; a question about them goes to the mind", all(x == {"settings": True} for x in o["found"][:5]) and o["found"][5] is None, str(o["found"]))
    said = o["said"]
    check("it says they are open, and the way back when the brain came up for it", 0 < len(said["shown"]) <= 2 and set(said["shown"]) <= {"Here are my settings.", "Settings are open."}
          and said["hidden"] == ["Settings are open, on the brain. Say give me the screen back when you are done."]
          and said["off"] == ["Settings are open. The brain is up for them only: say give me the screen back when you are done."], str(said))
    check("\"give me the screen back\" is taken while a brain that is switched off is up for this once", o["back"] == [[False], []] and o["offStill"] == ["My screen is off in settings."], str((o["back"], o["offStill"])))

    d, err = node(DESK)
    if not d:
        check("the app opens Settings on the brain's screen", False, err); return
    ask = lambda x: [(m.get("do"), m.get("raised")) for m in x["asked"]]
    check("with the brain showing, the screen is told to open Settings and nothing else moves", d["shown"]["said"] == "" and ask(d["shown"]) == [("settings", "")] and d["shown"]["wins"] == [] and d["shown"]["handled"] == [], str(d["shown"]))
    check("a brain that was put away is brought up first, and the screen is told so", d["hidden"]["said"] == "hidden" and d["hidden"]["wins"] == ["stagewin true"] and ask(d["hidden"]) == [("settings", "hidden")] and d["hidden"]["handled"] == [], str(d["hidden"]))
    check("a brain that was switched off is brought up for this once: the screen is started and told so, and the saved choice is not touched",
          d["off"]["said"] == "off" and d["off"]["handled"] == [] and d["offNow"] == [False, True] and ask(d["off"]) == [("settings", "off")] and any("stage.pyw" in s for s in d["off"]["started"]), str(d["off"]))
    check("...up for this once, it is shown and not told to quit; put away again, it ends and the once is over", d["once"] == ["stagewin true"] and d["away"] == [["stagequit"], False, False], str((d["once"], d["away"])))
    check("a screen that is not there, though neither off nor put away, is started", d["gone"]["said"] == "" and any("stage.pyw" in s for s in d["gone"]["started"]), str(d["gone"]))
    check("asked twice, one question waits for the screen, not two; after twenty seconds it is given up", d["twice"] == [d["twice"][0], d["twice"][0]] and d["givenUp"] == 0, str((d["twice"], d["givenUp"])))
    every = [s for x in (d["shown"], d["hidden"], d["off"], d["gone"], d["slow"]) for s in x["started"]]
    check("no browser window is started for settings any more", not any("--app=" in s or "/settings" in s or "msedge" in s or "chrome" in s for s in every), str(every))
    check("a screen that is still starting is asked again until it answers, and then no more", (d["waits"], d["second"], d["third"]) == (1, [2, 2], [3, 2]), str((d["waits"], d["second"], d["third"])))

    p, err = page(PAGE)
    if not p:
        check("the brain's screen opens Settings when the assistant says so", False, err); return
    check("told by the assistant, the brain's screen opens the Settings window and answers that it did", p["before"] is False and p["open"] == [True, "Settings", [True], 1] and p["plain"] is False, str(p))
    check("brought up for it, the window says the way back as a line of its own, with the word that does it",
          p["hidden"] == [1, "The brain came up for this. Put it away again, or say \u201cgive me the screen back\u201d.", [True], 1, True]
          and p["off"] == "The brain is switched off, and is up for this only. Put it away again, or switch on \u201cShow the brain\u201d under This PC to keep it." and p["put"] == [["putaway", None]], str(p))
    check("only those two words are taken: anything else is not shown", p["other"] == [False, [True]], str(p["other"]))

    desk, disp, main, tray, orb, his, app, skynet = (rd("app", "features", "screen", "desktop.js"), rd("app", "features", "screen", "display.js"), rd("app", "core", "engine", "run", "main.js"), rd("app", "features", "screen", "tray.pyw"), rd("app", "features", "screen", "orb.pyw"),
                                                     rd("app", "features", "screen", "os", "web", "assistant.js"), rd("app", "features", "screen", "os", "web", "app.js"), rd("app", "features", "screen", "skynet.js"))
    check("the tray, the small light, a second start and --open all come to the same place", "else J.openSettings();" in disp and "if (process.argv.includes('--open')) J.openSettings();" in main
          and '"Settings" if cur["s"]' in tray and 'args.append("--open")' in tray and orb.count('server_get("/open")') == 2 and '(2, "Settings")' in orb)
    check("the screen takes it as one of its commands, and a tool of the mind cannot send it", "settings({ raised, at }) { desk.openSettings(at || '', raised); return {}; }" in his and "openSettings: settings.openSettings" in app
          and "/^(?:brain|light|turn|glance|know|week|page|pageoff|shut|move|open|close|back|away)$/.test(what)" in skynet)
    check("the old small window is not opened from anywhere", "window-size=460,860" not in desk and "J.url('/settings')" not in desk)
