"""The brain on the screen could not be turned any more. A chat app stood behind it, and the window nobody
sees that this app keeps over its own was still in front: it took every click (app/features/screen/sheets.py)."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    if os.name != "nt":
        return
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "screen"))
    import sheets
    us, chat, sheet = (1, (0, 0, 1920, 1080), False), (2, (400, 28, 1900, 1060), False), (3, (408, 29, 1892, 1052), True)
    other, small = (4, (300, 20, 1500, 900), False), (5, (408, 29, 700, 300), True)
    t = lambda *order: sheets.torn(list(order), 1)
    check("a sheet over this screen whose app is under it goes back to its app", t(sheet, other, us, chat) == [(3, 2)], str(t(sheet, other, us, chat)))
    check("...and one left under it when its app came forward", t(chat, us, sheet) == [(3, 2)], str(t(chat, us, sheet)))
    check("an app and its sheet on the same side are left alone", t(sheet, chat, us) == [] and t(us, sheet, chat) == [], "")
    check("a sheet that fits no window is left alone, and a window that can be seen is never one", t(small, us, chat) == [] and t(chat, us, other) == [], "")
    check("without this screen there is nothing to do", sheets.torn([sheet, chat], 1) == [], "")
    src = open(os.path.join(ROOT, "app", "features", "screen", "stage.pyw"), encoding="utf-8").read()
    check("his screen looks for them while it is shown", "sheets.mend(stage.handle(), log)" in src[src.index("def watch():"):src.index("def start():")], "")
