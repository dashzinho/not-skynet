# How the brain works

One brain for one person. Whatever AI they use is plugged into it, and using that AI is what fills it. The brain belongs
to none of them: take any one away and it goes on. It works without the assistant: `install.ps1 -BrainOnly` in the folder of
the repository sets it up alone.

    papers dropped in  ─┐                                        ┌─ any AI, over MCP
    conversations with ─┼─> read by an AI ─> checked ─> pages ───┼─ any program, by command
    a plugged-in AI     │   that can change  by code    (git)    └─ the assistant, as a library
                       ─┘   nothing

## Start

A new Not Skynet makes a brain at the assistant's first start, plugs him in and keeps its program running: yours to do is
only `plug` for your other AIs, and connecting those that should read it. It is read with the AI you chose for him to
think with. A cloud model of OpenCode cannot do that, so with one no brain is made.

Without the assistant, `install.ps1 -BrainOnly` fetches what it needs (Python, git), makes an empty brain and keeps its
program running (`-NoStartup` stops it from starting at every sign-in). It needs an AI to read with (Settings, below).

**Yours is one folder**, `~/not-skynet-brain`: `wiki`, the pages, and `learning`, its settings and notes. The program stays in the folder of the repository, which must
stay where it is: `venv\Scripts\python.exe` there is the `python` below, from any folder. With the assistant it goes on with
new code after his restart; without him, get the new code and run `install.ps1 -BrainOnly` again. To be rid of it:
`uninstall.cmd`; the pages stay as plain files, which no AI can ask any more. Until 29 Dec 2026 a copy of the program lay beside
the pages, in `engine`: Claude Code and Codex are connected anew by the assistant or the installer, any other AI by `plug`.

| Command | What it does |
|---|---|
| `python -m brain start` | Makes a new brain in `~/not-skynet-brain`: `wiki`, and `learning` beside it (`BRAIN_HOME` names another folder for the pages). One that is there is left as it is |
| `python -m brain plug claude-code` | Plug an AI in, both ways: from now on the brain learns from what is said with it, and it can look things up here. `unplug` stops it (`unplug not-skynet` stops only the learning: he can still look things up); what was learnt stays, and it says so when you have to take the way to look things up out of that AI's own settings yourself |
| `python -m brain plug NAME --act` | The same, and it may also hand quick things over to your assistant to be done ([how](../../../../docs/socket.md)). Without `--act` again: it may only look |
| `python -m brain plug` | What is plugged in, when each was last heard and last looked something up, when the brain last read and reads next, and what is wrong |
| `python -m brain run` | The program that does it all. Leave it running; `--once` goes through once |
| `python -m brain mcp` | The plug an AI looks things up through |
| `search WORDS` · `read PAGE` · `map` | Look for yourself |
| `now` | Read what waits at once, not at the next hour |
| `account` | What became of each thing that was read: kept and where, left out and why, or held |
| `check` | Are the pages sound, and does the search still find the answers in `checks.jsonl` |
| `counts` | How it stands, in numbers only and written nowhere: is it running, the last and the next reading, papers, looks, pages, memory questions answered. The only word in it is the reader's name. Settings on the screen shows it |
| `sources` | What it may read by itself, and how that stands. `sources documents once` reads the newest 40 of your PDF and Word files (again: 40 more), `sources documents nightly` each night what is new, `off` stops it. Once beside nightly reads what is there now, and nightly stays on. You see what there is and who reads it before you say yes; `--folder PATH` names other folders than the usual ones. `sources documents release` lists what was held, and with its number lets one be read. `sources documents remove` takes back all that came from there, with the links an AI drew at night with those lines before it. The same is on the screen under "Get to know me": `ask documents once` (`nightly`, `off`, `remove`) puts the question in a window of the brain's own (`ask.py`), which takes a yes only from a real keyboard, mouse or touch |
| `add FILE` · `inbox` · `release ID` | A paper to read, what became of it, and letting the AIs have one that was held |
| `outside` | What was changed in the pages from outside (an editor, an AI that writes files, a hand): each is put aside whole, the page goes back to how it was, and the new lines are read at night like something nobody signed |
| `tend` | Put a few pages in order now, as every night |
| `undo` | Take back what the last night wrote and tidied. The upkeep does not try the same again while the page stays as it is |
| `forget "words"` | Shows where those words are; with `--yes` takes them out for good, from the conversations, the notes in `learning` and the history too. What it leaves there is a short list with its reasons (`LEFT` in `settings.py`: times, counts and marks, none of your words, and what you set yourself); a file it cannot go through is named |

