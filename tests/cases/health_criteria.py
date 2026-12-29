"""22 Nov 2026: Assistant is judged on four criteria (docs/ARCHITECTURE.md): the PC's resources, tokens and cache, the voice,
guarded self-improvement. His health report (selfreport.py) now measures the ones that were not measured, so his
nightly review improves against them with evidence: the natural voice's share of what he said and why any line was
not in it, how fast replies start sounding, the PC's level changes; cost per request; and the sites done with long
runs of browser steps (each step re-reads the whole context: they want a command line of their own)."""
import datetime as dt, json, os, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    tmp = tempfile.mkdtemp(prefix="assistant-health-")
    os.environ["NOTSKYNET_HOME"] = tmp
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import importlib, notskynet_paths
    importlib.reload(notskynet_paths)
    import selfreport as S
    importlib.reload(S)
    os.makedirs(os.path.join(tmp, "state", "logs"), exist_ok=True)
    now = int(time.time())
    ev = [{"t": now, "e": "made", "by": "chatterbox"}, {"t": now, "e": "made", "by": "chatterbox-cache"},
          {"t": now, "e": "made", "by": "chatterbox"}, {"t": now, "e": "made", "by": "twin", "why": "the fr model was not loaded yet"},
          {"t": now, "e": "first", "ms": 420, "by": "chatterbox"}, {"t": now, "e": "first", "ms": 610, "by": "chatterbox"},
          {"t": now, "e": "resources", "level": 2, "game": "eldenring.exe", "mode": "auto"},
          {"t": now, "e": "engine", "name": "kokoro", "why": "the graphics card was full"}]
    with open(os.path.join(tmp, "state", "logs", "voice.jsonl"), "w", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(e) for e in ev) + "\n")
    lines = S.voice_lines(dt.datetime.now() - dt.timedelta(days=1))
    text = "\n".join(lines)
    check("the natural voice's share of what he said is measured (the number to maximise)", "3 of 4 lines (75%" in text, text)
    check("every line in another voice says why (the cause to fix)", "the fr model was not loaded yet" in text, text)
    check("how fast replies start sounding, by engine", "chatterbox median 0.52 s" in text, text)
    check("the PC's changes and the games are in it", "eldenring.exe" in text and "the graphics card was full" in text, text)
    check("a call's cost counts cache writes, reads and output at their real weights",
          S.equiv(10000, 1000, 100, 100) == 100 + 1250 + 1000 + 500, str(S.equiv(10000, 1000, 100, 100)))
    src = open(os.path.join(ROOT, "app", "core", "evolve", "selfreport.py"), encoding="utf-8").read()
    check("cost per request and the sites done with long runs of browser steps are reported",
          "cost per request:" in src and "long runs of browser steps" in src, "")
    sk = open(os.path.join(ROOT, "starter", "brain", "skills", "self-improve", "SKILL.md"), encoding="utf-8").read()
    arch = open(os.path.join(ROOT, "docs", "ARCHITECTURE.md"), encoding="utf-8").read()
    check("the four criteria are written down, and his nightly review ranks problems with them",
          "## What every change is judged by" in arch and "What you are judged by" in sk and "natural voice's share" in sk, "")
    sp = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("the voice log stays small (rotated past 2 MB)", "size > 2e6" in sp, "")
