---
name: vscode
description: Driving Visual Studio Code through its own CLI (vscode.py) instead of screenshots and clicks. Use whenever they ask to do something in Visual Studio Code.
---

`V` is `PY {ABILITY:vscode}/vscode.py`. `V commands` lists everything it does; every command prints one line of JSON.

- **What is open**: `V now` (`--tabs`). **Their projects**: `V recent [words]`, the last used first. **Open**: `V open-path
  <path>[:line]` or `V open-path <name of a project they had open>`, `V goto-file <name>`, `V goto-line N`, `V goto-symbol
  <name>` (`--project`), `V view explorer|search|source-control|run|extensions`, `V diff-files A B`, `V reopen` (the tab closed
  last), `V preview` (Markdown), `V add-folder <path>`. `V sidebar sidebar|panel show|hide`, `V terminal show|hide`.
- **Where is X in the project**: `V search <words>` (`--in "*.py"`, `--regex`, `--case`): files, lines and text at once, no
  window needed. `V search-in-files`, `V find` and `V find-next` only show it to them on the screen.
- **What errors are there**: `V problems` (VS Code has to be open; it knows the files it has looked at).
- **The file showing**: `V save` (`--all`), `V close`, `V format`, `V comment [line]`, `V undo` (`--redo`, `--times N`), `V replace
  A B --apply`. **A new file**: `V new-file src/utils.py`.
- Files that hold keys (.env, *.pem, credentials and the like) are never read out: `git-diff` and `git-show` name them under `not_shown`. A key inside
  any other file shows as `(not shown)`.
- A yes counts only for the file, window or branch that was asked about; if that changed, ask again. In an unfinished merge or rebase
  nothing is put aside or thrown away: they finish it first.
- `git-stash` and `git-discard` do the plain case only. They refuse with the reason where text could be lost: say it, and do not go
  around it with git itself. `left_alone`: a project inside this one. `stopped`: it stopped half-way; tell them what is done, what is
  in the bin, and that `bring_back` writes back only the files that were touched, as long as those are not changed since. A value that `set` takes
  can still be one VS Code ignores (a size of 0): look at the result with them.
- **Run**: `V run-file [name]`, `V task [name]` (without a name: which there are), `V terminal-run <command>`: each in a new
  terminal; where its prompt is not seen (WSL, SSH), nothing is typed. After the yes, run what `next` says. `task` and `debug
  start|run|restart` ask once per task (or launch.json), with the command it runs. After that yes the same, unchanged one runs with
  no question (`asked: false`: it ran, say so) in a project of theirs: the folder showing, opened by them or on their spoken
  order, inside their projects folder, trusted in VS Code. Changed since, without a launch.json, or anywhere else: they ask. **What came out**
  ("did the tests pass?"): `V terminal-read`, once more if it is still `busy`.
- **Settings**: `V settings [--key word]`; `V set editor.fontSize 16`, `V set workbench.colorTheme "Dark Modern"`, `V set
  files.autoSave afterDelay`, `V set editor.wordWrap on`, `V set <setting> --reset`.
- **Extensions**: `V ext-list`, `V ext-find <words>` (gives the id that `ext-install` takes), `ext-update`.
- **Git** (the folder of the window used last; "which project?" means that is not certain: ask, then `--repo <path>`). Look:
  `V git-status`, `git-diff` (new files stand under `new_files`; what is staged only with `--staged`), `git-log [--file F]`,
  `git-show [hash]`, `git-blame <file> [line]`, `git-branches`, `git-fetch`, `commit-draft`. Do: `git-stage <files>`, `git-unstage
  <files>`, `git-commit "<message>"`, `git-push`, `git-pull`, `git-new-branch <name>`, `git-switch <branch>` (also one only on the
  remote), `git-stash [pop|list]`, `git-undo-commit` (not once pushed), `git-discard <files>` (throws their changes away).
- **Anything else**: `V palette "<the command's name>"`. It runs only what stands on top under that name; not there, `seen` has
  the nearest ones. A command that then opens a list has chosen nothing yet (`choices`): `--pick "<row>"` takes one. One that
  wants a text of its own (Rename Symbol) cannot be finished here: they type it.
- **No question, done at once**: `set` ("undo that" puts it back), `replace --apply` (`undo` puts it back), `git-commit`
  (`git-undo-commit` takes it back) and `git-pull`. Say in one sentence what was done; `undo` in the answer says how it is put back.
  They ask only where the repository runs programs of its own on it (hooks), a staged file may hold keys, or the setting names a
  program, trusts or sends something, or lets work be lost for good.
- **What cannot be put back, runs something or reaches others is two steps, never one** (always: terminal-run, run-file, git-push; task and
  debug start, run and restart until they said yes to that one in a project of theirs; git-discard, ext-install, ext-uninstall, ext-update, most palette
  commands; the others only where the way back is not certain): it answers with
  `ask`: say that question to them and end your turn. After their yes, the same command with `--confirm <id>`; the tool checks
  their recorded answer itself. No `ask` in the answer: it is done, do not ask.
- `checked: false`, `changed: null` or a `note`: it was pressed but not seen to work. Say that, not "done".
- Keys go to VS Code's window, which comes to the front: after save, close, undo, format and problems their own window gets the
  focus back; what they asked to see stays in front if their window would cover it.
- `ok: false`: read `error` and `hint`; "nothing typed" and "nothing run" mean just that. A control or shortcut that VS Code
  changed is a change to the product (the onboard-app skill, "Repairing"); never do it by clicking or typing on the screen
  instead.
