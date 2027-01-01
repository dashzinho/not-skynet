"""How busy the PC is, and what Assistant may use of it: one watcher (the voice daemon runs it), followed by the voice, the
ears and the background jobs, so his models adapt to what you are doing (a game, a render, a big build) on their own.

Readings: the graphics card from NVIDIA's own library (nvml.dll, part of the driver), the processor and memory from
Windows itself, all through ctypes: microseconds each, no process started, nothing to install. Without an NVIDIA card
the card reads None and the GPU models are simply never used.

The natural voice (Chatterbox) is kept as much as possible: a game does not mind it being loaded, only the card's
memory running out, and its work comes in bursts of a fraction of a second while he speaks. So levels follow the
card's FREE MEMORY, not how busy it is (busy only lowers his priority, so a game's frames always come first):
  0 normal      the natural voice (1.8 GB of the card) and the ears (1.2 GB); another language's model (2.8 GB)
                only around the lines that need it
  1 tight       under 2 GB free: the other-language model goes, none is loaded
  2 short       under 0.8 GB free: the natural voice goes too; its Kokoro twin speaks
  3 full        under 0.4 GB free: the ears leave the card as well
With a game in front he lets go sooner, at 3 / 1.5 / 0.8 GB free: a game that runs out of the card's
memory stutters well before the card reads full, and its frames come before his voice. A game that leaves most of the
card idle (a manager game, a card game) has frames to spare: there the ordinary limits hold, and he keeps his voice.
A level goes up after 20 seconds (a median: a spike is ignored) and comes down one step after 60 calm seconds, only
when the memory that step reloads is free with room to spare, so letting a model go never makes it come straight back.
Processor: "cpu_heavy" (heavy background work waits). Memory (RAM): "ram_short" (no extra model is loaded, idle ones
are let go) and "ram_critical" (the natural voice is let go too); each clears only once RAM_BACK is free again.
State: state/live/resources.json, read with snapshot() / gpu_level()."""
import ctypes, json, os, statistics, time
import notskynet_paths as P

STATE_FILE = P.data("resources.json")
MODE_FILE = P.data("resources-mode.json")      # his choice by voice (engine/run/pcmode.js): auto, low, max (game mode went on 27 Dec 2026: auto does it by itself)
MODES = {"auto": None, "low": 3, "max": 0}  # the level a mode holds (None: the watcher decides)
GB = 1024 ** 3

# free graphics memory (GB, median over the window) under which each level starts
UP = {1: 2.0, 2: 0.8, 3: 0.4}
# coming down from a level: this much free (GB) for what the lower level loads, with room to spare: what it loads,
# plus the bar it must stay above afterwards, plus a margin
# (1 -> 0: the other-language model may load again, 2.8 GB; 2 -> 1 reloads the voice, 1.8 GB; 3 -> 2 the ears, 1.2 GB)
DOWN = {1: 4.0, 2: 3.2, 3: 2.0}
# the same with a game in front: the game keeps more of the card to itself
UP_GAME = {1: 3.0, 2: 1.5, 3: 0.8}
DOWN_GAME = {1: 4.5, 2: 4.0, 3: 2.5}
HEAVY, LIGHT = 80, 60  # % busy (median): from here a game needs the card, below that it does not; between, as it was
WINDOW = 10            # readings (every 2 s: 20 s)
CALM = 60              # seconds of calm before stepping down
CPU_BUSY = 85          # % (median): heavy background work waits
RAM_SHORT = 1.5        # GB free: no extra model is loaded, idle ones are let go
RAM_CRITICAL = 0.7     # GB free: the natural voice's process goes too (it holds a few GB of RAM): Kokoro speaks
RAM_BACK = 3.0         # GB free before what was let go for memory comes back (no flapping)
IDLE_RAM_SHARE = 0.2   # idle: a loaded model is let go when less than this share of the PC's memory is free


def idle_ram_floor(snap, least=2.5):
    """Free memory (GB) under which an idle model lets go of its memory. A loaded model costs nothing while there is
    room, but "room" depends on the PC: 2.5 GB free is plenty of slack on none of them, and on a 16 GB one the
    3 GB the natural voice holds is what the person's own programs are missing. So: a fifth of the PC's memory free,
    and never less than `least`."""
    total = (snap or {}).get("ram_total_gb") or 0
    return max(least, IDLE_RAM_SHARE * total)


