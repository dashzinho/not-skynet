"""26 Dec 2026, "the brain visually is amazing, but once I go through the nodes it feels cheap", and its words were soft. An
opened page had its links evenly round it on straight spokes, a white blob in the middle, and coloured names across the lines."""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402


def run(check):
    rd = lambda f: open(os.path.join(ROOT, "app", "features", "screen", "os", "web", f), encoding="utf-8").read().replace("\r\n", "\n")
    js = re.search(r"^export const plain = .*$", rd("base.js"), re.M).group(0).replace("export ", "")
    r = subprocess.run(["node", "-e", js + "; console.log(JSON.stringify(['Boats (2026-05-02)', 'Boats (2 May 2026)', 'Boats (how to)', '(2026-05-02)'].map(plain)))"], capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("a page is named without the day its name ends with, and never with nothing", json.loads(r.stdout) == ["Boats", "Boats", "Boats (how to)", "(2026-05-02)"], r.stdout + r.stderr)
    o, err = page("""const { ui, dot, len } = await import(pathToFileURL(path.join(WEB, 'base.js'))), light = await import(pathToFileURL(path.join(WEB, 'light.js')));
      const make = (id) => ({ id, near: new Set(), home: null }), hub = make('hub'), ends = Array.from({ length: 9 }, (_, i) => make('n' + i)); hub.home = [0, 0, -1];
      ends.forEach((n, i) => { n.home = [Math.cos(i * .7) * .7, Math.sin(i * .7) * .7, -.7]; hub.near.add(n); n.near.add(hub); });
      const kept = light.nodes.splice(0); light.nodes.push(hub, ...ends); ui.focus = hub; light.place(); const first = ends.map((n) => [...n.to]); light.place();
      const off = ends.map((n) => Math.acos(dot(n.to, hub.to) / len(n.to) / len(hub.to))), turns = ends.map((n) => Math.atan2(n.to[1], n.to[0])).sort((a, b) => a - b), gaps = turns.map((t, i) => (turns[(i + 1) % 9] - t + 2 * Math.PI) % (2 * Math.PI));
      out.off = [Math.min(...off), Math.max(...off)]; out.gap = [Math.min(...gaps), Math.max(...gaps)]; out.same = JSON.stringify(first) === JSON.stringify(ends.map((n) => n.to)); ui.focus = null; light.nodes.splice(0); light.nodes.push(...kept);""")
    check("what an opened page is linked to stands round it near and far, not in a ring, yet none on top of another", o and o["off"][1] - o["off"][0] > .2 and o["off"][0] > .3 and .2 < o["gap"][0] and o["gap"][1] - o["gap"][0] > .1, err or str(o))
    check("...and at the same place each time it is opened", o and o["same"], err or str(o))
    css, html = rd("look.css"), rd("index.html")
    check("a window is drawn at twice its size and then turned, so that its words stay sharp, and no blurred dust floats before them",
          "zoom: 2; transform: scale(.5)" in css and ".win { will-change: transform }" in css and html.index('id="near"') < html.index('id="wins"') and "#near { z-index" not in css)
