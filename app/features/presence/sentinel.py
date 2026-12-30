"""Noticing what happens on the PC without being told to watch: the things a person sitting beside them would mention.

    a download that took a while has finished          "Your download finished: setup.exe."
    a long job has ended (a render, an encode, a copy)  "ffmpeg has finished, after 12 minutes."
    a program crashed                                   "Blender has crashed."
    the system drive is nearly full                     "Your C drive is nearly full: 6 gigabytes left."
    the battery is low and not charging                 "Battery at 12 percent, and it is not charging."
    memory has been nearly full for minutes             "Memory is nearly full. Chrome is using 14 gigabytes."

Runs for as long as the app does and prints one JSON line per thing noticed ({"say", "kind", "key"}); the app says
it when it can or shows it, at the PC only (features/presence/sentinel.js). No model, a look every five seconds, a few
milliseconds each. Each kind once per event, never repeated while it lasts.

Settings: "notice": false turns all of it off; "noticeOff": ["downloads", "jobs", "crashes", "disk", "battery",
"memory"] turns kinds off; "noticeJobs": ["mytool"] adds programs whose end is worth a word.
(1 Dec 2026: "he only notices what he is told to check". "Tell me when the download finishes" should not be needed.)

    sentinel.py            run
    sentinel.py --once     one look, then stop (the tests)"""
import json, os, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

HALF = (".crdownload", ".part", ".partial", ".download", ".opdownload")
# programs whose end is news when they ran for minutes: encoders, renderers, archivers, big copies, downloaders (not curl and
# wget: other programs start those all the time)
JOBS = {"ffmpeg", "handbrake", "handbrakecli", "blender", "7z", "7zg", "7za", "winrar", "rar", "robocopy", "rclone", "yt-dlp", "youtube-dl", "makemkv", "makemkvcon",
        "aria2c", "rsync", "xcopy", "premiere pro", "afterfx", "media encoder", "davinci resolve", "resolve", "shotcut", "kdenlive", "melt", "obs-ffmpeg-mux",
        "steamcmd", "dism", "sfc", "chkdsk", "defrag", "whisper", "ollama_llama_server"}
JOB_MIN = 180            # a job counts when it ran this long
DOWNLOAD_MIN, DOWNLOAD_BIG = 40, 80 * 1024 * 1024        # a download counts when it took this long, or is this big
NICE = {"7z": "7-Zip", "7zg": "7-Zip", "7za": "7-Zip", "ffmpeg": "ffmpeg", "handbrakecli": "HandBrake", "yt-dlp": "yt-dlp", "afterfx": "After Effects", "resolve": "DaVinci Resolve"}


def say(kind, key, text, **more):
    print(json.dumps({"kind": kind, "key": key, "say": text, **more}, ensure_ascii=False), flush=True)


def nice(name):
    n = name.lower().replace(".exe", "")
    return NICE.get(n) or (n[:1].upper() + n[1:])


def minutes(s):
    m = round(s / 60)
    return "a minute" if m <= 1 else f"{m} minutes" if m < 90 else f"{round(m / 60)} hours"


def settings():
    s = P.settings() or {}
    off = set(str(x).lower() for x in (s.get("noticeOff") or []))
    if s.get("notice") is False:
        off = {"downloads", "jobs", "crashes", "disk", "battery", "memory"}
    if s.get("downloadNotices") is False:    # finished downloads: never on the phone anyway; this silences them too
        off.add("downloads")
    extra = {str(x).lower().replace(".exe", "") for x in (s.get("noticeJobs") or [])}
    return off, extra


class Downloads:
    """A file still coming in has one of the endings a browser gives it; when that goes and the file is there, it is done."""
    def __init__(self, folder=None):
        self.folder = folder or os.path.join(os.path.expanduser("~"), "Downloads")
        self.coming = {}                     # partial file -> when first seen
        self.first = True

    def watched(self):
        """Is a "tell me when the download finishes" watch already set? Then that one speaks."""
        try:
            return any(w.get("kind") == "download" for w in json.load(open(P.data("watches.json"), encoding="utf-8")))
        except Exception:
            return False

    def look(self):
        try:
            names = os.listdir(self.folder)
        except OSError:
            return
        now = time.time()
        part = {n for n in names if n.lower().endswith(HALF)}
        if self.first:                       # what was half done before he started is not news when it ends... it is
            self.first = False               # (but its length is unknown: taken from the file's own age)
            for n in part:
                try:
                    self.coming[n] = os.path.getctime(os.path.join(self.folder, n))
                except OSError:
                    self.coming[n] = now
            return
        for n in part - set(self.coming):
            self.coming[n] = now
        for n in [x for x in self.coming if x not in part]:
            began = self.coming.pop(n)
            # the finished file: the same name without the ending, else the newest file written in the last seconds
            base = n[:n.lower().rfind(".")] if "." in n else n
            done = base if base in names else None
            if not done:
                fresh = [(os.path.getmtime(os.path.join(self.folder, x)), x) for x in names if not x.lower().endswith(HALF) and os.path.isfile(os.path.join(self.folder, x))]
                fresh = [x for t, x in sorted(fresh) if now - t < 15]
                done = fresh[-1] if fresh else None
            if not done:
                continue                     # cancelled or removed: nothing to say
            try:
                size = os.path.getsize(os.path.join(self.folder, done))
            except OSError:
                size = 0
            if (now - began >= DOWNLOAD_MIN or size >= DOWNLOAD_BIG) and not self.watched():
                say("downloads", f"download:{done}", f"Your download finished: {done}.", file=done)


