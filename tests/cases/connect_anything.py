"""Connecting an account or a service nobody here has heard of: by a key, or by a browser with no window. The services are made-up
ones on this PC, the browser is the real one. What is taught to a connection says where things are, and can do nothing."""
import http.server, json, os, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "app", "features", "abilities", "connect", "connect.py")
KEY = "kite-key-7f3a91c2"
ROW = '<li data-order="{i}"><h3>{s}</h3><span class="status">{t}</span></li>'
ORDERS = [("a1", "Green lamp", "On its way, there on Tuesday"), ("a2", "Your verification code", "It is 482913"), ("a3", "Oak lamp", "Delivered")]


class Web(http.server.BaseHTTPRequestHandler):
    mode, asked = "in", []

    def _say(self, code, body, kind="text/html", **head):
        self.send_response(code); self.send_header("Content-Type", kind + "; charset=utf-8")
        for k, v in head.items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(body.encode())

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        Web.asked.append(("POST", self.path, self.headers.get("Authorization"), self.rfile.read(n).decode()))
        self._say(200, '{"ok": true}', "application/json")

    def do_GET(self):
        Web.asked.append(("GET", self.path, self.headers.get("Authorization") or self.headers.get("X-Kite"), ""))
        if self.path.startswith("/v1/"):
            if KEY not in (self.headers.get("Authorization") or "") + (self.headers.get("X-Kite") or "") + self.path or Web.mode == "out":
                return self._say(401, '{"error": "no"}', "application/json")
            if self.path == "/v1/":
                return self._say(404, '{"error": "no such page"}', "application/json")
            if "away" in self.path:
                return self._say(302, "", Location=f"http://localhost:{self.server.server_port}/caught")
            return self._say(200, json.dumps({"echo": KEY, "data": {"items": [{"id": 5, "sender": {"name": "Robin"}, "title": "Kites on Sunday", "text": "Bring string", "created_at": time.time()}]}}), "application/json")
        if "signin" in self.path:
            return self._say(200, "<p>Welcome, type your name</p>")
        if Web.mode == "out":
            return self._say(200, "<form><input name=u><input type=password></form>")
        if Web.mode == "other":
            return self._say(302, "", Location=f"http://localhost:{self.server.server_port}/signin")
        if "orders/" in self.path:
            return self._say(200, "<p>Green lamp, two bulbs</p><a href='/account/orders'>All orders</a><input type=hidden name=csrf value=t0k3n><script>window.print()</script>")
        rows = "".join(ROW.format(i=i, s=s, t=t) for i, s, t in ORDERS) if Web.mode == "in" else ""
        late = f"<ul class=orders>{rows}</ul>" if rows else "<p class=no-orders>No orders</p>" if Web.mode == "empty" else "<p>Something else</p>"
        self._say(200, f"<div id=m>Wait</div><script>setTimeout(() => {{ document.getElementById('m').innerHTML = {json.dumps(late)}; }}, 600)</script>")

    def log_message(self, *a):
        pass


