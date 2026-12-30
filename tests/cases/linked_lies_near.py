"""25 Dec 2026: linked pages of two groups lay as far apart as any two (67 degrees on a real brain, some right across from
each other), and however much two groups were linked they stayed where they were. What is linked is related, so it lies
near, in whatever group, and groups that are linked more and more drift together. 26 Dec 2026: ten pages more, one a night, moved half of the others by over 20 degrees."""
import json, os, re, subprocess

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "app", "features", "screen", "os", "web")
DO = r"""
const deg = (a, b) => Math.acos(clamp(dot(a, b), -1, 1)) * 180 / Math.PI, avg = (x) => x.reduce((s, v) => s + v, 0) / x.length, out = {};
const page = (g, i) => ({ id: g + i, type: 'topic', title: '', points: 1, group: g, within: g, near: [] }), join = (a, b) => { if (!a.near.includes(b.id)) { a.near.push(b.id); b.near.push(a.id); } };
const G = ['a', 'b', 'c', 'd', 'e', 'f'], P = G.flatMap((g) => Array.from({ length: 10 }, (_, i) => page(g, i))), of = (g) => P.filter((p) => p.group === g);
for (const g of G) of(g).forEach((p, i) => join(p, of(g)[(i * 3 + 1) % 10]));
const mid = (g) => unit(nodes.filter((n) => n.of === g).reduce((s, n) => s.map((v, k) => v + n.d[k]), [0, 0, 0])), copyOf = (x) => JSON.parse(JSON.stringify(x)), copy = () => copyOf(P), at = () => new Map(nodes.map((n) => [n.id, n.d]));
setPages(copy(), new Set()); let was = at(); setPages(copy(), new Set()); out.still = Math.max(...nodes.map((n) => deg(n.d, was.get(n.id))));
const far = G.slice(1).sort((x, y) => deg(mid('a'), mid(y)) - deg(mid('a'), mid(x)))[0]; out.apart = [deg(mid('a'), mid(far))]; out.most = 0;
for (let i = 0; i < 30; i++) { join(of('a')[i % 10], of(far)[(i * 7 + 2 + Math.floor(i / 10)) % 10]); was = at(); setPages(copy(), new Set()); out.apart.push(deg(mid('a'), mid(far))); out.most = Math.max(out.most, ...nodes.map((n) => deg(n.d, was.get(n.id)))); }
out.on = []; for (let i = 0; i < 60; i++) { was = at(); setPages(copy(), new Set()); out.on.push(Math.max(...nodes.map((n) => deg(n.d, was.get(n.id))))); } out.end = deg(mid('a'), mid(far));
const all = [], linked = []; for (const x of nodes) for (const y of nodes) if (x.id < y.id && x.of !== y.of) (x.near.has(y) ? linked : all).push(deg(x.d, y.d));
out.linked = avg(linked); out.all = avg(all); out.closest = Math.min(...nodes.map((x) => Math.min(...nodes.filter((y) => y !== x).map((y) => deg(x.d, y.d)))));
// a brain as people have them: groups of all sizes, linked inside and a little across, and a page for each day
setPages([], new Set()); const Q = [16, 12, 9, 7, 5, 3].flatMap((c, k) => Array.from({ length: c }, (_, i) => page(G[k], i)));
Q.forEach((p, i) => { const own = Q.filter((q) => q.group === p.group); join(p, own[0] === p ? own[1] : own[0]); if (i % 4 === 0) join(p, Q[(i * 7 + 11) % Q.length]); });
setPages([...Q, ...Array.from({ length: 40 }, (_, i) => ({ ...page('', i), id: 'day' + i, type: 'log' }))], new Set());
const seen = nodes.filter((n) => n.page.type !== 'log'), sky = Array.from({ length: 1000 }, (_, i) => { const y = 1 - (i + .5) / 500, a = i * 2.4; return [Math.cos(a) * Math.sqrt(1 - y * y), y, Math.sin(a) * Math.sqrt(1 - y * y)]; });
out.bare = sky.filter((d) => Math.min(...seen.map((n) => deg(d, n.d))) > 24).length / 1000;
// three groups of one wider one, and four others: side by side, each in its colour; later drawn as one again, where they are
setPages([], new Set()); const K = G.concat('g').flatMap((g, k) => Array.from({ length: 6 }, (_, i) => ({ ...page(g, i), around: k < 3 ? ['wide'] : [] })));
for (const g of G.concat('g')) { const own = K.filter((p) => p.group === g); own.forEach((p, i) => join(p, own[(i + 1) % 6])); } setPages(copyOf(K), new Set());
const heart = Object.fromEntries(G.concat('g').map((g) => [g, mid(g)])), pairs = (f) => avg(Object.keys(heart).flatMap((x) => Object.keys(heart).filter((y) => x < y && f(x, y)).map((y) => deg(heart[x], heart[y]))));
out.kin = pairs((x, y) => x < 'd' && y < 'd'); out.rest = pairs((x, y) => y > 'c'); out.colors = new Set(nodes.map((n) => n.color)).size;
was = at(); setPages(copyOf(K).map((p) => (p.around.length ? { ...p, within: 'wide', around: [] } : p)), new Set()); out.fold = Math.max(...nodes.map((n) => deg(n.d, was.get(n.id)))); out.folded = new Set(nodes.map((n) => n.color)).size;
// a hub with ten small pages, two of them linked, and a page on its own; then a small one grows a branch of its own
setPages([], new Set()); const H = [page('a', 0), ...Array.from({ length: 10 }, (_, i) => page('a', i + 1)), { ...page('', 0), id: 'alone' }]; for (let i = 1; i < 11; i++) join(H[0], H[i]); join(H[1], H[2]);
const out_ = (id) => len(byId.get(id).home); setPages(copyOf(H), new Set()); out.far = ['a0', 'a1', 'a3', 'alone'].map(out_); out.young = size();
for (let i = 0; i < 6; i++) { const p = page('a', 20 + i); H.push(p); join(H[3], p); } setPages(copyOf(H), new Set()); out.grown = out_('a3'); out.few = size();
// 600 pages, twenty of them hubs of the same weight: the globe grows, nothing goes past the limit on either side
setPages([], new Set()); const B = Array.from({ length: 600 }, (_, i) => page(G[i % 6], i)); B.forEach((p, i) => { if (i >= 20) join(p, B[i % 20]); }); setPages(B, new Set());
const outs = nodes.map((n) => len(n.home)); out.crowd = [Math.min(...outs), Math.max(...outs), size()]; const gaps = nodes.map((x) => Math.min(...nodes.filter((y) => y !== x).map((y) => Math.hypot(...x.home.map((v, k) => v - y.home[k]))))); out.tight = gaps.filter((v) => v < .16).length / 600;
// five groups at rest: a tenth page more moves the others little, a list the program keeps pulls nothing, a part of a group begins where its pages are
setPages([], new Set()); const R = copyOf(K); setPages(copyOf(R), new Set()); was = at(); settle(new Set(), true); out.rests = Math.max(...nodes.map((n) => deg(n.d, was.get(n.id))));
was = at(); for (let i = 0; i < 10; i++) { const p = page(G[i % 6], 50 + i); R.push(p); join(p, R[i * 3]); setPages(copyOf(R), new Set()); } out.nights = [...was].map(([id, d]) => deg(byId.get(id).d, d)).sort((x, y) => x - y);
const S = { ...page('', 0), id: 'list', list: true, listed: [] }; const homes = at(), weights = byId.get('a0').r; for (const p of R.slice(0, 30)) { join(S, p); S.listed.push(p.id); p.listed = ['list']; } R.push(S); setPages(copyOf(R), new Set());
out.list = [Math.max(...[...homes].map(([id, d]) => deg(byId.get(id).d, d))), links.filter((l) => l.faint).length, byId.get('list').near.size, byId.get('a0').r - weights, Math.abs(byId.get('list').d[1])];
setPages([], new Set()); setPages(copyOf(K), new Set()); was = at(); setPages(copyOf(K).map((p) => (p.group === 'e' && p.id > 'e2' ? { ...p, group: 'new', within: 'new' } : p)), new Set()); out.split = Math.max(...nodes.map((n) => deg(n.d, was.get(n.id))));
const places = JSON.parse(kept['skynet places 6']); was = at(); setPages([], new Set()); kept['skynet places 6'] = undefined; setPages(copyOf(K), new Set(), places); out.kept = Math.max(...nodes.filter((n) => n.of !== 'e').map((n) => deg(n.d, was.get(n.id))));
// a topic with few links, a part of it with many details, one detail with its own: layers, by the kind of page or by the groups alone; a page with one link takes nothing over
const layers = (type, wide) => { const at = (id, g, type = 'topic') => ({ ...page(g, 0), id, type }), top = at('top', 'a', type), part = at('part', 'b'), more = Array.from({ length: 14 }, (_, i) => at('more' + i, 'b')), deep = at('deep', 'b'), lone = at('lone', 'c', 'me');
  for (const p of [part, ...more, deep]) p.within = wide; join(top, part); const sides = [0, 1, 2].map((i) => at('side' + i, 'a')); sides.forEach((p) => join(top, p)); more.forEach((p) => join(part, p)); join(more[0], deep); join(lone, part);
  setPages([], new Set()); setPages([top, part, ...more, ...sides, deep, lone], new Set()); return ['top', 'part', 'more0', 'deep', 'lone'].map((id) => [len(byId.get(id).home), byId.get(id).r]); };
out.layers = [layers('me', 'b'), layers('topic', 'a')];
setPages([], new Set()); setPages([page('a', 0)], new Set()); out.one = nodes.length; console.log(JSON.stringify(out));
"""


