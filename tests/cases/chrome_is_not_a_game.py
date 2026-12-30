"""15 Dec 2026, a week of logs: "game chrome.exe" fifteen times, "game pythonw.exe" and "game spotify.exe" three
times each. A maximised browser with a busy graphics card was taken for a game, and a game means the stricter limits
on the card and Assistant's processes lowered, which pushed his speech to the stand-in voice. A browser, a music player,
Python's own windows (his orb and screen among them), the Windows shell and his own windows are never a game; any
other program that fills the screen still is, as before (engine/run/resources.py, game_of)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import resources as R
    g = getattr(R, "game_of", None)
    if g is None:
        check("the watcher asks one place what a game is", False, "no game_of in resources.py")
        return
    for exe in ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"):
        check(f"{exe} filling the screen, the card busy: not a game", g(exe, gpu_busy=95) is None, str(g(exe, gpu_busy=95)))
    for exe in ("pythonw.exe", "python.exe", "spotify.exe", "explorer.exe", "Chrome.EXE"):
        check(f"{exe} in front: not a game", g(exe) is None, str(g(exe)))
    for exe in ("stremio-shell-ng.exe", "vlc.exe", "Microsoft.Media.Player.exe", "photos.exe", "snippingtool.exe"):
        check(f"{exe}, a film or a picture: not a game", g(exe, gpu_busy=95) is None, str(g(exe)))
    check("nothing in front (or his own window): not a game", g(None) is None and g("") is None, "")
    check("a real game filling the screen still is, by its name", g("eldenring.exe") == "eldenring.exe" and g("cs2.exe", gpu_busy=10) == "cs2.exe", "")
    check("a Steam game counts in a window too, any other window has to fill the screen",
          R.steams(r"D:\made-up\SteamApps\common\Some Game\game.exe") and not R.steams(r"D:\made-up\steam\steam.exe") and not R.steams("") and "and not steams(self._path(pid.value))" in open(R.__file__, encoding="utf-8").read(), "")
    src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    check("the voice's watcher uses it (and no longer its own rule for browsers)",
          "resources.game_of(front" in src and "front not in resources.BROWSERS" not in src, "")
    check("his own windows are still told apart by their process, whatever their name", "if pid.value in {p for p, _ in mine}:" in open(R.__file__, encoding="utf-8").read(), "")
