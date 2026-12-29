"""26 Dec 2026, "the brain structure overall should be spheric ... I don't mind it having gaps but as it grows it should resemble
a sphere". Grown a few pages at a time it became a drum with two straight columns in it: what moves a page was held back along
each axis by itself, and each crowd pushed its own bulge outwards. Here a made-up brain grows and its shape is measured."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

JS = r"""
const light = await import(pathToFileURL(path.join(WEB, 'light.js'))), L = (v) => Math.hypot(...v), dt = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
let x = 7; const rnd = () => (x = (x * 16807) % 2147483647) / 2147483647, all = [];
const grow = (group) => { const from = all.length; for (let i = 0; i < 9; i++) { const p = { id: `${group}-${i}`, title: 'Made up', type: 'topic', group, within: group, around: [], near: [], points: 1 }; all.push(p);
  const tie = (q) => { if (q && q !== p && !p.near.includes(q.id)) { p.near.push(q.id); q.near.push(p.id); } }; if (i) tie(all[from]); if (rnd() < .3) tie(all[Math.floor(rnd() * from)]); } };
const lists = ['people', 'days'].map((id) => ({ id, title: id, type: 'topic', group: '', within: '', around: [], near: [], points: 0, list: true }));
const V = Array.from({ length: 300 }, (_, i) => { const y = 1 - (i + .5) / 150, a = i * 2.39996, s = Math.sqrt(1 - y * y); return [Math.cos(a) * s, y, Math.sin(a) * s]; });
const shape = () => { const P = light.nodes.map((n) => n.home), wide = V.map((v) => { const h = P.map((p) => dt(p, v)); return Math.max(...h) - Math.min(...h); }), out = V.map((v) => Math.max(...P.map((p) => dt(p, v))));
  return { n: P.length, wide: Math.min(...wide) / Math.max(...wide), even: Math.min(...out) / Math.max(...out), past: Math.max(...P.map(L)) - light.size(), size: light.size(), deep: Math.min(...P.map(L)) / light.size() }; };
const show = (given) => light.setPages([...lists, ...all].map((p) => ({ ...p, near: [...p.near] })), new Set(), given);
for (let g = 0; g < 40; g++) { grow(`Group ${g}`); show(null); if (g === 7) out.small = shape(); if (g === 0) out.young = shape(); }
out.big = shape();
const step = () => { const at = light.nodes.map((n) => [...n.d]); show(null); return Math.max(...light.nodes.map((n, i) => L(n.d.map((v, k) => v - at[i][k])))); };
out.steps = Array.from({ length: 30 }, step); out.still = out.steps.at(-1);          // (the last ones that came still look for their place, a little each time)
// places kept from before lie as in a box: put right once, and what is told to be kept says so
const box = (d) => { const m = Math.max(...d.map(Math.abs)), b = d.map((v) => (Math.abs(v) > m * .5 ? Math.sign(v) : v * .2)); return b.map((v) => v / L(b)); };
const groups = Object.fromEntries([...new Set(all.map((p) => p.group))].map((g, i) => [g, { label: g, color: '#aabbcc', dir: V[i * 7] }])), pages = Object.fromEntries(light.nodes.map((n) => [n.id, [...box(n.d), n.of, n.want]]));
const again = async (given) => { light.nodes.splice(0); light.byId.clear(); show(given); return shape(); };
out.boxed = await again({ ball: 1, groups, pages }); out.once = await again({ groups, pages });
"""


def run(check):
    o, err = page(JS)
    if not o:
        return check("the page runs", False, err)
    check("a brain that has grown is a ball: as wide one way as another", o["big"]["wide"] > .85 and o["big"]["even"] > .78, str(o["big"]))
    check("...with nothing sticking out of it, and it grew as a whole", o["big"]["past"] < 1e-6 and o["big"]["size"] > o["small"]["size"], str((o["small"], o["big"])))
    check("its size follows from how much is in it: a young brain is small, and grows with its pages (27 Dec 2026)",
          o["young"]["size"] == .9 and o["young"]["size"] <= o["small"]["size"] < 1.1 < o["big"]["size"] < 2, str((o["young"], o["small"], o["big"])))
    check("what matters most still lies deep", o["big"]["deep"] < .6, str(o["big"]))
    check("it comes to rest when nothing changes, and no page ever jumps", o["still"] == 0 and max(o["steps"]) < .08, str(o["steps"]))
    check("places kept from before, crowded as in a box, are spread once; those of a ball are left where they are", o["once"]["wide"] > .85 and o["once"]["size"] < o["boxed"]["size"] * .7, str((o["boxed"], o["once"])))
