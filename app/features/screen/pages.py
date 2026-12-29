"""Controls the Assistant display from inside a request: close the Assistant window (back to the orb on the desktop), hide the
card, show the latest page, show more of the card, next/previous page, scroll, or find a page by name.
Usage: display.py close | show | more | big | small | next | prev | scroll down|up|top|bottom | find "budget"
       | focus "the thing to light up" | state (what is on his stage now, and what he last clicked)
"close" closes the window when it is open, otherwise the card next to the orb. Prints what happened and what is on the
screen now: say that, and nothing else, about the screen. The screen itself (put away, take, full): app/features/abilities/pc/skynet.py."""
import sys, urllib.parse, urllib.request
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = P.ROOT
args = sys.argv[1:]
if not args or args[0] not in ("close", "closewin", "hide", "show", "more", "big", "small", "next", "prev", "scroll", "find", "focus", "state"):
    sys.exit(__doc__)
if not P.endpoint():
    sys.exit("Assistant is not running.")
if args[0] == "state":                     # what is on his stage now, and what he last clicked (JSON)
    r = P.call_app("/stagestate", {}, timeout=5)
    print(r if r is not None else "state failed")
    sys.exit(0)
if args[0] == "show" and len(args) > 1:
    args[0] = "find"  # "show carts" opens that page by name; plain "show" opens the latest one
r = P.call_app("/dcmd", {"c": args[0], "arg": " ".join(args[1:])}, timeout=5)
if r is None:
    sys.exit("display command failed")
print({"done": f"{args[0]}: done", "nothing to do": f"{args[0]}: nothing to do (nothing was open)"}.get(r, r))
