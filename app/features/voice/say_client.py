"""Tiny client for the Assistant server's voice. Usage: say_client.py say [--interrupt] [--hook] < text   |   say_client.py stop
Exit code 0 when the server spoke/stopped, 1 when it is not reachable (caller should fall back)."""
import sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
if sys.argv[1:2] == ["stop"]:
    sys.exit(0 if P.call_app("/stop", timeout=2) is not None else 1)
text = sys.stdin.buffer.read().decode("utf-8", "replace")
sys.exit(0 if P.say(text, interrupt="--interrupt" in sys.argv, hook="--hook" in sys.argv) else 1)
