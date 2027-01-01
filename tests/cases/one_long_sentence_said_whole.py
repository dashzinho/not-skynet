"""15 Dec 2026, review: a reply that is one sentence was no longer cut for length. A helper's report written as lines
with no full stop, or a list after a colon, is ONE sentence to the voice; the count of sentences that fit always
admits the first, so the whole of it "fitted" and 120 words were said where 30 were allowed, with no note of a cut.
One sentence is said whole only when it is within the limit; otherwise it is cut inside, as before 15 Dec."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), root = process.argv[1];
const L = require(path.join(root, 'app/features/voice/phrasing.js'));
const wc = (s) => String(s).trim().split(/\s+/).filter(Boolean).length;
const long = 'The helper looked at these: ' + Array.from({ length: 115 }, (_, i) => `item${i}`).join(', ') + '.';
const out = { words: wc(long) };
const go = (text, user, opts) => { const info = {}; const t = L.shorten(text, user, 1400, { ...opts, info }); return [wc(t), info.cut, info.to, t.slice(0, 40)]; };
out.unasked = go(long, 'what is the weather', { unasked: true });
out.used = go(long, 'what is the weather', { unasked: true, used: 40 });
out.asked = go(long, 'what is the weather', {});
out.short = go('The backup has finished without errors.', 'x', { unasked: true });
out.full = go(long, 'explain it in full', {});
out.two = go('Lisbon is the largest. Porto comes second.', 'x', { unasked: true });
out.meant = [true, 45].map((unasked) => go(long, 'what is the weather', { unasked, whole: true })[0]);
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    check("the reply of the test is one sentence of 120 words", o["words"] == 120, str(o["words"]))
    u = o["unasked"]
    check("one 120-word sentence nobody asked for is cut to thirty words at most, and the cut is noted", 0 < u[0] <= 30 and u[1] is True and u[2] == u[0], str(u))
    u = o["used"]
    check("...also when forty words of the reply were said before it", 0 < u[0] <= 30 and u[1] is True, str(u))
    u = o["asked"]
    check("...and as the answer to a question, to seventy-five", 30 < u[0] <= 75 and u[1] is True, str(u))
    check("marked by the mind as one they want all of, it is said whole also when it comes back by itself", o["meant"] == [120, 120], str(o["meant"]))
    check("a short single sentence is said whole, with no cut noted", o["short"][0] == 6 and o["short"][1] is False, str(o["short"]))
    check("asked to explain, the one long sentence is said whole", o["full"][0] == 120 and o["full"][1] is False, str(o["full"]))
    check("two short sentences are said whole", o["two"][0] == 7 and o["two"][1] is False, str(o["two"]))
