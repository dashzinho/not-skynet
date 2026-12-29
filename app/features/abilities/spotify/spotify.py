"""Spotify: spotify.py <command> [args]. Every command prints one line of JSON. Built on Spotify's own command-line
tool (spotify_cli.exe, shipped with the Store app): what is playing and where, search, queue, devices, library,
volume. When that does not start something, spotify.ps1 clicks the play button in the desktop app (works on Spotify Free).
A change is read back wherever Spotify's tool can read it; where it cannot, the answer says `confirmed: false`.
A device has its own volume steps (64 on a PC), so 40 can read as 39. The queue list also holds what follows in the album or
playlist: `provider` tells them apart. Only `folder list --recursive` has the names of their playlists. `playlist get` also takes
an album (its songs) and a podcast (its episodes, newest first). The tool's `history` answered "HTTP request failed" every time
(25 Dec 2026), so nothing is built on it, and it cannot list their Liked Songs (`open liked songs`, then `rows`). How far a song is, shuffle and repeat are read from Windows (the media session Spotify
gives it), only while it plays on this PC. Not Spotify's web interface: its rules do not allow control by voice.
`spotify.py commands` lists them all."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import appkit as K  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

app = K.App('spotify', process='Spotify.exe', title_re=None, launch=['uri:spotify:'])
cli = K.Cli(app, __file__, timeout=60)

HERE = os.path.dirname(os.path.abspath(__file__))
PS1 = os.path.join(HERE, "spotify.ps1")
KINDS = ["track", "album", "artist", "playlist", "show", "episode", "audiobook"]
LIKED = {"uri": "spotify:collection:tracks", "name": "Liked Songs"}


def _exe():
    for p in (os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WindowsApps\spotify_cli.exe"), shutil.which("spotify_cli")):
        if p and os.path.exists(p):
            return p
    raise K.AppError("Spotify's command-line tool (spotify_cli) is not installed", hint="it comes with the Spotify app from the Microsoft Store; update Spotify")


READS = {"now-playing", "search", "lookup", "me", "status", ("library", "list"), ("library", "contains"), ("playlist", "get"), ("queue", "list")}


def sp(*args, timeout=25):
    """Run spotify_cli with JSON output; its answer, or AppError with what it said."""
    reads = args[:2] in READS or args[0] in READS
    try:
        for left in (1, 0) if reads else (0,):                    # (now and then its connection drops: a read is simply asked again)
            r = subprocess.run([_exe(), *map(str, args), "--format", "json"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout, creationflags=0x08000000)
            if r.returncode == 0 or not left or "connection failed" not in (r.stderr or ""):
                break
    except subprocess.TimeoutExpired:
        raise K.AppError(f"Spotify did not answer '{args[0]}' in {timeout} s", hint="is Spotify running and signed in? (status)")
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        msg = (r.stderr or out or "no answer").strip().splitlines()[-1][:300]
        raise K.AppError(f"Spotify refused '{' '.join(map(str, args))}': {msg}", hint="status says whether it is running and signed in")
    if not out:
        return {}
    try:
        return json.loads(out)
    except ValueError:
        return {"text": out[:500]}


def ps1(*args):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", PS1, *args], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=45, creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        return "FAILED Spotify's window did not answer in 45 s"
    line = ((r.stdout or "").strip().splitlines() or ["FAILED no answer"])[-1]
    return line


SESSION = r"""
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); $ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$task=[System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | select -First 1
function W($op,$type) { $t=$task.MakeGenericMethod($type).Invoke($null,@($op)); $t.Wait(); $t.Result }
$m=W ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
$s=$m.GetSessions() | ? { $_.SourceAppUserModelId -like 'Spotify*' } | select -First 1
if (-not $s) { '{}'; exit }
$i=$s.GetPlaybackInfo(); $t=$s.GetTimelineProperties(); $p=W ($s.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
$at=$t.Position.TotalSeconds; if ("$($i.PlaybackStatus)" -eq 'Playing') { $at+=([DateTimeOffset]::Now-$t.LastUpdatedTime).TotalSeconds }
@{title=$p.Title; at=[int]$at; of=[int]$t.EndTime.TotalSeconds; shuffle=$i.IsShuffleActive; repeat="$($i.AutoRepeatMode)"} | ConvertTo-Json -Compress
"""


def session():
    """What Windows knows of Spotify's own playback on this PC: title, at and of (seconds), shuffle, repeat. {} when it says nothing."""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SESSION], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=10, creationflags=0x08000000, stdin=subprocess.DEVNULL)
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, OSError, IndexError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _here(x):
    """Is that device this PC? (Windows knows only of what plays here.)"""
    return str(x.get("device") or "").endswith("(this PC)")


def _clock(s):
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _place(x):
    """{at, of, left} of what `now` said, when Windows tells of the same song."""
    d = session() if x.get("what") and (_here(x) or not x.get("device")) else {}      # (paused, no device is named)
    if not d.get("of") or not d.get("title") or K.fold(d["title"]) not in K.fold(x["what"]):
        return {}
    at = max(0, min(int(d["at"]), int(d["of"])))
    return {"at": _clock(at), "of": _clock(d["of"]), "left": _clock(d["of"] - at), "left_seconds": d["of"] - at}


def _both(*fns):
    """Independent reads side by side; their answers in order (the first error is raised)."""
    with ThreadPoolExecutor(len(fns)) as pool:
        return [f.result() for f in [pool.submit(fn) for fn in fns]]


def _until(ask, good, tries=6, pause=0.35):
    """Ask until the answer is good, a few times; the last answer (counted, not timed: each ask takes a quarter of a second)."""
    got = ask()
    for _ in range(tries - 1):
        if good(got):
            break
        time.sleep(pause)
        got = ask()
    return got


def now(retries=2):
    """What is playing and on which device. Between two tracks Spotify briefly reports nothing: ask again."""
    cur, dev = _both(lambda: (sp("now-playing") or {}).get("currently_playing"), _active_device)
    if not cur and retries:
        cur = _until(lambda: (sp("now-playing") or {}).get("currently_playing"), bool, tries=retries + 1, pause=0.7)
    if not cur:
        return {"playing": False, "what": None, "device": dev}
    kind = (cur.get("uri") or "").split(":")[1] if ":" in (cur.get("uri") or "") else None
    return {"playing": bool(cur.get("is_playing")), "what": cur.get("description"), "uri": cur.get("uri"),
            "from": cur.get("context_description"), "device": dev, **({"ad": True} if kind == "ad" else {})}


def _closed(e):
    return "not running" in str(e).lower()


def _now_or_start():
    """What plays now. Spotify closed: it is started once and waited for (only for what they asked to hear or see)."""
    try:
        return now(retries=0)
    except K.AppError as e:
        if not _closed(e):
            raise
    sp("open")

    def ask():
        try:
            return now(retries=0)
        except K.AppError as e:
            if _closed(e):
                return None
            raise
    got = _until(ask, lambda x: x is not None, tries=25, pause=0.6)
    if got is None:
        raise K.AppError("Spotify was started but does not answer yet", hint="is it signed in? (spotify-status)")
    return got


def _device_list():
    return [x for x in (sp("devices", "list").get("devices") or []) if x.get("name")]


def _active_device():
    try:
        d = _device_list()
    except K.AppError:
        return None
    return next((_called(x) for x in d if x.get("is_active")), None)


def _called(x):
    return x["name"] + (" (this PC)" if x.get("is_self") else "")


THIS_PC = ("this pc", "pc", "my pc", "the pc", "here", "computer", "this computer", "my computer", "the computer")
PHONE = ("phone", "my phone", "the phone", "mobile", "my mobile")


def _device(name):
    """One device by the name they said: its own name, part of it, "this PC", or "phone" when there is one phone."""
    ds, q = _device_list(), K.fold(name).removesuffix(" (this pc)")
    hit = [x for x in ds if K.fold(x["name"]) == q]
    if not hit and q in THIS_PC:
        hit = [x for x in ds if x.get("is_self")]
    if not hit and q in PHONE:
        hit = [x for x in ds if "phone" in K.fold(x.get("device_type"))]
    hit = hit or [x for x in ds if q and q in K.fold(x["name"])]
    if len(hit) != 1:
        raise K.AppError(f"{'no' if not hit else 'more than one'} device called '{name}'", seen=[_called(x) for x in (hit or ds)],
                         hint="a phone or speaker shows up once Spotify is open on it")
    return hit[0]


def _undo(what, run, say):
    """What "undo that" runs to put back what was just changed (app/features/abilities/pc/undo.py): the way back of what is not asked about."""
    _undo_note("command", what, run=[os.path.relpath(os.path.abspath(__file__), K.P.ROOT), *map(str, run)], say=say)


def _undo_note(kind, what, **data):
    try:
        sys.path.insert(0, os.path.join(K.P.ABILITIES, "pc"))
        import undo
        undo.note(kind, what, **data)
    except Exception:
        pass


def _attended():
    """What takes something of theirs away without a question is for a person who is there to say "undo that"."""
    if K.testing():
        raise K.AppError("a test round never takes away or renames what is theirs: nothing done")
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        raise K.AppError("a run nobody attends does not take away or rename what is theirs: nothing done", hint="report it; the conversation does it when they ask")


def _hits(q, kind, limit=5):
    return [{"uri": i.get("uri"), "name": i.get("name"), "by": ", ".join(i.get("artists") or []) or i.get("author")}
            for i in sp("search", q, "--type", kind, "--limit", limit).get(kind + "s") or []]


def _find(words, kind):
    """The best match for their words in the whole of Spotify: the first result of the kind asked (a track by default)."""
    q = " ".join(words).strip()
    if q.startswith("spotify:"):
        return {"uri": q, "name": q}
    items = _hits(q, kind)
    if not items:
        raise K.AppError(f"nothing on Spotify for '{q}' ({kind})", hint="try other words, or --type artist|album|playlist")
    if kind == "playlist":                                 # (Discover Weekly, a daylist: Spotify's own, not someone's copy of that name)
        return next((x for x in items if K.fold(x["name"]) == _bare(q) and K.fold(x["by"]) == "spotify"), items[0])
    return items[0]


@cli.command("now", "what is playing, from where, on which device (this PC, a phone, a speaker), and on this PC how far it is and how long is left", safe=True, launch=False, example=[])
def _now(a):
    x = now()
    return {**x, **{k: v for k, v in _place(x).items() if k != "left_seconds"}}


def _plays(uri, target, before, x):
    """Is this answer of `now` what was asked for? (Another version of the same song has another link but the same title.)"""
    if not x.get("playing"):
        return False
    if uri.startswith(("spotify:track:", "spotify:episode:")):
        # (a song of that name that was on already is not what they asked for)
        return x.get("uri") == uri or (target["name"] != uri and K.fold(target["name"]) in K.fold(x.get("what"))
                                       and (not before.get("playing") or x.get("uri") != before.get("uri")))
    return (not before.get("playing") or x.get("from") != before.get("from") or K.fold(x.get("from")) == K.fold(target["name"])
            or not x.get("from") and x.get("uri") != before.get("uri"))


def _start(target, device=None, before=None):
    """Start a link: Spotify's own tool, then its own "show and play", then the green play button."""
    uri, before = target["uri"], before or _now_or_start()
    if target["name"] == uri:                               # a bare link: what plays is recognised by its name
        try:
            target = {**target, "name": (sp("lookup", uri).get("entities") or [{}])[0].get("name") or uri}
        except K.AppError:
            pass
    dev = _device(device) if device else None
    here = lambda x: not dev or x.get("device") == _called(dev)
    good = lambda x: _plays(uri, target, before, x) and here(x)
    ways = [("spotify_cli", ["play", uri, *(["--device", dev["name"]] if dev else [])])]
    if not dev:
        ways.append(("shown and played", ["navigate", uri, "--play"]))
    said, taken = "", False
    for via, args in ways:
        try:
            sp(*args)
            taken = True
        except K.AppError as e:
            said = str(e)
            continue
        after = _until(lambda: now(retries=0), lambda x: good(x) or x.get("ad"), tries=8 if dev else 6)
        if after.get("ad") and here(after):
            return {"asked": target, **after, "via": via, "note": "an advert plays first (Spotify Free); what they asked for should follow"}
        if good(after):
            return {"asked": target, **after, "via": via}
    if dev:
        raise K.AppError(f"could not start {target['name']} on {_called(dev)}" + (": Spotify took it, but it does not show as playing there" if taken else f": {said}"),
                         hint="open Spotify on that device, or play it here and `move-to` it")
    line = ps1("-Uri", uri)                                 # the old way: the green play button
    if line.startswith("FAILED"):
        line = ps1("-Uri", uri, "-RealClick")
        if line.startswith("FAILED"):
            raise K.AppError(f"could not start {target['name']}: {line[7:]}", hint="Spotify may be showing a dialog; `shot` shows its window")
    after = _until(lambda: now(retries=0), good, tries=4)
    if not after.get("playing"):
        raise K.AppError(f"could not start {target['name']}: nothing is playing", hint="Spotify may be showing a dialog; `shot` shows its window")
    return {"asked": target, **after, "via": "play button", **({} if good(after) else {"warning": f"what plays ({after.get('what')}) may not be what they asked for: check it"})}


@cli.command("play", "play a song (or --type album|artist|playlist|show|episode|audiobook) by name or spotify: link; a playlist of their own comes before "
             "anyone else's; --device <name>: on that speaker, phone or PC; no words = their Liked Songs",
             launch=False, args=[("words", {"nargs": "*"}), ("--type", {"choices": KINDS, "default": "track"}), ("--device", {"default": None})])
def _play(a):
    q, before = _bare(" ".join(a.words)), _now_or_start()       # (closed, Spotify can neither search nor say which playlists are theirs)
    if not a.words and a.type != "track":
        raise K.AppError(f"say which {a.type}: nothing changed", hint="no words and no --type plays their Liked Songs")
    if not a.words or q in ("liked songs", "likes", "liked", "favourites", "favorites") and (a.type == "playlist" or q == "liked songs"):
        return _start(dict(LIKED), a.device, before)
    if a.type == "playlist":
        return _start(_playlist_to_hear(a.words), a.device, before)
    return _start(_find(a.words, a.type), a.device, before)


def _ui():
    import spotify_ui
    return spotify_ui


@cli.command("open", "show a page in Spotify without playing: a link, \"liked songs\", or a name with --type album|artist|playlist|show; nothing = just Spotify",
             launch=False, args=[("words", {"nargs": "*"}), ("--type", {"choices": KINDS, "default": "playlist"})])
def _open(a):
    _now_or_start()                                        # no page named: just make sure Spotify is up, and shown
    q = " ".join(a.words).strip()
    if not q:
        sp("open")
        return {"opened": "Spotify"}
    t = {"uri": q, "name": q} if q.startswith("spotify:") else dict(LIKED) if _bare(q) in ("liked songs", "liked", "likes") else _target(a.words, a.type)
    sp("navigate", t["uri"])
    return {"opened": t["name"], "uri": t["uri"], **({"by": t["by"]} if t.get("by") else {})}


@cli.command("rows", "the track rows on the page now showing in Spotify, with their real numbers (reads the window, no screenshot)",
             safe=True, launch=False)
def _rows(a):
    ui = _ui()
    try:
        name, rs = ui.rows(ui.readable(wait=3)[0])
    except ui.UiError as e:
        raise K.AppError(str(e), hint=e.hint)
    return {"list": name, "rows": [{"n": r["n"], "title": r["title"], "artist": r["artist"]} for r in rs]}


def _list(name):
    """The link of a list by what they call it: Liked Songs, a playlist of theirs, or a spotify: link as it is."""
    if name.startswith("spotify:"):
        return name
    return LIKED["uri"] if _bare(name) in ("liked songs", "liked", "likes") else _playlist([name])["uri"]


@cli.command("play-row", "play the Nth song of a list, inside that list (--list <spotify: link, or the name of their playlist>, or the page now showing). "
             "Number = the # in the app. It never restarts Spotify: when its rows cannot be read, a song of a playlist is started by itself, and anything else is refused with what to do",
             launch=False, args=[("n", {"type": int}), ("--list", {"default": None})])
def _playrow(a):
    before, uri = _now_or_start(), _list(a.list) if a.list else None
    ui = _ui()
    want, was = None, None
    if (uri or "").startswith("spotify:playlist:"):         # (which song that is, is known before the window is touched)
        rs = _tracks({"uri": uri}, 1, a.n - 1)[1] if a.n > 0 else []
        if not rs:
            raise K.AppError(f"that playlist has no song number {a.n}")
        want = rs[0]["title"]
    elif uri:
        was = ui.looks()
    if uri:
        sp("navigate", uri)
        time.sleep(1.5)                                     # (the list that was there before must be gone: its rows have numbers too)
        same = was and _until(ui.looks, lambda x: x and x != was) in (None, was)
        if same and not (uri == LIKED["uri"] and _bare(was[0]) == "liked songs"):
            raise K.AppError("Spotify's page did not change to that list, so its rows may be another list's: nothing played",
                             hint="if it is the list that is showing, run play-row without --list")
    try:
        got = ui.play_row(a.n, want)
    except ui.UiError as e:
        if not (uri or "").startswith("spotify:playlist:"):
            raise K.AppError(str(e), hint=e.hint)
        _, rs = _tracks({"uri": uri}, 1, a.n - 1)
        if not rs:
            raise K.AppError(f"that playlist has no song number {a.n}")
        return {**_start({"uri": rs[0]["uri"], "name": rs[0]["title"], "by": rs[0]["by"]}), "inside_list": False,
                "note": "the song plays by itself, not inside the list: the rows of Spotify's window could not be read (`a11y`, after telling them, makes them readable)"}
    title = K.fold(got["title"])[:12]
    after = _until(lambda: now(retries=0), lambda x: x.get("playing") and K.fold(x.get("what")).startswith(title))
    res = {"clicked": got, **after}
    if not (after.get("playing") and K.fold(after.get("what")).startswith(title)):
        res["warning"] = f"what plays ({after.get('what')}) does not match row {a.n} ({got['title']}): check it"
    return res


@cli.command("a11y", "make the rows of Spotify's page readable: if they are not, Spotify is closed and started again with accessibility on (the music stops for a moment)", launch=False, example=[])
def _a11y(a):
    ui = _ui()

    def show():                                             # a page with rows: without one there is nothing to tell it by
        sp("open")
        sp("navigate", LIKED["uri"])
    try:
        win, h = ui.ensure_a11y(show)
    except ui.UiError as e:
        raise K.AppError(str(e), hint=e.hint)
    return {"readable": True}


def _transport(cli_args, ps1_action, good):
    """good(before, after): did it happen. Asked of Spotify's tool, then with the media keys."""
    before = _now_or_start() if ps1_action == "resume" else now(retries=0)
    if before.get("ad") and ps1_action in ("next", "prev"):
        raise K.AppError("an advert is playing: Spotify Free does not skip it", hint="say it goes on after the advert")
    if ps1_action in ("pause", "resume") and before.get("what") and good(before, before):       # already so: a media key would turn it the other way round
        return {**before, "already": True}
    try:
        sp(*cli_args)
        after = _until(lambda: now(retries=0), lambda x: good(before, x))
        if good(before, after):
            return {**after, "via": "spotify_cli"}
        if ps1_action == "prev":                            # (a second "previous" from a key would go one further back)
            return {**after, "via": "spotify_cli", "note": "the same song: it went back to its start (`previous` again goes to the one before), or there is none before it"}
        said = None                                         # it took it: a key on top could skip a second song
    except K.AppError as e:
        if _closed(e):
            raise
        said = str(e)
    if said is None:
        raise K.AppError(f"Spotify did not {ps1_action}: it took it, but nothing changed", hint=f"now: {before.get('what')} on {before.get('device')}; look with `now` before trying again")
    if not _here(before):                                   # (a key is for this PC: Windows would give it to another program, a video say)
        raise K.AppError(f"Spotify did not {ps1_action}: {said}", hint=f"it plays on {before.get('device') or 'no device'}")
    line = ps1("-Action", ps1_action)                 # media keys to the desktop app: the old way
    after = _until(lambda: now(retries=0), lambda x: good(before, x), tries=3)
    if good(before, after):
        return {**after, "via": "media keys"}
    if ps1_action == "prev" and not line.startswith("FAILED"):
        return {**after, "via": "media keys", "note": "the same song: it went back to its start, or there is none before it"}
    raise K.AppError(f"Spotify did not {ps1_action}", hint=f"now: {after.get('what')} on {after.get('device')}; media keys said: {line}")


@cli.command("pause", "pause", launch=False)
def _pause(a):
    return _transport(["pause"], "pause", lambda b, x: not x["playing"])


@cli.command("resume", "carry on playing", launch=False)
def _resume(a):
    return _transport(["resume"], "resume", lambda b, x: x["playing"])


@cli.command("next", "skip to the next track", launch=False)
def _next(a):
    return _transport(["next"], "next", lambda b, x: bool(x.get("uri")) and x["uri"] != b.get("uri"))


@cli.command("previous", "back to the previous track (or the start of this one)", launch=False)
def _prev(a):
    return _transport(["previous"], "prev", lambda b, x: bool(x.get("uri")) and x["uri"] != b.get("uri"))


MUTED = os.path.join(K.P.STATE, "spotify-muted.json")      # {device: its volume before "mute"}


@cli.command("volume", "Spotify's own volume (the device's, not the PC's): 0 to 100, up, down, +15, -15, mute, unmute; no word = what it is now. "
             "--by: how much up or down is (10); --device: another device than the one playing", launch=False,
             args=[("level", {"nargs": "?", "default": None}), ("--by", {"type": int, "default": 10}), ("--device", {"default": None})])
def _volume(a):
    want = str(a.level).lower().rstrip("%") if a.level is not None else None
    if want is not None and not re.fullmatch(r"[+-]?\d{1,3}|up|down|mute|unmute", want):
        raise K.AppError("volume is 0 to 100, up, down, +15, -15, mute or unmute")
    ds = _device_list()
    x = _device(a.device) if a.device else next((d for d in ds if d.get("is_active")), None) or next((d for d in ds if d.get("is_self")), None)
    if not x:
        raise K.AppError("nothing is playing on any device, so there is no volume to change", hint="play something first, or --device <name>", seen=[_called(d) for d in ds])
    was = x.get("volume")
    if want is None:
        return {"volume": was, "device": _called(x)}
    if (x.get("capabilities") or {}).get("disable_volume"):
        raise K.AppError(f"{_called(x)} does not let Spotify change its volume", hint="on this PC: the PC's own volume; elsewhere: on the device itself")
    step = int(want) if want[0] in "+-" else {"up": abs(a.by), "down": -abs(a.by)}.get(want)
    kept = K.P.read_json(MUTED, {}) or {}
    if want == "unmute" and was:                            # it is not muted: left as it is
        return {"volume": was, "device": _called(x), "already": True}
    if (step is not None or want == "unmute") and not isinstance(was, (int, float)):
        raise K.AppError(f"Spotify does not say how loud {_called(x)} is", hint="give a level: volume 40")
    level = 0 if want == "mute" else kept.get(x["name"], 50) if want == "unmute" else max(0, min(100, was + step)) if step is not None else int(want)
    if level > 100:
        raise K.AppError("volume is 0 to 100")
    if want == "mute" and was:
        K.P.write_kept(MUTED, {**kept, x["name"]: was})
    if level == was:
        return {"volume": was, "device": _called(x), "already": True}
    sp("devices", "volume", round(level / 100, 2), x["name"])
    # (a device has its own steps, 64 of them on this app: 40 may read as 39 or 41)
    read = lambda: next((d.get("volume") for d in _device_list() if d["name"] == x["name"]), None)
    got = _until(read, lambda v: v is not None and abs(v - level) <= 4)
    if got is None or abs(got - level) > 4:
        raise K.AppError(f"the volume of {_called(x)} is {got}, not {level}", hint="a phone or speaker can refuse it: change it there")
    if was is not None:
        _undo(f"Spotify's volume on {_called(x)}", ["volume", was, "--device", x["name"]], f"Spotify is back at {was} percent.")
    return {"volume": got, "was": was, "device": _called(x)}


# Spotify's tool takes these but has no way to read them: the answer says so instead of claiming it was checked.
UNREAD = {"confirmed": False, "note": "Spotify accepted it; its tool cannot read this back"}


def _read_back(what, want):
    """{} when Windows says it is so (music on this PC); else that it could not be read."""
    if not _here({"device": _active_device()}):
        return UNREAD
    return {} if what(_until(session, lambda d: what(d) == want, tries=3)) == want else UNREAD


@cli.command("shuffle", "shuffle on or off", launch=False, args=[("mode", {"choices": ["on", "off"]})])
def _shuffle(a):
    sp("shuffle", a.mode)
    return {"shuffle": a.mode, **_read_back(lambda d: d.get("shuffle"), a.mode == "on")}


@cli.command("repeat", "repeat off, context (the album/playlist) or track", launch=False, args=[("mode", {"choices": ["off", "context", "track"]})])
def _repeat(a):
    sp("repeat", a.mode)
    return {"repeat": a.mode, **_read_back(lambda d: d.get("repeat") or None, {"off": "None", "context": "List", "track": "Track"}[a.mode])}


# ---------------------------------------------------------------- the sleep timer
# Spotify's tool has none. The app's own schedule keeps the time and runs `sleep --stop` then: nothing waits in the
# background, a restart does not lose it, and it is on the list of what is planned.
SCHEDULE = os.path.join(K.P.CONFIG, "schedule.json")
TIMER = "Spotify sleep timer"


class _schedule_file:
    """The schedule, changed by one command at a time (the lock is the one the WhatsApp ability takes for the same file)."""
    def __enter__(self):
        import msvcrt
        os.makedirs(K.P.STATE, exist_ok=True)
        self.f = open(os.path.join(K.P.STATE, "whatsapp-files.lock"), "a+")
        for _ in range(100):
            try:
                self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1); break
            except OSError:
                time.sleep(0.05)
        else:                                               # (written without it, another ability's entry could be lost)
            self.f.close()
            raise K.AppError("the schedule is being written by something else: nothing changed", hint="try again in a moment")
        return self

    def __exit__(self, *a):
        import msvcrt
        try:
            self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        self.f.close()

    @staticmethod
    def read():
        if not os.path.exists(SCHEDULE):
            return []
        try:
            with open(SCHEDULE, encoding="utf-8-sig") as f:
                v = json.load(f)
        except (OSError, ValueError):
            v = None
        if not isinstance(v, list):
            raise K.AppError("the schedule file cannot be read, so nothing was changed", hint="fix self/settings/schedule.json first (it must be a JSON list)")
        return v


def _timer(entries):
    """When the sleep timer that is set goes off, or None."""
    for e in entries:
        if isinstance(e, dict) and e.get("name") == TIMER:
            try:
                at = dt.datetime.strptime(f"{e.get('on')} {e.get('at')}", "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            if at > dt.datetime.now() - dt.timedelta(minutes=1):
                return at
    return None


def _when(text):
    """"30", "30m", "1h30": from now; "22:30": a time of day (tomorrow's when it has passed)."""
    t, now_ = "".join(str(text).lower().split()), dt.datetime.now()
    m = re.fullmatch(r"(\d{1,2}):(\d\d)", t)
    if m and int(m[1]) < 24 and int(m[2]) < 60:
        at = now_.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
        return at if at > now_ else at + dt.timedelta(days=1)
    m = re.fullmatch(r"(?:(\d+)h(?:ours?|rs?)?)?(?:(\d+)(?:m|mins?|minutes?)?)?", t)
    mins = int(m[1] or 0) * 60 + int(m[2] or 0) if m else 0
    if not 1 <= mins <= 24 * 60:
        raise K.AppError(f"'{text}' is not a time to stop at", hint="minutes (30), 1h30, or a time of day (22:30), within a day")
    at = now_ + dt.timedelta(minutes=mins)
    return at.replace(second=0, microsecond=0) + dt.timedelta(minutes=1 if at.second >= 30 or mins == 1 else 0)      # (the schedule keeps whole minutes)


AFTER = os.path.join(K.P.STATE, "spotify-after.json")      # {"uri", "what"}: the song after which the music stops, {} when none


def _stop_after_this():
    if K.testing():
        raise K.AppError("a test round sets no timer: nothing done")
    x = now()
    if not x.get("playing") or not x.get("uri") or x.get("ad"):
        raise K.AppError("no song is playing, so there is none to stop after")
    had = _sleep(cli.parser().parse_args(["sleep"]))
    if had.get("stops_at"):                                 # one timer at a time
        _sleep(cli.parser().parse_args(["sleep", "--cancel"]))
    K.P.write_kept(AFTER, {"uri": x["uri"], "what": x["what"]})
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "sleep", "--after", x["uri"]], creationflags=0x08000000 | 0x00000200, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _undo("the sleep timer", ["sleep", "--cancel"], "The sleep timer is off.")
    return {"stops_after": x["what"], **{k: v for k, v in _place(x).items() if k == "left"}, **({"replaces": had["stops_at"]} if had.get("stops_at") else {})}


def _wait_for_the_end(uri):
    """Runs by itself, at most three hours: pauses as soon as another song begins. Taken off, or paused by them and changed, it only ends."""
    end = time.time() + 3 * 3600
    ours = lambda: (K.P.read_json(AFTER, {}) or {}).get("uri") == uri
    x = {"uri": uri}
    while time.time() < end and ours():
        try:
            x = now(retries=0)
        except K.AppError as e:
            if _closed(e):
                break
        if x.get("uri") and x["uri"] != uri and not x.get("ad"):
            if x.get("playing"):
                _transport(["pause"], "pause", lambda b, y: not y["playing"])
            break
        left = _place(x).get("left_seconds") if x.get("playing") else None
        time.sleep(0.4 if left is not None and left <= 3 else min(20, left - 3) if left is not None else 2)
    if ours():
        K.P.write_kept(AFTER, {})
    return {"stopped": True}


@cli.command("sleep", "the sleep timer: stop the music in 30 (minutes), 1h30, or at 22:30, or --song: after this one; no time = when it is set to stop; --cancel takes it off. One at a time: a new one replaces it",
             launch=False, args=[("when", {"nargs": "?", "default": None}), ("--cancel", {"action": "store_true"}), ("--song", {"action": "store_true", "help": "stop when the song that plays now ends"}),
                   ("--after", {"default": None, "help": "what --song leaves running: waits for the end of that song"}), ("--stop", {"action": "store_true", "help": "what the schedule runs at that time"})])
def _sleep(a):
    if a.after:
        return _wait_for_the_end(a.after)
    if a.song:
        return _stop_after_this()
    after = K.P.read_json(AFTER, {}) or {}
    if after and (a.cancel or a.when or a.stop):
        K.P.write_kept(AFTER, {})
    if after and a.when is None and not a.stop:
        return {"cancelled": True} if a.cancel else {"set": True, "stops_after": after.get("what")}
    if a.stop:
        try:
            r = _transport(["pause"], "pause", lambda b, x: not x["playing"])
        except K.AppError as e:
            if not _closed(e):
                raise
            r = {"playing": False}                          # Spotify was closed meanwhile: there is nothing to stop
    elif a.when is None and not a.cancel:
        at = _timer(_schedule_file.read())
        return {"set": bool(at), **({"stops_at": f"{at:%H:%M}", "in_minutes": round((at - dt.datetime.now()).total_seconds() / 60)} if at else {})}
    at = _when(a.when) if a.when and not (a.stop or a.cancel) else None
    if at and K.testing():
        raise K.AppError("a test round sets no timer: nothing done")
    with _schedule_file() as f:
        entries = f.read()
        had = _timer(entries)
        keep = [e for e in entries if not (isinstance(e, dict) and e.get("name") == TIMER)]
        if at:
            keep.append({"name": TIMER, "on": f"{at:%Y-%m-%d}", "at": f"{at:%H:%M}", "within": 10, "run": ["{ABILITY:spotify}/spotify.py", "sleep", "--stop"]})
        if keep != entries:
            K.P.write_kept(SCHEDULE, keep)
    if a.stop:
        return {**r, "stopped": True}
    if not at:
        return {"cancelled": bool(had), **({} if had else {"note": "no sleep timer was set"})}
    _undo("the sleep timer", ["sleep", f"{had:%H:%M}"] if had else ["sleep", "--cancel"], f"The music stops at {had:%H:%M} again." if had else "The sleep timer is off.")
    return {"stops_at": f"{at:%H:%M}", "day": f"{at:%Y-%m-%d}", **({"replaces": f"{had:%H:%M}"} if had else {}), "note": "it works while the assistant runs"}


@cli.command("search", "search Spotify: tracks by default, or --type", safe=True, launch=False,
             args=[("words", {"nargs": "+"}), ("--type", {"choices": KINDS, "default": "track"}), ("--limit", {"type": int, "default": 5})],
             example=["bohemian", "rhapsody"])
def _search(a):
    return {"results": _hits(" ".join(a.words), a.type, a.limit)}


def _title(t):
    by = t.get("artists") or t.get("artist") or t.get("author") or ""
    return f"{t.get('name') or t.get('title')} - {', '.join(by) if isinstance(by, list) else by}".removesuffix(" - ")


def _next_tracks():
    return sp("queue", "list").get("next_tracks") or []


def _queued(ts):
    """The songs somebody put in the queue, with their places: what follows them anyway (the rest of the album or playlist)
    is in the same list, marked by its provider. None when this version of Spotify's tool does not say which is which."""
    if ts and not any(t.get("provider") for t in ts):
        return None
    return [(i, t) for i, t in enumerate(ts) if K.fold(t.get("provider")) == "queue"]


@cli.command("queue", "what plays next (in_queue: how many of them were put in the queue by hand)", safe=True, launch=False, args=[("--max", {"type": int, "default": 8})], example=[])
def _queue(a):
    q = sp("queue", "list")
    ts = q.get("next_tracks") or []
    mine = _queued(ts)
    return {"now": (q.get("currently_playing") or {}).get("name"), "next": [_title(t) for t in ts[:a.max]], **({"in_queue": len(mine)} if mine is not None else {})}


@cli.command("add-to-queue", "queue a song by name or link (several links at once: each is queued); --next: it plays right after this one", launch=False,
             args=[("words", {"nargs": "+"}), ("--next", {"action": "store_true"})])
def _addq(a):
    many = [{"uri": w, "name": w} for w in a.words] if all(w.startswith("spotify:") for w in a.words) else [_find(a.words, "track")]
    had = _next_tracks()
    for t in many:
        sp("queue", "add", t["uri"])
    names = lambda t: {t.get("uri"), K.fold(t.get("name"))}
    count = lambda ts, t: sum(t["uri"] in names(x) or K.fold(t["name"]) in names(x) for x in (ts if _queued(ts) is None else [y for _, y in _queued(ts)]))
    seen = lambda ts: all(count(ts, t) > count(had, t) for t in many)      # (one more than before: the album may hold the same song further on)
    ts = _until(_next_tracks, seen, tries=4)
    if a.next:
        ts = _to_the_front(many, ts)
    return {"queued": many[0] if len(many) == 1 else many, **({"plays_next": bool(ts) and ts[0].get("uri") == many[0]["uri"]} if a.next else {}), **({} if seen(ts) else {"warning": "Spotify took it, but it does not show in the queue yet: look with `queue` before adding it again"})}


def _to_the_front(many, ts):
    """Move what was just queued before everything else, in its order."""
    for t in reversed(many):
        i = next((i for i in range(len(ts) - 1, -1, -1) if ts[i].get("uri") == t["uri"] and K.fold(ts[i].get("provider") or "queue") == "queue"), None)
        if i:                                               # (None: it does not show; 0: it is there already)
            sp("queue", "move", i, 0)
            ts = _until(_next_tracks, lambda x: x and x[0].get("uri") == t["uri"], tries=4)
    return ts


@cli.command("queue-move", "move a song in what plays next: from its position in `queue` to another (1 = the next one)", launch=False,
             args=[("position", {"type": int}), ("to", {"type": int, "nargs": "?", "default": 1})])
def _qmove(a):
    q = _next_tracks()
    if not (1 <= a.position <= len(q) and 1 <= a.to <= len(q)):
        raise K.AppError(f"what plays next has {len(q)} songs", seen=[_title(t) for t in q[:10]])
    t = q[a.position - 1]
    if a.position == a.to:
        return {"already": True, "song": _title(t), "position": a.to}
    sp("queue", "move", a.position - 1, a.to - 1)
    key = lambda x: (x.get("uid"), x.get("uri"))
    there = lambda ts: len(ts) >= a.to and key(ts[a.to - 1]) == key(t)
    after = _until(_next_tracks, there, tries=4)
    if not there(after):
        raise K.AppError(f"{_title(t)} did not move there", seen=[_title(x) for x in after[:8]], hint="Spotify keeps what was queued by hand before the rest of the album or playlist")
    return {"moved": _title(t), "position": a.to, "next": [_title(x) for x in after[:5]]}


@cli.command("queue-clear", "take out every song that was put in the queue by hand (the rest of the album or playlist that plays stays); --first N: only the next N, whatever they are",
             launch=False, args=[("--first", {"type": int, "default": None})])
def _qclear(a):
    _attended()
    ts = _next_tracks()
    mine = list(enumerate(ts))[:max(0, a.first)] if a.first is not None else _queued(ts)
    if mine is None:
        raise K.AppError("Spotify does not say which of these were put in the queue and which follow anyway: nothing removed",
                         seen=[_title(t) for t in ts[:10]], hint="count the ones they queued, from the top, and use --first N")
    if not mine:
        return {"cleared": 0, "note": "nothing was put in the queue"}
    # last to first, looking again before each one: a song that ends meanwhile moves all the others up by one
    key = lambda t: (t.get("uid"), t.get("uri"), t.get("name"))
    left, gone = [t for _, t in mine], []
    top = len(left) + 1
    for _ in range(len(left) + 3):
        if not left:
            break
        cur = _next_tracks()
        i = next((i for i in range(min(top, len(cur)) - 1, -1, -1) if key(cur[i]) == key(left[-1])), None) if a.first is not None else \
            next((i for i in range(len(cur) - 1, -1, -1) if K.fold(cur[i].get("provider")) == "queue" and key(cur[i]) == key(left[-1])), None)
        t = left.pop()
        if i is None:                                       # it has played, or somebody took it out
            continue
        sp("queue", "remove", i)
        gone.append(t)
    after = _next_tracks()
    rest = _queued(after) if a.first is None else []
    uris = [t.get("uri") for t in reversed(gone)]
    if gone and all(uris):
        _undo("clearing the queue", ["add-to-queue", *uris], "The songs are back in the queue.")
    return {"cleared": len(gone), "removed": [_title(t) for t in reversed(gone)][:10], "next": [_title(t) for t in after[:3]],
            **({"warning": f"{len(rest)} are still in the queue: look with `queue`"} if rest else {})}


@cli.command("devices", "where Spotify can play (a phone, this PC, speakers) and which is active", safe=True, launch=False, example=[])
def _devices(a):
    return {"devices": [{"name": x["name"], "type": x.get("device_type"), "active": x.get("is_active"), "this_pc": x.get("is_self"), "volume": x.get("volume")}
                        for x in _device_list()]}


@cli.command("move-to", "move playback to a device (name from `devices`), e.g. this PC or their phone", launch=False, args=[("device", {"nargs": "+"})])
def _move(a):
    x = _device(" ".join(a.device))
    if not x.get("is_active"):
        sp("devices", "transfer", x["name"])
    r = _until(lambda: now(retries=0), lambda r: r.get("device") == _called(x), tries=8)
    if r.get("device") != _called(x):
        raise K.AppError(f"the music did not move to {_called(x)}: it is on {r.get('device') or 'no device'}", hint="open Spotify on that device and try again")
    return r


def _saved(uris):
    """{link: is it in their library (True, False, or None when Spotify does not say)}"""
    d = sp("library", "contains", *uris).get("contains") or {}
    return {u: d.get(u) for u in uris}


def _keep(t, on=True):
    """Put one thing into their library or take it out, and look whether it is so."""
    was = _saved([t["uri"]])[t["uri"]]
    if was is on:
        return {"already": True}
    sp("library", "add" if on else "remove", t["uri"])
    got = _until(lambda: _saved([t["uri"]])[t["uri"]], lambda v: v is on or v is None)
    if got is (not on):
        raise K.AppError(f"{t['name']} is {'still not' if on else 'still'} in their library: Spotify took it, but it did not happen")
    return {} if got is on else {**UNREAD}


@cli.command("like", "save what is playing (or a song by name) to their Liked Songs", launch=False, args=[("words", {"nargs": "*"})])
def _like(a):
    t = _target(a.words, "track")
    if not a.words and not t["uri"].startswith("spotify:track:"):
        raise K.AppError("what plays is not a song: say which one", hint="like <song name>")
    r = _keep(t)
    if not r.get("already"):
        _undo(f"liking {t['name']}", ["unlike", t["uri"]], "It is out of your Liked Songs again.")
    return {"liked": t, **r}


@cli.command("library", "their saved albums, artists, playlists (--type)", safe=True, launch=False,
             args=[("--type", {"choices": ["album", "artist", "playlist", "show", "audiobook"]}), ("--limit", {"type": int, "default": 20})],
             example=["--limit", "3"])
def _library(a):
    args = ["library", "list", "--limit", a.limit] + (["--type", a.type] if a.type else [])
    d = sp(*args)
    return {"total": d.get("total"), "items": [{"name": i.get("name"), "type": i.get("type"), "by": ", ".join(i.get("artists") or []), "uri": i.get("uri")}
                                               for i in d.get("items", [])]}


# ---------------------------------------------------------------- their library and playlists
gate = K.Confirm("spotify")           # what cannot be put back or lets others see takes their yes (two steps); the rest is undone with "undo that"
SAVE_KINDS = ["track", "album", "artist", "playlist", "show", "audiobook"]


def _mine():
    """Their playlists and folders, by name, those inside folders too (the folder list is the one place Spotify's tool gives their names)."""
    return [x for x in (sp("folder", "list", "--recursive").get("items") or []) if x.get("uri")]


def _bare(q):
    """"my Gym playlist" -> "gym" """
    return re.sub(r"^(?:my|the) +| +playlist$", "", re.sub(r"^(?:my|the) +", "", K.fold(q))).strip()


def _own(q):
    """(their playlists that go by this name, is the name exactly that)"""
    ps = [x for x in _mine() if x.get("type") == "playlist" and x.get("name")]
    for name in (K.fold(q), _bare(q)):
        hit = [x for x in ps if K.fold(x["name"]) == name]
        if name and hit:
            return hit, True
    word = _bare(q)
    whole = [x for x in ps if word and re.search(rf"(?<!\w){re.escape(word)}(?!\w)", K.fold(x["name"]))]
    return whole or [x for x in ps if word and word in K.fold(x["name"])], False


def _none_or_many(q, hit):
    seen = hit or [x for x in _mine() if x.get("type") == "playlist"]
    return K.AppError(f"{'no' if not hit else 'more than one'} playlist of theirs called '{q}'", seen=[x.get("name") for x in seen][:25],
                      hint="use the exact name, or without \"my\": `play ... --type playlist` for one that is not theirs")


def _playlist(words):
    """One of THEIR playlists by name, or any playlist by spotify: link."""
    q = " ".join(words).strip()
    if q.startswith("spotify:playlist:"):
        return {"uri": q, "name": q}
    hit, _ = _own(q)
    if len(hit) != 1:
        raise _none_or_many(q, hit)
    return {"uri": hit[0]["uri"], "name": hit[0].get("name")}


# what Spotify makes for each listener: theirs, though it is not among their playlists
FOR_THEM = re.compile(r"discover weekly|release radar|on repeat|repeat rewind|daylist|daily mix( \d)?|your top songs( \d{4})?|time capsule")


def _playlist_to_hear(words):
    """Theirs by that name first, then the catalogue; with "my" only theirs: never a stranger's in its place."""
    q = " ".join(words).strip()
    if q.startswith("spotify:"):
        return {"uri": q, "name": q}
    hit, exact = _own(q)
    if hit and (exact or len(hit) == 1):
        return {"uri": hit[0]["uri"], "name": hit[0]["name"], "theirs": True}
    if re.match(r"my .+ playlist$", K.fold(q)) or hit and K.fold(q).startswith("my "):
        made = None if hit or not FOR_THEM.fullmatch(_bare(q)) else next((x for x in _hits(_bare(q), "playlist") if K.fold(x["name"]) == _bare(q) and K.fold(x["by"]) == "spotify"), None)
        if made:                                            # ("my Discover Weekly playlist": Spotify makes it for them)
            return {**made, "theirs": False}
        raise _none_or_many(q, hit)
    return {**_find(words, "playlist"), "theirs": False, **({"theirs_like_it": [x["name"] for x in hit][:5]} if hit else {})}


def _tracks(pl, limit=50, offset=0):
    d = sp("playlist", "get", pl["uri"], "--limit", limit, "--offset", offset, timeout=40)
    rows = d.get("tracks") or d.get("items") or []
    out = []
    for i, t in enumerate(rows):
        t = t.get("track") or t
        by = t.get("artists") or t.get("artist") or ""
        out.append({"n": offset + i + 1, "title": t.get("name"), "by": ", ".join(by) if isinstance(by, list) else by, "uri": t.get("uri")})
    return d, out


@cli.command("playlists", "their playlists and folders, by name", safe=True, launch=False, example=[])
def _playlists(a):
    return {"playlists": [{"name": x.get("name"), "type": x.get("type"), "uri": x.get("uri")} for x in _mine()]}


@cli.command("playlist", "the songs of one of their playlists (or a spotify:playlist: link), numbered", safe=True, launch=False,
             args=[("name", {"nargs": "+"}), ("--limit", {"type": int, "default": 30}), ("--offset", {"type": int, "default": 0})])
def _playlist_cmd(a):
    pl = _playlist(a.name)
    d, rows = _tracks(pl, a.limit, a.offset)
    return {"playlist": d.get("name") or pl["name"], "by": d.get("owner") or d.get("author"), "total": d.get("total") or d.get("track_count") or len(rows),
            "songs": [{"n": r["n"], "title": r["title"], "by": r["by"]} for r in rows]}


@cli.command("songs", "the songs of an album, numbered (no words: the album that plays now)", safe=True, launch=False,
             args=[("words", {"nargs": "*"}), ("--limit", {"type": int, "default": 50})], example=["abbey", "road"])
def _songs(a):
    t = _target(a.words, "album")
    d, rows = _tracks(t, a.limit)
    return {"album": d.get("name") or t["name"], **({"by": t["by"]} if t.get("by") else {}), "uri": t["uri"], "total": d.get("track_count") or len(rows), "songs": rows}


@cli.command("episodes", "the newest episodes of a podcast, with their day; --play: play the newest one (or --n 2, the one before it)", launch=False,
             args=[("show", {"nargs": "+"}), ("--limit", {"type": int, "default": 5}), ("--play", {"action": "store_true"}), ("--n", {"type": int, "default": 1}), ("--device", {"default": None})])
def _episodes(a):
    before = _now_or_start() if a.play else None
    show = _find(a.show, "show")
    many = max(2, min(20, a.limit if not a.play else a.n + 2))
    d, rows = _tracks(show, many)
    if not 1 <= a.n <= len(rows):
        raise K.AppError(f"{show['name']} shows {len(rows)} episodes", hint="is that the podcast they mean? `search <words> --type show`")
    days = lambda rows: {e.get("uri"): next((str(m.get("value"))[:10] for m in e.get("metadata") or [] if m.get("field") == "release_date"), "") for e in
                         sp("lookup", *[r["uri"] for r in rows], "--fields", "release_date").get("entities") or []}
    when, total = days(rows), d.get("track_count") or 0
    day = lambda r: when.get(r["uri"]) or ""
    if day(rows[0]) and day(rows[0]) < day(rows[-1]):       # (a story told in parts lists its first episode first: the newest are at the end)
        if total > len(rows):
            rows = _tracks(show, many, max(0, total - many))[1]
            when = days(rows)
        rows = rows[::-1]
    rows = rows[:max(1, a.limit)] if not a.play else rows
    eps = [{"n": i + 1, "title": r["title"], "day": day(r) or None, "uri": r["uri"]} for i, r in enumerate(rows)]
    if a.play:
        e = eps[a.n - 1]
        return {"podcast": show["name"], "day": e["day"], **_start({"uri": e["uri"], "name": e["title"]}, a.device, before)}
    return {"podcast": show["name"], "by": show["by"], "episodes": eps}


@cli.command("is-saved", "is this song (what plays now, or one by name), album or artist in their library", safe=True, launch=False,
             args=[("words", {"nargs": "*"}), ("--type", {"choices": SAVE_KINDS, "default": "track"})], example=[])
def _is_saved(a):
    t = _in_library(a.words, a.type) if a.words else None
    if t:
        return {"item": t, "saved": True}
    t = _target(a.words, a.type) if a.type != "playlist" or not a.words else _find(a.words, "playlist")
    return {"item": t, "saved": _saved([t["uri"]])[t["uri"]]}


def _in_library(words, kind):
    """The one of that name THEY have: the first hit of a search can be another version of the song they liked, or a
    stranger's playlist. None when they have none by that name; one of the same name by someone else is only named."""
    q = " ".join(words).strip()
    if q.startswith("spotify:"):
        return {"uri": q, "name": q} if _saved([q])[q] is not False else None
    if kind == "playlist":
        hit, exact = _own(q)
        if len(hit) > 1:
            raise _none_or_many(q, hit)
        return {"uri": hit[0]["uri"], "name": hit[0]["name"]} if hit else None
    hits = [x for x in _hits(q, kind, 10) if x["uri"]]
    if not hits:
        return None
    core = lambda name: re.split(r" - | ?[(\[]", K.fold(name))[0].strip()       # ("Paper Boats - Live", "Paper Boats (Remastered)")
    same = [x for x in hits if core(x["name"]) == core(hits[0]["name"])]
    has = _saved([x["uri"] for x in same])
    who = lambda x: {w.strip() for w in K.fold(x["by"]).split(",") if w.strip()}
    theirs = [x for x in same if has[x["uri"]]]
    mine = next((x for x in theirs if not who(hits[0]) or who(x) & who(hits[0])), None)      # ("Hello" is also someone else's song)
    if theirs and not mine:
        x = theirs[0]
        raise K.AppError(f"{hits[0]['name']} by {hits[0]['by']} is not in their library, but {x['name']} by {x['by']} is: nothing changed",
                         hint=f"if they mean that one, use its link: {x['uri']}")
    return mine


@cli.command("details", "facts about a song, album or artist: length, release date, genres, plays, followers, tempo and key", safe=True, launch=False,
             args=[("words", {"nargs": "*"}), ("--type", {"choices": KINDS, "default": "track"})], example=[])
def _details(a):
    t = _target(a.words, a.type)
    d = sp("lookup", t["uri"], "--fields", "duration,genres,monthly_listeners,total_plays,followers,release_date,bpm,key,mode")
    e = (d.get("entities") or [{}])[0]
    keep = {k: (v[:300] if isinstance(v, str) else v) for k, v in e.items() if k not in ("uri", "contributors", "parent", "images", "image") and v not in (None, "", [])}
    for m in keep.pop("metadata", None) or []:             # [{"field": "bpm", "value": "88"}]
        if m.get("field") and m.get("value") not in (None, ""):
            keep[m["field"]] = m["value"]
    keep.pop("image_url", None)
    if str(keep.get("duration", "")).isdigit():
        keep["duration"] = int(keep["duration"])
    if e.get("contributors"):
        keep["by"] = ", ".join(c.get("name", "") for c in e["contributors"][:6])
    if e.get("parent"):
        keep["album"] = e["parent"].get("name")
    if isinstance(keep.get("duration"), (int, float)) and keep["duration"] > 1000:
        keep["length"] = f"{int(keep['duration'] // 60000)}:{int(keep['duration'] // 1000 % 60):02d}"
    return {"item": {"uri": t["uri"], "name": t["name"]}, "details": keep or d}


@cli.command("me", "whose Spotify this is, and the plan (free or premium)", safe=True, launch=False, example=[])
def _me(a):
    d = sp("me")
    return {"name": d.get("display_name"), "plan": d.get("product"), "country": d.get("country")}


def _target(words, kind="track"):
    if words:
        return _playlist_to_hear(words) if kind == "playlist" else _find(words, kind)
    cur = now()
    if not cur.get("uri") or cur.get("ad"):
        raise K.AppError("nothing (or an ad) is playing: say which one")
    own = cur["uri"].split(":")[1]
    if kind in (own, "track"):
        return {"uri": cur["uri"], "name": cur["what"]}
    # "this album", "this artist": the one of what plays, never the song itself in its place
    e = (sp("lookup", cur["uri"]).get("entities") or [{}])[0]
    it = (e.get("parent") if kind != "artist" else (e.get("contributors") or [None])[0]) or {}
    if not str(it.get("uri") or "").startswith(f"spotify:{kind}:"):
        raise K.AppError(f"what plays now does not say its {kind}: say which one")
    return {"uri": it["uri"], "name": it.get("name")}


@cli.command("save", "add an album, artist (follow), playlist or podcast to their library, by name or link; no words: the album (or --type artist) of what plays now (a song: `like`)", launch=False,
             args=[("words", {"nargs": "*"}), ("--type", {"choices": SAVE_KINDS, "default": "album"})])
def _save(a):
    t = _target(a.words, a.type)
    r = {"already": True} if t.get("theirs") else _keep(t)
    if not r.get("already"):
        _undo(f"saving {t['name']}", ["unlike", t["uri"], "--type", a.type], f"{t['name']} is out of your library again.")
    return {"saved": t, "type": a.type, **r}


def _seconds(text):
    """"1:30", "90", "90s", "1m30s", "1:02:03" -> seconds"""
    t = "".join(str(text).lower().split())
    if re.fullmatch(r"\d+(?::\d{1,2}){0,2}", t):
        return sum(int(v) * 60 ** i for i, v in enumerate(reversed(t.split(":"))))
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m(?:in)?)?(?:(\d+)s(?:ec)?)?", t)
    if not t or not m:
        raise K.AppError(f"'{text}' is not a place in the song", hint="1:30, or seconds (90), or --by -15")
    return int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0)


