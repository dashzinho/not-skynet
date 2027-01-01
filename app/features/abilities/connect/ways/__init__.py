"""The ways in, a file each: what is put here is a way he can choose, and nothing else has to know of it. A way has

    WHEN             a line for him: when it fits
    WHAT, HAND       what he says it is, and what the person does: they hear both before anything opens
    BUT, FAILED      (only where there is some) what else to say before, and what it means when their part is done and he still is not in
    takes            its own options for `add`, as argparse has them: each is in c by its name
    LEFT             (only where there is some) what the person has to know when it is taken away
    setup(c)         the person's part, with what it keeps written into c (a dict that is locked afterwards)
    get(c, url, rows, source)   -> {"rows": [...]} or {"text", "links"}: it looks, and no more
    send(c, method, url, body)  (only a way that can) what the person said yes to
    forget(c)        what it keeps beside c, taken away

It raises Down(state, words): "signed_out" and "refused" are put right by the person's part again, "no_answer" by waiting.
They hold keys and sign-ins: they are loaded by connect.py alone."""
import os
import sys

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.normcase(os.path.abspath(getattr(sys.modules.get("__main__"), "__file__", None) or "")) != os.path.normcase(os.path.join(_HERE, "connect.py")):
    raise ImportError("the ways in are used through connect.py only")


import notskynet_paths as P  # noqa: E402
from brain import locked  # noqa: E402


def _inside(path, folder):
    a, b = (os.path.normcase(os.path.realpath(x)) for x in (path, folder))
    return a.startswith(b + os.sep)


# a trial copy: what it locks lies in a home of its own, and that is not the person's. Said by where things lie, never by a word alone
TRIAL = not P.REAL and _inside(locked._path("x"), P.HOME_DIR) and not _inside(locked._path("x"), os.path.join(os.path.expanduser("~"), "not-skynet-brain")) and os.environ.get("NOTSKYNET_CONNECT_TRIAL") is not None


class Down(Exception):
    def __init__(self, state, words):
        super().__init__(words)
        self.state = state
