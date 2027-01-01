"""A browser with no window and a profile of its own, there only as long as one look takes. The person signs in once, in an
ordinary window nobody drives. It has no way to click, type or send; the profile lies in the brain's locked part, and so does the
note of the port it is driven by."""
import json
import os
import shutil
import subprocess
import time
import urllib.parse

import appkit as K
import notskynet_paths as P
import sitekit as S

from . import TRIAL, Down

WHEN = "a site they sign in to, with no connector and no key to give: it reads, and cannot press anything. Not for a site that forgets them when the window closes, as most banks do"
WHAT = "a browser of your own that shows no window and can only read"
BUT = ". If it is a bank or another site that signs them out when the window closes, this does not work: tell them so now instead, and name another way (its own alerts by mail, the onboard-app skill)"
FAILED = ("Ask whether they had signed in before they closed it. If they had, this site forgets them: it cannot be read this way, so say that and do not offer it again "
          "(its own alerts by mail, or the onboard-app skill, may do). If they had not: ")
HAND = "a window opens where they sign in once, tick \"stay signed in\" if it is there, and close it"
takes = []
SIGN_IN = 600              # s they have to sign in and close the window
READY = """(() => { const asked = %s; const seen = (e) => e.getClientRects().length > 0, all = (s) => [...document.querySelectorAll(s)].filter(seen);
  if (all('input[type=password]').length) return { out: true };
  const mail = () => location.href.split("#")[0] !== asked.split("#")[0] && all('input[type=email],input[autocomplete~=username],input[autocomplete~=email]').length;
  const w = %s; if (!w && mail()) return { out: true }; if (!w) return { text: document.body ? document.body.innerText : '', busy: document.readyState !== 'complete' };
  const rows = all(w.each), one = (r, s) => { const last = /^last: */.test(s), [sel, at] = s.replace(/^last: */, '').split(/@(?=[\\w-]+$)/);
    const e = sel.trim() ? [...r.querySelectorAll(sel)].at(last ? -1 : 0) : r; return e ? String(at ? e.getAttribute(at) || '' : e.innerText).replace(/\\s+/g, ' ').trim().slice(0, 400) : ''; };
  if (!rows.length) return w.none && all(w.none).length ? { rows: [] } : mail() ? { out: true } : {};
  return { rows: rows.slice(0, 50).map((r) => Object.fromEntries(Object.entries(w.fields).map(([k, s]) => [k, one(r, s)]))) }; })()"""
LINKS = """[...document.links].filter((a) => a.host === location.host && a.innerText.trim() && a.getClientRects().length).slice(0, 60)
  .map((a) => a.innerText.replace(/\\s+/g, ' ').trim().slice(0, 60) + ' -> ' + a.getAttribute('href').slice(0, 160))"""
SOURCE = """(() => { const b = document.body.cloneNode(true); b.querySelectorAll('script,style,svg,noscript,template,iframe,input[type=hidden]').forEach((e) => e.remove());
  b.querySelectorAll('*').forEach((e) => [...e.attributes].forEach((a) => { if (!/^(class|id|role|href|title|name|email|data-[\\w-]+)$/.test(a.name) || /token|csrf|secret|session|auth/i.test(a.name + a.value)) e.removeAttribute(a.name); }));
  return b.innerHTML.replace(/<!--[^]*?-->/g, '').replace(/\\s+/g, ' ').slice(0, 20000); })()"""


class Hidden(S.Browser):
    def stop(self):
        """closed the way a person closes it, so that the sign-in is kept"""
        try:
            ws = S._WS(S._http(self.port, "/json/version")["webSocketDebuggerUrl"], timeout=5)
            try:
                S.Page(ws).call("Browser.close", timeout=5)
            finally:
                ws.close()
        except Exception:
            pass
        end = time.time() + 6
        while time.time() < end and self._alive(self.port):
            time.sleep(0.1)
        super().stop()                       # (still there: ended; else only its note goes)


def _profile(c):
    return os.path.join(P.BRAIN_SETS[0], "locked", "site-" + c["name"])


