"""22 Nov 2026: his visuals should come up on the screen where the orb is (they belong with him), not wherever the
mouse happens to be. The pop-up window (floater and big pop-up) finds the orb's window and opens on its screen; only
without an orb (hidden, not started) does it fall back to the mouse's screen."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    src = open(os.path.join(ROOT, "app", "features", "screen", "popup.pyw"), encoding="utf-8").read()
    orb = open(os.path.join(ROOT, "app", "features", "screen", "orb.pyw"), encoding="utf-8").read()
    wa = src[src.index("def work_area"):src.index("endpoint = P.endpoint")]
    check("pop-ups open on the orb's screen", 'FindWindowW("AssistantOrbWnd2", None)' in wa and "MonitorFromWindow(orb" in wa, "")
    check("the class name it looks for is the orb's own", 'Layered("AssistantOrbWnd2"' in orb, "")
    check("without the orb, the mouse's screen", wa.index("GetCursorPos") > wa.index("FindWindowW"), "")
