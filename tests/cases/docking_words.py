"""25 Dec 2026: of 200 ways to ask for an app to be docked or taken off, 148 went to the mind (ten seconds and more),
"dock Claude" opened a terminal, "remove Claude from your screen" closed the assistant's own page, and "type hello in
Claude" typed "hello in Claude" wherever the cursor was. Each sentence here goes in where a heard sentence does
(mind/requests.js), with the real dictation, screen pilot and local commands; what they would start is written down
and nothing is started. The apps and what is docked are made up."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const cp = require('child_process'), fs = require('fs'), path = require('path');
const tool = (a) => a.slice(1).join(' '), deep = (d) => `screen ${d.back ? 'back' : 'front'} ${d.all ? 'all' : d.name || ''}`.trim();
let did = '';
// nothing is started: every program that would be is only written down
cp.execFile = (exe, args, opts, cb) => { const f = path.basename(String((args || [])[0] || '')); if (f === 'typetext.py' && args[1] === 'type') did = `typed: ${args[2]}`; if (typeof cb === 'function') setImmediate(() => cb(new Error('not in a test'), '')); return { on() {}, kill() {} }; };
for (const k of ['exec', 'spawn', 'spawnSync', 'execSync', 'execFileSync', 'fork']) cp[k] = () => { throw new Error('nothing is started in this test'); };
const P = require('./app/core/engine/settings/paths.js');
fs.mkdirSync(P.data('cache'), { recursive: true });
fs.writeFileSync(P.data('cache', 'apps-known.json'), JSON.stringify({ names: ['chrome', 'spotify', 'calculator', 'settings', 'youtube'], links: ['zotero', 'paint shop', 'google chrome', 'nvidia control panel', 'photos', 'maps', 'clock', 'mail', 'paint'] }));
const L = require('./app/core/engine/run/local.js'), PL = require('./app/core/mind/pilot.js'), LOOK = require('./app/features/screen/look.js'), I = require('./app/core/mind/intents.js');
const J = { P, L, settings: {}, s: { thinking: false, turnOpen: false, lastOut: 0, lastSubmit: 0, earState: 'standby' }, turn: { takeCutOff: () => '' }, abilities: { tool: (f) => require('./app/core/engine/plugs/abilities').tool(f) },
  log() {}, on() {}, emit() {}, say: () => true, send() {}, tellEar() {}, isSpeaking: () => false, isMuted: () => false, lastSayAt: () => 0, recentSaid: () => [], route() {}, hush() {}, sessionUp: () => false, sessionReady: () => false,
  sendToHarness: (t) => { did = 'mind'; }, brain: { record() {}, recentTurns: () => [], logTurn() {} }, helpers: { scan() {}, list: () => [], active: () => [] },
  runLocal: (li) => { did = li.run ? (path.basename(li.run[0]) === 'dock.py' ? '' : `${path.basename(li.run[0], '.py')}: `) + tool(li.run) + (li.also ? ` + ${deep(li.also)}` : '') : li.skynet && li.skynet.do === 'depth' ? deep(li.skynet) : li.skynet ? `terminal ${li.skynet.do} ${li.skynet.kind || ''}${li.skynet.where ? ` in ${li.skynet.where}` : ''}`.trim() : li.display ? `display ${li.display}` : JSON.stringify(li); } };
require('./app/core/mind/requests.js')(J); require('./app/core/mind/dictation.js')(J);
J.pilot = { fits: PL.fits, start: (t) => { did = `pilot${PL.place(t) ? ` in ${PL.place(t)}` : ''}${PL.oneKey(t) ? `: ${PL.oneKey(t)}` : PL.scrolls(t) ? `: ${PL.scrolls(t).way}` : ''}`; return true; }, again: () => null, active: () => false, waiting: () => false, isAnswer: () => false, stop() {} };
const hear = async (t) => { did = ''; J.s.thinking = J.s.turnOpen = false; J.submit(t); await new Promise((r) => setImmediate(r)); return did || 'nothing'; };
const { sets, look, more } = JSON.parse(fs.readFileSync(0, 'utf8'));
const dock = (list) => fs.writeFileSync(P.data('docked.json'), JSON.stringify(list.map((n, i) => ({ hwnd: i + 1, pid: i + 1, proc: `${(n.name || n).toLowerCase().replace(/ /g, '')}.exe`, name: n, ...(n.name ? n : {}) }))));
(async () => {
  const out = { heard: [], look: [], more: {} };
  for (const [list, said] of sets) { dock(list); for (const s of said) out.heard.push(await hear(s)); }
  for (const [list, s] of look) { dock(list); out.look.push(LOOK.screenAsked(s)); }
  dock(['Claude']); for (const s of more) out.more[s] = [PL.place(s), new PL.Task(s, {}).goal];
  fs.writeFileSync(P.data('docked.json'), '{broken'); out.broken = [I.docked(), await hear('undock chrome'), await hear('take it off')];
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e.stack) })); process.exit(0); });
"""

