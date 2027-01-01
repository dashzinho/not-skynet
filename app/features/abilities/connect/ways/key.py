"""A service's own API, with a key the person copies. They copy it, and press Keep in a window of Windows that says which host it goes
to (app/core/memory/learn/ask.py: a press only counts from a hand). The key goes to that host and nowhere else: no redirect is
followed, no proxy is used, and it is blanked in everything that comes back."""
import base64
import ctypes
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from brain import ask

from . import TRIAL, Down

WHEN = "a service that gives its members a key (an API key, an access token): quick, and it can also send, with their yes."
WHAT = "a key of theirs, which goes to that address only and which you never see"
BUT = ". It is a key to the whole account, so you could also change things there, and never do without asking them first: say that too"
HAND = "the page with their keys opens if you know it; they copy the key and press Keep in the small window"
LEFT = "The key itself still works until they take it back on the service's own page."
takes = [("--auth", {"default": "", "help": "where the key goes: bearer (if nothing is said), header:NAME, header:NAME:WORD (a word before the key, as Token) or query:NAME"}), ("--get-key", {"default": "", "help": "the page where they make the key"})]
LIMIT = 2_000_000


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _clipboard(clear=False):
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.GetClipboardData.restype = k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    if not u.OpenClipboard(None):
        return ""
    try:
        if clear:
            u.EmptyClipboard()
            return ""
        h = u.GetClipboardData(13)
        at = k.GlobalLock(h) if h else None
        try:
            return ctypes.wstring_at(at) if at else ""
        finally:
            if at:
                k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def setup(c):
    if not re.fullmatch(r"bearer|(?:header|query):[A-Za-z][\w-]{0,40}|header:[A-Za-z][\w-]{0,40}:[A-Za-z]{1,20}", c.get("auth") or "bearer"):
        raise Down("refused", "auth is bearer, header:NAME, header:NAME:WORD or query:NAME")
    page, host = c.get("get_key") or "", urllib.parse.urlparse(c["at"]).netloc
    if page.startswith("https://") and not TRIAL:
        webbrowser.open(page)
    other = urllib.parse.urlparse(page).netloc
    note = f"\n\nThe page for making the key is on another site: {other}." if other and other.split(".")[-2:] != host.split(".")[-2:] else ""
    if TRIAL and os.environ.get("NOTSKYNET_CONNECT_TRIAL_KEY"):             # (a trial copy has no hand to press)
        c["key"] = os.environ["NOTSKYNET_CONNECT_TRIAL_KEY"]
        return
    for more in ("", "\n\nWhat was copied last is not a key. Copy the key, then press Keep."):
        yes = ask.yes("A key", host, f"Copy your key for {c['called']}, then press Keep here.\n\nIt is locked to your Windows account and sent to {host} only. No AI sees it." + note + more, "Keep the key that I copied")
        if not yes:
            raise Down("refused", "they did not hand over a key" if yes is False else "the window for the key could not be shown")
        key = _clipboard().strip()
        if re.fullmatch(r"[\x21-\x7e]{8,4000}", key):
            _clipboard(clear=True)
            c["key"] = key
            return
    raise Down("refused", "what they copied was not a key")


def _blank(c, text):
    k = c["key"]
    for x in (k, urllib.parse.quote(k, safe=""), urllib.parse.quote_plus(k), k.replace("/", "\\/"), base64.b64encode(k.encode()).decode().rstrip("=")):
        text = text.replace(x, "(the key)")
    return text


def _ask(c, method, url, body=None):
    if urllib.parse.urlparse(url)[:2] != urllib.parse.urlparse(c["at"])[:2]:
        raise Down("refused", "the key goes to its own host only")
    kind, name, word = ((c.get("auth") or "bearer") + "::").split(":")[:3]
    head = {"Accept": "application/json", "User-Agent": "assistant"}
    if kind == "query":
        url = url.split("#")[0] + ("&" if "?" in url else "?") + urllib.parse.urlencode({name: c["key"]})
    else:
        head[name or "Authorization"] = (f"{word} " if word else "" if name else "Bearer ") + c["key"]
    if body is not None:
        head["Content-Type"] = "application/json"
    for v in ("SSL_CERT_FILE", "SSL_CERT_DIR", "SSLKEYLOGFILE"):             # (each of them could have another program read along)
        os.environ.pop(v, None)
    way = urllib.request.build_opener(_Stay, urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with way.open(urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=head, method=method), timeout=25) as r:
            return _blank(c, r.read(LIMIT).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise Down("refused", f"the service does not accept the key ({e.code})") from None
        raise Down("no_answer", f"the service answered {e.code}: " + _blank(c, e.read(600).decode("utf-8", "replace"))) from None
    except Exception as e:
        raise Down("no_answer", f"the service did not answer ({type(e).__name__})") from None


def _at(x, path):
    for p in filter(None, str(path).split(".")):
        x = x.get(p) if isinstance(x, dict) else x[int(p)] if isinstance(x, list) and p.isdigit() and int(p) < len(x) else None
    return x


def get(c, url, rows=None, source=False):
    text = _ask(c, "GET", url)
    if rows:
        try:
            found = _at(json.loads(text), rows["each"])
        except ValueError:
            found = None
        if not isinstance(found, list):
            raise Down("changed", "the answer is not what it was taught to read: look at it and teach it anew")
        return {"rows": [{k: str(v if v is not None else "")[:400] for k, v in ((k, _at(r, p)) for k, p in rows["fields"].items())} for r in found[:50]]}
    return {"text": text[:12000]}


def send(c, method, url, body):
    return {"text": _ask(c, method, url, body)[:4000]}


def forget(c):
    pass
