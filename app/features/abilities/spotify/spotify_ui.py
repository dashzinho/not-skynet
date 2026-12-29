"""Spotify's own window read through Windows UI Automation: the track rows with their real numbers, no screenshots.
Chromium only exposes the page list when accessibility is on. ensure_a11y() relaunches Spotify with
--force-renderer-accessibility when the rows are missing: only the `a11y` command does that, when they agreed to it.
Everything else asks readable(), which never starts or closes anything."""
import ctypes
import re
import subprocess
import time

import psutil

FLAG = "--force-renderer-accessibility"


class UiError(Exception):
    def __init__(self, msg, hint=None):
        super().__init__(msg)
        self.hint = hint


def _pids():
    return {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "spotify.exe"}


def _desktop():
    from pywinauto import Desktop
    return Desktop(backend="uia")


def main_window():
    """(uia window, handle) of Spotify's big window, or None."""
    import win32gui
    pids, found = _pids(), []

    def cb(h, _):
        if win32gui.GetClassName(h) == "Chrome_WidgetWin_1" and win32gui.GetWindowText(h) and win32gui.IsWindowVisible(h):
            import win32process
            if win32process.GetWindowThreadProcessId(h)[1] in pids:
                found.append(h)
    win32gui.EnumWindows(cb, None)
    if not found:
        return None
    h = found[0]
    return _desktop().window(handle=h), h


def _launch_with_flag():
    """Start the Store app with the accessibility switch (a plain exe start is refused for Store apps)."""
    script = r'''
$aumid = (Get-AppxPackage SpotifyAB.SpotifyMusic).PackageFamilyName + "!Spotify"
Add-Type @"
using System;using System.Runtime.InteropServices;
[ComImport,Guid("2e941141-7f97-4756-ba1d-9decde894a3d"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAAM{int ActivateApplication([MarshalAs(UnmanagedType.LPWStr)]string a,[MarshalAs(UnmanagedType.LPWStr)]string b,int o,out uint pid);}
[ComImport,Guid("45BA127D-10A8-46EA-8AB7-56EA9078943C")]class AAM{}
public static class L{public static uint Go(string a,string b){uint p;((IAAM)new AAM()).ActivateApplication(a,b,0,out p);return p;}}
"@
[L]::Go($aumid,"%s") | Out-Null
''' % FLAG
    subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, timeout=30, creationflags=0x08000000)


def _has_tree(win):
    try:
        return len(win.descendants(control_type="DataItem")) > 0      # (a list may have one song; without accessibility there are none at all)
    except Exception:
        return False


def readable(wait=0):
    """The window as it is, when its rows can be read (a page still loading gets `wait` seconds). Nothing is started or closed."""
    end = time.time() + wait
    while True:
        mw = main_window()
        ok = bool(mw) and _has_tree(mw[0])
        if ok or time.time() >= end:
            break
        time.sleep(0.4)
    if not mw:
        raise UiError("Spotify's window is not open", hint="`open` shows it")
    if not ok:
        raise UiError("the rows of Spotify's page cannot be read as it runs now", hint="`a11y` starts it again so that they can (the music stops for a moment: say so first), or no list is open, or Spotify is not in English")
    return mw


def _switched_on():
    """Was Spotify started with accessibility on?"""
    for p in psutil.process_iter(["name", "cmdline"]):
        if (p.info["name"] or "").lower() == "spotify.exe" and FLAG in (p.info["cmdline"] or []):
            return True
    return False


def ensure_a11y(show):
    """The window with a readable page. Relaunches Spotify with accessibility on if it is off (music stops for a moment).
    show(): opens a page that has rows. A window that is closed, or a page without rows, is no reason to start it again."""
    mw = main_window()
    if mw and _has_tree(mw[0]):
        return mw
    show()
    try:
        return readable(wait=5)
    except UiError:
        if _switched_on():
            raise UiError("Spotify runs with accessibility on, but its page shows no rows: it was not started again", hint="is it signed in, and are there songs on the page?")
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == "spotify.exe":
            try:
                p.kill()
            except Exception:
                pass
    time.sleep(2)
    _launch_with_flag()
    end, shown = time.time() + 25, False
    while time.time() < end:
        time.sleep(1.5)
        mw = main_window()
        if mw and not shown:                                # (it opens on its home page, which has no rows)
            show()
            shown = True
        if mw and _has_tree(mw[0]):
            return mw
    raise UiError("Spotify's page could not be read even with accessibility on", hint="is Spotify signed in and showing its main window?")


def _front(h):
    import win32api
    import win32gui
    import win32process
    if win32gui.IsIconic(h):
        win32gui.ShowWindow(h, 9)
    fg = win32gui.GetForegroundWindow()
    t1 = win32process.GetWindowThreadProcessId(fg)[0]
    t2 = win32api.GetCurrentThreadId()
    ctypes.windll.user32.AttachThreadInput(t1, t2, True)
    win32api.keybd_event(0x12, 0, 0, 0)
    win32api.keybd_event(0x12, 0, 2, 0)
    try:
        win32gui.SetForegroundWindow(h)
    finally:
        ctypes.windll.user32.AttachThreadInput(t1, t2, False)
    time.sleep(0.4)
    return win32gui.GetForegroundWindow() == h


