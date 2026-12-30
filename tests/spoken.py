"""What a person said, written in a test's record the way the app writes it: signed. Only such a line can be a yes, and
only where the key that checks it is known (app/core/engine/guard/consent.py). Here both keys are the test's own.

    @spoken.with_key()                      # or `with spoken.with_key():`; what the case starts inherits the key
    def run(check): ...
        f.write(json.dumps(spoken.line({"kind": "turn", "role": "user", "t": t, "text": "yes"})))"""
import contextlib, os

import turnsig                              # (app/core)

SECRET = b"s" * 32
PUB = turnsig.public(SECRET).hex()
# the same for a case written in JavaScript: signTurn(whole seconds, words), as engine/run/server.js has it (the long number says "an Ed25519 key follows")
JS = """const signTurn = ((c) => { const key = c.createPrivateKey({ key: Buffer.from('302e020100300506032b657004220420%s', 'hex'), format: 'der', type: 'pkcs8' });
  return (t, text) => c.sign(null, Buffer.from(`${t}|${text}`, 'utf8'), key).toString('hex'); })(require('crypto'));
""" % SECRET.hex()


def sign(t, text):
    return turnsig.sign(SECRET, turnsig.message(t, text)).hex()


def line(e):
    """their own words are signed; the assistant's, and what was tapped or posted (via), are not"""
    return dict(e, sig=sign(e["t"], e["text"])) if e["role"] == "user" and not e.get("via") else e


@contextlib.contextmanager
def with_key():
    old = os.environ.get("NOTSKYNET_SIGN_PUB")
    os.environ["NOTSKYNET_SIGN_PUB"] = PUB
    try:
        yield
    finally:
        os.environ.pop("NOTSKYNET_SIGN_PUB", None) if old is None else os.environ.__setitem__("NOTSKYNET_SIGN_PUB", old)


def answer(state, raw, words="Yes.", how="yes", t=None, key=None):
    """They answered the question that was put last (or the one noted with `key`), as the app writes it down
    (engine/guard/asks.js): "[yes AT H] their words", signed. how: "yes", "but" (yes, with a change) or "no"."""
    import datetime as dt, json, time
    import consent
    q = [x for x in consent._questions(state) if key is None or x["key"] == key][-1]
    t = time.time() if t is None else t
    os.makedirs(raw, exist_ok=True)
    with open(os.path.join(raw, dt.date.fromtimestamp(t).isoformat() + ".jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(line({"kind": "turn", "role": "user", "t": round(t), "text": f"[{how} {q['at']:.3f} {consent.mark(q)}] {words}"})) + "\n")
    return q
