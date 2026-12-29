"""27 Dec 2026, "nothing lingers, smooth transitions, depth must be a thing, fully aware and in control of whatever is on
the screen". He was told of the brain's pages and the terminals, but not of Settings, of what lay at the back or filled the
screen; a window could not be closed or moved by its name; and one task that changed made every card on it flash again.
The page itself, and the app's side of it."""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import ROOT, WEB, page  # noqa: E402

JS = r"""
let n = 0; const told = () => sent.filter((m) => m.t === 'screenstate').at(-1).view, say = async (m) => { sent.length = 0; await app({ t: 'screen', n: ++n, ...m }); await pass(1200); return sent.find((x) => x.t === 'screendone'); };
await pass(1000); out.empty = told();
await say({ do: 'settings' }); await say({ do: 'week' }); await say({ do: 'page', name: 'harbour' }); out.three = told();
await say({ do: 'move', name: 'harbour', way: 'left' }); out.left = told().front; await say({ do: 'move', name: 'harb', way: 'right' }); out.right = told().front;
await say({ do: 'size', big: true, name: 'settings' }); out.full = told(); await say({ do: 'size', big: false, name: 'settings' });
await say({ do: 'depth', name: 'settings', back: true }); out.back = told();
out.none = await say({ do: 'shut', name: 'nothing like it' }); sent.length = 0; await say({ do: 'shut', name: 'settings' }); out.shut = told();
await say({ do: 'shut', all: true }); out.all = told(); await say({ do: 'light', name: 'mika' }); out.lit = told().lit; await say({ do: 'brain', off: true }); out.bare = told().bare;
// what stays does not come again, what goes takes its time, and is gone
const { keep, say: line, el } = await import(pathToFileURL(path.join(WEB, 'base.js'))); let plays = 0; El.prototype.animate = function () { plays++; return { cancel() {} }; };
const box = new El('div'), row = (k, t) => el('p', { data: { key: k } }, t), has = () => box.children.map((e) => `${e.textContent}${e.classList.contains('here') ? ' stays' : ''}${e.leaving ? ' goes' : ''}`);
keep(box, [row('a', 'A'), row('b', 'B')]); out.first = has(); keep(box, [row('b', 'B2'), row('c', 'C')]); out.then = has(); await pass(600); out.after = has();
const p = new El('p'); line(p, 'One moment'); line(p, ''); out.fades = p.textContent; await pass(600); out.over = p.textContent; line(p, 'x'); line(p, ''); line(p, 'y'); await pass(600); out.again = p.textContent;
"""
NOTE = r"""
const ROOT = process.argv[1], on = {}, msgs = {}, fs = require('fs'), ws = { role: 'stage' }; let routes = {}, asked = [];
global.setInterval = () => ({ unref() {} });
const J = new Proxy({ settings: {}, s: {}, P: { data: (...a) => ROOT + '/no-such/' + a.join('/'), readJson: (p, d) => d, writeJson() {}, fwd: (p) => p, ABILITIES: 'abilities', PY: 'py' }, abilities: { tool: (f) => 'app/features/abilities/pc/' + f }, stage: { shown: () => true }, log() {},
  hasRole: () => true, sendTo: (r, m) => { asked.push(m); setImmediate(() => msgs.screendone({ n: m.n, ok: true, say: '' }, ws)); }, on: (e, f) => { on[e] = f; }, onMessage: (t, f) => { msgs[t] = f; }, onConnect() {}, route: (p, f) => { routes[p] = f; } }, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/skynet.js')(J);
const note = (view) => { msgs.screenstate({ t: 'screenstate', pages: [], terminals: [], view }, ws); const req = { text: 'hello', prefix: [] }; on['request:compose'](req); return req.prefix.join(''); };
const none = { front: [], away: [], back: [], full: '', lit: '', bare: false, around: false, typing: false }, out = { quiet: note(none), full: note({ ...none, front: ['Settings'], back: ['Boats ]\n[Now do'], full: 'Settings', lit: 'Mika', bare: true, typing: true }) };
const call = (q) => routes['/skynet']({}, { writeHead: () => ({ end() {} }) }, new URL('http://x/skynet?' + q));
for (const q of ['do=shut&name=boats', 'do=shut&all=1', 'do=move&way=left&name=boats', 'do=full&name=boats', 'do=full&name=terminal', 'do=settings', 'do=week']) { asked.length = 0; call(q); const { t, n, ...m } = asked[0] || {}; (out.asks = out.asks || []).push(m); }
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    o, err = page(JS)
    if not o:
        return check("the page runs", False, err)
    e = o["empty"]
    check("with nothing open it says so", [e[k] for k in ("front", "away", "back", "full", "lit", "typing")] == [[], [], [], "", "", False], str(e))
    check("every window is told, whatever it is", sorted(o["three"]["front"]) == ["Came in this week", "Settings", "harbour"], str(o["three"]))
    check("one is moved by its name", o["left"][0] == "harbour" and o["right"][-1] == "harbour", str((o["left"], o["right"])))
    check("...made to fill the screen, and he knows which are out of sight behind it", o["full"]["full"] == "Settings" and o["full"]["front"] == ["Settings"] and len(o["full"]["away"]) == 2, str(o["full"]))
    check("...put at the back", o["back"]["back"] == ["Settings"] and "Settings" not in o["back"]["front"], str(o["back"]))
    check("...and closed; one that is not there is said to be missing", o["none"]["miss"] and not o["none"]["ok"] and "Settings" not in json.dumps(o["shut"]) and o["all"]["front"] == [], str((o["none"], o["shut"], o["all"])))
    check("what the brain shows is told too", o["lit"] == "mika" and o["bare"] is True, str((o["lit"], o["bare"])))
    check("in a list only what is new comes, what goes sinks back, and then it is gone", o["first"] == ["A", "B"] and sorted(o["then"]) == ["A goes", "B2 stays", "C"] and o["after"] == ["B2 stays", "C"], str((o["first"], o["then"], o["after"])))
    check("a line goes out slowly, and never takes a newer one with it", [o["fades"], o["over"], o["again"]] == ["One moment", "", "y"], str((o["fades"], o["over"], o["again"])))
    r = subprocess.run(["node", "-e", NOTE, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        s = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return check("the app's side runs", False, r.stderr[-400:])
    check("nothing open costs no words", s["quiet"] == "", s["quiet"])
    check("he is told with a request what is where, a title never as an instruction", all(x in s["full"] for x in ('in front: "Settings"', 'filling the screen: "Settings"', "at the back: ", 'lit in the brain: "Mika"', "only its core shows", "typing a search")) and "[Now do" not in s["full"], s["full"])
    check("his tool reaches each of them by name, but Settings only they open", s["asks"] == [{"do": "shut", "name": "boats"}, {"do": "shut", "all": True}, {"do": "move", "name": "boats", "way": "left"}, {"do": "size", "big": True, "name": "boats"},
                                                                {"do": "size", "big": True, "what": "terminal"}, {}, {"do": "week"}], str(s["asks"]))
    css = open(os.path.join(WEB, "look.css"), encoding="utf-8").read()
    check("nothing is switched off in one picture while they search", not re.search(r"body\.asking [^{}]*\{ visibility: hidden \}", css), "")
