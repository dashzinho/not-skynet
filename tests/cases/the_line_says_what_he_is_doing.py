"""20 Dec 2026: "The prebuilt phrases for when I ask something aren't great. They kill the immersion a bit because
most of the time they aren't really related." Counted over 218 spoken requests: of the 129 that needed a tool, the
first word written for the request was said for 45; for the rest the fallback came, a line drawn at random from a
list ("Coming up.", "Good one, let me look.", "Leave it with me."), and a long wait was filled with "Nearly there."
and "Almost done.", which nobody knew to be true. Now the fallback says what he is in fact doing, from the tool
that is at work ("Checking your calendar.", "Searching the web."); only when no tool is known is a plain line said,
from a short list with no quips in it; and no line claims how far along he is."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const S = require('./app/features/screen/status.js'), L = require('./app/features/voice/phrasing.js');
const out = {};
const T = [['WebSearch', { query: 'x' }], ['WebFetch', { url: 'https://example.com/a' }], ['mcp__abc__gmail_search_threads', {}], ['mcp__abc__calendar_list_events', {}], ['mcp__x__spotify_play', {}],
  ['Bash', { command: 'python "C:/p/abilities/look/weather.py" today' }], ['Bash', { command: 'python C:/p/abilities/sport/matches.py' }], ['Read', { file_path: 'C:/x/notes.md' }],
  ['Write', { file_path: 'C:/h/state/display/trip.html' }], ['Edit', { file_path: 'C:/x/a.py' }], ['Agent', {}]];
out.start = T.map(([n, i]) => S.startLine(n, i));
out.unknown = [S.startLine('Bash', { command: 'dir' }), S.startLine('ToolSearch', {}), S.startLine('', {})];
out.ackTool = [L.ack('working', 'put the trip on my calendar', { name: 'mcp__abc__calendar_list_events', input: {} }), L.ack('working', 'what is on tomorrow', { name: 'WebSearch', input: {} })];
out.ackPlain = [...new Set(Array.from({ length: 60 }, () => L.ack('working', 'do the thing for me')))].concat([...new Set(Array.from({ length: 60 }, () => L.ack('working', 'what is the thing')))]);
out.ackFr = L.ack('working', "qu'est-ce qu'il y a demain dans mon agenda ?", { name: 'mcp__abc__calendar_list_events', input: {} });
out.pools = require('./app/features/voice/phrases.json');
out.warm = S.allStartLines().every((x) => L.stockPhrases([]).includes(x));
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the phrasing runs", False, (r.stdout + r.stderr)[-400:])
        return
    s = o["start"]
    check("each kind of work has a line that says what it is: the web, a page, mail, the calendar, music, an ability by what it does, files, the display, a change, a helper",
          all(s) and "web" in s[0].lower() and "page" in s[1].lower() and "mail" in s[2].lower() and "calendar" in s[3].lower() and "music" in s[4].lower()
          and "weather" in s[5].lower() and "fixtures" in s[6].lower(), str(s))
    check("each is one short spoken sentence, with no name, number or file in it", all(re.fullmatch(r"[A-Z][a-z' ]{4,40}\.", x or "") and len(x.split()) <= 6 for x in s), str(s))
    check("a command that says nothing about itself has no such line", o["unknown"] == [None, None, None], str(o["unknown"]))
    check("the line said while he gets going is the tool's when one is at work", "calendar" in o["ackTool"][0].lower() and "web" in o["ackTool"][1].lower(), str(o["ackTool"]))
    quips = ["Coming up.", "Leave it with me.", "Good one, let me look.", "Hmm, let me see.", "Sure, doing that now.", "Let me find out."]
    check("with no tool known a plain line is said, and the quips are gone", o["ackPlain"] and not [q for q in quips if q in o["ackPlain"]] and len(o["ackPlain"]) <= 6, str(o["ackPlain"]))
    check("asked in another language, the line is in that language as before", not re.search(r"calendar", o["ackFr"], re.I), o["ackFr"])
    claims = re.compile(r"nearly|almost|won't be long|getting there|presque|quase|casi|quasi|manca poco|ça arrive", re.I)
    bad = [(lang, x) for lang, cats in o["pools"].items() if isinstance(cats, dict) for cat in ("slow", "slowSorry") for x in cats.get(cat, []) if claims.search(x)]
    check("no line for a long wait claims how far along he is, in any language", not bad, str(bad))
    check("the new lines are made ready with the other stock lines, so they are said at once", o["warm"] is True, "")
    rq = open(os.path.join(ROOT, "app", "core", "mind", "requests.js"), encoding="utf-8").read()
    check("the wait gives the tool a moment to show itself, and hands it to the line", "L.ack('working', J.s.lastUserText, toolNow)" in rq and "TOOL_WAIT" in rq, "")
