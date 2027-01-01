"""sitekit: a website learnt like an app (app/features/abilities/apps). One small CLI per site, `<site>.py <command> [args]`, so a
request there is one call instead of a model step for every click (22 Nov 2026: a basket check took 33 browser steps,
each one re-reading the whole conversation).

How a site is driven: through a browser of Assistant's own (Chrome or Edge, with its own profile in <config>/browser),
spoken to directly over the DevTools protocol on this PC. No extension, no mouse, no screenshots; pages are read as
text and data, and acted on by script. His own browser and its sign-ins are never touched. The person signs in to a
site once in Assistant's browser (`show` brings it on screen); sitekit never types into a password field.

A site's CLI gets everything a learnt app's CLI has (appkit): one JSON answer, a timeout, a lock, a run log the
nightly review reads, and K.Confirm for anything that acts for him.

    import sitekit as S
    site = S.Site("shop", home="https://www.example.com", signed_in="!!document.querySelector('[data-account]')")
    cli = S.Cli(site, __file__)

    @cli.command("basket", "what is in the basket, with prices", safe=True, example=[])
    def basket(a):
        p = site.page("/cart")                        # opens it (or goes there) and waits for the page
        site.need_sign_in(p)                          # ok:false "sign in first" when he is not signed in
        return p.eval("[...document.querySelectorAll('.item')].map(e => ({name: e.querySelector('h3').innerText, price: e.querySelector('.price').innerText}))")

    if __name__ == "__main__":
        cli.run()

Page: goto(url), eval(js), text(limit), wait(js or selector), click(selector), fill(selector, text), exists(selector),
url, title. Built-in commands: commands, status, open, show, hide, text, shot."""
import base64, json, os, re, socket, struct, subprocess, time, urllib.parse, urllib.request
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import appkit as K        # noqa: E402

AppError, Confirm = K.AppError, K.Confirm
PROFILE = os.path.join(P.CONFIG, "browser")                  # his sign-ins in Assistant's own browser: his, kept
STATE_FILE = os.path.join(P.STATE, "run", "site-browser.json")
OFFSCREEN = "--window-position=-32000,-32000"
HIDDEN_FLAGS = ["--disable-backgrounding-occluded-windows", "--disable-features=CalculateNativeWinOcclusion", "--disable-renderer-backgrounding"]


# ---------------------------------------------------------------- a minimal WebSocket client (stdlib only)

class _WS:
    def __init__(self, url, timeout=15):
        u = urllib.parse.urlparse(url)
        self.s = socket.create_connection((u.hostname, u.port or 80), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {u.path or '/'} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            c = self.s.recv(4096)
            if not c:
                raise OSError("the browser closed the connection")
            head += c
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise OSError("the browser refused the connection")
        self.buf = head.split(b"\r\n\r\n", 1)[1]

    def send(self, text):
        data = text.encode("utf-8")
        mask = os.urandom(4)
        n = len(data)
        head = b"\x81" + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n))
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n):
        while len(self.buf) < n:
            c = self.s.recv(65536)
            if not c:
                raise OSError("the browser closed the connection")
            self.buf += c
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self, timeout=30):
        """The next text message (control frames answered, fragments joined)."""
        self.s.settimeout(timeout)
        parts = []
        while True:
            b1, b2 = self._read(2)
            op, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b2 & 0x80 else None
            data = self._read(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 8:
                raise OSError("the browser closed the connection")
            if op == 9:                                     # ping -> pong
                self.s.sendall(b"\x8a\x80" + os.urandom(4))
                continue
            if op in (0, 1, 2):
                parts.append(data)
                if b1 & 0x80:
                    return b"".join(parts).decode("utf-8", "replace")

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


# ---------------------------------------------------------------- the browser

def browser_exe():
    pf, pf86, la = os.environ.get("PROGRAMFILES", r"C:\Program Files"), os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"), os.environ.get("LOCALAPPDATA", "")
    for p in (os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"), os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(la, "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"), os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe")):
        if os.path.exists(p):
            return p
    return os.environ.get("NOTSKYNET_SITE_BROWSER") or None


def _http(port, path, method="GET", timeout=4):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace") or "null")


