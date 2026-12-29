"""The brain on the desktop, small: what the screen shows (screen/os/web/light.js), drawn with numpy into a premultiplied
BGRA buffer for a layered window. A heart of light, points around it in the colours of their groups, and the links
between them. It turns slowly at rest; listening, thinking and speaking each colour and move it; muted it is red and still, with something down it has no colour. So
do the moments wake / heard / miss and a job in the background.
Every point is a soft spot placed between the pixels, so it stays smooth at any size; behind it lies a breath of dark, so
it can be seen on a white page too."""
import math
import numpy as np

COLORS = {"idle": (79, 180, 255), "listening": (95, 240, 187), "thinking": (169, 140, 255), "speaking": (255, 176, 96),
          "muted": (255, 67, 81), "down": (140, 149, 165)}
GROUPS = np.array([(139, 227, 138), (255, 143, 199), (255, 179, 92), (95, 176, 255), (229, 140, 255), (79, 224, 168)], np.float32) / 255
AMBER, MINT = np.array((255, 194, 122), np.float32) / 255, np.array((124, 245, 200), np.float32) / 255
WHITE, NIGHT = np.ones(3, np.float32), np.array((8, 12, 22), np.float32) / 255
TAU = math.pi * 2
GREY = (169, 183, 198)
# Tool icons as line drawings in a unit square (-1..1), the same as ICONS in web/orb-draw.js
ICONS = {
    "web": [("circle", 0, 0, 0.8), ("ellipse", 0, 0, 0.34, 0.8), ("poly", [(-0.8, 0), (0.8, 0)]), ("poly", [(-0.68, -0.42), (0.68, -0.42)]), ("poly", [(-0.68, 0.42), (0.68, 0.42)])],
    "mail": [("poly", [(-0.85, -0.55), (0.85, -0.55), (0.85, 0.55), (-0.85, 0.55)], True), ("poly", [(-0.85, -0.55), (0, 0.12), (0.85, -0.55)])],
    "calendar": [("poly", [(-0.75, -0.6), (0.75, -0.6), (0.75, 0.75), (-0.75, 0.75)], True), ("poly", [(-0.75, -0.22), (0.75, -0.22)]),
                 ("poly", [(-0.38, -0.85), (-0.38, -0.45)]), ("poly", [(0.38, -0.85), (0.38, -0.45)]), ("dot", -0.3, 0.22, 0.1), ("dot", 0.1, 0.22, 0.1), ("dot", -0.3, 0.5, 0.1)],
    "chart": [("poly", [(-0.85, 0.75), (0.85, 0.75)]), ("poly", [(-0.75, 0.42), (-0.3, -0.05), (0.1, 0.22), (0.75, -0.6)]), ("dot", 0.75, -0.6, 0.13)],
    "cart": [("poly", [(-0.9, -0.62), (-0.62, -0.62), (-0.36, 0.32), (0.62, 0.32), (0.84, -0.32), (-0.52, -0.32)]), ("circle", -0.24, 0.64, 0.13), ("circle", 0.5, 0.64, 0.13)],
    "files": [("poly", [(-0.55, -0.8), (0.22, -0.8), (0.6, -0.42), (0.6, 0.8), (-0.55, 0.8)], True), ("poly", [(0.22, -0.8), (0.22, -0.42), (0.6, -0.42)]),
              ("poly", [(-0.3, -0.05), (0.36, -0.05)]), ("poly", [(-0.3, 0.24), (0.36, 0.24)]), ("poly", [(-0.3, 0.52), (0.2, 0.52)])],
    "music": [("dot", -0.36, 0.5, 0.26), ("poly", [(-0.12, 0.5), (-0.12, -0.78), (0.55, -0.52), (0.55, -0.22), (-0.12, -0.46)])],
    "code": [("poly", [(-0.28, -0.55), (-0.8, 0), (-0.28, 0.55)]), ("poly", [(0.28, -0.55), (0.8, 0), (0.28, 0.55)]), ("poly", [(0.14, -0.7), (-0.14, 0.7)])],
    "screen": [("poly", [(-0.85, -0.62), (0.85, -0.62), (0.85, 0.36), (-0.85, 0.36)], True), ("poly", [(0, 0.36), (0, 0.66)]), ("poly", [(-0.42, 0.7), (0.42, 0.7)])],
    "agent": [("circle", 0, -0.56, 0.2), ("circle", -0.58, 0.42, 0.2), ("circle", 0.58, 0.42, 0.2), ("poly", [(-0.1, -0.38), (-0.46, 0.25)]),
              ("poly", [(0.1, -0.38), (0.46, 0.25)]), ("poly", [(-0.36, 0.42), (0.36, 0.42)])],
    "weather": [("circle", 0, 0, 0.34)] + [("poly", [(math.cos(i / 8 * TAU) * 0.55, math.sin(i / 8 * TAU) * 0.55),
                                                    (math.cos(i / 8 * TAU) * 0.82, math.sin(i / 8 * TAU) * 0.82)]) for i in range(8)],
}
_icon_cache = {}


