"""22 Nov 2026: a new person never got a voiceprint unless they ran enroll_voice.py by hand (passive learning only
refines an existing print), so nothing kept the TV or a guest out and cutting Assistant off by voice was weaker. Now
Assistant learns it by voice: `app/features/ears/voice.py enroll` has the running listener keep what the person reads aloud while
Assistant is quiet (no wake word meanwhile), and the print is made only from enough voice whose pieces agree (one voice).
The first-awakening skill offers it; "learn my voice" does it any time."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-voice-")
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}
    code = ("import sys, json, numpy as np; sys.path.insert(0, 'app/core/engine/settings'); sys.path.insert(0, 'app/features/ears'); import notskynet_paths; import speaker; "
            "quiet = np.zeros(16000 * 30, np.int16); "
            "rng = np.random.default_rng(1); short = (rng.standard_normal(16000 * 5) * 3000).astype(np.int16); "
            "print(json.dumps([speaker.enroll_from(quiet), speaker.enroll_from(short), speaker.enrolled()]))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8")
    try:
        silent, short, made = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the voiceprint maker ran", False, (r.stderr or r.stdout)[-300:]); return
    check("no voiceprint from silence or too little voice, and it says why", not silent["ok"] and not short["ok"] and "voice" in short["why"] and not made, str([silent, short]))
    st = subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "ears", "voice.py"), "status"], capture_output=True, text=True, env=env, encoding="utf-8")
    check("voice.py status says whether there is a voiceprint", json.loads(st.stdout or "{}").get("voiceprint") is False, st.stdout[-200:])
    lst = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    i = lst.index("if enroll_until:")
    block = lst[i:i + 1600]
    check("while learning a voice the listener keeps only what it hears while Assistant is quiet, and skips the wake word",
          "if not speaking_now:" in block and "continue" in block and "wake.reset()" in block, "")
    ear = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    check("the app starts it and waits for the result", "J.route('/voice'" in ear and "tellEar(`enroll ${secs}`)" in ear, "")
    seed = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    skill = open(os.path.join(ROOT, "starter", "brain", "skills", "first-awakening", "SKILL.md"), encoding="utf-8").read()
    check("Assistant knows to offer it (first awakening) and to do it on 'learn my voice'", "voice.py enroll" in seed and "voice.py enroll" in skill, "")
