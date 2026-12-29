"""The terminal in hand on Assistant's screen (app/features/screen/skynet.js): what is in it, and typing into it when asked.

    terminal.py read [n]        the last n lines (default 40)
    terminal.py status          open or not
    terminal.py open [bash|powershell|cmd] | claude      (each opens beside those already open)
    terminal.py close [claude|powershell|bash|cmd|all]   the one in front, one of that kind, or all (never a Claude still working)
    terminal.py type TEXT...    type a line and press Enter (only when they ask); --no-enter to leave it unsent
"""
import json, sys
import notskynet_paths as P  # noqa: E402
from msys import typed_args  # (app/core)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")     # (a terminal shows box characters and symbols: Windows' own code page cannot print them)


def main(argv):
    if not argv:
        print(__doc__.strip()); return 1
    c, rest = argv[0], argv[1:]
    if c == "read":
        n = int(rest[0]) if rest and rest[0].isdigit() else 40
        r = P.call_app("/terminal", {"c": "read", "n": n}, as_json=True)
        if r is None:
            print("Assistant is not running."); return 1
        lines = r["lines"]
        print(f"Terminal ({'open' if r['open'] else 'closed'}), last {len(lines)} lines:")
        print("\n".join(lines) if lines else "(nothing)")
        return 0
    if c in ("status", "open", "claude", "close"):
        q = {"c": c}
        if c == "open" and rest and rest[0].lower() in ("bash", "powershell", "cmd"):
            q["shell"] = rest[0].lower()
        if c == "close" and rest:
            q["shell"] = rest[0].lower()
            if q["shell"] not in ("claude", "powershell", "bash", "cmd", "all"):
                print("Close which? terminal.py close [claude|powershell|bash|cmd|all]"); return 1
        r = P.call_app("/terminal", q, as_json=True)
        if r is None:
            print("Assistant is not running."); return 1
        if r.get("error"):
            print(f"Not {'closed' if c == 'close' else 'opened'}: {r['error'].rstrip('.')}."); return 1
        if c == "close":
            print(r.get("say") or "Terminal closed."); return 0
        print(json.dumps(r) if c == "status" and "lines" not in r else f"Terminal {'open' if r.get('open') else 'closed'}.")
        return 0
    if c == "type":
        enter = "--no-enter" not in rest
        text = " ".join(a for a in rest if a != "--no-enter")
        r = P.call_app("/terminal", {"c": "type"}, body={"text": text, "enter": enter}, as_json=True)
        if not r or not r.get("ok"):
            print("The terminal is not open (terminal.py open first)." if r else "Assistant is not running."); return 1
        print("Typed." + (" (Enter pressed)" if enter else ""))
        return 0
    print(__doc__.strip()); return 1


if __name__ == "__main__":
    sys.exit(main(typed_args(sys.argv[1:])))
