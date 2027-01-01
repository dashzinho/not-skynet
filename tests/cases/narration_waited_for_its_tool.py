"""15 Dec 2026: a sentence the session writes before a tool call ("Let me look at the disk.") was said only when the
call had been written out, some hundreds of ms after the sentence was complete: the app holds back the last sentence
of a block still being written (it may still be growing), and went on holding it when the stream said the block was
over (`whole`, claude-code/stream.js, 14 Dec). It is now said the moment its block ends. Nothing is said twice when
the block's own event follows, and everyone else hears of it what they heard before: the same 'reply' at its end as
an answer, the same 'work:narration', the same record. Each case is run twice, the second time with the mark taken
off (which is how it was), and the two are compared."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""function make(waitLine) {
  const h = {}, said = [], seen = [];
  const J = { L: require('./app/core/engine/run/local'), settings: {}, s: { thinking: true, turnOpen: true, lastUserText: 'how much disk space is left' },
    P: { person: () => ({ He: 'They', s: '' }) }, log: () => {}, send: () => {}, setStatus: () => {}, setThinking: () => {}, hush: () => {}, tellEar: () => {},
    on: (ev, f) => { (h[ev] = h[ev] || []).push(f); }, emit: (ev, a) => { if (/^(reply|reply:part|work:narration|said)$/.test(ev)) seen.push([ev, a && a.text !== undefined ? a.text : a, a && a.final]); (h[ev] || []).forEach((f) => f(a)); },
    // (as voice/speech.js: a line that is not part of a block goes into the record as it is said)
    say: (t, o) => { said.push(t); if (!(o && (o.part || o.held))) J.emit('said', { text: t }); },
    harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null, waitLine };
  require('./app/core/mind/replies')(J);
  return { h, said, seen, feed: (ev) => h.harness.forEach((f) => f(ev)) };
}
// one block of the model's words as the stream hands it over (claude-code/stream.js): the text so far, piece by
// piece; the text once more when the block is over, marked `whole`; then the block's own event, as narration before
// a tool call or as the answer. asBefore: without the mark (how it was until now)
function run(pieces, o = {}) {
  const X = make(o.waitLine), when = [], id = 'm1:0', full = pieces.join('');
  X.h.request.forEach((f) => f({ text: 'x' }));
  let stage = 'writing';
  const give = (ev) => { X.feed(ev); while (when.length < X.said.length) when.push(stage); };
  give({ k: 'user', text: 'x' });
  let cum = '';
  for (const p of pieces) { cum += p; give({ k: 'text', text: cum, final: false, partial: true, id }); }
  stage = 'block over';
  give(o.asBefore ? { k: 'text', text: full, final: false, partial: true, id } : { k: 'text', text: full, final: false, partial: true, whole: true, id });
  stage = 'its event';
  if (o.tool) { give({ k: 'text', text: full, final: false, id }); give({ k: 'tool', name: 'Bash', input: { command: 'dir' }, id: 't1' }); }
  else give({ k: 'text', text: full, final: true, id });
  const of = (name) => X.seen.filter((e) => e[0] === name).map((e) => e[1]);
  return { said: X.said, when, record: of('said'), narration: of('work:narration'), parts: of('reply:part'),
    finals: X.seen.filter((e) => e[0] === 'reply' && e[2]).map((e) => e[1]), replies: X.seen.filter((e) => e[0] === 'reply').map((e) => e[1]) };
}
const both = (pieces, o) => ({ now: run(pieces, o), before: run(pieces, { ...o, asBefore: true }) });
const out = {};
out.narration = both(['Let me look', ' at the disk.'], { tool: true });
out.answer = both(['Forty gigabytes', ' are free.'], {});
out.two = both(['The disk is nearly full.', ' Let', ' me see what takes the room.'], { tool: true });
out.twoAnswer = both(['Forty gigabytes are free.', ' That', ' is plenty for now.'], {});
out.paras = both(['Forty gigabytes are free.', '\n\n', 'The rest is in the table.'], {});
const covers = { covers: (s) => /^let me look/i.test(s) };
out.covered = both(['Let me look', ' at the disk.'], { tool: true, waitLine: covers });
out.coveredAnswer = both(['Let me look', ' at the disk.'], { waitLine: covers });
const long = 'Let me go through ' + 'the folders one after the other and '.repeat(8) + 'see what takes the room.';
out.long = both([long], { tool: true });
out.longChars = long.length;
// what the stream itself marks as whole today (read here, not changed): a block whose last piece was not handed over
const ST = require('./app/features/models/claude-code/stream');
const marked = (pieces) => { const m = new ST.StreamMapper(); const se = (event) => m.feed({ type: 'stream_event', event });
  se({ type: 'message_start', message: { id: 'x' } }); se({ type: 'content_block_start', index: 0, content_block: { type: 'text' } });
  for (const p of pieces) se({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: p } });
  return se({ type: 'content_block_stop', index: 0 }).filter((e) => e.partial && e.whole).length; };
out.marked = [marked(['Let me look at the disk', ' now']), marked(['Let me look', ' at the disk.'])];
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-narration-")
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the replies ran with a stream of the test's own", False, (r.stderr or r.stdout)[-600:])
        return
    n = o["narration"]
    check("as it was: a sentence before a tool call waited for the call to be written out", n["before"]["said"] == ["Let me look at the disk."] and n["before"]["when"] == ["its event"], str(n["before"]))
    check("now it is said the moment its block ends", n["now"]["said"] == ["Let me look at the disk."] and n["now"]["when"] == ["block over"], str(n["now"]))
    check("...once: the block's own event does not say it again", len(n["now"]["said"]) == 1, str(n["now"]["said"]))
    check("...and the work is told of it and the record holds it exactly as before",
          n["now"]["narration"] == n["before"]["narration"] == ["Let me look at the disk."] and n["now"]["record"] == n["before"]["record"] == ["Let me look at the disk."]
          and n["now"]["parts"] == n["before"]["parts"] and n["now"]["replies"] == n["before"]["replies"], str(n))
    a = o["answer"]
    check("an answer of one sentence: said when its block ends, and not again when it ends as the answer",
          a["now"]["said"] == a["before"]["said"] == ["Forty gigabytes are free."] and a["now"]["when"] == ["block over"], str(a))
    check("...its end as an answer is told as before (the queue listens for it), and the record is the same",
          a["now"]["finals"] == a["before"]["finals"] == ["Forty gigabytes are free."] and a["now"]["record"] == a["before"]["record"]
          and a["now"]["narration"] == a["before"]["narration"] == [], str(a))
    for name, what in (("two", "two sentences before a tool call"), ("twoAnswer", "an answer of two sentences"), ("paras", "an answer of two paragraphs")):
        x = o[name]
        check(f"{what}: the same sentences, each once, in order", x["now"]["said"] == x["before"]["said"] and len(set(x["now"]["said"])) == len(x["now"]["said"]), str(x))
        check(f"{what}: the same record, the same word to the work, the same end as an answer",
              x["now"]["record"] == x["before"]["record"] and x["now"]["narration"] == x["before"]["narration"] and x["now"]["finals"] == x["before"]["finals"]
              and x["now"]["parts"] == x["before"]["parts"], str(x))
    check("the last of two sentences before a tool call no longer waits for the call either", o["two"]["now"]["when"][-1] == "block over" and o["two"]["before"]["when"][-1] == "its event", str(o["two"]))
    c = o["covered"]
    check("what a line of the wait already said is still left out (only the block's event knows it is narration)",
          c["now"]["said"] == c["before"]["said"] == [] and c["now"]["record"] == c["before"]["record"], str(c))
    c = o["coveredAnswer"]
    check("...and an answer that only looks like it is still said, once", c["now"]["said"] == c["before"]["said"] == ["Let me look at the disk."] and c["now"]["finals"] == c["before"]["finals"], str(c))
    g = o["long"]
    check("a narration too long to be said is still not said", o["longChars"] > 260 and g["now"]["said"] == g["before"]["said"] == [], str(g["now"]["said"])[:200])
    # (15 Dec 2026, later the same day: a block whose last piece ended on its full stop was already handed over and
    # got no mark, so that one still waited. The stream marks every block that ends: tests/cases/first_sentence_sooner.py)
    check("the stream marks the end of a block, whether or not its last words were already handed over", o["marked"] == [1, 1], str(o["marked"]))
