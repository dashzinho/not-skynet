<h1 align="center">Not Skynet</h1>

<p align="center"><b>A framework for an AI brain that teaches itself, improves itself, and plugs into anything.</b><br>
For Windows, on the Claude or ChatGPT plan you already pay for. No API keys. Definitely not Skynet.</p>

<p align="center">
  <a href="https://github.com/dashzinho/not-skynet/actions/workflows/test.yml"><img src="https://github.com/dashzinho/not-skynet/actions/workflows/test.yml/badge.svg" alt="self-test"></a>
  <a href="https://github.com/dashzinho/not-skynet/actions/workflows/install.yml"><img src="https://github.com/dashzinho/not-skynet/actions/workflows/install.yml/badge.svg" alt="fresh install"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/hearing%20and%20voice-on%20your%20PC-2ea44f" alt="Hearing and voice run on your PC">
  <img src="https://img.shields.io/badge/API%20keys-none-brightgreen" alt="No API keys">
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
</p>

<p align="center"><img src="docs/brain.webp" alt="The brain at rest in blue, turning green while it listens and purple while it thinks, then answering in gold as the words form out of particles: when does the roof go on? The second week of March, before the rain" width="900"></p>

<p align="center"><i>A brain built with it. Every point is something it learned. It listens in green, thinks in purple and answers in gold.</i></p>

Not Skynet gives all your AIs one brain. It learns from what you say to them, keeps what it knows in order, and works on
its own program at night. You decide what it learns from, what it thinks with and how you reach it: each of those is a
plug. A voice assistant, a living screen and a set of abilities come with it, and you can swap them or leave them out.

The goal is simple: to be the framework everyone uses to give their AI a brain of its own.

