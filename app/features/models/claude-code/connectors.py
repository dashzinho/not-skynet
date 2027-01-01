"""His connectors (mail, calendar, a broker, a design tool: the ones on his Claude account). Only the ones he uses
ride along in your session; the others are left out so every request stays light.

  connectors.py list         which are on, which are left out
  connectors.py on NAME      bring one back (your session restarts by itself and his request is asked again:
                             say in a few words that you are switching it on, and end your turn)
  connectors.py new          they have just connected one on their account: your session starts again with it, and the request is
                             asked once more (say that in a few words, and end your turn)
  connectors.py off NAME     leave one out from the next session on
Prints one line to go by."""
import sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
a = sys.argv[1:]
if not a or a[0] not in ("list", "new", "on", "off") or (a[0] not in ("list", "new") and len(a) < 2):
    sys.exit(__doc__)
if not P.endpoint():
    sys.exit("Assistant is not running.")
r = P.call_app("/connector", {"c": a[0], "name": " ".join(a[1:])}, timeout=8)
print(r if r is not None else "That did not work: the app did not answer.")