@cli.command("seek", "jump inside the song: to a time (1:30, or seconds), or --by 15 / --by -15 seconds", launch=False,
             args=[("to", {"nargs": "?"}), ("--by", {"type": int, "default": None})])
def _seek(a):
    if a.by is not None:
        sp("seek", a.by * 1000, "--relative")
        asked = {"moved_seconds": a.by}
    elif a.to:
        s = _seconds(a.to)
        sp("seek", s * 1000)
        asked = {"at": f"{s // 60}:{s % 60:02d}"}
    else:
        raise K.AppError("say where: a time (1:30) or --by 15")
    return {**asked, **now(retries=0), **UNREAD}


@cli.command("speed", "playback speed for podcasts and audiobooks (0.5 to 2, 1 is normal)", launch=False, args=[("rate", {"type": float})])
def _speed(a):
    if not 0.5 <= a.rate <= 2:
        raise K.AppError("speed is 0.5 to 2")
    sp("speed", a.rate)
    return {"speed": a.rate, **UNREAD}


@cli.command("queue-remove", "take a song out of what plays next (its position in `queue`, 1 = the next one)", launch=False, args=[("position", {"type": int})])
def _qremove(a):
    q = _next_tracks()
    if not 1 <= a.position <= len(q):
        raise K.AppError(f"the queue has {len(q)} songs")
    t = q[a.position - 1]
    sp("queue", "remove", a.position - 1)
    there = lambda ts: len(ts) >= a.position and ts[a.position - 1].get("uri") == t.get("uri") and ts[a.position - 1].get("uid") == t.get("uid") and len(ts) >= len(q)
    after = _until(_next_tracks, lambda ts: not there(ts), tries=4)
    if there(after):
        raise K.AppError(f"{_title(t)} is still in the queue")
    return {"removed": _title(t), "next": [_title(x) for x in after[:5]]}


