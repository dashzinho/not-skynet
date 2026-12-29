"""Which model does each part's work, as the person set it. One spelling for every part:

    "hearingEngine": "whisper"                              the built-in recogniser (the default)
    "hearingEngine": "whisper:medium"                       the built-in one, another size on the graphics card
    "hearingEngine": "server:http://127.0.0.1:8000#whisper-1"
    "voiceEngine":   "kokoro" | "chatterbox"                the built-in voices (the default is kokoro)
    "voiceEngine":   "server:http://127.0.0.1:8880#kokoro@af_heart"

    "hearingEngine": "openai:whisper-1"                     OpenAI's speech service (the same protocol, its address known)
    "voiceEngine":   "openai:tts-1@alloy"
    "hearingEngine": "elevenlabs"  or  "elevenlabs:scribe_v2"
    "voiceEngine":   "elevenlabs:VOICE_ID"  or  "elevenlabs:VOICE_ID#MODEL"

"server:" is any program or service that speaks the OpenAI audio protocol (POST /v1/audio/transcriptions,
POST /v1/audio/speech): most local speech servers do, and so do several paid ones. What comes after it is the
address, then "#" and the model's name, then (for a voice) "@" and the voice's name.

A key, when the server wants one, is the person's own and never in the product or a log: the environment variable
NOTSKYNET_HEARING_KEY / NOTSKYNET_VOICE_KEY, else "hearing" / "voice" in config/keys.json, else the service's own
name there ("openai", "elevenlabs": one key for both parts).

Why (19 Dec 2026): hearing was one recogniser written into the listener and the voice two engines written into
its daemon. The architecture is the product's; what fills each part is the person's choice. Only the standard
library is used here: a part that never uses a server pays nothing for it.
"""
import io
import ipaddress
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-/:]{0,79}")


class EngineError(RuntimeError):
    """The engine as it is set cannot be used; the words say why, for the person."""


def parse(value, default=""):
    """("kind", "the rest") of an engine setting: "whisper:medium" -> ("whisper", "medium"). Nothing set: the default."""
    v = str(value or "").strip() or default
    kind, _, rest = v.partition(":")
    return kind.strip().lower(), rest.strip()


def local(host):
    """Is this host this PC or the home network? (a plain-http address is allowed nowhere else)"""
    h = str(host or "").strip("[]").lower()
    if h in ("localhost",) or h.endswith(".local") or h.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    # (19 Dec 2026: "is_private" also says yes to ranges kept for examples and tests, 203.0.113.x and 2001:db8::
    # among them, which the app's own side never took for home: one question asked of both found it,
    # tests/cases/one_table_of_providers.py. The ranges are now named, the same ones on both sides.)
    return any(ip in n for n in _HOME if n.version == ip.version)


_HOME = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "::1/128", "fc00::/7", "fe80::/10")]


def server(rest):
    """{"base", "model", "voice", "host", "local"} of what follows "server:". The address ends at "#"; the model at
    "@". https anywhere; plain http only on this PC or the home network (a key or a voice would cross the open
    internet unread by nobody but everybody). Raises EngineError with the reason."""
    addr, _, tail = str(rest or "").partition("#")
    model, _, voice = tail.partition("@")
    u = urllib.parse.urlsplit(addr.strip())
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
        raise EngineError("a server engine needs an address: server:http://127.0.0.1:8000#model")
    if u.scheme == "http" and not local(u.hostname):
        raise EngineError(f"{u.hostname} is not on this PC or your network: its address must begin with https")
    for what, v in (("model", model), ("voice", voice)):
        if v and not NAME.fullmatch(v.strip()):
            raise EngineError(f"the {what} name after the address is not a name")
    path = u.path.rstrip("/")
    if not path.endswith("/v1"):
        path += "/v1"
    return {"base": f"{u.scheme}://{u.netloc}{path}", "model": model.strip(), "voice": voice.strip(), "host": u.hostname,
            "local": local(u.hostname)}


