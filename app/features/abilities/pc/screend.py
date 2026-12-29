"""The screen tool kept running: elements.py asked again and again in one process, where it was started anew for each
list and each batch of steps.

16 Dec 2026. The design: a part that stays up and holds the way to the screen, asked over a pipe,
where here every reading and every press began a new Python. Measured before it was built: reading the same window
took 360 to 430 ms started anew and 220 to 340 ms in a process that was already there (the first reading 345 ms), so
a tenth of a second and more for each call, and a request makes two or three.

It does nothing elements.py does not do, and nothing that was not judged first: the pilot (app/core/mind/pilot.js) hands
the guard the very command line it would have started, and only then sends its arguments here. One request at a
time, on stdin, a line of JSON each:   {"id": 7, "argv": ["list", "--max", "200", "--values"]}
Answers, a line of JSON each:          {"ready": 1}                 once, when it can be asked
                                       {"id": 7, "go": 1}           it is being done now (before this, nothing was)
                                       {"id": 7, "line": "..."}     each line the tool prints, as it prints it
                                       {"id": 7, "code": 0}         its end
                                       {"id": 7, "stale": 1}        the tool's files changed on the disk: not done,
                                                                     and this process ends, so the next is the new code
A press the app does not answer ends the process, as it ended the tool (elements.py _late): the line it printed has
gone out by then, and the pilot takes an end with nothing wrong as that."""
import io, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def stamp():
    out = []
    for f in sorted(os.listdir(HERE)):
        if f.endswith(".py"):
            try:
                out.append((f, os.stat(os.path.join(HERE, f)).st_mtime_ns))
            except OSError:
                pass
    return tuple(out)


class Lines(io.TextIOBase):
    """What the tool prints, sent on line by line as it is printed."""
    def __init__(self, send, rid):
        self.send, self.rid, self.part = send, rid, ""

    def writable(self):
        return True

    def write(self, s):
        self.part += str(s)
        while "\n" in self.part:
            line, self.part = self.part.split("\n", 1)
            self.send({"id": self.rid, "line": line.rstrip("\r")})
        return len(s)

    def flush(self):
        pass

    # 21 Dec 2026: a tool first imported inside a call sets how its output is written (typetext.py, for every key and
    # every typed text): it is sent as UTF-8 JSON already, so there is nothing to change, and nothing must fail
    encoding, errors = "utf-8", "replace"

    def reconfigure(self, **_):
        pass

    def end(self):
        if self.part:
            self.send({"id": self.rid, "line": self.part})
            self.part = ""


def main():
    real = sys.stdout
    try:
        real.reconfigure(encoding="utf-8", errors="replace")
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    def send(o):
        real.write(json.dumps(o, ensure_ascii=False) + "\n")
        real.flush()

    sys.path.insert(0, HERE)
    import elements, steplog
    mark = stamp()
    send({"ready": 1})
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            rq = json.loads(raw)
            rid, argv = rq["id"], [str(a) for a in rq["argv"]]
        except Exception:
            continue
        if stamp() != mark:
            send({"id": rid, "stale": 1})
            return 0
        steplog.LOADED = steplog.START = time.time()     # (a step's clock starts at its request, not at this process)
        out = Lines(send, rid)
        send({"id": rid, "go": 1})
        sys.stdout = out
        try:
            code = elements.main(argv)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
        except BaseException as e:                       # noqa: BLE001 (the tool's own errors are an answer, not this one's end)
            print(f"Not done: the screen tool failed ({type(e).__name__}: {str(e)[:160]}).")
            code = 1
        finally:
            sys.stdout = real
            out.end()
        send({"id": rid, "code": int(code or 0)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
