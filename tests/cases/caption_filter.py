"""21 Nov 2026: "Sous-titrage ST' 501" was heard four times after the wake word and sent to Claude as a request (a full
turn and a spoken reply each time, and once "learnt" by the brain). Whisper was trained on subtitled video, so silence
comes out as subtitle credits, in any language. The listener now drops an utterance that is nothing but such a credit,
and keeps real requests that mention subtitles."""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CASES = [
    ("Sous-titrage ST' 501", True), ("Sous-titres réalisés par la communauté d'Amara.org", True),
    ("Sous-titrage Société Radio-Canada", True), ("Merci d'avoir regardé.", True), ("Thanks for watching!", True),
    ("Untertitelung des ZDF, 2020", True), ("Untertitel im Auftrag des ZDF", True), ("Legendas pela comunidade Amara.org", True),
    ("Can you turn on subtitles for this video?", False), ("Sous-titrage du film en anglais stp, et mets le en pause", False),
    ("Subtitles in English please", False), ("Legendas em português, por favor", False), ("Play the next episode", False),
    ("Sous-titres en français, je parle pas anglais", False), ("Do the daily briefing.", False),
]

CODE = r"""
import json, sys
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
import listener as L
cases = json.loads(sys.argv[3])
print(json.dumps([[t, L.is_caption(t), L.clean(t)] for t, _ in cases]))
"""


def run(check):
    import json
    r = subprocess.run([sys.executable, "-c", CODE, os.path.join(ROOT, "app", "features", "ears"), os.path.join(ROOT, "app", "core", "engine", "settings"), json.dumps(CASES)],
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    try:
        got = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the caption filter ran", False, (r.stderr or r.stdout)[-300:]); return
    want = dict(CASES)
    wrong = [t for t, cap, _ in got if cap != want[t]]
    check("subtitle credits are recognised, real requests about subtitles are not", not wrong, "; ".join(wrong))
    check("a credit alone is dropped before it reaches Claude", all(c == "" for t, cap, c in got if want[t]), "")
    check("a real request passes through unchanged", all(c == t for t, cap, c in got if not want[t]), "")
