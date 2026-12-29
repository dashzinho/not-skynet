"""22 Nov 2026: "visualisations and speaking need to feel like an OS: floaters coming and going, he speaks about info
and shows me slides, highlighting stuff". The floater presents: steps are slides that come and go with his voice,
spoken numbers light up the figure on screen, a working floater shows what he is doing until the answer's slides
take its place, the panel is a living HUD (state, progress, captions, voice glow), and nothing needs a click."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()


def run(check):
    kit, css, pop, disp = rd("app", "features", "screen", "web", "kit.js"), rd("app", "features", "screen", "web", "kit.css"), rd("app", "features", "screen", "web", "popup.html"), rd("app", "features", "screen", "display.js")

    # spoken numbers: the parser the highlight uses
    a, b = kit.index("  const UNITS"), kit.index("  function spot(text)")
    js = kit[a:b] + r"""
console.log(JSON.stringify({ n: ['about twelve thousand francs', 'three hundred and twenty dollars', 'eighteen percent', 'CHF 12,480', '-$320', '1.5k', 'a hundred and twelve', 'three point five'].map(numbersIn),
  same: [sameNumber(12000, 12480), sameNumber(320, 320), sameNumber(5, 6), sameNumber(12000, 15000)] }));"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the number parser runs", False, r.stderr[-300:]); return
    check("spoken numbers are read as numbers", o["n"] == [[12000], [320], [18], [12480], [320], [1500], [112], [3.5]], str(o["n"]))
    check("'about twelve thousand' is CHF 12,480, but 5 is not 6 and 12k is not 15k", o["same"] == [True, True, False, False], str(o["same"]))
    check("the highlight scores numbers on the page", "numbersIn((el.dataset.value" in kit and "sameNumber(n, Math.abs(o))" in kit)

    # slides that come and go
    check("the floater's steps are slides (k-slides), not a pile", "k-slides" in kit and "k-step-out" in kit and "k-slidein3d" in css and "k-slideout3d" in css)
    check("a slide leaves before the next arrives", "prev.classList.add('k-step-out')" in kit and "setTimeout(swap, 260)" in kit)
    check("an overview never closes on a timer while he uses it", "J.explore.owns(p.slot)) continue;" in disp)

    # the working floater
    check("a working floater after 3 s, only when nothing else is on screen", "const WORK_ID = 'assistant-working.html'" in disp and "setTimeout(() => { if (work && work.at === at) workShow(); }, 3000)" in disp
          and "openPopup({ id: WORK_ID, html }, 'small');                // beside whatever is up" in disp)
    check("it follows what he does (narration, each tool) and goes with the answer", "J.on('work:narration'" in disp and "J.on('work:step'" in disp and "J.on('reply:final'" in disp)
    rep = rd("app", "core", "mind", "replies.js")
    check("the reply module tells it (narration, tool steps)", "J.emit('work:step', st)" in rep and "J.emit('work:narration', t)" in rep)
    check("the working floater is never offered to the mind as 'your pop-up'", "const up = pops.filter((p) => p.open && p.id !== WORK_ID)" in disp)

    # the HUD
    for what, needle in [("a state chip (working, presenting n/m, speaking)", "Presenting · ${dots.i + 1}/${dots.n}"), ("live captions", "function caption(text)"),
                         ("a glow that follows his voice", "m.t === 'vlevel'"), ("a progress rail", 'id="rail"'), ("quiet sounds, can be turned off", "sounds: settings.popupSounds !== false")]:
        check("the HUD has " + what, needle in pop or needle in disp)
    check("the frame stays see-through (same colour scheme), the panel never scrolls sideways", "color-scheme: dark; }" in pop and "overflow: clip" in pop)

    # a page from a script still counts as shown (no wrong 'facts without a page' nudge)
    check("a page written any way counts as shown", "J.emit('display:written', show)" in disp and "J.on('display:written'" in rep)

    # hearing: his voices' names are hints
    lis = rd("app", "features", "ears", "listener.py")
    check("voice names are hints for the hearing, without needing re at import", "def voice_names()" in lis and "+ voice_names())" in lis
          and "re.split" not in lis[lis.index("def voice_names"):lis.index("BASE_HOTWORDS =")])

    # 22 Nov 2026: the finished briefing stayed up and the next topic's answer ran through its captions
    check("a page nobody presents never pops up", "not shown: no answer is presenting it" in disp)
    check("an earlier answer's pop-up stays quiet (no captions, highlight or glow for another topic)",
          "const popupLive = () => popup.open && popup.at >= requestAt - 500;" in disp and "if (popupLive()) J.sendTo('popup', { t: 'spot'" in disp
          and "const now = popupLive() && J.isSpeaking();" in disp and "m.t === 'vlevel' && cur.open && $('shell').classList.contains('talking')" in pop)
