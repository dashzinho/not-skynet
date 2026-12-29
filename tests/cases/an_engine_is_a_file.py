"""19 Dec 2026: a harness is a folder anyone can add, but an engine for hearing or speaking was either one of the
three written into the listener and the daemon, or a service. Now a file is an engine too:
app/features/engines/voice/NAME.py with speak(), app/features/engines/hearing/NAME.py with transcribe() (app/features/engines/README.md), named
in the same settings. The three built-in ones stay where they are. Windows' own voice is the worked example.
And a fault found the same day by saying a line through it for real: the daemon's synth() asked the engines module,
which the file imported only inside another function, so any engine that was not built in would have ended the line
with an error instead of a voice."""
import ast, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import engines
    d = tempfile.mkdtemp(prefix="eng-")
    for part in ("voice", "hearing"):
        os.makedirs(os.path.join(d, part))
    w = lambda part, name, src: open(os.path.join(d, part, name + ".py"), "w", encoding="utf-8").write(src)
    w("voice", "tone", "def speak(text, speed=1.0, option=''):\n    return (b'\\x01\\x00' * 100 + b'\\x07', 16000) if text != 'boom' else 1 / 0\n")
    w("voice", "seen", "SEEN = []\ndef speak(text, speed=1.0, option=''):\n    SEEN.append((text, speed, option))\n    return b'\\x00\\x00' * 10, 24000\n")
    w("voice", "refuses", "from engines import EngineError\ndef speak(text, speed=1.0, option=''):\n    raise EngineError('no such voice: ' + option)\n")
    w("voice", "wrong", "def speak(text, speed=1.0, option=''):\n    return 'not sound'\n")
    w("voice", "empty", "X = 1\n")
    w("voice", "broken", "import nothing_by_this_name\n")
    w("voice", "kokoro", "def speak(text, speed=1.0, option=''):\n    return b'', 16000\n")
    w("voice", "openai", "def speak(text, speed=1.0, option=''):\n    return b'', 16000\n")
    w("hearing", "echo", "def transcribe(samples, rate, language=None, prompt='', option=''):\n    return f' {len(samples)} {rate} {language} {prompt} {option} '\n")

    def says(v, text="hello", **kw):
        try:
            return engines.speak(engines.resolve(v, "voice", d), text, **kw)
        except engines.EngineError as e:
            return "refused: " + str(e)

    check("a file is an engine: named in the setting, found for its part only", engines.added("tone", "voice", d).endswith("tone.py") and engines.outside("tone", "voice", d) and not engines.outside("tone", "hearing", d) and not engines.outside("nothere", "voice", d), "")
    check("a built-in engine's name and a service's name are never taken by a file", not engines.added("kokoro", "voice", d) and not engines.added("openai:tts-1", "voice", d) and engines.outside("openai:tts-1", "voice", d), "")
    check("a name that is not a plain name finds no file", not any(engines.added(v, "voice", d) for v in ("../tone", "tone.py", "", "t", "a/b", "to ne")), "")
    pcm, rate = says("tone")
    check("it says the line: its samples and its rate, an odd byte dropped", len(pcm) == 200 and rate == 16000, f"{len(pcm)} {rate}")
    says("seen:Zira", "two words", speed=1.2)
    seen = engines.resolve("seen:Zira", "voice", d)["mod"].SEEN
    check("what follows the colon is handed to it as its option, with the text and the speed; its file is loaded once", seen == [("two words", 1.2, "Zira")], str(seen))
    check("its own refusal reaches the person in its own words", says("refuses:Zed") == "refused: no such voice: Zed", says("refuses:Zed"))
    check("whatever else goes wrong in it is a refusal with the reason, never an error that ends the line", says("tone", "boom").startswith("refused: the tone engine failed (ZeroDivisionError"), says("tone", "boom"))
    check("something that is not sound is refused", str(says("wrong")).startswith("refused: the wrong engine"), str(says("wrong")))
    check("a file without the function, or one that does not load, is refused with the reason", "has no speak()" in str(says("empty")) and "could not be loaded (ModuleNotFoundError" in str(says("broken")), str(says("empty")) + " | " + str(says("broken")))
    heard = engines.transcribe(engines.resolve("echo:big", "hearing", d), b"\x00" * 320, 16000, "en", "names")
    check("hearing the same way: the samples, their rate, the language, the words to expect and its option", heard == "320 16000 en names big", heard)

    # the product's own folder, and both sides agree on what is in it
    js = "const C=require('./app/core/engine/plugs/catalogue');console.log(JSON.stringify([C.outside('sapi','voice'),C.outside('sapi','hearing'),C.outside('kokoro','voice'),C.outside('nothere','voice'),C.outside('openai:tts-1@a','voice'),C.outside('../sapi','voice')]))"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    both = [engines.outside(v, p) for v, p in (("sapi", "voice"), ("sapi", "hearing"), ("kokoro", "voice"), ("nothere", "voice"), ("openai:tts-1@a", "voice"), ("../sapi", "voice"))]
    check("the app and the daemon agree on which settings are not a built-in engine", json.loads(r.stdout or "null") == both and both == [True, False, False, False, True, False], r.stdout + r.stderr[-200:])
    daemon = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    top = [n.names[0].name for n in ast.parse(daemon).body if isinstance(n, ast.Import)]
    check("the daemon has the engines module wherever it asks it (it was imported inside one function only)", "engines" in top and 'engines.outside(engine, "voice")' in daemon, str(top))
    listener = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("the listener hands hearing to a service or an added engine alike", 'engines.outside(P.settings().get("hearingEngine"), "hearing")' in listener, "")
    # Windows' own voice, for real when this PC has one
    if os.name == "nt":
        try:
            pcm, rate = engines.speak(engines.resolve("sapi", "voice"), "Ready.", speed=1.0)
            ok, why = len(pcm) > 4000 and rate == 22050 and any(pcm[i] for i in range(0, len(pcm), 97)), f"{len(pcm)} bytes at {rate}"
        except engines.EngineError as e:
            ok, why = "No voice" in str(e) or "not installed" in str(e), str(e)      # (a Windows with no voice installed says so)
        check("the worked example says a line for real: Windows' own voice, with nothing downloaded", ok, why)
    import shutil
    shutil.rmtree(d, ignore_errors=True)
