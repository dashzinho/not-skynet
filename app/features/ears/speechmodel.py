"""The speech models of the built-in recogniser: which ones this PC uses, whether they are here, and fetching them.

    venv\\Scripts\\python.exe app\\features\\ears\\speechmodel.py [--card]            fetch what is missing, saying how far it is
    venv\\Scripts\\python.exe app\\features\\ears\\speechmodel.py [--card] --check    only say; exit code 0 all here, 2 something missing

--card: this PC has an NVIDIA card, so the big model is wanted too (the small one hears during games and rest). They go
where faster-whisper looks for them (the Hugging Face cache in the user's profile), and a download that was cut
short is carried on. While fetching, each line is "MB so far / MB in all / name", for install.ps1 to show.

Why (22 Dec 2026): they came by themselves at the first start, 0.5 or 1.6 GB with nothing on the screen, after the
installer had said "Done" and told the person to talk: he was deaf for minutes and nobody knew why."""
import os
import sys
import threading

SMALL = "small"                     # on the processor
BIG = "large-v3-turbo"              # on an NVIDIA card
MB = {SMALL: 464, BIG: 1545}        # said when the model's own page cannot be asked


def wanted(card, setting=None):
    """The models this PC uses, the one he hears with first. None when hearing is someone else's (a service, an engine)."""
    kind, _, rest = str(setting or "whisper").strip().partition(":")
    if kind.lower() != "whisper":
        return []
    return [rest.strip() or BIG, SMALL] if card else [SMALL]


def _hub(name):
    from faster_whisper.utils import _MODELS
    return name if "/" in name else _MODELS.get(name, "")


def here(name):
    """Is this model on this PC, whole?"""
    try:
        from faster_whisper.utils import download_model
        f = os.path.join(download_model(name, local_files_only=True), "model.bin")
        return os.path.getsize(f) > 1e6
    except Exception:
        return False


def _size(folder):
    n = 0
    for d, _, files in os.walk(folder):
        for f in files:
            try:
                n += os.lstat(os.path.join(d, f)).st_size
            except OSError:
                pass
    return n


def fetch(name, say=print, every=1.0):
    """Fetch one model, saying how far it is. Raises what went wrong."""
    from faster_whisper.utils import download_model
    from huggingface_hub import constants
    repo, total = _hub(name), MB.get(name, 0)
    try:
        from huggingface_hub import HfApi
        info = HfApi().model_info(repo, files_metadata=True, timeout=10)
        total = round(sum(s.size or 0 for s in info.siblings if s.rfilename.endswith((".bin", ".json", ".txt"))) / 1e6) or total
    except Exception:
        pass
    folder = os.path.join(constants.HF_HUB_CACHE, "models--" + repo.replace("/", "--"))
    failed, done = [], threading.Event()

    def get():
        try:
            download_model(name)
        except Exception as e:
            failed.append(e)
        done.set()
    threading.Thread(target=get, daemon=True).start()
    last = -1
    while not done.wait(every):
        got = min(round(_size(folder) / 1e6), total)
        if got != last:
            last = got
            say(f"{got} / {total} / {name}")
    if failed:
        raise failed[0]
    say(f"{total} / {total} / {name}")


def main(argv):
    try:
        import notskynet_paths as P
    except ImportError:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "core", "engine", "settings"))
        import notskynet_paths as P
    lack = [n for n in wanted("--card" in argv, P.settings().get("hearingEngine")) if not here(n)]
    if "--check" in argv:
        print(f"missing: {', '.join(lack)}, about {sum(MB.get(n, 0) for n in lack)} MB" if lack else "here")
        return 2 if lack else 0
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    bad = 0
    for n in lack:
        try:
            fetch(n, say=lambda t: print(t, flush=True))
        except Exception as e:
            bad = 3
            print(f"could not fetch {n} ({type(e).__name__}: {str(e)[:160]})", flush=True)
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
