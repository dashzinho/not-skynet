"""The screen, for this computer only: the brain in light, what is open in it, and terminals.

    python app/features/screen/os/server.py [--open] [--while-open] [--home INSTANCE] [--brain PAGES] [--port N]

It serves the page and answers what the page asks about the brain; --open shows it in the browser. It needs no assistant,
and nothing here writes to the brain: what the brain may read is picked on the page, and the brain asks for the yes itself, in
a window of its own where only a hand can press it (app/core/memory/learn/ask.py). All the page can do is have that window opened. The terminals are a program of their own (terminals.js): this one starts it and tells
the page where it is. The assistant's window (../stage.pyw) finds a running one, or starts it, with client.py.

Only a page that was opened with the key gets an answer: another program, or another person on this computer, must not
read the brain or get at a terminal. Where it runs and the key are in the instance, state/screen.json."""
import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(APP / "core" / "engine" / "settings")]

import client  # noqa: E402

options = argparse.ArgumentParser()
options.add_argument("--home", help="the instance: settings, and where the assistant's app says it is")
options.add_argument("--brain", help="the folder of the brain's pages")
options.add_argument("--port", type=int, default=0)
options.add_argument("--while-open", action="store_true", help="end once no page has asked anything for a few minutes")
options.add_argument("--open", action="store_true", help="show it in the browser")
options = options.parse_args(None if __name__ == "__main__" else [])
OUTSIDE = dict(os.environ)              # what a terminal gets: nothing of this program
if options.home:
    os.environ["NOTSKYNET_HOME"] = options.home
import notskynet_paths as P  # noqa: E402
if options.brain or P.SHARED_HOME:
    os.environ["BRAIN_HOME"] = options.brain or P.SHARED_HOME
sys.path.insert(0, P.SHARED_CODE_SET or P.WIKI)
from brain.store import SOURCES  # noqa: E402  (what the brain may read by itself)
from reader import Brain, week  # noqa: E402

FILES = {"/" + name: (HERE / "web" / name, kind) for name, kind in {
    "look.css": "text/css", "base.js": "text/javascript", "light.js": "text/javascript", "grains.js": "text/javascript", "wind.js": "text/javascript",
    "windows.js": "text/javascript", "know.js": "text/javascript", "week.js": "text/javascript", "settings.js": "text/javascript", "terms.js": "text/javascript", "assistant.js": "text/javascript", "widths.mjs": "text/javascript", "app.js": "text/javascript"}.items()}
FILES["/writing.js"] = (APP / "features" / "writing" / "page.js", "text/javascript")          # (a feature of its own: its window is a part of this page)
FILES["/"] = (HERE / "web" / "index.html", "text/html")
FILES["/frame"] = (HERE / "web" / "frame.html", "text/html")
XTERM = APP / "node_modules" / "@xterm"
FILES |= {"/xterm.mjs": (XTERM / "xterm/lib/xterm.mjs", "text/javascript"), "/xterm.css": (XTERM / "xterm/css/xterm.css", "text/css"),
          "/addon-fit.mjs": (XTERM / "addon-fit/lib/addon-fit.mjs", "text/javascript")}
# Kept from the start: an update that is still being tried, or a page newer than this program, is never shown.
FILES = {name: (path.read_bytes() if path.exists() else None, kind) for name, (path, kind) in FILES.items()}
BUILT = client.built()
PLACES = Path(P.data("screen-places.json"))         # where each page lies on the globe, so that it lies there in every browser
HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
           "Cross-Origin-Resource-Policy": "same-origin",
           "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' ws://127.0.0.1:*; frame-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}
# What the assistant shows is written into a frame: its scripts run, but in an origin of nobody, without a way to this one.
FRAME = {**HEADERS, "Content-Security-Policy": "sandbox allow-scripts; frame-ancestors 'self'"}
QUIET = 18          # ten-second ticks without a question before --while-open ends: a hidden page still asks once a minute


