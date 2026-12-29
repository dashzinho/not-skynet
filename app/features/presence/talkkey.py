"""The talk key: a key press that makes Assistant listen, for when the wake word will not do (noise, a video playing, a
quiet room at night). Settings: "talkKey": "ctrl+alt+j" (the default): any of ctrl, alt, shift, win plus one letter,
digit, space or F-key; "" turns it off. Run by the activity watcher (features/presence/activity.py), which is always there."""
import ctypes, re, threading
from ctypes import wintypes


def parse_key(spec):
    """'ctrl+alt+j' -> (modifiers, virtual key), or None."""
    mods, vk = 0, None
    for part in str(spec or "").lower().replace(" ", "").split("+"):
        if part in ("ctrl", "control"):
            mods |= 0x0002
        elif part == "alt":
            mods |= 0x0001
        elif part == "shift":
            mods |= 0x0004
        elif part in ("win", "windows"):
            mods |= 0x0008
        elif part == "space":
            vk = 0x20
        elif re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", part):
            vk = 0x6F + int(part[1:])
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif part:
            return None
    return (mods, vk) if vk and mods else None            # (a bare key would take that key away from every app)


def start(spec, pressed):
    """Register the key and call pressed() each time, on a thread of its own. Nothing happens for a key that is not
    valid or that another program already holds."""
    k = parse_key(spec)
    if not k:
        return False

    def run():
        try:
            u = ctypes.windll.user32
            if not u.RegisterHotKey(None, 1, k[0] | 0x4000, k[1]):     # MOD_NOREPEAT
                return
            msg = wintypes.MSG()
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312:                              # WM_HOTKEY
                    try:
                        pressed()
                    except Exception:
                        pass
        except Exception:
            pass
    threading.Thread(target=run, daemon=True).start()
    return True