@cli.command("create-playlist", "make a new (private) playlist of theirs", launch=False,
             args=[("name", {"nargs": "+"}), ("--description", {"default": None})])
def _create_pl(a):
    name = " ".join(a.name)
    if any(K.fold(x.get("name", "")) == K.fold(name) for x in _mine() if x.get("type") == "playlist"):
        raise K.AppError(f"they already have a playlist called '{name}'", hint="add to it with add-to-playlist, or choose another name")
    d = sp("playlist", "create", name, *(["--description", a.description] if a.description else []))
    mine = lambda: next((x for x in _mine() if x["uri"] == d.get("uri") or K.fold(x.get("name")) == K.fold(name)), None)
    got = _until(mine, bool)
    if not got:
        return {"created": name, "uri": d.get("uri"), "warning": "it does not show among their playlists yet: look with `playlists` before making it again"}
    look = lambda: sp("playlist", "get", got["uri"], "--no-tracks").get("is_public")
    shown = look()
    if shown:                                               # (an account can be set to make new ones public: they were told private)
        sp("playlist", "update", got["uri"], "--private")
        shown = _until(look, lambda v: v is False)
    return {"created": got.get("name") or name, "uri": got["uri"], "private": None if shown is None else not shown,
            **({"warning": "others can see it: Spotify did not make it private"} if shown else {})}


