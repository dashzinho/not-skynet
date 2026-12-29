"""Is another app using the microphone? Asked by the activity watcher (features/presence/activity.py) and the ears (ears/openconv.py)."""
import re
import winreg

MIC_KEY = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"


def mic_user():
    """Another app is using the microphone right now (a call, a voice chat). Windows records this per app.
    Returns that app's name, or ''. Assistant's own listener (python) is ignored."""
    def scan(path):
        try:
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            return ""
        i = 0
        while True:
            try:
                name = winreg.EnumKey(k, i)
            except OSError:
                return ""
            i += 1
            if name == "NonPackaged":
                hit = scan(path + "\\" + name)
                if hit:
                    return hit
                continue
            try:
                sk = winreg.OpenKey(k, name)
                stop, _ = winreg.QueryValueEx(sk, "LastUsedTimeStop")
                start, _ = winreg.QueryValueEx(sk, "LastUsedTimeStart")
            except OSError:
                continue
            if stop == 0 and start:
                app = name.split("#")[-1]
                app = re.sub(r"\.exe$", "", app, flags=re.I).split("_")[0]
                if not re.search(r"python|assistant", app, re.I):
                    return app
    return scan(MIC_KEY)
