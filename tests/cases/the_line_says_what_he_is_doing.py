"""The line said while they wait says what he is in fact doing, from the tool that is at work ("Checking your calendar.",
"Searching the web."), or it is not said. It was drawn at random from a list once ("Coming up.", "Leave it with me."),
and then it said things that were not so: "Writing that down." after a remark in passing, "Checking your calendar." while
an entry was being made there, "Having a look." for his own notes, "Starting on that." for a helper sent off. Only when
no tool says anything is a plain line said, from a short list with no quips and no promise in it; and no line claims
how far along he is."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path');
const S = require('./app/features/screen/status.js'), L = require('./app/features/voice/phrasing.js');
const out = {};
const T = [['WebSearch', { query: 'x' }], ['WebFetch', { url: 'https://example.com/a' }], ['mcp__abc__gmail_search_threads', {}], ['mcp__abc__calendar_list_events', {}], ['mcp__x__spotify_play', {}],
  ['Bash', { command: 'python "C:/p/abilities/look/weather.py" today' }], ['Bash', { command: 'python C:/p/abilities/sport/matches.py' }], ['Read', { file_path: 'C:/x/notes.md' }],
  ['Bash', { command: 'python app/features/presence/agenda.py tomorrow' }], ['Write', { file_path: 'C:/h/state/display/trip.html' }]];
out.start = T.map(([n, i]) => S.startLine(n, i));
const P = require('./app/core/engine/settings/paths.js');
const own = (...p) => path.join(...p).replace(/\\/g, '/');
out.own = [['Read', { file_path: path.join(P.BRAIN, 'profile.md') }], ['Read', { file_path: own(P.KNOWLEDGE, 'sam.md') }], ['Grep', { pattern: 'kite', path: own(P.STATE, 'logs') }], ['Read', { file_path: own(P.ROOT, 'app', 'x.js').toUpperCase() }],
  ['Glob', { pattern: '*.md' }], ['Read', { file_path: 'notes/sam.md' }], ['Read', {}], ['Read', undefined]].map(([n, i]) => [S.startLine(n, i), S.slowLines(n, i)]);
out.theirs = [S.startLine('Read', { file_path: P.ROOT + '-photos/a.md' }), S.startLine('Grep', { path: '/d/choir' }), !!S.slowLines('Read', { file_path: 'D:/choir/songs.md' })];
out.silent = [['Edit', { file_path: 'D:/x/a.py' }], ['Write', { file_path: 'D:/x/a.md' }], ['Agent', {}], ['Task', {}], ['Skill', {}], ['SendMessage', {}],
  ['Bash', { command: 'python app/core/mind/agenda.py add' }], ['Bash', { command: 'python app/features/reminders/nudge.py add x' }], ['Bash', { command: 'python app/x/background.py go' }], ['Bash', { command: 'python app/x/pages.py' }], ['Bash', { command: 'python D:/x/constructor.py' }],
  ...['calendar_create_event', 'calendar_update_event', 'calendar_delete_event', 'calendar_respond_to_event', 'gmail_send_message', 'gmail_create_draft', 'gmail_label_thread', 'gmail_trash_message', 'gmail_mark_read', 'gmail_reply', 'files-copy-doc', 'drive_moveFile', 'sheets_append_add'].map((n) => [`mcp__abc__${n}`, {}])]
  .map(([n, i]) => [n, i && i.command, S.startLine(n, i)]).filter((x) => x[2]);
out.reads = ['gmail_search_threads', 'gmail_get_thread', 'calendar_list_events', 'drive_read_address'].map((n) => S.startLine(`mcp__abc__${n}`, {}));
const mail = ['mcp__abc__gmail_search_threads', {}], cal = ['mcp__abc__calendar_list_events', {}];
out.fits = [['What were those two mails?', ...cal], ['What is on my calendar?', ...mail], ['What were those two mails?', ...mail], ['What did Robin want?', ...cal], ['Is the mail about the meeting there?', ...cal], ['Any mail?', 'WebSearch', {}]].map((a) => S.fitsAsked(...a));
out.unknown = [S.startLine('Bash', { command: 'dir' }), S.startLine('ToolSearch', {}), S.startLine('', {})];
out.ackTool = [L.ack('working', 'put the trip on my calendar', { name: 'mcp__abc__calendar_list_events', input: {} }), L.ack('working', 'what is on tomorrow', { name: 'WebSearch', input: {} })];
out.ackPlain = [...new Set(Array.from({ length: 60 }, () => L.ack('working', 'do the thing for me')))].concat([...new Set(Array.from({ length: 60 }, () => L.ack('working', 'what is the thing')))]);
out.ackFr = L.ack('working', "qu'est-ce qu'il y a demain dans mon agenda ?", { name: 'mcp__abc__calendar_list_events', input: {} });
out.pools = require('./app/features/voice/phrases.json');
out.warm = S.allStartLines().every((x) => L.stockPhrases([]).includes(x));
console.log(JSON.stringify(out));
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT,
                       env={**os.environ, "NOTSKYNET_HOME": tempfile.mkdtemp(prefix="assistant-line-")})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the phrasing runs", False, (r.stdout + r.stderr)[-400:])
        return
    s = o["start"]
    check("each kind of work has a line that says what it is: the web, a page, mail, the calendar, music, an ability by what it does, files, the display",
          all(s) and "web" in s[0].lower() and "page" in s[1].lower() and "mail" in s[2].lower() and "calendar" in s[3].lower() and "music" in s[4].lower()
          and "weather" in s[5].lower() and "fixtures" in s[6].lower(), str(s))
    check("each is one short spoken sentence, with no name, number or file in it", all(re.fullmatch(r"[A-Z][a-z' ]{4,40}\.", x or "") and len(x.split()) <= 6 for x in s), str(s))
    check("...their calendar among the abilities, and the display", s[8:] == ["Checking your calendar.", "Putting that on screen."], str(s[8:]))
    check("his own notes, settings and program, and a name with no folder: no line at all, not even in a long wait", o["own"] == [[None, None]] * 8, str(o["own"]))
    check("...somebody's own files beside them have one", o["theirs"] == ["Having a look.", "Having a look.", True], str(o["theirs"]))
    check("nothing is said of a change, a note, a helper, or anything made, sent, moved or deleted through a connection", o["silent"] == [], str(o["silent"]))
    check("...what is only read there has its line", all(o["reads"]), str(o["reads"]))
    check("a command that says nothing about itself has no such line", o["unknown"] == [None, None, None], str(o["unknown"]))
    check("the line said while he gets going is the tool's when one is at work", "calendar" in o["ackTool"][0].lower() and "web" in o["ackTool"][1].lower(), str(o["ackTool"]))
    quips = ["Coming up.", "Leave it with me.", "Good one, let me look.", "Hmm, let me see.", "Sure, doing that now.", "Let me find out.", "On it.", "Okay, one moment."]
    check("with no tool known a plain line is said, and the quips are gone", o["ackPlain"] and not [q for q in quips if q in o["ackPlain"]] and len(o["ackPlain"]) <= 6, str(o["ackPlain"]))
    check("asked in another language, the line is in that language as before", not re.search(r"calendar", o["ackFr"], re.I), o["ackFr"])
    claims = re.compile(r"nearly|almost|won't be long|getting there|presque|quase|casi|quasi|manca poco|ça arrive", re.I)
    bad = [(lang, x) for lang, cats in o["pools"].items() if isinstance(cats, dict) for cat in ("slow", "slowSorry") for x in cats.get(cat, []) if claims.search(x)]
    check("no line for a long wait claims how far along he is, in any language", not bad, str(bad))
    check("the new lines are made ready with the other stock lines, so they are said at once", o["warm"] is True, "")
    promises = re.compile(r"on it\b|m'en occupe|c'est parti|laisse-moi|tratar disso|deixa comigo|me pongo|en ello|me ne occupo|lascia fare", re.I)
    bad = [(lang, x) for lang, cats in o["pools"].items() if isinstance(cats, dict) for x in cats.get("working", []) if promises.search(x)]
    check("no plain line promises that the thing asked for is being done, in any language: a question or a no may follow", not bad and all(cats.get("working") for cats in o["pools"].values() if isinstance(cats, dict) and "slow" in cats), str(bad))
    check("a line about the calendar is not said to a question about mail, nor the other way; where they name neither, or both, it stands", o["fits"] == [False, False, True, True, True, True], str(o["fits"]))
