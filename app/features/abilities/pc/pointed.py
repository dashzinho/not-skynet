"""What "this" and "that" mean: what is in front of them right now. The window they are in, the text they have
selected, the field the cursor is in, what is under the mouse, the files selected in a folder window, a browser's
address. Text only, a few hundred milliseconds, no picture.

    pointed.py                 print it
    pointed.py --json          the same as one JSON object
    pointed.py --copy          when the app does not tell what is selected, ask it with a silent copy (the clipboard is
                            put back as it was). Never in a terminal (Ctrl+C stops what runs there).
    pointed.py --full          the selected text whole (otherwise cut at 1,500 characters; the whole of it is in the file named)

Never read: a password field (not its value, not what is selected in it), a private browser window, a password
manager. Those are named as "private" and nothing else."""
import ctypes, json, os, re, sys, time
from ctypes import wintypes

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
u32.GetForegroundWindow.restype = wintypes.HWND
CUT = 1500
STAGE = "Assistant stage"                        # the title of his own screen (app/features/screen/stage.pyw)
TERMINALS = {"windowsterminal.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "conhost.exe", "mintty.exe", "alacritty.exe",
             "wezterm-gui.exe", "openconsole.exe", "wt.exe", "putty.exe", "kitty.exe", "bash.exe", "ubuntu.exe", "wsl.exe",
             "warp.exe", "tabby.exe", "hyper.exe", "termius.exe", "mobaxterm.exe", "securecrt.exe"}
NO_COPY = TERMINALS | {"code.exe", "cursor.exe", "devenv.exe", "pycharm64.exe", "idea64.exe", "sublime_text.exe",   # no selection: Ctrl+C copies the whole line
                       "pythonw.exe", "python.exe"}
BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe", "arc.exe"}
PRIVATE_TITLE = re.compile(r"\b(?:inprivate|incognito|private browsing|private window)\b", re.I)
PRIVATE_APPS = {"1password.exe", "bitwarden.exe", "keepass.exe", "keepassxc.exe", "lastpass.exe", "dashlane.exe", "enpass.exe",
                "nordpass.exe", "protonpass.exe", "credentialuibroker.exe", "lockapp.exe", "consent.exe"}


def proc_of(hwnd):
    pid = wintypes.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520); n = wintypes.DWORD(520)
        return os.path.basename(buf.value).lower() if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k32.CloseHandle(h)


def title_of(hwnd):
    b = ctypes.create_unicode_buffer(400)
    u32.GetWindowTextW(hwnd, b, 400)
    return b.value


def is_private(app, title):
    return app in PRIVATE_APPS or bool(PRIVATE_TITLE.search(title or ""))


def docked():
    """The apps docked on his own screen, topmost first (dock.py docked_now): [{hwnd, pid, proc, name}]. [] when there
    are none, or it cannot be told."""
    try:
        import dock
        return dock.docked_now()
    except Exception:
        return []


# ---------------- accessibility (UI Automation, through comtypes) ----------------
_UIA = None


def uia():
    """(automation object, the generated module) or (None, None) when this PC has none to give."""
    global _UIA
    if _UIA is None:
        try:
            import comtypes, comtypes.client
            comtypes.client.GetModule("UIAutomationCore.dll")
            from comtypes.gen import UIAutomationClient as U
            _UIA = (comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation), U)
        except Exception:
            _UIA = (None, None)
    return _UIA


CONTROL = {50000: "button", 50002: "checkbox", 50003: "combo box", 50004: "text field", 50005: "link", 50006: "picture", 50007: "list item",
           50008: "list", 50009: "menu", 50011: "menu item", 50013: "radio button", 50018: "tab", 50019: "tab", 50020: "text", 50021: "toolbar",
           50023: "tree", 50024: "tree item", 50025: "item", 50026: "group", 50028: "table", 50029: "cell", 50030: "document", 50031: "button",
           50032: "window", 50033: "pane", 50034: "header", 50035: "header", 50036: "table"}


def is_password(el):
    try:
        return bool(el.CurrentIsPassword)
    except Exception:
        return False


def describe(el, U, value=True):
    """A short line for one element: its kind, its name, and (for a field) what is in it."""
    try:
        kind = CONTROL.get(el.CurrentControlType, "element")
        name = (el.CurrentName or "").strip().replace("\r", " ").replace("\n", " ")
    except Exception:
        return None
    if is_password(el):
        return {"kind": "password field", "name": name[:80], "private": True}
    out = {"kind": kind, "name": name[:200]}
    if value and kind in ("text field", "combo box", "document", "cell"):
        try:
            vp = el.GetCurrentPattern(10002)                 # ValuePattern
            if vp:
                v = vp.QueryInterface(U.IUIAutomationValuePattern).CurrentValue
                if v:
                    out["value"] = str(v)[:300]
        except Exception:
            pass
    return out


