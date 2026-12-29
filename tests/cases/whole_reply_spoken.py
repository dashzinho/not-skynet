"""22 Nov 2026: "Why did you struggle with WhatsApp?" was answered with a numbered list in paragraphs and only the
opening line, "Three things tripped me up", was said. A final reply speaks all its prose (a list as plain sentences);
only code, commands and tables stay in the terminal, and a trimmed answer keeps its closing question."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = r"""
const { spokenPart, cleanForSpeech } = require('./app/core/engine/settings/text');
const L = require('./app/features/voice/phrasing');
const say = (t, f) => cleanForSpeech(spokenPart(t, f));
const real = "Three things tripped me up, and only the first is a real bug in my WhatsApp tool.\n\n1. **Opening Sam's chat.** The search found the chat, but my check never saw the name\n2. **No call command.** My tool can't start a call.\n3. **Clicking the wrong window.** Nothing was harmed.\n\nDo you want me to fix the open-chat check?";
const code = "Here is the command.\n\n```\nnpm install\n```\n\n    git push\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nThat's it.";
const long = Array.from({ length: 30 }, (_, i) => `This is filler sentence number ${i} with a few words.`).join(' ') + ' Want me to carry on?';
console.log(JSON.stringify({ real: say(real, true), code: say(code, true), narr: spokenPart('Opening WhatsApp first.\n\nMore.', false),
  long: L.shorten(long, 'why did that happen', 1400) }));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("loads", False, r.stderr[-300:]); return
    check("all three points of a listed answer are said", all(x in o["real"] for x in ("Opening Sam's chat", "No call command", "Clicking the wrong window")), o["real"])
    check("the list reads as sentences (no numbers, no stars, full stops added)", "1." not in o["real"] and "*" not in o["real"] and "saw the name. No call" in o["real"], o["real"])
    check("its closing question is said", o["real"].endswith("open-chat check?"), o["real"])
    check("code, commands and tables stay in the terminal", o["code"] == "Here is the command. That's it.", o["code"])
    check("narration before a tool call is still one short line", o["narr"] == "Opening WhatsApp first.", o["narr"])
    check("a trimmed answer keeps its closing question", o["long"].endswith("Want me to carry on?") and "number 29" not in o["long"], o["long"][-120:])
    whole_reply(check)
    addresses(check)


# 15 Dec 2026, a week of 333 spoken replies: 28 went past 75 words, and in 14 of them the answer itself was within
# the limit: the limit was each text block's, so what he said before the answer ("let me look at ...") never counted.
# The words already said in a reply now count against what its answer may hold; the answer keeps its first two
# sentences or thirty words, whichever is more, whatever was said before it.
REPLY_JS = r"""
const N1 = 'Let me look at the build log first, because the last three runs all stopped in the same place and I want to see whether it is the same step every time before I say anything about it.';
const N2 = 'The log is long, so I am reading only the end of it now, where the compiler gives up and prints the file it could not find on the disk at all today.';
const S = (i) => `Point ${i} is that the missing file comes from the cache this time.`;
const FINAL = [1, 2, 3, 4].map(S).join(' ');
const out = {};
let c = world();
c.ask('why did the build fail'); c.narrate(N1); c.answer(FINAL); c.end();
out.one = { words: c.words(), said: c.said.slice(), log: c.logs.filter((l) => /^shortened /.test(l)) };
// (nothing said before it: the answer is as long as it always was)
c = world();
c.ask('why did the build fail'); c.answer(FINAL); c.end();
out.alone = c.said.join(' ') === FINAL;
// (much said before it: the answer still gets its first two sentences)
c = world();
c.ask('why did the build fail'); c.narrate(N1); c.narrate(N2); c.answer(FINAL); c.end();
out.floor = c.said[c.said.length - 1];
out.floorWant = [S(1), S(2)].join(' ');
// (a short answer after a long narration is said whole: thirty words at least)
c = world();
c.ask('why did the build fail'); c.narrate(N1); c.narrate(N2); c.answer('It is the cache. I cleared it and the build passes now. Nothing else was wrong.'); c.end();
out.short = c.said[c.said.length - 1];
// (asked to explain: no limit, whatever was said before)
c = world();
c.ask('explain in detail why the build failed'); c.narrate(N1); c.answer(FINAL); c.end();
out.long = c.said[c.said.length - 1] === FINAL;
const L = require(path.join(root, 'app/features/voice/phrasing.js'));
out.pure = [L.shorten(FINAL, 'why did the build fail', 1400, { used: 40 }), L.fits(L.sentences(FINAL), 'why did the build fail', 1400, { used: 40 }), L.fits(L.sentences(FINAL), 'why did the build fail', 1400, {})];
console.log(JSON.stringify(out)); process.exit(0);
"""


def whole_reply(check):
    from replyworld import WORLD
    home = tempfile.mkdtemp(prefix="assistant-wholereply-")
    r = subprocess.run(["node", "-e", WORLD + REPLY_JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the reply's length ran", False, (r.stderr or r.stdout)[-400:]); return
    one = o["one"]
    check("what was said before the answer counts against its length: the reply stays within the limit",
          one["words"] <= 75 and len(one["said"]) == 2 and one["said"][1].startswith("Point 1 is that") and "Point 4" not in one["said"][1], f'{one["words"]} words: {one["said"][1:]}')
    check("...and the cut is written down, in numbers", len(one["log"]) == 1 and one["log"][0].startswith("shortened 52 to 26 words") and "said before it" in one["log"][0], str(one["log"]))
    check("with nothing said before it the answer is as long as it was", o["alone"] is True, "")
    check("however much was said before it, the answer keeps its first two sentences", o["floor"] == o["floorWant"], o["floor"])
    check("...and a short answer is said whole", o["short"] == "It is the cache. I cleared it and the build passes now. Nothing else was wrong.", o["short"])
    check("asked to explain, nothing is taken off", o["long"] is True, "")
    check("speech that starts before the answer is finished stops at the same sentence", o["pure"][1] == 2 and o["pure"][2] == 4 and o["pure"][0].endswith("Point 2 is that the missing file comes from the cache this time."), str(o["pure"]))


# 15 Dec 2026, the same week: an address written without "https://" was read out, its path letter by letter.
def addresses(check):
    js = r"""
const { cleanForSpeech } = require('./app/core/engine/settings/text');
console.log(JSON.stringify(['It is on example.com/docs/a1b2-c3. Have a look.', 'See www.example.org/x/y, then tell me.', 'I read (docs.example.net/3/library).',
  'Open notes.txt and app/core/engine/settings/text.js, e.g. now.', 'Zalando.fr is fine and/or 3.5/4.', 'The page https://example.com/a/b is up.'].map(cleanForSpeech)));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("addresses ran", False, r.stderr[-300:]); return
    check("an address without its https is said as the site, not its path", o[0] == "It is on example.com. Have a look." and o[1] == "See example.org, then tell me." and o[2] == "I read (docs.example.net).", str(o[:3]))
    check("a file, a folder, a site alone and a fraction are left as they were", o[3] == "Open notes.txt and app/core/engine/settings/text.js, e.g. now." and o[4] == "Zalando.fr is fine and/or 3.5/4.", str(o[3:5]))
    check("a full address is still not read out at all", o[5] == "The page is up.", o[5])
