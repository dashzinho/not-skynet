"""A first "call Sam on WhatsApp" failed: the CLI had no call command, its chat opening had stopped working
(it was only ever tested on a chat already showing), its search box was lost once text was left in it, and Assistant
fell back to clicking the screen, typing the name into another window. All this belongs in the first
go: the app-learning skill now asks for the app's actions up front, opening proved by a real change from awkward
starts, no blind screen fallback, and appkit opens rows every way there is."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    sk, ob, ak = rd("app", "features", "abilities", "apps", "SKILL.md"), rd("app", "features", "abilities", "apps", "onboard.py"), rd("app", "features", "abilities", "apps", "appkit.py")
    check("the skill asks for every action the app's views offer, not just today's request", "The whole app, not today's request" in sk and "\"Voice call\"" in sk)
    check("opening is proved by a real change from a different start, and from awkward starts",
          "a test where\n    the target is already showing passes without proving anything" in sk and "text left in its search box" in sk and "in the tray" in sk)
    check("never a blind screen fallback when a command fails", "Never fall back to clicking or typing on the screen" in sk and "Never do it by clicking or typing on the screen instead" in ob)
    check("a placeholder name is never the only way to find an input", "goes blank once it holds text" in sk)
    check("appkit opens a row every way there is and proves it", "def open_item(row, opened, name=None" in ak and "select name line" in ak and "K.open_item(row, opened, name)" in sk)