class _Memory(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


class _Util(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class Card:
    """The first NVIDIA card. read() -> (busy %, free GB, total GB) or None."""

    def __init__(self):
        self.lib = self.dev = None
        try:
            lib = ctypes.CDLL("nvml.dll") if os.name == "nt" else ctypes.CDLL("libnvidia-ml.so.1")
            if lib.nvmlInit_v2() != 0:
                return
            dev = ctypes.c_void_p()
            if lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(dev)) != 0:
                return
            self.lib, self.dev = lib, dev
        except (OSError, AttributeError):
            pass

    def read(self):
        if self.lib is None:
            return None
        m, u = _Memory(), _Util()
        if self.lib.nvmlDeviceGetMemoryInfo(self.dev, ctypes.byref(m)) != 0:
            return None
        if self.lib.nvmlDeviceGetUtilizationRates(self.dev, ctypes.byref(u)) != 0:
            return None
        return float(u.gpu), m.free / GB, m.total / GB


class _FileTime(ctypes.Structure):
    _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]


class _MemStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32), ("total", ctypes.c_ulonglong),
                ("avail", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong), ("page_avail", ctypes.c_ulonglong),
                ("virt_total", ctypes.c_ulonglong), ("virt_avail", ctypes.c_ulonglong), ("ext", ctypes.c_ulonglong)]


class Machine:
    """The processor and memory. read() -> (processor busy % since the last read, free memory GB) or None, and leaves
    in `commit` what every program together has reserved and the most Windows can give now (GB)."""
    commit = None

    def __init__(self):
        self.k, self.last = None, None
        if os.name == "nt":
            try:
                self.k = ctypes.windll.kernel32
            except (OSError, AttributeError):
                self.k = None

    def _times(self):
        i, k, u = _FileTime(), _FileTime(), _FileTime()
        if not self.k.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u)):
            return None
        v = lambda t: (t.hi << 32) | t.lo
        return v(i), v(k), v(u)          # kernel time includes idle time

    def read(self):
        if self.k is None:
            return None
        t = self._times()
        if t is None:
            return None
        busy = None
        if self.last:
            di, dk, du = (t[0] - self.last[0]), (t[1] - self.last[1]), (t[2] - self.last[2])
            total = dk + du
            busy = 100.0 * (total - di) / total if total > 0 else 0.0
        self.last = t
        ms = _MemStatus()
        ms.length = ctypes.sizeof(_MemStatus)
        if not self.k.GlobalMemoryStatusEx(ctypes.byref(ms)):
            return None
        self.total = ms.total / GB
        self.commit = ((ms.page_total - ms.page_avail) / GB, ms.page_total / GB)
        return busy, ms.avail / GB


class Governor:
    """Turns graphics card readings into a level. feed(busy, free, own_busy, game) every 2 s; own_busy: Assistant
    himself was using the card in that moment (speaking or transcribing), so its busy % is not counted as someone
    else's; game: a game is in front, and he lets go sooner (UP_GAME)."""

    def __init__(self, now=time.monotonic):
        self.now, self.level, self.busy, self.free = now, 0, [], []
        self.calm_since, self.reason = None, "normal"
        self.heavy = True                               # the game in front needs the card (until it is seen that it does not)

    def feed(self, busy, free, own_busy=False, game=False):
        if not own_busy:
            self.busy = (self.busy + [busy])[-WINDOW:]
        if not game:
            self.heavy = True
        elif len(self.busy) >= 3:
            m = statistics.median(self.busy)
            self.heavy = m >= HEAVY or (self.heavy and m >= LIGHT)
        up, down = (UP_GAME, DOWN_GAME) if game and self.heavy else (UP, DOWN)
        self.free = (self.free + [free])[-WINDOW:]
        if len(self.free) < 3:
            return self.level
        b = statistics.median(self.busy) if self.busy else 0.0
        f = statistics.median(self.free)
        want = 0
        for lv in (3, 2, 1):
            if f < up[lv]:
                want = lv
                break
        if want > self.level:                            # under pressure: step straight to where it should be
            self.level, self.calm_since = want, None
            self.reason = f"the graphics card is nearly full ({f:.1f} GB free)"
        elif want < self.level:
            if f >= down[self.level]:
                self.calm_since = self.calm_since or self.now()
                if self.now() - self.calm_since >= CALM:
                    self.level -= 1                      # one step at a time
                    self.calm_since = None
                    self.reason = "room again" if self.level == 0 else f"easing: {f:.1f} GB free"
            else:
                self.calm_since = None
        else:
            self.calm_since = None
        return self.level