def _in_use(c):
    """Is the window for signing in still open? Chrome keeps this file to itself while a browser has the profile."""
    try:
        os.remove(os.path.join(_profile(c), "lockfile"))
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


def setup(c):
    exe = S.browser_exe()
    if not exe:
        raise Down("no_answer", "there is no browser here to sign in with (Chrome or Edge)")
    os.makedirs(_profile(c), exist_ok=True)
    if not _in_use(c):
        how = ["--headless=new", "--dump-dom"] if TRIAL else ["--new-window"]          # (a trial copy has nobody to close a window)
        subprocess.Popen([exe, f"--user-data-dir={_profile(c)}", "--no-first-run", "--no-default-browser-check", *how, c["at"]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.time() + (2 if TRIAL else 40)                # (a cold PC takes a while to open it: no window yet is not a window closed)
        while time.time() < end and not _in_use(c):
            time.sleep(0.2)
    end = time.time() + SIGN_IN
    while _in_use(c):
        if time.time() > end:
            raise Down("window_open", "the window for signing in is still open: they close it when they are signed in, then the same command once more")
        time.sleep(1)


def _same(host, home):
    a, b = (h.lower().removeprefix("www.") for h in (host, home))
    return a == b or a.endswith("." + b) or b.endswith("." + a) and "." in a


def get(c, url, rows=None, source=False):
    if not os.path.isdir(_profile(c)):
        raise Down("signed_out", "its sign-in is not here any more")
    with K._Lock("connect-" + c["name"], wait=60):                 # (two looks at once: the first would close the browser under the second)
        b = Hidden(profile=_profile(c), state=os.path.join(_profile(c), "port.json"), headless=True)
        if not b.running() and _in_use(c):
            raise Down("window_open", "the window for signing in is still open")
        try:
            b.start()
            tab = b.new_tab()
            page = S.Page(S._WS(tab["webSocketDebuggerUrl"]), tab)
            try:
                page.call("Page.enable", timeout=5)
                page.call("Browser.setDownloadBehavior", behavior="deny")
                page.call("Page.addScriptToEvaluateOnNewDocument", source="window.print = () => {}")
                return _read(c, page, url, rows, source)
            finally:
                page.close()
        finally:
            if b.port:
                b.stop()


def _read(c, page, url, rows, source):
    if (page.call("Page.navigate", url=url, timeout=25) or {}).get("errorText"):
        raise Down("no_answer", "the site did not answer")
    end, was, since, out, js = time.time() + 25, None, 0, 0, READY % (json.dumps(url), json.dumps(rows))
    while time.time() < end:
        time.sleep(0.5)
        try:
            at, got = page.eval("location.protocol === 'about:' ? '' : location.href"), page.eval(js) or {}
        except K.AppError:                   # (between two pages)
            continue
        if not at:
            continue
        if at.startswith("chrome-error:"):
            raise Down("no_answer", "the site did not answer")
        if got.get("out") or not _same(urllib.parse.urlparse(at).netloc, urllib.parse.urlparse(c["at"]).netloc):
            out = out or time.time()         # (some sites go by way of their sign-in page and come back by themselves)
            if time.time() - out > 3:
                raise Down("signed_out", f"they are not signed in there (it ended at {urllib.parse.urlparse(at).netloc})")
            continue
        out = 0
        if "rows" in got:
            if got["rows"] != was:
                was, since = got["rows"], time.time()
            elif got["rows"] or time.time() - since > 2:        # (a list is there when it stands still; an empty one may not be drawn yet)
                return {"rows": got["rows"]}
            continue
        text = got.get("text")
        if text != was or got.get("busy"):
            was, since = text, time.time()
        elif text and time.time() - since > 2:                  # (it has stopped growing)
            said = "\n".join(x.strip() for x in text.splitlines() if x.strip())[:12000]
            return {"text": said, "links": page.eval(LINKS) or [], **({"source": page.eval(SOURCE)} if source else {})}
    raise Down("changed" if rows else "no_answer", "what it was taught to look for is not on that page: look at the page and teach it anew" if rows else "the page stayed empty")


def forget(c):
    with K._Lock("connect-" + c["name"], wait=60):
        shutil.rmtree(_profile(c), ignore_errors=True)
