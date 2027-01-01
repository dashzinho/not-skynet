# Setting up, using, and when something is wrong

What the [README](../README.md) leaves out. How each part works is in [DETAILS.md](DETAILS.md).

## Installing from the code

Clone it and run the installer; it does the same:

```powershell
git clone https://github.com/dashzinho/not-skynet.git not-skynet
```
```powershell
cd not-skynet
```
```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

(Or double-click `install.cmd` in the folder. The commands further down are run from this folder too.) The installer checks your PC, has [uv](https://docs.astral.sh/uv/) make his own Python environment
inside the folder, downloads his voice, voiceprint and wake-word models (about 365 MB) and his speech model (0.5 GB, 2 GB with an NVIDIA card), puts a shortcut on your
desktop and starts him. It tells you what is missing instead of guessing, and it is safe to run again: it only
adds what is not there.

| Option | What it does |
|---|---|
| `-BrainOnly` | Only the brain, without the assistant (asked when not given, the first time) |
| `-Check` | Only reports what is there and what is missing |
| `-Harness codex` | What he thinks with when none is installed: `claude-code`, `codex` or `opencode` (asked when not given) |
| `-Name Nova` | What to call your assistant (when not given he asks you himself, the first time you talk); its wake word follows the name |
| `-NoNaturalVoice` | Leaves out his natural voice (asked when not given, on a card that can run it) |
| `-Startup` | Also starts Not Skynet when you sign in to Windows (`-NoStartup` undoes it) |
| `-NoShortcut` · `-NoStart` | No desktop shortcut · do not start him at the end |

## What he sets up as you go

You fill in nothing. There are two folders: the one you cloned, which is the program, and `~/not-skynet-brain`
(`C:\Users\you\not-skynet-brain`), which is yours. It is made the first time he starts, and grows as you use him:

- **The first conversation:** he introduces himself and gets to know you one question at a time (your name, city,
  languages, what you do, what you want him for), then offers to learn your voice. With your voiceprint the
  television and other people cannot talk to him, and interrupting him works best.
- **Your brain** (`~/not-skynet-brain/wiki`): what is learnt about you and your world.
- **What he has become** (`~/not-skynet-brain/self`): his instructions, character and skills, the record of what was said, his
  journal and fact sheets, and the abilities he writes for the apps and interests that are yours.
- **Your settings** (`~/not-skynet-brain/self/settings`) and throwaway files such as logs and caches (`~/not-skynet-brain/state`).

Nothing of yours is ever written into the cloned folder, so updating it never touches your data. Keep that folder where it
is: your AIs ask the brain through the program in it.

## The brain, alone or with other AIs

With the assistant you have one from his first start, its program runs, and it learns from what you say to him: `plug` is
for your other AIs. (Not if he thinks with a cloud model of OpenCode, which cannot read for it.) Without him, in the folder
of this repository:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1 -BrainOnly
venv\Scripts\python.exe -m brain plug claude-code
```

The first makes an empty brain and starts the program that keeps, reads and writes it, now and whenever you sign in; it runs
from this folder, so keep that. The
second connects Claude Code both ways: the brain learns from what you say to it, and it can look things up there. The brain
reads with Claude Code, unless you name Codex, or a model on your PC so that nothing leaves it.

Other AIs, papers, settings and limits: [app/core/memory/brain/README.md](../app/core/memory/brain/README.md).