CLAUDE, BOTH, NONE = ["Claude"], ["Claude", "Chrome"], []
WORK, AWAY, ABROAD = ["Word", "Excel", "Teams"], ["Chrome", {"name": "Notepad++", "away": True}], ["Chrome", "D\u00edas"]
# what is docked (the newest last): what they say -> what is done
SAID = [
    (NONE, {
        "Dock Claude.": "put claude", "Can you dock Claude?": "put claude", "Dock Claude Desktop": "put claude", "Dock my Claude.": "put claude", "Dock the Claude window.": "put claude", "Can you dock the Claude app, please?": "put claude",
        "Dock Claude terminal": "terminal open claude", "Dock Claude Code": "terminal open claude", "Dock a Claude session": "terminal open claude", "Dock another Claude": "terminal open claude", "Dock the cloud terminal": "terminal open claude", "Dock Claude Code in the shop project": "terminal open claude in shop",
        "Dock Chrome for me": "put chrome", "Dock Chrome now": "put chrome", "Please, dock Chrome": "put chrome", "Okay, dock Chrome": "put chrome", "Okay, can you dock Chrome?": "put chrome", "Can you dock Chrome again?": "put chrome", "And dock Chrome": "put chrome", "Just dock Chrome": "put chrome",
        "Dock Chrome as well": "put chrome", "Dock Chrome here": "put chrome", "Dock, Chrome": "put chrome", "I want you to dock Chrome": "put chrome", "Let's dock Spotify": "put spotify", "Could you please dock Google Chrome, thanks": "put google chrome", "Would you mind the gap": "mind",
        "Dock Chrome and Spotify": "put chrome spotify", "Dock Chrome, Spotify, and WhatsApp": "put chrome spotify whatsapp", "Dock Chrome next to Claude": "put chrome claude", "Dock Chrome with Spotify on your screen": "put chrome spotify", "Dock VS Code": "put vs code", "Dock VSCON": "put vs code", "Dock the calculator": "put calculator", "Dock Zotero": "put zotero", "Dock settings": "put settings",
        "Put Chrome on the screen": "put chrome", "Put Chrome on screen": "put chrome", "Put Chrome on your monitor": "put chrome", "Put Chrome back on your screen": "put chrome", "Put Claude on your screen for me": "put claude", "Show me Spotify on your screen": "put spotify", "Bring up Chrome on your screen": "put chrome", "I want Chrome docked": "put chrome", "Can I have Chrome on your screen?": "put chrome", "Open Spotify docked": "put spotify",
        "Open VS Code and dock it on your screen": "put vs code", "Open Chrome and dock it": "put chrome", "Start Spotify, then put it next to you": "put spotify", "Open Claude and Chrome and dock them": "put claude chrome", "Dock Claude and Chrome side by side": "put claude chrome", "Dock Microsoft Edge": "put edge", "I want my screen back": '{"stage":false}', "You can have the whole screen": '{"stage":true}', "Dock the Word window": "put word",
        "Dog Claude": "put claude", "Dot Chrome": "put chrome", "Doc Chrome": "put chrome", "Duck Chrome": "put chrome", "Dock Cloud": "put claude", "Dock Cloud Desktop": "put claude",
        "Undock Chrome": "off chrome", "Undock Claude": "off claude", "Undock everything": "off", "What's docked?": "list", "Only dock Chrome": "only chrome", "Dock Chrome instead of Claude": "put chrome --off claude", "Dock Chrome instead": "put chrome",
        "Dock the photos": "put photos", "Put Zotero on your screen": "put zotero", "Clear the apps": "off", "Clear the windows on your screen": "display hide",
        "Hide the terminal on your screen": "terminal away", "Hide the terminals on the screen": "terminal away", "Hide the terminal now": "terminal away", "Hide the terminal for now": "terminal away", "Hide the Claude session": "terminal away", "Make the terminal bigger now": "terminal size", "Make the terminal full screen again": "terminal size", "Make the page bigger now": "terminal size", "I want you to put the terminal away": "terminal away",
        "Show me the terminal session": "terminal back powershell", "Back to the terminal session": "terminal back powershell", "Show me the terminal window": "terminal back powershell", "Show the terminal on your screen": "terminal back powershell", "Get to know me a bit better": "terminal know",
        "Take everything off your screen": "display hide", "Give me the screen back": '{"stage":false}', "Take the full screen": '{"stage":true}', "Take back the screen.": '{"stage":true}', "Can you take the whole screen again?": '{"stage":true}', "Give me the full screen back": '{"stage":false}', "Give back the screen": '{"stage":false}',
    }),
    (CLAUDE, {
        "Undock Claude": "off claude", "Can you undock Claude, please?": "off claude", "Undock Claude Desktop": "off claude", "Undock Claude from your screen": "off claude", "Take Claude off your screen": "off claude", "Take Claude off the screen, please": "off claude", "Take Claude off": "off claude", "Remove Claude from your screen": "off claude", "Remove Claude from the dock": "off claude",
        "Undock it.": "off", "Can you undock it?": "off", "Undock that.": "off", "Undock this": "off", "Undock the app": "off", "Undock the window": "off", "Take it off": "off", "Take it off your screen": "off", "Hide the docked app": "off --asleep claude", "Remove the docked app": "off", "Take the app off your screen": "off", "Hide the docked apps": "off --asleep claude", "Keep only Claude": "only claude", "Put Spotify where Claude is": "put spotify --off claude", "Is Claude on your screen?": "list",
        "Un-dock Claude": "off claude", "On dock Claude": "off claude", "Undoc Claude": "off claude", "Undock cloud": "off claude", "Undo Claude": "off claude",
        "Give me Claude back": "off claude", "Put Claude back": "off claude", "Move Claude to my screen": "off claude", "Put it back on my screen": "off claude",
        "Swap Claude for Chrome": "put chrome --off claude", "Swap Chrome for Claude": "put chrome --off claude", "Replace Claude with Spotify": "put spotify --off claude", "Dock Spotify instead of Claude": "put spotify --off claude", "Dock Spotify instead": "put spotify --off claude", "Undock Claude and dock Chrome": "put chrome --off claude", "Undock Claude, dock Chrome": "put chrome --off claude",
        "Undock it and dock Chrome": "put chrome --off claude", "Take Claude off and put Chrome on": "put chrome --off claude", "Dock Chrome and undock Claude": "put chrome --off claude", "Replace it with Spotify": "put spotify --off claude", "Instead of Claude, dock Chrome": "put chrome --off claude", "Undock everything and dock Chrome": "only chrome",
        "Close the docked app": "close claude", "Close the app on your screen": "close claude", "Close Claude": "close claude", "Close the Claude window": "close claude", "Quit Claude": "close claude", "Hide Claude": "off --asleep claude", "Minimise Claude": "off --asleep claude", "Put away Claude": "off --asleep claude", "Hide the Claude window": "off --asleep claude", "Hide Claude and dock Chrome": "mind", "Bring up the Claude window": "put claude", "Show me the Claude window": "put claude", "Bring Claude to the front": "put claude",
        "Close the Claude terminal": "terminal close claude", "Hide the Claude terminal": "terminal away", "Open a Claude terminal": "terminal open claude", "Show me the Claude Code window": "terminal open claude",
        "Is Claude docked?": "list", "Which apps are on your screen?": "list", "Close it": "display hide", "Undo that": '{"undo":"last"}', "Put it back": '{"undo":"last"}', "Remove it from your screen": "display hide", "Give me the screen back": '{"stage":false}',
    }),
    (BOTH, {
        "Undock it": "off chrome", "Undock the last one": "off chrome", "Undock both": "off claude chrome", "Undock Claude and Chrome": "off claude chrome", "Undock this": "mind", "Close the docked app": "mind", "Dock Spotify instead": "mind",
        "Only keep Chrome": "only chrome", "Keep only Chrome": "only chrome", "I only want Chrome docked": "only chrome", "Dock only Chrome": "only chrome", "Only Chrome on your screen": "only chrome", "Undock everything but Claude": "only claude", "Take everything off your screen except Chrome": "only chrome", "Leave only Claude": "only claude", "Hide the docked app": "off --asleep chrome", "Minimise Chrome": "off --asleep chrome", "Hide the docked apps": "off --asleep claude chrome", "Move the docked app to my screen": "off chrome", "Move Claude to my screen": "off claude", "Clear the docked windows": "off", "Clear the windows on your screen": "off",
        "Close Chrome": "close chrome", "Swap Claude and Chrome": "mind", "Swap Chrome with Spotify": "put spotify --off chrome", "Take everything off your screen": "off", "Clear the apps": "off", "What do you have docked?": "list", "Take Claude off, please": "off claude", "Put Spotify next to Chrome": "put spotify chrome",
    }),
]
SAID += [
    # one that is minimised is not "it", and a name in any language is a name
    (AWAY, {"Undock it": "off chrome", "Take it off your screen": "off chrome", "Close the docked app": "close chrome", "Hide the docked app": "off --asleep chrome", "Dock Spotify instead": "put spotify --off chrome", "Undock Notepad++": "off notepad++"}),
    ([{"name": "Chrome"}, {"name": "Spotify", "under": True}], {"Undock it": "off chrome"}),
    (ABROAD, {"Undock D\u00edas": "off d\u00edas", "Take D\u00edas off your screen": "off d\u00edas", "Hide D\u00edas": "off --asleep d\u00edas", "Close D\u00edas": "close d\u00edas", "Undock it": "off d\u00edas", "Type hola in D\u00edas": "pilot in D\u00edas", "Scroll down in D\u00edas": "pilot in D\u00edas: down"}),
]
# ordinary sentences: never a word to dock.py, whatever is docked
NOT_DOCKING = ["Dock the boat", "The ship is at the dock", "What does docking mean?", "How do I dock a window?", "Did you dock Chrome?", "Why did you undock Claude?", "Don't dock Chrome", "Please don't undock anything", "Never dock Spotify by yourself", "Should I dock Chrome or Spotify?", "If I say dock Chrome, what happens?",
    "Dock Chrome tomorrow at nine", "Dock my pay", "The dog is asleep", "Dog food", "Doc Brown", "Dot com", "Duck soup", "Dog walking in Teams", "Undo it", "Undo that", "Undo the last change", "What's the weather on the dock?", "Put it on your screen", "Put the chart on your screen", "Put the word on the screen", "Show me the word on the screen",
    "Put a word in for me", "Take the edge off", "Put my teams on the screen", "Show me the budget on your screen", "Show nvidia on your screen", "Is the cloud down?", "Put it in the cloud", "Back up my photos to the cloud", "Cloud storage prices", "Close the deal with Claude", "Ask Claude about the budget", "What can Claude do?", "Tell Claude to stop", "Claude is wrong",
    "Show me Claude's prices", "Swap the second and the third slide", "Swap coffee for tea", "Replace the word with another", "Replace Monday with Tuesday", "Only on Fridays", "Keep only the first line", "Only Spotify has that song", "Just Chrome", "Take it off the list", "Take it off my calendar", "Take ten percent off", "Take the day off", "Take a picture of the screen", "Take a look at Chrome",
    "Give me my money back", "Give me back the keyboard", "Put it back where it was in the document", "Move my meeting to Friday", "Move the file to my desktop", "Hide the brain", "Hide my number", "Close the first tab in Chrome", "Close the door", "Close the bank account", "Remove Spotify from the startup list", "Remove the last sentence", "Uninstall Spotify", "Is Chrome up to date?",
    "What is on my calendar?", "Which apps use the most memory?", "Open Spotify", "Open Chrome and look for flights", "Play something on Spotify", "Turn Spotify down", "Make Chrome louder", "Search for docking stations", "Buy a docking station", "Dock this window", "Dock it", "Put Chrome on my second monitor", "Dock Chrome and tell me the weather", "Undock Chrome but keep the tabs in a file",
    "Send Claude a message", "The full screen is too bright", "Take the screen to the shop", "Bring me the news on Discord", "Get Slack to work", "Show me the edge of the map on your screen", "Keep Word open for later", "Take that down", "Take this down for me", "Pull it off", "Doc, Chrome is broken", "Docks in London", "What boats are docked?", "The boat is docked", "Show me what Chrome is doing on your screen", "Close Chrome tabs", "Clear Chrome history", "Exit Chrome full screen", "Put Spotify in the background", "Take a screen shot", "Show Word count on your screen", "Hide the terminal and dock Chrome",
    "Put that on my screen", "Put it on my screen", "Send it to my screen", "Move that to my desktop", "Move this window to my other monitor", "Just leave Chrome", "Just leave Chrome for now", "I just want Chrome", "I just need Chrome", "I only want Chrome", "Clear the windows", "Clear all windows", "Clear my windows", "Clear windows", "Remove the windows", "Take my windows", "Take windows",
    "Show me the photos on your screen", "Put the photos on the screen", "Show me my photos on the screen", "Show me photos on the screen", "Show me the maps on your screen", "Show me the clock on the screen", "Show me my mail on your screen", "Dog photos", "Duck photos", "Doc Word", "Docs, Word", "Doc Outlook", "Dot paint",
    "Close the window on your screen", "Close that window on your screen please", "Close the one on your screen"]
