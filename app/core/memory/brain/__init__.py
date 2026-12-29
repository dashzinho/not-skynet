"""A personal brain: pages on real things, linked, that any AI can read. See README.md here.

One package, in the folders its parts belong to: here is only the way in. What looks at the pages is in ../read, what learns and
connects in ../learn, what writes in ../write, where it may look is a source (app/features/sources), and how another AI gets
in is the gateway. (This folder's parent is what goes on Python's path, never one of the parts: ../record has files of the
same names.)"""
from pathlib import Path as _Path

_here = _Path(__file__).resolve().parent
PARTS = [d for p in ("core/memory/read", "core/memory/learn", "core/memory/write", "features/sources", "gateway/read", "gateway/act")
         if (d := _here.parents[2] / p).is_dir()]
__path__ = [str(_here), *map(str, PARTS)]


def files():
    """{its name in the package: the file} of the whole program."""
    out = {f.relative_to(_here).as_posix(): f for f in _here.rglob("*") if f.is_file() and not {"tests", "venv", "__pycache__"} & {*f.relative_to(_here).parts}}
    for d in PARTS:
        out |= {f.relative_to(d).as_posix(): f for f in d.rglob("*.py") if "__pycache__" not in f.parts}
    return out