class Browser:
    """Assistant's own browser: started once, kept running (signed in), found again by every command."""

    def __init__(self, profile=None, state=None, headless=None):
        self.profile, self.state_file = profile or PROFILE, state or STATE_FILE
        self.headless = bool(os.environ.get("NOTSKYNET_SITE_HEADLESS")) if headless is None else headless
        self.port = None

    def _saved(self):
        try:
            with open(self.state_file, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _alive(self, port):
        try:
            # (Windows knocks on a closed door of its own for the whole time it is given: an open one answers at once)
            socket.create_connection(("127.0.0.1", port), 0.3).close()
            v = _http(port, "/json/version", timeout=1.5)
            return isinstance(v, dict) and "Browser" in v             # a browser answering, not some other local server
        except Exception:
            return False

    def running(self):
        """Is his browser up? Looked for by the port it was started on, and, when that note is lost or wrong, by the
        port the browser itself wrote into its profile folder (a second one cannot be started on the same profile)."""
        ports = [self._saved().get("port")]
        try:
            with open(os.path.join(self.profile, "DevToolsActivePort"), encoding="utf-8") as f:
                ports.append(int(f.readline().strip()))
        except (OSError, ValueError):
            pass
        for port in ports:
            if port and self._alive(port):
                if port != self._saved().get("port"):
                    os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
                    with open(self.state_file, "w", encoding="utf-8") as f:
                        json.dump({"port": port, "pid": None, "at": time.time()}, f)
                self.port = port
                return True
        return False

    def start(self, wait=45):
        if self.running():
            return self.port
        with K._Lock("site-browser"):                         # two sites starting at once: one starts it, the other finds it
            return self._start(wait)

    def _start(self, wait):
        if self.running():
            return self.port
        exe = browser_exe()
        if not exe:
            raise AppError("no browser to drive (Chrome or Edge)", "install Google Chrome or Microsoft Edge")
        os.makedirs(self.profile, exist_ok=True)
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        note = os.path.join(self.profile, "DevToolsActivePort")
        try:
            os.remove(note)                                   # a stale one from a browser that is gone
        except OSError:
            pass
        # the browser picks a free port itself and writes it into its profile folder: that note is how it is found
        # again, by this start and by any later command whose own note was lost
        args = [exe, "--remote-debugging-port=0", f"--user-data-dir={self.profile}", "--no-first-run", "--no-default-browser-check",
                "--disable-default-apps", "--remote-allow-origins=http://127.0.0.1", "--window-size=1366,900"]
        args += ["--headless=new"] if self.headless else HIDDEN_FLAGS + [OFFSCREEN]
        p = subprocess.Popen(args + ["about:blank"], creationflags=0x08000000 if os.name == "nt" else 0)
        t0 = time.time()
        while time.time() - t0 < wait:
            try:
                with open(note, encoding="utf-8") as f:
                    port = int(f.readline().strip())
                if self._alive(port):
                    with open(self.state_file, "w", encoding="utf-8") as f:
                        json.dump({"port": port, "pid": p.pid, "at": time.time()}, f)
                    self.port = port
                    return port
            except (OSError, ValueError):
                pass
            time.sleep(0.3)
        raise AppError("the browser did not start", "is another browser already using Assistant's profile folder?", code=3)

    def stop(self):
        pid = self._saved().get("pid")
        try:                                                  # only a browser: a number reused by another program is left alone
            import psutil
            if pid and not re.search(r"chrome|msedge", psutil.Process(pid).name(), re.I):
                pid = None
        except Exception:
            pid = None
        if pid:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, creationflags=0x08000000 if os.name == "nt" else 0)
        try:
            os.remove(self.state_file)
        except OSError:
            pass

    def tabs(self):
        return [t for t in (_http(self.port, "/json/list") or []) if t.get("type") == "page"]

    def close_tab(self, tab_id):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/close/{tab_id}", timeout=4).read()
        except Exception:
            pass

    def new_tab(self, url="about:blank"):
        return _http(self.port, "/json/new?" + urllib.parse.quote(url, safe=":/?&=%#"), method="PUT")

    def window(self, show):
        """Bring the browser window on screen (for him to sign in or look), or put it back out of sight."""
        tabs = self.tabs()
        if not tabs:
            return False
        ws = _WS(tabs[0]["webSocketDebuggerUrl"])
        try:
            page = Page(ws)
            wid = page.call("Browser.getWindowForTarget").get("windowId")
            page.call("Browser.setWindowBounds", windowId=wid, bounds={"windowState": "normal"})
            page.call("Browser.setWindowBounds", windowId=wid, bounds=({"left": 80, "top": 60, "width": 1366, "height": 900} if show else {"left": -32000, "top": -32000}))
            if show:
                page.call("Page.bringToFront")
        finally:
            ws.close()
        return True


# ---------------------------------------------------------------- a page