def run(check):
    read = lambda n: open(os.path.join(WEB, n), encoding="utf-8").read()
    base = re.sub(r"(?m)^(import |export const \$ =).*$", "", read("base.js")).replace("export ", "")
    light = re.sub(r"(?m)^import .*$", "", read("light.js").split("// ---------- light, made once")[0]).replace("export ", "")
    own = "const LOOSE = 0, wake = () => {}, kept = {}; globalThis.localStorage = undefined; { const localStorage = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; } };\n"
    r = subprocess.run(["node", "-"], input=own + base + light + DO + "}", capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        s = json.loads(r.stdout)
    except ValueError:
        check("the layout ran", False, r.stderr[-500:]); return
    check("the same brain lies still", s["still"] < .1, str(s))
    check("two groups that are linked more and more drift together", s["apart"][-1] < s["apart"][0] * .75, str(s))
    check("...a little at a time: no page jumps", s["most"] < 5, str(s))
    check("...and it goes on until they are there, then lies still again", s["end"] <= s["apart"][-1] + 1 and s["on"][-1] < .1, str(s))
    check("pages linked across groups lie nearer than those that are not", s["linked"] < s["all"] * .7, str(s))
    check("...and none on top of another", s["closest"] > 1.5, str(s))
    check("the pages one sees are spread over the globe, not in clumps with bare parts between", s["bare"] < .25, str(s))
    check("groups of one wider group lie next to each other, each in a colour of its own", s["kin"] < s["rest"] * .75 and s["colors"] == 7, str(s))
    check("...and when they are drawn as that one they take one colour and stay where they are", s["folded"] == 5 and s["fold"] < 5, str(s))
    hub, two, small, alone = s["far"]
    check("how far out says how much a page matters: the hub is deep, the small ones are the surface, what is tied to nothing lies outside",
          hub < .6 and hub < two < small + .06 and small > s["young"] * .85 and alone > s["young"] * .93, str((s["far"], s["young"])))
    check("...and a small one that branches out moves inwards", s["grown"] < small - .07, str([small, s["grown"]]))
    check("no page comes closer to the heart than half way, and a crowded brain grows outwards to make room, up to a limit",
          s["young"] == .9 and s["few"] < 1 and s["crowd"][0] > .48 and 1.23 < s["crowd"][1] <= 3.24 and abs(s["crowd"][2] - s["crowd"][1]) < 1e-9 and s["tight"] < .1, str([s["young"], s["few"], s["crowd"], s["tight"]]))
    for how, (top, part, detail, deep, lone) in zip(("a page on their life", "a wider group"), s["layers"]):
        check(f"a topic, a part of it with more links than it has, its details and theirs are layers, each further out and smaller ({how}; 30 Dec 2026)",
              top[0] + .1 < part[0] and part[0] + .1 < detail[0] < deep[0] and top[1] > part[1] > detail[1] > deep[1] and lone[1] < part[1], str(s["layers"]))
    check("the first layout goes on until it is at rest", s["rests"] < 1, str(s["rests"]))
    check("ten pages more, one after the other, leave the others about where they were", s["nights"][len(s["nights"]) // 2] < 13 and s["nights"][-1] < 45, str(s["nights"]))
    check("a list the program keeps moves no page and makes none bigger; its links are there, faint, and it has a place of its own",
          s["list"][0] < 5 and s["list"][1:4] == [30, 30, 0] and s["list"][4] == 1, str(s["list"]))
    check("a part of a group begins where its pages lie", s["split"] < 5, str(s["split"]))
    check("a browser that is told where they lay shows them there", s["kept"] < 6, str(s["kept"]))
    check("an empty brain, and one of a single page, are laid out too", s["one"] == 1, str(s))
