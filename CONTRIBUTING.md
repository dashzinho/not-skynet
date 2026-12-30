# Working on Not Skynet

## The four things every change is judged by

1. It works for a stranger on a fresh Windows PC, not only on the author's.
2. Nothing personal is in the product: a person's data, names and settings live in `~/not-skynet-brain`,
   with their pages (a test enforces it).
3. It is independent of the harness (Claude Code, Codex or OpenCode) and of one machine's setup, and each of the three
   parts (brain, voice, app) still runs without the others.
4. It comes from evidence (a log line, a failing case), and leaves a test behind.

`docs/ARCHITECTURE.md` is the map; `app/core/memory/brain/README.md` says how the brain works, `docs/DETAILS.md` the assistant and the screen.

## Running the checks

```powershell
venv\Scripts\python.exe tests\selftest.py
```

About five minutes, no microphone, no speakers, no model session; it runs in a throwaway home and never touches a
real assistant. Exit code 0 means all passed. The same run happens on GitHub for every push and pull request (`.github/workflows/test.yml`).

`tests\lint.py` (part of the self-test) checks that every name a Python file reads is defined in it.

## A change

Only a person changes the framework. The assistant keeps a list of what it needs, bugs and ideas, each with its evidence:
`venv\Scripts\python.exe app\core\evolve\openitems.py framework`. Pick from it, leave out what is personal, and build the general version:
`app\core\evolve\change.py start <name>`, edit the folder it prints, `change.py finish <name>`.

- **Start from the failure.** Add a case to `tests/cases/` (a file with `def run(check):`) that fails for the reason
  the user met, then make it pass. Name the file after what the person experienced.
- **Comments say why**, with the date and what went wrong, in made-up words: never what somebody really said, everybody can read it. The code says what.
- **No new dependency without a reason** written in the change that adds it to `pyproject.toml` (then `uv lock`), and never one that sends data out.
- **Tools are plain command lines** that print what the assistant should say. Never name a Python file like a module of the
  standard library (`typing.py` once broke every tool; a test now refuses it).
- **Anything that acts for the person** goes through `appkit.Confirm` or the guard: see `SECURITY.md`.
- Write the version and one line in `docs/CHANGELOG.md` when the change is something a user would notice.

## Releases

`VERSION` holds the number; `docs/CHANGELOG.md` its notes. A release is a commit on `main` whose checks pass, tagged
`vX.Y.Z`. The assistant updates himself by voice ("update yourself"): fast-forward only, self-test, and back to the
previous version if it fails.

## Licence of contributions

The project is under the MIT License (`LICENSE.md`). By sending a change you agree that it is distributed under it.