def icon_patch(kind, s, color):
    """A tool icon on a dark glass disc, as a premultiplied float RGBA patch (radius s px), drawn 3x and scaled down."""
    key = (kind, int(s), color)
    if key in _icon_cache:
        return _icon_cache[key]
    from PIL import Image, ImageDraw, ImageFilter
    k = 3
    half = int(s * 1.75) + 2
    n = half * 2 * k
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c, sc = n / 2, s * k
    lw = max(1, int(round(1.4 * k * s / 9)))
    d.ellipse((c - sc * 1.55, c - sc * 1.55, c + sc * 1.55, c + sc * 1.55), fill=(6, 12, 18, 190), outline=color + (140,), width=lw)
    glyph = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    g = ImageDraw.Draw(glyph)
    P = lambda x, y: (c + x * sc, c + y * sc)
    for o in ICONS.get(kind, []):
        if o[0] == "circle":
            x, y, r = o[1:4]
            g.ellipse((c + (x - r) * sc, c + (y - r) * sc, c + (x + r) * sc, c + (y + r) * sc), outline=color + (255,), width=lw)
        elif o[0] == "dot":
            x, y, r = o[1:4]
            g.ellipse((c + (x - r) * sc, c + (y - r) * sc, c + (x + r) * sc, c + (y + r) * sc), fill=color + (255,))
        elif o[0] == "ellipse":
            x, y, rx, ry = o[1:5]
            g.ellipse((c + (x - rx) * sc, c + (y - ry) * sc, c + (x + rx) * sc, c + (y + ry) * sc), outline=color + (255,), width=lw)
        else:
            pts = [P(*q) for q in o[1]]
            if len(o) > 2 and o[2]:
                pts = pts + [pts[0]]
            g.line(pts, fill=color + (255,), width=lw, joint="curve")
            for q in (pts[0], pts[-1]):
                g.ellipse((q[0] - lw / 2, q[1] - lw / 2, q[0] + lw / 2, q[1] + lw / 2), fill=color + (255,))
    img.alpha_composite(glyph.filter(ImageFilter.GaussianBlur(2 * k)))      # a little glow
    img.alpha_composite(glyph)
    img = img.resize((half * 2, half * 2), Image.LANCZOS)
    a = np.asarray(img, np.float32) / 255
    out = np.empty_like(a)
    out[..., :3] = a[..., :3] * a[..., 3:4]
    out[..., 3] = a[..., 3]
    _icon_cache[key] = out
    return out


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


