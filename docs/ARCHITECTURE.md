# Architecture

**A brain is a wiki, a core, features and a gateway.** The wiki is the pages, the other three are the folders in `app/`. The assistant's name is just what a person
calls the whole.

| Part | What it is | Where |
|---|---|---|
| The wiki | What is known, as plain pages. One checked writer changes them, everybody else reads | The pages are in `~/not-skynet-brain/wiki`; what reads, learns and writes them is part of the core: `app/core/memory` |
| The core | Thinks, does, guards, remembers, and runs all that runs by itself: the routines, the workers, the wiki's own program and every source both use | `app/core`, with `engine/`, `mind/`, `memory/` and `evolve/` in it. In `memory/`: `read/` looks at the pages, `learn/` learns and connects, `write/` writes, `record/` is what was said, `brain/` is the way in |
| Features | Ways to talk to it and see it, each to be switched off or swapped: voice, typing, the screen, and what it can use (the PC, the web, an app) | `app/features`: `ears/`, `voice/`, `screen/`, `abilities/`, the socket (`socket.js`) |
| The gateway | Other AIs: they read the wiki, and what they want done passes through the core | `app/gateway/act/gate.js`; the plug on the wiki's side is `app/gateway/read/mcp.py` and `app/gateway/act/gate.py` |

How to plug in another voice or another AI: [socket.md](socket.md).

**One clock.** What runs by itself at a time hangs on one clock (`app/core/engine/run/clock.js`): the schedule, the small checks,
reminders, the watches, new messages, getting ready, the close of the day, the nightly tidy. It alone ticks and says what is
due; one that throws is logged and stops nobody. It also says when the wiki's program reads: the hour that has come is in
`owner` (below). A brain without an assistant, or one whose assistant has been gone for four minutes, goes by its own clock.
Both mean the same hour, so nothing is read twice. What only keeps a part alive (voice level, screen, health) keeps its own timer.

**Read once.** Mail and calendar come in through the core (`app/core/engine/plugs/incoming.js`): it reads an account by code, once for
everybody, and keeps it in memory for a few hours. The wiki's program asks it, the routines and "what's on today?" use the
same reading (`app/features/presence/agenda.py refresh`). Without a core, a brain on its own reads them itself.

**A source is one file.** What the wiki may read by itself (documents, the browser, the calendar, mail) is a file each in
`app/features/sources`; the top of `documents.py` says what one must have. The list, the commands, the screen, the order and
the guard go by the files that are there, so a new one is added and removed as a file (take back first what came from it: `sources NAME remove`; what is left on the pages stays private). One that does not load is left out and named. An AI whose conversations are read is
one file in `tools/` there. Only the product's folder counts: nothing the assistant writes in `~/not-skynet-brain` is ever run by the wiki's program.

**One switch for each source.** An account the person switches off (Settings, "Your brain") is off for the talks, the
routines and the wiki alike: the core writes what is off into the wiki's settings (`owner`, every minute and at each
change), and the wiki's program refuses it, also while the core is not running. The privacy filters between a source and
the AI that reads it for the wiki are the wiki's own and stay there. The wiki's program starts and ends with the core.

The program of the pages works without the assistant running: `python -m brain` (`app/core/memory/brain`) has its own MCP
server, tests and guide, and `install.ps1 -BrainOnly` sets up that alone. It runs from this folder and its `venv/` too: there is
one program and one Python, and no copy of it anywhere else. What the brain knows is in `~/not-skynet-brain` (`wiki/`, and
`learning/` with its settings and notes).

| Part | Where | What it may do | What it needs of the others |
|---|---|---|---|
| The wiki | `app/core/memory/brain` ([its own guide](../app/core/memory/brain/README.md)) | Reads what is said to the AIs plugged into it, checks it and writes its pages. Any AI may read them over MCP; none writes there | Nothing |
| The assistant | `app/core`, `app/features`, `app/gateway` | Talks with the person and works for them. It reads what is known of them in that brain, or keeps it in its own folder (3, below) | Nothing: without the screen there are the orb and pop-ups |
| The app | `app/features/screen`; the screen itself is `app/features/screen/os` | Shows the brain, terminals, what the assistant shows and docked apps. It never writes to the brain | The brain's `store.py` and `search.py`, to read, and `app/core/engine/settings/notskynet_paths.py` for the settings; the assistant only if he is there |

