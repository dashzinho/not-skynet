# Privacy

Short version: Not Skynet has no account, no server of its own and no telemetry. What it knows about you is in folders on
your PC. What leaves the PC is what you ask the model to think about, what the brain's reader is given once a day, and
what a tool you use fetches.

## What stays on your PC

Everything of yours is outside the product folder and never in the repository. It is one folder, `~/not-skynet-brain`. The assistant's part of it:

| Where | What |
|---|---|
| `self/` | The record of what was said, and what of it you cut off (`raw/`), his journal (`days/`) and fact sheets (`sheets/`), your goals, his plan, the abilities he wrote for you. Without a brain of its own (below) also your profile and his notes |
| `self/settings/` | Your settings, schedule and shortcuts |
| `state/` | Logs, the pages he showed, saved audio clips of requests (for tuning his hearing), the activity record |

The brain's own part is two folders. No AI writes there, he included: a program of its own does.

| Where | What |
|---|---|
| `~/not-skynet-brain/wiki` | The pages about you and your world, the questions that test its memory, and the history of both (git, on your PC only) |
| `~/not-skynet-brain/wiki/conversations/` | A copy of what was said, by you and by the AI, with each AI that is plugged in, from then on. He is plugged in by himself at his first start; the others by you. It stays after it was read. From him it also holds what he looked up and noted and the reports of his helpers, not those made from your mail, chats or calendar. Passwords that are recognised are left out; a tool that writes its own file there writes it as it likes, and they are left out before it is read |
| `~/not-skynet-brain/wiki/files/`, `inbox/` | Papers you gave it, if you turned that on |
| `~/not-skynet-brain/learning` | Its settings; `intake.log`, what its program did; `receipts.jsonl`, for each line made of a conversation which message it is from, by marks, days and names of pages and AIs, never the words; `nights.jsonl`, how many conversations each reading read and how many pages it wrote, only counts; `plugs.json`, when each AI last looked in the brain and how often a day it found nothing, only times and numbers for the last 30 days it did; `missed.txt`, what the assistant looked up there and got no answer to, or hardly one, until the next upkeep (of other AIs no question is kept); `taken-back.txt`, lines its upkeep took out and you put back; `tend.json`, which pages were looked at, and where you took a change back; `used.jsonl`, the names of the pages that came up in one conversation, for the shape of the brain; `lookup.json`, which of your documents were read, by a mark made of their place, without a name or a word of them; how far each conversation was read; `held/`, private papers no AI was shown |

- **Your voice** is turned into text on your machine (faster-whisper). The wake word and the voiceprint run on your
  machine too. Audio is not sent anywhere.
- **His voice** is made on your machine.
- **The activity record** (`state/logs/activity.jsonl`) holds the name of the program in front and its window title, so
  that he has context. Titles of private windows are not stored. His summaries show programs and, for a browser,
  the name of a well-known site or of one that ends many different pages ("Gmail", never a page's own title). That
  name can be said aloud or put on your desk ("you open Gmail about nine times a day: shall I watch it?"). He also
  looks in the titles for the name of a subscription you keep, to tell whether it was opened this month.
- **A docked app you send to the back** leaves a still picture of itself on his screen. It lies in `state/depth` only while the
  app is at the back. None is taken of a private window or a password manager, nor of a browser that cannot be told to be open.
- **Screenshots** are taken when you ask him to look, or when a skill of his needs to; they stay in `state/`.

What his routines and his work with you leave behind, all in `~/not-skynet-brain`:

| File | What |
|---|---|
| `self/tracking/admin.json` | Your paperwork: what is due, when, how much, how it is paid (never a card or account number) |
| `self/tracking/desk.json` | Decisions waiting for you, with what he would do; answered ones for a month |
| `self/tracking/trust.json` | Your answers to "shall I ...?", counted by kind, and what you told him to simply do |
| `self/tracking/catch-up.jsonl` | Only from versions before 0.58: what he told you when you came back. Nothing reads or writes it any more; it is yours to delete |
| `self/tracking/week.json` | The week's plan |
| `state/logs/unattended.jsonl` | The last words of each scheduled run (up to 400 characters: this can be a summary of a mail) |
| `state/marks/inbox-needs.json` | Mail that needs your answer: who wrote, what they ask, and the reply he drafted, until it is dealt with |
| `state/logs/meter.jsonl` | Per request: who asked, time to his first word, tokens and cost. No words of the request |
| `state/logs/focus-log.jsonl`, `state/logs/time-saved.jsonl` | Your focus blocks, and the errands he logged as done for you |
| `state/marks/colleague.json` | What he brought up himself and when, your answers in a few words, the kinds of remark you declined, and the titles and times of appointments he saw on your calendar in the last four days (so that he can ask how one went) |
| `state/live/side.json` | Which routine is running beside the conversation right now, and which wait |
| `state/marks/msgwatch.json` | The message watch: per chat, a fingerprint of the last message he was shown and when. Never the words of a message. The chats you told him to leave out |
| `self/tracking/away.json` | Times away you told him of, and clashes you said are sorted |
| `self/tracking/takeovers.json` | What he took over from you, how often you looked at it before and a week later, and offers you declined |

How you seem (a short night, a long day, what you said about yourself) is worked out from the activity record and
the record of what you said, each time it is needed, and stored nowhere. `"stateReading": false` in your settings
turns it off.

To see it all: open that folder. One copy is outside them: Claude Code writes a transcript of every session it
runs, his included, to `~/.claude/projects` (Codex and OpenCode keep theirs in folders of their own). They hold what you
said, what he answered and what he read. He does not delete them. The brain's reader leaves none.

**To forget everything:** quit him from the tray, wait a few minutes until the brain's program has ended too (or, in his
folder, `venv\Scripts\python.exe -m brain stop`), and delete `~/not-skynet-brain` and those transcripts. Uninstalling keeps the brain in it
whatever you answer, and `self` and `state` unless you say yes to deleting them.

