"""Draws the glance card and the live captions that sit next to the floating orb (core/orb.pyw shows them).
The card is the compact form of a display page. It opens on one thing: the number that matters (the page's
data-focus stat, else its first), with its change and a small ring or sparkline; "more" (or a click) shows the rest.
The card before it stays faintly stacked behind for a couple of minutes. A live value that changes glows green or red
for a moment. The look matches the display and pop-ups: a plain, clean dark panel with clear type; only the orb has
the Assistant look. Pillow, drawn at the screen's DPI."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "C:/Windows/Fonts/SegUIVar.ttf"
FALLBACK = {"Regular": "C:/Windows/Fonts/segoeui.ttf", "Semibold Text": "C:/Windows/Fonts/seguisb.ttf",
            "Semibold Display": "C:/Windows/Fonts/seguisb.ttf", "Semilight Text": "C:/Windows/Fonts/segoeuisl.ttf",
            "Light Display": "C:/Windows/Fonts/segoeuil.ttf"}
# Few colours: one accent (cyan); amber for a warning, red for an alert; green and red only for a change up or down
TONE = {"good": (62, 207, 142), "bad": (241, 106, 106), "warn": (245, 176, 65), "accent": (122, 167, 255), "muted": (139, 141, 152)}
ACC = TONE["accent"]
FG, MUTED, DIM = (236, 236, 241), (139, 141, 152), (132, 134, 143)          # (the kit's own greys: DIM was 3:1 on the panel)
_fonts = {}


def font(size, style="Regular"):
    key = (size, style)
    if key not in _fonts:
        try:
            f = ImageFont.truetype(FONT, size)
            f.set_variation_by_name(style)
        except Exception:
            try:
                f = ImageFont.truetype(FALLBACK.get(style, FALLBACK["Regular"]), size)
            except Exception:
                f = ImageFont.load_default()
        _fonts[key] = f
    return _fonts[key]


def mono(size, weight="Light"):
    """Numbers: the display face, semibold (the name stays from the earlier monospace look)."""
    return font(size, "Semibold Display")


def fit(text, f, width):
    """Text cut with an ellipsis so it fits the width."""
    text = str(text or "")
    if f.getlength(text) <= width:
        return text
    while text and f.getlength(text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def wrap(text, f, width, max_lines, keep="start"):
    words, lines, cur = str(text or "").split(), [], ""
    while words:
        w = words.pop(0)
        if len(w) > 1 and f.getlength(w) > width:      # (a word wider than the panel, a path or a link, ran off its edge unseen)
            n = next(i for i in range(len(w) - 1, 0, -1) if i == 1 or f.getlength(w[:i]) <= width)
            w, rest = w[:n], w[n:]
            words.insert(0, rest)
        t = (cur + " " + w).strip()
        if f.getlength(t) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        if keep == "end":       # live speech: show the latest words
            lines = lines[-max_lines:]
            while f.getlength("…" + lines[0]) > width and " " in lines[0]:      # (room for the ellipsis: it ran into the edge)
                lines[0] = lines[0].split(" ", 1)[1]
            lines[0] = "…" + lines[0]
        else:
            lines = lines[:max_lines]
            lines[-1] = fit(lines[-1] + " …", f, width)
    return lines


def spaced(draw, xy, text, f, fill, spacing):
    """Small caps style label with letter spacing."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + spacing
    return x


def delta_tone(d, good_dir=""):
    d = str(d or "").strip()
    neg, pos = d[:1] in "-−–▼↓", d[:1] in "+▲↑"
    if not (neg or pos):
        return MUTED, d
    up_good = good_dir != "down"
    good = pos == up_good
    return (TONE["good"] if good else TONE["bad"]), ("▲ " if pos else "▼ ") + d.lstrip("+-−–▲▼↑↓ ")


def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(round(x + (y - x) * k)) for x, y in zip(a, b))


class Layout:
    def __init__(self, s):
        self.s = s
        self.ops = []          # (kind, args) to draw once the height is known
        self.h = 0

    def px(self, v):
        return int(round(v * self.s))