def the_games(snap):
    """While a game is open what is not used leaves the PC to it, however much is free; not at full power."""
    return bool(snap.get("playing")) and snap.get("mode") != "max"


class Playing:
    """The game being played, also while they look at something else for a moment (27 Dec 2026: every look away from a game
    set his screen turning again, up to 0.7 GB of the card, and gave his voice its five minutes back). It counts until
    the game is closed, or has not been in front for STAYS seconds: left open and forgotten it holds nothing back."""
    STAYS = 30 * 60

    def __init__(self, exe_of, now=time.monotonic):
        self.exe_of, self.now, self.exe, self.pid, self.at = exe_of, now, None, 0, 0.0

    def feed(self, game, pid):
        if game:
            self.exe, self.pid, self.at = game, pid, self.now()
        elif self.exe and (self.now() - self.at > self.STAYS or self.exe_of(self.pid) != self.exe):
            self.exe = None
        return self.exe


class Watcher:
    """All of it together: tick() every 2 s returns (snapshot, changed); written when something changed, or every 10 s."""

    def __init__(self, now=time.monotonic):
        self.card, self.machine, self.gov = Card(), Machine(), Governor(now)
        self.cpu, self.ram, self.written, self.snap = [], [], 0.0, {}
        self.assistant, self.game = None, None          # his own use (Procs.usage), the game in front (set by the caller)
        self.playing = None                              # ...and the one that is open, in front or not (Playing)
        self.mode, self.mode_mtime = "auto", None
        self.short = self.critical = False

    def read_mode(self):
        try:
            mt = os.path.getmtime(MODE_FILE)
        except OSError:
            self.mode = "auto"
            return self.mode
        if mt != self.mode_mtime:
            self.mode_mtime = mt
            try:
                v = json.load(open(MODE_FILE, encoding="utf-8")).get("mode")
                self.mode = v if v in MODES else "auto"
            except (OSError, ValueError, AttributeError):
                self.mode = "auto"
        return self.mode

    def tick(self, own_busy=False):
        mode = self.read_mode()
        g, m = self.card.read(), self.machine.read()
        if g is not None:
            self.gov.feed(g[0], g[1], own_busy, game=bool(self.game))
        if m is not None and m[0] is not None:
            own = (self.assistant or {}).get("cpu") or 0.0
            self.cpu = (self.cpu + [max(0.0, m[0] - own)])[-WINDOW:]      # what the others use, not him
        cpu = statistics.median(self.cpu) if self.cpu else None
        if m is not None:
            self.ram = (self.ram + [m[1]])[-5:]
        ram = statistics.median(self.ram) if self.ram else None    # 10 s: a brief dip is ignored
        if ram is not None:
            if ram < RAM_CRITICAL:
                self.short = self.critical = True
            elif ram < RAM_SHORT:
                self.short = True
            elif ram >= RAM_BACK:
                self.short = self.critical = False
        commit = self.machine.commit
        snap = {"gpu": g is not None, "level": self.gov.level if g is not None else None, "reason": self.gov.reason,
                "gpu_busy": None if g is None else round(g[0]), "gpu_free_gb": None if g is None else round(g[1], 2),
                "gpu_total_gb": None if g is None else round(g[2], 1), "cpu_busy": None if cpu is None else round(cpu),
                "ram_free_gb": None if ram is None else round(ram, 2),
                "ram_total_gb": round(getattr(self.machine, "total", 0) or 0, 1) or None,
                "commit_gb": None if commit is None else round(commit[0], 1), "commit_limit_gb": None if commit is None else round(commit[1], 1),
                "cpu_heavy": bool(cpu is not None and cpu >= CPU_BUSY) or bool(self.game), "ram_short": self.short,
                "ram_critical": self.critical, "game": self.game, "playing": self.playing or self.game, "assistant": self.assistant}
        snap["mode"] = mode                          # a game: only his priority drops (his voice stays)
        if MODES.get(mode) is not None and g is not None:   # his choice by voice holds the level
            snap["level"] = MODES[mode]
            snap["reason"] = f"{mode} mode"
        if mode == "max":
            snap["ram_short"] = False                # full power: only critical memory still lets the voice go
        keys = ("level", "cpu_heavy", "ram_short", "ram_critical", "game", "playing", "mode")
        changed = any(snap[k] != self.snap.get(k) for k in keys)
        self.snap = snap
        if changed or time.time() - self.written >= 10:
            write(snap)
            self.written = time.time()
        return snap, changed