**To forget one thing** takes two steps, as he cannot change the brain:

1. "Forget what I told you about X": he takes it out of the record and of the questions that test his memory, rewrites
   every other text file of his `brain/` that mentions it, and keeps no older version of them (he does not look inside a
   picture or a PDF there). He tells you about the transcripts, and deletes them only if you say so. `state/` is not
   searched: a line in the logs, an audio clip or the copy of a file he edited (`state/backups`) can still hold it. That
   folder can be deleted at any time.
2. He shows you a line to type in a terminal of your own: `python -m brain forget "the words"`. It says where the brain
   holds those words, and with `--yes` at the end takes them out: the lines of its pages and memory questions, the
   messages in `conversations/`, what holds them in the files of `~/not-skynet-brain/learning`, and then every older version of all pages. There it
   leaves alone `settings.json` (what you set yourself), `feed.json`, `lookup.json`, `night.json` and `plugs.json` (times, counts and
   marks, none of your words) and `held/`; a file it cannot go through is named, so that you know. It goes
   by those exact words, so what is said there in others stays. Words in a page's title or summary have to be corrected by
   hand first: until then it takes out nothing, and says so. A paper is only named; `--paper` and the name of its page
   takes it out whole. Papers in `held/` are not searched.

## What leaves your PC

1. **The model.** Your requests, as text, with the context needed to answer them (parts of his memory of you, tool
   results, sometimes a screenshot you asked him to look at), go to the provider behind the harness you chose:
   Anthropic for Claude Code, or whichever provider you configured in OpenCode. Their terms and retention apply,
   under your own account. If you typed in a terminal on his screen in the last ten minutes, its last lines go with a
   request, without what stands at a password prompt or looks like a key; so do the names of the pages and terminals
   that are open there.