class Jobs:
    def __init__(self):
        self.running = {}                    # pid -> (name, started)

    def look(self, extra):
        import psutil
        now, seen = time.time(), {}
        want = JOBS | extra
        for p in psutil.process_iter(["pid", "name", "create_time"]):
            try:
                n = (p.info["name"] or "").lower().replace(".exe", "")
                if n in want:
                    seen[p.info["pid"]] = (n, p.info["create_time"])
            except Exception:
                pass
        for pid, (n, started) in list(self.running.items()):
            if pid not in seen:
                del self.running[pid]
                ran = now - started
                if ran >= JOB_MIN and not any(x == n for x, _ in seen.values()):      # (the last of its kind: one sentence for a batch)
                    say("jobs", f"job:{n}:{pid}", f"{nice(n)} has finished, after {minutes(ran)}.")
        self.running.update(seen)


class Crashes:
    """Windows starts its error reporter (WerFault.exe -p <pid>) when a program dies."""
    def __init__(self):
        self.seen = set()
        self.told = {}

    def look(self):
        import psutil
        now = time.time()
        for p in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                if (p.info["name"] or "").lower() != "werfault.exe" or p.info["pid"] in self.seen:
                    continue
                self.seen.add(p.info["pid"])
                cmd = p.info["cmdline"] or []
                pid = int(cmd[cmd.index("-p") + 1]) if "-p" in cmd else None
                name = psutil.Process(pid).name() if pid else ""
            except Exception:
                continue
            n = name.lower().replace(".exe", "")
            if not n or n in ("werfault", "svchost", "backgroundtaskhost", "runtimebroker") or now - self.told.get(n, 0) < 600:
                continue
            self.told[n] = now
            say("crashes", f"crash:{n}:{int(now // 600)}", f"{nice(n)} has crashed.")
        if len(self.seen) > 500:
            self.seen = set(list(self.seen)[-100:])


class Levels:
    """Disk, battery, memory: each said when it becomes true, and again only after it has been fine in between."""
    def __init__(self):
        self.disk_day, self.batt, self.mem_since, self.mem_told = "", 100, None, 0

    def look(self, off):
        import psutil, shutil
        now = time.time()
        if "disk" not in off and time.strftime("%Y-%m-%d") != self.disk_day:
            try:
                drive = os.environ.get("SystemDrive", "C:") + "\\"
                u = shutil.disk_usage(drive)
                if u.free < max(8 * 1024 ** 3, 0.05 * u.total):
                    self.disk_day = time.strftime("%Y-%m-%d")
                    say("disk", f"disk:{self.disk_day}", f"Your {drive[0]} drive is nearly full: {max(1, round(u.free / 1024 ** 3))} gigabytes left.")
            except Exception:
                pass
        if "battery" not in off:
            try:
                b = psutil.sensors_battery()
                if b is not None:
                    if b.power_plugged or b.percent > 25:
                        self.batt = 100                       # charged or charging: the next low is news again
                    else:
                        for mark in (15, 7):
                            if b.percent <= mark < self.batt:
                                self.batt = mark
                                say("battery", f"battery:{mark}:{int(now // 3600)}", f"Battery at {int(b.percent)} percent, and it is not charging.")
                                break
            except Exception:
                pass
        if "memory" not in off:
            try:
                vm = psutil.virtual_memory()
                if vm.percent >= 92:
                    self.mem_since = self.mem_since or now
                    if now - self.mem_since >= 120 and now - self.mem_told >= 3600:
                        self.mem_told = now
                        top = {}
                        for p in psutil.process_iter(["name", "memory_info"]):
                            try:
                                top[p.info["name"]] = top.get(p.info["name"], 0) + p.info["memory_info"].rss
                            except Exception:
                                pass
                        name, rss = max(top.items(), key=lambda x: x[1]) if top else ("", 0)
                        say("memory", f"memory:{int(now // 3600)}", "Memory is nearly full." + (f" {nice(name)} is using {round(rss / 1024 ** 3)} gigabytes." if rss > 2 * 1024 ** 3 else ""))
                else:
                    self.mem_since = None
            except Exception:
                pass


def main(a):
    once = "--once" in a
    parent = os.getppid()
    d, j, c, lv = Downloads(), Jobs(), Crashes(), Levels()
    n = 0
    while True:
        try:
            off, extra = settings() if n % 12 == 0 or once else (main.off, main.extra)
            main.off, main.extra = off, extra
            if "downloads" not in off:
                d.look()
            if "jobs" not in off and n % 2 == 0:
                j.look(extra)
            if "crashes" not in off and n % 2 == 1:
                c.look()
            if n % 12 == 0:
                lv.look(off)
        except Exception as e:
            print(json.dumps({"error": str(e)[:200]}), flush=True)
        if once:
            return 0
        n += 1
        time.sleep(5)
        try:                                 # the app that started this is gone: so is this (a restart starts a new one)
            if n % 3 == 0 and parent:
                import psutil
                if not psutil.pid_exists(parent):
                    return 0
        except Exception:
            pass


main.off, main.extra = set(), set()

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
