"""Is another app using the microphone? Asked by the activity watcher (features/presence/activity.py) and the ears (ears/openconv.py).

30 Dec 2026: this read Windows' own list of who used the microphone (the registry), which Windows no longer keeps up
everywhere, so a call was never seen. The sound sessions are asked instead (7 ms): only one that is recording at this
moment counts. A launcher or a voice chat at rest has one that is not."""
import re

import psutil

RECORDING = 1            # (AudioSessionStateActive)
# he himself, and what records all day, call or no call: noise filters, mixers, replay and recording programs
NO_CALL = re.compile(r"python|assistant|noise ?suppression|nvidia broadcast|nvcontainer|krisp|sonar|voicemeeter|voicemod|audiodg|^obs(?:32|64)?$", re.I)


def _sessions():
    """(state, process id) of every sound session on a microphone that is plugged in. Plain numbers: what Windows
    handed out is let go before mic_user leaves COM."""
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioSessionControl2, IAudioSessionManager2
    out = []
    mics = AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(1, 1)          # (recording; plugged in and on)
    for i in range(mics.GetCount()):
        try:
            found = mics.Item(i).Activate(IAudioSessionManager2._iid_, CLSCTX_ALL, None).QueryInterface(IAudioSessionManager2).GetSessionEnumerator()
            for k in range(found.GetCount()):
                s = found.GetSession(k).QueryInterface(IAudioSessionControl2)
                out.append((s.GetState(), s.GetProcessId()))
        except Exception:
            continue                 # (one that went away meanwhile hides none of the others)
    return out


def mic_user():
    """Another app is using the microphone right now (a call, a voice chat): its name, or ''. '' too when it cannot be
    known. From any thread, and COM is left as it was found."""
    try:
        import comtypes
    except Exception:
        return ""
    try:
        comtypes.CoInitialize()
        mine = True
    except OSError:                  # (the thread is in COM already, in the other way: that works as well)
        mine = False
    try:
        for state, pid in _sessions():
            if state != RECORDING or not pid:
                continue
            try:
                app = re.sub(r"\.exe$", "", psutil.Process(pid).name(), flags=re.I)
            except (psutil.Error, ValueError):
                continue
            if not NO_CALL.search(app):
                return app
        return ""
    except Exception:
        return ""
    finally:
        if mine:
            comtypes.CoUninitialize()