# Who can fill which part: one table, read here and by the app (engine/plugs/catalogue.json, engine/plugs/catalogue.js). 19 Dec 2026:
# the services were written out here and again in four other places; a new one is now one entry there.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalogue.json"), encoding="utf-8") as _f:
    CATALOGUE = json.load(_f)
PROVIDERS = CATALOGUE["providers"]
DOES = {"hearing": "hear", "voice": "say"}
# the engines that are somewhere else: an address, perhaps a key
REMOTE = tuple(k for k, p in PROVIDERS.items() if {"hear", "say"} & set(p["does"]))


def remote(value):
    """Does this engine setting name a service (something that is somewhere else)?"""
    return parse(value)[0] in REMOTE


# ---- an engine someone added: a file, app/features/engines/<part>/<name>.py (the contract is app/features/engines/README.md) ----
# 19 Dec 2026. A harness is a folder anyone can add; an engine was either one of the three written into the listener
# and the daemon, or a service. Those three stay where they are (they are woven into what makes hearing and speaking
# quick: the twin voice, the worker process, the model that is swapped for a game); beside them, a file is an engine.
ADDED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "features", "engines")
BUILTIN = {part: tuple(p["builtin"]) for part, p in CATALOGUE["parts"].items() if "builtin" in p}
_DOES = {"hearing": "transcribe", "voice": "speak"}
_loaded = {}


def added(value, part, folder=None):
    """The file of the engine this setting names for a part ("hearing", "voice"), or "" when it names none."""
    kind = parse(value)[0]
    if part not in _DOES or not re.fullmatch(r"[a-z][a-z0-9_]{1,30}", kind) or kind in PROVIDERS or kind in BUILTIN.get(part, ()):
        return ""
    f = os.path.join(folder or ADDED, part, kind + ".py")
    return f if os.path.isfile(f) else ""


def outside(value, part, folder=None):
    """Is this part's setting something other than a built-in engine: a service, or an engine someone added?"""
    return remote(value) or bool(added(value, part, folder))