2. **The brain's reader.** Once a day (at 22:00 unless you change it, or when the PC is next on) what was said with him
   and with every AI you plugged in goes to the AI that reads for the brain, with the list of its pages and the text of
   the closest ones. Then comes the upkeep: up to eight pages a night with lines like theirs from other pages, the
   memory questions, and the list of all pages with what was asked in vain; and up to two long lists that may get headings; and the titles and summaries of all pages with the groups they are in, with a few lines on each name that comes up on several pages and has none.
   Papers go there too, if you turned them on. The reader is Claude Code (Anthropic) or Codex
   (OpenAI), under your own account, or a model on this PC, and then none of this leaves it. A new install takes the AI you
   chose to think with; while full local is on, it is the local model. So what you said to one AI can reach the provider
   of another. `python -m brain unplug NAME` stops it for one AI (his name there is `not-skynet`), `"tends": false` in
   `~/not-skynet-brain/learning/settings.json` stops the upkeep. An AI you connect to the brain sends what it looks up there to its own
   provider. When it connects it is told, unasked, how you want to be answered (the page working-with-me, unless you marked it personal), your four livest projects and the names of a few groups: nothing private, and nothing of a person or an organisation (`python -m brain brief` shows it). When it asks for the list of all pages, a personal page is in it by its name only. That holds too for what the brain sees when you let it look at this computer (`"looks"`, off at first): where
   your projects are, the names of programs and games, and the names and folders of documents. That look never opens a document,
   and leaves out names that speak of passwords or keys.

   **What you let the brain read.** Off until you choose it: "get to know me" on the brain's
   screen, where you pick the folders and once or every night, or `python -m brain sources documents once` (or `nightly`). The
   yes is given in a small window of the brain's own, which takes only a real keyboard, mouse or touch: no AI can press it. The first pages
   of PDF and Word files in the folders you chose, up to 40 at once and 10 a night, go to the AI that reads for your brain,
   with the names and summaries of a few pages and what those say; with a model on this PC it stays here (an Ollama model that
   runs in its cloud does not). With Codex as that AI no document is read, as it cannot be
   without tools. If you change to another AI outside this PC, nothing is read until you say yes again. Papers whose
   name, folder or title looks private (identity, pay, tax, bank, health) are not sent, and passwords and the numbers of
   bank accounts, cards and identity papers that are recognised are left out. This can miss one.
   `python -m brain sources documents remove` takes back what was read there and all older versions of the pages, not what you or an AI
   said about it in a talk.
   Your **calendar**, your **browser history** and your **mail** are off too, each with a yes of its own in that window. Where Claude reads for the brain, your main Google calendar is fetched
   through the connection your Claude has to it: Claude then gets the appointments whole, and what is left out is taken out after that. Or it is fetched from a secret address
   you type in yourself (`python -m brain sources calendar connect`), kept locked to your Windows account and deleted when you turn it off. Read are titles, times, places and names of who is invited, never the
   notes; what is marked private or looks like health, bank, tax, pay or identity is left out. Of the browser (Chrome and Edge) only the names of sites and how often, by week, and your bookmarks'
   titles: no address, no page title, nothing you searched for. `python -m brain sources history show` prints what would be sent. Your mail (Gmail) comes through the same kind of connection: of the
   conversations you wrote in yourself, for the last two years, Claude gets the list as Gmail gives it, with addresses and the first words of each. Only the subject, the day and the names of who you wrote with go on to be read;
   never what a mail says, and none that looks like health, bank, tax, pay, a lawyer or identity. Nothing is sent, changed or marked as read. `python -m brain sources mail show` prints it. It can miss one.
3. **Tools you use.** A web search, the news, the weather, a price, your mail or calendar: the request goes to that
   service, as it would from your browser. For the catch-up, and every ten minutes while you talk with him, he reads by himself what came into
   your inbox in the last three days and your calendar, through the connection your Claude has (Claude gets them as Google gives them), unless you
   switched that account off. What is new goes to him with your next request: sender, subject and first words; of what looks private only that it is there. `"homecoming": false` stops both. The weather of the city in your profile is also fetched by itself through
   the day (`docs/THIRD-PARTY.md`).
4. **Downloads at install and update.** Packages from PyPI and npm, models from their publishers
   (`docs/THIRD-PARTY.md`), the product itself from GitHub.
5. **Messages you approve.** A note to your own phone or a message to someone goes through the app you connected,
   after your yes or under a rule you set yourself.

There is no usage reporting, no crash reporting and no identifier sent to the author. If that ever changes it will
be opt-in, off by default, and written here first.

## Other people

The assistant hears whoever is in the room, but only acts on the enrolled voice; speech he rejects is transcribed into his
log for tuning and saved as a short clip in `state/`. In Open conversation (off until you choose it) what is said near him
is looked at for some minutes after each exchange: another voice is dropped before its words are made out, and what your
own voice says to someone else is dropped after; neither is written down or kept. What your own voice said stays in memory for two minutes at most, and is passed on only if you then ask whether he
heard you. While he leads you step by step and no other voice is about, all that your voice says goes to him, unless it is plainly to somebody else. If you share a room, tell the people in it. Messages and mail
from other people that he reads for you are kept as far as your own tasks need: a task or a reminder, the sender and
what they ask while it waits for your answer (`state/marks/inbox-needs.json`), and a line in the record of what a routine
found. The message watch shows the model the last unread message of a chat (who, and its words) so that it can
judge whether it needs you; a reply he drafts waits on your desk (`self/tracking/desk.json`) with the person and the words
until you answer it. Muted chats are never read, and `"messageWatch": false` stops it.

**What other people write is kept away from what he remembers.** The routines that read your mail, chats and
calendar run on their own, and in that run he cannot send, pay or delete anything and cannot write his memory (your
profile, his instructions, his skills, his notes, the schedule and the settings). In conversation, when a turn has
read a mail, a chat or a calendar entry, a change to your profile, his character, his instructions, a skill or the
schedule is held until you have spoken. This limits what a message written to trick him can do; it does not make
him unable to be fooled about what a mail says, so anything that goes out is still read to you first. Nothing of it leaves the PC except to the model, as above.