def _all_tracks(pl):
    """Every song of a playlist: the first hundred say how many there are, the rest are read side by side."""
    d, rows = _tracks(pl, 100)
    total = d.get("total") or d.get("track_count")
    if isinstance(total, int) and total > len(rows) > 0:
        with ThreadPoolExecutor(4) as pool:
            for _, more in pool.map(lambda o: _tracks(pl, 100, o), range(len(rows), total, len(rows))):
                rows += more
    else:
        while rows and len(rows) % 100 == 0:                # (it does not say how many: on until a page is not full)
            more = _tracks(pl, 100, len(rows))[1]
            if not more:
                break
            rows += more
    return rows


@cli.command("add-to-playlist", "add a song (by name or link; default what plays now) to one of their playlists; --position N: as its Nth song; --again: even if it is in it already", launch=False,
             args=[("playlist", {}), ("words", {"nargs": "*"}), ("--position", {"type": int, "default": None}), ("--again", {"action": "store_true"})])
def _add_pl(a):
    pl, t = _both(lambda: _playlist([a.playlist]), lambda: _target(a.words, "track"))
    rows = _all_tracks(pl)
    if not a.again and any(r["uri"] == t["uri"] for r in rows):
        return {"already_there": t, "playlist": pl["name"]}
    n = min(max(1, a.position), len(rows) + 1) if a.position is not None else len(rows) + 1
    sp("playlist", "add", pl["uri"], t["uri"], *(["--position", n - 1] if a.position is not None else []))
    there = lambda: any(r["uri"] == t["uri"] for r in _tracks(pl, 1, n - 1)[1])
    if not _until(there, bool):
        return {"added": t, "playlist": pl["name"], "warning": "Spotify took it, but it does not show in the playlist yet: look before adding it again"}
    _undo(f"adding {t['name']} to {pl['name']}", ["remove-from-playlist", pl["uri"], n, "--uri", t["uri"]], f"It is out of {pl['name']} again.")
    return {"added": t, "playlist": pl["name"], "n": n}


