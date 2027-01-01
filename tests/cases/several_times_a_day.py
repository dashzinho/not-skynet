"""An inbox is worth a look more than once a day, and one entry had one time. A schedule
entry can be due several times a day: "at" as a list of times is one entry per time, each run once."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const S = require('./app/core/engine/run/schedule.js');
const [list, err] = S.read(process.argv[1]);
const now = new Date(2026, 11, 2, 13, 0);
console.log(JSON.stringify({ err, n: list.length, at: list.map((e) => e.at), keys: list.flatMap((e) => S.occurrences(e, now, 0).map((o) => o.key)),
  due: list.map((e) => { const d = S.dueToday(e, now); return d ? d.due : null; }) }));"""


# (it was off all day: the look at 9:30, the one at 12:30 and the one at 18:30 ran one after the other)
TICK = r"""const EV = require('events'), path = require('path'), root = process.argv[1], P = require(path.join(root, 'app/core/engine/settings/paths.js')); P.firstName = () => 'Sam';
const J = new EV(), ran = [], noon = new Date(); noon.setHours(20, 0, 0, 0); const D = Date; global.Date = class extends D { constructor(...a) { super(...(a.length ? a : [noon.getTime()])); } static now() { return noon.getTime(); } };
Object.assign(J, { P, settings: {}, s: { earState: 'standby', lastSubmit: 0 }, log() {}, L: { busyNow: () => '' }, sessionUp: () => true, sessionReady: () => true, isSpeaking: () => false, sendRequest: (t) => ran.push(t.split(' ').pop()) });
P.writeJson(P.data('schedule-state.json'), { '#alive': noon.getTime() - 14 * 3600e3 });
P.writeJson(P.data('schedule.json'), [{ name: 'Inbox watch', at: ['09:30', '12:30', '18:30'], days: 'daily', within: 700, prompt: 'look inbox' }, { name: 'Cart check', at: '18:40', days: 'daily', within: 700, prompt: 'look carts' }]);
require(path.join(root, 'app/core/engine/run/schedule.js'))(J);
(async () => { for (let i = 0; i < 5; i++) await J.schedule.tick(); const s = P.readJson(P.data('schedule-state.json'), {}); console.log(JSON.stringify([ran, Object.keys(s).filter((k) => s[k] === 'skipped').map((k) => k.split('|')[1])])); process.exit(0); })();"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-sched-")
    f = os.path.join(d, "schedule.json")
    json.dump([{"name": "Inbox watch", "at": ["09:30", "12:30", "18:30"], "days": "daily", "prompt": "look"},
               {"name": "Cart check", "at": "18:40", "days": "daily", "prompt": "carts"}], open(f, "w", encoding="utf-8"))
    r = subprocess.run(["node", "-e", JS, f], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the schedule reads a list of times", False, r.stderr[-300:]); return
    check("\"at\": [times] is one entry per time, each with its own run of the day; a single time is unchanged",
          o["err"] == "" and o["n"] == 4 and o["at"] == ["09:30", "12:30", "18:30", "18:40"] and len(set(o["keys"])) == 4
          and o["due"] == [570, 750, 1110, 1120], str(o))
    r = subprocess.run(["node", "-e", TICK, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "NOTSKYNET_HOME": tempfile.mkdtemp(prefix="assistant-sched-")}, timeout=60)
    check("several of its times due at once: only the newest runs, and another routine is not touched by it", r.stdout.strip() == '[["inbox","carts"],["09:30","12:30"]]', (r.stdout + r.stderr)[-400:])