def write(snap):
    tmp = STATE_FILE + ".tmp"
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({**snap, "at": time.time()}, fh)
        os.replace(tmp, STATE_FILE)
    except OSError:
        pass


def snapshot(max_age=30):
    """What the watcher last saw, or None when it is not running (then decide on your own)."""
    try:
        with open(STATE_FILE, encoding="utf-8") as fh:
            s = json.load(fh)
        return s if time.time() - float(s["at"]) <= max_age else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def gpu_level(max_age=30):
    s = snapshot(max_age)
    return None if not s or s.get("level") is None else int(s["level"])


# ---------------- Assistant's own processes: what he uses, and keeping out of a game's way ----------------
class _ProcEntry(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("usage", ctypes.c_uint32), ("pid", ctypes.c_uint32),
                ("heap", ctypes.c_size_t), ("module", ctypes.c_uint32), ("threads", ctypes.c_uint32),
                ("parent", ctypes.c_uint32), ("prio", ctypes.c_long), ("flags", ctypes.c_uint32),
                ("exe", ctypes.c_wchar * 260)]


class _MemCounters(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32), ("peak_ws", ctypes.c_size_t), ("ws", ctypes.c_size_t),
                ("a", ctypes.c_size_t), ("b", ctypes.c_size_t), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t)]


