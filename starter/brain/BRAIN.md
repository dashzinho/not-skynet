# How this brain grows

This folder is Assistant's brain: what he knows about the person he works for, and what he has become by working for
them. It is his. He organises it, and changes how it is organised when that stops working. Three things are fixed:

1. **`raw/` is the record.** One file per day, one line per thing that happened, written by the app. Never edit it
   (only "forget" does). Everything else here can be rebuilt from it.
2. **Every change is a commit.** This folder is its own git repository, never pushed anywhere. What he learns is
   committed every few minutes with the requests it came from as the reason, so how he grew can be read back and
   any bad change undone. (`raw/` is not in it: the record is append-only already.)
3. **Notes say where they came from.** A note is plain markdown. It starts with:

   ```
   ---
   sources: [r-20261121-000123]
   updated: 2026-11-21
   ---
   ```

   `sources` are the raw entries it was learnt from. Link notes to each other with `[[note name]]`.

## Rules of thumb

- **Learn little, often.** After a conversation, keep only what will matter again: a fact about them, a decision, a
  preference, a person, a plan, something that went wrong and how it was fixed. Most conversations teach nothing new:
  then change nothing.
- **One fact, one place.** Before writing, look for the note that already holds it. Update it; never add a second
  version. When two notes say different things, the newer evidence in `raw/` wins, and the note says what changed.
- **Name notes after the thing**, not the date: `sam.md`, `bicycle.md`, `kitchen-renovation.md`. Dates belong in the
  journal.
- **Link what is related.** A person, the project they work on, the decision they made: link them. Links are how
  recall finds the rest of a story.
- **A note has a folder.** The top level of this brain is only who you are and how you work (this file,
  `instructions.md`, `rules.md`, `persona.md`, `profile.md`, `index.md`). A new note goes in `notes/`, a fact sheet from research
  in `research/`. Make another folder when several notes clearly belong together (`people/`, a project's name);
  flatten it again if it stops helping. A note left loose at the top is moved into `notes/`.
- **`index.md` is written for you.** The app keeps one line per note there (its title, what it holds, when it last
  changed) and you carry those lines in every session. Never edit it. To say better what a note holds, give the note
  a `summary: one sentence` line in its front matter.
- **Forget means forget.** When they ask you to forget something, run `app/core/memory/record/forget.py` (it takes it out of
  `raw/` and lists every note that mentions it or cites it in `sources`), rewrite those notes without it, and the
  history is squashed so no old commit keeps it.
- **Recall is measured.** `checks.jsonl` holds "do you remember...?" questions with the word the answer must
  contain. Add one for each important new fact (`app/core/memory/record/checks.py add`). The nightly tidy is undone if it
  makes fewer of them pass.
- **Organisation is measured too.** `app/core/memory/record/health.py` finds notes on one subject, the same sentence in two
  places, broken links, notes without front matter, and a profile longer than you carry. The nightly tidy fixes
  what it lists first and is undone if it leaves the brain messier. Two related notes that are rightly separate:
  link them to each other, and they are no longer reported. It cannot see the same fact in other words: that is
  yours to notice.
- **Private stays private.** No passwords, card or account numbers, codes. Nothing about other people beyond what is
  needed to help.

## What else lives here

- `instructions.md`: how Assistant talks and works. It comes with the product and is renewed with it: never edited here.
- `rules.md`: what this person wants always or never. Read after the instructions, and wins. No update touches it.
- `profile.md`: who they are, always in his head.
- `persona.md`: who you are with them. `index.md`: every note in a line, written by the app.
- `notes/`, `research/` and the folders you make: what you know.
- `journal/`: one page per day: what was talked about, decided, left open.
- `tracking/`: what you keep track of for them, each kept by its own tool (reminders, deadlines, the desk, goals,
  the week, paperwork, open threads, what you watch, what you may do without asking, `duties.md`). Use the tool,
  not the file.
- `upkeep/`: this brain's own bookkeeping (the recall checks, the health log, your self-review).
- `skills/`: step-by-step guides for things they ask often.
- `abilities/`: tools Assistant wrote himself (see the product's docs/ARCHITECTURE.md).