# written down as they were said, also while Word, Excel and Teams are docked: the end of a sentence is not where to type
TYPED = ["I wrote it in Word", "I have ten years of experience in Excel", "The report was written in Word", "Report written in Word", "Ten years of experience in Excel", "Let's talk in Teams", "Send me the file in Teams", "I'll talk to you in Teams", "Please leave the parcel in the box", "Leave a note in the box", "How to make a table in Word", "I'll see you in Teams", "The numbers are in Excel",
    "Hi Sam, I put the numbers in Excel", "Sorry, I missed your message in Teams", "Sam said that in Teams", "As I said in Teams", "Can we discuss this tomorrow in Teams", "Fix the typo in the title bar", "Add a button in the search bar"]
# typing and working in an app that is named at the end
WORDS = {
    "Type hello in Claude": "pilot in Claude", "Type hello in the search box": "typed: Hello in the search box", "Type hello in Claude Desktop.": "pilot in claude", "Type good morning in Claude and press enter": "pilot in Claude", "Type what is the capital of France in Claude": "pilot in Claude", "Type flights to Paris in May in Claude": "pilot in Claude", "Type hello in Slack": "typed: hello in Slack", "Type that in Claude": "pilot in Claude",
    "Type meet me in Paris": "typed: meet me in Paris", "Type I'll see you in Teams": "typed: I'll see you in Teams", "Type see you in the bar": "typed: See you in the bar", "Type the numbers are in Excel": "typed: The numbers are in Excel", "Type cheap flights to Lisbon.": "typed: cheap flights to Lisbon", "Type he works in the medical field": "typed: He works in the medical field", "Type put your trust in the word": "typed: Put your trust in the word",
    "Scroll down in Chrome": "pilot in Chrome: down", "Scroll up a bit in the Chrome window": "pilot in Chrome: up", "Open a new tab in Chrome": "pilot in Chrome: ctrl+t", "Click on the second video in Chrome": "pilot in Chrome", "Click Save in the Claude app": "pilot in Claude", "Click play on Spotify": "pilot in Spotify", "Click on Teams": "pilot", "Double click on Chrome": "pilot",
    "Scroll down in the list": "pilot: down", "Click on the picture in the middle": "pilot", "In Chrome, scroll down": "pilot in Chrome: down", "Check my messages in Discord": "mind", "Move my meeting in Outlook to Friday": "mind",
}
LOOK = [(CLAUDE, "What is on your screen?", "stage"), (CLAUDE, "Read what is on your screen", "stage"), (CLAUDE, "Look at your screen", "stage"), ([{"name": "Claude", "away": True}], "Look at your screen", ""), (NONE, "What is on your screen?", ""), (NONE, "Read what is on your screen", ""), (CLAUDE, "Put it on your screen", ""), (CLAUDE, "Don't look at your screen", ""), (CLAUDE, "Is that your page?", ""), (CLAUDE, "What is on my screen?", "active"), (CLAUDE, "What was your screen time idea?", "")]


