"""22 Nov 2026: recorded voices carry their room (LibriVox home mics), Kokoro is clean but flat. A natural voice made
from a Kokoro voice's sample (voices.py kokoro) is clean AND human, and its fallback is that very Kokoro voice, so no
twin search; recorded voices can be cleaned (voices.py clean), the original kept; a remade file is learnt again."""
import json, os, re, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()


def run(check):
    d, v, w = rd("app", "features", "voice", "tts_daemon.py"), rd("app", "features", "voice", "engines", "voices.py"), rd("app", "features", "voice", "engines", "chatterbox_worker.py")
    m = re.search(r"def kokoro_self\(key\):.*?\n\n\n", d, re.S)
    check("the daemon knows a Kokoro-made voice's own Kokoro voice", bool(m))
    if m:
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "voices"))
        json.dump({"label": "x", "kokoro": {"voice": "bf_emma", "lang": "en-gb", "speed": 1.0}},
                  open(os.path.join(tmp, "voices", "kokoro-emma.json"), "w"))
        ns = {"json": json, "os": os, "P": type("P", (), {"CONFIG": tmp})}
        exec(m.group(0), ns)
        check("its twin is exactly that voice", (ns["kokoro_self"]("chatterbox:kokoro-emma.wav") or {}).get("voice") == "bf_emma")
        check("a recorded voice has none (it keeps the twin search)", ns["kokoro_self"]("chatterbox:karen-savage.wav") is None
              and ns["kokoro_self"]("chatterbox:") is None)
    check("the twin lookup and the 'found' check use it", "own = kokoro_self(key)" in d and "if kokoro_self(key):\n        return True" in d)
    check("voices.py can make one from Kokoro and clean recorded ones, keeping the original",
          'a[0] == "kokoro"' in v and 'a[0] == "clean"' in v and '"originals"' in v and 'm["kokoro"] =' in v)
    check("the worker learns a voice again when its file changed (cleaned or remade)", "def stamp(voice)" in w and "turbo_voices[k]" in w)