class _Rect(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


class _MonInfo(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("mon", _Rect), ("work", _Rect), ("flags", ctypes.c_uint32)]


BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe", "arc.exe"}
SHELL = {"explorer.exe", "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe", "lockapp.exe"}
# 15 Dec 2026, a week of logs: "game chrome.exe" fifteen times, pythonw.exe and spotify.exe three times each. A
# maximised browser with a busy card counted as a game (so did any window that fills its screen), and a game means
# the stricter limits on the card and his processes lowered, which pushed his speech to the stand-in voice. These are
# never a game: a browser (a full-screen video in one included), a music player, Python's own windows (his orb and
# his screen are pythonw.exe; the ones in his process tree are already left out by front()), the Windows shell, what
# plays a film or shows a picture. (Not applicationframehost.exe: games from the Store run in it too.)
VIEWERS = {"stremio.exe", "stremio-shell-ng.exe", "vlc.exe", "microsoft.media.player.exe", "photos.exe", "snippingtool.exe"}
NOT_GAMES = BROWSERS | SHELL | VIEWERS | {"pythonw.exe", "python.exe", "spotify.exe"}
BELOW_NORMAL, NORMAL = 0x00004000, 0x00000020


class Procs:
    """Assistant's process tree (the server and everything it started: ears, voice, natural voice, the session and its
    tools), what it uses (memory, processor), the app in front, and process priority. Windows only; elsewhere empty."""

    def __init__(self, root):
        self.root, self.cpu_last, self.lowered = root, {}, set()
        self.ok = os.name == "nt"
        if self.ok:
            self.k, self.ps, self.u = ctypes.windll.kernel32, ctypes.windll.psapi, ctypes.windll.user32
            self.k.OpenProcess.restype = ctypes.c_void_p
            self.k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
            self.u.GetForegroundWindow.restype = ctypes.c_void_p
            self.u.MonitorFromWindow.restype = ctypes.c_void_p

    def _all(self):
        snap = self.k.CreateToolhelp32Snapshot(0x2, 0)
        res = {}
        try:
            e = _ProcEntry()
            e.size = ctypes.sizeof(_ProcEntry)
            ok = self.k.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(e))
            while ok:
                res[e.pid] = (e.parent, e.exe.lower())
                ok = self.k.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(e))
        finally:
            self.k.CloseHandle(ctypes.c_void_p(snap))
        return res

    def tree(self):
        """[(pid, exe)] of Assistant: the root and all its descendants."""
        if not self.ok:
            return []
        allp = self._all()
        kids = {}
        for pid, (parent, exe) in allp.items():
            kids.setdefault(parent, []).append(pid)
        res, todo = [], [self.root]
        while todo:
            p = todo.pop()
            if p in allp and all(p != q for q, _ in res):
                res.append((p, allp[p][1]))
                todo.extend(kids.get(p, []))
        return res

    def usage(self, procs):
        """Of these processes: the memory they use and the memory they have reserved (GB: after trim_memory only the
        second still shows a loaded model), processor (% of the whole PC, since the last call), and the biggest."""
        ram, private, cpu_time, top, now = 0.0, 0.0, 0, [], time.monotonic()
        for pid, exe in procs:
            h = self.k.OpenProcess(0x1000 | 0x0010, False, pid)     # query limited information, VM read
            if not h:
                continue
            try:
                mc = _MemCounters()
                mc.cb = ctypes.sizeof(_MemCounters)
                if self.ps.GetProcessMemoryInfo(ctypes.c_void_p(h), ctypes.byref(mc), mc.cb):
                    ram += mc.ws / GB
                    private += mc.pagefile / GB
                    top.append((round(mc.ws / GB, 2), exe))
                c, x, kt, ut = _FileTime(), _FileTime(), _FileTime(), _FileTime()
                if self.k.GetProcessTimes(ctypes.c_void_p(h), ctypes.byref(c), ctypes.byref(x), ctypes.byref(kt), ctypes.byref(ut)):
                    t = ((kt.hi << 32) | kt.lo) + ((ut.hi << 32) | ut.lo)
                    last = self.cpu_last.get(pid)
                    if last:
                        cpu_time += t - last[0]
                    self.cpu_last[pid] = (t, now)
            finally:
                self.k.CloseHandle(ctypes.c_void_p(h))
        span = now - getattr(self, "_span_at", now)
        self._span_at = now
        cores = os.cpu_count() or 1
        cpu = 100.0 * (cpu_time / 1e7) / (span * cores) if span > 0 else 0.0
        return round(ram, 2), round(private, 2), round(cpu, 1), sorted(top, reverse=True)[:4]

    def front(self, mine=()):
        """The app in front if it fills its screen (a game, a full-screen video) or is one of Steam's games, in a window too: its exe name, else None.
        mine: Assistant's own processes (from tree()), so his windows are never taken for a game."""
        self.front_pid = 0
        if not self.ok:
            return None
        hwnd = self.u.GetForegroundWindow()
        if not hwnd:
            return None
        r = _Rect()
        if not self.u.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(r)):
            return None
        mi = _MonInfo()
        mi.size = ctypes.sizeof(_MonInfo)
        if not self.u.GetMonitorInfoW(ctypes.c_void_p(self.u.MonitorFromWindow(ctypes.c_void_p(hwnd), 2)), ctypes.byref(mi)):
            return None
        m = mi.mon
        pid = ctypes.c_uint32()
        self.u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
        if not (r.l <= m.l and r.t <= m.t and r.r >= m.r and r.b >= m.b) and not steams(self._path(pid.value)):
            return None
        if pid.value in {p for p, _ in mine}:
            return None                                   # his own window
        exe, self.front_pid = self._exe(pid.value), pid.value
        return None if not exe or exe in SHELL else exe

    def _exe(self, pid):
        """One process's exe name, without listing them all."""
        return os.path.basename(self._path(pid)).lower()

    def _path(self, pid):
        h = self.k.OpenProcess(0x1000, False, pid)
        if not h:
            return ""
        try:
            buf, n = ctypes.create_unicode_buffer(520), ctypes.c_uint32(520)
            if self.k.QueryFullProcessImageNameW(ctypes.c_void_p(h), 0, buf, ctypes.byref(n)):
                return buf.value
            return ""
        finally:
            self.k.CloseHandle(ctypes.c_void_p(h))

    def lower(self, procs, on, keep_cpu=()):
        """While a game runs: all of Assistant yields to it on the graphics card (Windows' GPU scheduler: its frames go
        first) and on the processor, except `keep_cpu` (the ears and the voice player: they use almost none, and
        starving them would miss "Hey Assistant" or crackle). Restored when the game is gone."""
        cpu = BELOW_NORMAL if on else NORMAL
        gpu = 1 if on else 2                       # D3DKMT scheduling priority: below normal / normal
        gdi = getattr(ctypes.windll, "gdi32", None)
        for pid, _ in procs:
            if on == (pid in self.lowered):
                continue
            h = self.k.OpenProcess(0x0200 | 0x0400, False, pid)   # set / query information
            if not h:
                continue
            try:
                if pid not in keep_cpu:
                    self.k.SetPriorityClass(ctypes.c_void_p(h), cpu)
                try:
                    gdi.D3DKMTSetProcessSchedulingPriorityClass(ctypes.c_void_p(h), gpu)
                except (AttributeError, OSError):
                    pass
                (self.lowered.add if on else self.lowered.discard)(pid)
            finally:
                self.k.CloseHandle(ctypes.c_void_p(h))
        if not on:
            self.lowered.clear()


