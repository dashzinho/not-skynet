"""14 Dec 2026: on the live benchmark an answer with no tool began to be spoken 0.9 to 1.4 s after the request, and
its first sentence waited for the second to END: the streaming session handed the text over only when a piece of it
held punctuation, and the app holds back the last sentence, which may still be growing. The text is now handed over
as soon as a new sentence has BEGUN after one that ended, so the first is said while the second is being written. What
counts as a sentence is not changed (voice/phrasing.js): the same sentences are said, sooner."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const ST = require('./app/features/models/claude-code/stream');
const feedText = (pieces, end) => {
  const m = new ST.StreamMapper(), per = [];
  const se = (event) => m.feed({ type: 'stream_event', event });
  se({ type: 'message_start', message: { id: 'x' } }); se({ type: 'content_block_start', index: 0, content_block: { type: 'text' } });
  for (const p of pieces) per.push(se({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: p } }).filter((e) => e.partial).map((e) => e.text));
  const out = { per };
  if (end) {
    out.stop = se({ type: 'content_block_stop', index: 0 });
    out.fin = se({ type: 'message_delta', delta: { stop_reason: 'end_turn' } });
  }
  return out;
};
const out = {};
out.two = feedText(['One.', ' Tw', 'o is', ' next.']).per;
out.decimal = feedText(['It is 3.', '5 GB', ' free on the disk']).per;
out.abbr = feedText(['Fruit, e.g', '.', ' apples', ' and pears']).per;
out.para = feedText(['Checking the fixtures', ' now.', '\n\n', 'Plan']).per;
out.quote = feedText(['He said "stop."', ' Then', ' left']).per;
out.mark = feedText(['Done.', ' **', 'Next', ' step']).per;
out.once = feedText(['Yes. No', 'w we wait', ' for it']).per;
const e = feedText(['One. Two', ' and three'], true);
out.endPer = e.per; out.stop = e.stop; out.fin = e.fin;
const e2 = feedText(['Just one sentence.'], true);
out.oneStop = e2.stop; out.oneFin = e2.fin;
// what is said: the same as of the finished answer, in the same pieces, at the earliest text that holds them
function make() {
  const h = {}, said = [];
  const J = { L: require('./app/core/engine/run/local'), settings: {}, s: { thinking: true, turnOpen: true, lastUserText: 'why is the sky blue' },
    P: { person: () => ({ He: 'They', s: '' }) }, log: () => {}, send: () => {}, setStatus: () => {}, setThinking: () => {}, hush: () => {}, tellEar: () => {},
    on: (ev, f) => { (h[ev] = h[ev] || []).push(f); }, emit: (ev, a) => { (h[ev] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); }, harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null };
  require('./app/core/mind/replies')(J);
  return { h, said, feed: (ev) => h.harness.forEach((f) => f(ev)) };
}
const speak = (pieces) => {
  const X = make(), m = new ST.StreamMapper(), when = [];
  X.h.request.forEach((f) => f({ text: 'x' }));
  const se = (event) => { for (const ev of m.feed({ type: 'stream_event', event })) X.feed(ev); };
  se({ type: 'message_start', message: { id: 'x' } }); se({ type: 'content_block_start', index: 0, content_block: { type: 'text' } });
  pieces.forEach((p, i) => { se({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: p } }); while (when.length < X.said.length) when.push(i); });
  se({ type: 'content_block_stop', index: 0 }); se({ type: 'message_delta', delta: { stop_reason: 'end_turn' } });
  return { said: X.said, when };
};
const whole = (text) => { const X = make(); X.h.request.forEach((f) => f({ text: 'x' })); X.feed({ k: 'text', text, final: true, id: 'w' }); return X.said.join(' '); };
const T = [['The sky is blue because air scatters blue light.', ' It', ' does so more than red.', ' That is all.'],
  ['It is 3.', '5 GB', ' free.', ' Mr.', ' Smith', ' said so, e.g.', ' yesterday.'],
  ['Version 2.', '0 is out.', ' Get', ' it.']];
// 15 Dec 2026: a block whose last piece ended on its full stop, then a tool call, then the answer
out.tool = (() => {
  const X = make(), m = new ST.StreamMapper(), at = {};
  X.h.request.forEach((f) => f({ text: 'x' }));
  const feed = (msg) => { for (const ev of m.feed(msg)) X.feed(ev); };
  const se = (event) => feed({ type: 'stream_event', event });
  const block = (id, text) => { se({ type: 'message_start', message: { id } }); se({ type: 'content_block_start', index: 0, content_block: { type: 'text' } });
    se({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text } }); at[id + ' written'] = X.said.slice(); se({ type: 'content_block_stop', index: 0 }); at[id + ' over'] = X.said.slice(); };
  block('n', 'Let me look at the disk.');
  feed({ type: 'assistant', message: { id: 'n', content: [{ type: 'text', text: 'Let me look at the disk.' }, { type: 'tool_use', id: 't1', name: 'Bash', input: { command: 'dir' } }] } });
  at.tool = X.said.slice();
  block('a', 'Forty gigabytes are free.');
  se({ type: 'message_delta', delta: { stop_reason: 'end_turn' } });
  feed({ type: 'result', subtype: 'success' });
  at.end = X.said.slice();
  return at;
})();
out.spoken = T.map((p) => { const s = speak(p); return { same: s.said.join(' ') === whole(p.join('')), said: s.said, when: s.when, plain: whole(p.join('')) }; });
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-first-")
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the stream mapper ran", False, (r.stderr or r.stdout)[-400:])
        return
    check("\"One.\" then \" Tw\": the text is handed over the moment the second sentence begins", o["two"][1] == ["One. Tw"], str(o["two"]))
    check("...and once per sentence begun, not with every piece after it", o["two"][2] == [] and o["once"] == [["Yes. No"], [], []], f'{o["two"]} {o["once"]}')
    check("\"It is 3.\" then \"5 GB\": a decimal is not a sentence that began (handed over as before, and no more)", o["decimal"] == [["It is 3."], [], []], str(o["decimal"]))
    check("a new paragraph, a closing quote and markdown before the first word are seen the same way",
          o["para"][3] == ["Checking the fixtures now.\n\nPlan"] and o["quote"][1] == ['He said "stop." Then'] and o["mark"][1] == [] and o["mark"][2] == ["Done. **Next"], f'{o["para"]} {o["quote"]} {o["mark"]}')
    check("an abbreviation is split where it always was, only sooner", o["abbr"][2] == ["Fruit, e.g. apples"], str(o["abbr"]))
    stop = [e for e in o["stop"] if e.get("partial")]
    check("a block that ends is handed over whole once more, marked as complete, before its end as the answer",
          len(stop) == 1 and stop[0]["text"] == "One. Two and three" and stop[0].get("whole") is True and stop[0]["id"] == "x:0"
          and [e.get("final") for e in o["fin"] if e["k"] == "text"] == [True], f'{o["stop"]} {o["fin"]}')
    # (15 Dec 2026: it was "not when everything of it was handed over already", and so a block that ended on its full
    # stop was never marked: the app went on holding its last sentence as "still growing")
    one = [e for e in o["oneStop"] if e.get("partial")]
    check("...also when everything of it was handed over already: the same text, and the mark",
          len(one) == 1 and one[0]["text"] == "Just one sentence." and one[0].get("whole") is True and len(o["oneFin"]) == 1 and o["oneFin"][0].get("final") is True, str(o["oneStop"]))
    t = o["tool"]
    check("a sentence that ends its block on its full stop is said when the block ends, not when the tool call has been written out",
          t["n written"] == [] and t["n over"] == ["Let me look at the disk."], str(t))
    check("...and nothing of it is said twice: by the call, by the answer after it, or by the end of the turn",
          t["tool"] == ["Let me look at the disk."] and t["a over"] == t["end"] == ["Let me look at the disk.", "Forty gigabytes are free."], str(t))
    for i, s in enumerate(o["spoken"]):
        check(f"answer {i + 1}: he says what he would say of the finished answer", s["same"], f'{s["said"]} | {s["plain"]}')
    a = o["spoken"][0]
    check("the first sentence is said when the second begins, not when it ends", a["when"][:2] == [1, 3], str(a["when"]))
    b = o["spoken"][1]
    check("a decimal and an abbreviation are said as they always were", b["said"][0].startswith("It is 3.5 GB free.") and not any(x.strip() in ("It is 3.", "5 GB free.") for x in b["said"]), str(b["said"]))
