"""What is running, in one sentence he can say: his parts (engine/run/running.js: mind, hearing, voice, other languages,
display: starting, loading, ready or off, since when, why) and the PC (resources.py: what he uses, the mode, a game).
"status.py sleep" puts him to sleep once his answer is said, "status.py mute" silences his own voice until they lift it, "status.py quiet 60" keeps him from speaking unasked for so many minutes ("quiet 0" ends it): only in answer to
something they said, and never back (engine/run/idle.js). For "what's running?", "why are you slow?", "are you ready?". Prints one line of JSON with a "say" line."""
import json, sys, time
import notskynet_paths as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
LABEL = {"mind": "my mind", "hearing": "my hearing", "voice": "my natural voice", "languages": "my other-language voice",
         "display": "my display"}


def load(f, age):
    try:
        d = json.load(open(P.data(f), encoding="utf-8"))
        return d if time.time() - float(d.get("at", 0)) <= age else None
    except (OSError, ValueError):
        return None


def main():
    run = load("running.json", 24 * 3600)
    if not run:
        return {"ok": False, "say": "I can't see my own parts right now: the server is not running."}
    parts = run.get("parts") or {}
    now = time.time()
    ready = [k for k, p in parts.items() if p.get("state") == "ready"]
    other = [(k, p) for k, p in parts.items() if p.get("state") != "ready" and not (k == "languages" and p.get("state") == "off")]
    bits = []
    for k, p in other:
        age = int(now - float(p.get("since") or now * 1000) / 1000)          # since: milliseconds (the server's clock)
        what = {"starting": "is still starting", "loading": "is still loading", "off": "is off", "failed": "failed"}.get(p.get("state"), p.get("state"))
        detail = f" ({p['detail']})" if p.get("detail") else ""
        bits.append(f"{LABEL.get(k, k)} {what}{detail}" + (f", for {age} seconds" if p.get("state") in ("starting", "loading") else ""))
    say = ("Everything's running: " + ", ".join(LABEL.get(k, k) for k in ready) + "." if not other
           else "Running: " + ", ".join(LABEL.get(k, k) for k in ready) + ". " + "; ".join(b[0].upper() + b[1:] for b in bits) + ".")
    res = load("resources.json", 60)
    if res:
        j = res.get("assistant") or {}
        say += f" I'm using {j.get('ram_gb', '?')} GB of memory, with {j.get('private_gb', '?')} GB reserved, and {j.get('cpu', '?')}% of the processor."
        if res.get("mode") and res["mode"] != "auto":
            say += f" {res['mode'].title()} mode is on."
        if res.get("game"):
            say += f" A game is in front, so I'm keeping out of its way."
    hp = load("helpers.json", 120)                     # his session's helpers (mind/helpers.js)
    for h in (hp or {}).get("helpers") or []:
        what = str(h.get("what") or "a background job")
        what = what[:1].lower() + what[1:]
        if h.get("state") == "working":
            say += f" In the background I'm on the {what}" + (f", now {str(h['step'])[:1].lower() + str(h['step'])[1:]}" if h.get("step") else "") + "."
        elif h.get("state") == "quiet":
            say += f" The {what} has been quiet for a few minutes, probably a long step."
        elif h.get("state") == "stopped":
            say += f" The {what} seems to have stopped."
    return {"ok": True, "say": say, "parts": parts, "resources": res, "helpers": (hp or {}).get("helpers") or []}


if __name__ == "__main__":
    if sys.argv[1:2] == ["mute"] and len(sys.argv) > 2:           # ("mute 30": silent for a while is quiet. It printed how he is, and nothing was done)
        sys.argv[1] = "quiet"
    if sys.argv[1:] in (["sleep"], ["mute"]) or sys.argv[1:2] == ["quiet"]:
        ok = P.call_app("/rest", {"c": sys.argv[1], "m": "".join(sys.argv[2:3])}, timeout=5) == "ok"
        print(f"{sys.argv[1]}: " + ("done, once you have answered" if ok else "not done: say so"))
        sys.exit(0 if ok else 1)
    if sys.argv[1:]:
        print(f"Not done: there is no \"{' '.join(sys.argv[1:])[:60]}\". sleep, mute or quiet MINUTES.")
        sys.exit(1)
    print(json.dumps(main(), ensure_ascii=False))
