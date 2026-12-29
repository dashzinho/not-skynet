"""19 Nov 2026: Assistant could not open Chrome for browser tasks. With two profiles Chrome showed the profile picker (or
opened the work profile, which has no Claude extension), so the extension never connected. tools/chrome.py always
opens the main profile: the one named in config/profile.json, else the one with the Claude extension."""
import importlib.util, json, os, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    spec = importlib.util.spec_from_file_location("chrome_tool", os.path.join(ROOT, "app", "features", "abilities", "pc", "chrome.py"))
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    with tempfile.TemporaryDirectory() as d:
        ud, root = os.path.join(d, "ud"), os.path.join(d, "assistant")
        os.makedirs(os.path.join(ud, "Default", "Extensions", C.CLAUDE_EXTENSION))
        os.makedirs(os.path.join(ud, "Profile 2", "Extensions"))
        os.makedirs(os.path.join(root, "config"))
        C.P = type("P", (), {"data": staticmethod(lambda *p: os.path.join(root, "config", *p))})   # a scratch instance
        json.dump({"profile": {"last_used": "Profile 2", "info_cache": {"Default": {"name": "Alex"}, "Profile 2": {"name": "Travail"}}}},
                  open(os.path.join(ud, "Local State"), "w"))
        C.USER_DATA, C.ROOT = ud, root
        check("the profile with the extension, not the last used", C.main_profile() == "Default", C.main_profile())
        json.dump({"chrome_profile": "Travail"}, open(os.path.join(root, "config", "profile.json"), "w"))
        check("his setting wins, by shown name", C.main_profile() == "Profile 2", C.main_profile())
        json.dump({"chrome_profile": "Default"}, open(os.path.join(root, "config", "profile.json"), "w"))
        check("his setting wins, by folder", C.main_profile() == "Default", C.main_profile())
        # hidden: off screen with the keep-drawing flags when Chrome is not running; as usual when it already is
        calls = []
        C.subprocess = type("FakeSubprocess", (), {"Popen": staticmethod(lambda args, **k: calls.append(args))})   # only inside the tool
        C.exe = lambda: "chrome.exe"
        C.running = lambda: False
        C.open_chrome("https://example.com", hidden=True)
        a = calls[-1]
        x = int(next(s for s in a if s.startswith("--window-position=")).split("=")[1].split(",")[0])
        check("hidden starts off every screen", x >= C.offscreen()[0] and "--disable-backgrounding-occluded-windows" in a and a[-1] == "https://example.com", str(a))
        C.running = lambda: True
        C.open_chrome("https://example.com", hidden=True)
        check("already open: no startup flags", not any(s.startswith("--window-position") for s in calls[-1]), str(calls[-1]))
        C.running = lambda: False
        C.open_chrome()
        check("opening it for him is never hidden", not any(s.startswith("--window-position") for s in calls[-1]), str(calls[-1]))
    r = __import__("subprocess").run(["node", "-e", "const L=require('./app/core/engine/run/local');const r=L.localIntent('show chrome');console.log(r&&r.run?r.run.slice(1).join(' '):'none')"],
                                     capture_output=True, text=True, cwd=ROOT)
    check("'show Chrome' brings the hidden window", r.stdout.strip() == "--show", r.stdout + r.stderr)
