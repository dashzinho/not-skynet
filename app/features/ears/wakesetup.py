"""Sets what the assistant is called and gets what its wake word needs. Run by install.ps1 at first setup, and any
time later to change the name:

    venv\\Scripts\\python.exe app\\features\\ears\\wakesetup.py --name "Nova"     call it Nova (wake word "Hey Nova")
    venv\\Scripts\\python.exe app\\features\\ears\\wakesetup.py                    only fetch what the current name needs
    venv\\Scripts\\python.exe app\\features\\ears\\wakesetup.py --check            say what is there, change nothing

A name with a ready-made wake word (ears/wakeengine.py: READY) needs only that small model. Any other name uses the
keyword engine: one package (sentencepiece) and one model (about 17 MB, from the sherpa-onnx project's own releases),
fetched here, once. A running app starts its listener again when the name changes (ears/ear.js); else the change is
heard from the next start.

A new name is fetched for and tried first, and only then taken: until it can be heard, and when it cannot, the old one
stays and wakes as before. (1 Jan 2027: the name was written first. The listener started again within three seconds, in the
middle of the download, found nothing for the new name and listened for "Hey Mycroft" until the next start of the app.)

Why (18 Dec 2026): the name was written into the program and its wake word was fetched for everyone; a person who
calls their assistant something else needs a different engine, and only they should pay for its download."""
import importlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "core", "engine", "settings"))
import notskynet_paths as P  # noqa: E402
import wakeengine  # noqa: E402
import wakename  # noqa: E402

NAME_RX = re.compile(r"[^\W\d_][\w \-]{1,23}")      # the same rule as engine/settings/notskynet_paths.py: assistant()


def valid(name):
    n = str(name or "").strip()
    return bool(NAME_RX.fullmatch(n)) and "_" not in n


def set_name(name):
    """Writes the name into config/profile.json, keeping everything else in it."""
    path = P.data("profile.json")
    # a first setup has no profile yet: it starts from the one every instance starts from, so nothing is missing later
    cur = P.read_kept(path, {}) or P.read_json(os.path.join(P.ROOT, "starter", "config", "profile.json"), {}) or {}
    cur["assistant"] = name.strip()
    P.write_kept(path, cur)


# what the settings say of waking that belongs to one name: how it is listened for, and how it is misheard
OF_A_NAME = ("wakeModel", "wakeEngine", "wakeHeard")


def settings_for(new, old, settings):
    """The settings as they are for the new name: what was for the old one is put by under it ("wakeWas") and is back when
    that name is. A "wakeModel" with the new name in its own was made for it beforehand, and stays, unless it is the longer
    old name it holds ("Mary Ann" becomes "Mary")."""
    words = lambda t: " " + " ".join(re.findall(r"[^\W\d_]+", wakename.plain(t))) + " "
    s = dict(settings)
    was = dict(s["wakeWas"]) if isinstance(s.get("wakeWas"), dict) else {}
    file, n, o = words(os.path.basename(str(s.get("wakeModel")))), words(new), words(old)
    keep = n in file and not (o in file and len(o) > len(n))
    put = {k: s.pop(k) for k in OF_A_NAME if k in s and not (k == "wakeModel" and keep)}
    if put:
        was[old.lower()] = put
    for k, v in (was.pop(new.lower(), None) or {}).items():
        s.setdefault(k, v)
    s.pop("wakeWas", None)
    return {**s, "wakeWas": was} if was else s


def fetch_keyword_model(model_dir, say=print):
    """The keyword model's five files into model/<its folder>: only those names are taken out of the archive."""
    dest = os.path.join(model_dir, wakeengine.KWS_DIR)
    os.makedirs(dest, exist_ok=True)
    part = os.path.join(model_dir, wakeengine.KWS_DIR + ".tar.bz2.part")
    say("  downloading the keyword model, 17 MB ...")
    urllib.request.urlretrieve(wakeengine.KWS_URL, part)
    try:
        with tarfile.open(part, "r:bz2") as t:
            for m in t.getmembers():
                base = os.path.basename(m.name)
                if m.isfile() and base in wakeengine.KWS_FILES and m.name == wakeengine.KWS_DIR + "/" + base:
                    with t.extractfile(m) as src, open(os.path.join(dest, base + ".part"), "wb") as out:
                        out.write(src.read())
                    os.replace(os.path.join(dest, base + ".part"), os.path.join(dest, base))
    finally:
        try:
            os.remove(part)
        except OSError:
            pass