**He only reads the brain**, like any other AI: what you tell him gets there with the daily reading. One who already has
notes in his own part of the folder (`~/not-skynet-brain/self`), or who got no brain at his first start, keeps his notes there; to move him
over, see [his memory](DETAILS.md#the-brain).

## The screen

It takes one monitor (the second one if you have two), sits behind your app windows, and takes the keyboard only when you
click into it.

- On a single monitor it replaces the desktop behind your windows. Say **"give me the screen back"** and he becomes
  a small orb on the desktop with pop-ups beside it; `"stage": false` in the settings keeps it that way.
- Drag the desktop orb to another monitor and the screen follows it.
- Right-click the tray icon for Settings, mute and quit.
- **Settings** is one window on the brain itself: say **"open your settings"**, press the word **Settings** on the
  screen, or type "settings" on the brain's line. Its pages stand on the left. A light is pressed there and saved at
  the press. Under **What it may do** you choose whether he just does it or asks first: your calendar, sorting mail and
  drafts, playing things. What always asks stands below it, and nothing switches that off. What only your own hand changes (what the brain reads,
  what he thinks with, every safety setting) has no light and says where it is changed.

Without the assistant the screen is a page in your browser:

```powershell
python app/features/screen/os/server.py --open
```

It needs Python and a brain. The terminals also need Node.js and, once, `npm ci` in the `app` folder. It answers only on
your PC, and only the page that was opened with its key.

## What he uses of your PC

He adapts by himself. With an NVIDIA card his hearing runs on it; when a game needs the card he steps off it and
lowers his own priority. Unused for fifteen minutes he goes nearly off, keeping only the wake word and your
reminders. With a card of 6 GB or more you can give him a much more natural voice (about 11 GB of disk; the setup
wants 8 GB free to start):

```powershell
venv\Scripts\python.exe app\features\voice\engines\setup_chatterbox.py install
```

Then ask him to use his natural voice, or set `"voiceEngine": "chatterbox"` in the settings and restart him. In
English that voice also makes sounds of its own, a chuckle, a sigh, a groan, where they fit what he says.

He hears English, French, Portuguese, Spanish, German and Italian, and answers in the language you spoke.

## Your name for him, your models

Nothing here is tied to one name or one model. Each part can be swapped on its own:

| Part | Out of the box | What else it can be |
|---|---|---|
| **His name and wake word** | The name you gave him ("Friday" until then), after "Hey" | Any name in the letters A to Z, accents included: tell him, whenever you like. The old name wakes him until the new one can be heard |
| **Thinking** | Claude Code with your own login | Codex, OpenCode with any model it knows, a model on this PC, or any Anthropic-compatible provider |
| **The small helpers** (a quick answer while he works, the screen pilot, ...) | They follow what he thinks with | A model of your choice for each |
| **Hearing** | Whisper on your PC | Another Whisper size, any server that speaks the OpenAI protocol, OpenAI or ElevenLabs |
| **Speaking** | Kokoro on your PC | The natural voice (Chatterbox), such a server or service, Windows' own voice, or a Python file of yours |
| **The brain's reader** | What he thought with at his first start | Claude Code, Codex, or a model on this PC (`~/not-skynet-brain/learning/settings.json`) |

His are named in `~/not-skynet-brain/self/settings/settings.json`, by your own hand, and a service's key goes in `self/settings/keys.json`
beside it. Settings shows where your words go and whether a key was found, and changes none of it. Without one of
Claude Code, Codex or OpenCode installed there is nothing to answer you. How each is set: [Each part, and what else it can be](DETAILS.md#each-part-and-what-else-it-can-be).

## When something is wrong

| What you see | What to do |
|---|---|
| Not sure the install is complete | `powershell -ExecutionPolicy Bypass -File install.ps1 -Check` |
| Something does not work and you do not know what | `venv\Scripts\python.exe app\core\engine\run\doctor.py`: every part, what is wrong and what to do about it. He reads it out if you ask "is everything all right with you?" |
| He does not react to "Hey Friday" | Press Ctrl+Alt+J and talk: if that works, only the name was missed. Else check that Windows' default microphone is the one you speak into. `venv\Scripts\python.exe tests\mic_check.py` shows what each microphone hears. Wake sensitivity is in the settings |
| He hears you but never answers | He is probably not signed in: right-click the tray icon, open Settings, and press **Sign in** under **Thinking** (or run `claude auth login` in a terminal) |
| The brain or the orb is red | He is muted: tray icon, untick *Mute voice* |
| It has no colour | His voice, the microphone or his AI is down; the screen says which. It comes back by itself, or restart him |
| The screen is in your way | "Give me the screen back", or `"stage": false` in `~/not-skynet-brain/self/settings/settings.json` (quit him from the tray first: he writes that file himself while he runs) |
| Anything else | The log is `~/not-skynet-brain/state/logs/assistant.log`. Ask him "what's running?", or restart with `app\core\engine\run\restart.ps1` |

To check a copy of the code itself: `venv\Scripts\python.exe tests\selftest.py` runs every behaviour in a
throwaway home, in about five minutes, without touching your assistant.

## Uninstalling

Find "Not Skynet" under Windows' installed apps and choose Uninstall, or double-click
`uninstall.cmd` in his folder (with only the brain installed, that is the way). It stops him and removes the program, his shortcuts and his natural voice. It asks
one thing: whether to also delete his own part of `~/not-skynet-brain` (`self` and `state`), which is kept unless you say yes. Your brain
(everything else there) always stays, as plain files: no AI can ask it until Not Skynet is installed again. Delete it
yourself if you want it gone.

## What is where

```
not-skynet/                 the product (this repository: generic, nothing personal)
  install.ps1           installs everything he needs into this folder
  start.vbs             starts him
  app/
    core/               what thinks and does: engine (the one clock, the guards, settings), mind (requests and workers), memory (the pages' program too: search, the reading of conversations), evolve (how it improves itself)
    features/           ears, voice, screen (the app), sources (what the brain may read), and abilities: control the PC, look things up, learn an app, weather, Spotify, VS Code, Swiss trains, WhatsApp
    gateway/            where another AI you plugged in looks things up, or may hand something over
  starter/              what a new assistant starts with
  tests/                the self-test

~/not-skynet-brain/     yours, all of it:
  wiki/                 what is known about you, as pages (BRAIN_HOME names another folder for them)
  learning/             how the brain learns: its settings and what it notes about its work
  self/                 what the assistant has become, with your settings in self/settings/ (NOTSKYNET_HOME moves self/ and state/)
  state/                throwaway: logs, caches, backups
```