**Between the app and the voice** there is one way: `os/bridge.js` joins the assistant's app as its screen, with the
address in `state/endpoint.json`, and carries messages both ways; its token never reaches the page. On his side
`display.js` sends pages, `skynet.js` sends what is said to the screen itself (a page of the brain, a terminal, room for a
docked app) and hears what is open on it. Another screen could take that place by speaking the same messages.

**The screen's processes:** `server.py` serves the page, on this computer only and only with its key; `terminals.js` holds
the terminals; `shell.js` is one terminal, in a process of its own, so that one that fails takes no other along. They run
outside the assistant's process tree, so terminals outlive his restart. `client.py` finds or starts it, and replaces an
older one only when no terminal is open. `stage.pyw` is his window round the page.

Within all of it, two things never mix:

- **The product** — this repository. Generic code anyone installs. Nothing in it belongs to one person.
- **The instance** — one person's assistant, in `~/not-skynet-brain`: `self` and `state` (or wherever `NOTSKYNET_HOME` points). It
  starts from `starter/` and grows from use. Nothing in it is ever committed to the product.

The brain's own part, `wiki` and `learning`, lies beside them in `~/not-skynet-brain` and is the person's in the same way. No AI writes in that folder but in
`self` and `state`: the guard closes everything else in it, also what comes there later.

Updating the product never touches an instance; deleting an instance never touches the product.

Only four things below are fixed contracts. Everything else (file names, folders inside the app, how the brain
organises itself) may change whenever it stops working.

## What every change is judged by

Four criteria, in this order when they pull against each other (say so when they do):

1. **The PC's resources**: managed and optimised by the assistant himself, never by the person; never felt, even in a game
   (`app/core/engine/run/resources.py`: models follow what the PC can spare, his processes yield, idle when unused).
2. **Tokens and cache**: the best answer at the lowest cost: small stable prompts that cache, one call instead of
   many small steps, a session that carries only what is his, nothing re-read that need not be.
3. **The voice and the conversation**: human, smooth, easy and reliable: the natural voice (Chatterbox) as much as
   possible and one consistent voice; no waits in silence; never talking over the person.
4. **Self-improving and self-healing, with guardrails**: changes only from evidence, each proven by a test, kept only
   if nothing that worked breaks, rolled back by themselves otherwise; strict enough to stop hallucinated fixes, not
   so strict that nothing improves.

## 1. Product and instance

```
not-skynet/                the product
  app/core/             start, settings, accounts, guards; mind/, memory/ (with the program of the pages: brain/ is the way in), evolve/
  app/features/         ears/, voice/, writing/, screen/ (the app), abilities/ (optional, each self-contained: see 4), socket.js
  app/gateway/          where another AI hands something over
  starter/              what a new instance starts with
  tests/  docs/  start.vbs  install.ps1  get.ps1  pyproject.toml  uv.lock

~/not-skynet-brain/     the person's: wiki/ (the pages) and learning/ (settings and notes) are the brain's, and the instance is
  self/                 what he knows and has become (see 2 and 3); grows organically
  self/settings/        settings and identity: settings, profile, voiceprint, hot words, mishearings, shortcuts
  state/                throwaway: logs, caches, indexes, pages shown, run files, flags, backups
```

Only `app/core/engine/settings/paths.js` (Node) and `app/core/engine/settings/notskynet_paths.py` (Python) know where things are. Both read the same
table, `app/core/engine/settings/layout.json`, which says where each instance file lives (`config/`, `brain/` or `state/`, which
stand for `self/settings`, `self` and `state`; a home that `NOTSKYNET_HOME` names has them by those first names; anything not listed is state). Code asks for a file by name (`P.data('settings.json')`) and never builds an instance path
itself. Hooks and other processes started by the app get the locations through the environment
(`NOTSKYNET_HOME`, `NOTSKYNET_ROOT`).

`state/` can be deleted at any time: everything in it is rebuilt or was disposable. `self/` is the
person's and is backed up before any migration.

## 2. The raw record

`brain/raw/YYYY-MM-DD.jsonl`, append-only, one line per event:

```
{"id": "r-20261121-000123", "at": "2026-11-21T10:31:02Z", "kind": "turn", ...}
```

