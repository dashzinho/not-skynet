"""14 Dec 2026, a week of use reviewed: his screen (then called the stage) is read on a second screen, from a distance, and its quiet text was
too faint and too small: --mute on the stage about 3.0:1 at 13.5 and 12.5 px, --dim in the kit about 3.0:1 for 11 px
chart axes, sixteen kit rules at 12.5 px or less. Now the quiet colours have a contrast of 4.5:1 or more on the
backgrounds they stand on (worked out here from the values in the files), still quieter than the text beside them,
and nothing in the kit or on the screen is set smaller than 13 px. (There is one theme: dark. The screen, os/web/look.css,
is laid out as if it were always 1920 wide, and scaled: its px are units of that.)"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB = os.path.join(ROOT, "app", "features", "screen", "web")


def _read(name):
    return open(os.path.join(WEB, name), encoding="utf-8").read()


def _colour(text):
    """'#111216' or 'rgba(225,232,245,.38)' -> (r, g, b, alpha)"""
    text = text.strip()
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", text)
    if m:
        return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)) + (1.0,)
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)", text)
    if m:
        return (float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4) or 1))
    raise ValueError(text)


def _var(css, name):
    m = re.search(r"--%s\s*:\s*([^;]+);" % re.escape(name), css)
    return _colour(m.group(1)) if m else None


def _over(top, under):
    a = top[3]
    return tuple(top[i] * a + under[i] * (1 - a) for i in range(3)) + (1.0,)


def _lum(c):
    def lin(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def _contrast(text, back):
    """WCAG contrast of a (possibly see-through) text colour on an opaque background"""
    a, b = _lum(_over(text, back)), _lum(back)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _sizes(css):
    """every size set in px, by font-size or the font shorthand"""
    out = [float(x) for x in re.findall(r"font-size\s*:\s*([\d.]+)px", css)]
    out += [float(x) for x in re.findall(r"\bfont\s*:\s*[^;{}]*?\b([\d.]+)px", css)]
    return out


def run(check):
    kit, skit, kjs = _read("kit.css"), _read("stage-kit.css"), _read("kit.js")
    style, light, terms = (_read(os.path.join("..", "os", "web", f)) for f in ("look.css", "light.js", "terms.js"))

    # the screen itself: quiet text on the bare background and on what lies under the words of a window. (25 Dec 2026: a window
    # is no pane of glass any more. Under it the room's own dark gathers, --pool: for a page, for pages side by side, a darker one for a terminal, and a solid one while a window is carried.)
    bg = _var(style, "bg")
    # (26 Dec 2026: a window stands in the room, turned toward the brain, whose light dies away over it: its far edge is a little darker)
    pools = [_colour(c) for p in re.findall(r"--pool: ([^;]*);", style) for c in re.findall(r"rgba\([^)]*\)", p)]
    shade = _colour(re.search(r"\.glass \{[^}]*(rgba\([^)]*\))\)", style).group(1))
    pool = max(pools, key=lambda c: _lum(_over(c, bg)))
    mute, soft, ink = _var(style, "mute"), _var(style, "soft"), _var(style, "ink")
    on = {"the background": bg, "the lightest pool": _over(pool, bg)}
    worst = min(_contrast(mute, bg), _contrast(_over(shade, _over(mute, on["the lightest pool"])), _over(shade, on["the lightest pool"])))
    check("the screen's quiet text has a contrast of 4.5:1 or more (the background, a window)", len(pools) == 6 and "background: var(--pool)" in style and worst >= 4.5, f"{worst:.2f}:1 {pools}")
    inks = [_colour(c) for c in re.findall(r"(?<![-\w])color: (#[0-9a-f]{6}|rgba\([^)]*\))", style)]
    faint = min(_contrast(c, b) for c in inks for b in on.values())
    check("...and so has every other colour its text is set in", len(inks) > 5 and faint >= 4.5, f"{faint:.2f}:1 of {len(inks)}")
    check("...and is still quieter than the text beside it", _lum(_over(mute, bg)) < _lum(_over(soft, bg)) < _lum(_over(ink, bg)), "")

    # the kit: its dimmest colour (chart axes, list markers, 'updated') on the page and on a card
    root = kit[kit.index(":root"):kit.index("}", kit.index(":root"))]
    kbg, surface, dim, muted, fg = (_var(root, n) for n in ("bg", "surface", "dim", "muted", "fg"))
    worst = min(_contrast(dim, kbg), _contrast(dim, surface))
    check("the kit's dimmest text has a contrast of 4.5:1 or more (the page, a card)", worst >= 4.5, f"{worst:.2f}:1")
    check("...and is not brighter than the kit's quiet text, which is quieter than its text", _lum(dim) <= _lum(muted) < _lum(fg), "")

    # the kit as the stage draws it (stage-kit.css): on the stage's background and on its glass surface
    sroot = skit[skit.index("body.k-stage {"):skit.index("}", skit.index("body.k-stage {"))]
    sdim, smuted, sfg, ssurface = (_var(sroot, n) for n in ("dim", "muted", "fg", "surface"))
    worst = min(_contrast(sdim, bg), _contrast(sdim, _over(ssurface, bg)))
    check("the same on the stage's pages (stage-kit.css)", worst >= 4.5, f"{worst:.2f}:1")
    check("...still the quietest there", _lum(_over(sdim, bg)) < _lum(_over(smuted, bg)) < _lum(_over(sfg, bg)), "")

    # nothing smaller than 13 px, in the style sheets and in what the kit sets by hand on a chart
    for name, css in (("look.css", style), ("kit.css", kit), ("stage-kit.css", skit)):
        small = sorted({s for s in _sizes(css) if s < 13})
        check(f"no text smaller than 13 px in {name}", not small and len(_sizes(css)) > 5, f"{small} of {len(_sizes(css))} sizes")
    byhand = [float(x) for x in re.findall(r"\.style\.font(?:Size)?\s*=\s*'[^']*?\b([\d.]+)px", kjs)]
    check("no text smaller than 13 px set by the kit's script", byhand and min(byhand) >= 13, str(sorted(set(byhand))))
    # what the screen sets by hand: the names of the pages, drawn on the brain, and the terminals
    m, t = re.search(r"size = far \? far\.size : c && pointed \? (\d+) : c \? (\d+) : chosen \? (\d+) : (\d+)", light), re.search(r"\bSIZE = (\d+)", terms)
    byhand = [int(x) for x in (m.groups() if m else ()) + (t.groups() if t else ())]
    check("no text smaller than 13 px drawn by the screen's scripts (the names on the brain, a terminal)", len(byhand) == 5 and min(byhand) >= 13, str(byhand))