def value_color(card, st):
    """A live value that just changed glows green (up) or red (down) and settles back over two seconds."""
    col = TONE.get(st.get("tone"), FG)
    fl, age = (card.get("flash") or {}).get(st.get("label")), card.get("flashAge")
    if fl and age is not None and age < 2:
        col = mix(TONE["good"] if fl == "up" else TONE["bad"], col, max(0.0, (age - 0.6) / 1.4))
    return col


def build_focus(card, s, width, L, y):
    """The headline: one number, big and thin, with its label, change and a ring or sparkline."""
    px = L.px
    pad, inner = px(20), width - 2 * px(20)
    stats = card.get("stats") or []
    st = stats[min(len(stats) - 1, int(card.get("focus") or 0))]
    flab = font(px(12), "Regular")
    ring = st.get("ring")
    rw = px(64) if ring is not None else 0
    L.ops.append(("label", (pad, y), fit(str(st.get("label", "")), flab, inner - rw - px(8)), flab, MUTED, 0))
    y += px(18)
    val = str(st.get("value", ""))
    size = 44 if len(val) <= 7 else 36 if len(val) <= 10 else 28 if len(val) <= 14 else 22
    fv = mono(px(size))
    L.ops.append(("glowtext", (pad, y), fit(val, fv, inner - rw - px(8)), fv, value_color(card, st)))
    if ring is not None:
        L.ops.append(("ring", (pad + inner - px(29), y + px(22)), px(28), [(ring, TONE.get(st.get("tone"), ACC))], ""))
    y += px(size + 14)
    if st.get("delta"):
        dc, dt = delta_tone(st["delta"], st.get("good", ""))
        fd = mono(px(13), "Regular")
        L.ops.append(("chip", (pad, y), dt, fd, dc))
        y += px(26)
    return y