**[How it fits together](#how-it-fits-together)** · **[It learns](#it-learns-by-itself)** · **[It evolves](#it-evolves-by-itself)** · **[Plug things in](#plug-things-in)** · **[What comes with it](#what-comes-with-it)** · **[Install](#install)** · **[Privacy](#privacy)**

## How it fits together

<p align="center"><img src="docs/architecture.svg" alt="The brain in the middle: a core with four parts (mind, memory, engine, evolve) inside a wiki of linked pages. What it learns from flows in on the left, the ways to talk to it are above, your other AIs read it on the right, and below are what it thinks with and what it can do" width="900"></p>

**A brain is a core and a wiki.** The wiki is what it knows. The core is what makes it work, in four parts:

| | |
|---|---|
| **Mind** | Understands what you ask, answers, and hands long work to workers so you can go on talking |
| **Memory** | Reads, checks, writes and connects the pages. No other program writes there |
| **Engine** | Keeps the time, runs what is due and guards every action |
| **Evolve** | Finds what is wrong with the brain itself, and puts it right |

**Everything around it is a plug.** Swap one and the rest goes on. The program is one folder and everything about you is
another, so an update never touches what is yours.

### What happens inside

<p align="center"><img src="docs/flows.svg" alt="Three paths of five steps. When you ask: you ask, quick things are done at once, the mind looks in the wiki and hands long jobs to workers, the guard judges each action, you get it. When it learns, every evening: new words, private things held back, a reader picks out facts, a check compares them with what was said, the wiki gets them. When it evolves, every night: a look, one list, a fix in a copy, the self-test, then kept or yours to decide" width="900"></p>

The whole story, for who wants to build on it: [the architecture](docs/ARCHITECTURE.md).

## It learns by itself

<p align="center"><img src="docs/screen-page.webp" alt="A page of the brain opened: the boat shed, six dated facts about it, and lines of light to the thirteen pages it is linked to" width="900"></p>

- **It reads once a day** what you said to the AIs you plugged in, and what else you let it read. Each fact is checked
  against the words you really said before it is written.
- **It connects what it learns.** One page per person, project, paper or topic, linked by name. Plain Markdown, yours to
  open and correct. No model is trained: you can read everything it knows.
- **It tidies itself.** What is double or outdated goes. Git keeps the history on your PC.
- **Only the brain writes in the brain.** Every other AI can look things up and none can change a page.

## It evolves by itself

Every night it looks at its own program, its readings and its screen, and puts what went wrong on one list.

- **It repairs itself.** A fix is made in a copy and starts with a test that shows the fault. It is kept only if that test
  and more than 7,700 other checks pass.
- **It grows with how you use it.** What you keep asking for becomes an instant command or an ability of its own. It can
  learn to work a new app or website the same way.
- **You stay in charge.** What changes the shared program, or how the screen looks, waits for your OK. A fix that makes
  things worse later is taken back.

## Plug things in

| What | How | Already there |
|---|---|---|
| **Another AI** | One command: `python -m brain plug NAME` | Claude Code, Codex, anything that speaks MCP |
| **Something to learn from** | One file in `app/features/sources` | Documents, calendar, mail, browser. Each is off until you switch it on |
| **What it thinks with** | One setting | Claude Code, Codex, OpenCode, a model on your own PC |
| **A voice, or ears** | One file, or any server you name | Whisper, Kokoro, Chatterbox |
| **Another way to talk to it** | A program of yours, over [the socket](docs/socket.md) | Voice and typing |
| **Something it can do** | An ability: ask for it, or write it | Your PC, the web, weather, trains, Spotify, VS Code, WhatsApp |

How each works: [socket](docs/socket.md), [engines](app/features/engines/README.md), [models](app/features/models/README.md),
[the brain's own guide](app/core/memory/brain/README.md) and [the architecture](docs/ARCHITECTURE.md).

## What comes with it

### A voice assistant

Call him what you like. Talk normally, and talk over him if he goes on too long.

| You say | What happens |
|---|---|
| *"Look at my screen. What's this error?"* | He takes a picture of it and tells you |
| *"Press Save."* · *"Fill in Name with Sam."* | He does it in the window in front of you |
| *"Look into the three insurance offers."* | He works on it in the background while you go on talking |
| *"Tell me when the download finishes."* | He keeps an eye on it and tells you once |
| *"Start dictating."* … *"Make it shorter."* | Your words, typed in any app and rewritten in place |
| *"Dock Spotify."* · *"Open Claude in the budget project."* | Your app or a terminal, beside the brain |

[Everything you can say](docs/COMMANDS.md) has the rest.

- **He asks before what counts, and nothing else.** Paying, selling, installing, sending as you, deleting for good or weakening your protection waits for your yes, once.
- **He gets out of the way.** When a game needs the graphics card he steps off it.

**Can't talk right now?** Say *"let me type"* and carry on the same conversation in writing.

<p align="center"><img src="docs/screen-writing.webp" alt="The conversation in writing: what was said so far, a line to type in, and a light called Quiet that makes him answer only in writing" width="900"></p>

### A living screen

The brain is the screen. It lives on one monitor behind your windows, and moves aside for whatever he shows you.

<p align="center"><img src="docs/screen-topic.webp" alt="An evening briefing: four topics on the left and the one about money opened, with three figures, a thirty-day chart and a table" width="900"></p>

<table>
  <tr>
    <td width="50%"><img src="docs/screen-chart.webp" alt="A budget he was asked to show in 3D: bars by month and a ring by part, as solid bodies with depth"></td>
    <td width="50%"><img src="docs/settings.webp" alt="Settings as a window on the brain: your brain, your assistant, apps, safety and this PC, as lights and lines of text"></td>
  </tr>
  <tr>
    <td align="center"><i>Say "show me the shed budget in 3D"</i></td>
    <td align="center"><i>Say "open your settings"</i></td>
  </tr>
</table>

<p align="center"><sub>Real screens, made-up life: every name and number in these pictures is invented.</sub></p>

## Install

This installs all of it. If you only want the brain for the AIs you already use, see
[the brain alone](docs/HELP.md#the-brain-alone-or-with-other-ais).

You need Windows 10 or 11, a microphone, 8 GB of memory and 3 GB of disk. An NVIDIA card makes his hearing faster and
better (6 GB of disk then), but you can do without. He thinks with **one** of these:

| | What it takes |
|---|---|
| **Claude** (recommended) | Claude Pro or Max. A free Claude account does not work |
| **Codex** | A ChatGPT plan |
| **OpenCode** | Nothing: it has free models, less able than the other two. It can also use a model on your own PC |

**Download [NotSkynetSetup.exe](https://github.com/dashzinho/not-skynet/releases/latest/download/NotSkynetSetup.exe) and double-click it.**
Windows warns you because the file is not signed yet: choose *More info*, then *Run anyway*.

Or paste this into PowerShell:

```powershell
irm https://raw.githubusercontent.com/dashzinho/not-skynet/stable/get.ps1 | iex
```

Or, if you have Node.js and git:

```powershell
npx github:dashzinho/not-skynet#stable
```

It asks its questions first, then runs alone for 10 to 20 minutes. After that, say **"Hey Friday"** or press
**Ctrl+Alt+J**. He introduces himself and asks what you want to call him.

[Only the brain, other options, something is wrong, uninstalling](docs/HELP.md). To remove him, double-click
`uninstall.cmd` in his folder; your brain stays.

## Privacy

| Stays on your PC | Leaves your PC |
|---|---|
| Your voice and your voiceprint: hearing and speaking run here, unless you pick an online service for them | What you ask, as text, with what he needs to know to answer: to the AI you chose |
| The brain's pages and their history | Once a day, what was said to your AIs and the pages closest to it: to the brain's reader (Claude or Codex) |
| Your settings | A picture of your screen or a window, when you ask him to look at it or work in it |

With a model on your own PC as the reader, the brain's reading stays at home too. [The whole list](docs/PRIVACY.md).

## Questions

**Is it free?** Not Skynet is. It thinks with a plan you bring, or with OpenCode's free models.

**Mac or Linux?** Not yet.

**Which languages?** He hears English, French, Portuguese, Spanish, German and Italian, and answers in yours. He is tested
most in English.

**How finished is it?** It is early. It is built and used every day, and it has rough edges.
[Tell us](https://github.com/dashzinho/not-skynet/issues) when you find one.

## More

[Help and setup](docs/HELP.md) · [Everything you can say](docs/COMMANDS.md) · [How it all works](docs/DETAILS.md) ·
[Architecture](docs/ARCHITECTURE.md) ·
[What changed](docs/CHANGELOG.md) · [Security](SECURITY.md) · [Working on it](CONTRIBUTING.md)

[MIT licence](LICENSE.md). What it is built on keeps its own licences, and a few of its models are for non-commercial use
only: [the list](docs/THIRD-PARTY.md).