def steams(path):
    """A program that lives in one of Steam's game folders (any drive)."""
    return "/steamapps/common/" in str(path or "").replace("\\", "/").lower()


def game_of(front, gpu_busy=None):
    """The program in front as a game (its exe name), or None: `front` is what Procs.front() gave (a window that
    fills its screen or is a Steam game, and is not his own). gpu_busy is no longer asked: a busy card made a browser a game."""
    exe = str(front or "").lower()
    return None if not exe or exe in NOT_GAMES else exe


def trim_memory():
    """Hand back the memory this process no longer touches. Loading a model leaves gigabytes behind that are never
    read again (24 Nov 2026, measured: the natural voice held 3.3 GB after loading and speaks from 0.12 GB; what it
    does need comes straight back, a fraction of a second on the first line). Windows only; elsewhere nothing."""
    if os.name != "nt":
        return False
    try:
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        return bool(ctypes.windll.psapi.EmptyWorkingSet(ctypes.c_void_p(k.GetCurrentProcess())))
    except (OSError, AttributeError):
        return False


def set_mode(mode):
    if mode not in MODES:
        return False
    os.makedirs(os.path.dirname(MODE_FILE), exist_ok=True)
    with open(MODE_FILE + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"mode": mode, "at": time.time()}, fh)
    os.replace(MODE_FILE + ".tmp", MODE_FILE)
    return True


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:2] == ["mode"]:
        ok = len(sys.argv) > 2 and set_mode(sys.argv[2])
        print(json.dumps({"ok": bool(ok), "mode": sys.argv[2] if ok else None, "modes": list(MODES)})); sys.exit(0 if ok else 2)
    s = snapshot(60)
    if not s:
        print(json.dumps({"ok": False, "why": "the watcher is not running (it runs with his voice)"})); sys.exit(1)
    j = s.get("assistant") or {}
    say = (f"Assistant uses {j.get('ram_gb', '?')} GB of memory, with {j.get('private_gb', '?')} GB reserved, and {j.get('cpu', '?')}% of the processor across "
           f"{j.get('processes', '?')} processes. ")
    if s.get("gpu"):
        say += (f"The graphics card is {s.get('gpu_busy')}% busy with {s.get('gpu_free_gb')} GB of "
                f"{s.get('gpu_total_gb')} free; level {s.get('level')} ({['normal', 'tight', 'short', 'full'][s.get('level') or 0]}). ")
    if s.get("game"):
        say += f"A game is in front ({s['game']}): he keeps out of its way. "
    if s.get("mode") and s["mode"] != "auto":
        say += f"{s['mode'].title()} mode is on (say 'automatic mode' to let him decide again). "
    print(json.dumps({"ok": True, "say": say.strip(), **s}, ensure_ascii=False))