def _load(f, part):
    if f not in _loaded:
        import importlib.util
        name = os.path.basename(f)[:-3]
        try:
            spec = importlib.util.spec_from_file_location(f"notskynet_engine_{part}_{name}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        except EngineError:
            raise
        except Exception as e:                       # whatever its file does as it loads: the person is told, nothing falls over
            raise EngineError(f"the {name} engine could not be loaded ({type(e).__name__}: {str(e)[:120]})") from None
        if not callable(getattr(mod, _DOES[part], None)):
            raise EngineError(f"the {name} engine has no {_DOES[part]}() (app/features/engines/README.md)")
        _loaded[f] = mod
    return _loaded[f]


def resolve(value, part, folder=None):
    """What a remote engine setting means for a part ("hearing" or "voice"): {"kind", "base", "model", "voice",
    "host", "local"}. Raises EngineError with the reason when it cannot be used."""
    kind, rest = parse(value)
    f = added(value, part, folder)
    if f:
        return {"kind": "added", "name": kind, "mod": _load(f, part), "option": rest, "base": "added", "model": kind, "voice": rest, "host": "this PC", "local": True}
    if kind == "server":
        return {"kind": "server", **server(rest)}
    p = PROVIDERS.get(kind)
    if p and kind in REMOTE and DOES.get(part, part) not in p["does"]:
        raise EngineError(f"{p['label']} has no {part} service")
    if p and kind in REMOTE and p.get("protocol") == "elevenlabs":
        first, _, second = rest.partition("#")
        voice, model = (first.strip(), second.strip()) if part == "voice" else ("", first.strip())
        if part == "voice" and not voice:
            raise EngineError("an ElevenLabs voice needs the voice's id: elevenlabs:VOICE_ID")
        for what, v in (("model", model), ("voice", voice)):
            if v and not re.fullmatch(r"[A-Za-z0-9_\-.]{1,64}", v):
                raise EngineError(f"the {what} after elevenlabs: is not a name")
        return {"kind": kind, "base": p["base"], "model": model, "voice": voice, "host": urllib.parse.urlsplit(p["base"]).hostname, "local": False}
    if p and kind in REMOTE:                     # any other service in the table speaks the OpenAI audio protocol
        model, _, voice = rest.partition("@")
        for what, v in (("model", model), ("voice", voice)):
            if v and not NAME.fullmatch(v.strip()):
                raise EngineError(f"the {what} name is not a name")
        host = urllib.parse.urlsplit(p["base"]).hostname
        return {"kind": kind, "base": p["base"], "model": model.strip(), "voice": voice.strip(), "host": host, "local": local(host)}
    raise EngineError(f"\"{kind}\" is not an engine somewhere else ({', '.join(REMOTE)})")


def vendor(kind):
    """Is this a service with its own name in keys.json (one with an address of its own that wants a key)?"""
    p = PROVIDERS.get(kind) or {}
    return bool(p.get("base")) and p.get("auth") != "none"


def key(slot, config_dir=None, kind=""):
    """The person's key for "hearing" or "voice", or "": the part's own, else the service's (kind). Never logged,
    never written by the product."""
    v = os.environ.get(f"NOTSKYNET_{slot.upper()}_KEY") or ""
    if v:
        return v.strip()
    try:
        if config_dir is None:
            import notskynet_paths as P
            config_dir = P.CONFIG
        with open(os.path.join(config_dir, "keys.json"), encoding="utf-8") as f:
            ks = json.load(f) or {}
        return str(ks.get(slot) or (ks.get(kind) if vendor(kind) else "") or "").strip()
    except (OSError, ValueError, AttributeError):
        return ""


def _post(url, body, headers, timeout):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(64 * 1024 * 1024), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        said = ""
        try:
            said = e.read(300).decode("utf-8", "replace").strip().replace("\n", " ")
        except Exception:
            pass
        raise EngineError(f"the server answered {e.code}" + (f": {said[:160]}" if said else "")) from None
    except (urllib.error.URLError, OSError) as e:
        raise EngineError(f"the server did not answer ({str(getattr(e, 'reason', e))[:80]})") from None


def _auth(k, kind=""):
    if not k:
        return {}
    return {"xi-api-key": k} if (PROVIDERS.get(kind) or {}).get("auth") == "xi-api-key" else {"Authorization": "Bearer " + k}


def wav_of(pcm, rate):
    """16-bit mono samples (bytes) as a WAV file's bytes."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def pcm_of(data):
    """(16-bit mono samples as bytes, rate) from a WAV file's bytes. Read by hand: a server that streams writes a
    length it does not know yet, and the standard reader then stops short."""
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise EngineError("the server did not send a WAV sound")
    i, fmt = 12, None
    while i + 8 <= len(data):
        tag, size = data[i:i + 4], int.from_bytes(data[i + 4:i + 8], "little")
        body = i + 8
        if tag == b"fmt ":
            fmt = data[body:body + 16]
        elif tag == b"data":
            if fmt is None:
                break
            kind, chans = int.from_bytes(fmt[0:2], "little"), int.from_bytes(fmt[2:4], "little")
            rate, bits = int.from_bytes(fmt[4:8], "little"), int.from_bytes(fmt[14:16], "little")
            if kind != 1 or bits != 16 or chans not in (1, 2) or not 8000 <= rate <= 96000:
                raise EngineError("the server's sound is not 16-bit PCM")
            end = len(data) if size in (0, 0xFFFFFFFF) or body + size > len(data) else body + size
            pcm = data[body:end]
            pcm = pcm[:len(pcm) - len(pcm) % (2 * chans)]
            if chans == 2:                       # the left channel
                pcm = b"".join(pcm[k:k + 2] for k in range(0, len(pcm), 4))
            return pcm, rate
        i = body + size + (size & 1)
    raise EngineError("the server's WAV has no sound in it")


def transcribe(srv, pcm, rate=16000, language=None, prompt="", k="", timeout=30.0):
    """Speech to text by a server, or by an engine someone added: the words, or EngineError."""
    if srv.get("kind") == "added":
        try:
            return str(srv["mod"].transcribe(pcm, rate, language=language, prompt=prompt, option=srv["option"]) or "").strip()
        except EngineError:
            raise
        except Exception as e:
            raise EngineError(f"the {srv['name']} engine failed ({type(e).__name__}: {str(e)[:120]})") from None
    bound = "----notskynet" + uuid.uuid4().hex
    eleven = (PROVIDERS.get(srv.get("kind")) or {}).get("protocol") == "elevenlabs"
    if eleven:                                   # its own field names, and no list of words to expect
        fields = [("model_id", srv["model"] or "scribe_v2")] + ([("language_code", language)] if language else [])
    else:
        fields = [("model", srv["model"] or "whisper-1"), ("response_format", "json"), ("temperature", "0")]
        if language:
            fields.append(("language", language))
        if prompt:
            fields.append(("prompt", prompt[:800]))
    parts = []
    for name, val in fields:
        parts.append(f'--{bound}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{val}\r\n'.encode("utf-8"))
    parts.append(f'--{bound}\r\nContent-Disposition: form-data; name="file"; filename="speech.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode("utf-8"))
    parts.append(wav_of(pcm, rate))
    parts.append(f"\r\n--{bound}--\r\n".encode("utf-8"))
    raw, _ = _post(srv["base"] + ("/speech-to-text" if eleven else "/audio/transcriptions"), b"".join(parts),
                   {"Content-Type": "multipart/form-data; boundary=" + bound, **_auth(k, srv.get("kind"))}, timeout)
    try:
        return str(json.loads(raw.decode("utf-8")).get("text") or "").strip()
    except (ValueError, AttributeError):
        raise EngineError("the server's answer was not the words heard") from None


def speak(srv, text, k="", speed=1.0, timeout=30.0):
    """Text to speech by a server, or by an engine someone added: (16-bit mono samples as bytes, rate), or EngineError."""
    if srv.get("kind") == "added":
        try:
            pcm, rate = srv["mod"].speak(text, speed=speed, option=srv["option"])
        except EngineError:
            raise
        except Exception as e:
            raise EngineError(f"the {srv['name']} engine failed ({type(e).__name__}: {str(e)[:120]})") from None
        if not isinstance(pcm, (bytes, bytearray)) or not isinstance(rate, int) or not 8000 <= rate <= 96000:
            raise EngineError(f"the {srv['name']} engine did not return (samples as bytes, rate)")
        return bytes(pcm[:len(pcm) - len(pcm) % 2]), rate
    if (PROVIDERS.get(srv.get("kind")) or {}).get("protocol") == "elevenlabs":
        body = {"text": text}
        if srv["model"]:
            body["model_id"] = srv["model"]
        if abs(float(speed) - 1.0) > 0.01:
            body["voice_settings"] = {"speed": round(min(1.2, max(0.7, float(speed))), 2)}
        raw, _ = _post(f"{srv['base']}/text-to-speech/{urllib.parse.quote(srv['voice'], safe='')}?output_format=pcm_24000",
                       json.dumps(body).encode("utf-8"), {"Content-Type": "application/json", **_auth(k, srv.get("kind"))}, timeout)
        if raw[:4] == b"RIFF":
            return pcm_of(raw)
        if len(raw) < 2 or raw[:1] in (b"{", b"<"):
            raise EngineError("the service did not send a sound")
        return raw[:len(raw) - len(raw) % 2], 24000          # bare 16-bit samples at the rate asked for
    body = {"model": srv["model"] or "tts-1", "input": text, "voice": srv["voice"] or "alloy", "response_format": "wav"}
    if abs(float(speed) - 1.0) > 0.01:
        body["speed"] = round(min(4.0, max(0.25, float(speed))), 2)
    raw, _ = _post(srv["base"] + "/audio/speech", json.dumps(body).encode("utf-8"),
                   {"Content-Type": "application/json", **_auth(k, srv.get("kind"))}, timeout)
    return pcm_of(raw)