def build_card(card, s, width):
    """Draw operations and height for the card panel."""
    L = Layout(s)
    px = L.px
    pad, inner = px(20), width - 2 * px(20)
    y = px(17)
    ft, fsub = font(px(16), "Semibold Text"), font(px(12))
    if card.get("title"):
        L.ops.append(("text", (pad, y), fit(card["title"], ft, inner), ft, FG))
        y += px(25)
    expanded = bool(card.get("expanded"))
    if card.get("sub") and expanded:
        for line in wrap(card["sub"], fsub, inner, 2):
            L.ops.append(("text", (pad, y), line, fsub, MUTED))
            y += px(17)
    stats = card.get("stats") or []
    rows = card.get("rows") or []
    spark = card.get("spark")
    hidden = 0
    if stats and not expanded:
        y += px(8)
        y = build_focus(card, s, width, L, y)
        hidden = len(stats) - 1 + (len(rows) if rows else 0)
    elif stats:
        y += px(10)
        cols = 2 if len(stats) > 1 else 1
        gap = px(10)
        tw = (inner - gap * (cols - 1)) // cols
        th = px(76)
        flab, fdel = font(px(12), "Regular"), font(px(12), "Semibold Text")
        for i, st in enumerate(stats[:4]):
            cx, cy = pad + (i % cols) * (tw + gap), y + (i // cols) * (th + gap)
            L.ops.append(("tile", (cx, cy, cx + tw, cy + th)))
            label = fit(str(st.get("label", "")), flab, tw - px(24))
            L.ops.append(("label", (cx + px(12), cy + px(10)), label, flab, MUTED, 0))
            val = str(st.get("value", ""))
            size = 24 if len(val) <= 8 else 19 if len(val) <= 12 else 15
            fv = mono(px(size))
            L.ops.append(("glowtext", (cx + px(12), cy + px(26)), fit(val, fv, tw - px(24)), fv, value_color(card, st)))
            if st.get("delta"):
                dc, dt = delta_tone(st["delta"], st.get("good", ""))
                L.ops.append(("text", (cx + px(12), cy + px(55)), fit(dt, fdel, tw - px(24)), fdel, dc))
        y += ((len(stats[:4]) + cols - 1) // cols) * (th + gap) - gap
    rg = card.get("ring")
    if rg and (expanded or not stats):
        y += px(12)
        R = px(46)
        cx = pad + R + px(4)
        if rg.get("parts"):
            arcs = [(p["f"], ACC if i == 0 else mix(ACC, (169, 183, 198), 0.35 * i)) for i, p in enumerate(rg["parts"])]
            L.ops.append(("ring", (cx, y + R), R, arcs, ""))
            fl = font(px(12.5))
            fn = mono(px(12.5), "Regular")
            for i, p in enumerate(rg["parts"][:4]):
                ly = y + px(8) + i * px(22)
                L.ops.append(("swatch", (cx + R + px(18), ly + px(8)), arcs[i][1]))
                L.ops.append(("text", (cx + R + px(36), ly), fit(p["l"], fl, inner - 2 * R - px(96)), fl, FG))
                pct = f"{round(p['f'] * 100)}%"
                L.ops.append(("text", (pad + inner - fn.getlength(pct), ly), pct, fn, (205, 214, 224)))
        else:
            v = rg.get("value")
            txt = f"{v:g}{rg.get('unit') or ''}" if isinstance(v, (int, float)) else str(v)
            L.ops.append(("ring", (cx, y + R), R, [(rg.get("f", 0), ACC)], txt))
            fl = font(px(10.5), "Semibold Text")
            L.ops.append(("label", (cx + R + px(20), y + R - px(16)), fit(rg.get("label") or "", fl, inner - 2 * R - px(30)), fl, MUTED, 0))
            fo = mono(px(14), "Regular")
            of = f"of {rg.get('max'):g}" if isinstance(rg.get("max"), (int, float)) else ""
            L.ops.append(("text", (cx + R + px(20), y + R + px(2)), rg.get("centre") or of, fo, (205, 214, 224)))
        y += 2 * R + px(4)
    if spark and len(spark.get("values") or []) >= 3:
        y += px(12)
        if spark.get("label") and expanded:
            fl = font(px(10), "Semibold Text")
            L.ops.append(("label", (pad, y), fit(spark["label"], fl, inner), fl, MUTED, 0))
            y += px(18)
        hh = px(58 if expanded else 44)
        L.ops.append(("spark", (pad, y, pad + inner, y + hh), spark["values"], bool(spark.get("bars"))))
        y += hh
    if rows and (expanded or not stats):
        y += px(10)
        fr, frr = font(px(13.5)), mono(px(13), "Regular")
        show = rows[:5] if expanded else rows[:3]
        for i, r in enumerate(show):
            if i:
                L.ops.append(("rule", (pad, y - px(5), pad + inner, y - px(5))))
            right = str(r.get("r") or "")
            rw = frr.getlength(right) if right else 0
            col = TONE.get(r.get("tone"), FG)
            L.ops.append(("text", (pad, y), fit(r.get("l", ""), fr, inner - rw - (px(12) if right else 0)), fr, FG))
            if right:
                L.ops.append(("text", (pad + inner - rw, y + px(1)), right, frr, col if r.get("tone") else (205, 214, 224)))
            y += px(27)
        y -= px(4)
        if not expanded and len(rows) > 3:
            hidden = len(rows) - 3
    if card.get("note") and not stats and not rows:
        y += px(6)
        fn = font(px(14))
        for line in wrap(card["note"], fn, inner, 4):
            L.ops.append(("text", (pad, y), line, fn, (214, 222, 232)))
            y += px(20)
    y += px(14)
    ff = font(px(11))
    hint = (f"+{hidden} more · say “more”, or click for the page" if hidden and not expanded
            else "Click, or say “show me”, for the full page")
    L.ops.append(("text", (pad, y), hint, ff, DIM))
    y += px(16) + px(14)
    L.h = y
    return L


def has_captions(cap):
    """Is there anything of the captions to draw? (each of these is a part of build_caps)"""
    return bool(cap) and any(cap.get(k) for k in ("ask", "you", "status", "steps", "bg", "said", "ready"))


def waited(mins):
    return f"{mins} min" if mins else "now"


def build_caps(cap, s, width, accent):
    L = Layout(s)
    px = L.px
    pad, inner = px(18), width - 2 * px(18)
    y = px(12)
    fl = font(px(11), "Semibold Text")
    if cap.get("ask"):                        # the question waiting for their yes: first, until it is answered
        fq, ft = font(px(13.5), "Semibold Text"), font(px(13.5))
        L.ops.append(("dot", (pad + px(4), y + px(10)), TONE["warn"]))
        L.ops.append(("text", (pad + px(16), y), f"Needs your yes · {waited(cap['ask'].get('mins'))}", fq, TONE["warn"]))
        y += px(22)
        for line in wrap(cap["ask"].get("text"), ft, inner - px(16), 7):       # (as the app cut it: its end is on the panel)
            L.ops.append(("text", (pad + px(16), y), line, ft, FG))
            y += px(19)
        L.ops.append(("text", (pad + px(16), y + px(2)), "Say yes or no", font(px(12)), MUTED))
        y += px(26)
    if cap.get("you"):
        fy = font(px(13.5), "Semilight Text")
        L.ops.append(("label", (pad, y), "You", fl, DIM, 0))
        y += px(15)
        for line in wrap("“" + cap["you"] + "”", fy, inner, 2):
            L.ops.append(("text", (pad, y), line, fy, (176, 186, 198)))
            y += px(19)
        y += px(6)
    if cap.get("status"):
        fs = font(px(13.5), "Semibold Text")
        L.ops.append(("dot", (pad + px(4), y + px(10)), accent))
        L.ops.append(("text", (pad + px(16), y), fit(cap["status"], fs, inner - px(16)), fs, accent))
        y += px(24)
    if cap.get("steps"):                      # what he has done for this answer, the current step lit
        fst = font(px(12.5), "Regular")
        for st in cap["steps"]:
            col = accent if st.get("now") else DIM
            L.ops.append(("dot", (pad + px(4), y + px(8)), col if st.get("now") else MUTED))
            L.ops.append(("text", (pad + px(16), y), fit(str(st.get("t") or ""), fst, inner - px(16)), fst, accent if st.get("now") else MUTED))
            y += px(19)
        y += px(6)
    if cap.get("bg"):                         # his background helpers: what, how long, what now
        L.ops.append(("label", (pad, y), "In the background", fl, DIM, 0))
        y += px(15)
        fb, fbs = font(px(13), "Semibold Text"), font(px(12), "Regular")
        for h in cap["bg"]:
            tone = {"working": accent, "quiet": TONE["warn"], "stopped": TONE["bad"], "done": TONE["good"]}.get(h.get("state"), MUTED)
            mins = int(h.get("mins") or 0)
            head = f"{h.get('what') or 'A job'} · {'done' if h.get('state') == 'done' else 'quiet' if h.get('state') == 'quiet' else 'stopped?' if h.get('state') == 'stopped' else (str(mins) + ' min' if mins else 'just started')}"
            L.ops.append(("dot", (pad + px(4), y + px(9)), tone))
            L.ops.append(("text", (pad + px(16), y), fit(head, fb, inner - px(16)), fb, FG))
            y += px(19)
            if h.get("step"):
                L.ops.append(("text", (pad + px(16), y), fit(str(h["step"]), fbs, inner - px(16)), fbs, MUTED))
                y += px(18)
        y += px(6)
    if cap.get("said"):
        fs = font(px(15))
        for line in wrap(cap["said"], fs, inner, 3, keep="end"):
            L.ops.append(("text", (pad, y), line, fs, FG))
            y += px(21)
        y += px(6 if cap.get("ready") else 2)
    if cap.get("ready"):                      # finished, waiting for them to ask for it (in the stage's words)
        L.ops.append(("label", (pad, y), "Ready", fl, DIM, 0))
        y += px(15)
        fb, fbs = font(px(13), "Semibold Text"), font(px(12), "Regular")
        for r in cap["ready"]:
            aside = r.get("parked") or r.get("part")
            n, left = int(r.get("done") or 0), int(r.get("left") or 0)
            hint = (("Put aside" if r.get("parked") else "Part heard") + (f" · {n} of {n + left}" if n + left else "") + ": say “back to” and its name"
                    if aside else "Ready when you are: say its name")
            L.ops.append(("dot", (pad + px(4), y + px(9)), MUTED if aside else TONE["good"]))
            L.ops.append(("text", (pad + px(16), y), fit(f"{r.get('name') or 'Something'} · {waited(r.get('mins'))}", fb, inner - px(16)), fb, FG))
            y += px(19)
            L.ops.append(("text", (pad + px(16), y), fit(hint, fbs, inner - px(16)), fbs, MUTED))
            y += px(18)
        y += px(6)
    y += px(8)
    L.h = y
    return L


def smooth(img, kind, at, color, **how):
    """A shape of ImageDraw laid over img with soft edges, drawn four times the size: Pillow draws its shapes in whole
    pixels, and writes over what is there instead of laying them on it."""
    xy = [tuple(p) for p in at] if isinstance(at[0], (tuple, list)) else [tuple(at[:2]), tuple(at[2:])]
    room = 2 + how.get("width", 0)
    x0, y0 = (int(min(p[i] for p in xy)) - room for i in (0, 1))
    w, h = (int(max(p[i] for p in xy)) + room + 1 - o for i, o in ((0, x0), (1, y0)))
    mask = Image.new("L", (4 * w, 4 * h), 0)
    ink = {"outline" if kind == "rounded_rectangle" and "width" in how else "fill": 255}
    getattr(ImageDraw.Draw(mask), kind)([((x - x0) * 4, (y - y0) * 4) for x, y in xy], **ink, **{k: v * 4 if k in ("width", "radius") else v for k, v in how.items()})
    a = mask.resize((w, h), Image.BOX).point(lambda v: v * color[3] // 255)
    part = Image.new("RGBA", (w, h), color[:3] + (0,))
    part.putalpha(a)
    whole = Image.new("RGBA", img.size, (0, 0, 0, 0))
    whole.paste(part, (x0, y0))                                 # (part of it may lie outside)
    img.alpha_composite(whole)


def panel(img, box, s, glow=None, scan=None, alpha=1.0):
    """A plain dark panel with a hairline border and a soft shadow. alpha < 1 for the faded cards stacked behind.
    glow: a faint accent border while a new card arrives (scan is accepted and ignored: the old look had a scan line)."""
    x0, y0, x1, y1 = box
    r = int(14 * s)
    a = lambda v: int(v * alpha)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    # (it fades out inside the picture's 18 px margin: wider, it ended in a visible box over a light window)
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + int(4 * s), x1, y1 + int(4 * s)), r, fill=(0, 0, 0, a(110)))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7 * s)))
    # the floaters' look (22 Nov 2026: "it doesn't feel integrated"): deep glass with a cool-to-violet tint, a lit
    # top edge in the accent, a faint inner glow, so the orb, its captions and the floaters read as one system
    w, h = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = (xx / max(1, w)) * 0.6 + (yy / max(1, h)) * 0.4
    col = np.stack([15 + 10 * k, 17 + 4 * k, 24 + 14 * k], -1)                 # #0f1118 -> violet hint
    glow_top = np.clip(1 - yy / (h * 0.7), 0, 1)[..., None] ** 2
    col = col + glow_top * np.array([10, 18, 34], np.float32)               # a breath of blue light from the top
    fill = Image.fromarray(np.dstack([np.clip(col, 0, 255), np.full((h, w), a(246), np.float32)]).astype(np.uint8), "RGBA")
    mask = Image.new("L", (4 * w, 4 * h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 4 * w - 1, 4 * h - 1), 4 * r, fill=255)
    mask = mask.resize((w, h), Image.BOX)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(fill, (x0, y0), mask)
    img.alpha_composite(layer)
    border = ACC + (a(110),) if glow else (255, 255, 255, a(22))
    smooth(img, "rounded_rectangle", box, border, radius=r, width=max(1, int(s)))
    edge = Image.new("RGBA", img.size, (0, 0, 0, 0))                          # the lit top edge, brightest in the middle
    ex = np.linspace(-1, 1, max(2, w - 2 * r))
    line = (np.clip(1 - ex ** 2, 0, 1) * a(170)).astype(np.uint8)
    strip = np.zeros((max(1, int(s)), len(line), 4), np.uint8)
    strip[..., 0], strip[..., 1], strip[..., 2], strip[..., 3] = ACC[0], ACC[1], ACC[2], line
    edge.paste(Image.fromarray(strip, "RGBA"), (x0 + r, y0))
    img.alpha_composite(edge)


