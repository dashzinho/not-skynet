"""A page left up on his screen, with nobody using it. The small brain beside it made a new gradient for every link ten times
a second, which filled the graphics memory; and the dust behind the page drifted at the monitor's full rate, so the whole
screen was put together again all the while. Small, a link has one colour; at rest the dust stands still, and it drifts
again as soon as he does something. And what he says when the brain is hidden holds no words of the next request: "show
the brain", said right after them, was taken for his own voice."""
import json, os, subprocess

from cases.stage_space import on_screen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    o = on_screen("""let made = 0; const inks = new Set(), of = window.fetch; pen.createLinearGradient = () => { made += 1; return { addColorStop() {} }; }; pen.stroke = () => inks.add(typeof pen.strokeStyle);
      const linked = [PAGE('robin', 'person', 'Robin'), PAGE('boat-shed', 'project', 'Boat shed')]; linked[0].near = ['boat-shed']; linked[1].near = ['robin']; linked[0].listed = ['boat-shed']; linked[1].listed = ['robin'];
      put('fetch', async (u) => (u.startsWith('/api/brain') && !u.includes('have=2') ? { ok: true, status: 200, headers: { get: () => '1' }, json: async () => ({ version: '2', pages: linked }) } : u.startsWith('/api/brain') ? { ok: true, status: 204, headers: { get: () => '1' } } : of(u)));
      const drifts = () => document.body.classList.contains('alive');
      state({}); await wait(60000); made = 0; await wait(2000); out.whole = made;
      show('over', 'a', '<h1>A</h1>'); show('detail', 'b', '<h1>B</h1>'); await wait(1000); out.shown = drifts(); await wait(30000); out.rest = [drifts(), window.screenOf.drawing(), window.screenOf.standing()];
      made = 0; inks.clear(); await wait(5000); out.small = [made, [...inks]];
      state({ speaking: true, vlev: .5, cap: { said: 'Yes?' } }); await wait(500); out.speaks = drifts();
      state({ cap: {} }); close('over'); close('detail'); await wait(3000); sent.length = 0; tell({ t: 'screen', do: 'brain', off: true, n: 7 }); await wait(100); out.say = sent.find((m) => m.t === 'screendone')?.say;""")
    if "error" in o:
        check("the screen ran", False, o["error"]); return
    check("the whole brain draws a link from one page's colour to the other's", o["whole"] > 0, str(o))
    check("...the small one, beside a page, in one colour: no gradient is made", o["small"] == [0, ["string"]], str(o))
    check("the dust drifts when a page comes, and stands still while the brain rests, though that goes on turning", o["shown"] and o["rest"] == [False, False, False], str(o))
    check("...and drifts again as soon as he speaks", o["speaks"], str(o))
    js = "const L = require('./app/features/ears/hearing.js'); console.log(JSON.stringify(L.stripEcho('Show the brain again.', [process.argv[1]], 'followup', 0.5, 0, 1.2)));"
    r = subprocess.run(["node", "-e", js, o.get("say") or ""], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("the brain hidden, he says so, and \"show the brain again\" right after it is heard as theirs", o.get("say") and json.loads(r.stdout or '""') == "Show the brain again.", f'{o.get("say")} {r.stdout}{r.stderr[-300:]}')
