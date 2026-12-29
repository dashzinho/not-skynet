"""23 Nov 2026: "the onboarding skill needs to be capable to fully CLI an app for all the features a human would want".
WhatsApp had been "learnt" with five commands; a call, a photo, a reply, a group had none. Now an app carries a feature
map (features.json): every feature found on its screens, in its documentation or in what he does is listed, and each
ends covered by a command or left out with a reason; the check fails while one is open. Also here: what the same day
taught the kits (a screen's controls read for the map, the app looked at while it sits in the tray, an app's own page
through its DevTools port, the lock that lost a write), and health telling a refusal from a fault.
Uses an app that is not running, so nothing opens on screen."""
import json, os, subprocess, sys, tempfile, textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ONBOARD = os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py")

COMMAND = textwrap.dedent('''
    @cli.command("where", "is it open (read-only)", safe=True, launch=False, example=[])
    def where(a):
        return {"open": False}


    @cli.command("refuse", "the app says no", launch=False)
    def refuse(a):
        raise K.AppError("no such chat")


    if __name__ == "__main__":''')


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
        env.pop("NOTSKYNET_STATE", None); env.pop("NOTSKYNET_CONFIG", None)

        def ob(*args):
            r = subprocess.run([sys.executable, ONBOARD, *args], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
            try:
                return json.loads([l for l in r.stdout.splitlines() if l.strip()][-1])
            except Exception:
                return {"ok": None, "raw": (r.stdout + r.stderr)[-300:]}

        s = ob("scaffold", "ghost", "--name", "Ghost", "--process", "no-such-app-assistant.exe", "--launch", "exe:no-such-app-assistant.exe")
        d = os.path.join(home, "brain", "abilities", "ghost")
        check("a new app starts with an empty feature map, and is told to survey its screens",
              s.get("ok") and os.path.exists(os.path.join(d, "features.json")) and "survey" in s.get("next", ""), str(s)[:300])
        cli = os.path.join(d, "ghost.py")
        code = open(cli, encoding="utf-8").read()
        open(cli, "w", encoding="utf-8").write(code.replace('\n\nif __name__ == "__main__":', COMMAND))
        c = ob("check", "ghost")
        check("an app with an empty map is not learnt", c.get("ok") is False and any("feature map is empty" in p for p in c.get("problems", [])), str(c)[:400])

        a = ob("feature", "ghost", "add", "see whether it is open", "send a message", "delete a chat", "3 unread", "5 unread", "--view", "its documentation", "--from", "docs")
        ob("feature", "ghost", "add", "send a message", "--from", "people")
        check("features no screen shows are added by hand (the same one twice is one)", a.get("ok") and len(a.get("added", [])) == 4 and a.get("open") == 4, str(a))
        c = ob("check", "ghost")
        check("it is not learnt while a feature is neither covered nor left out, and the check names them",
              c.get("ok") is False and any("4 feature(s) neither covered" in p and "send a message" in p for p in c.get("problems", [])), str(c)[:400])
        bad = ob("feature", "ghost", "cover", "send a message", "--command", "send")
        check("a feature cannot be called covered by a command the CLI does not have", bad.get("ok") is False and "no command 'send'" in bad.get("error", ""), str(bad))
        lazy = ob("feature", "ghost", "skip", "send a message", "--why", "later")
        check("leaving one out takes a real reason", lazy.get("ok") is False and "why" in lazy.get("error", ""), str(lazy))
        ok1 = ob("feature", "ghost", "cover", "see whether it is open", "--command", "where")
        ok2 = ob("feature", "ghost", "skip", "send a message", "delete a chat", "--why", "Cannot be tried without doing it to a real chat: the app is shown there for them instead.")
        ok3 = ob("feature", "ghost", "skip", "--like", r"^\d+ unread$", "--why", "A count on the screen, not a feature of the app.")
        m = json.load(open(os.path.join(d, "features.json"), encoding="utf-8"))
        check("each one ends covered by a command or left out with its reason (several at once by a pattern)",
              ok1.get("ok") and ok2.get("ok") and ok3.get("ok") and ok3.get("open") == 0
              and sum(1 for x in m["features"] if x.get("command") == "where") == 1 and sum(1 for x in m["features"] if x.get("left_out")) == 3, str([ok1, ok2, ok3])[:300])
        f = ob("features", "ghost")
        check("the map can be asked for: how many covered, left out, still open", f.get("covered") == 1 and f.get("left_out") == 3 and f.get("open") == [], str(f))
        c = ob("check", "ghost")
        check("with the map settled the check passes and says what it covers", c.get("ok") is True and any(p.startswith("feature map: 1 covered by 1 commands, 3 left out") for p in c.get("passed", [])), str(c)[:400])

        sv = ob("survey", "ghost", "--view", "main")
        check("a survey of an app that is not running says so (nothing is invented)", sv.get("ok") is False and "could not be read" in sv.get("error", ""), str(sv)[:300])

        subprocess.run([sys.executable, cli, "refuse"], capture_output=True, env=env, timeout=60)
        subprocess.run([sys.executable, cli, "where"], capture_output=True, env=env, timeout=60)
        h = next((x for x in ob("health").get("apps", []) if x["app"] == "ghost"), {})
        check("health tells the app saying no from the tool being broken, and says how much of the app is covered",
              h.get("refused") == 1 and h.get("broken") == 0 and "failed" not in h and h.get("features") == {"covered": 1, "left_out": 3, "open": 0}, str(h))

        os.remove(os.path.join(d, "features.json"))
        c = ob("check", "ghost")
        h = next((x for x in ob("health").get("apps", []) if x["app"] == "ghost"), {})
        check("an app learnt before there were maps still passes, with the map as something to do",
              c.get("ok") is True and any("no feature map yet" in t for t in c.get("todo", [])) and h.get("features") == "no map yet: survey it", str(c)[:300])

        r = subprocess.run([sys.executable, cli, "controls"], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        ans = json.loads(r.stdout.strip().splitlines()[-1])
        check("every app CLI can list what its screen offers (and says plainly when the app is not running)",
              ans.get("ok") is False and "not running" in ans.get("error", ""), str(ans))

    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import appkit as K
    import sitekit as S

    class N:                                                    # a control as UI Automation gives it
        def __init__(self, t, name="", aid="", kids=()):
            self.control_type, self.name, self.automation_id, self._k = t, name, aid, list(kids)

        def children(self):
            return self._k
    tree = N("Window", "App", kids=[N("Button", "Send"), N("Button", "3 unread messages"), N("Button", "5 unread messages"),
                                    N("DataItem", "Maria Yesterday hello"), N("Hyperlink", "https://example.com/a/very/long/link/that/is/content/not/a/feature"),
                                    N("Group", "", kids=[N("Edit", "Type a message"), N("MenuItem", "New group"), N("Button", "", "PlayButton"), N("Button", "Send")])])
    got = K.controls(tree)
    names = [c["name"] for c in got]
    check("a screen's controls for the map: what a person can act on, each once; rows of data and long links are content",
          names == ["Send", "3 unread messages", "Type a message", "New group", "#PlayButton"], str(names))
    check("the kits carry what the day taught: menus that open by Expand, a thing's own context menu, a file dialog that is never left open, "
          "one real click as the last resort, the app looked at while it sits in the tray",
          all(hasattr(K, f) for f in ("expand", "context_menu", "toggle_on", "press", "pick_file", "cancel_file_dialog", "click_in_front", "shown"))
          and "cancel_file_dialog(nodes)\n    return False" in src("app", "features", "abilities", "apps", "appkit.py").replace("\r\n", "\n")
          and "if not b.owns(top):" in src("app", "features", "abilities", "apps", "appkit.py"), "")
    check("a contact with no chat yet opens: the innermost name line of a row is tried first",
          "order = [c for _, c in sorted(enumerate(lines), key=lambda x: (len(x[1].name), -x[0]))]" in src("app", "features", "abilities", "apps", "appkit.py"), "")
    check("an app built on a browser engine is reached through its own page; a port nothing answers on is simply no page",
          S.app_page(1, url_has="x") is None and "awaitPromise=True" in src("app", "features", "abilities", "apps", "sitekit.py"), "")
    skill = src("app", "features", "abilities", "apps", "SKILL.md")
    check("the skill says it: the whole app, a feature map from its screens, its documentation and what he does, and what counts as a reason",
          "features.json" in skill and "ONBOARD survey" in skill and '"Rarely used" and "not asked yet" are' in skill and "wrapped, not trusted" in skill, "")
    check("two calls at the same moment on Windows no longer lose one (a lock file being removed answers 'permission denied', not 'exists')",
          "except (FileExistsError, PermissionError):" in src("app", "core", "evolve", "openitems.py"), "")
