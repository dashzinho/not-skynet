"""15 Dec 2026: to learn whether a click had done anything he took another picture of the screen and read it: about
1,200 tokens that stay in the session for good, to learn "nothing happened". screen.py changed compares the screen
with the last capture and answers in one line (unchanged / caret only / changed: N regions, the largest rectangle);
screen.py wait-change waits for that. Text, never a picture.

The comparison is shown here on made-up pictures: no screen is captured."""
import importlib.util, json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    try:
        from PIL import Image, ImageDraw
        spec = importlib.util.spec_from_file_location("screen", os.path.join(ROOT, "app", "features", "abilities", "pc", "screen.py"))
        S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
        S.regions, S.verdict, S.luma
    except Exception as e:
        check("screen.py can tell whether the screen changed, in a line (changed, wait-change)", False, repr(e)[:200])
        return

    def page(*boxes, size=(1920, 1080), base=(250, 250, 250)):
        im = Image.new("RGB", size, base)
        d = ImageDraw.Draw(im)
        for y in range(100, 900, 40):                        # lines of "text"
            d.rectangle((100, y, 1500, y + 3), fill=(40, 40, 40))
        for box, colour in boxes:
            d.rectangle(box, fill=colour)
        return im

    def say(a, b):
        return S.verdict(S.regions(S.luma(a), S.luma(b)))
    a = page()
    check("the same screen twice: unchanged", say(a, page()) == "unchanged", say(a, page()))
    caret = page(((640, 300, 641, 318), (0, 0, 0)))
    check("a text cursor that blinked (2 x 19 pixels) is \"caret only\", not a change", say(a, caret) == "caret only", say(a, caret))
    wide = page(((640, 300, 647, 321), (0, 0, 0)))
    check("...up to about 12 x 24 pixels", say(a, wide) == "caret only", say(a, wide))
    word = page(((640, 300, 700, 318), (0, 0, 0)))
    check("a word that appeared is a change, however small", say(a, word).startswith("changed: 1 region"), say(a, word))
    dialog = page(((600, 400, 1199, 699), (200, 220, 255)))
    line = say(a, dialog)
    nums = [int(x) for x in line.replace("x", " ").replace(",", " ").split() if x.isdigit()]
    check("a dialog that came up: one region, with its size and place to within a few pixels",
          line.startswith("changed: 1 region, the largest ") and len(nums) == 5 and abs(nums[1] - 600) <= 8 and abs(nums[2] - 300) <= 8 and abs(nums[3] - 600) <= 8 and abs(nums[4] - 400) <= 8, line)
    two = page(((100, 950, 139, 989), (0, 0, 0)), ((1200, 100, 1699, 399), (0, 90, 200)), ((640, 300, 641, 318), (0, 0, 0)))
    line = say(a, two)
    check("several changes apart from each other are counted, the largest said first; a cursor among them does not make it \"caret only\"",
          line.startswith("changed: 3 regions, the largest 500x300 at 1200,100") or line.startswith("changed: 3 regions, the largest 50"), line)
    noisy = a.point(lambda v: min(255, v + 3))
    check("a shade of difference nobody sees (a video codec, a font smoothing) is not a change", say(a, noisy) == "unchanged", say(a, noisy))
    check("a screen of another size is a change", say(a, page(size=(1280, 720))).startswith("changed"), "")
    dark = page(base=(20, 20, 20))
    check("everything changed: one region, the whole screen", say(a, dark).startswith("changed: 1 region, the largest 1920x1080 at 0,0"), say(a, dark))
    g = S.luma(a)
    check("what is compared is a coarse grid of brightness: one number for every 4 x 4 pixels, no colour", g.mode == "L" and g.size == (480, 270), f"{g.mode} {g.size}")
    t0 = time.time(); S.regions(S.luma(a), S.luma(dark)); S.regions(S.luma(a), S.luma(two)); took = time.time() - t0
    check("...and comparing is quick, whatever changed", took < 1.0, f"{took:.2f} s")
    place = S.verdict(S.regions(S.luma(a), S.luma(dialog)), place=lambda x, y, w, h: f"{w // 2}x{h // 2} at {x // 2},{y // 2} (the last screenshot's coordinates)")
    check("the rectangle is said in the coordinates of the last screenshot when there is one: the ones a click takes", "300x150 at 300,200 (the last screenshot's coordinates)" in place, place)

    # ---- what is kept of a capture ----
    gid = S.keep_grid(a, (0, 0, 1920, 1080))
    m, back = S.load_grid(gid)
    m2, last = S.load_grid()
    check("a capture is kept as that grid under a short id, and found again by the id or as the last one",
          bool(m) and m["id"] == gid and back.size == (480, 270) and bool(m2) and m2["id"] == gid and S.regions(back, S.luma(a)) == [], str(m))
    check("an id is a few letters and figures, never a path", S.load_grid("../../config/settings") == (None, None) and S.load_grid("nosuchid") == (None, None), "")
    old = S._grid_file(gid) + ".json"
    meta = json.load(open(old, encoding="utf-8")); meta["at"] -= S.GRID_FOR + 5
    json.dump(meta, open(old, "w", encoding="utf-8"))
    check("a capture older than ten minutes is not compared with", S.load_grid(gid) == (None, None), "")
    ids = []
    for _ in range(5):
        ids.append(S.keep_grid(a, (0, 0, 1920, 1080))); time.sleep(0.01)
    import glob
    left = glob.glob(S._grid_file("*"))
    check("only the last few are kept", len(left) <= S.GRIDS, str(len(left)))
    src = open(os.path.join(ROOT, "app", "features", "abilities", "pc", "screen.py"), encoding="utf-8").read()
    body = src[src.index("def changed("):src.index("def main(")]
    check("`changed` and `wait-change` answer in one line of text: no picture is saved or named by them", ".save(" not in body and ".png" not in body and "print(line" in body, "")
    check("...the wait has an end (1.5 s unless told, 5 at most), and ends early only for more than a blinking cursor", "min(5.0" in body and "caret_only(found)" in body and "1.5" in body, "")
    check("it uses what is already installed (Pillow), nothing new", "numpy" not in src and "cv2" not in src and "pillow" in open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read().lower(), "")
    doc = S.__doc__ or ""
    check("the tool says how to ask", "screen.py changed" in doc and "wait-change" in doc, "")
