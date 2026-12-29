"""14 Dec 2026: started a second time while it was running, Assistant loaded every part before it looked whether one was
there, and loading is not harmless: the workers' list marked the running one's jobs as failed and deleted their
folders, and the routines' file was written empty. Three times in the week before. Here: the second start asks first
(engine/run/single.js), before any part is loaded, and only an instance that is alive and answers counts as running."""
import http.server, json, os, subprocess, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    asked = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            ok = self.path == "/open?t=tok"
            self.send_response(200 if ok else 403); self.end_headers(); self.wfile.write(b"ok" if ok else b"Forbidden")

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    d = tempfile.mkdtemp(prefix="assistant-case-")
    try:
        gone = subprocess.Popen(["node", "-e", ""]); gone.wait()                   # a process that has ended: its number is nobody's
        files = {"live": {"port": port, "token": "tok", "pid": os.getpid()}, "dead": {"port": port, "token": "tok", "pid": gone.pid},
                 "other": {"port": port, "token": "not it", "pid": os.getpid()}, "silent": {"port": 9, "token": "tok", "pid": os.getpid()}}
        for k, v in files.items():
            json.dump(v, open(os.path.join(d, k + ".json"), "w"))
        open(os.path.join(d, "broken.json"), "w").write("{")
        js = ("const S = require('./app/core/engine/run/single.js'), path = require('path'), d = process.argv[1];"
              "console.log(JSON.stringify(['live', 'dead', 'other', 'silent', 'broken', 'none'].map((k) => S.running(path.join(d, k + '.json')))));")
        r = subprocess.run(["node", "-e", js, d], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the question is asked", False, (r.stderr or r.stdout)[-400:])
            return
        check("an instance that is alive and answers is running, and was asked to open its window", o[0] is True and "/open?t=tok" in asked, str(o) + str(asked))
        check("one that has ended, one that does not know the token, one that does not answer, a broken file and no file are not",
              o[1:] == [False, False, False, False, False] and asked.count("/open?t=tok") == 1, str(o) + str(asked))
    finally:
        srv.shutdown()
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read()
    at = main.find("require('./single').running(P.ENDPOINT)")
    check("it is asked before the instance is touched and before any part is loaded, and the second start ends there",
          0 < at < main.find("require('./instance')") < main.find("const MODULES = [") and "process.exit(0);" in main[at:main.find("require('./instance')")], "")
    check("nothing but the file system and a process of its own is needed to ask (no part of the app)",
          [l for l in open(os.path.join(ROOT, "app", "core", "engine", "run", "single.js"), encoding="utf-8").read().splitlines() if "require(" in l and "const" in l and "PROBE" not in l and "SCREEN" not in l]
          == ["const fs = require('fs'), path = require('path');", "const { spawnSync } = require('child_process');"], "")
