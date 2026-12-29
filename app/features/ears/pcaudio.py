"""Is the microphone hearing the PC's own loudspeakers? A video, a film, a stream, a call on speaker: their sound comes
out of this PC, so its loudness over time is known here (the output's level meter), and when the microphone's
loudness rises and falls with it, what the microphone hears is the loudspeakers, not him. No audio is kept or
compared, only two series of levels, one number per 80 ms.

(1 Dec 2026: a video said something like the wake word twice and forty seconds of its narrator became two requests.
Measured that evening with the video playing: the two series matched at 0.81, one block apart.)

    feed(chunk)                    every microphone block goes through here (listener.get_chunk)
    from_speakers(blocks)          (True/False, how alike 0..1, how loud the PC was) over the last so many blocks

Nothing here can raise: without the meter (no pycaw, no output device) it always answers "no"."""
import collections, math, time

BLOCK_S = 0.08
KEEP = int(150 / BLOCK_S)                 # two and a half minutes of levels
ALIKE = 0.62                              # the series match this well: it is the loudspeakers
QUIET_OUT = 0.006                         # the output's mean peak under this: nothing is playing

_mic = collections.deque(maxlen=KEEP)
_out = collections.deque(maxlen=KEEP)
_meter = {"obj": None, "tried": 0.0}


def _get_meter():
    """The default output's level meter; looked for again every half minute when it is not there (a device that
    changed, a headset plugged in)."""
    now = time.monotonic()
    if _meter["obj"] is None and now - _meter["tried"] > 30:
        _meter["tried"] = now
        try:
            from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
            import comtypes
            from comtypes import CLSCTX_ALL, cast, POINTER
            try:
                comtypes.CoInitialize()        # this thread may not be the one that first loaded comtypes
            except Exception:
                pass
            dev = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0, 1)
            _meter["obj"] = cast(dev.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None), POINTER(IAudioMeterInformation))
        except Exception:
            _meter["obj"] = None
    return _meter["obj"]


def feed(chunk):
    try:
        import numpy as np
        m = _get_meter()
        peak = 0.0
        if m is not None:
            try:
                peak = float(m.GetPeakValue())
            except Exception:
                _meter["obj"] = None                 # the device went away: found again later
        _mic.append(float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2))))
        _out.append(peak)
    except Exception:
        pass


def _corr(a, b):
    n = len(a)
    if n < 8:
        return 0.0
    ma, mb = sum(a) / n, sum(b) / n
    da = [x - ma for x in a]; db = [x - mb for x in b]
    den = math.sqrt(sum(x * x for x in da) * sum(x * x for x in db))
    return sum(x * y for x, y in zip(da, db)) / den if den else 0.0


def alike(mic, out):
    """How well the microphone's loudness follows the output's, allowing the sound up to a quarter of a second to
    cross the room and the buffers: the best match over those delays, 0..1."""
    lm = [math.log1p(x) for x in mic]
    lo = [math.log1p(x * 1000.0) for x in out]
    best = 0.0
    for lag in range(0, 4):
        best = max(best, _corr(lm[lag:], lo[:len(lo) - lag] if lag else lo))
    return max(0.0, best)


def from_speakers(blocks):
    """Over the last `blocks` blocks: (is it the loudspeakers, how alike, how loud the PC was)."""
    try:
        n = max(8, min(int(blocks), len(_mic)))
        mic, out = list(_mic)[-n:], list(_out)[-n:]
        loud = sum(out) / len(out) if out else 0.0
        if len(mic) < 8 or loud < QUIET_OUT:
            return False, 0.0, round(loud, 3)
        a = alike(mic, out)
        return a >= ALIKE, round(a, 2), round(loud, 3)
    except Exception:
        return False, 0.0, 0.0