def paint(base, ops, ox, oy, s):
    # Everything is drawn on its own transparent layer and composited over the glass at the end: Pillow overwrites
    # pixels (alpha included) when drawing on an RGBA image, which would punch see-through holes in the card
    img = Image.new("RGBA", base.size, (0, 0, 0, 0))
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d, dg = ImageDraw.Draw(img), ImageDraw.Draw(glow)
    for op in ops:
        k = op[0]
        if k == "text":
            (x, y), t, f, col = op[1], op[2], op[3], op[4]
            d.text((ox + x, oy + y), t, font=f, fill=col + (255,))
        elif k == "glowtext":
            (x, y), t, f, col = op[1], op[2], op[3], op[4]
            d.text((ox + x, oy + y), t, font=f, fill=col + (255,))
        elif k == "label":
            (x, y), t, f, col, sp = op[1], op[2], op[3], op[4], op[5]
            spaced(d, (ox + x, oy + y), t, f, col + (255,), sp)
        elif k == "pip":
            x, y = op[1]
            r = 3 * s
            d.rectangle((ox + x - r, oy + y - r, ox + x + r, oy + y + r), fill=ACC + (255,))
            dg.ellipse((ox + x - r * 3, oy + y - r * 3, ox + x + r * 3, oy + y + r * 3), fill=ACC + (160,))
        elif k == "chip":
            (x, y), t, f, col = op[1], op[2], op[3], op[4]
            w = f.getlength(t)
            smooth(img, "rounded_rectangle", (ox + x, oy + y, ox + x + w + 14 * s, oy + y + 20 * s), col + (26,), radius=int(5 * s))
            d.text((ox + x + 7 * s, oy + y + 2 * s), t, font=f, fill=col + (255,))
        elif k == "swatch":
            (x, y), col = op[1], op[2]
            smooth(img, "rounded_rectangle", (ox + x, oy + y - 1.5 * s, ox + x + 10 * s, oy + y + 1.5 * s), col + (255,), radius=1.5 * s)
        elif k == "ring":
            (cx, cy), R, arcs, centre = op[1], op[2], op[3], op[4]
            cx, cy = ox + cx, oy + cy
            n = len(arcs)
            w = max(3, int((5 if n > 1 else 6) * s))
            for i, (f, col) in enumerate(arcs):
                rr = R - i * (w + 3 * s)
                box = (cx - rr, cy - rr, cx + rr, cy + rr)
                smooth(img, "arc", box, (255, 255, 255, 18), start=0, end=360, width=w)
                if f > 0.003:
                    end = -90 + 360 * min(1.0, f)
                    smooth(img, "arc", box, col + (255,), start=-90, end=end, width=w)
            if centre:
                fc = mono(int(R * 0.42))
                tw = fc.getlength(centre)
                d.text((cx - tw / 2, cy - R * 0.28), centre, font=fc, fill=FG + (255,))
        elif k == "tile":
            x0, y0, x1, y1 = op[1]
            at = (ox + x0, oy + y0, ox + x1, oy + y1)
            smooth(img, "rounded_rectangle", at, (255, 255, 255, 8), radius=int(10 * s))
            smooth(img, "rounded_rectangle", at, (255, 255, 255, 16), radius=int(10 * s), width=1)
        elif k == "rule":
            x0, y0, x1, y1 = op[1]
            d.line((ox + x0, oy + y0, ox + x1, oy + y1), fill=(255, 255, 255, 14), width=1)
        elif k == "dot":
            (x, y), col = op[1], op[2]
            r = 4 * s
            dg.ellipse((ox + x - r * 2.2, oy + y - r * 2.2, ox + x + r * 2.2, oy + y + r * 2.2), fill=col + (120,))
            smooth(img, "ellipse", (ox + x - r, oy + y - r, ox + x + r, oy + y + r), col + (255,))
        elif k == "spark":
            x0, y0, x1, y1 = op[1]
            vals, bars = op[2], op[3]
            x0, x1, y0, y1 = ox + x0, ox + x1, oy + y0, oy + y1
            lo, hi = min(vals), max(vals)
            rng = (hi - lo) or 1
            col = ACC                       # the accent; the change itself is shown in the headline's colour
            n = len(vals)
            if bars:
                bw = (x1 - x0) / n
                for i, v in enumerate(vals):
                    hh = max(2, (v - min(0, lo)) / ((hi - min(0, lo)) or 1) * (y1 - y0))
                    smooth(img, "rounded_rectangle", (x0 + i * bw + 1, y1 - hh, x0 + (i + 1) * bw - 2, y1), ACC + (190,), radius=int(2 * s))
                continue
            pts = [(x0 + i * (x1 - x0) / (n - 1), y1 - 3 - (v - lo) / rng * (y1 - y0 - 6)) for i, v in enumerate(vals)]
            poly = Image.new("L", img.size, 0)
            ImageDraw.Draw(poly).polygon(pts + [(x1, y1), (x0, y1)], fill=255)
            grad = np.zeros((img.size[1], img.size[0]), np.float32)
            top, bot = int(min(p[1] for p in pts)), int(y1)
            grad[top:bot + 1, :] = np.linspace(45, 0, bot - top + 1)[:, None]
            layer = Image.new("RGBA", img.size, col + (0,))
            layer.putalpha(Image.fromarray((np.asarray(poly, np.float32) / 255 * grad).astype(np.uint8)))
            img.alpha_composite(layer)
            smooth(img, "line", pts, col + (255,), width=max(2, int(1.8 * s)), joint="curve")
            ex, ey = pts[-1]
            smooth(img, "ellipse", (ex - 3 * s, ey - 3 * s, ex + 3 * s, ey + 3 * s), col + (255,))
    base.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5 * s)))
    base.alpha_composite(img)


