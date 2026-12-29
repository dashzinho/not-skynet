"""What tests/live/screenbench.js --set wide reads after a task: the line its own page writes about itself, and what
Calculator shows. Read only. It looks in no window but those two, and prints one line of JSON."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "app", "features", "abilities", "pc"), os.path.join(ROOT, "app", "core", "engine", "settings")]
import elements as E                          # noqa: E402
import pointed as T                           # noqa: E402


def main():
    import ctypes
    from ctypes import wintypes
    w, out, pages = E.Real(), {"page": None, "calc": None}, []
    a, _ = T.uia()

    def each(h, _l):
        if w.u32.IsWindowVisible(wintypes.HWND(h)) and T.title_of(h).startswith("Screen bench board"):
            pages.append(int(h))
        return True
    w.u32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(each), 0)
    if pages:
        texts = a.ElementFromHandle(pages[0]).FindAll(4, a.CreatePropertyCondition(30003, 50020))
        for i in range(texts.Length):
            n = texts.GetElement(i).CurrentName or ""
            if n.startswith("STATE {"):
                out["page"] = json.loads(n[6:])
                break
    calc = w.of_app("Calculator")
    if calc:
        el = a.ElementFromHandle(calc[0][0]).FindFirst(4, a.CreatePropertyCondition(30011, "CalculatorResults"))
        if el:
            out["calc"] = re.sub(r"[^\d.,\-\s]", "", el.CurrentName or "").strip()
    print(json.dumps(out))


if __name__ == "__main__":
    main()
