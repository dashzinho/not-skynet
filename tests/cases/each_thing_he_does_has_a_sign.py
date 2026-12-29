"""27 Dec 2026, "improve the visual cues of the brain and core": side by side his states differed only by the colour of a
small cloud. Each now moves in a way of its own, made of what is there: the grains of the heart and the links of the brain. Rings and
lights circling round it were tried the same day and were too much. Pressed through in the page itself."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

JS = r"""
const light = await import(pathToFileURL(path.join(WEB, 'light.js'))), fs = await import('node:fs'), src = fs.readFileSync(path.join(WEB, 'light.js'), 'utf8'), says = fs.readFileSync(path.join(WEB, 'assistant.js'), 'utf8');
const body = src.slice(src.indexOf('function step('), src.indexOf('// from the heart out'));
out.each = Object.fromEntries(['S.pull', 'S.talk', 'wide: true', 'at.spark = 1', 'n.spark', 'shut', 'S.ask', 'S.busy', 'S.form', 'S.tint'].map((k) => [k, (k === 'n.spark' ? src : body).includes(k)]));
out.rings = /ring\(|RING|comet|signs\(/.test(src); out.told = /light\.doing\(\(c\.bg \|\| \[\]\)\.filter\(\(x\) => x\.state === 'working'\)\.length \+ \(c\.steps\?\.length \? 1 : 0\), !!c\.ask\?\.text\)/.test(says);
out.runs = []; for (const s of ['idle', 'listening', 'thinking', 'speaking', 'muted', 'down']) { light.state(s, s === 'speaking' ? .6 : null); out.runs.push(light.drawing()); }
light.doing(2, true); out.runs.push(light.drawing()); light.doing(0, false); light.pulse(); light.loaded(false, true, .2); light.loaded(false, false); out.runs.push(light.drawing());
"""


HOVER = r'''
const light = await import(pathToFileURL(path.join(WEB, 'light.js'))), { ui } = await import(pathToFileURL(path.join(WEB, 'base.js'))), fs = await import('node:fs'), src = fs.readFileSync(path.join(WEB, 'light.js'), 'utf8');
out.arm = /open = ui\.focus && \(a === ui\.focus \|\| b === ui\.focus\)/.test(src) && !/centre \?/.test(src.slice(src.indexOf('function room('), src.indexOf('function core(')));
'''


def run(check):
    o, err = page(HOVER)
    check("pointing at a page keeps the picture: its links keep their curve until it is opened, and the room does not go dark at once", bool(o) and o["arm"], err or str(o))
    o, err = page(JS)
    if not o:
        return check("the page runs", False, err)
    check("listening, thinking, speaking, muted, a question, work and waking are each drawn in a way of their own", all(o["each"].values()), str(o["each"]))
    check("...with nothing drawn round it", o["rings"] is False, "")
    check("the work and the question are told to it as they stand on the cards", o["told"], "")
    check("...and every one of them is drawn when it comes", all(o["runs"]), str(o["runs"]))
