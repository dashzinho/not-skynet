"""15 Dec 2026, review: the note that tells the mind its last reply was cut for length could contradict a cut-in, or
name the wrong reply. It was set when the shortened reply was queued and cleared only by his next own request. He cut
in during that reply: the request carried "you were saying ..." and "they heard it up to ..." together. A helper's
report was said in between: "your last reply" then quoted the one before it. The note is dropped by a cut-in (whose
own note wins), by "wait", by a stop, and when a later reply is said whole; with none of those it is told as before."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from replyworld import WORLD  # noqa: E402

JS = WORLD + r"""
const real = Date.now; let skew = 0; Date.now = () => real() + skew;
const LONG = Array.from({ length: 12 }, (_, i) => `Point number ${i + 1} is about the harbour and the ships that come in there every single morning.`).join(' ');
const cutNote = (c) => /Of your last reply they heard/.test(c.note('and tomorrow'));
const out = {};
{ const c = world(); c.ask('how is the port'); c.answer(LONG); c.end(); out.plain = [c.logs.some((l) => /^shortened /.test(l)), cutNote(c), cutNote(c)]; }
{ const c = world(); c.ask('how is the port'); c.answer(LONG); c.J.emit('addressed', { barge: true }); c.end(); out.barge = cutNote(c); }
{ const c = world(); c.ask('how is the port'); c.answer(LONG); c.J.emit('addressed', { barge: false }); c.end(); out.heyAssistant = cutNote(c); }
{ const c = world(); c.ask('how is the port'); c.answer(LONG); c.J.emit('addressed', { barge: true }); c.J.emit('barge:false'); c.end(); out.notHim = cutNote(c); }
{ const c = world(); c.ask('how is the port'); c.answer(LONG); c.end(); c.J.turn.hushed(); out.wait = cutNote(c); }
{ const c = world(); c.ask('how is the port'); c.answer(LONG); c.J.emit('cancelled'); c.end(); out.stop = cutNote(c); }
{ const c = world(); c.ask('how is the port'); c.answer(LONG); c.end();
  const n = c.said.length; skew += 60e3;                          // (a minute later, with nobody talking)
  c.answer('The backup has finished without errors.'); c.end();
  out.report = [c.said.slice(n), cutNote(c)]; }
const NEVER = /Not a word of this reply.*The ferry leaves at nine/;
{ const c = world(); c.ask('when is the ferry'); c.J.emit('addressed', { barge: true }); c.answer('The ferry leaves at nine.'); c.end(); out.never = [NEVER.test(c.note('and tomorrow')), NEVER.test(c.note('and on Sunday'))]; }
{ const c = world(); c.ask('when is the ferry'); c.J.emit('addressed', { barge: true }); c.J.emit('cancelled'); c.answer('The ferry leaves at nine.'); c.end(); out.neverStopped = NEVER.test(c.note('and tomorrow')); }
{ const c = world(), id = 'q1', two = (p, q) => { c.ask('a note for Robin, please'); c.J.emit('harness', { k: 'text', text: `${p}\n\n`, final: false, partial: true, id }); c.J.emit('harness', { k: 'text', text: `${p}\n\n> ${q}`, final: true, id }); c.end(); return c.said.join(' '); };
  out.quoted = two('Looser, then. "Robin, thanks for the soup, it was great. See you soon." Shall I send it?', 'Robin, thanks for the soup, it was great. See you soon.'); }
{ const c = world(), id = 'q2', p = 'I would send: "Running ten minutes late, sorry, see you there."', q = `${p}\n\n> Running ten minutes late, sorry, see you there.\n\nShall I send it?`;
  c.ask('tell Robin I am late'); c.J.emit('harness', { k: 'text', text: `${p}\n\n`, final: false, partial: true, id }); c.J.emit('harness', { k: 'text', text: q, final: true, id }); c.end(); out.draft = c.said.join(' '); }
{ const c = world(), id = 'q3'; c.ask('how is the port'); c.J.emit('addressed', { barge: true }); c.end(); c.ask('look at the ferries'); c.J.emit('harness', { k: 'text', text: 'Let me look at that.', final: false, id: 'n1' });
  c.J.turn.hushed(); c.J.emit('harness', { k: 'text', text: 'The ferry leaves at nine.', final: true, id }); c.end(); out.hushed = NEVER.test(c.note('what time is it')); }
{ const w = (t, stop) => { const c = world(), told = []; c.J.tellEar = (x) => { if (/^works/.test(x)) told.push(x); }; c.ask(t); if (stop) c.J.emit('cancelled'); else { c.answer('The ferry leaves at nine.'); c.end(); } return told; };
  out.works = [w('when is the ferry'), w('[They said nothing to that. Go on.]'), w('when is the ferry', true).at(-1)]; }
{ const c = world(); c.ask('when is the ferry'); c.answer('The ferry leaves at nine.'); c.end(); out.wasSaid = NEVER.test(c.note('and tomorrow')); }
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-cutnote-")
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the test ran", False, (r.stderr or r.stdout)[-600:])
        return
    check("a reply cut for length is told to the mind with his next request, once", o["plain"] == [True, True, False], str(o["plain"]))
    check("a reply that came while they talked over him, and was never said: he is told once that nobody heard it", o["never"] == [True, False], str(o["never"]))
    check("...not after a stop, nor of one that was said", o["neverStopped"] is False and o["wasSaid"] is False, str([o["neverStopped"], o["wasSaid"]]))
    check("...the question below it is still said, or nobody knows he waits for a yes", o["draft"].count("ten minutes late") == 1 and o["draft"].endswith("Shall I send it?"), str(o["draft"]))
    check("what they silenced with \"enough\" is not handed back as unheard", o["hushed"] is False, str(o["hushed"]))
    check("his hearing knows while he is at work on words of theirs, not on a note of the app's own, and not after a stop",
          o["works"][0][:1] == ["works 30"] and o["works"][0][-1] == "works 3" and o["works"][1] == [] and o["works"][2] == "works 0", str(o["works"]))
    check("a message he has said and written out below it is heard once", o["quoted"].count("thanks for the soup") == 1 and "Shall I send it?" in o["quoted"], str(o["quoted"]))
    check("he cut in during that reply: the request has no note of a cut for length (the cut-in's own note is the one)", o["barge"] is False, str(o["barge"]))
    check("\"Hey Assistant\" that only pauses him is no cut-in: the note stays", o["heyAssistant"] is True, str(o["heyAssistant"]))
    check("a cut-in that was not him (a noise): the note is given back", o["notHim"] is True, str(o["notHim"]))
    check("\"wait\" said over it drops the note", o["wait"] is False, str(o["wait"]))
    check("a stop drops the note", o["stop"] is False, str(o["stop"]))
    check("a helper's report said whole in between: \"your last reply\" no longer names the older one",
          o["report"] == [["The backup has finished without errors."], False], str(o["report"]))
