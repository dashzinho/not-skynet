"""Whose words a line of the record is: the app signs what the person said, and a hook checks the signature.

14 Dec 2026, review. What they said was signed with the key of the run (HMAC), and the same key was in the environment
of the conversation's own session, which needs it to make the app speak and show. A key that checks a signature of
that kind also makes one: the session's shell could read it and append a signed "yes" to the record, the one thing
the record was signed against. So the signature is now of the kind where checking and making are two keys (Ed25519,
RFC 8032). The app keeps the one that signs in its own memory and hands it to nobody (engine/run/server.js); its children
are given only the one that checks (NOTSKYNET_SIGN_PUB), and with that nothing can be signed.

    import turnsig
    turnsig.theirs(pub_hex, t, text, sig_hex)     # True when the app of this run signed these words at this second

Only the standard library (the hooks run on the bare interpreter). sign() and public() are here for the self-test,
which has to make a record the way the app does; they need the signing key, which no session is given."""
import hashlib

_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _add(a, b):
    A, B = (a[1] - a[0]) * (b[1] - b[0]) % _P, (a[1] + a[0]) * (b[1] + b[0]) % _P
    C, D = 2 * a[3] * b[3] * _D % _P, 2 * a[2] * b[2] % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _P, G * H % _P, F * G % _P, E * H % _P)


def _mul(s, pt):
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            q = _add(q, pt)
        pt = _add(pt, pt)
        s >>= 1
    return q


def _same(a, b):
    return (a[0] * b[2] - b[0] * a[2]) % _P == 0 and (a[1] * b[2] - b[1] * a[2]) % _P == 0


def _x_of(y, sign):
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _I % _P
    if (x * x - x2) % _P != 0:
        return None
    return _P - x if (x & 1) != sign else x


_GY = 4 * pow(5, _P - 2, _P) % _P
_GX = _x_of(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _point(b):
    if len(b) != 32:
        return None
    y = int.from_bytes(b, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    x = _x_of(y, sign)
    return None if x is None else (x, y, 1, x * y % _P)


def _bytes(pt):
    z = pow(pt[2], _P - 2, _P)
    x, y = pt[0] * z % _P, pt[1] * z % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _h(*parts):
    return int.from_bytes(hashlib.sha512(b"".join(parts)).digest(), "little") % _L


def verify(public, message, signature):
    """True when `signature` (64 bytes) is the signature of `message` under `public` (32 bytes). Never raises."""
    try:
        if len(public) != 32 or len(signature) != 64:
            return False
        a, r = _point(public), _point(signature[:32])
        s = int.from_bytes(signature[32:], "little")
        if a is None or r is None or s >= _L:
            return False
        return _same(_mul(s, _G), _add(r, _mul(_h(signature[:32], public, message), a)))
    except Exception:
        return False


def message(t, text):
    """what is signed: the second the words were heard, and the words (the same line memory/record/index.js signs)"""
    import re
    words = re.sub("[\ud800-\udfff]", "�", str(text or ""))
    return f"{int(t or 0)}|{words}".encode("utf-8")


def theirs(pub_hex, t, text, sig_hex):
    try:
        return verify(bytes.fromhex(str(pub_hex or "")), message(t, text), bytes.fromhex(str(sig_hex or "")))
    except ValueError:
        return False


# ---- for the self-test only: making a signature needs the signing key (32 bytes), which no session is given ----
def _expand(secret):
    h = hashlib.sha512(secret).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def public(secret):
    return _bytes(_mul(_expand(secret)[0], _G))


def sign(secret, message):
    a, prefix = _expand(secret)
    pub = _bytes(_mul(a, _G))
    r = _h(prefix, message)
    rs = _bytes(_mul(r, _G))
    s = (r + _h(rs, pub, message) * a) % _L
    return rs + s.to_bytes(32, "little")
