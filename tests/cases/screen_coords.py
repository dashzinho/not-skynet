"""21 Nov 2026: screen.py saved a 1920x1080 screen as a 1600x900 picture, but click took screen coordinates, so a
click on something Assistant saw landed a fifth of the way off (and the second screen, left of the main one, was not
offset at all). Now click and zoom take the picture's own coordinates, and a screenshot is kept small (each one stays
in the session and is read again with every later step)."""
import importlib.util, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    spec = importlib.util.spec_from_file_location("screen", os.path.join(ROOT, "app", "features", "abilities", "pc", "screen.py"))
    try:
        S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
    except Exception as e:
        check("screen.py loads", False, str(e)); return
    check("a point in a scaled screenshot lands on the right spot", S.to_screen(640, 360, {"ox": 0, "oy": 0, "scale": 1.5}) == (960, 540), "")
    check("...on a screen left of the main one too", S.to_screen(100, 50, {"ox": -1920, "oy": 0, "scale": 3.0}) == (-1620, 150), "")
    check("...and in a close-up", S.to_screen(10, 10, {"ox": 150, "oy": 150, "scale": 1.0}) == (160, 160), "")
    check("without a screenshot, coordinates are taken as they are", S.to_screen(5, 6, None) == (5, 6), "")
    check("a screenshot is kept small", S.MAX_W <= 1280, str(S.MAX_W))
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, NOTSKYNET_HOME=d)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "abilities", "pc", "screen.py"), "shot"], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
        if "Error" in r.stderr and "grab" in r.stderr:
            return                                             # no desktop to capture here
        check("a screenshot says how it maps onto the screen", "click and zoom take this image's coordinates" in r.stdout, (r.stdout + r.stderr)[-200:])
        path = r.stdout.split(" (")[0].strip()
        if os.path.exists(path):
            os.remove(path)