def render(card, cap, s=1.0, accent=(111, 220, 255), fresh=0.0):
    """RGBA image of the card (if any) stacked above the captions (if any), plus the card's box for clicks.
    fresh (1 -> 0 while a new card arrives) adds an accent glow and runs the scan line down the card."""
    width = int(372 * s)
    m = int(18 * s)                        # margin for the shadow
    gap = int(10 * s)
    lc = build_card(card, s, width) if card else None
    lp = build_caps(cap, s, width, accent) if has_captions(cap) else None
    if not lc and not lp:
        return None, None
    stack = [x for x in ((card or {}).get("stack") or []) if x.get("title")][:2] if lc else []
    peek = int(22 * s)                     # how much of each card behind shows above it
    top = len(stack) * peek
    h = m * 2 + top + (lc.h if lc else 0) + (lp.h if lp else 0) + (gap if lc and lp else 0)
    img = Image.new("RGBA", (width + 2 * m, h), (0, 0, 0, 0))
    y = m + top
    card_box = None
    if lc:
        # the cards before this one, faint, stacked behind it (furthest first)
        for i in reversed(range(len(stack))):
            inset, yy = int((i + 1) * 12 * s), y - (i + 1) * peek
            al = 0.55 / (i + 1)
            panel(img, (m + inset, yy, m + width - inset, yy + peek + int(30 * s)), s, alpha=0.92 - 0.2 * i)
            ft, fv = font(int(11.5 * s), "Semibold Text"), mono(int(11.5 * s), "Regular")
            dd = ImageDraw.Draw(img)
            title = fit(stack[i]["title"], ft, width - 2 * inset - int(110 * s))
            dd.text((m + inset + int(14 * s), yy + int(4 * s)), title, font=ft, fill=MUTED + (int(255 * al * 1.4),))
            val = fit(str(stack[i].get("value") or ""), fv, int(90 * s))
            dd.text((m + width - inset - int(14 * s) - fv.getlength(val), yy + int(4 * s)), val, font=fv, fill=MUTED + (int(255 * al * 1.4),))
        card_box = (m, y, m + width, y + lc.h)
        glow = ACC if fresh > 0.05 else None
        panel(img, card_box, s, glow, scan=(1 - fresh) if 0.02 < fresh < 1 else None)
        paint(img, lc.ops, m, y, s)
        y += lc.h + gap
    if lp:
        panel(img, (m, y, m + width, y + lp.h), s)
        paint(img, lp.ops, m, y, s)
    return img, card_box


def to_bgra_premultiplied(img):
    a = np.asarray(img, dtype=np.float32)
    alpha = a[..., 3:4] / 255.0
    out = np.empty(a.shape, np.uint8)
    out[..., 0] = (a[..., 2:3] * alpha)[..., 0]
    out[..., 1] = (a[..., 1:2] * alpha)[..., 0]
    out[..., 2] = (a[..., 0:1] * alpha)[..., 0]
    out[..., 3] = a[..., 3]
    return np.ascontiguousarray(out)
