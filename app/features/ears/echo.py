"""Echo cancellation for the ears: Assistant's own voice taken out of the microphone before anything else hears it.

Without it his voice comes back through the speakers as loudly as the person's, so the listener has to transcribe the
microphone twice a second while he talks and compare the words with what he is saying, to tell the two apart. With
it, what is left in the microphone while he talks is the room and the person (offline trial, 23 Nov 2026: his own
voice 39 dB quieter, the voice detector at 0% on it instead of 96%; a voice over it still detected).

How: the voice (voice/tts_daemon.py) sends every block it plays, as 16 kHz samples, to a local port this module
listens on (state/run/echo.port). Each 10 ms of microphone goes through WebRTC's echo canceller (livekit.rtc.apm, the
one browsers use in calls) together with the 10 ms that was played. The canceller finds the delay between the two
by itself.

Optional: needs the `livekit` package and "echoCancel": true in settings.json. Without either, or if anything here
fails, the microphone is passed through untouched and the listener works as before."""
import collections, os, socket, time
import numpy as np
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

RATE, FRAME = 16000, 160           # 10 ms at the microphone's rate
PORT_FILE = P.data("run", "echo.port")
BACKLOG = 40                        # played frames kept waiting at most (0.4 s): beyond that the two clocks have drifted


class Echo:
    def __init__(self, emit=lambda *a, **k: None):
        self.emit, self.ok, self.why = emit, False, ""
        self.ref = collections.deque()
        self.part = np.zeros(0, np.int16)
        self.last_ref = 0.0
        self.e_in = self.e_out = 0.0
        self.frames = 0
        self.room = 0.0                     # how loud the room is while he is silent (a slow average of the microphone's energy)
        try:
            from livekit import rtc
            self.rtc = rtc
            self.apm = rtc.AudioProcessingModule(echo_cancellation=True, noise_suppression=False, high_pass_filter=True, auto_gain_control=False)
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.bind(("127.0.0.1", 0))
            self.sock.setblocking(False)
            os.makedirs(os.path.dirname(PORT_FILE), exist_ok=True)
            with open(PORT_FILE, "w") as f:
                f.write(str(self.sock.getsockname()[1]))
            self.ok = True
        except Exception as e:                       # the package is not there, or its library would not load
            self.why = f"{type(e).__name__}: {str(e)[:120]}"

    def _pump(self):
        """What the voice has played since the last look, cut into 10 ms frames."""
        got = False
        while True:
            try:
                data = self.sock.recv(65536)
            except (BlockingIOError, OSError):
                break
            got = True
            a = np.concatenate([self.part, np.frombuffer(data[: len(data) // 2 * 2], np.int16)])
            n = len(a) // FRAME
            for i in range(n):
                self.ref.append(a[i * FRAME:(i + 1) * FRAME])
            self.part = a[n * FRAME:]
        if got:
            self.last_ref = time.monotonic()
        while len(self.ref) > BACKLOG:
            self.ref.popleft()
        return got

    def clean(self, chunk):
        """A microphone chunk (int16, a multiple of 10 ms) with his own voice taken out. On any failure: the chunk as it
        came, and echo cancellation switched off for this run."""
        if not self.ok:
            return chunk
        try:
            self._pump()
            out = np.empty_like(chunk)
            rtc, zeros = self.rtc, None
            for i in range(0, len(chunk) - FRAME + 1, FRAME):
                if self.ref:
                    r = self.ref.popleft(); played = True
                else:
                    zeros = zeros if zeros is not None else np.zeros(FRAME, np.int16)
                    r = zeros; played = False
                self.apm.process_reverse_stream(rtc.AudioFrame(r.tobytes(), RATE, 1, FRAME))
                fr = rtc.AudioFrame(chunk[i:i + FRAME].tobytes(), RATE, 1, FRAME)
                self.apm.process_stream(fr)
                o = np.frombuffer(bytes(fr.data), np.int16)
                out[i:i + FRAME] = o
                if played:                           # how much quieter the microphone got while he was talking
                    self.e_in += float(np.mean(chunk[i:i + FRAME].astype(np.float32) ** 2)); self.e_out += float(np.mean(o.astype(np.float32) ** 2)); self.frames += 1
                elif not self.frames:                # silent, and not between two of his sentences: the room as it is
                    en = float(np.mean(chunk[i:i + FRAME].astype(np.float32) ** 2))
                    self.room = en if not self.room else self.room + 0.01 * (en - self.room)
            tail = len(chunk) % FRAME
            if tail:
                out[-tail:] = chunk[-tail:]
            if self.frames >= 100 and time.monotonic() - self.last_ref > 1.0:      # he stopped talking: one line for the log
                cut = 10 * np.log10(max(self.e_out, 1.0) / max(self.e_in, 1.0))
                # over_room_db: how much louder the microphone was while he talked than the room before. His voice can
                # only be taken out down to the room: with a film playing (little above the room) a small cut is all
                # there is to cut, not a fault (24 Nov 2026: 13 "poor" stretches of 66, all from one evening with a video on).
                over = 10 * np.log10(max(self.e_in / self.frames, 1.0) / max(self.room, 1.0)) if self.room else None
                self.emit("echo", seconds=round(self.frames / 100, 1), quieter_db=round(float(-cut), 1), **({"over_room_db": round(float(over), 1)} if over is not None else {}))
                self.e_in = self.e_out = 0.0; self.frames = 0
            return out
        except Exception as e:
            self.ok, self.why = False, f"{type(e).__name__}: {str(e)[:120]}"
            self.emit("error", message=f"echo cancellation stopped ({self.why}): the microphone is used as it is")
            return chunk


def wanted():
    try:
        return P.settings().get("echoCancel") is True
    except Exception:
        return False