def selection_of(el, U):
    """The text selected in this element, through its text pattern. '' when it has none or says nothing."""
    try:
        tp = el.GetCurrentPattern(10014)                     # TextPattern
        if not tp:
            return ""
        rs = tp.QueryInterface(U.IUIAutomationTextPattern).GetSelection()
        parts = []
        for i in range(rs.Length):
            parts.append(rs.GetElement(i).GetText(20000))
        return "".join(parts)
    except Exception:
        return ""


def edit_selection(el):
    """A plain Windows text box tells its selection only the old way (EM_GETSEL)."""
    try:
        h = el.CurrentNativeWindowHandle
        if not h or "edit" not in (el.CurrentClassName or "").lower():
            return ""
        s, e = wintypes.DWORD(), wintypes.DWORD()
        u32.SendMessageW(wintypes.HWND(h), 0xB0, ctypes.byref(s), ctypes.byref(e))
        if e.value <= s.value:
            return ""
        n = u32.SendMessageW(wintypes.HWND(h), 0x0E, 0, 0)          # WM_GETTEXTLENGTH
        buf = ctypes.create_unicode_buffer(n + 1)
        u32.SendMessageW(wintypes.HWND(h), 0x0D, n + 1, buf)        # WM_GETTEXT
        return buf.value[s.value:e.value]
    except Exception:
        return ""


def selected_text(a, U, focused):
    """From the focused element, then from the elements above it (a paragraph inside a document)."""
    el, walker = focused, None
    for _ in range(6):
        if el is None:
            break
        if is_password(el):
            return None                                      # private: not read
        s = selection_of(el, U) or (edit_selection(el) if el is focused else "")
        if s.strip():
            return s
        try:
            walker = walker or a.ControlViewWalker
            el = walker.GetParentElement(el)
        except Exception:
            break
    return ""


def browser_url(a, U, hwnd):
    """The address in a browser's bar: the field named for it, found by its name (never typed into, never focused)."""
    try:
        root = a.ElementFromHandle(hwnd)
        cond = a.CreatePropertyCondition(30003, 50004)       # ControlType == Edit
        found = root.FindAll(4, cond)                        # descendants
        for i in range(min(found.Length, 12)):
            e = found.GetElement(i)
            n = (e.CurrentName or "").lower()
            if "address" in n or "search or enter" in n or "search with" in n:
                v = e.GetCurrentPattern(10002).QueryInterface(U.IUIAutomationValuePattern).CurrentValue
                if v:
                    return str(v)[:300]
    except Exception:
        pass
    return ""


# ---------------- the files selected in a folder window ----------------
def explorer_selection(hwnd):
    try:
        import win32com.client
        for w in win32com.client.Dispatch("Shell.Application").Windows():
            try:
                if int(w.HWND) != int(hwnd or 0):
                    continue
                items = [str(i.Path) for i in w.Document.SelectedItems()]
                return {"folder": str(w.Document.Folder.Self.Path), "selected": items[:30], "count": len(items)}
            except Exception:
                continue
    except Exception:
        pass
    return None


# ---------------- asking the app with a copy ----------------
def clip_seq():
    return u32.GetClipboardSequenceNumber()


def by_copy(hwnd):
    """Ctrl+C into the clipboard, read it, put the clipboard back. Only text is kept and put back (a picture that was
    there is lost to this, so it is not tried when the clipboard holds no text)."""
    try:
        import pyperclip
    except ImportError:
        return ""
    try:
        before = pyperclip.paste()
    except Exception:
        return ""
    if not u32.IsClipboardFormatAvailable(13) and u32.CountClipboardFormats():   # something that is not text: left alone
        return ""
    if u32.GetForegroundWindow() != hwnd:
        return ""
    seq = clip_seq()
    KEYUP = 2
    for vk in (0x12, 0x10, 0x5B):                            # a held Alt, Shift or Win would turn it into something else
        if u32.GetAsyncKeyState(vk) & 0x8000:
            return ""
    u32.keybd_event(0x11, 0, 0, 0); u32.keybd_event(0x43, 0, 0, 0)
    u32.keybd_event(0x43, 0, KEYUP, 0); u32.keybd_event(0x11, 0, KEYUP, 0)
    try:        # (his own copy keys are not them taking the keyboard back: hands.py)
        import hands
        hands.mine()
    except Exception:
        pass
    got = ""
    for _ in range(12):
        time.sleep(0.025)
        if clip_seq() != seq:
            try:
                got = pyperclip.paste()
            except Exception:
                got = ""
            break
    if clip_seq() != seq:
        try:
            pyperclip.copy(before)
        except Exception:
            pass
    return got


