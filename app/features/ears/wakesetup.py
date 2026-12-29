"""Sets what the assistant is called and gets what its wake word needs. Run by install.ps1 at first setup, and any
time later to change the name:

    venv\\Scripts\\python.exe app\\features\\ears\\wakesetup.py --name "Nova"     call it Nova (wake word "Hey Nova")
    venv\\Scripts\\python.exe app\\features\\ears\\wakesetup.py                    only fetch what the current name needs
    venv\\Scripts\\python.exe app\\features\\ears\\wakesetup.py --check            say what is there, change nothing

A name with a ready-made wake word (ears/wakeengine.py: READY) needs only that small model. Any other name uses the
keyword engine: one package (sentencepiece) and one model (about 17 MB, from the sherpa-onnx project's own releases),
fetched here, once. A running app starts its listener again when the name changes (ears/ear.js); else the change is
heard from the next start.

Why (18 Dec 2026): the name was written into the program and its wake word was fetched for everyone; a person who
calls their assistant something else needs a different engine, and only they should pay for its download."""
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "core", "engine", "settings"))
import notskynet_paths as P  # noqa: E402
import wakeengine  # noqa: E402

NAME_RX = re.compile(r"[^\W\d_][\w \-]{1,23}")      # the same rule as engine/settings/notskynet_paths.py: assistant()


def valid(name):
    n = str(name or "").strip()
    return bool(NAME_RX.fullmatch(n)) and "_" not in n


def set_name(name):
    """Writes the name into config/profile.json, keeping everything else in it."""
    path = P.data("profile.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # a first setup has no profile yet: it starts from the one every instance starts from, so nothing is missing later
    cur = P.read_json(path, None) or P.read_json(os.path.join(P.ROOT, "starter", "config", "profile.json"), {}) or {}
    cur["assistant"] = name.strip()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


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
                    with t.extractfile(m) as src, open(os.path.join(dest, base), "wb") as out:
                        out.write(src.read())
    finally:
        try:
            os.remove(part)
        except OSError:
            pass


def needs(name, model_dir):
    """What this name's wake word still lacks here: a list of "ready model", "package", "keyword model"."""
    out = []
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


def main(argv):
    check = "--check" in argv
    name = argv[argv.index("--name") + 1] if "--name" in argv and argv.index("--name") + 1 < len(argv) else None
    if name is not None and not valid(name):
        print("not a name: a word or two, a letter first, then letters, digits, spaces or dashes, 24 characters at most")
        return 1
    if name is not None and not check:
        set_name(name)
    name = name if name is not None else P.assistant()
    lack = needs(name, P.MODEL)
    engine = "ready-made" if wakeengine.ready_for(name) else "keyword"
    if check:
        print(f"{name}: wake word \"Hey {name}\" ({engine}); missing: {', '.join(lack) or 'nothing'}")
        return 2 if lack else 0
    try:
        if "ready model" in lack:
            print("  downloading the wake word model ...")
            import openwakeword.utils
            openwakeword.utils.download_models([wakeengine.ready_for(name)])
        if "package" in lack:
            print("  installing the package that splits a name into its sounds ...")
            # (19 Dec 2026: the installer's environment is made by uv and has it already, and has no pip; one made
            # by hand may have either)
            if subprocess.run(["uv", "pip", "install", "--quiet", "--python", sys.executable, "sentencepiece"], shell=False).returncode if __import__("shutil").which("uv") else 1:
                subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "sentencepiece"], check=True)
        if "keyword model" in lack:
            fetch_keyword_model(P.MODEL)
    except Exception as e:
        print(f"could not get the wake word for \"{name}\" ({type(e).__name__}: {str(e)[:120]}): until this works, a ready-made wake word (\"Hey Mycroft\") is listened for. Run this again to retry.")
        return 3
    left = needs(name, P.MODEL)
    if left:
        print(f"still missing for \"{name}\": {', '.join(left)}")
        return 3
    print(f"{name}: say \"Hey {name}\" ({engine} wake word). Heard within a few seconds while the app runs, else from its next start.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
