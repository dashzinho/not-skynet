"""23 Nov 2026: the stage at rest is a home, not just a clock: the weather, the next reminders, what is playing and
the markets, from what Assistant already has (no model call), each card only when it has something to say."""
import json, os, subprocess, tempfile, time

from cases.stage_space import on_screen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-home-")
    now = time.time()
    json.dump([{"due": now + 3600, "text": "Call the bank"}, {"due": now - 60, "text": "past"}], open(os.path.join(d, "reminders.json"), "w"))
    open(os.path.join(d, "activity.jsonl"), "w").write(json.dumps({"t": now - 30, "app": "Spotify", "title": "The Example Band - Paper Boats, Pt. 2"}) + "\n")
    js = r"""const path = require('path'), D = process.argv[1];
const cache = { weather: { at: Date.now(), out: '8° and light rain in Oslo, feels like 5°.\nToday: rain, 6 to 10°, rain 100%; Tomorrow: showers.' }, markets: { at: Date.now(), say: 'S&P 500 6,910 (-3.70%); NASDAQ Composite 22,618 (-5.28%).' } };
const J = { P: { data: (f) => path.join(D, f) }, prefetch: { read: (k) => cache[k] || null }, route: () => {} };
require('./app/features/screen/home.js')(J); console.log(JSON.stringify(J.home.state()));"""
    r = subprocess.run(["node", "-e", js, d], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("home loads", False, r.stderr[-300:]); return
    check("the weather now, from the cache", (o["weather"] or {}).get("now") == "8°" and o["weather"]["where"] == "Oslo", str(o["weather"]))
    check("the next reminders (not past ones)", [x["text"] for x in o["reminders"]] == ["Call the bank"], str(o["reminders"]))
    check("what is playing, from the music app's window", (o["playing"] or {}).get("song") == "Paper Boats, Pt. 2", str(o["playing"]))
    check("the markets", [m["name"] for m in o["markets"] or []] == ["S&P 500", "NASDAQ"], str(o["markets"]))
    s = on_screen("""await wait(1500); out.asked = sent.filter((m) => m.t === 'home').length; tell({ t: 'home', h: %s }); out.home = words('home'); out.air = words('air');
      show('full', 'a', '<h1>A</h1>'); await wait(1000); sent.length = 0; await wait(200000); out.busy = sent.filter((m) => m.t === 'home').length;""" % json.dumps(o))
    check("the screen asks for them while nothing is open on it, and shows them beside the brain", s.get("asked") == 1 and s["busy"] == 0
          and all(x in s["home"] for x in ("Call the bank", "Paper Boats, Pt. 2", "The Example Band")) and all(x in s["air"] for x in ("8° ", "S&P 500 -3.70%", "NASDAQ -5.28%")), str(s))