JS_READY = "document.readyState === 'complete' || document.readyState === 'interactive'"


class Page:
    def __init__(self, ws, info=None):
        self.ws, self.info, self.n = ws, info or {}, 0

    def call(self, method, timeout=30, **params):
        self.n += 1
        mid = self.n
        t0 = time.time()
        try:
            self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
            while time.time() - t0 < timeout:
                m = json.loads(self.ws.recv(timeout=max(1, timeout - (time.time() - t0))))
                if m.get("method") == "Page.javascriptDialogOpening":         # an alert or confirm would hold the page for ever
                    self.n += 1
                    self.ws.send(json.dumps({"id": self.n, "method": "Page.handleJavaScriptDialog", "params": {"accept": False}}))
                    continue
                if m.get("id") == mid:
                    if "error" in m:
                        raise AppError(f"the browser refused {method}: {str(m['error'].get('message'))[:160]}", code=1)
                    return m.get("result") or {}
        except (socket.timeout, TimeoutError):
            pass
        except OSError as e:
            raise AppError(f"the page's connection was lost ({str(e)[:80]})", "run the command again: it opens a fresh tab", code=3)
        raise AppError(f"the page did not answer in time ({method})", "it may be stuck (a dialog, an endless script, a server that never answers); run the command again: it opens a fresh tab", code=3)

    def eval(self, js, timeout=20):
        """The value of a script in the page (JSON-able); a promise is awaited. A script error is an AppError."""
        r = self.call("Runtime.evaluate", timeout=timeout, expression=js, returnByValue=True, awaitPromise=True, userGesture=True)
        if r.get("exceptionDetails"):
            d = r["exceptionDetails"]
            raise AppError("the page's script failed: " + str((d.get("exception") or {}).get("description") or d.get("text"))[:200],
                           "the site may have changed: read the page (`text`) and repair this command", code=1)
        return (r.get("result") or {}).get("value")

    @property
    def url(self):
        return self.eval("location.href")

    @property
    def title(self):
        return self.eval("document.title")

    def wait(self, what, timeout=12, every=0.25, name=None):
        """Until a script is true, or a CSS selector matches. An AppError that says what is there otherwise."""
        # either: tried as a script (a selector is not valid script and simply fails), then as a selector
        js = ("(() => { let v = false; try { v = !!(0, eval)(%s); } catch (e) {} if (v) return true;"
              " try { return !!document.querySelector(%s); } catch (e) { return false; } })()" % (json.dumps(what), json.dumps(what)))
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if self.eval(js):
                    return True
            except AppError:
                pass
            time.sleep(every)
        raise AppError(f"{name or what} did not appear", "the site may have changed, or he is not signed in", seen=self.seen(), code=1)

    def goto(self, url, timeout=25, settle=0.4):
        self.call("Page.navigate", url=url, timeout=timeout)
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if self.eval(JS_READY + " && location.href !== 'about:blank'"):
                    break
            except AppError:
                pass
            time.sleep(0.2)
        time.sleep(settle)
        return self

    def text(self, limit=6000, selector=None):
        t = self.eval(f"(document.querySelector({json.dumps(selector)}) || document.body).innerText" if selector else "document.body ? document.body.innerText : ''") or ""
        t = "\n".join(l.strip() for l in str(t).splitlines() if l.strip())
        return t[:limit]

    def exists(self, selector):
        return bool(self.eval(f"!!document.querySelector({json.dumps(selector)})"))

    def seen(self, limit=25):
        """What the page offers (headings, buttons, links, fields): for the answer when something is not found."""
        return self.eval("[...document.querySelectorAll('h1,h2,button,a[href],input,select,textarea,[role=button]')].filter(e => e.offsetParent !== null).slice(0, %d)"
                         ".map(e => (e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + ' ' + (e.innerText || e.value || e.placeholder || e.getAttribute('aria-label') || '').trim().slice(0, 50)).trim())" % limit) or []

    def click(self, selector, timeout=8):
        self.wait(selector, timeout=timeout)
        self.eval(f"(() => {{ const e = document.querySelector({json.dumps(selector)}); e.scrollIntoView({{block: 'center'}}); e.click(); return true; }})()")

    def fill(self, selector, text, timeout=8):
        """Type into a field the way the page expects (its own events fire). Never into a password field: signing in is his."""
        self.wait(selector, timeout=timeout)
        # a password box by any sign of one: its type, what it is called, how the browser is told to fill it, or how it hides what is typed
        kind = self.eval("(() => { const e = document.querySelector(%s), s = getComputedStyle(e);"
                         " const said = [e.type, e.name, e.id, e.autocomplete, e.getAttribute('aria-label'), e.placeholder].join(' ').toLowerCase();"
                         " return /pass(?:word|wd|phrase)?\\b|pwd|\\bpin\\b|one-time-code|cc-(?:number|csc)/.test(said) || (s.webkitTextSecurity && s.webkitTextSecurity !== 'none') ? 'password' : 'text'; })()" % json.dumps(selector))
        if kind == "password":
            raise AppError("that is a password field", "signing in is theirs: run `show`, ask them to sign in, then try again", code=1)
        self.eval("(() => { const e = document.querySelector(%s); e.focus(); const set = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), 'value');"
                  " if (set && set.set) set.set.call(e, %s); else e.value = %s; e.dispatchEvent(new Event('input', {bubbles: true}));"
                  " e.dispatchEvent(new Event('change', {bubbles: true})); return true; })()" % (json.dumps(selector), json.dumps(text), json.dumps(text)))

    def shot(self, path):
        data = self.call("Page.captureScreenshot", format="png").get("data")
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))
        return path

    def close(self):
        self.ws.close()


