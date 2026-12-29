"""Opens Chrome on his main profile, so the Claude extension connects (with several profiles Chrome otherwise stops at
the profile picker, or opens another profile that has no extension, and browser tasks fail).
The main profile: "chrome_profile" in config/profile.json if set (the folder name, e.g. "Default", or the name shown
in Chrome, e.g. "Personal"), else the profile that has the Claude extension, else the last one used.
Hidden (--hidden, for his own browser tasks): when Chrome is not already running it starts just past the edge of the
screens, told to keep drawing although nobody sees it (otherwise screenshots and clicks stall), so his work never
appears on screen. When Chrome is already open its startup settings cannot change, so it opens there as usual.
Usage: chrome.py [URL] [--wait] [--hidden]   --wait: return once Chrome is up, so the extension can be used.
       chrome.py --show            bring a hidden Chrome window onto the screen (a login or a check needs him).
       chrome.py --which           print the profile it would use."""
import json, os, subprocess, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER_DATA = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "User Data")
CLAUDE_EXTENSION = "fcoeoabgfenejglbffodgkkbkcdhcgfn"


def exe():
    for p in (os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"), "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe")):
        if os.path.exists(p):
            return p
    return None


def profiles():
    """{folder: shown name} from Chrome's Local State."""
    try:
        ls = json.load(open(os.path.join(USER_DATA, "Local State"), encoding="utf-8"))
        return {k: v.get("name", k) for k, v in ls.get("profile", {}).get("info_cache", {}).items()}, ls.get("profile", {}).get("last_used")
    except (OSError, ValueError):
        return {}, None


def main_profile():
    found, last = profiles()
    try:
        want = str(json.load(open(P.data("profile.json"), encoding="utf-8-sig")).get("chrome_profile") or "").strip()
    except (OSError, ValueError):
        want = ""
    if want:
        for folder, name in found.items():
            if want.lower() in (folder.lower(), str(name).lower()):
                return folder
        if os.path.isdir(os.path.join(USER_DATA, want)):
            return want
    with_ext = [f for f in found if os.path.isdir(os.path.join(USER_DATA, f, "Extensions", CLAUDE_EXTENSION))]
    if len(with_ext) == 1:
        return with_ext[0]
    if last in found:
        return last
    return "Default"


def running():
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq chrome.exe", "/NH"], capture_output=True, text=True, creationflags=0x08000000)
    return "chrome.exe" in r.stdout.lower()


HIDDEN_FLAGS = ["--disable-backgrounding-occluded-windows", "--disable-features=CalculateNativeWinOcclusion", "--disable-renderer-backgrounding"]


def offscreen():
    """A spot just past the right edge of all the screens."""
    import ctypes
    u = ctypes.windll.user32
    vx, vy, vw = u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78)
    return vx + vw + 200, vy + 60


def chrome_windows():
    """[(hwnd, left, top, right, bottom)] of Chrome's visible top-level windows."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, cls, 64)
        t = ctypes.create_unicode_buffer(300)
        u.GetWindowTextW(h, t, 300)
        if cls.value == "Chrome_WidgetWin_1" and u.IsWindowVisible(h) and t.value.endswith("Google Chrome"):
            r = wintypes.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            out.append((h, r.left, r.top, r.right, r.bottom))
        return True
    u.EnumWindows(cb, 0)
    return out


def show_hidden():
    """Move Chrome windows that are off all the screens onto the main screen, in front."""
    import ctypes
    u = ctypes.windll.user32
    vx, vy, vw, vh = (u.GetSystemMetrics(i) for i in (76, 77, 78, 79))
    sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    n = 0
    for h, l, t, r, b in chrome_windows():
        if u.IsIconic(h):                       # minimized windows sit at -32000: they are his, not hidden ones
            continue
        if l >= vx + vw or r <= vx or t >= vy + vh or b <= vy:
            w, hh = min(r - l, sw - 80), min(b - t, sh - 80)
            u.SetWindowPos(h, 0, (sw - w) // 2, (sh - hh) // 2, w, hh, 0x0040)
            u.SetForegroundWindow(h)
            n += 1
    return f"Brought {n} Chrome window{'s' if n != 1 else ''} onto the screen." if n else "No hidden Chrome window."


def open_chrome(url=None, wait=False, hidden=False):
    path = exe()
    if not path:
        return "Chrome is not installed."
    prof = main_profile()
    was = running()
    extra = []
    if hidden and not was:
        x, y = offscreen()
        extra = HIDDEN_FLAGS + [f"--window-position={x},{y}", "--window-size=1366,900"]
    subprocess.Popen([path, f"--profile-directory={prof}"] + extra + ([url] if url else []), creationflags=0x08000000)
    if wait:
        for _ in range(20):                    # up to 10 s for it to start, then a moment for the extension
            time.sleep(0.5)
            if running():
                break
        time.sleep(1.5 if was else 4)
    name = profiles()[0].get(prof, prof)
    how = " hidden, off screen" if extra else " (it was already open, so it shows)" if hidden else ""
    return f"Chrome opened on the {name} profile{how}" + (f" at {url}" if url else "") + "."


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--which" in a:
        p = main_profile()
        print(f"{p} ({profiles()[0].get(p, p)})")
        sys.exit(0)
    if "--show" in a:
        print(show_hidden())
        sys.exit(0)
    url = next((x for x in a if not x.startswith("--")), None)
    print(open_chrome(url, "--wait" in a, "--hidden" in a))
