"""What must stay secret (the calendar's address), locked by Windows to this account (DPAPI): beside the settings, never in one
of them, in a log or on a page. A program that runs as this person could open it; another account, or a copy elsewhere, cannot."""
import ctypes
import os

from . import settings


def _path(name):
    return settings.folder() / "locked" / name


def _windows(data, lock):
    """The same bytes locked or opened by Windows, which shows nothing for it."""
    if os.name != "nt":
        raise OSError("this can only be kept on Windows")

    class Blob(ctypes.Structure):
        _fields_ = [("n", ctypes.c_uint32), ("at", ctypes.POINTER(ctypes.c_char))]
    given, got = Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char))), Blob()
    crypt, free = ctypes.WinDLL("crypt32"), ctypes.WinDLL("kernel32").LocalFree
    free.argtypes = [ctypes.c_void_p]
    if not (crypt.CryptProtectData if lock else crypt.CryptUnprotectData)(ctypes.byref(given), None, None, None, None, 1, ctypes.byref(got)):
        raise OSError("Windows could not lock it" if lock else "Windows could not open it")
    try:
        return ctypes.string_at(got.at, got.n)
    finally:
        free(got.at)


def put(name, text):
    data, path = _windows(text.encode("utf-8"), True), _path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix(".new")
    new.write_bytes(data)
    os.replace(new, path)


def get(name):
    """What is kept, or "" where nothing is."""
    try:
        return _windows(_path(name).read_bytes(), False).decode("utf-8")
    except FileNotFoundError:
        return ""


def drop(name):
    _path(name).unlink(missing_ok=True)