class OrbRenderer:
    PAGES, DUST, STEPS = 34, 150, 13

    def __init__(self, size):
        self.S = S = int(size)
        line = (np.arange(S, dtype=np.float32) - (S - 1) / 2) / (S / 2)
        self.line, self.whole = line, np.sqrt(line[None] ** 2 + line[:, None] ** 2)        # how far each pixel is from the middle, 1 at the edge
        rnd = np.random.default_rng(7)                                     # (always the same small brain)
        self.grain = rnd.random((S, S, 1), np.float32)                    # a soft glow in 256 steps shows rings without it
        middles, everywhere = unit(rnd.normal(size=(len(GROUPS), 3))), unit(rnd.normal(size=(self.PAGES, 3)))
        def apart(p):                                                       # they keep away from each other
            for _ in range(80):
                d = p[:, None] - p[None]
                p = unit(p + .3 / len(p) * (d / (np.sum(d * d, -1, keepdims=True) + .02)).sum(1))
            return p
        middles, everywhere, left, own = apart(middles), apart(everywhere), list(range(self.PAGES)), []
        group = np.arange(self.PAGES) % len(GROUPS)
        for g in group:                                                     # each group in turn takes the nearest page left
            own.append(left.pop(int(np.argmax(everywhere[left] @ middles[g]))))
        self.pages = (everywhere[own] * rnd.uniform(.84, 1, (self.PAGES, 1))).astype(np.float32)
        self.tint, self.weight = GROUPS[group], rnd.uniform(.5, 1.25, self.PAGES).astype(np.float32)
        self.dust = (unit(rnd.normal(size=(self.DUST, 3))) * (rnd.random((self.DUST, 1)) ** 1.5 * .95 + .05)).astype(np.float32)
        self.phase = (rnd.random(self.DUST) * TAU).astype(np.float32)
        links = [(i, j) for i in range(self.PAGES) for j in (i + len(GROUPS), i + 2 * len(GROUPS)) if j < self.PAGES] + [(i, i + 1) for i in range(0, self.PAGES - 1, 4)]
        a, b = (self.pages[[x[k] for x in links]][:, None] for k in (0, 1))
        w = np.linspace(0, 1, self.STEPS, dtype=np.float32)[None, :, None]
        self.links = ((a * (1 - w) + b * w) * (1 + .5 * w * (1 - w))).reshape(-1, 3)
        self.along = np.tile(w.ravel(), len(links)) + np.repeat(rnd.random(len(links)), self.STEPS).astype(np.float32)
        self.link_tint = np.repeat((self.tint[[x[0] for x in links]] + self.tint[[x[1] for x in links]]) / 2, self.STEPS, axis=0)
        self.col = np.array(COLORS["idle"], np.float32) / 255
        self.turn, self.last = 0.0, None

    def spots(self, out, x, y, sigma, color):
        """Soft spots of one size at x, y in pixels, which need not be whole."""
        S, k = len(out), max(1, math.ceil(sigma * 2.6))
        span = np.arange(-k, k + 1)
        x0, y0 = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
        gx, gy = (np.exp(-((span[None] - (v - v0)[:, None]) / sigma) ** 2 / 2) for v, v0 in ((x, x0), (y, y0)))
        px, py = x0[:, None] + span, y0[:, None] + span
        gx, gy = gx * ((px >= 0) & (px < S)), gy * ((py >= 0) & (py < S))
        at = (np.clip(py, 0, S - 1)[:, :, None] * S + np.clip(px, 0, S - 1)[:, None, :]).ravel()
        light = gy[:, :, None] * gx[:, None, :]
        for c in range(3):
            out[..., c] += np.bincount(at, (light * color[:, c].astype(np.float32)[:, None, None]).ravel(), S * S).reshape(S, S)

    def glow(self, out, r, color):
        g = np.exp(-(self.across / r) ** 2)
        out += (g[:, None] * g)[..., None] * color

    def ring(self, out, r, wpx, color, alpha):
        if alpha > .003:
            d = np.abs(self.rad - r) * self.S / 2 / wpx
            at = d < 2.5
            out[at] += np.exp(-d[at] ** 2)[:, None] * (color * alpha)

    def render(self, t, state="idle", amp=0.0, bands=None, size=1.0, fx=None, job=False, tools=None):
        """Returns (BGRA premultiplied uint8 array SxSx4, x offset in px for the 'miss' shake)."""
        S, bands = self.S, list(bands or []) or [0.0]
        self.col += (np.array(COLORS.get(state, COLORS["idle"]), np.float32) / 255 - self.col) * .12
        col, still = self.col, state == "muted"
        R = .56 * size                                                     # of half the window
        fxk, age = (fx or {}).get("kind"), (fx or {}).get("age", 99)
        shake = math.sin(age * 42) * (1 - age / .55) * R * .09 * S / 2 if fxk == "miss" and age < .55 else 0.0
        A = min(1.0, amp + ((1 - age / .8) * .6 if fxk == "wake" and age < .8 else 0))
        step, self.last = 0 if self.last is None else min(.2, max(0, t - self.last)), t
        self.turn += step * (0 if still else {"thinking": 1.1, "speaking": .35, "listening": .3}.get(state, .16))
        # small, only the middle of the window is drawn
        n = min(self.S, 2 * math.ceil(self.S * min(1, R * 1.8) / 2 + .5))
        cut = slice((self.S - n) // 2, (self.S - n) // 2 + n)
        S, self.across, self.rad, dither = n, self.line[cut], self.whole[cut, cut], self.grain[cut, cut]
        breath = 1 if still else 1 + .025 * math.sin(t * 1.1)

        c, s, tilt = math.cos(self.turn), math.sin(self.turn), .42
        turned = np.array([[c, 0, s], [s * math.sin(tilt), math.cos(tilt), -c * math.sin(tilt)], [-s * math.cos(tilt), math.sin(tilt), c * math.cos(tilt)]], np.float32)
        px = R * self.S / 2 * breath * (1 + A * .1)                             # the globe's radius in pixels
        mid, fine = (S - 1) / 2, max(.62, px / 90)                         # (a spot smaller than that would flicker from pixel to pixel)
        own = {"idle": .12, "muted": .85, "down": .95}.get(state, .5)                   # how much of its state's colour everything takes

        def put(points, sigma, tint, power):
            p = points @ turned.T
            near = .5 + .5 * p[:, 2]                                        # what is behind is fainter
            self.spots(rgb, mid + p[:, 0] * px, mid + p[:, 1] * px, sigma, (tint * (1 - own) + col * own) * (power * (.25 + .75 * near))[:, None])

        rgb = np.zeros((S, S, 3), np.float32)
        self.glow(rgb, R * .7, col * (.2 + A * .16))
        heart = .3 * (1 + A * .5 + .05 * math.sin(t * 1.7) * (not still))
        self.glow(rgb, R * heart * .7, col * .75)
        self.glow(rgb, R * heart * .32, WHITE * .8)
        small = min(1, px / 50)                                             # (small, a line would only be a haze)
        run = np.exp(-(((self.along - t * .8) % 1) * 7) ** 2) * (1.6 if state == "thinking" else 0)
        put(self.links, fine, self.link_tint, (.1 + .16 * A + run) * small * np.ones(len(self.links), np.float32))
        push = 1 + np.array([bands[i % len(bands)] for i in range(self.DUST)], np.float32) * .5
        put(self.dust * push[:, None], fine, np.broadcast_to(col * .5 + .5, (self.DUST, 3)), .34 * small * (.7 + .3 * np.sin(self.phase + t * (0 if still else 1.4))))
        loud = 1 + np.array([bands[i % len(bands)] for i in range(self.PAGES)], np.float32) * .8
        put(self.pages, max(2.2, px * .06), self.tint, .34 * self.weight * loud)
        put(self.pages, max(.8, px * .02), self.tint * .5 + .5, 1.1 * self.weight * loud)

        if state == "listening":
            for i in range(2):
                ph = (t * .6 + i / 2) % 1
                self.ring(rgb, R * (1.7 - .6 * ph), 1.6 + A * 2, col, math.sin(ph * math.pi) * (.14 + A * .4))
        if state == "speaking":
            self.ring(rgb, R * (1.16 + A * .3), 3 + A * 4, col, A * .3)
        if job:
            a = t * 1.2 - np.arange(12) * .07
            self.spots(rgb, mid + np.cos(a) * R * 1.32 * self.S / 2, mid + np.sin(a) * R * 1.32 * self.S / 2, max(1, px * .022), AMBER * np.linspace(.95, .05, 12, dtype=np.float32)[:, None])
        for kind, last, start, far, tint in (("wake", .8, .4, 1.3, WHITE), ("heard", .7, 1, .45, MINT)):
            if fxk == kind and age < last:
                e = ease(age / last)
                self.ring(rgb, R * (start + far * e), 4 - 2 * e, tint, (1 - e) * .6)

        rgb *= (.8 if still else .5 + .1 * math.sin(t * 1.2) if state == "down" else 1.0) * np.clip((1 - self.rad) * 8, 0, 1)[..., None]
        rgb = 1 - np.exp(-1.25 * rgb)                                       # bright light turns white, it is not cut off
        over = np.minimum(np.maximum(np.maximum(rgb[..., 0], rgb[..., 1]), rgb[..., 2]) * 1.1, 1)
        back = np.clip((1.16 * R - self.rad) / (.13 * R), 0, 1)
        back = .84 * back * back * (3 - 2 * back)                          # the dark glass it is in
        full = np.empty((S, S, 4), np.float32)
        full[..., :3] = (rgb + NIGHT * (back * (1 - over))[..., None])[..., ::-1]
        full[..., 3] = 1 - (1 - back) * (1 - over)
        full = full * 255 + dither * (full[..., 3:] > .004)
        full[..., :3] = np.minimum(full[..., :3], full[..., 3:])
        buf = np.zeros((self.S, self.S, 4), np.uint8)
        buf[cut, cut] = np.minimum(full, 255)
        S = self.S
        # tools in use: small icons orbiting, the newest brightest
        tl = [x for x in (tools or []) if x.get("k") in ICONS] if state == "thinking" else []
        if tl:
            f = buf.astype(np.float32) / 255
            for i, x in enumerate(tl):
                newest = i == len(tl) - 1
                ang = t * 0.5 + i * (TAU / max(3, len(tl))) - math.pi / 2
                appear = ease(min(1.0, float(x.get("age", 1)) / 0.5))
                rr = R * (1.38 + (1 - appear) * 0.25) * S / 2
                patch = icon_patch(x["k"], R * 0.12 * S / 2, COLORS["idle"] if newest else GREY)
                alpha = (0.95 if newest else 0.45) * appear
                ph = patch.shape[0]
                x0 = int(round(S / 2 + math.cos(ang) * rr - ph / 2))
                y0 = int(round(S / 2 + math.sin(ang) * rr - ph / 2))
                xa, ya, xb, yb = max(0, x0), max(0, y0), min(S, x0 + ph), min(S, y0 + ph)
                if xb <= xa or yb <= ya:
                    continue
                pp = patch[ya - y0:yb - y0, xa - x0:xb - x0] * alpha
                dst = f[ya:yb, xa:xb]
                rgb_p = pp[..., [2, 1, 0]]                      # the buffer is BGRA
                dst[..., :3] = rgb_p + dst[..., :3] * (1 - pp[..., 3:4])
                dst[..., 3] = pp[..., 3] + dst[..., 3] * (1 - pp[..., 3])
            buf = (np.clip(f, 0, 1) * 255).astype(np.uint8)
        return buf, shake
