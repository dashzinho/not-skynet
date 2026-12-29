"""19 Dec 2026: hearing was one recogniser written into the listener, and the voice two engines written into its
daemon: someone with a speech server of their own, or another service, had to change the code. The architecture is
the product's; what fills each part is the person's: "hearingEngine" and "voiceEngine" in the settings, read one
way (app/core/engine/plugs/engines.py). Tried here against a small server on this PC that speaks the same protocol."""
import io, json, os, sys, tempfile, threading, wave
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def tone(n=2400, rate=24000, chans=1):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(chans); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(int(8000 * ((i % 40) / 20 - 1)).to_bytes(2, "little", signed=True) * chans for i in range(n)))
    return buf.getvalue()


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import engines as E
    seen = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "xi": self.headers.get("xi-api-key"), "type": self.headers.get("Content-Type", ""), "body": body})
            if self.path.startswith("/v1/text-to-speech/"):          # the ElevenLabs shape: bare samples back
                out = tone()[44:]
                self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out); return
            if self.path == "/v1/speech-to-text":
                out = json.dumps({"text": "what is the time"}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out); return
            if self.path == "/v1/audio/transcriptions":
                out, kind = json.dumps({"text": "  open the calendar "}).encode(), "application/json"
            elif self.path == "/v1/audio/speech":
                out, kind = tone(), "audio/wav"
                if b"stream" in body:                      # a streaming server: the lengths are not known yet
                    out = out[:4] + b"\xff\xff\xff\xff" + out[8:40] + b"\xff\xff\xff\xff" + out[44:]
                if b"stereo" in body:
                    out = tone(chans=2)
                if b"notwav" in body:
                    out = b"<html>busy</html>" * 4
            elif self.path == "/down/v1/audio/speech":
                self.send_response(503); self.end_headers(); self.wfile.write(b"model loading"); return
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(out))); self.end_headers()
            self.wfile.write(out)

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        # ---- how a setting is read ----
        check("nothing set is the built-in engine; a name and what follows it are told apart",
              E.parse("", "whisper") == ("whisper", "") and E.parse("whisper:medium") == ("whisper", "medium") and E.parse(" Server:http://x#m ")[0] == "server", "")
        s = E.server(at + "#whisper-1")
        v = E.server(at + "/v1/#kokoro@af_heart")
        check("a server is an address, then its model, then (for a voice) the voice",
              s["base"] == at + "/v1" and s["model"] == "whisper-1" and v["base"] == at + "/v1" and v["model"] == "kokoro" and v["voice"] == "af_heart" and s["local"], str(s) + str(v))

        def refused(rest):
            try:
                E.server(rest)
                return ""
            except E.EngineError as e:
                return str(e)
        check("plain http is taken only on this PC or the home network: elsewhere the address must be https",
              "https" in refused("http://speech.example.com#m") and refused("https://speech.example.com#m") == "" and refused("http://192.168.1.20:9000#m") == "", refused("http://speech.example.com#m"))
        check("what is not an address, or carries a password in it, is refused in words",
              all(refused(r) for r in ("", "localhost:8000", "ftp://127.0.0.1/x", "http://me:secret@127.0.0.1:8000#m", at + "#bad name")), "")

        # ---- the person's key: theirs, from the environment or their own file ----
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "keys.json"), "w").write(json.dumps({"voice": " file-key "}))
            old = os.environ.pop("NOTSKYNET_VOICE_KEY", None)
            try:
                from_file = E.key("voice", tmp)
                os.environ["NOTSKYNET_VOICE_KEY"] = "env-key"
                from_env = E.key("voice", tmp)
            finally:
                os.environ.pop("NOTSKYNET_VOICE_KEY", None)
                if old is not None:
                    os.environ["NOTSKYNET_VOICE_KEY"] = old
            check("a key comes from the person's own keys.json, or from the environment first; none is no key",
                  from_file == "file-key" and from_env == "env-key" and E.key("hearing", tmp) == "", f"{from_file} {from_env}")

        # ---- hearing by a server ----
        pcm = b"\x01\x00" * 16000
        text = E.transcribe(s, pcm, 16000, "en", "Nova Spotify", "k-123")
        sent = seen[-1]
        check("the words heard come back from the server", text == "open the calendar", text)
        check("it was sent the sound as a WAV, the model, the language and the words to expect, with the person's key",
              sent["path"] == "/v1/audio/transcriptions" and sent["auth"] == "Bearer k-123" and b"RIFF" in sent["body"] and b"whisper-1" in sent["body"]
              and b'name="language"\r\n\r\nen' in sent["body"] and b"Nova Spotify" in sent["body"] and sent["type"].startswith("multipart/form-data"), sent["type"])
        E.transcribe(s, pcm, 16000, None, "", "")
        check("without a known language none is claimed, and without a key none is sent", b'name="language"' not in seen[-1]["body"] and seen[-1]["auth"] is None, "")

        # ---- speaking by a server ----
        out, rate = E.speak(v, "Good morning.", "k-9", 1.2)
        sent = json.loads(seen[-1]["body"])
        check("a line comes back as sound: 16-bit samples and their rate", rate == 24000 and len(out) == 4800, f"{rate} {len(out)}")
        check("it was asked for that voice of that model, as a WAV, at the speed", sent == {"model": "kokoro", "input": "Good morning.", "voice": "af_heart", "response_format": "wav", "speed": 1.2}
              and seen[-1]["auth"] == "Bearer k-9", str(sent))
        check("a server that streams (it does not know the length yet) is read to the end", len(E.speak(v, "stream it")[0]) == 4800, "")
        check("two channels are heard as one", len(E.speak(v, "stereo please")[0]) == 4800, "")

        def failed(fn):
            try:
                fn()
                return ""
            except E.EngineError as e:
                return str(e)
        check("what is not a sound, a server that is busy and one that is not there are each said in words, never raised raw",
              "WAV" in failed(lambda: E.speak(v, "notwav")) and "503" in failed(lambda: E.speak(E.server(at + "/down#m"), "hello"))
              and "did not answer" in failed(lambda: E.speak(E.server("http://127.0.0.1:9#m"), "hello", timeout=3)), failed(lambda: E.speak(E.server(at + "/down#m"), "hello")))
        # ---- services by name: the same parts, their own addresses and field names ----
        o = E.resolve("openai:whisper-1", "hearing"); ov = E.resolve("openai:tts-1@nova", "voice")
        check("\"openai:MODEL@VOICE\" is OpenAI's own address, by https", o["base"] == "https://api.openai.com/v1" and o["model"] == "whisper-1" and ov["voice"] == "nova" and not o["local"], str(o))
        ev = E.resolve("elevenlabs:AbC123#eleven_turbo_v2_5", "voice"); eh = E.resolve("elevenlabs", "hearing")
        check("\"elevenlabs:VOICE_ID#MODEL\" is a voice there, \"elevenlabs\" alone its recogniser", ev["voice"] == "AbC123" and ev["model"] == "eleven_turbo_v2_5" and eh["model"] == "" and ev["base"].startswith("https://api.elevenlabs.io"), str(ev))

        def unresolved(v, part):
            try:
                E.resolve(v, part)
                return ""
            except E.EngineError as e:
                return str(e)
        check("an ElevenLabs voice without its id, a name that is not one, and an engine nobody knows are refused in words",
              "VOICE_ID" in unresolved("elevenlabs", "voice") and unresolved("elevenlabs:a/../b", "voice") and unresolved("piper:x", "voice") and E.remote("elevenlabs:x") and not E.remote("kokoro") and not E.remote(""), unresolved("elevenlabs", "voice"))
        ev["base"] = eh["base"] = at + "/v1"                     # the same requests, sent to the server on this PC
        pcm2, rate2 = E.speak(ev, "Good evening.", "xi-1", 1.5)
        sent = seen[-1]
        check("ElevenLabs is asked its own way: the voice in the address, bare samples back, its own key header, a speed it accepts",
              sent["path"] == "/v1/text-to-speech/AbC123?output_format=pcm_24000" and sent["xi"] == "xi-1" and sent["auth"] is None and rate2 == 24000 and len(pcm2) == 4800
              and json.loads(sent["body"]) == {"text": "Good evening.", "model_id": "eleven_turbo_v2_5", "voice_settings": {"speed": 1.2}}, sent["path"] + str(sent["body"][:120]))
        heard = E.transcribe(eh, pcm, 16000, "en", "Nova", "xi-1")
        sent = seen[-1]
        check("...and it hears through its own fields", heard == "what is the time" and sent["path"] == "/v1/speech-to-text" and b'name="model_id"\r\n\r\nscribe_v2' in sent["body"]
              and b'name="language_code"\r\n\r\nen' in sent["body"] and b'name="prompt"' not in sent["body"] and sent["xi"] == "xi-1", heard)
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "keys.json"), "w").write(json.dumps({"elevenlabs": "one-key", "hearing": "part-key"}))
            check("one key under the service's name serves both parts; a part's own key comes first",
                  E.key("voice", tmp, "elevenlabs") == "one-key" and E.key("hearing", tmp, "elevenlabs") == "part-key" and E.key("voice", tmp, "server") == "", "")
    finally:
        srv.shutdown()

    # ---- the parts ask the engine, and fall back the safe way ----
    ear = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    voice = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    js = open(os.path.join(ROOT, "app", "features", "voice", "speech.js"), encoding="utf-8").read()
    check("the listener reads \"hearingEngine\": another Whisper size, or a server that hears for it",
          'P.settings().get("hearingEngine")' in ear and "engines.transcribe(HEAR_SERVER" in ear and "GPU_MODEL = _rest" in ear, "")
    check("a hearing server that fails hears nothing and says so: no request is invented",
          'emit("error", message=f"hearing: {exc}")' in ear and ear.split("def _by_server")[1].split("\ndef ")[0].count('return ""') == 1, "")
    check("with a server hearing, the built-in model is never loaded or moved", "if HEAR_SERVER is not None:        # a server hears" in ear and "whisper = HEAR_SERVER" in ear, "")
    check("the voice daemon takes \"server:...\" as an engine, and Kokoro says the line when the server cannot",
          'engines.outside(engine, "voice"):' in voice and "engines.speak(srv, text, k, speed" in voice and 'engine = made["why"], "kokoro"' in voice, "")
    check("the app hands the person's voice engine to the daemon as they wrote it", "{ engine: String(settings.voiceEngine) }" in js and "require('../../core/engine/plugs/catalogue').outside(settings.voiceEngine, 'voice')" in js, "")
    check("the person's key never reaches a log line", "HEAR_KEY" not in "".join(l for l in ear.splitlines() if "emit(" in l) and "engines.key(" not in "".join(l for l in voice.splitlines() if "out(" in l), "")
