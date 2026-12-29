"""A new brain: the folder, its history, the rules an AI is given, and the first pages. What is there already is left
as it is, so it can be asked for at every start."""
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from . import settings, store, write

FIRST = {
    "me/about.md": ("Who they are: the facts that matter most", "About me", "How every AI should work with them: [[working-with-me]]. What is kept here: [[what-to-keep]]."),
    "me/working-with-me.md": ("How they like an AI to work with them", "Working with me", "What they like and refuse, as they say it."),
    "me/what-to-keep.md": ("What this brain should keep, and what it should leave alone, in their words", "What to keep", "Say it to any AI that is connected, and it is written here: [[about]]."),
}


def start():
    """-> write.Done; ok is whether there is a brain now."""
    home = store.home()
    if (home / ".git").is_dir() and (home / "me").is_dir():
        _missing(home, ("me/what-to-keep.md",))         # (a brain from before this page)
        return write.Done(True, f"The brain is in {home}.")
    if home.exists() and any(f.name not in {".git", "AGENTS.md", "index.md", "conversations", *store.FOLDERS} for f in home.iterdir()):
        return write.Done(False, f"{home} has other things in it, so nothing was made there. Say where the brain should be: BRAIN_HOME.")
    home.mkdir(parents=True, exist_ok=True)
    try:
        made = (home / ".git").is_dir() or subprocess.run(["git", "init", "-q", str(home)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except OSError:
        made = False
    if not made:
        return write.Done(False, "The brain needs git, to keep its history: install it (https://git-scm.com) and start again.")
    write.keep_out()
    _missing(home, ("AGENTS.md", *FIRST))
    if not (settings.folder() / "night.json").exists():       # (nothing to read before the next hour of reading)
        write.put(settings.folder() / "night.json", json.dumps({"done": time.time(), "after": 0, "from": "", "by": [], "tries": {}}))
    return write.Done(True, f"A new brain is in {home}. Connect an AI to it: app/core/memory/brain/README.md.")


def _missing(home, names):
    new = {}
    for name in names:
        if not (home / name).exists():
            summary, title, text = FIRST.get(name, ("", "", ""))
            new[home / name] = write.render({"type": "me", "summary": summary, "updated": date.today().isoformat(), "from": ["the start"]}, f"# {title}\n\n{text}") if title \
                else (Path(sys.modules[__package__].__file__).parent / name).read_text(encoding="utf-8")
    if new:
        with write.lock():
            write.save(new, "brain", "The first pages")