@cli.command("unlike", "take a song out of their Liked Songs, or an album, artist, podcast or someone else's playlist out of their library: done at once, \"undo that\" puts it back. "
             "A playlist of their OWN is deleted by it: two steps, their yes", launch=False,
             args=[("words", {"nargs": "*"}), ("--type", {"choices": SAVE_KINDS, "default": "track"}), ("--confirm", {"default": None})])
def _unlike(a):
    if a.confirm:
        w = gate.take(a.confirm, do="unlike")
        sp("library", "remove", w["uri"])
        gate.done(w)
        if not _until(lambda: not any(x["uri"] == w["uri"] for x in _mine()), bool):
            raise K.AppError(f"{w['name']} is still among their playlists: Spotify took it, but it did not happen", hint="look with `playlists`")
        return {"removed": w["name"]}
    q = " ".join(a.words).strip()
    if q.startswith("spotify:playlist:") or a.words and a.type == "playlist":
        hit = next(({"uri": x["uri"], "name": x["name"]} for x in _mine() if x["uri"] == q), None) if q.startswith("spotify:") else _playlist(a.words)
        if not hit:
            raise K.AppError("that playlist is not in their library: nothing removed")
        d = sp("playlist", "get", hit["uri"], "--no-tracks")
        if d.get("is_owned") is not False:                   # (not said: taken as theirs, and asked)
            n = d.get("track_count") or d.get("total")
            sure = d.get("is_owned") is True
            ask = f"Delete your own playlist {hit['name']}{f' with its {n} songs' if n else ''} for good?" if sure else \
                f"Remove the playlist {hit['name']}? If you made it yourself, that deletes it for good."
            return gate.prepare({"do": "unlike", "uri": hit["uri"], "name": hit["name"]}, ask=ask, command="unlike")
        kind = "playlist"
    else:
        kind = q.split(":")[1] if q.startswith("spotify:") and q.count(":") >= 2 else a.type
        hit = _in_library(a.words, a.type) if a.words else _target([], a.type)
        if not hit:
            raise K.AppError(f"nothing called '{q}' in their library ({kind}): nothing removed", hint="another version of the name, or --type album|artist|playlist|show")
        kind = kind if kind in SAVE_KINDS else a.type
    _attended()
    r = _keep(hit, on=False)
    if r.get("already"):
        return {"already_out": hit["name"]}
    _undo(f"taking {hit['name']} out of your library", ["save", hit["uri"], "--type", kind], f"{hit['name']} is back in your library.")
    return {"removed": hit["name"], **({"by": hit["by"]} if hit.get("by") else {}), "uri": hit["uri"], "back": "they say \"undo that\"", **r}