# ---------------------------------------------------------------- a site

def app_page(port, url_has=None, title_has=None):
    """The page of a desktop app that is built on a browser engine (Electron, WebView2, CEF) and runs with its
    DevTools port open (it was started with --remote-debugging-port=<port>): a Page like a site's, so the app's content
    is read as data and acted on by script (`p.eval(...)`, promises awaited), with the app behind his windows. The
    first page whose address (and title) holds the words given; None if nothing answers on that port or no page matches.
    Learnt with TradingView Desktop (23 Nov 2026): its own tool could not await a script's answer, so a price asked
    for another symbol came back as the chart's own."""
    try:
        tabs = _http(port, "/json", timeout=2) or []
    except (OSError, ValueError):
        return None
    for t in tabs:
        if t.get("type") != "page" or not t.get("webSocketDebuggerUrl"):
            continue
        if (url_has and url_has not in (t.get("url") or "")) or (title_has and title_has not in (t.get("title") or "")):
            continue
        try:
            return Page(_WS(t["webSocketDebuggerUrl"], timeout=5), t)
        except OSError:
            continue
    return None


class Site:
    """A learnt website. `home` is where it lives; `signed_in` a script that is true when he is signed in (optional)."""

    def __init__(self, name, home, signed_in=None, browser=None):
        self.name, self.home, self.signed_in = name, home.rstrip("/"), signed_in
        self.browser = browser or Browser()
        self.selectors_file, self._run, self._page = None, None, None
        self.process = None

    # --- what appkit's Cli asks of an app ---
    def selectors(self):
        return {}

    def window(self, launch=True, timeout=None):
        if not self.browser.running():
            if not launch:
                return None
            self.browser.start()
        return self.browser

    def running(self):
        return self.browser.running()

    # --- pages ---
    def _tabs_file(self):
        return os.path.join(os.path.dirname(self.browser.state_file), "site-tabs.json")

    def _attach(self):
        """This site's own tab: the one it used last (remembered by its id, wherever it has since been led: a redirect to
        another host is still its tab), else a new one. Never a tab another site may be using. A tab that does not
        answer (a dialog, an endless script, a page that never loads) is closed and replaced."""
        with K._Lock("site-browser"):
            try:
                with open(self._tabs_file(), encoding="utf-8") as f:
                    mine = json.load(f)
            except (OSError, ValueError):
                mine = {}
            tabs = {t.get("id"): t for t in self.browser.tabs()}
            tab = tabs.get(mine.get(self.name))
            page = None
            if tab:
                try:
                    page = Page(_WS(tab["webSocketDebuggerUrl"], timeout=5), tab)
                    page.call("Runtime.evaluate", timeout=4, expression="1")
                except Exception:
                    page = None
                    self.browser.close_tab(tab["id"])
            if page is None:
                tab = self.browser.new_tab()
                page = Page(_WS(tab["webSocketDebuggerUrl"]), tab)
                mine[self.name] = tab.get("id")
                mine = {k: v for k, v in mine.items() if v in tabs or v == tab.get("id")}
                os.makedirs(os.path.dirname(self._tabs_file()), exist_ok=True)
                with open(self._tabs_file(), "w", encoding="utf-8") as f:
                    json.dump(mine, f)
            page.call("Page.enable", timeout=5)
            return page

    def page(self, path=None, reuse=True):
        """A page of this site: its own tab, gone to `path` (a path on the site or a full URL)."""
        self.window()
        if self._page is None:
            self._page = self._attach()
        p = self._page
        if path is not None:
            url = path if "://" in path else self.home + (path if path.startswith("/") else "/" + path)
            p.goto(url)
        elif p.url in ("about:blank", "", None):
            p.goto(self.home)
        return p

    def is_signed_in(self, page=None):
        if not self.signed_in:
            return None
        try:
            return bool((page or self.page()).eval(self.signed_in))
        except AppError:
            return False

    def need_sign_in(self, page=None):
        if self.signed_in and not self.is_signed_in(page):
            raise AppError(f"not signed in to {self.name}", f"run `show`, ask them to sign in to {self.name} in the window that appears, then run this again", code=1)


