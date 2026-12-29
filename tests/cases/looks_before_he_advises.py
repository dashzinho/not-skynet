"""28 Dec 2026: "does he really use the brain?" In four days he had looked into it for 4 of 236 requests: only talk of the past
("last time", "you said") was looked up. What is asked about their life, plans and things now brings the pages it is clearly
about; what is to be done ("open the latest episode") looks nothing up, and the days and the talk never come along for a word."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DO = ["Open the latest episode of Harbour Lights", "Okay, that's nice. Nova, can you now open the latest episode?", "Can you dock it?", "Nova, play some music", "Uh, can you close the visualization?", "go to sleep",
      "No, don't do it", "Yes, please.", "Thank you", "Can you put it in the background?"]
ASK = {"What should I do with my garden this spring?": "garden spring", "Which bike should I buy?": "bike buy", "Nova, how is the boat trip going?": "boat trip going", "When is Lena's birthday?": "lena birthday"}
JS = r"""const cp = require('child_process'), h = {}, asked = [], logs = [], lit = []; let out = '';
cp.execFile = (exe, args, o, cb) => { asked.push(args.slice(1)); setImmediate(() => cb && cb(null, out, '')); return { on() {} }; }; cp.spawn = () => ({ on() {} });
require('./app/core/memory/record/autorecall.js')({ P: { APP: 'none', PY: 'none', assistant: () => 'Nova', product: () => ({ assistant: 'Assistant' }) }, on: (e, f) => { h[e] = f; }, log: (t) => logs.push(t), emit: (e, x) => lit.push(x) });
const say = async (text) => { asked.length = 0; const r = { text, prefix: [], wait: [] }; h['request:compose'](r); await Promise.all(r.wait); return [asked[0] || null, r.prefix]; };
(async () => { const [DO, ASK] = JSON.parse(process.argv[1]), o = { do: [], ask: [] }; for (const t of DO) o.do.push((await say(t))[0]); for (const t of ASK) o.ask.push((await say(t))[0]);
  out = '2 passages about: garden\n\n--- research | 2026-12-01 | topics/garden.md: Garden (score 9.1)\n# Garden\nThe garden gets beans in April.\n\n--- profile | 2026-12-01 | topics/money.md (personal): Money (score 5)\n# Money\nThe garden cost 400.';
  o.first = (await say('What about the garden?'))[1]; o.again = (await say('And the garden, is it big?'))[1]; h['session:start'](); o.fresh = (await say('And the garden, is it big?'))[1].length; o.lit = lit[0]; o.past = (await say('What did we decide about the garden fence?'))[0];
  console.log(JSON.stringify(o)); process.exit(0); })();"""
PAGES = {"garden": "# Garden\n\nBeans in April, tomatoes in May. The bike stands in the shed.", "bikes": "# Bikes\n\nA bike for the hills: the blue one, 900, to buy in May.", "lena-moor": "# Lena Moor\n\nHer birthday is on 4 March. She likes boats.",
         "weather": "# Weather\n\nWarm in spring."}
PY = r"""import json, os, sys
sys.path[:0] = [sys.argv[1] + '/app/core/engine/settings', sys.argv[1] + '/app/core/memory/record']
import search
print(json.dumps([[os.path.basename(x['where'])[:-3] for x in search.topics(q)] for q in json.loads(sys.argv[2])]))"""


def run(check):
    r = subprocess.run(["node", "-e", JS, json.dumps([DO, list(ASK)])], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return check("the lookup runs", False, (r.stderr or r.stdout)[-400:])
    check("what is to be done looks nothing up", not any(o["do"]), str([(t, a) for t, a in zip(DO, o["do"]) if a]))
    check("what is asked about their things is looked up by its own words, among the pages", [a and a[0] for a in o["ask"]] == list(ASK.values()) and all("--topics" in a for a in o["ask"]), str(o["ask"]))
    said = " ".join(o["first"])
    check("the page comes with the request; of a private one only that it is there", "beans in April" in said and "400" not in said and "private" in said, said)
    check("not twice in one conversation, and again in a new one", o["again"] == [] and o["fresh"] == 1, str([o["again"], o["fresh"]]))
    check("the pages light up on his screen", o["lit"] == ["garden", "money"], str(o["lit"]))
    check("talk of the past is searched for as before, in the talk too", o["past"] and "--topics" not in o["past"] and "--floor" in o["past"], str(o["past"]))
    home = tempfile.mkdtemp(prefix="topics-")
    os.makedirs(os.path.join(home, "brain", "notes")); os.makedirs(os.path.join(home, "brain", "days"))
    for n, t in PAGES.items():
        open(os.path.join(home, "brain", "notes", n + ".md"), "w", encoding="utf-8").write(t)
    open(os.path.join(home, "brain", "days", "2026-12-01.md"), "w", encoding="utf-8").write("# Day\n\nThe garden, the bike, the birthday of Lena and the evening check.")
    asks = ["garden spring", "bike buy", "lena birthday", "evening check", "zebra"]
    r = subprocess.run([sys.executable, "-B", "-c", PY, ROOT, json.dumps(asks)], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return check("the pages are searched", False, (r.stderr or r.stdout)[-500:])
    check("each finds the page it is about first", [x[:1] for x in o[:3]] == [["garden"], ["bikes"], ["lena-moor"]], str(o))
    check("a day's page never comes along for a word, and nothing is nothing", o[3:] == [[], []], str(o))
    rule = open(os.path.join(ROOT, "app", "core", "memory", "record", "shared.md"), encoding="utf-8").read()
    check("he is told to look before he advises, and not for something to do", "Look before you advise" in rule and "nothing to look up" in rule)