def folders(pages):
    """Where a Claude can be opened: the projects folder, what is in it, and the folders that pages of the brain name."""
    base = Path(P.projects())
    found = {}

    def add(path, page=None):
        try:
            if path.is_absolute() and path.is_dir():
                one = found.setdefault(os.path.normcase(path.resolve()), {"path": str(path.resolve()), "name": path.name})
                if page:
                    one.setdefault("page", page)
        except (OSError, ValueError):       # a drive that is not there, or no path at all
            pass
    add(base)
    if base.is_dir():
        for path in sorted(base.iterdir(), key=lambda p: p.name.lower()):
            if not path.name.startswith((".", "_")):
                add(path)
    for page in pages.values():
        if re.match(r"[A-Za-z]:[\\/]", str(page.front.get("path"))):        # on this computer: asking for a network folder is a call to another
            add(Path(page.front["path"]), page.id)
    return list(found.values())


def told(*words, wait=None):
    """What a command of the brain's own program answers, as it gives it: one line of JSON."""
    code = P.SHARED_CODE_SET or P.WIKI
    done = subprocess.run([sys.executable, "-m", "brain", *words], cwd=code, env={**os.environ, "PYTHONPATH": code, "PYTHONUTF8": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=wait, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return json.loads(done.stdout.decode("utf-8").splitlines()[-1])


def here(folder):
    """A whole path on this computer: to look at one in the network would be a call to another."""
    return isinstance(folder, str) and len(folder) < 400 and bool(re.match(r"[A-Za-z]:[\\/]" if os.name == "nt" else "/", folder))


FAR = b'{"ok": false, "say": "A folder in the network cannot be chosen here."}'


class Terminals:
    """terminals.js, started when a page first asks for it, and again should it have ended."""

    def __init__(self):
        self.process, self.lock, self.open = None, threading.Lock(), 0

    def where(self, port):
        with self.lock:
            if not self.process or self.process.poll() is not None:
                self.start(port)
            return {"url": self.url, "token": self.token}

    def start(self, port):
        node = shutil.which("node")
        if not node or not (APP / "node_modules" / "node-pty").is_dir():
            raise OSError("The terminals need Node.js, and npm ci in the app folder.")
        self.token = secrets.token_hex(24)
        env = {**OUTSIDE, "NOTSKYNET_SCREEN": json.dumps({"token": self.token, "claude": str(P.settings().get("terminalClaude") or "").strip(),
               "assistant": P.ENDPOINT, "origins": [f"http://127.0.0.1:{port}", f"http://localhost:{port}"]})}
        process = subprocess.Popen([node, str(HERE / "terminals.js")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   env=env, cwd=HERE, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        first = process.stdout.readline().strip()
        if not first.isdigit():
            process.kill()
            raise OSError("The terminals did not start.")
        self.process, self.url = process, f"ws://127.0.0.1:{first}"
        threading.Thread(target=self.listen, args=(process,), daemon=True).start()

    def listen(self, process):
        for line in process.stdout:
            if line.startswith("open "):
                self.open = int(line[5:])
            else:                       # a Claude is at work: not the moment to end
                Handler.ticks = 0
        self.open = 0

    def stop(self):
        with self.lock:
            if self.process and self.process.poll() is None:
                self.process.stdin.close()
                try:
                    self.process.wait(3)
                except subprocess.TimeoutExpired:
                    self.process.kill()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    brain, lock, asking, ticks, terminals, key = Brain(), threading.Lock(), threading.Lock(), 0, Terminals(), ""

    def do_POST(self):
        """The page has the brain ask them something: the window it opens decides, and nothing that is sent here. Or it says
        where its pages lie now."""
        port, places = self.server.server_address[1], self.path == "/api/places"
        if self.path != "/api/ask" and not places:
            return self.answer(501)
        size = self.headers.get("Content-Length") or ""
        if self.headers.get("Origin") != f"http://{self.headers.get('Host')}" or self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}") \
                or self.headers.get("Content-Type") != "application/json" or not size.isdigit() or int(size) > (2_000_000 if places else 60000) or not self.opened(port):
            self.close_connection = True
            return self.answer(403, b"Not from here", "text/plain")
        Handler.ticks = 0
        try:
            what = json.loads(self.rfile.read(int(size)))
            if places:
                if not all(isinstance(what.get(k), dict) for k in ("pages", "groups")):
                    return self.answer(400)
                with self.lock:
                    PLACES.parent.mkdir(parents=True, exist_ok=True)
                    fresh = PLACES.with_suffix(".tmp")
                    fresh.write_text(json.dumps({**{k: what[k] for k in ("pages", "groups")}, **({"ball": 1} if what.get("ball") == 1 else {})}), encoding="utf-8")
                    os.replace(fresh, PLACES)
                return self.answer(204)
            turn, folders = what.get("turn"), what.get("folders") or []
            name = what.get("name") or "documents"
            if not isinstance(name, str) or name not in SOURCES or name != "documents" and (folders or turn == "folder"):
                return self.answer(400)
            if turn not in ("folder", "now", "once", "nightly", "off", "remove") or not isinstance(folders, list) or len(folders) > 100:
                return self.answer(400)
            if not all(map(here, folders)):
                return self.answer(400, FAR, "application/json")
            words = ["folder"] if turn == "folder" else [name, turn, *(["--old"] if what.get("old") is True else []), *(f"--folder={f}" for f in folders)]
        except (ValueError, AttributeError):
            return self.answer(400)
        except OSError:         # (only for places: they are kept the next time)
            return self.answer(503)
        if not Handler.asking.acquire(blocking=False):
            return self.answer(409, b'{"ok": false, "say": "The brain is asking you already: look for its small window."}', "application/json")
        try:
            found = told("ask", *words)
            if found.get("folder") and not here(found["folder"]):
                found = json.loads(FAR)
        except (OSError, ValueError, IndexError):
            found = {"ok": False, "say": "The brain could not ask. Is it in use?"}
        finally:
            Handler.asking.release()
        Handler.ticks = 0
        self.answer(200, json.dumps(found, ensure_ascii=False).encode(), "application/json")

    def opened(self, port):
        """Whether this page was opened with the key: it is in a cookie that no other site can use."""
        return any(self.known(c.partition("=")[2]) for c in self.headers.get("Cookie", "").split("; ") if c.startswith(f"screen{port}="))

    def do_GET(self):
        # Another site open in the same browser must not read the brain, not even under a name it points at this computer.
        port = self.server.server_address[1]
        if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}") or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
            return self.answer(403, b"Not from here", "text/plain")
        url = urlsplit(self.path)
        ask = {key: values[0] for key, values in parse_qs(url.query, keep_blank_values=True).items()}
        if url.path in ("/who", "/end"):
            if not self.known(self.headers.get("X-Key")):
                return self.answer(403)
            if url.path == "/end":
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            return self.answer(200, json.dumps({"built": BUILT, "terminals": self.terminals.open}).encode(), "application/json")
        # The key comes once, with the first page, and stays in that cookie.
        cookie = f"screen{port}"
        if url.path == "/" and self.known(ask.get("k")):
            return self.answer(303, headers={**HEADERS, "Location": "/?assistant" if "assistant" in ask else "/",
                                             "Set-Cookie": f"{cookie}={self.key}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000"})
        if not self.opened(port):
            return self.answer(403, b"Open this screen from the assistant, or with server.py --open.", "text/plain")
        Handler.ticks = 0
        if url.path in FILES:
            body, kind = FILES[url.path]        # (the parts of the terminals are installed apart)
            return self.answer(200, body, kind, FRAME if url.path == "/frame" else HEADERS) if body is not None else self.answer(404, b"Not here", "text/plain")
        if url.path in ("/api/reads", "/api/papers"):       # (how it stands, and what there is to choose from)
            more = [f for f in parse_qs(url.query).get("folder", []) if here(f)][:20]
            name = ask.get("source") if ask.get("source") in SOURCES and url.path == "/api/reads" else "documents"
            try:
                found = told("sources", name, "--json", "state" if url.path == "/api/reads" else "folders", *(f"--folder={f}" for f in more), wait=180)
            except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
                return self.answer(503)
            return self.answer(200, json.dumps(found, ensure_ascii=False).encode(), "application/json")
        if url.path == "/api/counts":       # (how the brain stands, in numbers: nothing of what is on a page)
            try:
                found = told("counts", wait=120)
            except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
                return self.answer(503)
            return self.answer(200, json.dumps(found).encode(), "application/json")
        with self.lock:
            brain = self.brain.fresh()
            if url.path == "/api/brain":
                if ask.get("have") == brain.version:
                    return self.answer(204)
                found = brain.map()
                if not ask.get("have"):
                    try:
                        found["places"] = json.loads(PLACES.read_text(encoding="utf-8"))
                    except (OSError, ValueError):       # (none yet: the page has its own, or lays it out)
                        pass
            elif url.path == "/api/page":
                found = brain.page(ask.get("id", ""))
            elif url.path == "/api/search":
                found = brain.search(ask.get("q", "")[:200])
            elif url.path == "/api/plugs":
                found = brain.plugs()
            elif url.path == "/api/terminals":
                found, pages = {}, dict(brain.pages)
            elif url.path == "/api/week":
                found, pages = {}, dict(brain.pages)
            else:
                found = None
        if url.path == "/api/terminals":
            found = {"folders": folders(pages), "assistant": P.assistant(), "build": sys.getwindowsversion().build if os.name == "nt" else 0}
            try:
                found |= self.terminals.where(port)
            except OSError as e:
                found["error"] = str(e)
        if url.path == "/api/week":         # (it goes through the history: nobody else waits for that)
            found = week(pages)
        if found is None:
            return self.answer(404, b"Not here", "text/plain")
        self.answer(200, json.dumps(found, ensure_ascii=False).encode(), "application/json")

    def known(self, key):
        return bool(self.key) and secrets.compare_digest(str(key or "").encode(), self.key.encode())

    def answer(self, code, body=b"", kind=None, headers=HEADERS):
        self.send_response(code)
        self.send_header("X-Built", str(BUILT))
        for key, value in headers.items():
            self.send_header(key, value)
        if kind:
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
        if code != 204:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):          # what is looked up is written down nowhere
        pass


def listening():
    """On the port of last time, so that what the page remembers is still there; else on the next one that is free."""
    last = client.state(P.STATE).get("port")
    ports = [options.port] if options.port else [last if isinstance(last, int) else client.PORT, *range(client.PORT, client.PORT + 10), 0]
    for port in ports:
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except (OSError, OverflowError):
            pass
    sys.exit(f"Port {options.port} is taken.")


def main():
    if client.who(P.STATE):
        at = client.state(P.STATE)
        print(f"It is running already: http://127.0.0.1:{at['port']}")
        return options.open and webbrowser.open(client.page(at))
    server = listening()
    Handler.key = client.state(P.STATE).get("key") or secrets.token_hex(24)       # (the same one: a page that is open stays known)
    at = {"port": server.server_address[1], "key": Handler.key, "pid": os.getpid()}
    client.keep(P.STATE, at)
    if options.while_open:
        def watch():
            while Handler.ticks < QUIET:        # ticks, not the clock: a computer that slept has not been quiet
                time.sleep(10)
                Handler.ticks += 1
            server.shutdown()
        threading.Thread(target=watch, daemon=True).start()
    if sys.stdout:
        print(f"http://127.0.0.1:{at['port']}", flush=True)
    if options.open:
        webbrowser.open(client.page(at))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        Handler.terminals.stop()


if __name__ == "__main__":
    # On Windows a second server could otherwise share the port with the first.
    ThreadingHTTPServer.allow_reuse_address = os.name != "nt"
    main()
