"""22 Nov 2026: "he keeps asking me at launch what is my default language". The wake-up note told him to "ask for the
first missing basic" even when nothing was missing (his profile was complete), so he asked something anyway. Now
the question is asked only when a basic is really missing; otherwise the note says to ask nothing."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    s = open(os.path.join(ROOT, "app", "features", "presence", "awaken.js"), encoding="utf-8").read()
    i = s.index("function note(")
    body = s[i:s.index("\n  }\n", i)]
    check("the 'ask for the first missing basic' line only when a basic is missing",
          "${r.gaps.length ? ' Then, at the end of this reply, ask for the first missing basic" in body)
    check("with nothing missing he is told to ask nothing about them", "Nothing about them is missing: ask them nothing about themselves." in body)
