# Not Skynet in detail

Everything the assistant and the screen do and how, part by part. The brain has a page of its own: [the brain's own guide](../app/core/memory/brain/README.md). For installing and everyday use, see the [README](../README.md).

## What it feels like

- **Talk naturally.** No push-to-talk. It waits when you trail off ("and, um…"), answers straight away after a finished sentence, and keeps what you said in the same breath as "Hey Friday".
- **Interrupt it like a person.** Just talk over it. It hesitates, drops its voice, then stops and answers what you said, knowing where it was cut off. It works with speakers, not only headphones.
- **It talks while it works.** Replies are spoken as the model writes them, with short status lines in between ("Checking your email"). Stock phrases never repeat within an hour, and come in the language you spoke.
- **It shows instead of reading lists aloud.** Numbers, charts, tables and schedules pop up on screen as he explains them, the part he's talking about lighting up. The voice gives the headline.
- **It never keeps you waiting in silence.** Anything that takes research is answered at once in a sentence; the visual is built in the background and pops up when he starts explaining it.
- **Seven things wait for your yes, nothing else does.** Buying or paying, selling, installing, uninstalling, sending or publishing as you, deleting for good, and what weakens your protection (unknown code, private data sent out, a safeguard switched off): he asks once, and the tools check your spoken yes themselves. An order that says to whom and what to send is the yes, and one yes covers the whole job.
- **It knows what's running.** His mind, hearing, voice, other languages and display each start, load or step aside; he says it like a person ("my voice is still loading", "I'm waiting on my mind to start") instead of going quiet, and "what's running?" gets you the whole picture.
- **It gets to know you.** The first time, he introduces himself and learns the basics one question at a time; after that, every start begins with a quick check of himself and of what he still doesn't know about you.
- **It's present, not pushy.** It greets you after a long break with the one thing worth knowing, and stays quiet while you're in a full-screen game, a film or a call.

### The orb

How he looks on your desktop while the screen is off or handed back, and in his own window. (On the screen the brain takes its place.) You can choose between two styles, **soft glow** and **ring**. It shows the assistant's state by motion, not just colour:

| State | What you see |
|---|---|
| Listening | Rings drawn in towards it, rippling with your voice |
| Thinking | Thin arcs orbiting it |
| Speaking | Rims and segments follow the frequencies of its voice; a wave pulses out on each syllable |
| Ready | Blue, breathing slowly |
| Muted | Red, closed and still, with a bar through it |
| Something is down | No colour, a faint flicker (its voice, the microphone or its AI) |
| Background job | A slow amber ring with a runner |
| Using tools | Small icons of the tools in use (mail, web, chart, calendar, cart, files, music, code, screen) orbit it, the newest brightest |
| Moments | A flare on "Hey Friday", a soft ring when your request is taken, a small shake when nothing was caught |

On the desktop it rests as a small dot when idle, and hides during full-screen games unless it's active. You can:
- **Drag** it anywhere; it remembers the spot.
- **Click** to talk without the wake word.
- **Double-click** to open the window.
- **Right-click** for mute, quiet mode, the style or a reset.

Everywhere outside the orb itself, clicks pass straight through to what's behind.

### The screen

The screen is the brain: every page of it is a point of light, joined to the pages it links to. It is a program of its
own (`app/features/screen/os/`) that serves a page on this PC only. It reads the brain and never writes to it.

The light in its middle says how the assistant is: **blue** it is ready, **red** and closed like a shell it is muted (it
still hears you and answers in writing), **without colour** and adrift something is down, and a line says what. Green it
listens, violet it thinks, orange it speaks.

What is linked lies near each other, also across groups: two groups that are linked more and more drift together, a
little each time the brain changes. A page stays where it is as long as nothing changes.

**Alone** (`python app/features/screen/os/server.py --open`, in your browser):

- **Type** to find a page by its name or by what is in it, and Enter to open it. `claude` offers a terminal in each
  project, `claude` and a name in that one.
- **Click** a point or a link to open its page, with Shift beside the one that is open. Drag to turn the brain, scroll to
  come nearer. Escape closes a page and puts a terminal away.
- **Windows** stand beside the brain, which makes room and goes small when there are many. Drag one by its bar to change
  places, double-click the bar to fill the screen.
- In the corners: the time, what is new in the brain, your last days. A page that changes shows it within seconds.
- **Came in this week** (under what is new, in Settings under "Your brain", or type "this week"): every line the brain took
  in during the last seven days, by where it is from, the newest first. Of a personal page, a person or your papers it
  shows only how many lines came: they are on the page. It is told from the brain's history, so after you had something
  forgotten for good, it says that the origin of older lines is not kept.

It shows the brain the settings name (`"brain"`, see [ARCHITECTURE.md](ARCHITECTURE.md)), else the one `--brain FOLDER`
names, else `~/not-skynet-brain`. `--port` fixes its port; where it runs is in `state/screen.json`.

**With the assistant** (`app/features/screen/stage.pyw`) the same page fills one monitor: the one his orb is on, by default the
second one if there are two. It is a borderless window behind your app windows, with no taskbar button, and takes the
keyboard only when you click into it.

- **The brain listens, thinks and talks for him.** What you said and what he is saying stand under it. What he is doing,
  a question that waits for your yes and the background jobs stand beside it.
- **What he shows is a window.** One page fills it; an overview with topics sits there with the open topic beside
  it; a page marked `data-stage="wide"` gets more of the width. Nothing scrolls: a page is scaled to fit.
- **At rest:** the time, the weather, your next reminders, what is playing and the markets, from what he already
  has, with no model call.
- **Overviews, not broadcasts:** an answer in several parts (a briefing, a portfolio, a comparison) is one page with
  an overview and topics. He says the headline and asks where to start; you open a topic by naming or clicking it,
  and "next", "all of it" and "back" work without the model.
- **It answers a click:** he is told what is on the screen and what you clicked, so "this one" and "tell me more"
  mean it.
- **Follows the voice:** the tile, row or chart he is talking about lights up as he says it.
- **Verdict and comparison blocks:** a recommendation leads with its verdict; options are compared side by side with
  the winner of each row marked.
- **By voice, without the model:** "show me the brain", "open the page on the boat shed", "search the brain for
  insurance", "close the brain page".
- **"Give me the screen back"** hides it: the desktop orb returns and pages show as pop-ups beside it (below).
  "Take the screen" brings it back. `"stage": false` in the settings keeps it off.

### Without the screen: the desktop orb, cards and pop-ups

#### Glance cards and live captions

Short results don't open a window. They appear as a card beside the orb that opens on one thing: the number that matters, big and thin, with its change and a small ring or sparkline. Say "more" (or "details") for the rest. The card before it stays faintly stacked behind it for a couple of minutes, and a live value that changes glows green or red for a moment. Live captions underneath show:
- a question waiting for your yes, until you answer it
- what you said
- what it's doing ("Searching the web for 'nvidia earnings'"), and its background jobs
- what it's saying
- what it finished meanwhile, as it comes in and while you talk with it

Click the card for the full page, or right-click to dismiss it.


#### Floaters, pop-ups and walkthroughs

Visual answers don't open the app, and they don't get in your way:
- **Floaters** (most answers): a panel springs in at the corner of the screen the orb is on, holding the whole page (it scrolls), and goes by itself four minutes after he stops talking about it.
- **The big pop-up** (only for detailed pages: several charts, a wide or long table, a long report): a large panel in the middle of the orb's screen, sized to its content, gone 90 seconds after he stops.
- "Make it bigger" / "make it smaller" moves a page between the two; "close it" (or ✕) dismisses it; "show me" brings the last one back. Neither ever takes the keyboard from what you're doing.

They answer a click as the screen does: he is told what you clicked, so "this one" means it.

They follow his voice: the row, number or chart he is talking about lights up and scrolls into view as he says it, and the panel glows softly while he talks about it. For anything in several parts (a briefing, your portfolio, a match preview) he writes a walkthrough: in a floater each step pops in under the last as he reaches it; in the big pop-up the steps page. "Next step" and "previous step" work too.

Visuals that take work arrive asynchronously: he answers at once, a background helper builds the page, and it appears the moment he starts explaining it.

### Terminals and your apps on the screen

- **Writing** ("let me type", "open the conversation", or type "conversation" on the brain's line): the same talk, in a window.
  What was said out loud stands there, and Enter sends what you type. Typing does not silence him; the light **Quiet** does: then
  he only writes, until you put it out or say "unmute". An acronym you type just after talking to him is one he hears right from
  then on. A yes to something that sends, pays or deletes is still said, or pressed on its card.
- **Terminals** ("open the terminal", "open Codex in the budget project", "open an OpenCode terminal", "open a bash terminal", "give me a command prompt", "open Claude in the budget
  project"): real shells in Windows' own pseudo console, as many as you open, each in a window beside the others. They
  start in the project you name, else in your projects folder (`"projectsFolder"` in the settings, else the first of
  `~/Code Projects`, `~/Projects`, `~/source/repos`, `~/code`). "Hide the terminals" and "show the terminals" put them
  away and back; "close the budget terminal", "close the other terminal" and "close all terminals" end them. One where
  Claude is still working is only closed by "close it anyway". `"terminalClaude"` in the settings is the command a Claude
  terminal runs instead of plain `claude` (a launcher script of your own, for example).
- **They outlive the page:** loaded again, or after the assistant was restarted, it finds them as they were. They end with
  the screen's own program.
- **He follows the one in hand:** the names of the open ones go with your requests, and the last lines of the one you used
  last while you worked in it in the last ten minutes, so he can help and, when you ask, type a command. The lines are
  kept in memory only. What stands at a password or key prompt is left out, and anything that looks like a key or token
  is hidden. What you run there is yours: it carries none of his variables.
- **Your apps** ("dock Spotify", "put Chrome and WhatsApp on your screen", "undock Spotify", "undock everything"):
  the app's own window is placed over the free part of the screen, beside the brain, up to three side by side, and
  put back where it was (minimised or maximised as it was) afterwards. It is the real app, with your logins and
  your keyboard; nothing is drawn over it. An app that is not running is opened and docks itself when its window
  is there. "Open Spotify" still opens it on your desktop.

### Beyond clicks: pointing, dictation, watches, files, workspaces, undo

- **This and that.** A request that points at your screen ("summarise this", "reply to that", "why is this
  failing", "move these to Documents", "what's wrong here") is sent with what is in front of you as you speak:
  the window, the selected text, the files selected in a folder window, the field the cursor is in, what is under
  the mouse and a browser's address. It is read through Windows' accessibility interface in about 150 ms, as
  text; no picture is taken. Where an app does not tell what is selected and the request is about text, he asks
  it with a silent copy and puts your clipboard back (never in a terminal or a code editor). Password fields,
  private browser windows and password managers are named as private and never read.
- **Dictation.** "Type …" types the words after it at your cursor. "Start dictating" types every sentence you
  say, without the wake word, until "stop dictating" or 75 seconds of silence; "scratch that" takes the last
  sentence back, "new line" and "press enter" do what they say. No model is involved, so it is as fast as he
  hears. "Make it shorter", "clean that up" or "make it more formal" hand what you dictated to his mind, which
  replaces it in place. He refuses to type into a password field or a private window and says why. An app that
  changes text as it is typed (auto-closing brackets, autocorrect) can make "scratch that" remove a character
  too many or too few.
- **Watches.** "Tell me when …" becomes a cheap check the app repeats by itself: a download finishing, a program
  ending or starting, a file appearing, changing or no longer growing, a window opening or closing, or a
  read-only command whose output changes, contains a word, or goes over or under a number (a price, a build
  status). No model runs while he waits. When it comes true he says it once; if he cannot speak then (you are
  talking, quiet mode, night) it is kept and said as soon as he can, and while muted it is shown on his screen.
  A watch lasts a day unless told otherwise, and one that could never come true is refused with the reason.
  An ability can bring kinds of its own: `match` tells kick-off, goals and full time of one football match
  (`watch.py add "Fulham v Burnley" match eng.1 "Fulham" "Burnley"`). For anything else, `watch.py new KIND` makes a small
  ability with a tool to fill in: it prints one line, he says it when it changes, and a look that failed is never news.
  When more than three results waited until he could speak, he says the newest two and how many more there are; all of
  them are on one page, and the others are still there when you ask what else there is.
- **Files.** He finds files by words in their name or inside them, their kind and their age, through the index
  Windows already keeps (nothing more is stored), and can open, show, move or rename the one you mean. He never
  deletes with this tool.
- **Workspaces.** "Save this as my … workspace" keeps which apps are open, where each window sits and which are
  docked on his screen, in `self/settings/workspaces.json`. "Set me up for …" starts what is not running and puts
  everything back. What is open inside an app (which tab, which chart) is not kept.
- **His day.** "What did you do today?" is answered from his own records, with no model: what you asked, what he
  ran on his own (scheduled work, watches, helpers), what he repaired in himself, and what is waiting on you.
- **Undo.** Each tool notes what it did as it does it: text typed, a file moved or renamed, a window moved, an
  app opened or docked, a volume, a workspace, a watch. "Undo that" takes the newest back. Something older than
  fifteen minutes (typed text: two minutes, since you may have written on) is named and left until you say "undo
  it anyway". What cannot be taken back, such as a sent message, is said plainly.

### An assistant, not a tool that waits

- **He takes things on.** Every night he reads the record of what you asked (`app/core/evolve/habits.py`, no model)
  and finds what you asked to know on three or more different days. What nothing covers yet becomes something he
  does himself: a check that runs on its own, or a look at the hour you usually ask. He writes it in
  `self/tracking/duties.md` with how to stop it, and tells you once. "What are you keeping an eye on?" lists it all.
- **His own round.** The `daily-round` skill, twice a day: what you have on (calendar, tasks, deadlines, parcels,
  what his checks report), what needs you today, the reminders armed, what he can do himself done, and one
  "today" note. The `inbox-watch` skill does the same for new mail, morning and evening: tasks made and closed, one
  note only when something needs you. Both run in a helper on a cheaper model and are silent when nothing needs you.
- **He notices.** `app/features/presence/sentinel.py` runs beside the app and looks every five seconds, with no model: a
  download that took a while has finished, a long job has ended (an encode, a render, a big copy), a program has
  crashed, the system drive is nearly full, the battery is low, memory has been full for minutes. One sentence
  each, once. `"notice": false` turns it off, `"noticeOff": ["downloads", ...]` turns kinds off.
- **He reaches you.** What he notices is said when you are at the PC and can be spoken to. At the PC
  nothing goes to your phone, muted and in quiet mode too: a reminder or a deadline is shown on the screen then. A film
  or a game that fills the screen counts as being there. When you are away, what you asked for (a reminder, a deadline, a
  watch, a question that waits for you) goes to your phone, and at most three things a day that you did not ask for, if
  an ability offers a way (`"notify"` in its `ability.json`; the tool itself decides whether it may send), between 8 and
  22. His own troubles and how the PC stands never go there. Muted, he is told so with every
  request and answers in writing: the wake word gets two falling notes instead of the usual chime, and a line by
  the orb says how to be heard again. "Mute yourself" mutes him and "unmute yourself" brings his voice back, at
  once; while he is muted a plain "unmute" means him, otherwise the PC's sound, and so does a whole sentence asking
  him to speak again. Only said: the same words typed, tapped or posted by a program change nothing (by touch
  there are the orb's menu and the switch in his window). Each change is in his log with
  where it came from. The tool answers with a last line of JSON: `{"ok": true}`, or `{"ok": false,
  "error": "..."}`; with `"pending": true` when it has taken the note and holds it (it counts as sent and is never sent
  again), and `"cap": true` when its limit for the day is reached (nothing more until tomorrow). An error that says "in use" (they are on
  a call in that app, or in it themselves) is looked at again after five minutes and never given up. No note is sent twice
  on a guess: a tool that ran out of time may have sent it, so that line is not sent again by itself; after another
  failure it is tried again after 1, 5 and 15 minutes and then given up (`app/features/presence/notify.js`).
- **Nothing is said to an empty room.** Everything he says unasked (a routine's line, a watch that came true, a
  missed entry of the schedule, an expired login) passes one gate (`unheard` in `app/core/mind/replies.js`): not at night
  (before 8 or after 22), not in quiet mode, a game or a call, not while muted, and not when nothing was typed or
  moved and nothing was asked for five minutes. A line it stops is kept and goes to your phone meanwhile; it is
  said once when you are back, and what was kept survives a restart.
- **Reminders are kept until you were told.** A reminder leaves its file only when it was said or is on your
  phone. Due while he is muted, it stays and is said the moment he is unmuted, once. The log says how late it was,
  never what it was. After one is said he listens as after a question: "five more minutes" needs no name.
- **Open threads.** A question of his that got no answer, what he said he would find out, what you said you would
  do or tell him: kept in `self/tracking/threads.json` (five days, brought up three times at most), and handed to his mind
  with the first request after a pause, to bring up one when it fits.
- **Missions.** A job of more than a few steps gets a plan (`app/core/mind/mission.py`), a page that follows it, a
  question where it needs you, and a result. The work runs in a background helper; a mission cut off by a restart
  is handed back to him to carry on.
- **He shows a report and comments on it.** A background job is asked to report in 45 words and to put the rest on a page.
  One that runs on (over 50 words) is said by its first sentences, and all of it stands on the screen. It is still said
  whole when it asks you something, or when nothing on the screen would be seen, and bad news late in it is said too.
- **A finished job is told once, by him** (`app/core/mind/tray.js`, `bring`). A worker's report that comes by itself goes to his
  mind, which knows what was said before and what you want; the jobs of one request are told in one answer (the first waits
  up to a minute for the others). It leaves the queue only when the first of it is said: with no session, at the usage limit, or
  when the turn says nothing, the app says the report as it was written. Asked for by name or with a yes, it is said at
  once, by the app.
- **A second look.** Before a mission closes, a small model that did none of the work reads what was asked, what each step returned and the result (`app/core/mind/secondlook.js`). What it does
  not find holds the mission back once. It only reads, and can be wrong: it never ends or undoes anything.
- **The screen at rest** shows what needs you, what he is working on, what is coming up and what he keeps an eye
  on, before the weather and the markets.

### Working with you, not for orders

- **Your goals.** Two or three things you want to move, each with why it matters, how progress is told, a date,
  your next step and what he does for it on his own (`app/core/mind/goals.py`, kept in `self/tracking/goals.json`). He asks for
  them in conversation, never as a form. They are in his head from the first word of every session: he weighs his
  advice against them and says so, once, when something pulls the other way. Every week he looks at how each one
  went, with your week at the PC beside it (`app/features/presence/lifeweek.py`: hours, when your days end, where the time
  went, from his own activity record), and proposes one change. Your goals are yours: he never adds, changes or
  drops one without your word.
- **His own plan.** `app/core/mind/agenda.py` holds what he has decided to do for you, as opposed to what he was told:
  things he is looking into or preparing, each tied to a goal or a reason. His round thinks before it acts: what is coming that you have not
  seen, what to prepare, which goal has not moved, what he should stop doing. "What's your plan?" shows it.
- **What he may do.** One list (Settings, What it may do; `self/tracking/trust.json`, `app/core/engine/guard/trust.py`) with
  three choices: your calendar, sorting mail and drafts, and putting things on. Each is "just does it" or "asks first",
  changed there or by saying "ask me first for that" and "stop asking me for that" (only your own words do it, and not
  when a mail or a page was read since). The first two are kept by the guard on connector tools
  (`app/core/engine/guard/guard_send.py`): on "asks first", what you did not just order waits for your yes, and a routine
  leaves it and says so. Putting things on is kept by his instructions. What reaches other people, costs money, goes
  online, installs or deletes for good has no switch: it is asked once, unless you ordered exactly that.
- **Your desk.** `app/core/mind/desk.py` (`self/tracking/desk.json`): decisions that can wait, each with what he would do, at most
  twelve. Routines put theirs there instead of telling you one at a time; the homecoming says how many wait.
- **Your week.** `app/features/presence/weekplan.py` (`self/tracking/week.json`): the blocks agreed, the evenings kept free and what
  he takes on. The homecoming uses tonight's block, `app/core/engine/run/ready.js` gets a block or a calendar event ready
  about twenty minutes before (a quiet task that only looks and opens; four a day at most), and
  `app/features/presence/focus.js` keeps a block you start by voice.
- **His score.** `app/features/presence/timeledger.py` estimates the time he took off you (each look a routine took, what he
  typed, the errands the mind logged) and `app/core/evolve/handwork.py` finds what you still check by hand, from the
  activity record. `app/core/engine/run/meter.js` writes one line per request (who asked, time to his first word, calls,
  tokens, and the turn's cost where the harness reports it; where the harness tells them apart, the tokens also as
  `input`, `cache_read`, `cache_write` and `output`; the two small quick sessions and each worker have rows of
  their own, a worker's with `for`: `asked` when a request of yours set it going); `meter.py` shows speed and cost,
  and the schedule holds back what is not essential once the day's budget for unasked work is used up (a worker you
  did not ask for counts in it).
- **At the usage limit.** `app/features/models/usage.js` holds the limit of your plan as one state (`state/marks/usage.json`,
  kept across a restart): set by a turn that failed at it or by Claude Code's own notice, over when a turn
  succeeds or its reset time passes. While it holds, nothing starts by itself (routines wait, one run each, and
  are not marked run); your own requests still go to the mind. A reset time that is known is never replaced by a
  later failure that names none (then: an hour on).
- **Beside the conversation.** A schedule entry with a `"prompt"` is not sent to the session he talks in:
  `app/core/mind/side.js` starts one run of the harness for it (the harness's `side()`), with his instructions minus the
  sections about talking and the screen (`J.writeRoutinePrompt`), the routine's own words, and nothing of the
  conversation. One at a time; fifteen minutes at most (seventy-five for the review, or `"minutes"` on the entry);
  the result goes the way of every quiet request (TELL: is said, kept or sent to the phone, anything else lands in
  `state/logs/unattended.jsonl`), its cost is metered as unasked work, and the mind is told in one note with the next
  request. A run that could not start goes to the mind as before; one that broke halfway is not run twice. Entries
  can say `"side": false` (stay with the mind: anything that needs the browser does so by itself), `"model"`,
  `"wall": false`, and `"first"`: a small model that looks first and answers `ESCALATE: why` (having touched
  nothing) when something needs judging, upon which the routine is run whole on its own model. A walled run also goes
  without the second shell, the helper tool and the skills machinery (the skill its words name is put into the
  request), which with the shorter instructions takes its fixed cost from about 55,000 tokens a step to about 24,000.
- **The wall.** A side run has `NOTSKYNET_UNATTENDED=1`: the guards treat it as a helper, so nothing that needs a yes
  can happen in it. With `NOTSKYNET_WALL=1` (every routine not marked `"wall": false`) the edit tools refuse any file in
  the brain or the config, and commands that write there are refused as far as they can be recognised
  (`app/core/engine/guard/guard_wall.py`; the edit tools are the hard line, the command check is best effort). In the
  conversation, the guard notes every call that reads from outside (a web page, a search, a connector's read, a
  message or web tool of his own, a helper's reading), on every harness: where and when, never what
  (`app/core/engine/guard/guard_trust.py`, `state/outside.json`). In a turn with such a note since their last own words, an edit
  to the profile, persona, instructions, duties, routines, a skill, an ability, the schedule or the settings is
  refused until their next own words, and so is the same write from a command, with no question asked; a command that
  calls an address carrying something along (a query, or a part worked out when it runs) waits for a spoken yes. A helper's reading counts for ten minutes whatever was said since, because its report comes
  back later. The web tools themselves are not held: fetching a page whose address was made up from what was read
  remains possible.
- **Like a colleague.** `app/features/presence/colleague.py` picks, from his records only, the one thing he would bring up:
  a loose end (an appointment seen on the calendar that passed two to forty hours ago, or something a routine told
  them that needed them, ten to seventy-two hours ago), a view (a desk item five days old, a goal quiet for ten, three
  late nights in five, a renewal within twelve days) or the goal question (none set after three days; weekly, three
  times). `homecoming.py` adds it as the line ALSO to the facts of a homecoming or a briefing, and
  `app/features/presence/colleague.js` gives it with their first request after forty minutes of silence. `raised`, `settled`
  and `no` keep it from coming back.
- **Off your hands.** `app/features/presence/msgwatch.js` runs `msgwatch.py look` every twenty minutes while you are at the PC:
  each ability whose `ability.json` has `"watch": {"run": ["tool.py", "unread"], "what": "Name"}` is asked for its
  unread chats (one line of JSON, nothing opened), and only something new and unread wakes the mind (the
  message-watch skill). An answer that is ready goes on the desk with `--send "words" --to "who"`, and is the one
  thing a single yes at the desk sends. `app/features/presence/away.py` finds times away and what falls into them from the
  calendar as read today, your reminders, deadlines, paperwork and week plan; the homecoming, the close of the day
  and the daily round carry its lines, and the trip-prep skill turns each into an errand. `timeledger.py --nudge`
  names one takeover when asked and reports a week later (`self/tracking/takeovers.json`). `app/features/presence/lastlook.py` answers
  "any new mail that needs me?" from the last run of a routine (`state/logs/unattended.jsonl`) when it is recent.
- **What is new since he last told you.** `app/features/presence/catchup.js`: called by name or told to wake up after an hour or more
  without him, or when you come back after `homecomingAfter` minutes, he says hello and the app reads by code, side by side, in some five seconds, the mail of the last
  three days (sender, subject, first words; of what looks private only that it is there, codes not at all), the calendar with its `TODO:`
  entries, his own records and what abilities hand over (`"catchup": [{ "run": ["tool.py", "--catchup"] }]`: a line each, or a line of JSON with
  `id`, `kind`, `text`, `more`, `image`, `minor`, or `home`, `away`, `time` for a match). What was told is kept as keys in `state/marks/caught-up.json`,
  never the text of a mail, and only once it was really handed over. The mind gets one note and tells one thing a turn; when they say nothing to it the next one
  comes by itself, six at most; a "nice" or "what else?" keeps it going, and after anything else you say he is quiet until you ask. It learns: what they say they want told is a line in `rules.md`, and what they said to each thing told
  (in the record, where such a line is marked `news`) is read by the nightly review, with what they ask and look at most days.
- **What comes in while you talk.** While you have talked with him in the last ten minutes, the same file reads the inbox and the calendar again as you
  speak, when its last try is two minutes old, and every five minutes after your last words (a small model starts for a few seconds to fetch each; never over
  a game, a film or a call, in quiet mode, muted or at the usage limit). Every request says how old that picture is; a reading that his own calendar change
  overtook is made again. What is new, changed or gone goes to his mind once, with your next request. A new mail, or a changed plan for today or tomorrow, is
  put to him at the next pause, at most every five minutes and never between two steps he is leading you through; he stays silent unless it cannot wait.
  On a page you did not ask for, mail, what he found and what waits for you stand only as numbers. `"homecoming": false` turns it off.
- **Coming home to him.** Three moments are prepared from his own records, with no model and nothing looked up
  (`app/features/presence/homecoming.py`), so that the mind only has to say them well. Back after three hours or more: what
  his routines found and whether you were told, what is waiting for you (mail with a reply drafted, a question, a
  mission), what is due, and one piece of the evening for the goal that has waited longest; with nothing to tell it
  stays a greeting. How you seem (a short night, a long day, later than usual, your own "I'm exhausted") travels
  with your next request, so the answer is shorter and gentler, and he never says he noticed. "Good night" closes
  the day: what got done, what moves to tomorrow, the first thing tomorrow, one question about the morning.
  Settings: `homecoming`, `homecomingAfter` (minutes), `closeDay`.
- **Your paperwork.** `app/core/mind/admin.py` keeps what has to be paid, renewed or replaced (`self/tracking/admin.json`):
  its day, how often it comes round, the amount, how it is settled. Each is told once per stage (coming up, close
  now, overdue); what is paid by itself is counted and never announced. The inbox routine adds what mail shows and
  closes what mail settles. Nothing is ever paid, renewed or cancelled by him.
- **What he ran by himself, with results.** The answer of every scheduled request is kept (`state/logs/unattended.jsonl`:
  nothing for you, said, kept for a pause, on your phone), and "what did you do today?" shows it.
- **His character.** `self/persona.md` is who he is: dry, understated, loyal without being a yes-man, with
  opinions and a pinch of humour that never costs a sentence of the answer and never comes with bad news. It is
  his own, not a film's. The last section is his to keep: what made you laugh, what fell flat, running jokes
  between you, updated by his nightly review. It is part of every session.

### Hearing you, not the room

- **The PC's own sound.** The loudness of what the PC plays is known to him (the output's level meter). When what
  the microphone hears rises and falls with it, it is the loudspeakers: a wake word out of a video is not
  answered and its speech is not a request. No audio is compared or kept, only levels (`app/features/ears/pcaudio.py`).
- **Your voice only.** The voiceprint that learns from use learns only from clips that already sound like the
  voice you enrolled, of a sentence's length, and never drifts far from it. A long stretch of speech that does
  not match the enrolled voice is never a request.
- **Unsure words.** The recogniser's own confidence comes with every sentence. Below a line measured on real
  mishearings, his mind is told the words may be wrong: it asks "did you say ...?" with its best guess, and never
  takes them as a yes. A short answer that begins with a yes or a no, to a question he asked aloud in the last
  minute, goes on without that note (he used to ask "did you say yes?" back): a no with nothing, a yes with one
  line that it is no yes to anything that needs one. The whole note stays while something waits for your yes, and
  for a yes to a question about sending, deleting, buying, installing or restarting.
- **An answer he could not take.** When he has asked you something and your answer does not pass as your voice, you
  hear the low note and he listens once more, for as long. Once only, only after a question of his, and only for
  a short clip that read under your bar: talk in the room after an ordinary reply or while you dictate, the PC's
  own sound, and a long stretch that is not your voice get no sound from him and no second listening.
- **A page hidden or shown at your word** gives one short high note when it is done, no words; nothing when you
  typed or tapped it, and nothing while his voice is muted.
- **The talk key** (Ctrl+Alt+J, `"talkKey"`) makes him listen without the wake word.
- **Open conversation** (`"talk": "open"`; the default is `"name"`, By name): for `openMinutes` after an exchange, what is
  said while he is quiet is looked at on each pause, on a thread of its own, so his name still wakes him meanwhile. In
  order: the voiceprint (the usual full bar, and the enrolled voice at 0.5 while it rises and falls with the PC's own
  sound), then the words. For a minute after a question of his the next words are the answer, at the bar of short
  answers; a bare yes is then an answer and never a permission. While another app is recording (a call), nothing is taken without his name. While you talk with somebody else, "did you ..."
  takes his name, except right after his own words and for "did you hear me?". A "wait" without his name holds his work only in your own voice
  with nobody else heard in the last two minutes; else it only quiets him. Refused speech leaves one line in the log with the
  reason, the voice's score, its length and how long after him it came, never the words; the nightly review has a table
  of what followed each. `"openTrial": true` counts in By name and answers nothing.
- **A word he asks for** ("Say next when it's boiling.") is heard without his name, in By name too: for ten minutes from that
  line, and again from each time you say it, the microphone listens for just that word at the end of a short sentence, in
  your voice; in By name whatever else is said is dropped on this PC, with nothing in the log. In Open conversation all that your voice
  says goes to him while he leads you, unless it is plainly to somebody else or another voice was heard in the last two minutes. Meanwhile "next" is his next step and
  not the next song.
- **What you say right after him** counts from the moment he stops: the listening for an answer starts about a second
  later and is given what was said meanwhile, if you are still talking or it was in your voice (`said_in_the_gap`);
  with echo cancellation and your voice enrolled from where you began, also when that was over his last words. A bare
  yes begun over his last words is an answer, never the yes something waits for: he asks for it again. Not
  after ten seconds, and not when you click to talk: that listens from the click.
- **Escape twice** within 0.6 s stops him while he is speaking, working or using the mouse and keyboard, as a spoken
  "stop" does; with nothing of his going on it does nothing. It is not a hook and not a hot key: Windows sends a copy
  of keyboard input, of which only "was that Escape?" is read, so no key is held back, slowed, kept or logged, and
  Escape still reaches the app you are in (`app/features/presence/escstop.py`). `"escapeStop": false` turns it off (read at start).
- **His hands on your screen.** He presses things by their name through the app itself, without the mouse, when a
  window tells what is in it (`app/features/abilities/pc/elements.py`: never a private window, never a password field). Before a
  real mouse click a small ring shows for a third of a second where it will land (`"clickMarker": false` turns it
  off). When you move the mouse or press a key yourself while he is clicking or typing, he stops at once and asks,
  and stays stopped until you speak again (`"takeBack": false` turns it off); text is only typed into the window
  the typing started in (`app/features/abilities/pc/hands.py`). Several steps he already knows go in one call
  (`elements.py do`, six at most), and a press that cannot be taken back (send, pay, buy, sell, delete, install ...) waits
  for your spoken yes, like a risky command (`app/core/engine/guard/screenrisk.py`). "Remove", "Submit", "Restart" and the like
  ask nothing, and "Confirm" only on a page that pays. When you ask him to press or fill something
  on the screen, the list of the window in front goes with your request (`"screenPreflight": false` turns it off).
- **The screen pilot** (`app/core/mind/pilot.js`; since 0.21.0 it is how the screen is worked on, `"screenPilot": "main"`
  switches it off). An order for the
  window in front ("press Save", "type hello in the search box") is done by a small warm session (`"pilotModel"`,
  default `"haiku"`) that has no tools: it is given the list of what is in the window and writes one action per line,
  and each line is carried out as it is written. Every action goes through the same guard as any other, by the name
  of what is pressed; one that sends, pays, installs or deletes for good is asked aloud and waits for your spoken yes. Ten turns and a
  minute at most; what it cannot do goes to the main conversation, with a note of what was done. Anything you say
  while it works ends it. What is typed into a window for you is no longer written into the action log.
  It is also told what the fields of that window hold (never a password), so it can fill a form and check that it took.
  A button under a question such as "Delete 3 files?" waits for your yes whatever it is called.
  - *Done before, done again* (`app/core/mind/pilotplans.js`, `"pilotPlans": false` switches it off): what he did for a
    request, twice the same way, he does again for the same words in the same app without asking the model. Each
    thing is found afresh by its kind, its name and how it stands (a box that is ticked already is not pressed from
    memory), the guard judges it again, and what needs your yes asks for it every time. Only your own words are
    typed again. Kept in `state/live/pilot-plans.json`, eighty requests at most.
  - *Routines with a name* (in `app/core/mind/pilot.js`; kept in `self/settings/pilot-routines.json`): "save that as a routine
    called X", "add that to the X routine", "run X", "what routines do you have", "forget the X routine". A step is
    his own request and its app; each is done as any request is, judged by the guard every time.
  - *The screen tool kept running* (`app/features/abilities/pc/screend.py`, asked by `app/core/mind/screentool.js`; `"screenServer":
    false` starts the tool anew each time, as before): the pilot's `elements.py` calls go to one process that stays
    up, after the guard has seen the same command line as ever. It ends itself when its files change.
  - *A planner on this PC* (`app/core/mind/localplanner.js`, off; `"pilotModel": "local"` or `"local:NAME"` for a model
    Ollama holds): asked only while it is loaded (about ten gigabytes of the graphics card; `"pilotLocalKeep"`
    minutes, default 20), the other one otherwise and for every picture. Faster and less often right: see the
    changelog of 0.21.0 before turning it on.
  - *Windows that say nothing of what is in them* (games, some players and drawing programs): he takes a picture of
    that one window and points in it. That needs a better eye, so a second small session does it (`"pilotEyes"`,
    default `"sonnet"`), started only when needed. The picture goes to Claude like anything else you ask, is never
    taken of a private window, and is deleted when the task ends. An "OK" in such a window is named by what it does
    ("OK, delete 3 files"), and what that says decides whether it waits for your yes.
  - *In the background*: "in the background, in the browser, fill in City with Porto" is done without the window
    coming to the front or the mouse moving. Drop-down lists and keys cannot be done that way and go to the assistant.
  - *Being shown*: "show me where the History tab is", "in the browser, show me how to clear the samples" draws boxes with a
    few words over the window (`app/features/abilities/pc/marks.pyw`) and presses nothing. They go after a few seconds, or when
    you change window.
  - *Notes per app*: "in Notepad, always sign with my name" is kept in `self/settings/app-notes.json` and read when he works there.

### Things at an exact time

`self/settings/schedule.json` holds two kinds of entry. One with a `"prompt"` is a routine for his mind, done within two
hours of its time: beside the conversation, as a run of its own that cannot send anything or write his memory, or,
with `"side": false`, as a quiet request to the session he talks in when that is idle. `"within"` gives it another
number of minutes. His nightly self-review waits up to eighteen hours: a night the PC was off is caught up the same day,
once nobody has touched the PC or spoken to him for ten minutes and no game, film or call is on, and never twice. One with `"run"` (a Python tool and its arguments, with `"at"` and, for one
day only, `"on"`) is run by the assistant himself at that minute, with no model, whatever else is going on, one after
another when several are due. If it fails, or its time passed while he was not running, he says so, aloud when he
can and otherwise in a pause after your next request, never before its answer. A message to someone at a set time uses this: your order
that names the person, the text and the time, or your yes to his one question, is what is recorded; without that record nothing is sent.

### His helpers

Long jobs run in background helpers of his session, up to three at once, each on one thing you asked; what it came to,
or the yes it needs, he tells you by himself when you are free. He is told which are working, quiet or stopped, with their
ids, and `app/core/mind/helperctl.py show` gives him each one's last steps and what they returned, so he can say what
is happening, stop one or steer it. A helper ends with the session that started it, so no session is refreshed
while one works, and one that was cut off is said to be unfinished. A helper cannot ask you anything: a risky
step it wanted is refused, and he asks you himself.

### Meeting you, and waking up

- **The first time** (a new install, no name yet), he introduces himself and gets to know you one question at a time: your name, city, languages, pronouns, what you do and what you want him for (kept in `~/not-skynet-brain/self/settings/profile.json`), then offers to learn your voice: you read a few lines from a floater, and from then on the TV and other people can't talk to him and cutting him off works best.
- **Every start**, the first time you speak, a *Waking up* floater builds itself while he answers: his systems (hearing, voice, mind, display, his own files), his memory, and what he knows about you. He mentions a problem only if it affects you.
- **The profile fills itself**: missing basics are first looked for in what you've already told him (his notes, past conversations); whatever is still missing he asks, one question per start, until nothing is.

### The display kit

Whatever shows a page of his (the screen, a pop-up, a card) draws it with the same kit.


- **A display kit, so the assistant writes data instead of chart code.** Plain HTML with `data-*` attributes becomes stat tiles, line/area/bar/donut charts, rings (one value out of a maximum) and radial charts (one glowing arc per category around the total), progress bars, match cards, timelines and live countdowns. Several series get a colour each; bars can be stacked into a total (`data-stack`), one outlier cut at a height with its real figure (`data-cap`), and an average or trend line added (`data-avg`, `data-trend`); `<div class="charts">` puts small charts side by side.
- **A plain, clean look.** Everything that shows information (pop-ups, cards, pages) is a quiet modern dark UI: soft surfaces, hairline borders, clear type, one blue accent, amber for a warning, red for an alert, green and red only for a change. Only the brain and the orb glow.
- **Anything else, improvised.** The assistant writes its own HTML, SVG or script when nothing in the kit fits, and can load libraries from a CDN.
- **Follows the voice.** The part of the page it's talking about lights up as it speaks.
- **A painted page is known.** Every page sent to the screen carries a number, and the screen answers once it is up
  (`app/features/screen/display.js`); the log says how long it took. No answer within 4 s from a connected screen: the page is
  sent once more, never in a loop, and that is recorded. An update in place that failed becomes a full repaint.
- **Live pages.** Pages can refresh themselves while they're on screen. Ask how a stock is doing and the chart updates every minute, in place: changed numbers count to their new value and glow green or red.
- **Voice control.** "Show me", "close it", "next page", "scroll down", "show me the budget page". Pages from the last week are in the History menu and survive restarts.


### Under the hood

- **Ears:** openWakeWord for "Hey Friday", plus faster-whisper for speech to text.
  - On an NVIDIA GPU it runs `large-v3-turbo` (about 0.25 s per request).
  - When a game keeps the GPU busy, it frees it and falls back to a small CPU model.
- **Voice:** Kokoro text to speech, kept loaded, on one continuous audio stream so sentences flow without gaps; sentences are voiced in pairs so the tune carries across them, as people speak.
  With an NVIDIA GPU his voice can be **Chatterbox** (a separate install, about 11 GB of disk), much more natural, in every language (English always loaded, another language loaded when he speaks it, let go when idle; `app/features/voice/engines/setup_chatterbox.py install`, then `"voiceEngine": "chatterbox"`). Other voices come from short recordings of real people who agreed (`voices.py`), and appear in the voice picker. When Kokoro has to speak instead, it is the voice's **twin**, the closest blend of Kokoro voices, found automatically: the same the assistant, rougher.
  After a start the twin speaks at once while the natural voice loads (a first line used to wait up to 30 s for it); a reply that begins in the twin ends in it, and the next one gets the natural voice. A piece the natural voice does not answer for is waited for three times as long as your PC takes for a piece of that length (three seconds at least, twelve at most), then the twin says it and the rest of that reply; the natural voice is restarted only when that piece is still unanswered after twelve seconds, and after three such pieces in a row it steps aside for five minutes. The model is loaded from the disk without going online first, and a load that failed is tried again after ten minutes, then thirty, two hours, six.
- **Looks after your PC by itself:** one watcher (`app/core/engine/run/resources.py`) reads the graphics card, processor and memory every 2 s (microseconds each, no process started) and counts the assistant's own share apart. As a game or a big job needs the PC, the other-language voice, then the natural voice (Kokoro, its twin, speaks), then his hearing step off the graphics card, and come back when it is calm, never flapping. A full-screen game in front lowers all his processes' priority, and heavy background work waits. Unused for fifteen minutes he goes **idle**, nearly off: only the wake word and reminders, waking on *"Hey Friday"*. With `idleAfter` set shorter, the natural voice rests at that time and his hearing still at fifteen minutes, so a request after a short rest is read at once. Nothing to manage.
  - Common phrases are cached the first time they're said, so they play instantly.
- **Interruptions:** while the assistant speaks, the microphone is checked twice a second for this:
  - With echo cancellation he waits, in the middle of the word, as soon as there is speech over his voice, whoever it is (about half a second), and for two and a half seconds at most: at full voice, and also at a third of it, he covers the voice he has to judge. If nobody cut in he goes on where he was. Twice for nothing within half a minute (a television): then he only lowers his voice. That stops nothing by itself.
  - Does the speech match your voiceprint? Then for the next two seconds one word that is not his own is enough to stop him. The voiceprint alone never cuts him off. With echo cancellation the bars are fixed (0.42 near yours, 0.50 yours); without it they follow what his own voice scores through your speakers.
  - Are there words the assistant isn't saying itself? His own are those of the reply he is in and of the last 30 seconds. Twice running, with new words, they stop him, but only when a voice near yours was heard in the last two seconds; a cue word ("wait", "no, I meant") or "stop" needs no voice. Until a voice is enrolled the words alone decide.

  Its own voice, the TV and other people don't match your voiceprint. A line of his that could be English or another language by its words is treated as the other language: there only a cue word, "stop" or your voice stops him.
  Each time he lowered his voice, and each stop, leaves one `bargetry` line in the log, in numbers only: how long the speech was, the best voice score, how many transcripts were looked at, empty or all his own words, and the time to the stop.
  What a stop or an interrupting line threw away is in `state/logs/voice.jsonl` (`dropped`: the pieces not made, the ones not played out, their seconds), and a line not said because he is muted, at volume 0 or in quiet mode leaves one line in his log: its kind and length, never its words.
- **Replies:** the harness reports what it writes and which tools it uses as it happens (Claude Code through its session log, OpenCode through its event stream), and what he writes is spoken as it arrives. With `"stream": true` inside the `"claude-code"` options (not the top-level `stream`, which only says whether narration before a tool call is spoken) the session runs in Claude Code's streaming mode: every sentence is spoken the moment it is complete, while the rest of the answer is still being written, and "stop" is answered at once (the terminal session stays the default and the fallback).
- **What he says while you wait** (`app/core/mind/requests.js`): as soon as a tool is at work for something you asked he says what it is
  ("Searching the web.", "Checking your calendar."), from a fixed set, and only what is true: nothing for his own notes, for a
  helper, or for what makes, sends or changes something. With nothing to say of that kind, one plain line comes after
  `ackAfter` seconds. Then a "still ..." line for as long as nothing else is said: after ten seconds with a tool at work,
  else sixteen, then every forty. None is said while the session is writing words of its answer, over a voice, muted or
  in quiet mode, and his mind's own "let me check" right after one is left out.
- **When he needs your yes** (`app/core/engine/guard/asks.js`): the app itself says one short question about what will
  happen, taken from the step and not from the model's words for it, and listens. A plain yes in your voice counts the first
  time, in several languages; "yes, but only the first" is less than all; what it could not make out is asked once more.
  One yes is for the whole job: another try, another wording, the steps that follow, a helper's part. He asks again only
  for what goes beyond it (another person, a higher price, something not named). "Stop" ends it.
- **The second lane** (`app/core/mind/lane.js`): the session takes nothing in while a tool runs. So while a tool of the
  turn has been at work for more than two seconds, a request of three to twenty-five words goes to another warm
  session with no tools, no memory and none of the app's keys. It answers in a sentence or two within four seconds,
  and the mind is told what was answered. It defers (writes DEFER, and the question goes to the mind as before)
  whenever the answer needs anything looked up, is about the work in progress, or is something to do; an answer
  that is late, asks back or claims an action is not said either. Started when first needed, stopped after ten
  minutes unused. Both sessions are one class (`app/features/models/claude-code/minisession.js`).
- **The times of every request** (`app/core/mind/timing.js`): one line per request in `state/logs/turns.jsonl`: how it
  came, when the first sound, the first tool, the first sentence and the end were, in milliseconds, how many steps
  and tools, how many pages of the brain came along (`recalled`) and how often it was looked at (`looked`). Never
  the words. `node tests/live/bench.js` asks a running assistant a fixed list of harmless requests
  and prints the times from that file; it runs only while he is muted, sends each request as a tap (never a spoken
  word, so never a yes), and is not part of the self-test.
- **Only what is his:** The assistant's session does not carry your own Claude Code setup (your skills and plugins, your instructions file for coding, Claude Code's own memory), and of the connectors on your Claude account only the ones he uses: one not used for a month is left out of the next session, and comes back the moment you ask for it (`"claude-code": { "connectors": { "keep": [...], "off": [...] } }` to decide yourself; `"personal": true` brings your whole setup back). Measured on a bare session: 32,400 tokens before its first word with it, 23,300 without.
- **Prefetch:** the weather and the markets are fetched in the background at sensible hours (`self/settings/prefetch.json` to change), so "what's the weather?" or "how are the markets?" is answered from the cache with its card, without a model.
- **Instant commands:** requests you make again and again become instant (`self/settings/shortcuts.json`, filled by the nightly self-review): they run one of the assistant's own tools and speak its answer in about a second.
- **Local layer:** these never wait for the model:
  - time and date
  - volume, media keys and window snapping
  - opening apps
  - reminders and quiet mode
  - display commands, opening a topic of an overview, "give me the screen back"
  - "are you there?", "can you hear me?", "restart yourself"
  - what is on your calendar, once he has read it that day
  - "what did you learn about me?"
  - the PC modes ("low power mode", "full power", "go to sleep"). Told to sleep, he frees what he uses and keeps quiet, also after a restart,
    until you say "wake up" with his name, say his name twice, press him or type to him. Any accent will do: what only sounds like "wake up"
    counts beside his name. His name alone, said about him or misheard, does not wake him. (When he rests by himself after `idleAfter`, his name is enough, as ever)
  - switching harness or model ("use OpenCode", "back to Claude")
  - a plain sum: when all that was said is two numbers and one operation ("what is seventeen times twenty-three",
    "15 percent of 80"), in English (`app/core/mind/intents.js`). Anything else (a third number, a unit, a currency,
    "of that") is the mind's, and the mind is told with the next request what was answered without it
- **Facts at hand** (`app/core/mind/facts.js`): a request that asks about the space on the disks, in any of the five
  languages he speaks, carries what the app measures at that moment as a note, so the mind answers in one step
  with no tool. Nothing is started for it. Not the battery: that cannot be read without starting a program.
- **Looking at your screen:** "look at my screen", "what's this error?", "check my second screen" take a picture of
  that screen while the request is put together, so he starts with it in hand. Only when the words ask him to look
  (`"lookAtScreen": false` switches it off); the pictures are deleted after an hour.
- **Rare remarks:** what he says unasked (a deadline, a kick-off, something he learned) is capped per day
  (`"nudgesPerDay"`, default 3; reminders you set are never counted). A check that fails three times in a row is
  tried only once a day until it works, and he says so once.
- **A wake word that is not yours is not answered:** with a voiceprint, "Hey Friday" from the television gets no
  chime and no listening.
- **Safety:** a guard (`app/core/engine/guard/guard.py`) stops risky actions until you say yes out loud, whichever harness runs: deleting outside his own folders, publishing, installing, wiping a disk, sending data out, running fetched or hidden code, switching off a protection. Closing programs, a restart and everyday settings ask nothing. It reads the code an interpreter would run too (`python -c`, scripts, heredocs), your config and his own folder always need a yes, the brain's pages are not his to change at all, and your yes is checked in the record of what you said (`app/core/engine/guard/consent.py`), not taken from the model.
  It also stops what harms or publishes without any telling word: a file posted to a site, `git -C repo push`, a script fetched and run, a package published, a folder wiped by mirroring. Every file of yours he edits is copied first (`state/backups/edits`, the last twenty versions), so an overwrite can be put back (files up to 25 MB; not his own throwaway and temp files).
- **Languages:** he hears English, French, Portuguese, Spanish, German and Italian, and answers in the language you spoke (the voice speaks English, French, Portuguese, Spanish and Italian).
- **Self-healing:** each part is checked every 10 seconds and only the one that stopped answering is restarted, never the whole assistant:
  - the listener (it reports the mic level several times a second), the voice (asked every 10 s), the harness session (started but never ready, or exited), its proxy, the pop-up window and the desktop orb;
  - a session that took a request and then gave no sign for 90 seconds, no event and no output, with no tool at
    work, is restarted, once (`app/core/engine/plugs/harness.js`); a long tool run is never taken for a hang;
  - backups instead of silence: the Windows voice while Kokoro is down, Claude directly while the Headroom proxy is down (until it is back), the next free model when one runs out on OpenCode, speech recognition on the processor if the graphics card fails mid-request;
  - the microphone follows Windows' default when you plug in a headset or Bluetooth reconnects, is reopened if it only sends silence (muted), and everything warms up again after the PC sleeps;
  - each repair is logged with what the part said before it failed (`state/logs/heal.jsonl`, shown in the health report); a part that keeps failing is mentioned out loud once an hour, with what he did about it, and after eight repairs in an hour it rests (one try every quarter of an hour, not hundreds);
  - a part that still answers but has grown heavy is as broken as one that stopped: what each part takes is sampled every five minutes (`state/logs/parts.jsonl`), and a window over its budget twice in a row while nobody is using him is restarted. At rest the screen draws nothing until something changes;
  - the tray restarts the server, and a startup self-check says out loud if anything is broken.
  - why he started and stopped is in the log. Whoever stops him on purpose asks the app first (the `/shutdown`
    route, which needs the key of this run like everything that steers the app): "stopping: reason" is logged and
    the parts close what they started. Every start logs "started after:" restart, update, watchdog (the tray found
    him gone for 25 seconds and started him), boot, or unknown (ended without a word: a crash, a kill).

### Your accounts and services

Say what you want him to reach ("connect my kite club") and he sets it up (`app/features/abilities/connect`). No service is built in. He takes the way
that fits and says why; yours goes first:
- **A connector** belongs to the AI he runs on, and each says in its own `connect.md` how one is added there. You press Connect on its page.
- **A key** for the service's own API. You copy it, press Yes in a small window of the app, and he never sees it. It is sent to that one address only.
- **A browser with no window.** You sign in once, in a window of its own; from then on he only reads there and cannot press anything. Not for sites that
  sign you out when the window closes, as most banks do.

`how.md` tells him how it is done, `examples/` shows three, and what he learns of a service (its pages, what a row is) is data he writes, no code. Anything he
taught can be in your catch-up, or be looked at every hour and told by itself when something is new, changed or gone. Nothing opens before your yes.
A new way is one file in `ways/`.

### Your apps, through their own command lines

The first time you ask the assistant to do something in a desktop app he doesn't know, he learns it: he finds the best way
to drive it (its own API or CLI, links, or its controls through Windows UI Automation) and writes it a small command
line of its own (`app/features/abilities/apps`, skill `onboard-app`), so the next time it's one call instead of dozens of
screenshots and clicks. A media center, a trading app or a chat app is learnt this way.
- **In the background:** an app in the tray or behind your windows is driven without the mouse and without taking
  your focus, then put back exactly as it was (`appkit` Background).
- **Acting for you only on your yes:** anything that sends, posts, buys, installs or deletes for good is two steps: he prepares it,
  says exactly what he's about to do, and does it after your spoken yes to that, as prepared, once (`appkit` Confirm). A
  message you ordered in so many words goes out on the order.
  A command that would act for you without it fails its check.
- **The whole app, scouted first:** before he builds anything, helpers look side by side for what people do in the app
  (its help pages, what its users ask, its menus), so that he does not decide alone what there is to learn. What a
  command really does and what it only opens for you are counted apart.
- **Tested the way a person uses it:** after an app is learnt, three to five testers use it at once, each from another
  angle; only what needs the screen waits its turn. They only report: too slow (each command is timed), missing, wrong,
  or a yes asked for nothing. Separate checkers challenge each finding, what stands is fixed, and new testers start
  over: at least two rounds, until one leaves nothing to fix, five at most. Nothing is bought, sent or deleted in a test: it stops at the question (`onboard.py round-begin`).
- **Repairing itself, with guardrails:** when using a command shows a problem, he repairs it from evidence only (a
  logged failure, or a wrong result he can reproduce), from a snapshot, and keeps the repair only if nothing that
  worked breaks and every action still waits for your yes; otherwise it's rolled back by itself
  (`onboard.py repair-begin/-end`). At most three a day per app, each written down.

### Abilities

Anything optional the assistant can do is an **ability**: a folder with an `ability.json` (what it is, its tools, the lines it
adds to his instructions, an optional skill, what it needs, nudges it may ask for) plus its files. The product ships the
basics in `app/features/abilities/` (`pc`: control the PC; `web`: look things up; `apps`: learn an app) and a few many people want:
`weather`, `vscode` (on where it is installed), `spotify` (on where Spotify came from the Microsoft Store: only that one
has the tool it is driven with), `trains` (on when the country in the profile is
Switzerland, `"country": "CH"`), `match` (follows a football match) and `whatsapp` (off until you switch it on: WhatsApp has to be in English, and it can
close an account for automated messaging, see [THIRD-PARTY.md](THIRD-PARTY.md)). Everything tied to one person's apps
and interests (markets, football, shopping...) is that person's own: it lives in their brain
(`~/not-skynet-brain/self/abilities/`), the assistant writes new ones as he learns what they need, and theirs win by name
(the log says once when one of theirs hides a shipped one). Switch any of them on or off in `self/settings/settings.json`
(`"abilities": {"whatsapp": true}`); only enabled ones reach his instructions, skills, instant commands and nudges. An
app he learns is off until its check passes.

### The brain

A new assistant gets a brain in `~/not-skynet-brain` at his first start; [the brain's own guide](../app/core/memory/brain/README.md) says how it works. It needs git, and an AI
that can read for it: the one he thinks with, unless that is a cloud model of OpenCode. He reads it and never writes in
it. He plugs himself in, so what you tell him is read once a day like your conversations with the other AIs you plug in;
until then it holds in the conversation, and recall finds it in the record. `venv\Scripts\python.exe -m brain unplug
not-skynet` stops that. While he runs he sees to it that the brain's own program runs too; it ends a few minutes after he is quit.
When you give him another name, the brain's page on how you want him follows by itself within a minute (or at the next start): its name and its own text, and every link
and group that leads to it. What other pages say keeps its words, and the page is still found by the old name.

One who has notes of his own already, or got no brain, keeps them in `~/not-skynet-brain/self/`. To move him to the
brain: make one (`venv\Scripts\python.exe -m brain start`), name its reader in `~/not-skynet-brain/learning/settings.json` if it should not be
Claude Code, quit him from the tray, add `"brain": {"home": "~/not-skynet-brain/wiki"}` to `self/settings/settings.json`, start him. His old notes
are not copied over, and what was said before is not read.

His own folder he organises himself (see `starter/brain/BRAIN.md`), and the code that keeps it is in `app/core/memory/record/`. With a
brain, `profile.md` is the pages in its `me/`, and the journal and fact sheets are in `days/` and `sheets/`:

| | What | In every session? |
|---|---|---|
| `profile.md` | who you are, in sections (people, health and training, money, tastes, routines, projects, how you like him to work), kept short: facts are merged and corrected, not piled up | yes |
| `journal/<date>.md` | what you talked about, what was decided, what's still open | the last few days, with the first request |
| `research/*.md` | fact sheets from research he did for you | the list of them |
| `raw/<date>.jsonl` | the record: every exchange word for word, feedback, pages shown (never edited) | the last few exchanges, after a restart |

Everything else is found when needed: `app/core/memory/record/recall.py "a few words"` searches the record of every exchange and every note in about a tenth of a second. Recall is one interface with ways of finding things behind it: keyword (BM25), a timeline ("what did we decide last week" only looks there; a journal page is of the day it is named after, a note of its `updated:` day), links (notes connected with `[[name]]` come along), and semantic search by meaning once a small local embedding model is installed (`app/core/memory/record/semantic.py --setup`). Most of the brain is conversation, so the two best notes come along with what a search finds, beyond the number asked for. Every index is derived from the brain and can be deleted at any time.

A request that refers to the past is searched for by itself before it goes to the mind (`app/core/memory/record/autorecall.js`). It waits 0.4 s for that at most, whatever the search does. The search leaves out the last half hour (the session has it), returns only passages that hold the words asked for, and looks only at the time the request names ("yesterday", "last week"). A request with fewer than two words to look for, and no time, is not searched for. The words of each day of the record are kept under `state/index`, so a day that did not change is not read twice; deleted, they are made again.

His session is kept small: once the conversation has grown by about 40,000 tokens and you're not in the middle of something, he writes a short journal entry (silently) and a fresh session starts with the profile in its standing instructions, and the journal and the last exchanges with its first request (so the instructions stay the same from one session to the next, and are read from the cache). Every request stays cheap and fast, the model keeps track better, and nothing is forgotten. Where he keeps his own notes, the nightly upkeep (`app/core/memory/record/upkeep.md`) completes the day's journal and tidies the profile; a brain keeps itself in order.

### It improves itself

- **Self-test:** `tests/selftest.py` checks every behaviour that was ever fixed (more than 7,700 checks) in about two minutes, its cases side by side (`--jobs 1` for one after the other): hearing, interruptions, languages, voice commands, the guard, cards, the orb, both harnesses, the brain, the app command lines. It runs in a throwaway home, so it never touches a real assistant.
- **His app command lines:** repaired as he uses them, through the guarded loop above, and listed in the nightly review. Its health report leaves out the check's own test runs and calls with wrong arguments, so what is listed is what really needs repairing.
- **Websites, like apps:** a site he uses more than once gets its own command line too (`onboard.py scaffold-site`, built on `app/features/abilities/apps/sitekit.py`): it runs in a browser of his own, with its own profile, driven directly, so a basket check is one call and not a model step per click. You sign in there once; he never fills a password field.
- **What he learnt can be shared:** `onboard.py share <app>` packs a learnt app into `state/share/`, only when nothing personal is in it (`app/core/engine/guard/scrub.py`). Nothing is sent: the zip is yours to pass on. `onboard.py install <zip>` only unpacks one aside and says what its code reaches for; it becomes his after he has read it to you and you have said yes (`--approved`, checked against your recorded answer). Nothing in it runs before that.
- **One place that looks:** `app/core/evolve/faults.py` lists what failed in the program, how the brain's readings went (in numbers, never a word of a page) and what went wrong on the screen: errors, pages that did not fit, slowness, growing memory.
- **Health:** `app/core/evolve/selfreport.py` reads his own logs (missed wake-ups, rejections, errors, reply speed, your corrections) into a dashboard page and a digest.
- **Nightly self-review** (scheduled in `self/settings/schedule.json` with `"wall": false`, since it reads his own logs and writes his own notes; skill `self-improve`): he learns from your corrections (mishearings, vocabulary), turns requests you repeat into instant commands or abilities of his own (in his brain), and mends his own abilities, skills and rules. What a night finds and cannot settle is carried to the next (`app/core/evolve/openitems.py`): seen on three nights, it is settled or becomes a question for you in the morning. What he has to read is printed as one digest, over every day no review has counted for, with a code in its middle and one at its end; a night counts only when his report holds both (`self/upkeep/selfreview-nights.json`), and the health page says how many did. A correction you make on three days of two weeks is listed as one that comes back.
- **He never changes the framework.** `app/` and `starter/` are the same for everyone, so an update always goes in. What he makes for you is in your own folder (`self/`): abilities, skills, routines, and `rules.md`, what you want always or never. A bug only the framework can mend, and something of yours that others could use too, he puts on a list with the evidence: ask him "what could go in the framework?" (`app/core/evolve/openitems.py framework`), or send one as an issue. The guard refuses him anything else, and so do the tools.
- **Replay tests:** recordings of hard moments are kept on your PC (`state/clips`: rejected as not you, wake-ups that heard nothing, loops, plus ordinary requests as the baseline) and labelled automatically where the outcome is clear. `tests/replay.py` runs them through the hearing before and after a change, so a fix can't quietly bring an old problem back.
- **Vocabulary:** when you correct a word ("I said Galaxus"), it goes straight into the speech model's vocabulary for the next request.
- **Feedback:** "that was too long", "that's wrong", "perfect" are logged for the review, as are the moments you cut him off.

## How it works

```mermaid
flowchart LR
  mic([Microphone]) --> ear["app/features/ears<br/>wake word · voiceprint · Whisper"]
  ear -- text --> mind["app/core/mind<br/>requests · intents · replies"]
  mind -- request --> h["app/features/models/&lt;harness&gt;<br/>Claude Code · OpenCode"]
  h -- events --> mind
  h -- writes pages --> disp[("~/not-skynet-brain/state/display")]
  disp --> screen
  brain[("~/not-skynet-brain/self<br/>record · journal · skills")] <--> mem["app/core/memory/record<br/>recall · upkeep"] <--> mind
  abil["abilities/<br/>+ self/abilities"] --> mind
  mind -- text --> voice["app/features/voice<br/>Kokoro"] --> spk([Speakers])
  mind <--> screen["app/features/screen<br/>the brain on screen · orb · card · pop-up"]
  shared[("~/not-skynet-brain/wiki")] --> screen
  shared --> mem
  brain -- once a day --> reads["brain/<br/>reads · checks · tidies"] --> shared
```

The app never knows which harness runs: every harness gives it the same small interface (`app/features/models/README.md`), and the app finds every harness folder in `app/features/models/` by itself. Inside the app each part is one module that gets a shared context and reacts to events (`app/core/engine/run/main.js` lists them), so a new feature is a new module, a new harness is a new folder, and anything optional is an ability. `ARCHITECTURE.md` has the three parts and the four contracts that hold it together.

## Installing by hand

`install.ps1` does all of this; these are its steps, if you prefer to do them yourself.

1. **Clone** into your home folder as `not-skynet` (for example `C:\Users\you\not-skynet`). Any folder works: nothing in the code assumes where it is.

2. **Python environment** in `venv\`:
   ```powershell
   $env:UV_PROJECT_ENVIRONMENT = 'venv'
   uv sync --frozen --python 3.12
   # or, with speech recognition on an NVIDIA GPU:
   uv sync --frozen --python 3.12 --group gpu
   ```

3. **Models.**
   - Put `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the [kokoro-onnx releases](https://github.com/thewh1teagle/kokoro-onnx/releases) in `downloads\model\`.
   - The speaker model for the voiceprint goes in `downloads\model\spk.onnx`: the WeSpeaker VoxCeleb ResNet34 model (`wespeaker_en_voxceleb_resnet34.onnx`) from the [sherpa-onnx speaker recognition models](https://github.com/k2-fsa/sherpa-onnx/releases).
   - The wake word models: `venv\Scripts\python.exe -c "import openwakeword.utils as u; u.download_models(['hey_mycroft_v0.1'])"` (the listener also fetches them itself if they are missing). The speech model: `venv\Scripts\python.exe app\features\ears\speechmodel.py` (`--card` with an NVIDIA card); without this he fetches it as he first starts.

4. **Let the Python parts find each other** (a `notskynet.pth` in the venv; the assistant also does this on every start):
   ```powershell
   venv\Scripts\python.exe app\core\engine\settings\notskynet_paths.py
   ```

5. **App dependencies:**
   ```powershell
   cd app; npm ci
   ```

6. **Your assistant** (all private, outside the repository). On the first start Not Skynet creates `self` and `state` in `~/not-skynet-brain` from `starter/`:
   - Nothing to fill in: on the first start Not Skynet introduces himself and gets to know you, one question at a time
     (name, city, country, languages, pronouns, work, what you want him for, kept in `~/not-skynet-brain/self/settings/profile.json`).
     After that, every start ends in a short **Waking up**: the first time you speak, a floater shows his systems,
     his memory and what he still doesn't know about you, while he answers. Missing basics he first looks for in
     what you've already told him (his notes, past conversations); whatever is still missing, he asks you.
   - His instructions are `~/not-skynet-brain/self/instructions.md`: start from the seed's and make them yours. Places are written
     as `{PRODUCT}`, `{BRAIN}`, `{CONFIG}`, `{STATE}`, `{DISPLAY}`, so nothing names a folder.
   - Skills go in `~/not-skynet-brain/self/skills/<name>/SKILL.md` (Claude Code gets them as a plugin of the assistant's session only;
     OpenCode gets a list of them), next to the ones that come with the abilities you switch on.
   - An older install that kept everything in `data\` is moved into `~/not-skynet-brain` on its first start (the old folder is
     kept as `data.migrated`; `node app\core\engine\run\instance.js --rollback` puts it back).

7. **Your voiceprint**, so interrupting works and the TV can't talk to it: once the assistant runs, he offers to learn your
   voice when you first meet, and "learn my voice" does it any time (he puts a few lines on screen to read aloud and
   keeps only what is clearly you).

8. **Start** with `start.vbs`, or `start.vbs --open` to open Settings on the brain's screen too. It runs in the background with a tray icon and the desktop orb. For the cleanest restart, use `app\core\engine\run\restart.ps1` (`-Open` also opens Settings).

Nothing is added to your own Claude Code settings: the assistant's session gets its hooks (the guard, progress lines, the change gate; in the terminal session also the one that reads the answer aloud, which a streaming session does not need) through its own settings file, so your other Claude Code windows are unaffected.

## Project layout

```
assistant/                 THE PRODUCT (this repository: generic, nothing personal)
  start.vbs             the one way to start Not Skynet
  app/core/             main.js wires the parts; paths (+ layout.json), the instance, settings, server, what comes in from their
                        accounts (incoming), self-healing, the self-report, safe merges (fixguard, for who works on the product), updates, consent (his
                        yes), appkit (the base of every app command line), languages, restart
    mind/               requests in, replies out, instant intents, the prompt, prefetch, background jobs, and the
                        harnesses: claude-code/, opencode/ (contract: features/models/README.md), the guard (commands and the code
                        they run), the change gate, Headroom
    memory/             his memory's engine: recall and search, the journal, the upkeep of notes of his own
    routine/            waking up, schedule, reminders, presence and nudges, the activity watcher, cleanup
  app/core/memory/brain/
                        the brain (its README.md): pages and search, papers, conversations and their reading, the plug for an AI
  app/features/         ways to talk to him, to see him, and what he can use; socket.js, where another voice plugs in
    ears/               the listener (wake word, Whisper, voiceprint, barge-in), mishearings, echo, voice enrolment
    writing/            the conversation in writing: what was said, and a line to type in
    voice/              Kokoro text to speech (Chatterbox, the natural voice, in engines/, optional), the Windows voice as
                        backup, how things are phrased
    engines/            hearing and voice engines someone added (its README.md)
    screen/             os/ is the screen itself (its server, the terminals, the page in os/web/); the rest is the assistant's side: its
                        window, the orb, glance card, pop-ups and tray, the display kit (web/), status lines
    abilities/          the basic abilities every assistant has: pc (control the PC), web (look things up), apps (learning
                        a desktop app: onboard.py)
  app/gateway/          where another AI they plugged in hands something over (docs/socket.md)
  starter/              what a new assistant starts with: instructions, BRAIN.md, eleven starter skills (daily-round,
                        errands, first-awakening, goals, house-admin, inbox-watch, message-watch, my-evening,
                        self-improve, trip-prep, week-plan), an empty profile
  tests/                selftest.py (every fixed behaviour), cases/ (one file per bug), screen/ (the tests of that part; the brain's
                        are in app/core/memory/brain/tests), replay.py, mic_check.py
  docs/                 this reference, ARCHITECTURE.md (the two projects, the four contracts everything hangs on), the changelog, the
                        privacy notes, the licences of what he is built on, and the README's pictures

~/not-skynet-brain/     YOUR BRAIN (never in the repository; BRAIN_HOME moves the pages): wiki/, the pages, and learning/, its settings
                        and what it notes about its work

~/not-skynet-brain/self, state
                        THE INSTANCE (yours, never in the repository; NOTSKYNET_HOME moves it), in the same folder
  self/settings/        settings, profile (the basics: name, city, country, languages, pronouns, work, what you want him for),
                        voiceprint, hot words, mishearings, shortcuts, schedule, personal.json
  self/                 what he has become: instructions, journal, fact sheets (profile and notes without a brain), skills, his own
                        abilities and app command lines (whatsapp, spotify...), the raw record, recall checks
  state/                throwaway: logs, caches, pages shown, voice cache, clips, app run logs and
                        repair snapshots, backups
```

## Settings

Settings is one window on the brain's screen (`app/features/screen/os/web/settings.js`). Say "open your settings", press the
word **Settings** on the screen, type "settings" on the brain's line, or use the tray icon or the small light's menu.
When the brain was put away it comes up for it, and the window says how to put it away again. Its pages stand on the left, each
with a word on how it stands. A page is one column of rows: what it is on the left, what you press always on the right.

- **Talking**: what he calls you, the wake word, when he listens on, the microphone, his voice, loudness and speed, dictation.
  *Fine tuning* holds how long he waits and how much he reads aloud.
- **Thinking**: signing in, how hard he thinks, a fresh start, and where your words go.
- **By itself**: quiet for now, what he may say unasked, what this PC tells you, the daily spend on unasked work.
- **What it may do**: three rows, each "Just does it" or "Asks first": your calendar, sorting mail and drafts, playing things.
  Below them what asks once unless you ordered exactly that: writing to people, money, putting something online, deleting for
  good, programs and what could harm the PC. Those have no light. Kept in `self/tracking/trust.json`, which your word to him
  ("ask me first for that") changes too.
- **Routines**: what runs by itself, when it last did, on or off, its time, and Erase.
- **Apps**: each ability on or off, and "Teach it an app".
- **Your brain**: its last and next reading, what it holds, your accounts, what it may read, who reads for it and the AIs plugged
  in. What the brain reads is changed in the brain's own window ("Get to know me").
- **Safety**: what is always on, what he may see, and what protects you. A setting weaker than it should be stands there in red.
- **This PC**: the health check with what is wrong and how to put it right, how much of the PC he takes, going idle, show the
  brain, pop-ups, what leaves this PC, the version and whether a new one is ready.

A light is pressed and saved at the press. What only your own hand changes has no light and says where it is changed:
every safety setting, what the brain reads, what he thinks with, the model of each part. Looking at
your screen and pointing can be switched off there, and on again only by your own hand. With `"stage": false` the
brain comes up for Settings only, and "Put it away again" hides it. No key or
password is shown or typed there: a service's key goes in `self/settings/keys.json`, and Settings says only "Key found" or
"No key". What the window may change is one fixed list (`app/core/engine/settings/settingsdesk.js`), each with its limits; anything
else it sends is refused.

They're saved in `~/not-skynet-brain/self/settings/settings.json`. The right-click menu on the desktop orb covers Settings, mute and quiet mode.

In the file (quit him first: he writes it himself while he runs). Some of these have a light in Settings too; most are only here:

| Key | Default | What it does |
|---|---|---|
| `turnModel` | `1` | A small model that hears whether you have finished speaking (`app/features/ears/turnend.py`): `0` off, `1` its opinion is logged, and when it is 0.9 or surer it cuts the long "patient" wait (after words that do not read as finished) to 1.5 s, `2` it also moves the wait after a finished sentence. It needs its file in `downloads/voice-engines/smart-turn/`; without the file it has no opinion and costs nothing |
| `lane` | `true` | The second lane: a quick question answered while a tool runs. `false` turns it off |
| `laneModel` | the harness in use | The model of the second lane: nothing set follows the harness (Claude Code: `sonnet`); or a Claude model, `"opencode:PROVIDER/MODEL"`, `"codex:MODEL"`, or a service (`"openai:..."`, `"openrouter:..."`, `"local:..."`, `"server:..."`). On OpenCode and Codex, `"helperModel"` in that harness's options names one model for all its helpers |
| `secondLook` | `true` | A mission's result is checked against what was asked before it is called done. `false` turns it off |
| `lookModel` | the harness in use | The model of that second look, spelled as `laneModel` (Claude Code: `haiku`) |
| `ackAfter` | `4` | Seconds after a request before a plain "One moment.", when no tool is known to be at work |
| `sideRuns` | `true` | Routines run beside the conversation. `false`: they go to the session he talks in |
| `workers` | `true` | Long work in a run of its own beside the conversation. `false` turns it off |
| `dailyBudget` | one and a half times the median of the last seven days, once four are known | Dollars a day for unasked work; over it, scheduled requests not marked essential wait for tomorrow. `0`: no limit |
| `phoneNotes` | `true` | While you are away, what you asked for goes to your phone, and at most three other things a day (between 8 and 22). `false`: never |
| `autoBriefing` | not set | `true`: the first time you sit down each day he begins by himself to tell you what is new. Not set, or `false`: on a new day he waits until you call him |
| `getReady` | `true` | A block or a calendar event is got ready about twenty minutes before. `false` turns it off |
| `wakeScreen` | `true` | The *Waking up* page at the first request after a start, when there is something to see. `false`: never |
| `workFloater` | `false` | `true`: a floater with his steps while he works (the orb's captions show them otherwise) |
| `idleAfter` | `15` | Minutes unused before he goes idle. `0`: never. Under 15, the natural voice rests then and his hearing at 15 |
| `downloadNotices` | `true` | A word when a download has finished. `false` silences it |
| `noticeJobs` | `[]` | Names of programs whose end is worth a word, added to the ones he knows |
| `stage` | `true` | The screen, full screen on the orb's monitor (also in Settings). `false`: the desktop orb and pop-ups only |
| `brain` | set at the first start of a new assistant | `{"home": "~/not-skynet-brain/wiki"}`: what is known of you is in that brain, which he and other AIs read, and the screen shows it |
| `projectsFolder` | found | Where your projects are: terminals open there |
| `terminalClaude` | `"claude"` | The command a Claude terminal runs |
| `popups` | `true` | Pop-ups beside the desktop orb when the screen is off. `false`: pages open in the window |
| `popupSounds` | `true` | The small sounds of a floater arriving and a step changing |
| `resourceMode` | not set (automatic) | The PC mode held on: `"low"` or `"max"`. Written by "low power mode", "full power", "automatic mode" |
| `chatterboxVoice` | `""` | Which recorded voice the natural voice speaks with (its file); empty is the standard one. Written when a voice is picked |
| `voiceEngine` | `"kokoro"` | Which engine speaks: `"kokoro"`, `"chatterbox"` (the natural voice), or `"server:ADDRESS#MODEL@VOICE"`: any program or service that speaks the OpenAI speech protocol. Kokoro says a line the server cannot |
| `hearingEngine` | `"whisper"` | Which engine hears: the built-in Whisper (`"whisper:NAME"` for another size on the graphics card), or `"server:ADDRESS#MODEL"`: any program or service that speaks the OpenAI transcription protocol. Plain http only on this PC or your network; a key goes in `self/settings/keys.json` (`"hearing"`, `"voice"`) |
| `echoCancel` | `false` | `true`: his own voice is taken out of the microphone (needs the `livekit` package) |

### Harnesses and models

The assistant can run on any harness in `app/features/models/`. Say "switch to OpenCode" / "back to Claude"; his session restarts on it and everything else (voice, orb, pop-ups, local commands, the brain, schedules, skills, the safety guard) stays the same. In `self/settings/settings.json`: `harness` (`claude-code` | `opencode`), and each harness's own options under its name.

- **Claude Code** (`"claude-code": { "provider": ..., "model": ..., "effort": ..., "stream": ..., "connectors": ..., "extraArgs": [...] }`): an interactive Claude Code session in a background terminal, followed through its session log. The provider is any Anthropic-compatible endpoint:
  - `claude`: your Claude plan, directly. `"proxy": true` sends it through the Headroom proxy on port 8787 instead (Claude
    directly while it is down); off by default: measured here it saved 2.6% of tokens and made one call in ten a second or more slower.
  - more: add an entry to `self/settings/providers.json`, for example `{ "kimi": { "label": "Kimi", "base": "https://api.moonshot.ai/anthropic", "key": "...", "models": { "sonnet": "kimi-k2" } } }`. It answers to its name by voice. Skills, hooks, MCP servers and the claude.ai connectors keep working on it, because they come from the harness and your Claude login; only the model calls change. Anthropic's built-in web search does not exist there, so he opens pages himself instead (WebFetch, or Chrome).
  - A usage limit is said with its reset time, or that none was given (unasked work then waits one hour, two, four, up to a day); he never switches provider by himself.
  - A Claude login has an end (`claude auth status --text` shows it, and using Claude Code does not move it). He looks
    once a day and says so when it has run out; signing in again, in Settings (Thinking) or with `claude auth login`,
    is yours to do. `claude setup-token` prints a token that lasts a year, which you set yourself as the
    `CLAUDE_CODE_OAUTH_TOKEN` environment variable: with it there is no login to renew, but the claude.ai connectors
    (mail, calendar) do not work, so it is for someone who uses none.
- **OpenCode** (`"opencode": { "model": ... }`): a headless OpenCode 2 server, talked to over its API and event stream; the terminal in his full window attaches to the same session. Any `provider/model` it knows; empty means the free `opencode/deepseek-v4.1-flash-free`. When a model runs out of free usage or fails, the request moves on by itself to the next free model (`FALLBACKS` in `app/features/models/opencode/server.js`), and back to the chosen one an hour later. Free `opencode/*` requests go through a private Headroom proxy on port 8791. Claude.ai connectors and the Claude in Chrome extension only exist on Claude Code; on OpenCode he says so when a request needs them.
  - **Local models through Ollama:** `ollama/<model>` works if the model advertises `tools` in `ollama show <model>`; thinking is switched off for local models, since slow reasoning breaks a spoken conversation. His instructions are about 20,000 tokens, so the model needs a context larger than that (`num_ctx`; Ollama gives 4,096 on a card under 24 GB unless told otherwise): what does not fit is cut, and the health check says when that is so. Small local models are weak at the assistant's job (long instructions, many tools), so expect much worse answers than from the hosted ones. Nothing is sent online when a local model fails: he says so instead of moving on to a free online model. It is unloaded when his session ends.
- `NOTSKYNET_HARNESS=opencode` overrides the setting for one launch.

**Full local** (`app/features/models/fulllocal.js`): "run full local" moves his thinking, hearing, voice and small helpers onto this
PC, and "back online" (or "back to Claude") puts everything back as it was, after a restart too. For when the usual
model cannot be reached, or when nothing should go to a model elsewhere. Web lookups, the weather, mail and other
services still use the internet. Nothing is chosen for you: name the model as `"local"` in `settings.json`:

- `{ "model": "NAME" }`: a model Ollama holds, on this PC. To give it a larger context, write a file with the two lines
  `FROM NAME` and `PARAMETER num_ctx 65536`, run `ollama create MYNAME -f FILE`, and use `MYNAME` here. More context takes
  more of the graphics card.
- `{ "model": "NAME", "url": "http://127.0.0.1:1234/v1", "start": ["C:/path/server.exe", "--port", "1234"], "context": 32768 }`:
  one in any other server on this PC that speaks the OpenAI protocol (LM Studio, llama.cpp). `start`, if given, is the
  server program itself; `context` is how many tokens the model takes in. Turn the model's thinking off in that server.

It runs through OpenCode, which has to be installed, and the model has to be able to use tools.

A server that is not running is started when it is needed (Ollama needs no `start`) and stopped afterwards; one that was
running already is left alone. A model or server that is missing is said, and he stays where he was. Hearing, a voice or a
helper that is set to a service elsewhere is on its built-in, or follows the model, meanwhile. The brain's daily reading is
done by the same local model until you are back online. A background job that was
running already finishes on the model it started with.

**Scheduled requests:** anything you want done every day goes in `self/settings/schedule.json`, for example `{"name": "Cart check", "at": "18:40", "days": "daily", "prompt": "Run your cart-watch skill and tell me only if something is cheaper."}`. The assistant runs each one when he is idle and you are not in a game or a call, and stays quiet unless the result is worth hearing.

### Each part, and what else it can be

| Part | What it is out of the box | What else it can be |
|---|---|---|
| **His name and wake word** | The name you gave him at your first meeting ("Friday" until then); you wake him with "Hey" and that name | Any name in the letters A to Z, accents included: tell him, on any day. What the new name needs is fetched (17 MB, once) and tried first; until then, and when that fails, he keeps the old name and wakes to it. Three names have a trained wake word (Alexa, Mycroft, Rhasspy); any other is matched by a small English keyword model, with a second look by the speech model when it is not sure. Said by 28 computer voices across a room, "Hey Friday" was caught about as often as "Hey Mycroft"; on one person's own microphone a trained word did better. To have one for your name, train an [openWakeWord](https://github.com/dscripka/openWakeWord) model for your name and point `"wakeModel"` in `settings.json` at the file (or give it the name of a model that project publishes). If the recogniser keeps writing your name another way, list those spellings in `"wakeHeard"`. Both, and `"wakeEngine"`, belong to the name he has: with a new name they are put by under `"wakeWas"` and are back when that name is. A model file with the new name in its own name stays. |
| **Thinking (the text model)** | Claude Code with your own Claude login | Any Anthropic-compatible provider (`self/settings/providers.json`), or Codex with a ChatGPT plan (`"harness": "codex"`), or OpenCode with any `provider/model` it knows, local models through Ollama included. A new harness is one folder in `app/core/mind/` ([the contract](../app/features/models/README.md)). |
| **The small helpers** (the second lane, the screen pilot, the second look at a mission) | They run on the harness you chose: Claude's small models on Claude Code, a session of its own on OpenCode or Codex. One that is too slow for its job there rests by itself. | `"laneModel"`, `"pilotModel"`, `"pilotEyes"`, `"lookModel"` in `settings.json`: a Claude model (`"haiku"`), a harness's model (`"opencode:PROVIDER/MODEL"`, `"codex:MODEL"`), or a service: `"openai:MODEL"`, `"openrouter:VENDOR/MODEL"`, `"local:MODEL"` (a model Ollama holds on your PC) or `"server:ADDRESS#MODEL"` for anything that speaks the OpenAI chat protocol. Key for a service: `"helpers"`, or the service's own name, in `self/settings/keys.json`. On OpenCode and Codex a helper has no tool at all (the guard refuses every call it makes), and none can be shown a picture, so the pilot's eyes need Claude Code or a service. |
| **Hearing** | Whisper on your PC, the large model on an NVIDIA card and the small one on the processor | `"hearingEngine"` in `settings.json`: `"whisper:medium"` for another Whisper size, `"server:http://127.0.0.1:8000#model"` for any program or service that speaks the OpenAI transcription protocol, `"openai:whisper-1"` or `"elevenlabs"`. |
| **Speaking** | Kokoro, on the processor | Its other voices ("change your voice"), the natural voice (Chatterbox) on a card with 6 GB or more, or `"voiceEngine"`: `"server:http://127.0.0.1:8880#model@voice"` for any program or service that speaks the OpenAI speech protocol, `"openai:tts-1@alloy"` or `"elevenlabs:VOICE_ID"`. Kokoro says the line whenever that engine cannot. The OpenAI and ElevenLabs engines follow those services' published protocols and have not been tried against the live services. An engine of your own can also be a Python file in `app/features/engines/` ([how](../app/features/engines/README.md)); Windows' own voice is there as `"voiceEngine": "sapi"`. |

He does need an agent harness to think with: without Claude Code, Codex or OpenCode installed there is nothing to answer
you. Each of these is named in `self/settings/settings.json`, by your own hand, and a service's key goes in `self/settings/keys.json` beside it. Settings shows which parts leave this PC and whether a key was found, and changes none of it. Which services can fill which part is one table, `app/core/engine/plugs/catalogue.json`: a service that speaks the OpenAI
protocol is one entry there. Hearing, the wake word and speaking stay on your PC unless you point one of them at a server elsewhere; a key such
a server needs goes in `self/settings/keys.json` in your own data folder (`{"hearing": "...", "voice": "..."}`, or `{"openai": "..."}` / `{"elevenlabs": "..."}` for both parts), never in the product.
