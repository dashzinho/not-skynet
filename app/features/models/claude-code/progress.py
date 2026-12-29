"""PreToolUse hook (Assistant only): speaks the short sentence Assistant wrote just before a tool call, so he talks while he works."""
import json, os, sys, subprocess, re
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
if os.environ.get("ASSISTANT") != "1":
    sys.exit(0)
D = P.ROOT
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
# The action log: guard.py records commands and file edits; everything else (browser, connectors, web) goes in here,
# so "what did you do?" and debugging cover the whole task
_tool = d.get("tool_name", "")
if _tool and _tool not in ("Bash", "PowerShell", "Write", "Edit", "NotebookEdit", "TodoWrite", "ToolSearch", "Read", "Grep", "Glob"):
    try:
        import datetime as _dt
        _inp = d.get("tool_input") or {}
        _brief = next((str(_inp[k]) for k in ("query", "url", "text", "action", "prompt", "description", "file_path", "symbol") if k in _inp), json.dumps(_inp)[:160])
        _name = re.sub(r"^mcp__[0-9a-f-]{20,}__", "mcp:", _tool)
        with open(P.data("actions.log"), "a", encoding="utf-8") as f:
            f.write(f"{_dt.datetime.now():%Y-%m-%d %H:%M:%S}  {_name}  {_brief[:240]!r}\n")
    except Exception:
        pass
if os.path.exists(P.data("muted")) or os.path.exists(P.data("quiet")):  # quiet mode: no narration
    sys.exit(0)
try:
    lines = open(d["transcript_path"], encoding="utf-8").read().splitlines()[-12:]
except Exception:
    sys.exit(0)
text, uid = "", ""
for ln in reversed(lines):
    try:
        o = json.loads(ln)
    except Exception:
        continue
    if o.get("type") != "assistant":
        continue
    parts = [b.get("text", "") for b in o.get("message", {}).get("content", []) if isinstance(b, dict) and b.get("type") == "text"]
    if parts:
        text, uid = " ".join(parts).strip(), o.get("uuid", "")
    break
if not text or len(text) > 260:
    sys.exit(0)
st = P.data("progress.last")
try:
    if open(st).read() == uid:
        sys.exit(0)
except OSError:
    pass
open(st, "w").write(uid)
text = re.sub(r"[`*_#>|]|https?://\S+", " ", text)
text = re.sub(r"\s+", " ", text).strip()
if not text:
    sys.exit(0)
if P.say(text, hook=True):
    sys.exit(0)
cfg = {}
try:
    cfg = json.load(open(P.SETTINGS))
except Exception:
    pass
voice = "bm_george"
try:
    voice = open(P.data("voice.txt")).read().strip() or voice
except OSError:
    pass
tmp = P.data("progress.txt")
open(tmp, "w", encoding="utf-8").write(text)
p = subprocess.Popen([os.path.join(D, "venv", "Scripts", "pythonw.exe"), os.path.join(P.VOICE, "tts.py"), voice, str(cfg.get("speed", 1.2)), str(cfg.get("volume", 1.0))],
                     stdin=open(tmp, "rb"), creationflags=0x08000000)
open(P.data("speak.pid"), "w").write(str(p.pid))