@cli.command("remove-from-playlist", "take a song out of one of their playlists: its number (see `playlist <name>`), its title, or nothing for what plays now. "
             "Done at once, \"undo that\" puts it back in its place (a file of their own on this PC cannot be: that asks first)", launch=False,
             args=[("playlist", {"nargs": "?"}), ("song", {"nargs": "*"}), ("--uri", {"default": None, "help": "only if the song at that number is this one"}), ("--confirm", {"default": None})])
def _remove_pl(a):
    if a.confirm:
        w = gate.take(a.confirm, do="remove-from-playlist")
        r = _take_out({"uri": w["playlist_uri"], "name": w["playlist"]}, w["n"], w["uri"], w["title"])
        gate.done(w)
        return r
    if not a.playlist:
        raise K.AppError("say which playlist, and which song (its number in `playlist <name>`, or its title)")
    pl, q = _playlist([a.playlist]), " ".join(a.song).strip()
    if q.isdigit():
        rows = _tracks(pl, 1, int(q) - 1)[1] if int(q) else []
        named = [r for r in _all_tracks(pl) if K.fold(r["title"]) == q and r["n"] != int(q)]      # (a song called "22")
        if named and not a.uri:
            raise K.AppError(f"{q} is a song's name there and a place in the list: nothing removed", seen=[f"{r['n']}. {r['title']} - {r['by']}" for r in rows + named[:5]],
                             hint="ask which; then its number with --uri of that song")
    else:
        cur = None if q else _target([], "track")["uri"]
        rows = [r for r in _all_tracks(pl) if (r["uri"] == cur if cur else r["uri"] == q or K.fold(q) in K.fold(r["title"]))]
        rows = [r for r in rows if K.fold(r["title"]) == K.fold(q)] or rows
    if len(rows) != 1:
        raise K.AppError(f"{pl['name']} has {'no such song' if not rows else 'more than one such song'}: nothing removed", seen=[f"{r['n']}. {r['title']} - {r['by']}" for r in rows[:10]],
                         hint="its number, from `playlist <name>`")
    r = rows[0]
    title = f"{r['title']} - {r['by']}"
    if a.uri and a.uri != r["uri"]:
        raise K.AppError("the playlist has changed since: nothing removed")
    if str(r["uri"]).startswith("spotify:local:"):           # Spotify's tool cannot add such a file again
        return gate.prepare({"do": "remove-from-playlist", "playlist_uri": pl["uri"], "playlist": pl["name"], "n": r["n"], "uri": r["uri"], "title": title},
                            ask=f"Remove {r['title']} from {pl['name']}? It is a file of your own: I cannot put it back.", command="remove-from-playlist")
    _attended()
    res = _take_out(pl, r["n"], r["uri"], title)
    _undo(f"taking {r['title']} out of {pl['name']}", ["add-to-playlist", pl["uri"], r["uri"], "--position", r["n"], "--again"], f"{r['title']} is back in {pl['name']}.")
    return {**res, "back": "they say \"undo that\" (it goes back to its place, with today as the date it was added)"}