ROW = re.compile(r"^(\d+) Play (.+)$", re.S)


def _title_and_artist(rest):
    """"Stand by Me by Ben E. King Stand by Me ...": the title is said again after the artist, which tells its own "by" from the other."""
    cuts = [m.start() for m in re.finditer(" by ", rest)]
    for i in reversed(cuts):
        title, after = rest[:i], rest[i + 4:]
        if title and " " + title in after:
            return title.strip(), after.split(" " + title)[0].strip()
    title, _, after = rest.partition(" by ")
    return (title or rest).strip(), after.strip()


def _grid(win):
    """The big track list on the current page: the DataGrid holding rows that start with 'N Play'."""
    best = None
    for g in win.descendants(control_type="DataGrid"):
        r = g.rectangle()
        if r.width() > 400 and r.height() > 150:
            if best is None or r.height() > best[1]:
                best = (g, r.height())
    return best[0] if best else None


def rows(win):
    """Visible track rows: [{n, title, artist, _el}], plus the list's name."""
    g = _grid(win)
    if g is None:
        return "", []
    top = win.rectangle().top
    out = []
    for el in g.children():
        t = el.window_text()
        m = ROW.match(t or "")
        if not m:
            continue
        rc = el.rectangle()
        if rc.height() <= 0 or rc.bottom <= top:
            continue
        title, artist = _title_and_artist(m.group(2))
        out.append({"n": int(m.group(1)), "title": title, "artist": artist,
                    "_el": el, "_rect": rc})
    return g.window_text(), out


def _plain(t):
    return re.sub(r"\W+", "", str(t or "")).casefold()


def _scroll_to(win, h, n, tries=40):
    """Bring row n into view with the mouse wheel over the list (rows are drawn only while visible)."""
    import win32api
    import win32con
    import win32gui
    seen, still = None, 0
    for _ in range(tries):
        name, rs = rows(win)
        nums = [x["n"] for x in rs]
        still = still + 1 if nums == seen else 0
        seen = nums
        if still >= 3 and nums and n not in nums:            # (three turns of the wheel and the same rows: this is the end)
            raise UiError(f"this list has no row {n}: it ends at {max(nums)}" if n > max(nums) else f"could not scroll to row {n}", hint="its number, from the list")
        if n in nums:
            return name, rs
        if not nums:
            raise UiError("no track list on this page", hint="open a playlist, album or Liked Songs first (open <uri>)")
        down = n > max(nums)
        wr = win.rectangle()
        x, y = (wr.left + wr.right) // 2 - 150, (wr.top + wr.bottom) // 2
        _front(h)
        win32api.SetCursorPos((x, y))
        gap = abs(n - (max(nums) if down else min(nums)))
        clicks = max(2, min(12, gap // 2 + 1))
        win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, (-120 if down else 120) * clicks, 0)
        time.sleep(0.5)
    raise UiError(f"could not scroll to row {n}", hint="the list may be shorter than that")


def looks():
    """The name of the list on the page and its first rows, to see when the page changes. None if it cannot be read."""
    try:
        mw = main_window()
        name, rs = rows(mw[0]) if mw else ("", [])
    except Exception:
        return None
    return [name, [r["title"] for r in rs[:6]]] if rs else None


def play_row(n, want=None):
    """Double-click row n (on the empty left edge of the row, so no link is hit); the song starts inside this list.
    Rows that cannot be read are an error here, never a reason to close Spotify: they are listening to it.
    want: the title that row must have (else the page still shows another list). The pointer and their window come back."""
    import win32api
    import win32gui
    win, h = readable(wait=3)
    old, old_fg = win32api.GetCursorPos(), win32gui.GetForegroundWindow()
    try:
        return _play_row(win, h, n, want)
    finally:
        try:
            win32api.SetCursorPos(old)
            if old_fg and old_fg != h and win32gui.GetForegroundWindow() == h:
                _front(old_fg)
        except Exception:
            pass


def _play_row(win, h, n, want):
    import win32api
    name, rs = _scroll_to(win, h, n)
    row = next(x for x in rs if x["n"] == n)
    rc = row["_rect"]
    wr = win.rectangle()
    if rc.top < wr.top + 120 or rc.bottom > wr.bottom - 100:  # under the sticky header or the player bar
        win32api.SetCursorPos(((wr.left + wr.right) // 2 - 150, (wr.top + wr.bottom) // 2))
        import win32con
        win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, -120 if rc.top < wr.top + 120 else 120, 0)
        time.sleep(0.5)
        name, rs = rows(win)
        row = next((x for x in rs if x["n"] == n), None)
        if row is None:
            raise UiError(f"row {n} scrolled out of view", hint="try again")
        rc = row["_rect"]
    if want and not (_plain(row["title"]).startswith(_plain(want)[:12]) or _plain(want).startswith(_plain(row["title"])[:12])):
        raise UiError(f"row {n} on the page is {row['title']}, not {want}: another list is still showing", hint="try again in a moment")
    if not _front(h):
        raise UiError("could not bring Spotify to the front to click", hint="is the screen locked?")
    row["_el"].double_click_input(coords=(8, rc.height() // 2))
    time.sleep(0.3)
    return {"list": name, "row": n, "title": row["title"], "artist": row["artist"]}
