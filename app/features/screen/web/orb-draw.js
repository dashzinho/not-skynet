// The Assistant orb of the old full window: a soft liquid core. It reads its state from motion,
// not only colour:
//   idle       slow breathing                         listening  rings drawn in towards it, rippling with your voice
//   thinking   thin arcs orbiting                     speaking   rims ripple with his voice; waves pulse out on syllables
//   muted      a red ring, closed and still           down       no colour, a faint flicker (voice, mic or AI down)
// Moments: fx 'wake' (a flare), 'heard' (a soft confirm ring), 'miss' (a small shake). job: a slow ring while a
// background job runs. bands: 8 frequency bands (0..1) of whoever is talking. tools: [{k, age}] small icons of the tools
// in use (web, mail, calendar, chart, cart, files, music, code, screen, agent, weather) orbit it while he works.
(function (root) {
  const COLORS = { idle: '#6fdcff', listening: '#7cf5c8', thinking: '#b9a6ff', speaking: '#ffc27a', muted: '#ff5a66', down: '#8c95a5' };
  const hexA = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${Math.max(0, Math.min(1, a)).toFixed(3)})`; };
  const ease = (x) => 1 - Math.pow(1 - Math.max(0, Math.min(1, x)), 3);
  const TAU = Math.PI * 2;
  // Tool icons as line drawings in a unit square (-1..1); screen/orb_render.py draws the same ones on the desktop
  const ICONS = {
    web: [['circle', 0, 0, 0.8], ['ellipse', 0, 0, 0.34, 0.8], ['poly', [[-0.8, 0], [0.8, 0]]], ['poly', [[-0.68, -0.42], [0.68, -0.42]]], ['poly', [[-0.68, 0.42], [0.68, 0.42]]]],
    mail: [['poly', [[-0.85, -0.55], [0.85, -0.55], [0.85, 0.55], [-0.85, 0.55]], true], ['poly', [[-0.85, -0.55], [0, 0.12], [0.85, -0.55]]]],
    calendar: [['poly', [[-0.75, -0.6], [0.75, -0.6], [0.75, 0.75], [-0.75, 0.75]], true], ['poly', [[-0.75, -0.22], [0.75, -0.22]]],
      ['poly', [[-0.38, -0.85], [-0.38, -0.45]]], ['poly', [[0.38, -0.85], [0.38, -0.45]]], ['dot', -0.3, 0.22, 0.1], ['dot', 0.1, 0.22, 0.1], ['dot', -0.3, 0.5, 0.1]],
    chart: [['poly', [[-0.85, 0.75], [0.85, 0.75]]], ['poly', [[-0.75, 0.42], [-0.3, -0.05], [0.1, 0.22], [0.75, -0.6]]], ['dot', 0.75, -0.6, 0.13]],
    cart: [['poly', [[-0.9, -0.62], [-0.62, -0.62], [-0.36, 0.32], [0.62, 0.32], [0.84, -0.32], [-0.52, -0.32]]], ['circle', -0.24, 0.64, 0.13], ['circle', 0.5, 0.64, 0.13]],
    files: [['poly', [[-0.55, -0.8], [0.22, -0.8], [0.6, -0.42], [0.6, 0.8], [-0.55, 0.8]], true], ['poly', [[0.22, -0.8], [0.22, -0.42], [0.6, -0.42]]],
      ['poly', [[-0.3, -0.05], [0.36, -0.05]]], ['poly', [[-0.3, 0.24], [0.36, 0.24]]], ['poly', [[-0.3, 0.52], [0.2, 0.52]]]],
    music: [['dot', -0.36, 0.5, 0.26], ['poly', [[-0.12, 0.5], [-0.12, -0.78], [0.55, -0.52], [0.55, -0.22], [-0.12, -0.46]]]],
    code: [['poly', [[-0.28, -0.55], [-0.8, 0], [-0.28, 0.55]]], ['poly', [[0.28, -0.55], [0.8, 0], [0.28, 0.55]]], ['poly', [[0.14, -0.7], [-0.14, 0.7]]]],
    screen: [['poly', [[-0.85, -0.62], [0.85, -0.62], [0.85, 0.36], [-0.85, 0.36]], true], ['poly', [[0, 0.36], [0, 0.66]]], ['poly', [[-0.42, 0.7], [0.42, 0.7]]]],
    agent: [['circle', 0, -0.56, 0.2], ['circle', -0.58, 0.42, 0.2], ['circle', 0.58, 0.42, 0.2], ['poly', [[-0.1, -0.38], [-0.46, 0.25]]], ['poly', [[0.1, -0.38], [0.46, 0.25]]], ['poly', [[-0.36, 0.42], [0.36, 0.42]]]],
    weather: [['circle', 0, 0, 0.34], ...Array.from({ length: 8 }, (_, i) => { const a = i / 8 * Math.PI * 2; return ['poly', [[Math.cos(a) * 0.55, Math.sin(a) * 0.55], [Math.cos(a) * 0.82, Math.sin(a) * 0.82]]]; })],
  };
  function icon(g, kind, x, y, s, col, alpha, lw) {
    const ops = ICONS[kind]; if (!ops) return;
    g.save(); g.globalAlpha *= alpha;
    // a dark glass disc with a hairline ring, the glyph inside
    g.globalCompositeOperation = 'source-over';
    g.fillStyle = 'rgba(6,12,18,0.72)'; g.beginPath(); g.arc(x, y, s * 1.55, 0, TAU); g.fill();
    g.strokeStyle = hexA(col, 0.55); g.lineWidth = lw; g.beginPath(); g.arc(x, y, s * 1.55, 0, TAU); g.stroke();
    g.strokeStyle = col; g.fillStyle = col; g.lineWidth = lw * 1.25; g.lineCap = 'round'; g.lineJoin = 'round'; g.shadowColor = col; g.shadowBlur = 6;
    for (const o of ops) {
      g.beginPath();
      if (o[0] === 'circle') { g.arc(x + o[1] * s, y + o[2] * s, o[3] * s, 0, TAU); g.stroke(); }
      else if (o[0] === 'dot') { g.arc(x + o[1] * s, y + o[2] * s, o[3] * s, 0, TAU); g.fill(); }
      else if (o[0] === 'ellipse') { g.ellipse(x + o[1] * s, y + o[2] * s, o[3] * s, o[4] * s, 0, 0, TAU); g.stroke(); }
      else { o[1].forEach((p, i) => (i ? g.lineTo(x + p[0] * s, y + p[1] * s) : g.moveTo(x + p[0] * s, y + p[1] * s))); if (o[2]) g.closePath(); g.stroke(); }
    }
    g.restore();
  }

  function create() {
    const S = { waves: [], lastAmp: 0, lastWave: 0, color: [155, 188, 255] };
    function mixColor(target) {             // glide between state colours
      const n = parseInt(target.slice(1), 16), tgt = [n >> 16, (n >> 8) & 255, n & 255];
      S.color = S.color.map((c, i) => c + (tgt[i] - c) * 0.12);
      return '#' + S.color.map((c) => Math.round(c).toString(16).padStart(2, '0')).join('');
    }
    return function draw(g, W, H, p) {
      const t = p.t, state = p.state || 'idle', amp = p.amp || 0, bands = p.bands || [];
      const size = p.size == null ? 1 : p.size;
      const col = mixColor(COLORS[state] || COLORS.idle);
      let R = Math.min(W, H) / 2 * 0.56 * size;
      let cx = W / 2, cy = H / 2;
      const lw = Math.max(1, W / 420);
      // feedback moments
      const fx = p.fx || null, age = fx ? fx.age : 99;
      if (fx && fx.kind === 'miss' && age < 0.55) cx += Math.sin(age * 42) * (1 - age / 0.55) * R * 0.09;
      let boost = fx && fx.kind === 'wake' && age < 0.8 ? (1 - age / 0.8) * 0.6 : 0;
      const flick = state === 'down' ? 0.6 + 0.4 * Math.abs(Math.sin(t * 7.3) * Math.sin(t * 2.1)) : 1;
      const dim = state === 'muted' ? 0.75 : 1;
      const A = Math.min(1, amp + boost);
      g.clearRect(0, 0, W, H);
      g.save();
      g.globalCompositeOperation = 'lighter';
      g.globalAlpha = flick * dim;
      // halo
      const halo = g.createRadialGradient(cx, cy, R * 0.15, cx, cy, R * (1.3 + A * 0.35));
      halo.addColorStop(0, hexA(col, 0.20)); halo.addColorStop(1, hexA(col, 0));
      g.fillStyle = halo; g.beginPath(); g.arc(cx, cy, R * (1.3 + A * 0.35), 0, TAU); g.fill();
      const band = (k) => bands.length ? (bands[k % bands.length] || 0) : 0;
      const rim = (rr, dir, alpha, width) => {
        g.beginPath();
        for (let i = 0; i <= 220; i++) {
          const a = i / 220 * TAU;
          let w = Math.sin(a * 3 + t * 1.1 * dir) * 0.006 + Math.sin(a * 5 - t * 1.7 * dir) * 0.004;
          for (let k = 0; k < 8; k++) w += band(k) * 0.03 * Math.sin(a * (k + 2) + t * (0.7 + k * 0.23) * dir + k);
          w += A * 0.012 * Math.sin(a * 4 - t * 3 * dir);
          const r = R * (rr + (state === 'muted' ? 0 : w));
          const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r;
          i ? g.lineTo(x, y) : g.moveTo(x, y);
        }
        g.closePath(); g.strokeStyle = hexA(col, alpha); g.lineWidth = width; g.shadowColor = col; g.shadowBlur = 8 + 14 * A; g.stroke(); g.shadowBlur = 0;
      };
      // ---- glow: a soft liquid core ----
      const still = state === 'muted';
      for (let k = 0; k < 4; k++) {
        const ang = (still ? 0 : t) * (0.22 + 0.1 * k) * (k % 2 ? -1 : 1) + k * 2.1;
        const off = R * (0.14 + 0.05 * Math.sin(t * 0.6 + k)) * (1 + A * 1.6) * (still ? 0.3 : 1);
        const x = cx + Math.cos(ang) * off, y = cy + Math.sin(ang) * off, r = R * (0.58 + k * 0.03 + A * 0.22);
        const c2 = k === 3 ? '#ffffff' : col;
        const gr = g.createRadialGradient(x, y, 0, x, y, r);
        gr.addColorStop(0, hexA(c2, k === 3 ? 0.33 : 0.69)); gr.addColorStop(0.55, hexA(c2, 0.16)); gr.addColorStop(1, hexA(c2, 0));
        g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
      }
      if (still) rim(0.92, 1, 0.55, lw * 1.4);
      else { rim(0.86, 1, 0.45 + A * 0.4, lw * 1.2); rim(0.98, -0.7, 0.25 + A * 0.3, lw); }
      // listening: rings drawn in towards the orb, stronger as you speak
      if (state === 'listening') {
        for (let i = 0; i < 3; i++) {
          const ph = (t * 0.7 + i / 3) % 1, r = R * (1.75 - 0.7 * ph);
          g.beginPath(); g.arc(cx, cy, r, 0, TAU);
          g.strokeStyle = hexA(col, Math.sin(ph * Math.PI) * (0.18 + A * 0.5)); g.lineWidth = lw * (1 + A * 1.5); g.stroke();
        }
      }
      // thinking: thin arcs orbiting
      if (state === 'thinking') {
        [[1.14, 0.9, 1.7], [1.24, 1.3, -1.15], [1.33, 0.55, 2.3]].forEach(([rr, len, sp], i) => {
          const a = t * sp + i * 2;
          g.beginPath(); g.arc(cx, cy, R * rr, a, a + len); g.strokeStyle = hexA(col, 0.75 - i * 0.15); g.lineWidth = lw * 1.6; g.lineCap = 'round'; g.stroke(); g.lineCap = 'butt';
        });
      }
      // speaking: a wave pulses out on each syllable
      const now = t;
      if (state === 'speaking' && amp > 0.22 && amp - S.lastAmp > 0.05 && now - S.lastWave > 0.16) { S.waves.push({ at: now, s: amp }); S.lastWave = now; }
      S.lastAmp = amp;
      S.waves = S.waves.filter((w) => now - w.at < 1.1);
      for (const w of S.waves) {
        const e = ease((now - w.at) / 1.1), r = R * (1.0 + 0.75 * e);
        g.beginPath(); g.arc(cx, cy, r, 0, TAU); g.strokeStyle = hexA(col, (1 - e) * 0.55 * Math.min(1, w.s * 1.5)); g.lineWidth = lw * (2.2 - e * 1.4); g.stroke();
      }
      // background job: a slow dashed ring with one bright runner
      if (p.job) {
        g.setLineDash([lw * 2, lw * 6]); g.lineWidth = lw; g.strokeStyle = hexA('#ffc27a', 0.35);
        g.beginPath(); g.arc(cx, cy, R * 1.42, t * 0.2, t * 0.2 + TAU); g.stroke(); g.setLineDash([]);
        g.lineWidth = lw * 2.4; g.lineCap = 'round'; g.strokeStyle = hexA('#ffc27a', 0.85);
        g.beginPath(); g.arc(cx, cy, R * 1.42, t * 1.4, t * 1.4 + 0.5); g.stroke(); g.lineCap = 'butt';
      }
      // moments
      if (fx && fx.kind === 'wake' && age < 0.8) {
        const e = ease(age / 0.8);
        g.beginPath(); g.arc(cx, cy, R * (0.4 + 1.3 * e), 0, TAU); g.strokeStyle = hexA('#ffffff', (1 - e) * 0.7); g.lineWidth = lw * (4 - 3 * e); g.stroke();
      }
      if (fx && fx.kind === 'heard' && age < 0.7) {
        const e = ease(age / 0.7);
        g.beginPath(); g.arc(cx, cy, R * (1.0 + 0.45 * e), 0, TAU); g.strokeStyle = hexA('#7cf5c8', (1 - e) * 0.65); g.lineWidth = lw * 2.5; g.stroke();
      }
      // tools in use: small icons orbiting, the newest brightest
      const tl = (p.tools || []).filter((x) => ICONS[x.k]);
      if (tl.length && state !== 'muted') {
        tl.forEach((x, i) => {
          const newest = i === tl.length - 1, a = t * 0.5 + i * (TAU / Math.max(3, tl.length)) - Math.PI / 2;
          const appear = ease(Math.min(1, (x.age || 0) / 0.5));
          const rr = R * (1.38 + (1 - appear) * 0.25), ic = R * 0.12;
          icon(g, x.k, cx + Math.cos(a) * rr, cy + Math.sin(a) * rr, ic, newest ? col : '#a9b7c6', (newest ? 0.95 : 0.45) * appear, lw);
        });
      }
      if (state === 'muted') {          // a small closed bar through the ring: clearly "not speaking"
        g.globalCompositeOperation = 'source-over'; g.globalAlpha = 0.7;
        g.lineWidth = lw * 2; g.lineCap = 'round'; g.strokeStyle = '#8a94a8';
        g.beginPath(); g.moveTo(cx - R * 0.42, cy + R * 0.42); g.lineTo(cx + R * 0.42, cy - R * 0.42); g.stroke(); g.lineCap = 'butt';
      }
      g.restore();
    };
  }
  root.AssistantOrb = { create, COLORS, ICONS };
})(typeof window !== 'undefined' ? window : globalThis);
