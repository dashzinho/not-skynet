"""14 Dec 2026: the fastest answer of the mind is 0.9 s after the request (the live benchmark's floor for one step of
the model), and a sum needs none of it. When the WHOLE of what was said is two numbers and one operation ("what is
seventeen times twenty-three", "15 percent of 80"), the app works it out exactly and says it at once. Anything it
cannot be certain of is the mind's as before: a third number, "of that", a unit, a currency, a division by zero,
another language. And the mind is told with the next request what was answered without it, so "and half of that?"
has something to stand on."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

YES = [("what is seventeen times twenty-three", "391"), ("15 percent of 80", "12"), ("10 divided by 4", "2.5"), ("What's 2 plus 2?", "4"),
       ("how much is 100 minus 58", "42"), ("what is 3 minus 5", "-2"), ("what is 0.1 plus 0.2", "0.3"), ("what is 12 multiplied by 12", "144"),
       ("what is 9 over 3", "3"), ("10 divided by 3", "3.3333"), ("2 divided by 3", "0.6667"), ("what is 1 divided by 30000", "0.00003333"),
       ("what is one thousand two hundred and thirty-four plus five", "1239"), ("what is a hundred times a thousand", "100000"),
       ("what is nine hundred ninety nine thousand nine hundred ninety nine times nine hundred ninety nine thousand nine hundred ninety nine", str(999999 * 999999)),
       ("what is 7.5 percent of 200", "15"), ("what's 20% of 50", "10"), ("Hey Assistant, what is 6 times 7, please?", "42"), ("17 x 23", "391"),
       ("what is 2 + 2", "4"), ("what is 10 / 4", "2.5"), ("what is 10 - 4", "6"), ("what is %d times %d" % (10 ** 8 + 7, 10 ** 9 + 9), str((10 ** 8 + 7) * (10 ** 9 + 9))),
       ("what is 1.5 times 1.5", "2.25"), ("what is zero times nine", "0"), ("what is twelve divided by four", "3"), ("how much is fifty percent of nineteen", "9.5"),
       ("what is 5 minus 5", "0"), ("what is 0.5 minus 0.75", "-0.25"), ("what is 1 divided by 8", "0.125"), ("what is 2 divided by 7", "0.2857"),
       ("what is forty two plus fifty-eight", "100"), ("what is nineteen times nineteen", "361"), ("what is 100 divided by 3", "33.3333")]
NO = ["15 percent of that", "what is 2 plus 2 plus 2", "7 divided by 0", "what is 5 km times 3", "what is $5 times 3", "what is 5 euros plus 3 euros",
      "combien font deux plus deux", "quanto é dois mais dois", "what is 5 times", "times 3", "what is plus", "what is five", "what is 1,5 plus 2", "what is 1,000 plus 2",
      "what is twenty twenty plus one", "what is fifteen hundred plus one", "what is one two plus three", "what is hundred plus one", "what is 10 percent of 50 plus 5",
      "what is three times a day", "what is 9 to 5", "10 - 4", "12/25", "what is 2 times 3 dollars", "what is 20 percent off 80", "what is half of ten", "what is minus 5 plus 3",
      "what is 1e3 plus 1", "what is 0 divided by 0", "what is 5 times x", "what is two plus", "add 2 and 2 to the list", "what is %d plus 1" % (10 ** 12 + 5), "what is seven divided by zero",
      "what is ten plus ten percent", "what is the time plus two hours", "what is twenty-three twenty plus 1", "what is ninety twenty plus 1", "what is one hundred hundred plus 1", "what is thousand thousand plus 1",
      "what is one and two plus 3", "what is twenty and one plus 3", "what is a plus 1", "what is ten one plus 1", "what is 1.2.3 plus 1", "what is .5 plus 1", "what is 5. plus 1",
      "what is two thousand thousand plus 1", "what is one hundred and plus 1", "what is 2 times 3 times", "what is 2 plus 2 equal to", "what is the 2 plus 2", "2 plus 2 is five right", "what is 12 over 4 pm"]

JS = r"""const I = require('./app/core/mind/intents.js'), L = require('./app/core/engine/run/local');
const data = JSON.parse(process.argv[1]), out = {};
out.yes = data.yes.map((t) => { const r = I.localIntent(t); return r ? [r.speak || null, r.local ? r.local.a : null] : null; });
out.no = data.no.map((t) => { const r = I.localIntent(t); return r && (r.local || r.speak) ? r.speak : null; });
out.other = [I.localIntent('what time is it'), I.localIntent('what is the date')].map((r) => !!(r && r.speak && !r.local));
// the mind hears of it with the next request, once
const F = require('./app/core/mind/facts');
const h = {}; const J = { settings: {}, log: () => {}, L, on: (e, f) => { (h[e] = h[e] || []).push(f); } }; F(J, { statfs: null, drives: [] });
const ask = (text, quiet) => { const req = { text, prefix: [], wait: [], quiet: !!quiet }; h['request:compose'].forEach((f) => f(req)); return req.prefix; };
I.takeLocal();
out.before = ask('and half of that?');
I.localIntent('What is seventeen times twenty-three?');
out.quiet = ask('[Scheduled task] check the mail', true);
out.next = ask('and half of that?');
out.again = ask('thanks');
I.localIntent('what is 2 plus 2'); I.localIntent('10 divided by 3'); I.localIntent('what time is it');
out.two = ask('add them up');
I.localIntent('what is 2 plus 2'); const real = Date.now; Date.now = () => real() + 11 * 60e3; out.stale = ask('and now?'); Date.now = real;
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-sums-")
    r = subprocess.run(["node", "-e", JS, json.dumps({"yes": [t for t, _ in YES], "no": NO})], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the local sums ran", False, (r.stderr or r.stdout)[-400:])
        return
    got = {t: (o["yes"][i] or [None, None])[1] for i, (t, _) in enumerate(YES)}
    for t, want in YES[:6]:
        check(f"\"{t}\" is {want}, said by the app itself", got[t] == want, str(got[t]))
    wrong = [(t, want, got[t]) for t, want in YES if got[t] != want]
    check("every sum of two numbers is exact: whole numbers of any size, decimals, percentages", not wrong, str(wrong[:6]))
    said = {t: (o["yes"][i] or [None])[0] for i, (t, _) in enumerate(YES)}
    four = ("what is seventeen times twenty-three", "what is 3 minus 5", "10 divided by 3", "10 divided by 4")
    check("it is said as a person would: the number, \"minus\" for a negative one, \"about\" when a division was rounded",
          [said[t] for t in four] == ["391.", "Minus 2.", "About 3.3333.", "2.5."], str([said[t] for t in four]))
    for t in NO[:3]:
        check(f"\"{t}\" is the mind's", o["no"][NO.index(t)] is None, str(o["no"][NO.index(t)]))
    given = [(t, o["no"][i]) for i, t in enumerate(NO) if o["no"][i] is not None]
    check("anything it cannot be certain of is the mind's: a unit, a currency, a third number, another language, a number said loosely", not given, str(given[:6]))
    check("the time and the date are answered as before", o["other"] == [True, True], str(o["other"]))
    n = (o["next"] or [""])[0]
    check("the next request tells the mind what was answered without it", len(o["next"]) == 1 and "nswered locally just before" in n and "What is seventeen times twenty-three?" in n and "391" in n and "→" in n, n)
    check("...once, and only when there was something", o["before"] == [] and o["again"] == [], f'{o["before"]} {o["again"]}')
    check("...not spent on a routine's own request", o["quiet"] == [], str(o["quiet"]))
    check("...the sums since the last request, each of them, and only sums", len(o["two"]) == 1 and "2 plus 2" in o["two"][0] and "3.3333" in o["two"][0] and "time" not in o["two"][0], str(o["two"]))
    check("...not ten minutes later", o["stale"] == [], str(o["stale"]))
