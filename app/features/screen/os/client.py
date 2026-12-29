"""Finding the screen's program (server.py) and starting it: for whoever shows it. Where it runs is in the instance,
state/screen.json: {"port", "key", "pid"}."""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = 8950


def built():
    """When the screen's program was last changed."""
    files = [f for f in HERE.rglob("*") if f.is_file() and "__pycache__" not in f.parts] + [HERE.parents[2] / "core" / "memory" / "read" / f for f in ("store.py", "search.py")] + [HERE.parents[1] / "writing" / "page.js", *(HERE.parents[1] / "sources").glob("**/*.py")]
    return max(f.stat().st_mtime_ns for f in files if f.exists())


def state(folder):
    try:
        found = json.loads((Path(folder) / "screen.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) and isinstance(found.get("key"), str) else {}


def keep(folder, at):
    file = Path(folder) / "screen.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.with_suffix(".tmp").write_text(json.dumps(at), encoding="utf-8")
    os.replace(file.with_suffix(".tmp"), file)


def page(at, assistant=False):
    return f"http://127.0.0.1:{at['port']}/?k={at['key']}" + ("&assistant" if assistant else "")


def _call(folder, what):
    at = state(folder)
    try:
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{at['port']}/{what}", headers={"X-Key": at["key"]}), timeout=2) as r:
            found = json.load(r)
        return found if isinstance(found, dict) and "built" in found else None
    except Exception:                               # (not there, or something else on that port)
        return None


def who(folder):
    """{"built", "terminals": how many are open} of the one that runs for this instance, or None."""
    return _call(folder, "who")


def running(home, folder, mine, log=lambda text: None):
    """The address of its page, once it answers; None when it does not come up. One that is older than `mine` (built(), as
    it was when the caller started) is replaced, unless terminals are open in it: they would end with it.
    It is started outside this process tree, so that the terminals outlive a restart of the assistant."""
    there = who(folder)
    if there and there["built"] != mine and not there["terminals"]:
        log("screen: an older one runs; replaced")
        _call(folder, "end")
        late = time.monotonic() + 8
        while who(folder) and time.monotonic() < late:
            time.sleep(0.2)
        there = who(folder)
    if not there:
        line = f'"{os.path.join(sys.base_prefix, "pythonw.exe")}" "{HERE / "server.py"}" --while-open --home "{home}"'
        if os.environ.get("BRAIN_HOME"):
            line += f' --brain "{os.environ["BRAIN_HOME"]}"'
        ask = "Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$env:SCREEN_LINE; CurrentDirectory=$env:SCREEN_FOLDER} | Out-Null"
        try:
            subprocess.run(["powershell.exe", "-NoProfile", "-Command", ask], env={**os.environ, "SCREEN_LINE": line, "SCREEN_FOLDER": str(HERE)},
                           creationflags=0x08000000, timeout=20)
        except (OSError, subprocess.SubprocessError) as exc:
            log(f"screen: not started ({exc})")
        late = time.monotonic() + 40          # (it goes on as soon as it answers; a slow computer took more than 12 s)
        while not who(folder):
            if time.monotonic() > late:
                log("screen: it does not answer")
                return None
            time.sleep(0.2)
    return page(state(folder), assistant=True)
