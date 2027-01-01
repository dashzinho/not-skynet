# Security

The assistant acts on your PC with your rights: he runs commands, reads and writes files, types into apps and can send
messages. This page says what stands between a mistake (his, or something he read on the web) and your things, what
does not, and how to report a problem.

## What he will not do without your spoken yes

Before any command runs, `app/core/engine/guard/guard.py` reads it. These wait for a yes that you said out loud:

- deleting files outside his own folders (the product folder, `~/not-skynet-brain/state`, temp); his memory and settings
  (`~/not-skynet-brain/self`, `~/not-skynet-brain/self/settings`) always ask;
- sending data out of the PC, publishing, pushing, installing software, changing system settings, stopping programs;
- running code that was downloaded, or that hides what it does (the code an interpreter would run is read too:
  `python -c`, a heredoc, a script file);
- every action of an app command line that reaches another person (a message, a mail, a booking): prepared first,
  shown and said, done only after your yes (`app/features/abilities/apps/appkit.py`, `Confirm`).

A yes is decided in one place (`app/core/engine/guard/consent.py`) and is read from the record of what you said
(`~/not-skynet-brain/self/raw/`), which the app writes the moment it hears you, before the model sees it. Each line of
yours is signed by the app with a key that never leaves it (`app/core/engine/run/server.js`); a session is given only the key
that checks a signature (`app/core/engine/guard/turnsig.py`), which cannot make one, so a line the model adds to the record is
not your word. Where that key is missing (a tool started outside the app), nothing in the record counts as your yes,
and a command that sets or removes the key is refused. This is hardening against an AI that was led astray, not a wall
against malware: a program running under your account can do what you can.

A no, a condition ("yes, but"), a question or a long sentence that merely opens with "ok" is not a yes.

Background helpers cannot ask you anything, so for them these actions are refused outright.

A check that cannot be made (a guard file that will not load, a guard that does not answer) is a no, in the
conversation as in a run nobody attends.

## What is stored to be run later

Anything the assistant stores and runs unseen (a goal's check, an undo note, a scheduled entry of his own plan) is limited
to his own Python tools, run without a shell, and their code is read by the same check first. His own plan
(`app/core/mind/agenda.py`) can never hold sending, spending or deleting. The one stored thing that is a shell command,
the command of a watch (`app/features/presence/watch.py`: "tell me when the build goes red"), is read by the guard when it
is added and again each time it is due, as for a helper: one that would do anything on the yes-list is refused.

## Changing himself

The assistant never changes the product: the guard refuses it (`app/core/engine/guard/changegate.py`), and the tools a person uses
for that (`app/core/evolve/change.py`, `app/core/evolve/fixguard.py`: a worktree, the whole self-test, then a merge) refuse in his
sessions. What he makes for you is in your own folder. Updates are fast-forward only and put the previous version back if the self-test fails (`app/core/engine/run/update.py`).

What keeps a command from writing into the product in place is a list of the ways a command can write, and code
handed to an interpreter is read for the same. A list is never whole. So when the app starts, the safety files in
the folder that runs are compared with the ones git holds (`app/core/engine/guard/guardcheck.js`), and a difference is recorded
and said. That finds a guard changed in place; it does not prevent it, and it does not find a change that was also
committed. Nothing here is an operating-system lock: the session runs as you.

## Hearing

He answers the voice that was enrolled. Speech from the PC's own loudspeakers, a television or another person is
rejected by voiceprint (`app/features/ears/speaker.py`, `listener.py`), and what he learns of your voice can never drift far
from what you enrolled. He never types into a password field, and never reads one.

## What this does not protect against

- **The harness itself.** The thinking is done by Claude Code or OpenCode under your account. Their own permission
  settings, and what the model provider does with what it is sent, are theirs: see `docs/PRIVACY.md`.
- **Prompt injection is reduced, not solved.** A web page or a mail can contain text written to steer a model. The
  guard looks at what a command would DO, whoever suggested it, which is why the yes-list above is about effects.
  Reading something harmful and repeating it to you is not stopped by it.
- **Someone at your keyboard, or a recording of your voice played at your microphone.** A voiceprint is a
  convenience, not a lock. Do not rely on it for anything a thief should not be able to do.
- **Passwords.** The assistant is never given them and never types them. Sign in yourself.

## What the locks do not recognise

The locks know an action by what it is called, so some things pass them and are held back only by his
instructions. They are listed here so nobody takes the lock for more than it is.

- **A button pressed in a browser or on the screen, while you are there.** When he works a web page or an app by
  clicking and typing, a Send, Post, Buy or Delete button is a click like any other to the guards. His own
  abilities that send (WhatsApp, mail through a connector) ask in their own right; a site he drives by hand does
  not. In a run nobody attends, the browser and the screen are closed to him altogether.
- **A connector tool that sends or deletes under another name.** In the conversation, connector tools are known by
  the words in their names, however written (send, reply, forward, post, share, pay, buy, book, delete, trash). One that does the same under a name
  with none of those words is not asked about. A run nobody attends is the other way round: only tools known to be
  harmless are let through.
- **A command spelled so that it says nothing.** The command guard reads the command, the text inside a wrapper's
  quotes and the code handed to an interpreter. A script that puts its command together while it runs is not read.
- **What is locked for you, against a program of its own.** Keys and kept sign-ins are locked to your Windows account. He may
  not read them, and a script of his that says so openly is refused; any program that runs as you could still open them.
- **An address that changes something and does not say so.** With an account he connected, looking is free and sending asks. What is a look is
  told by the address: one that says delete, send, add, confirm and the like is refused. One that changes something under a harmless name is not.
- **A key you copied** stays in Windows' clipboard history, if you have that switched on. He empties only the clipboard itself.
- **Which rule refused** is kept beside every refusal in `actions.log` (a `why` line), so a wrong refusal, or one
  that should have happened, can be traced.

## Reporting a problem

Please do not open a public issue for something that lets the assistant act without a yes, leak data, or run code from
outside. Report it privately at https://github.com/dashzinho/not-skynet/security/advisories/new, where only the
maintainers can read it. Say what you did, what happened and what you expected; a command line or a sentence that
reproduces it is ideal.