def _take_out(pl, n, uri, title):
    look = lambda: _tracks(pl, 2, n - 1)
    d, rows = look()
    if not rows or rows[0]["uri"] != uri:
        raise K.AppError("the playlist has changed since: nothing removed", hint="look at it again (playlist ...)")
    total = lambda d: d.get("total") or d.get("track_count") or 0
    sp("playlist", "remove", pl["uri"], "--positions", n - 1)
    # (the same song twice in a row looks the same after one is gone: then the number of songs says it)
    gone = lambda x: not x[1] or x[1][0]["uri"] != uri or total(x[0]) < total(d)
    if not gone(_until(look, gone)):
        raise K.AppError(f"{title} is still in {pl['name']}: Spotify took it, but it did not happen")
    return {"removed": title, "playlist": pl["name"]}


@cli.command("rename-playlist", "rename one of their playlists (--name) or make it private: done at once. --public lets others see it: two steps, their yes", launch=False,
             args=[("playlist", {"nargs": "?"}), ("--name", {"default": None}), ("--public", {"action": "store_true"}), ("--private", {"action": "store_true"}),
                   ("--confirm", {"default": None})])
def _rename_pl(a):
    if a.confirm:
        w = gate.take(a.confirm, do="rename-playlist")
        r = _update(w)
        gate.done(w)
        return r
    if not a.playlist or not (a.name or a.public or a.private) or a.public and a.private:
        raise K.AppError("say which playlist and what to change: --name, --public or --private")
    pl = _playlist([a.playlist])
    if pl["name"] == pl["uri"]:                             # by its link: its name now is what "undo that" needs
        pl["name"] = next((x["name"] for x in _mine() if x["uri"] == pl["uri"]), pl["name"])
    w = {"do": "rename-playlist", "uri": pl["uri"], "name": pl["name"], "new": a.name, "public": a.public, "private": a.private}
    if a.public:
        what = " and ".join(x for x in [f"rename it to {a.name}" if a.name else "", "make it public, so that others can see it"] if x)
        return gate.prepare(w, ask=f"{pl['name']}: {what}?", command="rename-playlist")
    _attended()
    r = _update(w)
    if a.private:
        _undo_note("final", f"making {a.name or pl['name']} private", why="making it public again lets others see it, so that needs your word: ask me to make it public")
    if a.name:
        _undo(f"renaming {pl['name']}", ["rename-playlist", pl["uri"], "--name", pl["name"]], f"It is called {pl['name']} again.")
    return {**r, **({"was": pl["name"], "back": "they say \"undo that\""} if a.name else {})}


def _update(w):
    sp("playlist", "update", w["uri"], *(["--name", w["new"]] if w.get("new") else []), *(["--public"] if w.get("public") else []), *(["--private"] if w.get("private") else []))
    want = True if w.get("public") else False if w.get("private") else None
    look = lambda: sp("playlist", "get", w["uri"], "--no-tracks")
    named = lambda d: not w.get("new") or d.get("name") == w["new"]
    shown = lambda d: want is None or d.get("is_public") in (None, want)
    d = _until(look, lambda d: named(d) and shown(d))
    if d.get("name") and not named(d) or not shown(d):
        raise K.AppError(f"{w['name']} has not changed: Spotify took it, but it did not happen", hint="only a playlist of their own can be changed")
    unread = w.get("new") and not d.get("name") or want is not None and d.get("is_public") is None
    return {"updated": w.get("new") or w["name"], **({"public": want} if want is not None else {}), **(UNREAD if unread else {})}


@cli.command("spotify-status", "is Spotify running and signed in (its own check)", safe=True, launch=False, example=[])
def _sstatus(a):
    return sp("status")


if __name__ == "__main__":
    cli.run()