class Cli(K.Cli):
    """A learnt site's command line: appkit's (one JSON answer, timeout, lock, run log) with the built-ins a site needs:
    commands, status, open, show (bring the browser on screen, for his sign-in), hide, text, controls, shot."""

    def _builtins(self):
        site = self.app

        @self.command("commands", "every command, its arguments and whether it is read-only", safe=True, launch=False, example=[])
        def _commands(a):
            return [{"name": n, "help": c["help"], "args": [x[0] for x in c["args"]], "safe": c["safe"],
                     **({"example": c["example"]} if c["example"] is not None else {})} for n, c in self.cmds.items()]

        @self.command("status", "is Assistant's browser running, and is he signed in to the site", safe=True, launch=False, example=[])
        def _status(a):
            up = site.running()
            return {"running": up, "site": site.home, **({"signed_in": site.is_signed_in()} if up and site.signed_in else {})}

        @self.command("open", "start Assistant's browser if needed and go to the site", launch=True)
        def _open(a):
            p = site.page()
            return {"url": p.url, "title": p.title, **({"signed_in": site.is_signed_in(p)} if site.signed_in else {})}

        @self.command("show", "bring Assistant's browser on screen at the site (for him to sign in or to look)", launch=True)
        def _show(a):
            p = site.page()
            site.browser.window(True)
            return {"shown": True, "url": p.url}

        @self.command("hide", "put Assistant's browser back out of sight", launch=False)
        def _hide(a):
            return {"hidden": bool(site.running() and site.browser.window(False))}

        @self.command("text", "the text of the site's open page (to see what is there, or to repair a command)", safe=True, launch=True,
                      args=[("--path", {"help": "go there first (a path on the site)"}), ("--limit", {"type": int, "default": 3000})], example=["--limit", "300"])
        def _text(a):
            p = site.page(a.path) if a.path else site.page()
            return {"url": p.url, "title": p.title, "text": p.text(a.limit), "offers": p.seen(15)}

        @self.command("controls", "what the open page lets a person do (its buttons, links, fields): for the feature map", safe=True, launch=True,
                      args=[("--path", {"help": "go there first (a path on the site)"}), ("--max", {"type": int, "default": 400})], example=["--max", "30"])
        def _controls(a):
            p = site.page(a.path) if a.path else site.page()
            got = p.eval("(() => { const seen = new Set(), out = [];"
                         " for (const e of document.querySelectorAll('button,a[href],input,select,textarea,[role=button],[role=tab],[role=menuitem],[role=link],[role=switch],[role=checkbox]')) {"
                         "  if (e.offsetParent === null || e.type === 'hidden') continue;"
                         "  const tag = e.tagName.toLowerCase(), role = e.getAttribute('role');"
                         "  const type = role || (tag === 'a' ? 'link' : tag === 'input' ? (e.type || 'text') : tag);"
                         "  const name = (e.getAttribute('aria-label') || e.innerText || e.placeholder || e.name || e.title || '').replace(/\\s+/g, ' ').trim();"
                         "  if (!name || (type === 'link' && name.length > 40)) continue;"
                         "  const key = type + '|' + name.toLowerCase().replace(/\\d+/g, '#'); if (seen.has(key)) continue; seen.add(key);"
                         "  out.push({type, name: name.slice(0, 60)}); if (out.length >= %d) break; }"
                         " return out; })()" % a.max) or []
            return {"url": p.url, "title": p.title, "controls": got}

        @self.command("shot", "a picture of the site's open page (path); Read it to see it", launch=True)
        def _shot(a):
            d = os.path.join(K.LOGS, site.name)
            os.makedirs(d, exist_ok=True)
            return {"path": site.page().shot(os.path.join(d, "shot.png")).replace(os.sep, "/")}