`kind` is one of `turn` (one exchange: what he said, what the assistant said), `feedback`, `event`, `page`, `research`
(more may be added; readers ignore kinds they don't know). It is the ground truth: everything else in the brain can
be rebuilt from it. Nothing edits it, except **forget**.

## 3. Recall

One question, asked one way: `recall(query, {limit, kinds})` returns `[{text, source, score}]`. Search features
(keyword, semantic, links and timeline: `app/core/memory/record/search.py`) are backends registered behind it. Every index they build is
derived from the brain and kept in `state/`, so it can be deleted and rebuilt with the same answers.

The brain's own layout is his. Notes are plain markdown, linked with `[[note name]]`, with a small front matter:

```
---
sources: [r-20261121-000123, r-20261122-000007]
updated: 2026-11-22
---
```

**Forget rule:** forgetting removes the raw entries, then every note whose `sources` cite them is rewritten without
them (or removed), as is every other text file of the brain that mentions it, then the indexes are rebuilt. So nothing
survives in a summary that was forgotten in the record. What is outside the brain is named, not touched (`docs/PRIVACY.md`).

What he knows lives in the brain that other AIs use too when `self/settings/settings.json` names it: `"brain": {"home": "<its
folder>"}` (`"code"` names another copy of its library than the product's `app/core/memory/brain`). A new instance gets one at its first
start (`engine/run/instance.js`); one with notes of its own is left as it is. He reads that brain and never writes in it: the guard
refuses it, and no yes opens it. It reads his record once a day like the conversations of any plugged-in AI
(`app/features/sources/tools/not_skynet.py`; he plugs himself in, once), and its own library cuts and ranks its pages. His own `brain/` keeps
how he works: instructions, character, skills, what he tracks, the record, his journal (`days/`) and fact sheets
(`sheets/`). Nothing is tidied from here then. When that brain is out of reach he starts with his own folder and says so.
Without the setting nothing of this applies (`engine/settings/paths.js`). Forgetting reaches only his folder; for the brain he shows
the person the command they type.

His folder is its own local git repository (never pushed): every change he makes is a commit with a reason, so his
growth can be read back and any bad change reverted.

## 4. Abilities

An ability is a folder with an `ability.json`:

```json
{ "name": "weather", "description": "Weather now and today", "tools": ["weather.py"],
  "skill": "SKILL.md", "needs": [], "default": true }
```

plus its files. The app finds abilities in `app/features/abilities/` (shipped with the product) and `brain/abilities/` (ones
the assistant wrote himself), and tells the harness about the enabled ones. Which are enabled is in `self/settings/settings.json`.
`needs` names what has to be there: `{ "app": "Visual Studio Code" }` (installed on this PC; `"called"` names it in words) or `{ "country": "CH" }` (in the
profile). Unmet, the ability is off and the list says why, unless the settings switch it on by name.
Abilities belong to the assistant, not to the brain. One never reaches into another; it gets what it needs through
`notskynet_paths` / `paths` and its own files.

## Self-improvement

- What he learns about his work goes into **his folder** (`brain/`): his instructions, skills, his own abilities.
- A fix to the **product's** code is a proposal (`brain/proposals/`: a patch, why, and its test) for review, never
  an automatic change, so every instance stays updatable. The automatic nightly merge of his own fixes exists only in
  developer mode (`settings.json` → `developer: true`).

**One loop**, for the program, the wiki and the screen alike, run by the nightly review (the self-improve skill):

1. **Look.** `app/core/evolve/faults.py` is the one place that looks at all three: what failed in the program; how the wiki's readings
   went (numbers only, never a word of a page); the screen's errors, pages that did not fit, slowness and growing memory (this one is only looked at, never what a fix is undone for). How the
   person uses it (`habits.py`, `handwork.py`) is looked at beside it, and becomes new routines.
2. **One list** of what is wrong: `openitems.py`.
3. **Fix in a copy**, 4. **test** there: `change.py`.
5. **The person's yes**: `fixes.py`, or a proposal. How the screen looks is taste, and only ever proposed.
6. **Watch**: `fixguard.py` compares the assistant's rates and the wiki's and the screen's figures with the days before, and undoes
   a merged fix that made them worse.

The wiki's own tidying of its pages is not part of it: that stays in its guarded pipeline, at its time, and the loop sees how it went.

### Changing safely

The assistant changes himself, so every change passes through layers that keep a mistake from breaking him:

| Layer | What it does |
|---|---|
| `app/core/evolve/change.py` | The only way into the product: a worktree (own folder, own branch, own small venv that borrows the packages), the whole self-test on that code, then a merge (developer mode) or a proposal. |
| `app/core/engine/guard/changegate.py` | Before an edit: refuses edits to the product in place (also shell writes, copies, deletes, git changes there) and to the raw record; copies his files to `state/backups/edits`. A file of the person's own is copied first (up to 25 MB, not his throwaway and temp files). After an edit: a data file that is no longer valid JSON, instructions or a profile emptied or gutted, the safety rules removed are put back at once; a broken ability or tool is reported to the assistant to fix. |
| `app/core/engine/run/doctor.py`, `app/core/engine/run/doctorpanel.js` | The one health check: every part reports rows of what, ok, why and fix (a problem always with its fix); read by the installer, the app itself (`app/core/engine/run/cure.js` puts right what it can), his own voice and the release's fresh install. What the running app knows reaches it through `state/live/problems.json` (`app/core/engine/run/health.js`). A new check is a function with `@part`. |
| `app/core/engine/run/instancecheck.py` | The rules, and a check of the whole instance at start (in the self-check) and in the nightly review. |
| `app/core/engine/run/seedmanifest.js`, `starter/manifest.json` | The hash of every version of the seed's instructions and skills ever shipped. On a start `engine/run/instance.js` (`seedUpdates`) replaces an instance copy that is an untouched earlier version (kept under `state/backups/seed-updates`) and leaves an edited one, said once. Regenerated with `node app/core/engine/run/seedmanifest.js` when a seed file changes; the self-test fails if it was not. |
| `app/core/evolve/fixes.py` | The one record of the fixes made for him by himself (`brain/tracking/fixes.json`), and the only answer to "which fixes wait for a yes": looked at in git each time. Offered is only what has its branch, was not refused, is not in main, and whose files main has not changed since its test. A no is final for that problem (its key, its open item, its branch); a fix that only looks like a refused one (a file or most words in common) is held until it is written down what is different. The review, the briefing, the digest and the day's summary read it; a note never says how a fix stands. A run nobody attends can neither merge what waits nor record an answer (asked in the functions themselves, in `fixguard.py` and by `app/core/engine/guard/guard_unattended.py`); a yes merges the recorded commit. Every no among the open items is copied into it, and while a damaged copy of that list has not been looked at nothing is offered. |
| `app/core/evolve/fixguard.py` | Merges only into a clean main whose self-test passes after the merge (or that is, file for file, what `change.py finish` just tested); judges merged fixes for three days, by his own rates and by the wiki's and the screen's figures (`faults.py`), and reverts any that made things worse. |
| `app/core/evolve/fixguard.py` (the merge lock) | One test-and-merge, or the undo of one, at a time: `state/merge.lock`, made in one step that fails if it is there, holding the process, when that process began and the time. A lock whose process still runs is never taken over, whatever its age (the self-test has a time limit of its own instead); one whose process is gone was left behind and is taken over. Only its own lock is ever removed. |
| `app/features/models/usage.js` | The plan's usage limit as one state the whole app asks (`J.usage`, kept in `usage.json` across a restart): `out` until the reset time, set from a turn that failed at the limit or from Claude Code's own notice (`claude-code/stream.js`, read tolerantly), over when a turn succeeds or the time passes. While it is out nothing starts a turn by itself (the schedule defers its routines without marking them run; side runs, the message watch, the welcome and the briefing do not begin); the person's own requests still go to the mind. `near` is only recorded. They are told once per limit. |
| His folder's git history | Every change to it is a commit with a reason. Where his notes are kept there (no brain of its own, 3 above) the nightly tidy is handed the whole day in pages (memory/record/day.py; the day is done only when every page went through and its journal page reaches the day's end, written on a day of several pages in the turn with the last of them; else it is tried again) and the health check's problems (memory/record/health.py: duplicates, repeats, broken links, unsourced notes) and is undone, all but the journal, if a recall check that passed no longer does (memory/record/checks.py, asked of the notes and the profile) or health gets worse; once a week it tidies the whole brain. |
| `app/core/engine/guard/guard.py` | Before a command: what deletes, publishes, installs, sends data out, runs fetched or hidden code, or wipes waits for his spoken yes (the code an interpreter would run is read too). What would write in a brain of its own is refused, yes or not. |
| `app/core/engine/guard/guard_local.py` | Which sends in a script certainly go to this PC itself (an app's own local server), so that a web address it only reads does not make them "out". What is not certain is held. |
| `app/core/engine/guard/guard_trust.py` | What a turn has read from outside, noted by the guard on every harness; in such a turn a write to his standing memory, a change to the product and an address that carries something out wait for their word. |
| `app/features/models/claude-code/foreground.py` | Before a helper is started by the conversation itself: one not started in the background is sent back once, so the conversation is never held until it returns. Not a safety guard: a fault in it refuses nothing. |
| `app/core/engine/guard/consent.py`, `app/core/engine/guard/asks.js` | What a yes is, in one place (the guard and every app CLI's Confirm agree): a short yes, or permission said as a sentence; never a no, a condition or a question. A yes given as the answer holds for five minutes of other talk unless he takes it back, and counts for the question asked last before it only (`state/live/yes-questions.json`). The question that is waiting is one record (`state/ask-pending.json`): shown on the screen, or by the orb, until answered, and never dropped from his voice while he talks. |
| `app/features/models/claude-code/minisession.js` | The one small session the first word, the second lane and the screen pilot (with its eyes) are: its arguments (no tool, no connector, no settings, no record), its environment without the app's keys (`cleanEnv`), a folder that is nobody's, started again when it ends, off for an hour after three failures, its conversation kept short. A turn it could not make is never its answer. Its users keep only their prompt, their check of what it wrote and their time limit, so neither can be loosened alone (`tests/cases/small_sessions_share_their_limits.py`). |
| `app/core/engine/run/single.js` | Asked before any part is loaded: is an instance already running and answering? Then this start asks it for its window and ends (loading the parts is not harmless to a running one's workers and routines). |
| `app/core/engine/guard/whichyes.js` | Which question a yes answered: asked by `consent.py` last, when every rule has taken the yes. A small session with no tools reads what was said since the action was held; it can only take the yes away, and with no answer in time the rules stand alone. Runs only while something waits for a yes. |
| `app/core/mind/front.js` | The first word: a warm session of the small model with no tools, no settings and none of the app's keys, asked for one line about what was just said as the request goes to the working session (`requests.js`). What it writes is checked (`line()`: one short sentence, no fact, no number, no question, nothing "done", and only that he is looking, checking or getting ready) and said only if nothing has been said since; nothing is asked of it while a question waits for a yes, for an answer to a question of his, or for words heard unclearly (`quiet()`). Slow, failing or absent, the `ackAfter` line comes as before. `replies.js` leaves out the session's own "let me check" right after it, and in narration any "... now." announcement (`covers()`). |
| `app/core/mind/lane.js` | The second lane: while a tool of the conversation has been at work for more than two seconds, a short question is put to a warm session with no tools, no settings, no memory and none of the app's keys. It answers in a sentence or two within four seconds or hands the question back (DEFER); its answer is only ever said and recorded, and told to the mind as already given. Started when first needed, stopped after ten minutes unused. |
| `app/core/mind/secondlook.js` | A second look at a long job before it is called done: a small session with no tool is given what was asked, what each step returned and the result, and answers whether the record shows each thing asked for. A mission with something not shown is held back once (`mission.py finish`, the route `/look`); a worker's report gets one sentence added. No verdict changes nothing; it never ends or undoes anything |
| `app/core/mind/pilot.js` | The screen pilot (how the screen is worked on; setting `screenPilot`: `main` switches it off). Its routines with a name are in it too; its calls of `elements.py` go through `app/core/mind/screentool.js` to `app/features/abilities/pc/screend.py`, the tool kept running. With `app/core/mind/pilotplans.js` (a request done twice the same way is done again without the planner) and `app/core/mind/localplanner.js` (a planner Ollama holds on this PC, off unless `pilotModel` names it): an order for the window in front is planned by a warm session with no tools that writes one action per line from a closed vocabulary, carried out as it is written. A number is turned into the name it stands for, the command is judged by `guard.py` as the conversation's own would be (one place, `Task.act`), then run by `elements.py do`. What the guard holds is asked aloud; the guard and the tool look for the spoken yes themselves. Anything it cannot do is handed to the conversation with a note of verbs and names, never typed text. Its first question may be asked at the pause before the request is over (ears `early`, a second session `ahead`), and that answer is used only when the request asks exactly the same question (`"pilotEarly"`). Each request leaves one line in `logs/pilot-stages.jsonl` of where its time went (reading the window, the planner's first byte, first line and whole answer, pictures, the guard, each tool command by kind, the wait for a yes): numbers and kinds only. |
| `app/core/mind/timing.js` | The times of each of his requests, one line each in `logs/turns.jsonl` (first word, first tool, first sentence, answer, end, in ms; steps, tools; never the words). It only listens. Read by `tests/live/bench.js`, which sends harmless requests as taps to a muted assistant and prints the medians. |
| `app/core/mind/facts.js` | What the app can measure as a request is made, put in front of it so no tool is needed: free disk space. Also tells the mind, once, of what was just answered without it (a sum). Never spawns anything. |
| `app/core/engine/guard/turnsig.py`, `app/core/engine/guard/guardcheck.js` | Whose words a line of the record is: the app signs what was said with a key that never leaves it (`server.js`), and the hooks and the app CLIs check with the other half, which cannot sign. Without that half (a tool started outside the app) no line is a yes. And, at start, the safety files compared with the ones git holds: a guard changed in place is recorded and said. |
| `app/core/engine/guard/scrub.py` | What is personal (his name, city, people, folders, addresses, numbers, keys): nothing is shared, and nothing is in the product, without passing it. |
| `app/core/engine/run/heal.js`, `footprint.js` | A repair keeps its cause; a part that keeps failing rests; a part over its idle budget is restarted. |
| `app/core/engine/run/main.js`, `context.js` | Stopping and starting leave their reason. `/shutdown` (with the key of this run, used by `restart.ps1` and the tray's Quit) logs "stopping: reason", sets `shuttingDown` and tells the parts to close what they started (`J.shutdown`); if nobody ends the processes within 15 s the app ends its own tree. Every start logs "started after:" restart, update, watchdog, boot or unknown (`startCause`, from the note whoever stopped him left in `state/start-reason.json`). |
| `app/features/screen/tray.pyw` | The watchdog: the server gone for 25 s is started again in the background, at most once every 90 s, with the note "watchdog" for his log. |
| `app/features/abilities/pc/elements.py` | Pressing by name: what a window holds, from UI Automation (never a private window, never a password field, no text of any field), and a press through the app's own pattern, without the mouse. A name that fits two things presses neither; a number is good only for the list and the window it came from; a thing with no pattern is clicked by `screen.py`, and only when nothing lies on top of it. It does not type. |
| `app/core/engine/guard/screenrisk.py` | What on their screen is pressed only with their spoken yes: a button, link, menu item or row named after sending, paying, buying, deleting, installing, signing, resetting ... (five languages, whole words with their endings), alone or among the steps of a batch, and text followed by Enter in one batch. Read twice: by `guard.py`, which holds the command the way it holds a risky one (the same marker, the same record of their words; a tap is no yes), and by `elements.py` as it is about to press, which also knows what a number, a beginning of a name, Enter or Alt and a letter would really press. One yes, one command. Free: taking an item out of a shopping cart, when `--window` names a cart (guard) and the window's real title and program say so too (tool). |
| `app/features/ears/turnend.py` | How sure a small model is that he has finished speaking, from the sound of the last 8 s (setting `turnModel`). `listener.py` asks it once at each pause; it never ends a request by itself. |
| `app/features/abilities/pc/look.py` | A picture of one window for what UI Automation does not tell: points in it are taken only while the window has not moved, changed at that spot or been covered since. |
| `app/features/abilities/pc/marks.pyw` | Boxes and words over a window to show where something is (`elements.py show`): click-through, never active, not in screenshots, gone with the window. |
| `app/features/abilities/pc/appnotes.py` | A few short notes for each app (`self/settings/app-notes.json`), given to the screen pilot when it works there. |
| `app/features/abilities/pc/batch.py` | Several steps in one call (`elements.py do`, six at most: press, type, key from a short list, wait, expect, focus). Between two steps, without the model: is the mouse still his, the thing looked for afresh by its whole name, the window settled. It stops at the first failure, and ends when another window comes up or comes in front. It answers with a line for each step and the list of the window now in front. |
| `app/features/abilities/pc/steplog.py` | The clocks of each press, click, typed text and step of a batch (`logs/screen-steps.jsonl`): when the tool started, when the action was handed over, when the screen had settled, how many steps ran. Numbers and kinds only: it takes no name and no text. `mind/timing.js` counts a request's screen calls and steps from it. |
| `app/features/abilities/pc/screen.py` (`changed`, `wait-change`) | Has the screen changed since the last capture, in one line of text: a coarse grid of brightness is compared, a blinking text cursor is not a change. Never a picture. |
| `app/features/screen/preflight.js` | The list of the window in front, given with a request that plainly names something to press or fill there, so the first step can act without a look. `elements.py list` and its rules; 400 ms at most, else nothing; never for a routine's request or one posted to the app. Off with `"screenPreflight": false`. |
| `tests/live/screenbench.js` | An attended benchmark of screen work, not part of the self-test: ten harmless tasks sent as taps to a muted assistant, timed from `logs/turns.jsonl` and `logs/screen-steps.jsonl`, checked by a file's name or a window's title. Refuses without `--attended`. |
| `app/features/abilities/pc/hands.py` | Whose mouse it is, for every tool that clicks or types: a ring where a real click will land, and a stop ("stopped: ...", exit code 3, held until they speak) when the mouse is not where he left it or an input came after his own last one. No hook, no key read. |
| `app/features/presence/escstop.py` | Escape twice stops him (the app's `/orbcmd?c=stop`, keyed, and only while he is saying or doing something). A copy of keyboard input (Raw Input), of which only Escape's code is read: no key is held back, kept or logged. |
| `settings.js` | A broken settings file is kept aside and the last good copy is used: never the defaults saved over his choices. |
| `app/core/engine/settings/settingsdesk.js` | Settings is a window on the brain's screen, and a page can be driven by an AI as well as by a hand. So the window may change only the keys of one fixed list, each inside its limits; every safety setting, the brain, what he thinks with and the model of each part are shown and refused. It is sent the settings it shows and nothing else: no key, no address, no path. From the page two messages are let up (`settingsopen`, `setting`), and the answer goes to the screen alone. |

The nightly review reads evidence, not impressions (`app/core/evolve/selfreport.py`: every log line dated for certain, what the session weighs, where the waiting goes, what each part takes while idle), and what it cannot settle is carried to the next night (`app/core/evolve/openitems.py`: problems, never fixes; those are in `app/core/evolve/fixes.py`).

Learnt websites stand on `app/features/abilities/apps/sitekit.py` (a browser of his own, driven directly) the way learnt apps stand on appkit.

Learnt apps (`app/features/abilities/apps`, the onboard-app skill) stand on `app/features/abilities/apps/appkit.py`: one JSON answer, a timeout,
a lock per app, selectors in data with fallbacks, a run log that the nightly review reads to repair them. Their test
rounds (`onboard.py round-begin`, `round-brief`, `try`, `finding`, `round-done`, `round-end`) are kept in
`state/apps/rounds`; a command run by `try` carries `NOTSKYNET_APP_TEST`, with which `appkit.Confirm` neither notes a
question nor takes a yes. Testers work at once: a read-only command first runs with `NOTSKYNET_APP_NO_SCREEN`, which
stops it when it reaches for a window or another program, and only then, as every other command, waits for the screen.

## Where each instance file lives

The full table is `app/core/engine/settings/layout.json`. In short:

| config/ | brain/ | state/ |
|---|---|---|
| settings, profile, providers, voiceprint, echo scores, hot words, mishearings, shortcuts, schedule, prefetch, voice, orb position | instructions, skills, journal and fact sheets (`days`, `sheets`; without a brain of its own `journal`, `research`, and the profile and notes), conversation and feedback, reminders, deadlines, carts, self-reviews, routines, merges, cloud routines | logs, caches, voice cache, clips, pages shown, run files, flags, endpoint, activity log, self-check, heal log, backups |
