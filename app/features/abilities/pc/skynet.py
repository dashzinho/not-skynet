"""Skynet, the screen that is a brain (app/features/screen/skynet.js), when it is the one in use.

    skynet.py page NAME        open the page of the brain that fits NAME best
    skynet.py close [NAME|all] close the window called NAME, whatever it is (no name: the page of the brain that is open; all: every
                               window but the terminals)
    skynet.py left | right NAME   that window to the left or the right of the others
    skynet.py brain            the brain itself, everything else put away
    skynet.py core             hide the brain: its pages go and only the core stays, until `brain`
    skynet.py light NAME       turn the brain to the page or group that fits and light it, nothing opens ("A | B" lights several; light off: ends it)
    skynet.py path A | B       light the way that ties two pages, one after the other
    skynet.py turn WAY         turn the brain: left, right, up, down, around; or in, out: nearer, farther
    skynet.py glance           what stands around the brain for a minute: the time, the weather, what needs them, what comes up,
                               what is new in the brain (at rest there is only the brain)
    skynet.py know             where they pick what the brain may read by itself; it only opens, the choice is theirs by hand
    skynet.py week             what came into the brain this week (Settings open only when they ask for them, by voice or hand)
    skynet.py claude [FOLDER]  a Claude terminal for them, in that project
    skynet.py hide | show      put this whole screen away, so their desktop is there again | take it back, in front
    skynet.py full | normal [NAME|terminal]   a window over the whole screen | back to its size (no name: the page in hand)
    skynet.py back | front [NAME|all]    a page, chart or terminal to the back of the space | to the front again (no name:
                               the one in hand; a docked app: dock.py back | front)
    skynet.py state            what is open on it
Each one looks afterwards and prints what is on the screen now: say that, never more.
"""
import ctypes, json, sys
import notskynet_paths as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def up():
    """Is its window really there to see? None: there is no such window."""
    u = ctypes.windll.user32
    u.FindWindowW.restype = ctypes.c_void_p
    h = u.FindWindowW(None, "Assistant stage")
    return bool(u.IsWindowVisible(ctypes.c_void_p(h))) if h else None


def main(argv):
    ask = {"page": lambda a: {"do": "page", "name": " ".join(a)}, "close": lambda a: {"do": "shut", **({"all": "1"} if a == ["all"] else {"name": " ".join(a)})} if a else {"do": "pageoff"},
           **{k: (lambda a, k=k: {"do": "move", "way": k, "name": " ".join(a)}) for k in ("left", "right")}, "week": lambda a: {"do": "week"}, "brain": lambda a: {"do": "brain"}, "core": lambda a: {"do": "core"}, "light": lambda a: {"do": "light", **({"off": 1} if a == ["off"] else {"name": " ".join(a)})}, "turn": lambda a: {"do": "turn", "way": (a or ["around"])[0]},
           "path": lambda a: {"do": "light", **dict(zip(("name", "to"), (x.strip() for x in " ".join(a).split("|"))))}, "glance": lambda a: {"do": "glance"}, "know": lambda a: {"do": "know"}, "state": lambda a: {"do": "state"},
           **{k: (lambda a, k=k: {"do": k, "name": " ".join(a)}) for k in ("hide", "show", "full", "normal")},
           **{k: (lambda a, k=k: {"do": "depth", "back": str(int(k == "back")), **({"all": "1"} if a == ["all"] else {"name": " ".join(a)} if a else {})}) for k in ("back", "front")},
           "claude": lambda a: {"do": "open", **({"where": " ".join(a)} if a else {})}}
    if not argv or argv[0] not in ask or (argv[0] in ("page", "light", "left", "right") and len(argv) < 2) or (argv[0] == "path" and "|" not in " ".join(argv)):
        print(__doc__.strip()); return 2
    r = P.call_app("/skynet", ask[argv[0]](argv[1:]), as_json=True)
    if not r:
        print("That screen is not in use."); return 1
    if argv[0] == "state":
        print(json.dumps(r, ensure_ascii=False)); return 0 if r.get("ok") else 1
    if argv[0] in ("hide", "show") and r.get("ok") and bool(up()) != (argv[0] == "show"):
        print("NOT done: my screen is " + ("still up." if argv[0] == "hide" else "not up yet.")); return 1
    print(" ".join(x for x in (r.get("say") or ("Done." if r.get("ok") else "That did not work."), r.get("seen")) if x))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
