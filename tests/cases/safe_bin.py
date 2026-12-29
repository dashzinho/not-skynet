"""25 Dec 2026: a learnt app said "in the recycle bin" about files that Windows had deleted for good, because a path was too
long. appkit.to_bin asks Windows per file and counts what arrived; what cannot go to the bin stays where it is. Puts nothing
in the real recycle bin: only what must be refused is tried, and the listener is asked directly."""
import os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
import appkit as K  # noqa: E402


def run(check):
    if sys.platform != "win32":
        return
    d = tempfile.mkdtemp(prefix="safe-bin-")
    raw = "\\\\?\\"
    try:
        deep = os.path.join(d, "folder", "a" * 90, "b" * 90)
        os.makedirs(raw + deep)
        inside = os.path.join(deep, "c" * 60 + ".txt")
        long = os.path.join(d, "n" * (270 - len(d)) + ".txt")
        short = os.path.join(d, "short.txt")
        for p in (inside, long, short):
            open(raw + p, "w").close()
        check("a folder with a too long path in it is refused for the bin", "too long" in (K.bin_refuses(os.path.join(d, "folder")) or ""))
        check("a too long path is refused for the bin", "too long" in (K.bin_refuses(long) or ""))
        check("an ordinary file may go to the bin", K.bin_refuses(short) is None)
        check("what is refused is not said to be in the bin", K.to_bin([long, os.path.join(d, "folder"), os.path.join(d, "not there")]) == [])
        check("what is refused stays in its place", os.path.lexists(raw + long) and os.path.lexists(raw + inside))
        s = K._BinSink()
        check("it stops what Windows would delete for good", s.PreDeleteItem(0x80, None) is None and s.PreDeleteItem(0, None) < 0)
        s.PostDeleteItem(0, None, 0, None)
        none = s.arrived
        s.PostDeleteItem(0, None, 0, object())
        check("it counts only what reached the bin", (none, s.arrived) == (0, 1))
    finally:
        shutil.rmtree(raw + d, ignore_errors=True)
