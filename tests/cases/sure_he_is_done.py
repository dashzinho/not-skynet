"""16 Dec 2026: a small model that hears whether he has finished (ears/turnend.py, Smart Turn v3.2). What must hold:
with no model file there is no opinion and nothing changes; its opinion alone never ends or prolongs a request, it only
moves the wait of a sentence his words already show as complete, by a little; the log line carries numbers only."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for d in (os.path.join(ROOT, "app", "features", "ears"), os.path.join(ROOT, "app", "core", "engine", "settings")):
        if d not in sys.path:
            sys.path.insert(0, d)
    import numpy as np
    import turnend as T
    keep = dict(T._S)
    T._S.update(session=None, fx=None, tried=False)
    try:
        check("no model file: no opinion, no error", T.ready(os.path.join(ROOT, "no-such-file.onnx")) is False and T.prob(np.zeros(16000, dtype=np.float32)) is None)
    finally:
        T._S.update(keep)
    src = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    ns = {}
    a = src.index("def turn_sure("); b = src.index("def turn_rule(")
    exec(src[a:b], ns)
    ts = ns["turn_sure"]
    check("a complete sentence it is sure of waits less, but still waits", ts(1.2, "sentence", 0.95) == (0.7, "sentence+sure") and ts(0.9, "short", 0.95) == (0.7, "short+sure"))
    check("one it doubts waits a little longer", ts(1.2, "sentence", 0.1) == (1.7, "sentence+unsure"))
    check("in between, and with no opinion, nothing moves", ts(1.2, "sentence", 0.5) == (1.2, "sentence") and ts(1.2, "sentence", None) == (1.2, "sentence"))
    check("a thought that trails off, an opener or a long explanation is never shortened by it", all(ts(3.0, r, 0.99) == (3.0, r) for r in ("trailing", "opener", "patient", "silence", "base")))
    check("it moves the wait only when the setting says so (2), and is asked once per pause", 'CFG["turn"] >= 2 and sure["speech"] == speech_blocks' in src and 'sure["asked"] != speech_blocks and CFG["turn"] >= 1' in src)
    js = "const e=require(process.argv[1]);console.log(JSON.stringify([e.pausesLine({pauses:[0.64],words:[4],ended:0.7,limit:0.7,rule:'sentence+sure',sure:0.93,pause_sure:[0.1]}),e.pausesLine({pauses:[],ended:1.2,limit:1.2,rule:'sentence'}),e.pausesLine({pauses:[],ended:1,limit:1,rule:'x',sure:'his words',pause_sure:['more']})]))"
    r = subprocess.run(["node", "-e", js, os.path.join(ROOT, "app", "features", "ears", "ear.js")], capture_output=True, text=True)
    try:
        o = json.loads(r.stdout)
    except ValueError:
        check("the log line is built", False, r.stderr[-400:])
        return
    check("the log line tells how sure it was, in numbers", o[0] == "ear: pauses [0.64/4w] ended 0.7 (sentence+sure 0.7) sure 0.93 [0.10]" and o[1] == "ear: pauses [] ended 1.2 (sentence 1.2)", str(o[:2]))
    check("...and nothing but numbers can get into it", "his words" not in o[2] and "more" not in o[2], o[2])
    S = open(os.path.join(ROOT, "app", "core", "engine", "settings", "settings.js"), encoding="utf-8").read()
    check("the setting is logging only unless he chooses otherwise", "turnModel: [1, 0, 2]" in S and "turnModel: 'turn'" in S)
    # 22 Dec 2026: the long "patient" wait (2.7 s at the median, half of all waiting) is cut to 1.5 s when the model is
    # 0.9 or surer that he is done, already in the default setting (1). Replayed on 306 requests: about 0.7 s off
    # those ends, and 5 had an inside pause it would have cut (1.6 %), each folded into the running turn.
    tp = ns.get("turn_patient")
    check("a long explanation it is sure has ended waits 1.5 s, not more", tp is not None and tp(2.7, "patient", 0.93) == (1.5, "patient+sure"))
    check("...never longer than it was, and never on doubt or no opinion", tp is not None and tp(1.3, "patient", 0.99) == (1.3, "patient") and tp(2.7, "patient", 0.6) == (2.7, "patient") and tp(2.7, "patient", None) == (2.7, "patient"))
    check("...and only that rule: a trailing thought or an opener keeps its wait", tp is not None and all(tp(3.0, r, 0.99) == (3.0, r) for r in ("trailing", "opener", "silence", "base")))
    check("it acts in the default setting, the rest of the model only at 2", 'CFG["turn"] >= 1 and sure["speech"] == speech_blocks' in src and "turn_patient(limit, rule" in src)
    E = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    check("the log names the new rule", "'patient+sure'" in E and '"patient+sure"' in src)
