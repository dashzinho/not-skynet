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
const cutNote = (c) => /cut for length/.test(c.note('and tomorrow'));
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
    check("he cut in during that reply: the request has no \"cut for length\" note (the cut-in's own note is the one)", o["barge"] is False, str(o["barge"]))
    check("\"Hey Assistant\" that only pauses him is no cut-in: the note stays", o["heyAssistant"] is True, str(o["heyAssistant"]))
    check("a cut-in that was not him (a noise): the note is given back", o["notHim"] is True, str(o["notHim"]))
    check("\"wait\" said over it drops the note", o["wait"] is False, str(o["wait"]))
    check("a stop drops the note", o["stop"] is False, str(o["stop"]))
    check("a helper's report said whole in between: \"your last reply\" no longer names the older one",
          o["report"] == [["The backup has finished without errors."], False], str(o["report"]))