# ---------------- all of it ----------------
def gather(copy=False):
    hwnd = u32.GetForegroundWindow()
    app, title = proc_of(hwnd), title_of(hwnd)
    on = docked() if title == STAGE else []
    if on:                                                      # 25 Dec 2026: with an app docked on his screen, "this" got no answer: it is that app
        hwnd = on[0]["hwnd"]
        app, title = proc_of(hwnd), title_of(hwnd)
    out = {"app": app, "title": title[:200]}
    if is_private(app, title):
        return {"app": app, "private": True}
    if on:
        out["docked"] = [str(d.get("name") or "") for d in on]
    elif title == STAGE or (app in ("pythonw.exe", "python.exe") and "assistant" in title.lower()):
        out["assistant"] = True                                 # his own screen is in front: "this" is his own page
        return out
    a, U = uia()
    focused = None
    if a is not None and not on:                                # (docked: the keyboard is in his own page, not in that app)
        try:
            focused = a.GetFocusedElement()
        except Exception:
            focused = None
    sel = ""
    if focused is not None:
        f = describe(focused, U)
        if f and (f.get("name") or f.get("value") or f.get("private") or f["kind"] in ("text field", "document", "cell", "combo box")):
            out["focused"] = f
        sel = selected_text(a, U, focused)
        if sel is None:
            out["selected_private"] = True; sel = ""
    if not sel and copy and not on and app not in NO_COPY and not out.get("selected_private") and not (out.get("focused") or {}).get("private"):
        sel = by_copy(hwnd)
        if sel:
            out["by_copy"] = True
    if sel and sel.strip():
        out["selected"] = sel
    if app == "explorer.exe":
        ex = explorer_selection(hwnd)
        if ex:
            out["files"] = ex
    if app in BROWSERS and a is not None:
        url = browser_url(a, U, hwnd)
        if url:
            out["url"] = url
    if a is not None:
        try:
            pt = wintypes.POINT(); u32.GetCursorPos(ctypes.byref(pt))
            from comtypes.gen.UIAutomationClient import tagPOINT
            el = a.ElementFromPoint(tagPOINT(pt.x, pt.y))
            top = u32.GetAncestor(u32.WindowFromPoint(pt), 2)
            papp, ptitle = proc_of(top), title_of(top)
            if is_private(papp, ptitle):
                out["mouse"] = {"private": True}
            elif el is not None and not (on and ptitle == STAGE):
                d = describe(el, U)
                if d and (d.get("name") or d.get("value")):
                    if top != hwnd:
                        d["in"] = f"{papp} - {ptitle[:80]}"
                    out["mouse"] = d
        except Exception:
            pass
    return out


def lines(o, full=False):
    if o.get("private"):
        return [f"WINDOW: a private window ({o.get('app') or 'unknown'}): not read."]
    L = [f"WINDOW: {o.get('app')}" + (f" - {o['title']}" if o.get("title") else "")]
    if o.get("assistant"):
        L.append("That is your own screen: \"this\" is the page you are showing.")
        return L
    if o.get("docked"):
        L.append("It is docked on your own screen, which has the keyboard." + (f" Docked there too: {', '.join(o['docked'][1:])}." if o["docked"][1:] else ""))
    if o.get("url"):
        L.append(f"ADDRESS: {o['url']}")
    if o.get("selected"):
        s = o["selected"]
        shown = s if full or len(s) <= CUT else s[:CUT] + f" [... {len(s) - CUT} more characters" + (f"; all of it: {o['file']}" if o.get("file") else "") + "]"
        L.append(f"SELECTED TEXT ({len(s)} characters): {shown}")
    elif o.get("selected_private"):
        L.append("SELECTED TEXT: in a password field: not read.")
    elif o.get("docked"):
        L.append("SELECTED TEXT: cannot be told while your own screen has the keyboard")
    else:
        L.append("SELECTED TEXT: none" + ("" if o.get("copy_tried") else " that the app tells of"))
    if o.get("files"):
        f = o["files"]
        L.append(f"FOLDER: {f['folder']}")
        if f["selected"]:
            L.append(f"FILES SELECTED ({f['count']}): " + "; ".join(f["selected"]))
    if o.get("focused"):
        f = o["focused"]
        L.append("CURSOR IS IN: " + ("a password field (not read)" if f.get("private") else f"{f['kind']}" + (f" \"{f['name']}\"" if f.get("name") else "")
                 + (f", holding: {f['value']}" if f.get("value") and f.get("value") != o.get("selected") else "")))
    if o.get("mouse"):
        m = o["mouse"]
        L.append("UNDER THE MOUSE: " + ("a private window: not read" if m.get("private") else f"{m['kind']}" + (f" \"{m['name']}\"" if m.get("name") else "")
                 + (f", holding: {m['value']}" if m.get("value") else "") + (f" (in {m['in']})" if m.get("in") else "")))
    return L


def main(a):
    copy = "--copy" in a
    o = gather(copy)
    o["copy_tried"] = copy
    if o.get("selected") and len(o["selected"]) > CUT:
        try:
            f = P.data("work", "selection.txt")
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "w", encoding="utf-8").write(o["selected"])
            o["file"] = f.replace("\\", "/")
        except OSError:
            pass
    if "--json" in a:
        print(json.dumps(o, ensure_ascii=False))
    else:
        print("\n".join(lines(o, "--full" in a)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