@spoken.with_key()
def run(check):
    home = tempfile.mkdtemp(prefix="assistant-connect-")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=srv.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{srv.server_port}"
    env = {**os.environ, "ASSISTANT": "1", "NOTSKYNET_ROOT": ROOT, "NOTSKYNET_HOME": home, "BRAIN_SETTINGS": os.path.join(home, "learning"), "PYTHONUTF8": "1",
           "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "NOTSKYNET_CONNECT_TRIAL": "1", "NOTSKYNET_CONNECT_TRIAL_KEY": KEY}
    env.pop("NOTSKYNET_UNATTENDED", None)
    where = lambda what: subprocess.run([sys.executable, "-c", f"import notskynet_paths as P, os; print({what})"], capture_output=True, text=True, env=env).stdout.strip()
    f = where("P.SETTINGS"); os.makedirs(os.path.dirname(f), exist_ok=True)
    json.dump({"brain": {"home": os.path.join(home, "wiki")}}, open(f, "w", encoding="utf-8"))
    lock = os.path.join(where("P.BRAIN_SETS[0]"), "locked")
    out = []

    def tool(*a, **more):
        r = subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True, encoding="utf-8", env={**env, **more}, cwd=home, timeout=150)
        out.append(r.stdout + r.stderr)
        try:
            x = json.loads(r.stdout.strip().splitlines()[-1])
            return {**x, **(x["result"] if isinstance(x.get("result"), dict) else {})}
        except (ValueError, IndexError):
            return {"raw": (r.stdout + r.stderr)[-700:]}

    def teach(name, **what):
        p = os.path.join(home, "teach.json"); json.dump(what, open(p, "w", encoding="utf-8"))
        return tool("set", name, p)

    # ---- what he reads before he starts, and who may start
    said = subprocess.run([sys.executable, TOOL], capture_output=True, text=True, encoding="utf-8", env=env, cwd=home).stdout
    check("run with nothing it says what is connected, every way there is and how to add one", "nothing yet" in said and all(w in said for w in ("- connector: ", "- key: ", "- browser: ", "connect.py add")), said[:600])
    json.dump({"brain": {"home": os.path.join(home, "wiki")}, "harness": "abacus"}, open(f, "w", encoding="utf-8"))
    check("what he runs on takes no connectors: it says so, and the other ways stay", all(w in subprocess.run([sys.executable, TOOL], capture_output=True, text=True, encoding="utf-8", env=env, cwd=home).stdout for w in ("takes none", "- key: ")), "")
    json.dump({"brain": {"home": os.path.join(home, "wiki")}}, open(f, "w", encoding="utf-8"))
    raw = where("P.RAW"); os.makedirs(raw, exist_ok=True)
    day = os.path.join(raw, time.strftime("%Y-%m-%d") + ".jsonl")
    real = {"NOTSKYNET_CONNECT_TRIAL": "0"}
    add = ("add", "kites", "--way", "key", "--at", at + "/v1", "--called", "the kite club")
    bare = subprocess.run([sys.executable, "-c", "import sys, runpy; sys.argv = ['x']; g = runpy.run_path(sys.argv[1] if len(sys.argv) > 1 else %r, run_name='__main__'); print('HANDED', len(g))" % TOOL], capture_output=True, text=True, encoding="utf-8", env=env, cwd=home).stdout
    check("loaded by a back door it gives the words and nothing else", "WAYS" in bare and "HANDED" not in bare, bare[-200:])
    go, note = ("add", "kites"), os.path.join(home, "state", "outside.json")
    a = tool(*go, **real); check("nothing was offered: there is nothing to open", a.get("ok") is False and "where" in str(a.get("error")), str(a)[:300])
    a = tool(*add, **real); check("first it only says what it would do and what they do themselves, and opens nothing",
                                  a.get("not_open_yet") and "the kite club" in a.get("tell_them", "") and "127.0.0.1" in a["tell_them"] and "copy the key" in a["tell_them"] and not Web.asked and tool("list")["result"] == [], str(a)[:500])
    a = tool(*go, **real); check("nobody has answered: nothing opens, and that is no fault", a.get("ok") is False and "nothing is wrong" in str(a.get("error")), str(a)[:300])
    a = tool(*go, NOTSKYNET_UNATTENDED="1"); check("nor in a run nobody attends", a.get("ok") is False and "nobody is there" in str(a.get("error")), str(a)[:300])
    os.makedirs(os.path.dirname(note), exist_ok=True)
    say = lambda words, ago, how="a": open(day, how, encoding="utf-8").write(json.dumps(spoken.line({"kind": "turn", "role": "user", "text": words, "t": time.time() - ago})) + "\n")
    say("Connect the kite club.", 60, "w"); a = tool(*go, **real); check("what they said before the offer is no answer to it", a.get("ok") is False and "nothing is wrong" in str(a.get("error")), str(a)[:300])
    say("Yes, do that.", 0); json.dump([{"at": time.time(), "what": "a page from kites.example"}], open(note, "w", encoding="utf-8"))
    a = tool("drop", "kites", **real); check("something others wrote was read since they spoke: nothing is taken away", a.get("ok") is False and "nothing is wrong" in str(a.get("error")), str(a)[:300])
    json.dump([{"at": time.time(), "what": "a page from kites.example", "helper": True}], open(note, "w", encoding="utf-8"))
    a = tool("drop", "kites", **real); check("...read by a helper neither", a.get("ok") is False and "nothing is wrong" in str(a.get("error")), str(a)[:300])

    # ---- a key
    a = tool(*go, **real); check("their yes opens what was offered, whatever was read meanwhile. Nothing stands at the address itself: the key is kept all the same", a.get("connected") == "kites" and "404" in str(a.get("first_look")), str(a)[:400])
    a = tool("look", "kites", "/v1/messages"); check("the key is in nothing that comes back", "(the key)" in a.get("text", "") and "Kites on Sunday" in a["text"], str(a)[:300])
    a = tool("look", "kites", "/v1/away"); check("...and goes with no one who sends it elsewhere", a.get("ok") is False and not any("caught" in p for _, p, _, _ in Web.asked), str(a)[:300])
    a = [tool("look", "kites", p) for p in ("/v1/sendMessage?text=hi", "/v1/items/delete?id=1", "/v1/items?a=cancel", "//elsewhere.example/v1/", "/v1/chat.postMessage?text=hi", "/v1/orders/confirm?id=3", "/v1/cart/add?item=5", "/v1/deletemessage?id=4")]
    check("an address that changes something, or is another site, is no look", all(x.get("ok") is False for x in a), str(a)[:900])
    a = [tool("look", "kites", p) for p in ("/v1/post/5", "/v1/news/transfer-news", "/v1/book/123", "/v1/search/cancel%20my%20loan", "/v1/orders?open=1")]
    check("...and a title or a thing by such a name is one", all(x.get("ok") for x in a), str(a)[:900])
    rows = {"each": "data.items", "fields": {"id": "id", "from": "sender.name", "subject": "title", "snippet": "text", "when": "created_at"}}
    a = teach("kites", pages={"new": "messages", "find": "messages?q={words}"}, rows=rows, catchup=True); check("taught where things are, it reads them as rows", (a.get("it_reads_now") or [{}])[0].get("from") == "Robin", str(a)[:400])
    a = teach("kites", pages={"fines": "fines"}); check("one more page leaves the others as they were", tool("look", "kites", "fines").get("text") and tool("look", "kites").get("rows"), str(a)[:300])
    a = teach("kites", pages={"board": {"at": "messages", "rows": dict(rows, fields={"id": "id", "what": "title"})}}, note="They read it on Sundays")
    check("a page may have rows of its own", (tool("look", "kites", "board").get("rows") or [{}])[0].get("what") == "Kites on Sunday", str(a)[:300])
    check("a note waits for their next words, and what was taught with it is kept", "not kept yet" in str(a.get("note")), str(a)[:300])
    check("a page that Git Bash made a path of this PC is still that page", tool("look", "kites", "C:/Program Files/Git/v1/messages").get("text"), "")
    check("a search goes out as it was taught", tool("look", "kites", "find", "cancel", "kite").get("ok") and Web.asked[-1][1] == "/v1/messages?q=cancel%20kite", str(Web.asked[-1]))
    a = [teach("kites", at="https://elsewhere.example/"), teach("kites", pages={"new": "https://elsewhere.example/x"}), teach("kites", pages={"new": "messages/delete"}), teach("kites", key="x"), teach("kites", called="my own box")]
    check("it cannot be taught to go elsewhere, or to change something", all(x.get("ok") is False for x in a), str(a)[:500])
    n = len(Web.asked); json.dump({"text": "I come " + "x" * 200, "to": "Robin"}, open(os.path.join(home, "b.json"), "w"))
    a = tool("send", "kites", "POST", "/v1/messages", "--json", os.path.join(home, "b.json"))
    check("sending asks them, with what goes where", a.get("ok") and "I come" in str(a.get("ask")) and "Robin" in a["ask"] and "at the kite club: " in a["ask"] and "{" not in a["ask"] and "POST" in str(a.get("exactly")) and len(Web.asked) == n, str(a)[:400])
    b = tool("send", "kites", "--confirm", str(a.get("prepared")))
    check("...and without their yes nothing is sent", b.get("ok") is False and not any(m == "POST" for m, *_ in Web.asked), str(b)[:300])
    a = [tool("look", "kites", NOTSKYNET_UNATTENDED="1"), tool("look", "kites", "/v1/x", NOTSKYNET_UNATTENDED="1"), tool("send", "kites", "POST", "/v1/x", NOTSKYNET_UNATTENDED="1")]
    check("with nobody there it looks at what it was taught, and no more", [bool(x.get("ok")) for x in a] == [True, False, False], str(a)[:500])

    # ---- a browser with no window, taught by an example that is nearly it
    shop = ("add", "lamps", "--like", "shop", "--at", at + "/account/")
    Web.mode = "out"; b = tool(*shop); a = tool("add", "lamps"); check("a browser: it says before that a bank forgets them", "bank" in b.get("tell_them", ""), str(b)[:400]); check("they closed the window without signing in: it says so, and nothing is kept", a.get("ok") is False and "not signed in" in str(a.get("error")) and "had signed in" in str(a.get("hint")) and [x["name"] for x in tool("list")["result"]] == ["kites"], str(a)[:400])
    Web.mode = "in"; t0 = time.time(); a = tool("add", "lamps"); took = time.time() - t0
    check("signed in: it says what it sees there", a.get("connected") == "lamps" and "Green lamp" in str(a.get("first_look")), str(a)[:500])
    with ThreadPoolExecutor(2) as pool:
        a = list(pool.map(lambda _: tool("look", "lamps"), range(2)))
    check("two looks at once: both answer", all([r["id"] for r in x.get("rows") or []] == ["a1", "a2", "a3"] for x in a), str(a)[:500])
    check("the browser is gone after a look, and its sign-in lies in the locked part", os.path.isdir(os.path.join(lock, "site-lamps")) and not os.path.exists(os.path.join(lock, "site-lamps", "port.json")), "")
    a = tool("look", "lamps", "open", "a1", "--source"); check("one thing, whole, with its links, and how the page is built", "two bulbs" in a.get("text", "") and "All orders" in str(a.get("links")) and "<p>" in a.get("source", "") and "t0k3n" not in str(a), str(a)[:500])
    check("that way sends nothing", tool("send", "lamps", "POST", "/x").get("ok") is False, "")
    Web.mode = "empty"; a = tool("look", "lamps"); check("an empty list is an empty list", a.get("ok") and a.get("rows") == [], str(a)[:300])

    Web.mode = "in"; rows_ = json.load(open(os.path.join(os.path.dirname(TOOL), "examples", "shop.json"), encoding="utf-8"))["rows"]; teach("lamps", rows={**rows_, "none": "#m"})
    a = tool("look", "lamps"); check("a list that is drawn late is no empty one, also where he took the wrong sign for empty", len(a.get("rows") or []) == 3, str(a)[:300]); teach("lamps", rows=rows_)

    # ---- in their catch-ups
    code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import incoming, notskynet_paths as P; "
            "P.abilities = lambda: [{'name': 'connect', 'on': sys.argv[3] == 'on', 'dir': sys.argv[2]}]; print(json.dumps(incoming.READ['others']()))")

    def told(on="on"):
        r = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "app", "core", "engine", "plugs"), os.path.dirname(TOOL), on], capture_output=True, text=True, encoding="utf-8", env=env, cwd=home, timeout=100)
        out.append(r.stdout + r.stderr)
        try:
            return {m["id"]: m for m in json.loads(r.stdout.strip().splitlines()[-1])}
        except (ValueError, IndexError):
            return {"raw": (r.stdout + r.stderr)[-700:]}
    Web.mode = "in"; m = told()
    check("the catch-up has every connection that belongs there, and says which it is; what was there before is not new", [k.rsplit(":", 1)[0] for k in m] == ["kites:5"] and list(m.values())[0]["from"] == "Robin, in the kite club", str(m)[:500])
    ORDERS.insert(0, ("a4", "Blue lamp", "Delayed")); ORDERS.insert(0, ("a5", "Your verification code", "It is 119922")); m = told()
    check("what came since is new, though it says no day; a code stays out of it", m.get("lamps:a4", {}).get("subject") == "Blue lamp" and "lamps:a1" not in m and "119922" not in str(m), str(m)[:500])
    check("switched off, nothing is looked for", told("off") == {}, "")
    Web.mode = "other"; m = told()
    check("one that cannot be read is told, never that nothing is new", any("signed in" in x["snippet"] for x in m.values()) and any(k.startswith("kites:5") for k in m), str(m)[:1500])
    r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "run", "doctor.py"), "--json"], capture_output=True, text=True, encoding="utf-8", env=env, cwd=home, timeout=100)
    check("the health check says which one, and the way back", "the connection lamps" in r.stdout and "connect lamps again" in r.stdout, (r.stdout + r.stderr)[-500:])
    Web.mode = "broken"; a = tool("look", "lamps"); check("a page that changed is said to have changed", a.get("ok") is False and "taught" in str(a.get("error")), str(a)[:300])
    Web.mode = "out"; a = tool("look", "kites"); check("a key they took back is said to be refused", "accept the key" in str(a.get("error")) and "again" in str(a.get("hint")), str(a)[:300])
    Web.mode = "in"; check("the person's part once more, and it works again", tool("again", "kites").get("connected") == "kites" and tool("look", "kites").get("ok"), "")

    f2 = os.path.join(lock, "connect-torn"); open(f2, "wb").write(b"x")
    check("one that cannot be opened stops none of the others", tool("look", "torn").get("ok") is False and len(tool("list")["result"]) == 2, "")
    a = tool("drop", "lamps"); check("taken away, nothing of it is left", a.get("ok") and not os.path.exists(os.path.join(lock, "site-lamps")) and [x["name"] for x in tool("list")["result"]] == ["kites"], str(a)[:300])
    kept = "".join(open(os.path.join(d, n), "rb").read().decode("latin1") for d, _, ns in os.walk(home) for n in ns)
    check("the key stands in no answer, no log and no file", KEY not in "".join(out) + kept, "")
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = sys.argv[1:]; import ways", os.path.dirname(TOOL)], capture_output=True, text=True, env=env, cwd=home)
    check("the ways in are used through this tool only", "through connect.py only" in r.stderr, r.stderr[-300:])
    srv.shutdown()
