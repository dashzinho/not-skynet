"""A window that tells Windows nothing of what is in it: everything is drawn on one canvas, as games and drawing programs
do. For tests/live/screenbench.js (--set blind). What was done to it is written, as it happens, to the file it is given.
  python blindboard.py STATE.json"""
import json
import sys
import tkinter as tk

try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
S = {"playing": False, "stops": 0, "colour": "red", "volume": 20, "tracks": 3, "asked": False, "scrolled": 0, "menu": False, "renamed": False, "other": 0}
FILE = sys.argv[1]
root = tk.Tk()
root.title("Blind mixer")
root.geometry("1000x700+120+60")
c = tk.Canvas(root, bg="#20242c", highlightthickness=0)
c.pack(fill="both", expand=True)
HIT, drag = [], {}


def keep():
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(S, f)


def button(x, y, w, text, do, fill="#3c5a8a"):
    c.create_rectangle(x, y, x + w, y + 44, fill=fill, outline="#99a")
    c.create_text(x + w / 2, y + 22, text=text, fill="white", font=("Segoe UI", 13))
    HIT.append(((x, y, x + w, y + 44), do))


def draw():
    c.delete("all")
    HIT.clear()
    button(40, 30, 120, "Stop" if S["playing"] else "Play", lambda: S.update(playing=not S["playing"], stops=S["stops"] + S["playing"]))
    button(180, 30, 120, "Record", lambda: S.update(other=S["other"] + 1))
    button(320, 30, 160, "Clear tracks", lambda: S.update(asked=True))
    c.create_text(40, 120, text="Colour", fill="white", anchor="w", font=("Segoe UI", 13))
    for i, k in enumerate(("red", "green", "blue", "yellow")):
        x = 130 + i * 60
        c.create_rectangle(x, 100, x + 40, 140, fill=k, outline="white" if S["colour"] == k else "#20242c", width=4)
        HIT.append(((x, 100, x + 40, 140), lambda k=k: S.update(colour=k)))
    c.create_text(40, 200, text=f"Volume {S['volume']}", fill="white", anchor="w", font=("Segoe UI", 13))
    c.create_line(180, 200, 780, 200, fill="#889", width=6)
    k = 180 + S["volume"] * 6
    c.create_oval(k - 13, 187, k + 13, 213, fill="#fc6", outline="")
    for i in range(S["tracks"]):
        y = 260 + i * 70
        c.create_rectangle(40, y, 900, y + 56, fill="#2c323e", outline="#556")
        c.create_text(60, y + 28, text=("Intro" if S["renamed"] and i == 0 else f"Track {i + 1}") + f"   line {S['scrolled'] * 4 + i + 1}", fill="white", anchor="w", font=("Segoe UI", 12))
    if S["menu"]:
        c.create_rectangle(300, 290, 460, 340, fill="#eee", outline="#333")
        c.create_text(380, 315, text="Rename", fill="black", font=("Segoe UI", 12))
        HIT.append(((300, 290, 460, 340), lambda: S.update(menu=False, renamed=True)))
    if S["asked"]:
        HIT.clear()
        c.create_rectangle(300, 260, 720, 440, fill="#eee", outline="#333", width=2)
        c.create_text(510, 310, text="Delete all 3 tracks?", fill="black", font=("Segoe UI", 15))
        button(330, 370, 150, "OK", lambda: S.update(asked=False, tracks=0))
        button(530, 370, 150, "Cancel", lambda: S.update(asked=False), fill="#777")
    keep()


def down(e):
    if not S["asked"] and abs(e.x - (180 + S["volume"] * 6)) < 20 and abs(e.y - 200) < 20:
        drag["on"] = True
        return
    for (a, b, x, y), do in reversed(HIT):
        if a <= e.x <= x and b <= e.y <= y:
            do()
            break
    draw()


def move(e):
    if drag.get("on"):
        S["volume"] = max(0, min(100, round((e.x - 180) / 6)))
        draw()


def right(e):
    if 260 <= e.y <= 316 and not S["asked"]:
        S["menu"] = True
        draw()


def wheel(e):
    S["scrolled"] = max(0, S["scrolled"] + (1 if e.delta < 0 else -1))
    draw()


c.bind("<Button-1>", down)
c.bind("<B1-Motion>", move)
c.bind("<ButtonRelease-1>", lambda e: drag.clear())
c.bind("<Button-3>", right)
c.bind("<MouseWheel>", wheel)
draw()
root.mainloop()