def run(check):
    sets = [(d, list(w)) for d, w in SAID] + [(d, NOT_DOCKING) for d in (NONE, CLAUDE, BOTH)] + [(CLAUDE, list(WORDS))] + [(d, ["Type " + t for t in TYPED]) for d in (NONE, WORK)]
    more = ["Scroll down in Claude", "Open Notepad and type hello", "click Bold in Paris"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        r = subprocess.run(["node", "-e", JS], cwd=ROOT, input=json.dumps({"sets": sets, "look": [x[:2] for x in LOOK], "more": more}), capture_output=True, text=True, encoding="utf-8", timeout=90, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1]); heard = iter(o["heard"])
    except Exception:
        check("the sentences are heard", False, (r.stdout + r.stderr)[-600:]); return
    for d, w in SAID:
        for said, want in w.items():
            got = next(heard)
            check(f"docked {d}: {said}", got == want, f"{got!r}, not {want!r}")
    dockish = re.compile(r"^(?:put|off|only|close|list|back|front|screen)\b")
    for d in (NONE, CLAUDE, BOTH):
        for said in NOT_DOCKING:
            got = next(heard)
            check(f"docked {d}, not docking: {said}", not dockish.match(got), got)
    for said, want in WORDS.items():
        got = next(heard)
        check(f"working in an app: {said}", got == want, f"{got!r}, not {want!r}")
    for d in (NONE, WORK):
        for said in TYPED:
            got = next(heard)
            check(f"docked {d}, typed as it was said: {said}", got.lower() == f"typed: {said}".lower(), got)
    for (d, said, want), got in zip(LOOK, o["look"]):
        check(f"docked {d}, a picture for: {said}", got == want, got)
    check("an app named at the end of an order is put at its start for the pilot", o["more"] == {"Scroll down in Claude": ["Claude", "in Claude, Scroll down"], "Open Notepad and type hello": ["", "Open Notepad and type hello"], "click Bold in Paris": ["", "click Bold in Paris"]}, str(o["more"]))
    check("a list of docked apps that cannot be read counts as none", o["broken"] == [[], "off chrome", "mind"], str(o["broken"]))