def needs(name, model_dir, settings=None):
    """What this name's wake word still lacks here: a list of "ready model", "package", "keyword model"."""
    out = []
    if wakeengine.own_model(settings):
        return out
    ready = wakeengine.ready_for(name)
    if ready:
        try:
            import openwakeword
            d = os.path.join(os.path.dirname(openwakeword.__file__), "resources", "models")
            if not os.path.exists(os.path.join(d, ready + ".onnx")):
                out.append("ready model")
        except Exception:
            out.append("ready model")
        return out
    try:
        import sentencepiece  # noqa: F401
    except Exception:
        out.append("package")
    d = os.path.join(model_dir, wakeengine.KWS_DIR)
    if not all(os.path.exists(os.path.join(d, f)) for f in wakeengine.KWS_FILES):
        out.append("keyword model")
    return out


def fetch(name, settings):
    """Gets what this name still lacks. Raises when it could not."""
    lack = needs(name, P.MODEL, settings)
    if "ready model" in lack:
        print("  downloading the wake word model ...")
        import openwakeword.utils
        openwakeword.utils.download_models([wakeengine.ready_for(name)])
    if "package" in lack:
        print("  installing the package that splits a name into its sounds ...")
        # (19 Dec 2026: the installer's environment is made by uv and has it already, and has no pip; one made
        # by hand may have either)
        if subprocess.run(["uv", "pip", "install", "--quiet", "--python", sys.executable, "sentencepiece"], shell=False).returncode if shutil.which("uv") else 1:
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "sentencepiece"], check=True)
        importlib.invalidate_caches()
    if "keyword model" in lack:
        fetch_keyword_model(P.MODEL)
    left = needs(name, P.MODEL, settings)
    if left:
        raise RuntimeError("still missing: " + ", ".join(left))


def listens(name, settings):
    """Raises unless what listens for this name starts here."""
    kind, what, why = wakeengine.choose(name, settings, P.MODEL)
    if why:
        raise RuntimeError(why)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        wakeengine.Keyword(what, P.MODEL, d) if kind == "keyword" else wakeengine.Ready(what)


def main(argv):
    for out in (sys.stdout, sys.stderr):       # (a name may hold a letter the console's own alphabet has not)
        out.reconfigure(encoding="utf-8", errors="replace")
    check = "--check" in argv
    name = argv[argv.index("--name") + 1] if "--name" in argv and argv.index("--name") + 1 < len(argv) else None
    old, had = P.assistant(), P.settings()
    if name is not None:
        name = " ".join(unicodedata.normalize("NFC", name).split())
        if not valid(name):
            print("not a name: a word or two, a letter first, then letters, digits, spaces or dashes, 24 characters at most")
            return 1
    new = name is not None and name.lower() != old.lower()
    settings = settings_for(name, old, had) if new else had
    if name is not None and not wakeengine.phrases(name) and not wakeengine.own_model(settings):
        print(f"not a name you can be woken by: the wake word knows the letters A to Z only (accents are fine). Write \"{name}\" in those.")
        return 1
    if name is not None and not new and not check:
        set_name(name)
    name = name if name is not None else old
    engine = "trained" if wakeengine.own_model(settings) else "ready-made" if wakeengine.ready_for(name) else "keyword"
    if check:
        lack = needs(name, P.MODEL, settings)
        print(f"{name}: wake word \"Hey {name}\" ({engine}); missing: {', '.join(lack) or 'nothing'}")
        return 2 if lack else 0
    try:
        fetch(name, settings)
        if new:
            listens(name, settings)
    except Exception as e:
        why = f"({type(e).__name__}: {str(e)[:120]})"
        print(f"not renamed: \"Hey {name}\" cannot be listened for yet {why}. Still called {old}, and woken as before. Run this again to retry." if new else
              f"could not get the wake word for \"{name}\" {why}: until this works, a ready-made wake word (\"Hey Mycroft\") is listened for. Run this again to retry.")
        return 3
    if new:
        old, had = P.assistant(), P.settings()                     # (either may have changed while this was fetched)
        settings = settings_for(name, old, had)
        try:
            if settings != had:
                P.write_kept(P.SETTINGS, settings)
            set_name(name)
        except OSError as e:
            if P.settings() != had:
                P.write_kept(P.SETTINGS, had)
            print(f"not renamed: the name could not be written ({e}). Still called {old}.")
            return 3
        if had.get("wakeModel") and had["wakeModel"] != settings.get("wakeModel"):
            print(f"  the wake word model in the settings was for {old} and is put by with that name; one trained for {name} goes in \"wakeModel\".")
    print(f"{name}: say \"Hey {name}\" ({engine} wake word). Heard within a few seconds while the app runs, else from its next start.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
