// Depth for the kit's charts, for a page on the stage (body.k-stage) that asks for it with data-3d anywhere in it; flat otherwise. kit.js keeps doing the figures, axes, legends and
// tooltips as upright SVG; this draws the bodies (columns, curtains, rings of light) on a canvas behind them.
//
// The camera is a window, not a tilted picture: the front plane (z = 0) IS the screen, so everything on it stays exactly
// where the kit's own scale put it, wherever the eye is. Only what lies behind recedes toward the eye. So a front face
// twice as high is twice as high, the axis and the figures never move, and the pointer moves the eye (one for all).
// Nothing runs at rest: frames are asked for only while something rises or the eye is on its way.
(() => {
  const scenes = new Set(), cam = { x: 0, y: 0, tx: 0, ty: 0 }, FAR = 1400;
  let asked = 0, last = 0;
  // k-still: a page painted anew has no entrance. The look follows the pointer all the same, and Windows' switch for its
  // own animations does not end it either: the brain these pages stand beside moves with it off as well.
  const still = () => document.body.classList.contains('k-still');
  const on = () => !!document.body && document.body.classList.contains('k-stage') && !!document.querySelector('[data-3d]');
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = (k) => 1 - Math.pow(1 - clamp(k, 0, 1), 3);
  // a colour as numbers (the browser reads any way of writing it), lighter (m > 0) or darker (m < 0), at an opacity
  const seen = {}, pen = document.createElement('canvas').getContext('2d');
  const rgb = (c) => seen[c] || (seen[c] = (() => { pen.fillStyle = '#7aa7ff'; pen.fillStyle = c; const s = pen.fillStyle; return s[0] === '#' ? [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16)) : s.match(/[\d.]+/g).slice(0, 3).map(Number); })());
  const ink = (c, a, m = 0) => `rgba(${rgb(c).map((v) => Math.round(m > 0 ? v + (255 - v) * m : v * (1 + m))).join()},${clamp(a, 0, 1).toFixed(3)})`;
  const dice = (s) => () => { s = (s * 16807) % 2147483647; return s / 2147483647; };      // the same scatter every time it is drawn

  function scene(holder, W, H, o = {}) {
    const M = o.margin ?? 20, cv = document.createElement('canvas'), g = cv.getContext('2d'), items = [];
    cv.className = 'k-space'; cv.style.cssText = `left:${-M}px;top:${-M}px;width:calc(100% + ${2 * M}px);height:${H + 2 * M}px`; holder.append(cv);
    if (holder.kBorn == null) holder.kBorn = performance.now();                               // a redraw goes on where the entrance was
    const eye = { x: 0, y: 0 };
    const P = (x, y, z) => { const s = FAR / (FAR + z); return [eye.x + (x - eye.x) * s, eye.y + (y - eye.y) * s]; };
    const poly = (pts, fill) => { g.beginPath(); pts.forEach((p, i) => (i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]))); g.closePath(); g.fillStyle = fill; g.fill(); };
    const path = (pts, color, w) => { g.beginPath(); pts.forEach((p, i) => (i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]))); g.strokeStyle = color; g.lineWidth = w; g.stroke(); };
    const fade = (a, b, ...stops) => { const f = g.createLinearGradient(a[0], a[1], b[0], b[1]); stops.forEach((c, i) => f.addColorStop(i / (stops.length - 1), c)); return f; };
    const pool = (p, rx, ry, color, a) => { g.save(); g.globalCompositeOperation = 'lighter'; g.translate(p[0], p[1]); g.scale(1, ry / rx); const f = g.createRadialGradient(0, 0, 0, 0, 0, rx); f.addColorStop(0, ink(color, a)); f.addColorStop(.45, ink(color, a * .35)); f.addColorStop(1, ink(color, 0)); g.fillStyle = f; g.fillRect(-rx, -rx, 2 * rx, 2 * rx); g.restore(); };
    const grown = (it, t) => (still() ? 1 : ease((t - (it.delay || 0)) / 720));

    // ---- the floor the chart stands on, and the value lines on the front plane
    function floor({ y, x0, x1, step }) {
      const D = o.deep || 240, cols = Math.max(4, Math.round((x1 - x0) / step)), dx = (x1 - x0) / cols, dz = D / 6;
      for (let i = 0; i <= cols; i++) { const x = x0 + i * dx, a = P(x, y, 0), b = P(x, y, D); path([a, b], fade(a, b, 'rgba(150,185,255,.13)', 'rgba(150,185,255,0)'), 1); }
      for (let j = 0; j < 6; j++) { const a = P(x0, y, j * dz), b = P(x1, y, j * dz), k = 1 - j / 6; path([a, b], fade(a, b, 'rgba(150,185,255,0)', `rgba(150,185,255,${j ? .15 * k : .24})`, `rgba(150,185,255,${j ? .15 * k : .24})`, 'rgba(150,185,255,0)'), 1);
        for (let i = 1; i < cols; i++) { const p = P(x0 + i * dx, y, j * dz); g.fillStyle = `rgba(190,212,255,${(.32 * k * k).toFixed(3)})`; g.fillRect(p[0] - .7, p[1] - .7, 1.4, 1.4); } }
    }
    // ---- a goal: a thin sheet of light at its height, going back from the dashed line
    function sheet({ y, x0, x1, color }) { const a = P(x0, y, 0), b = P(x0, y, 60); poly([a, P(x1, y, 0), P(x1, y, 60), [Math.max(b[0], x0), b[1]]], fade(a, [a[0], b[1]], ink(color, .13), ink(color, 0))); }

    // ---- a column (or a rod) of glass with its light at the end that carries the value
    function box(it, t) {
      const k = grown(it, t), hot = it === self.hot ? 1.35 : 1, c = it.color, D = it.deep, r = dice(it.seed);
      let { x0, x1, y0, y1 } = it;                                                            // y0, x0: where it starts; y1, x1: where the value is
      if (it.lying) x1 = x0 + (x1 - x0) * k; else { y0 = it.from + (y0 - it.from) * k; y1 = it.from + (y1 - it.from) * k; }
      const T = Math.min(y0, y1), B = Math.max(y0, y1), w = x1 - x0; if (B - T < .3 || w < .3) return;
      const a = it.lying ? [x0, 0] : [0, y0], b = it.lying ? [x1, 0] : [0, y1], along = (lo, hi, m) => fade(a, b, ink(c, lo * hot, m), ink(c, hi * hot, m));
      if (it.foot) { pool(P((x0 + x1) / 2, it.from, D * .5), w * 1.25 + 16, 13 + w * .12, c, .4 * k * clamp(w / 26, .1, 1)); }
      poly([P(x0, T, D), P(x1, T, D), P(x1, B, D), P(x0, B, D)], along(.05, .16));
      const sx = eye.x < x0 ? x0 : eye.x > x1 ? x1 : null;                                    // the side the eye can see
      if (sx != null) poly([[sx, T], P(sx, T, D), P(sx, B, D), [sx, B]], it.lying && sx === x1 ? ink(c, .95 * hot, .35) : along(.1, .5, -.3));
      if (eye.y < T) poly([[x0, T], [x1, T], P(x1, T, D), P(x0, T, D)], it.lying ? along(.18, .8, .22) : y1 < y0 ? fade([0, T], P(x0, T, D), ink(c, .95 * hot, .5), ink(c, .6 * hot, .12)) : ink(c, .16, .1));
      poly([[x0, T], [x1, T], [x1, B], [x0, B]], along(.16, .7));
      if (!it.lying && w > 5) { poly([[x0, T], [x1, T], [x1, B], [x0, B]], fade([x0, 0], [x1, 0], 'rgba(255,255,255,.13)', 'rgba(255,255,255,0)', 'rgba(255,255,255,0)', 'rgba(0,0,0,.10)')); }
      g.save(); g.globalCompositeOperation = 'lighter';                                       // the light inside: a core, and fine points denser toward the value
      if (!it.lying && w > 9) { g.save(); g.beginPath(); g.rect(x0, T, w, B - T); g.clip(); pool([(x0 + x1) / 2, y1], w * .62, Math.max(14, (B - T) * .85), c, .5); g.restore(); }
      for (let i = 0, n = clamp(w * (B - T) / 80, 2, 110); i < n; i++) {
        const u = Math.sqrt(r()), v = r(), z = r() * D, s = .45 + r() * .55;
        const p = it.lying ? P(x0 + u * w, T + 1 + v * (B - T - 2), z) : P(x0 + 1.5 + v * (w - 3), y0 + (y1 - y0) * u, z);
        g.fillStyle = ink(c, (.08 + .42 * r() * u), .5); g.fillRect(p[0] - s / 2, p[1] - s / 2, s, s);
      }
      g.restore();
      const edge = it.lying ? [[x1, T], [x1, B]] : [[x0, y1], [x1, y1]]; path(edge, ink(c, .95, .65), 1.2);
      if (w > 7 && !it.lying) path([[x0 + .5, y0], [x0 + .5, y1]], fade(a, b, ink(c, .1, .4), ink(c, .7, .5)), 1);
      if (it.lying) path([[x0, T], [x1, T]], fade(a, b, ink(c, .15, .4), ink(c, .8, .5)), 1);
    }

    // ---- a curtain of light hanging from a ribbon; the ribbon's front edge is the line itself
    function curtain(it, t) {
      const k = grown(it, t), { z, color: c, base, full } = it, D = it.deep, r = dice(it.seed);
      const pts = it.pts.map(([x, y]) => [x, base + (y - base) * k]), F = pts.map((p) => P(p[0], p[1], z)), n = pts.length, top = Math.min(...F.map((p) => p[1])), foot = P(0, base, z)[1];
      if (n < 2) { const p = F[0], f = P(pts[0][0], base, z); path([p, f], fade(p, f, ink(c, .5), ink(c, 0)), 1.5); pool(p, 12, 12, c, .7); g.fillStyle = ink(c, 1, .5); g.beginPath(); g.arc(p[0], p[1], 3.2, 0, 7); g.fill(); return; }
      const a = P(pts[0][0], base, z), b = P(pts[n - 1][0], base, z);
      g.save(); g.globalCompositeOperation = 'lighter';                                       // where it touches the floor
      for (const [w, al] of [[16, .035], [7, .06], [1.2, .3]]) path([a, b], fade(a, b, ink(c, 0), ink(c, al * k), ink(c, al * k), ink(c, 0)), w);
      g.restore();
      poly([...F, b, a], fade([0, top], [0, foot], ink(c, full ? .3 : .17), ink(c, full ? .07 : .03), ink(c, 0)));
      g.save(); g.globalCompositeOperation = 'lighter';                                       // the fabric: fine points falling from the line
      const X0 = pts[0][0], span = pts[n - 1][0] - X0, N = clamp(span * (full ? 2.1 : 1.1), 60, 2000);
      for (let i = 0, j = 0; i < N; i++) {
        const x = X0 + (i + r()) / N * span; while (j < n - 2 && pts[j + 1][0] < x) j++;
        const f = (x - pts[j][0]) / (pts[j + 1][0] - pts[j][0] || 1), y = pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f, u = Math.pow(r(), 1.7), s = .6 + r() * .7;
        const p = P(x, y + (base - y) * u, z + r() * D); g.fillStyle = ink(c, (1 - u) * (1 - u) * (.2 + .55 * r()), .35); g.fillRect(p[0], p[1], s, s);
      }
      g.restore();
      for (let i = 1; i < n; i++) {                                                           // the ribbon, each stretch lit by how it lies
        const A = F[i - 1], B = F[i], C = P(pts[i][0], pts[i][1], z + D), E = P(pts[i - 1][0], pts[i - 1][1], z + D), lean = (B[1] - A[1]) / Math.hypot(B[0] - A[0], B[1] - A[1] || .01);
        poly([A, [B[0] + .4, B[1]], [C[0] + .4, C[1]], E], ink(c, .5 - lean * .25, .12 - lean * .2));
      }
      path(pts.map((p) => P(p[0], p[1], z + D)), ink(c, .35, .2), .8);
      g.lineJoin = g.lineCap = 'round'; path(F, ink(c, .16), 7); path(F, ink(c, 1, .34), 1.9);
      const e = F[n - 1]; pool(e, 15, 15, c, .75 * k); g.fillStyle = ink(c, 1, .7); g.beginPath(); g.arc(e[0], e[1], 2.8, 0, 7); g.fill();
    }

    // ---- thick rings lying in space. Every arc of one chart lies in one plane, so the walls go first and the lit faces last
    function rings(list, t) {
      const c = W / 2, kk = still() ? 1 : ease(t / 1000), big = W >= 120, lie = clamp((big ? .66 : .5) - cam.y * .2 + (1 - kk) * .55, .1, 1.3), yaw = .12 + cam.x * .34, roll = -.1;
      const Q = (a, r, h) => { let x = Math.cos(a) * r, y = Math.sin(a) * r, z; [y, z] = [y * Math.cos(lie) - h * Math.sin(lie), y * Math.sin(lie) + h * Math.cos(lie)]; x = x * Math.cos(yaw) - z * Math.sin(yaw); return [c + x * Math.cos(roll) - y * Math.sin(roll), c - (big ? 5 : 1) + x * Math.sin(roll) + y * Math.cos(roll)]; };
      const arc = (a0, a1, r, h) => { const n = Math.max(2, Math.ceil((a1 - a0) / .05)); return Array.from({ length: n + 1 }, (_, i) => Q(a0 + (a1 - a0) * i / n, r, h)); };
      const O = Q(0, 0, 0), U = Q(0, 0, -1), dn = [U[0] - O[0], U[1] - O[1]];                    // which way the thickness goes on the screen
      const wall = (a0, a1, r, h, out, color, al) => {                                        // only the stretches of it that face us
        const n = Math.max(2, Math.ceil((a1 - a0) / .05)); let run = null;
        const flush = () => { if (run) poly([...arc(run[0], run[1], r, 0), ...arc(run[0], run[1], r, -h).reverse()], fade(Q(run[0], r, 0), Q(run[1], r, 0), ink(color, al, -.45), ink(color, al * 1.25, -.2), ink(color, al, -.45))); run = null; };
        for (let i = 0; i < n; i++) { const p = a0 + (a1 - a0) * i / n, q = a0 + (a1 - a0) * (i + 1) / n, A = Q(p, r, 0), B = Q(q, r, 0), face = (B[0] - A[0]) * dn[1] - (B[1] - A[1]) * dn[0]; if ((out ? -face : face) > 0) { if (run) run[1] = q; else run = [p, q]; } else flush(); }
        flush();
      };
      const thick = big ? 20 : 6, R = Math.max(...list.map((l) => l.r1));
      if (big) { pool([c + 4, c + R * .5], R * 1.15, R * .62, list[0].color, .16 * kk);
        for (let i = 0; i < 90; i++) { const p = Q(i / 90 * 6.2832, R + 13, -thick), m = i % 15 === 0; g.fillStyle = `rgba(190,212,255,${m ? .6 : .22})`; const s = m ? 1.8 : 1.1; g.fillRect(p[0] - s / 2, p[1] - s / 2, s, s); } }
      const go = list.map((l) => ({ ...l, a1: l.a0 + (l.a1 - l.a0) * (still() ? 1 : ease((t - l.delay) / 820)), src: l }));
      for (const l of go) if (l.track) { poly([...arc(0, 6.2832, l.r1, 0), ...arc(0, 6.2832, l.r0, 0).reverse()], 'rgba(170,195,255,.075)'); path(arc(0, 6.2832, l.r1, -thick * .5), 'rgba(170,195,255,.10)', .8); path(arc(0, 6.2832, l.r1, 0), 'rgba(190,212,255,.16)', .8); }
      const lit = go.filter((l) => l.a1 - l.a0 > .004);
      for (const l of lit) { const al = l.src === self.hot ? .95 : .72; poly([...arc(l.a0, l.a1, l.r1, -thick), ...arc(l.a0, l.a1, l.r0, -thick).reverse()], ink(l.color, .14)); wall(l.a0, l.a1, l.r0, thick, false, l.color, al * .8); wall(l.a0, l.a1, l.r1, thick, true, l.color, al);
        for (const a of [l.a0, l.a1]) poly([Q(a, l.r0, 0), Q(a, l.r1, 0), Q(a, l.r1, -thick), Q(a, l.r0, -thick)], ink(l.color, .5, -.25)); }
      for (const l of lit) {
        const face = [...arc(l.a0, l.a1, l.r1, 0), ...arc(l.a0, l.a1, l.r0, 0).reverse()], r = dice(l.seed), hot = l.src === self.hot;
        g.save(); g.globalCompositeOperation = 'destination-out'; poly(face, '#000'); g.restore();     // no neighbour's wall showing through
        poly(face, fade([c - R, c - R], [c + R, c + R], ink(l.color, .86, hot ? .45 : .22), ink(l.color, .62, hot ? .2 : -.05)));
        path(arc(l.a0, l.a1, l.r1 - .4, 0), ink(l.color, .85, .6), .9); path(arc(l.a0, l.a1, l.r0 + .3, 0), ink(l.color, .5, .5), .7);
        g.save(); g.globalCompositeOperation = 'lighter';
        for (let i = 0, n = big ? (l.a1 - l.a0) * (l.r1 - l.r0) * 2.2 : 0; i < n; i++) { const p = Q(l.a0 + r() * (l.a1 - l.a0), l.r0 + r() * (l.r1 - l.r0), 0); g.fillStyle = ink(l.color, .34 * r(), .6); g.fillRect(p[0], p[1], .8, .8); }
        g.restore();
        if (l.src.hit) l.src.hit.setAttribute('d', 'M' + face.map((p) => p.map((v) => v.toFixed(1)).join(' ')).join('L') + 'Z');   // hover follows what is seen
      }
    }

    let need = true;
    const self = {
      hot: null, connected: () => cv.isConnected,
      add(kind, it) { const e = { kind, seed: items.length * 7919 + 17, delay: 0, ...it }; items.push(e); return e; },
      at: (x, y, z) => P(x, y, z),
      // lights up while the pointer is on its (invisible, upright) shape
      touch(node, it) { node.addEventListener('mouseenter', () => { self.hot = it; self.paint(); }); node.addEventListener('mouseleave', () => { self.hot = null; self.paint(); }); },
      busy: (now) => need || (!still() && now - holder.kBorn < 1500),
      paint(now = performance.now()) {
        need = false;
        const q = Math.min(4, (devicePixelRatio || 1) * (parseFloat(document.body.style.zoom) || 1)), w = Math.round((W + 2 * M) * q), hh = Math.round((H + 2 * M) * q), t = now - holder.kBorn;
        if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
        g.setTransform(q, 0, 0, q, M * q, M * q); g.clearRect(-M, -M, W + 2 * M, H + 2 * M);
        const e = o.eye || { x: -520, y: -420 }; eye.x = e.x + cam.x * (e.sx || 640); eye.y = e.y + cam.y * (e.sy || 240);
        const of = (kind) => items.filter((i) => i.kind === kind);
        of('floor').forEach(floor);
        for (const l of of('level')) path([[l.x0, l.y], [l.x1, l.y]], 'rgba(255,255,255,.065)', 1);
        of('sheet').forEach(sheet);
        const far = (b) => Math.abs((b.x0 + b.x1) / 2 - eye.x); of('box').sort((a, b) => (a.lying ? 0 : far(b) - far(a))).forEach((b) => box(b, t));
        of('curtain').sort((a, b) => b.z - a.z).forEach((c) => curtain(c, t));
        const rs = of('ring'); if (rs.length) rings(rs, t);
      },
    };
    scenes.add(self); queueMicrotask(() => { self.paint(); wake(); });                          // drawn once the kit has said what is in it
    return self;
  }

  // ---------- one eye for the page, and the only animation frame there is ----------
  function wake() { if (!asked) { last = performance.now(); asked = requestAnimationFrame(frame); } }
  function lean() { const s = document.body.style; s.setProperty('--k-ey', cam.x.toFixed(3)); s.setProperty('--k-ex', cam.y.toFixed(3)); }
  function frame() {
    asked = 0; const now = performance.now(), f = 1 - Math.exp(-(now - last) / 170); last = now;
    let moved = false;
    if (cam.x !== cam.tx || cam.y !== cam.ty) { moved = true; for (const [a, b] of [['x', 'tx'], ['y', 'ty']]) { cam[a] += (cam[b] - cam[a]) * f; if (Math.abs(cam[b] - cam[a]) < .004) cam[a] = cam[b]; } lean(); }
    let more = cam.x !== cam.tx || cam.y !== cam.ty;
    for (const s of scenes) { if (!s.connected()) { scenes.delete(s); continue; } if (s.busy(now)) { more = true; s.paint(now); } else if (moved) s.paint(now); }
    if (more) asked = requestAnimationFrame(frame);
  }
  const look = (x, y) => { if (!on()) return; cam.tx = x; cam.ty = y; wake(); };
  addEventListener('mousemove', (e) => look(clamp(e.clientX / innerWidth * 2 - 1, -1, 1), clamp(e.clientY / innerHeight * 2 - 1, -1, 1)), { passive: true });
  document.addEventListener('mouseleave', () => look(0, 0));
  const refresh = () => { for (const s of scenes) if (s.connected()) s.paint(); };              // the page was scaled: the same picture, sharp again
  addEventListener('resize', refresh);
  window.kSpace = { on, scene, refresh };
})();