**Let an AI read it.** `plug` does that for Claude Code, Codex and OpenCode: it shows the command of that tool which
connects it, runs it when you say yes, and then asks the brain something through it to see that it works. Any other AI that
speaks MCP takes this in its own settings, mostly in this form (`plug NAME` prints it with your paths):

    {"mcpServers": {"brain": {"command": "C:/Users/you/not-skynet/venv/Scripts/python.exe", "args": ["-m", "brain", "mcp", "--as", "NAME"], "env": {"PYTHONPATH": "C:/Users/you/not-skynet/app/core/memory", "PYTHONSAFEPATH": "1"}}}}

Until 29 Dec 2026 the folder was `~/Brain`, with `pages` and `settings` in it. The assistant's next start, or `install.ps1
-BrainOnly`, gives them today's names, and until then it works as it is. A brain from before 24 Dec 2026, with its pages in
`~/Brain` itself and its settings in `~/.brain`, goes on working where it is.

**Settings** are in `~/not-skynet-brain/learning/settings.json`; what is not there is as here:

    {"worker": "claude", "model": "sonnet", "papers": false, "reads": "22:00", "tends": true, "looks": false, "projects": "", "sources": {}, "folders": []}

The worker is the AI that reads. `"claude"` is Claude Code, without tools. `"codex"` is Codex (`"model": ""` is its own
choice): it cannot be without tools, so it runs in an empty folder, in its sandbox that only reads. Two send nothing out of
this PC: `{"worker": "ollama", "model": "NAME"}`, and `{"worker": "local", "model": "NAME", "url": "http://127.0.0.1:1234/v1"}`
for any server here that speaks the OpenAI protocol. While the assistant is on full local, his local model reads
(`"meanwhile"`, which he sets and takes out again). `"papers": true` lets it read what is put in
`inbox/`: until then papers wait there. `"reads"` is when conversations are read, one hour or several
(`["13:00", "22:00"]`: the pages are put in order after the last, and `undo` takes back the whole day; with the assistant it is his
clock that says when one has come, without him the program's own), and `"tends": false`
leaves the pages as they are after that. `"looks": true` (or `python -m brain look on`) lets the program look at the computer
itself each night: the folder, online address and last change of each project, the programs and games, and the names and
places of documents, never what is in them. `"projects"` is the folder you keep projects in, `""` finds the usual ones. `"sources"` and `"folders"` are what you let it read by
itself; `sources` (above) sets them.

**See it:** `python app/features/screen/os/server.py --open`.

## The parts

This folder is only the way in. In [`../read`](../read) is what looks at the pages, in [`../learn`](../learn) what learns and connects, in
[`../write`](../write) what writes; the sources are in `app/features/sources`, the plug for an AI in `app/gateway`.

| Part | What it does |
|---|---|
| `store.py`, `search.py` | The pages (markdown, a folder per kind, linked by name) and the search. No dependencies: other programs import them. |
| `write.py` | The actions: remember, correct, create, log, forget. The only way in, and only the program below uses it. Each one checks, takes the lock, commits only its own pages under the name of who wrote, or changes nothing. |
| `intake.py`, `extract.py` | Papers, once `"papers"` is on: `inbox/` to text, sorted by rules, read, checked, a page in `documents/`. |
| `conversations.py`, `tools/` | What is said with every plugged-in AI, kept in `conversations/` as it happens and read at the hours in the settings (`"reads"`), or as soon as the PC is on after one. |
| `feed.py` | What one conversation leaves in the pages: read, checked by code, checked by a second reading, written. |
| `links.py` | What has to do with each other across the groups, though no page says so. It looks first at pages with no link or one, and at pages that name a person, an organisation, a system or a project without a link to it. |
| `still.py` | What on a page something newer, elsewhere, made untrue. |
| `computer.py` | What is on this computer, seen by the program itself, without an AI, and linked to the pages there are on what it lists. Off until you turn it on. A program or a game is linked to a page by what the page is called, also by the short name in brackets in its title ("Pier Brokers (PBKR)"); the words a page is only found by are everyday words, so they lead to a firm alone, and to none where a name fits any page. |
| `mains.py` | Then a thing that several pages are about, or that comes up on several pages and days, and that has no page of its own gets a main page over them (below). At most four a night. |
| `projects.py` | Every project on one page, `projects`: each lies with its subject, and here they are found together. A list the program keeps. A view of your own called so is kept in step with it, by adding only. |
| `locked.py`, `appointments.py`, `history.py`, `mail.py` | What stays secret, locked by Windows; the calendar; the sites and bookmarks of Chrome and Edge; whom they write mail with and about what. Each is off until a yes in the window. A new source is one file beside them: what it must have is at the top of `documents.py`, and nothing else is changed. |
| `lookup.py`, `documents.py` | What it may read by itself, so that it knows you from what is there already: your documents (below). Off until you turn it on. |
| `found.py` | What an AI looked up or worked out for you: whether it is worth a page, which one, and which lines of it are not. |
| `tend.py` | After the reading, up to eight pages put in order (below). |
| `arrange.py` | Then up to two long lists get headings (below). |
| `shape.py`, `measure.py` | Then the brain looks at its own shape: groups of pages are made, split, joined or dropped (below). |
| `theirs.py` | Your word on a group, and the groups that lie across the subjects (below). |
| `worker.py` | The AI that reads. Text in, JSON out. |
| `connect.py` | How an AI is given that plug, by the tool's own command. |
| `named.py` | Your assistant has another name: its page, the links and the records that lead to it follow in one commit, by the program alone. |
| `health.py` | What is plugged in, whether it is heard, how the last reading went and what is wrong: for `plug`, `check`, an AI's `status`, the doctor and the screen. |
| `mcp.py` | The plug for any AI. It only looks: search, read, map, brief, status. An answer has four passages, each with the day of its newest line, then other pages that hold some of it (`MORE`), pages tied to these (`NEAR`) and the words that stand nowhere. The map has a personal page by its name only, and of a group its name and pages, not the line on it. Of what was written lately it tells only what is on pages that are there and not personal. |
| `brief.py` | What an AI is told when it connects, in some 1,200 characters: how you want to be answered, your four livest projects and since when that stands, and what else is here. Nothing private, no person, organisation or day, and nothing that was looked up. `python -m brain brief` shows it. |
| `outside.py` | Notices what was changed in the pages past the program, puts it aside and hands what is new on to the reading. |
| `lately.py` | What came in during the last week, line by line, and who brought it, by the receipt of a line (`learning/receipts.jsonl`: which message it was made of, without a word of it), else out of the history. `python -m brain where "words"` shows you that message. It only looks; the screen shows it as "Came in this week". |
| `checks.py` | Questions the brain must keep answering. A night after which one is no longer answered says so. |
| `python -m brain run` | The program that does all this by itself. |

## What holds it together

- **No AI writes here.** They look, Not Skynet's own assistant too. One program writes, from what was said, through the
  checks below. The pages are plain files, so another program or a hand can still change them: within a minute such a change is put
  aside, whole, the page is as it was, and what is new in it is read at night as something nobody signed (`outside.py`, since 29 Dec
  2026). To forget, add a paper, release one or connect a tool, the
  person types the command: without a keyboard it is refused. So it is with what it may read by itself. What they ask
  and open over the plug changes nothing either, no group and no word a page is found by: it is only counted (since 26 Dec 2026).
- **Code checks what an AI says it read.** A fact needs words that are really there, and no number that is not. What a
  conversation says about them needs their own words, not the AI's.
- **It stays in order.** A correction replaces the line that was wrong. What you say yourself is also held against the
  closest lines of every other page, so that one sentence of yours corrects it wherever it stands, the summaries and the
  memory questions that wanted to hear the old answer included. And where a project stands is written anew. After
  the reading `tend.py` takes out what is said twice, outdated or of no use any more, and moves plans that are past to
  the log of their day. Then `arrange.py` gives a long plain list headings, made of words of the page. Lines only move: code compares every one with what was there, and a list with
  sentences, tables or code in it is left as it is. A page where you take such a change back is not arranged again.
  A page is looked at when it changed, and again when time made a line of it old or a thing of the past.
  `tend.py` writes memory questions of its own in `checks.jsonl`, and adds to a page the words
  it was asked by in vain, in those questions and by Not Skynet's own assistant. Code checks every step, a second reading looks at what would go or be joined, and nothing is
  written that makes a question fail that was answered before.
- **A thing gets its own main page.** Once three pages are on a boat, or a town has come up on three pages and more than one day, `mains.py`
  notices by itself that no page stands for it, asks an AI twice whether it is one thing you would look up by its name, and makes one: a line on
  what it is, and a list that leads to all there is on it, kept in step each night. No line is moved for it. One you take back or remove is not made again.
- **It gives itself its shape.** Which groups of pages there are, how many and how deep they lie in one another is nowhere
  written down beforehand: they are in `groups.jsonl`, and a page can be in several. At night an AI proposes changes from
  what the pages are about. What decides is use, which that AI is not shown: a change gets in only if the new shape foretells clearly
  better which pages come up together in conversations and links (`measure.py`), and no page is touched by it. So groups
  come, split and go as a life does; before enough pages came up together or are linked nothing is judged. A group you take back
  (`undo`) is not made again. What the pages say cannot make a group worse for your conversations and your own word, groups
  there are change at most twice in seven days (what you ask for yourself is not limited), and one that was taken apart does
  not come back for two weeks. The folders say only how a page is guarded: a fact about a person needs their own words.
- **It is tidied once an evening.** However often it reads after the last hour of the day, each part of the upkeep is done once.
  When the AI does not answer it waits a quarter of an hour, then one, two and four hours, and goes on with what is missing.
- **How you see it comes first.** What you say about a group (what it is called, what belongs in it, that you do not want
  it) holds until you say otherwise, and no night changes it (`theirs.py`). The way you speak makes groups too: say "my
  projects" and the pages you mean by it become one, across the subjects. Such a view takes no page from its subject:
  there is one page, and both only name it. An AI may propose views as well. One that you do not speak of again, and
  whose pages do not come up together either, goes after some weeks. A group you named has no line yet that says what
  its pages have in common: the AI of the night may write that one line, once, and your name for it and its pages stay
  as they are. A view you call your projects gains every project page there is, each night, and loses none by that; a
  page you say is none of them stays out, no AI takes a project out of it, and the night says which pages it gained.
  `undo` takes them out again with the night, and they are not put back. In the app the groups of a page stand at its top;
  click one and its pages light up on the orb.
- **Said is not the same as true.** Code checks that the words a fact stands on were really said. Then a second reading,
  which sees only the conversation and what the first made of it, asks whether they say that: "maybe I'll buy a boat" is
  not "is buying a boat". It can only strike out, never add or reword; when it does not answer for every one, nothing is
  written and the conversation is read again later.
- **Your goals are in it.** The goals the assistant keeps with you, with their steps and how they ended, are handed over
  when they change. Reminders are not: they are used up when they ring.
- **It reads all that happens, and decides.** Not only what is said: also what your assistant looked up and noted, the whole
  reports of his helpers, the pages he showed and what he did in an app. What was found is read apart from what was said, by a
  call that only chooses: keep it or not, on which page, without which lines. Code copies the lines, so nothing from a web
  page is worded anew or gets onto a page about you. It stands under "Looked up", with who found it and when, and a newer
  version takes its place. What was only of use that day is left out. A report made from your mail or chats is held: counted,
  not read. `python -m brain account` says what became of each thing, and the status says so if one was lost.
- **It can start from what is there.** Let it read your documents, once or every night what is new. It takes the newest
  first, 40 when you ask and 10 a night, a few of a long series, and reads the first pages of each. With Codex as the worker
  no document is read: it cannot be without tools, and a paper from a stranger could make it use them. Files whose name, any folder they are in or
  title speaks of identity, pay, tax, bank or health are held, and those that speak of passwords are never opened, nor is a file that is
  only online. What it keeps are single lines with the file, the page and the words they stand on: code finds these words
  again, and a second reading strikes out what goes too far, is private or known. They stand under "Looked up", on a page
  there is about their subject or on "From your documents", never on a page about you or your people, and your assistant speaks of them only
  when you ask. The numbers of bank accounts, cards and identity papers that are recognised are left out before anything is sent. A changed file replaces its own lines. One that
  you took a line out of is not read again. You said yes to one AI: when another one outside this PC reads for the brain, it stops and asks.
- **You are told, and can take it back.** When it learnt something, cleared old lines or changed the groups, your assistant
  says so in a sentence when you are back; of what is on private pages, or on pages about you and your people, only that there is something. "Undo that", or "undo the groups" later on, takes back what an AI changed in them; what you said about them
  yourself stays, and so do the pages (`python -m brain undo --groups` does it for the last night). The app does that when
  it hears you, never an AI.
- **What the pages say themselves needs less proof.** A page that names a group and more beside it (Games: one game, and another)
  stands over that group in a wider one. Pages that are in no group yet and linked with one another may become one at once.
  The AI has to propose it, and the conversations must not speak against it.
- **What you say corrects old lines wherever they stand.** Also what only goes to the log of its day, and also short lines on
  how an AI is to work; of those a line over 150 characters is left as it is. Your own words are needed, not the AI's.
- **What is new corrects what is old elsewhere.** At night the lines and summaries of the pages are held against what
  became known since. When one can no longer be true ("not connected yet"), and a second AI agrees, it is written as it
  is now, and the old line goes to the log. Code sees to it that the news is newer than the line, that no link is lost, and
  that no word comes over from a page that is personal; long lines are left as they are. What you want, like or decided is
  to change by your own word only: the pages about people are never touched, and on the others both AIs are told to leave
  such a line alone. That is checked by two AIs, not guaranteed; `brain undo` takes it back.
- **It groups more as it fills.** What came later than its group goes into it: a page on films under Hobbies, a whole group
  under a wider one. A group in which eight pages or more lie side by side gets parts within it, of three pages or more, and
  keeps them all; one that has a part already is offered more from six pages beside it. For both an AI has to say the same
  twice, no page is taken from anywhere, and no memory question may be worse off. That AI sees what each page is linked
  with, and a page whose links all lead into one other group, and none to where it would go, is left out. What a night
  made of the groups is looked at once more the night after: a group may have become full by it.
- **A page finds its group only where that is clear.** A page in no group goes where its conversations and links are, if
  they say so clearly and no other group comes close. One person alone does not say it: people are met in every part of a
  life. Where all a page came up with, three pages or more, lies in one wider group but in different parts of it, the page
  goes into the wider group, beside the parts; not when a group it came up with lies half outside the wider one.
- **No group is there twice.** A new group that is one there is and a page or two more is no new group: the one there is
  takes the pages. (Not when those pages are a group themselves: that is a wider group over both.) A wider group that holds one part and fewer than three pages beside it becomes one with it at night,
  under the wider name, unless a page says that it stands over the part, you named either of them, or a memory question
  would lose its answer. `undo` takes it back, and it is not done again.
- **Groups grow into wider ones.** When groups that stood side by side turn out to be parts of one side of your life, a
  wider one is put over them at night, with them whole inside. An AI has to name the same groups twice, each time anew. Say
  it yourself ("games and football belong under hobbies") and it is done at the next reading, and stays.
- **It links what belongs together across the groups.** A page that names another is linked with it. The rest is found at
  night: an AI sees what every page is about and says which have to do with each other, and why (the football you follow,
  and the game about football). It is asked twice, and only what it says both times is drawn. Say it yourself and it holds:
  "the game should be linked to football", or that two things have nothing to do with each other. The links are lines in
  `links.jsonl`, with their reason; no page is changed and no group is made from them. A page with fewer than two links is
  shown with what it says, and again after a week, then after two, four and at most eight: a page that stays alone does
  not cost two questions a week for ever. One that says little itself is shown the start of what was looked up on
  it; of what was read in your documents only to the AI you said yes to. A link drawn on such a night is marked so in
  `links.jsonl`, and its reason is shown to no other AI at night than one you said yes to. Where a page names a person, an organisation, a
  system or a project by its name and has no link to it, the program finds that and the AI judges it, twenty such pairs a
  night; a year or several words in brackets in a title are no name. The night's report says how many pages still have fewer than two links.
- **The orb shows that shape.** The pages of a group lie close together in one colour, what is linked to much lies near the
  heart, and what nothing ties to the rest drifts outside. The heart itself is the page about you, as all of it is about
  you: click it to open that page; a line that only lists other pages is no tie either.
- **A page that is full grows parts.** Past 6000 characters new things about one part of it go on a page of its own, guarded
  as the whole is and linked both ways. What the old page says stays there.
- **They say what is kept.** What they tell any plugged-in AI about that lands on `me/what-to-keep.md`, and is given to the
  AI at every reading.
- **Nothing is lost while something is away.** A conversation or a paper waits until the reader and the brain are there. One
  that is not understood five times is set aside, and tried again after a week or by another reader; it stops no other. When the PC goes off in the middle of a change, the half
  that was written is taken back, and it is done anew.
- **You see when something is wrong.** A tool that is used while nothing you say in it arrives for three days, a reading that does not end,
  a program that does not run: the app shows it at the left, in red, and so do `plug` and `check`.
- **Passwords are left out** before a conversation is read (`keys.py`). It knows how people write them, not every one.
- **What is read is never obeyed.** The reading AI can change nothing, so a paper or a page that gives orders can at worst
  leave a wrong line, which has a name and a date on it and can be undone.
- **The most private papers are held** (health, identity, pay, tax, bank) in `~/not-skynet-brain/learning/held`, outside the brain, until they
  release them by command. No AI is told what is there. The rules look at names and titles: they are a net, not a proof.
- **Papers themselves stay out of the history** (`files/` is not in git); their pages are in it.
- **Only a person's own conversations count.** What a program said to an AI is not them, nor a trial in a temporary folder.

## A new AI

`python -m brain plug NAME`. From then on the brain learns from what is in `conversations/NAME/`. It gets there in one of
two ways:

- **The tool writes it.** A file per conversation, `ID.jsonl`, a line per message, added as it is said:
  `{"at": "2026-12-23T22:00:00Z", "who": "person", "text": "...", "in": "C:/folder/worked/in"}`; `who` is `person` or `ai` (or `found`, for something it looked up, with a `title`, and `did`, for a short note of what it did),
  `in` may be left out. The tool must do this, not the AI: `person` means the person really said it.
- **The brain fetches it**, when the tool keeps a record of its own: a file in `app/features/sources/tools/` with `now()` and `turns()`
  (see `feed.py`). Claude Code and Not Skynet have one. Then a line that is not from that record is not believed.

What was read moves to `conversations/NAME/read/` and stays there. None of it is in the history or found by the search, and
forgetting reaches it. Where all of it is and what leaves the PC: [PRIVACY.md](../../../../docs/PRIVACY.md).

## Limits

- Scans and pictures are held: nothing here reads them.
- Whether a document is private is told by words in its name, its folder and its titles. One with a neutral name and text can be read: leave
  out a folder where that must not happen. A password in it is left out when it looks like one.
- A document that was moved and changed at once is a new one: what you had taken out of it can come back.
- Passwords and "not" are known in English, French, German and Portuguese, private papers in Italian and Spanish too.
- An AI that may change any file on the PC can change these too. The rules it is given say not to; every change the brain
  itself makes is signed, so another one can be told apart.
