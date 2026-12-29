// The wind. All of this screen is made of grains of light, and they are his: what appears is blown out of the brain and settles into
// its own shape, letter by letter; what moves is carried there; what goes comes apart and is drawn back into the brain (28 Dec 2026).
// A shape is read once, from the words and pictures themselves; after that the graphics card moves the grains alone, tens of thousands
// at a time. Between two gusts there is no picture kept and nothing drawn.
const FIELDS = 10, clouds = [], pad = document.createElement('canvas');
let cv = null, gl = null, at = {}, running = false, pen = null, most = 60000, homeNow = () => ({ x: innerWidth / 2, y: innerHeight / 2, r: 60, ink: [200, 215, 255] });

function ready() {
  gl = cv.getContext('webgl', { antialias: false, depth: false, premultipliedAlpha: true }); if (!gl) return;
  const p = gl.createProgram(), part = (kind, text) => { const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s); gl.attachShader(p, s); };
  // way: 0 comes out of the brain, 1 goes back into it, 2 from one place to another. When: how late it sets off; own: a number of its own
  part(gl.VERTEX_SHADER, `attribute vec4 path; attribute vec4 ink; attribute vec2 own; uniform vec2 size, home; uniform vec3 heart; uniform float t, dur, now, way, k, lag, life, each; varying vec4 v;
    void main() {
      vec2 a = path.xy, b = path.zw; if (way < .5) a += home; else if (way < 1.5) b += home;
      float u = clamp((t - own.x * dur * lag) / (dur * life), 0., 1.), all = t / dur, s = own.y, s2 = fract(s * 57.31), s3 = fract(s * 911.7);
      float e = way < .5 ? 1. - pow(1. - u, 3.2) : way < 1.5 ? pow(u, 2.6) : u * u * u * (u * (u * 6. - 15.) + 10.);
      float air = way < .5 ? sin(3.14159 * pow(u, .62)) : way < 1.5 ? sin(3.14159 * pow(u, .85)) : sin(3.14159 * u);
      vec2 d = b - a; float far = length(d); vec2 side = vec2(-d.y, d.x) / max(far, 1.), p = mix(a, b, e);
      p += side * air * ((s - .5) * min(far * .42, 340. * k) + sin(now * .9 + s2 * 6.3) * 14. * k);
      p += air * k * 46. * vec2(sin(p.y / k * .0072 + now * 1.3 + s3 * 2.4), cos(p.x / k * .0061 - now * 1.1 + s2 * 2.4) - .5);
      p += air * k * 15. * vec2(sin(p.y / k * .031 - now * 2.1 + s * 6.3), cos(p.x / k * .027 + now * 1.7 + s3 * 6.3));
      // it melts into the real thing as it lands, each by itself and drifting still: a shape of grains that lies there, whole and still, and is then exchanged for the words is seen as a jump (28 Dec 2026)
      float melts = smoothstep(.7, 1., u) * max(each, smoothstep(.42, .72, all)), seen = way < .5 ? smoothstep(0., .1, u) * (1. - melts) : way < 1.5 ? 1. - smoothstep(.72, 1., u) : 1. - melts;
      if (way < .5 || way > 1.5) p += melts * k * 5. * vec2(sin(s * 6.3 + now), cos(s2 * 6.3 + now) - .4);
      float lit = way < .5 ? e : way < 1.5 ? 1. - e : 1.;
      v = vec4(mix(heart, ink.rgb, lit), ink.a * seen * (.62 + .38 * s2) * (1. - air * .25));
      gl_Position = vec4(p / size * vec2(2, -2) + vec2(-1, 1), 0, 1); gl_PointSize = k * (1.7 + s3 * .7 + air * (.5 + 9. * pow(s2, 26.)));
    }`);
  part(gl.FRAGMENT_SHADER, `precision mediump float; varying vec4 v;
    void main() { float d = min(1., length(gl_PointCoord - .5) * 2.), f = (1. - d * d) * v.a; gl_FragColor = vec4(v.rgb * f, f * .35); }`);
  gl.linkProgram(p); gl.useProgram(p); at = Object.fromEntries(['size', 'home', 'heart', 't', 'dur', 'now', 'way', 'k', 'lag', 'life', 'each'].map((n) => [n, gl.getUniformLocation(p, n)]));
  for (const [name, n, from] of [['path', 4, 0], ['ink', 4, 4], ['own', 2, 8]]) { const i = gl.getAttribLocation(p, name); gl.enableVertexAttribArray(i); at[name] = () => gl.vertexAttribPointer(i, n, gl.FLOAT, false, FIELDS * 4, from * 4); }
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); document.body.classList.add('wind');
}
// home: where the brain is right now, in points of the screen
export function begin(home) {
  homeNow = home; cv = document.getElementById('wind'); if (!cv?.getContext || !document.createTreeWalker || !document.body.checkVisibility) return;
  cv.addEventListener('webglcontextlost', (e) => { e.preventDefault(); gl = null; clouds.length = 0; document.body.classList.remove('wind'); }); cv.addEventListener('webglcontextrestored', ready); ready();
}
export const blows = () => !!gl && !document.hidden;
export function few(yes) { most = yes ? 14000 : 60000; }              // (the light mode: the same, of fewer)

// ---------- the shape of a thing: its letters, lights and pictures as points { n, p: x, y, r, g, b, a } ----------
export const seen = (e) => !!e?.isConnected && e.checkVisibility({ opacityProperty: true, visibilityProperty: true });
const bounds = (list) => list.reduce((b, r) => [Math.min(b[0], r.left), Math.min(b[1], r.top), Math.max(b[2], r.right), Math.max(b[3], r.bottom)], [1e9, 1e9, -1e9, -1e9]);
// where a point of a frame (0 to 1, across and down) is on the screen, as it leans: from its four corners
function leaning(n) {
  const c = [[0, 0], [1, 0], [1, 1], [0, 1]].map(([x, y]) => { const e = document.createElement('b'); e.style.cssText = `position:absolute;width:0;height:0;left:${x * 100}%;top:${y * 100}%`; n.parentElement.append(e); return e; });
  const [[ax, ay], [bx, by], [cx, cy], [dx, dy]] = c.map((e) => { const o = e.getBoundingClientRect(); return [o.left, o.top]; }); c.forEach((e) => e.remove());
  const ux = bx - cx, uy = by - cy, vx = dx - cx, vy = dy - cy, sx = ax - bx + cx - dx, sy = ay - by + cy - dy, z = ux * vy - uy * vx || 1, g = (sx * vy - sy * vx) / z, h = (ux * sy - uy * sx) / z;
  return (x, y) => { const w = g * x + h * y + 1; return [((bx - ax + g * bx) * x + (dx - ax + h * dx) * y + ax) / w, ((by - ay + g * by) * x + (dy - ay + h * dy) * y + ay) / w]; };
}
export function shape(...list) {
  if (!blows()) return null; list = list.filter(seen); if (!list.length) return null;
  const [l, t, r, b] = bounds(list.map((e) => e.getBoundingClientRect())), x0 = Math.max(0, Math.floor(l) - 12), y0 = Math.max(0, Math.floor(t) - 6), w = Math.ceil(Math.min(innerWidth, r + 12)) - x0, h = Math.ceil(Math.min(innerHeight, b + 6)) - y0; if (w < 2 || h < 2) return null;
  pen ||= pad.getContext('2d', { willReadFrequently: true }); if (pad.width < w || pad.height < h) { pad.width = Math.max(pad.width, w); pad.height = Math.max(pad.height, h); }
  pen.setTransform(1, 0, 0, 1, 0, 0); pen.clearRect(0, 0, w, h); let left = 1600; const range = document.createRange(), kinds = new Map();
  for (const e of list) {
    const walk = document.createTreeWalker(e, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT); let clip = e.closest('.in')?.getBoundingClientRect();
    for (let n = walk.currentNode; n && left > 0; n = walk.nextNode()) {
      if (n.nodeType === 1) {
        if (n.classList.contains('in')) clip = n.getBoundingClientRect();
        if (n.lines && seen(n)) {          // a page in a frame of its own: it has told where its lines and pictures are
          const on = leaning(n), wide = n.wide || n.clientWidth || 1, high = n.clientHeight || 1;          // (made wider or narrower since: until it tells again, its lines are as much closer)
          for (const [x, y, w, h, ink, word, font] of n.lines) {
            const p = on(x / wide, y / high), q = on((x + w) / wide, y / high), d = on(x / wide, (y + h) / high); pen.fillStyle = ink; pen.setTransform((q[0] - p[0]) / w, (q[1] - p[1]) / w, (d[0] - p[0]) / h, (d[1] - p[1]) / h, p[0] - x0, p[1] - y0);
            if (!word) { pen.globalAlpha = .5; pen.fillRect(0, 0, w, h); pen.globalAlpha = 1; continue; }
            pen.font = font; pen.letterSpacing = '0px'; const m = pen.measureText(word); pen.scale(w / (m.width || w), 1); pen.fillText(word, 0, h / 2 + (m.fontBoundingBoxAscent - m.fontBoundingBoxDescent) / 2);
          } pen.setTransform(1, 0, 0, 1, 0, 0); continue;
        }
        const pic = n.tagName === 'IMG' || n.tagName === 'CANVAS', light = n.tagName === 'I'; if (!pic && !light || !seen(n)) continue; const o = n.getBoundingClientRect(); if (!o.width || clip && (o.bottom < clip.top || o.top > clip.bottom)) continue;
        if (pic) { try { pen.drawImage(n, o.left - x0, o.top - y0, o.width, o.height); } catch { /* not there yet */ } } else { pen.fillStyle = getComputedStyle(n).getPropertyValue('--k') || '#fff'; pen.beginPath(); pen.arc(o.left + o.width / 2 - x0, o.top + o.height / 2 - y0, 3.5, 0, 7); pen.fill(); }
        continue;
      }
      const text = n.data, own = n.parentElement; if (!text.trim() || !own) continue;
      let k = kinds.get(own); if (!k) { const s = getComputedStyle(own); kinds.set(own, k = seen(own) && { font: `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`, ink: s.color, gap: s.letterSpacing }); if (k) { pen.font = k.font; const m = pen.measureText('x'); k.up = m.fontBoundingBoxAscent; k.high = m.fontBoundingBoxAscent + m.fontBoundingBoxDescent; } } if (!k) continue;
      pen.font = k.font; pen.fillStyle = k.ink; pen.letterSpacing = k.gap === 'normal' ? '0px' : k.gap;
      for (const m of text.matchAll(/[^\s-]+-?|-/g)) {
        range.setStart(n, m.index); range.setEnd(n, m.index + m[0].length); const o = range.getBoundingClientRect(); if (!o.width || o.right < x0 || o.top > y0 + h || o.bottom < y0) continue; if (clip && (o.bottom < clip.top + 4 || o.top > clip.bottom - 4)) continue;
        const s = o.height / k.high; pen.setTransform(o.width / (pen.measureText(m[0]).width || o.width), 0, 0, s, o.left - x0, o.top - y0); pen.fillText(m[0], 0, k.up); if (!--left) break;
      }
      pen.setTransform(1, 0, 0, 1, 0, 0);
    }
  }
  let data; try { ({ data } = pen.getImageData(0, 0, w, h)); } catch { pad.width = pad.width; return null; }
  const lit = new Uint32Array(w * h); let count = 0; for (let q = 0, i = 3; i < data.length; q++, i += 4) if (data[i] > 70) lit[count++] = q; if (!count) return null;
  const k = Math.min(most, count * 2), p = new Float32Array(k * 6);
  for (let i = 0, o = 0; i < k; i++) { const q = lit[Math.floor(i * count / k)], c = q * 4; p[o++] = x0 + q % w + Math.random(); p[o++] = y0 + Math.floor(q / w) + Math.random(); p[o++] = data[c] / 255; p[o++] = data[c + 1] / 255; p[o++] = data[c + 2] / 255; p[o++] = data[c + 3] / 255; }
  return { n: k, p, box: [x0, y0, w, h] };
}
// what cannot be read (an app of theirs, a page in a frame of its own): its lines and pictures as [x, y, width, height, how dense, in which colour]
export function plain(rects, ink = [215, 226, 250]) {
  rects = rects.filter(([, , w, h]) => w > 1 && h > 1); if (!blows() || !rects.length) return null;
  const area = rects.map(([, , w, h, d = 1]) => w * h * d), sum = area.reduce((a, b) => a + b, 0), n = Math.min(most, Math.round(sum * .5)), p = new Float32Array(n * 6); let k = 0;
  rects.forEach(([x, y, w, h, , own = ink], i) => { for (let m = Math.round(area[i] / sum * n); m > 0 && k < n; m--) p.set([x + Math.random() * w, y + Math.random() * h, ...own.map((c) => c / 255), .5], k++ * 6); });
  const b = bounds(rects.map(([x, y, w, h]) => ({ left: x, top: y, right: x + w, bottom: y + h }))); return { n: k, p, box: [b[0], b[1], b[2] - b[0], b[3] - b[1]] };
}

// ---------- a gust ----------
// from a shape to a shape; without the one it comes out of the brain, without the other it goes back there. read: in the order one reads
function gust(a, b, { ms = 1500, home = homeNow, read, of } = {}) {
  if (!blows() || !a && !b) return; if (of) { const i = clouds.findIndex((c) => c.of === of); if (i >= 0) gl.deleteBuffer(clouds.splice(i, 1)[0].buf);
    if (b) for (let j = clouds.length; j--;) if (!clouds[j].way && clouds[j].n > 3000 && clouds[j].of !== of && clouds[j].of?.contains?.(of)) gl.deleteBuffer(clouds.splice(j, 1)[0].buf); }          // (it is on its way still: that way is over)
  const n = Math.max(a?.n || 0, b?.n || 0), all = new Float32Array(n * FIELDS), h = home(), one = b || a, [bx, by, bw, bh] = one.box, lines = Math.max(1, Math.round(bh / 40));
  const reach = Math.hypot(Math.max(Math.abs(bx - h.x), Math.abs(bx + bw - h.x)), Math.max(Math.abs(by - h.y), Math.abs(by + bh - h.y))) || 1;
  for (let i = 0; i < n; i++) {
    const f = a ? Math.floor(i * a.n / n) * 6 : 0, t = b ? Math.floor(i * b.n / n) * 6 : 0, q = one === b ? t : f, x = one.p[q], y = one.p[q + 1], own = Math.random();
    const turn = Math.random() * 6.2832, out = h.r * Math.sqrt(Math.random()), hx = Math.cos(turn) * out, hy = Math.sin(turn) * out, away = Math.min(1, Math.hypot(x - h.x, y - h.y) / reach);
    const late = read ? .88 * Math.min(1, (Math.floor((y - by) / bh * lines) + (x - bx) / bw) / lines) + .12 * own : a && b ? own * .6 : (b ? away : 1 - away) * .6 + Math.random() * .4;
    let o = i * FIELDS; all[o++] = a ? a.p[f] : hx; all[o++] = a ? a.p[f + 1] : hy; all[o++] = b ? b.p[t] : hx; all[o++] = b ? b.p[t + 1] : hy; for (let c = 2; c < 6; c++) all[o++] = one.p[q + c]; all[o++] = late; all[o] = own;
  }
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, all, gl.STATIC_DRAW);
  while (clouds.length > 11) gl.deleteBuffer(clouds.shift().buf);
  clouds.push({ of, buf, n, way: a && b ? 2 : b ? 0 : 1, each: read ? 1 : 0, at: performance.now(), ms, home, life: read ? 700 / ms : .5, lag: read ? Math.max(0, ms - 1000) / ms : .4 }); if (!running) { running = true; requestAnimationFrame(frame); }
}
function frame(now) {
  if (!gl) { running = false; return; } const k = devicePixelRatio || 1, W = Math.round(innerWidth * k), H = Math.round(innerHeight * k);
  for (let i = clouds.length; i--;) if (now - clouds[i].at > clouds[i].ms) { gl.deleteBuffer(clouds[i].buf); clouds.splice(i, 1); }
  if (!clouds.length) { running = false; cv.style.display = 'none'; cv.width = cv.height = 1; return; }
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; } cv.style.display = 'block'; gl.viewport(0, 0, W, H); gl.clear(gl.COLOR_BUFFER_BIT);
  gl.uniform2f(at.size, innerWidth, innerHeight); gl.uniform1f(at.now, now / 1000 % 600); gl.uniform1f(at.k, 1);
  for (const c of clouds) {
    const h = c.home(); gl.bindBuffer(gl.ARRAY_BUFFER, c.buf); at.path(); at.ink(); at.own(); gl.uniform2f(at.home, h.x, h.y); gl.uniform3f(at.heart, ...h.ink.map((x) => x / 255)); gl.uniform1f(at.way, c.way);
    gl.uniform1f(at.t, Math.max(0, now - c.at) / 1000); gl.uniform1f(at.dur, c.ms / 1000); gl.uniform1f(at.lag, c.lag); gl.uniform1f(at.life, c.life); gl.uniform1f(at.each, c.each); gl.drawArrays(gl.POINTS, 0, c.n);
  }
  requestAnimationFrame(frame);
}
export const gusts = () => clouds.map((c) => [['come', 'go', 'move'][c.way], c.n]);

// ---------- things of the page ----------
// what it is made of, for a window: each part by itself (faded as one, its depth would be pressed flat)
const parts = (e) => (e.classList.contains('win') ? [...[...e.children].map((x) => [x, {}]), [e, { pseudoElement: '::before' }]] : [[e, {}]]);
// it comes through while its grains land
export function settle(e, ms, from = .42) { for (const [x, o] of parts(e)) { x.blown?.cancel(); const a = x.animate([{ opacity: 0, offset: 0 }, { opacity: 0, offset: from }], { duration: ms * .86, ...o }); if (!o.pseudoElement) x.blown = Object.assign(a, { ms, from }); } }
const homeFor = (e) => e.home || e.closest('.win')?.home || homeNow;          // (a page comes out of its own cell)
export function come(e, o = {}) { if (!blows()) return false; for (const [x] of parts(e)) x.blown?.cancel(); for (let x = e.parentElement; x; x = x.parentElement) x.blown?.cancel();          // (it has a way of its own now)
  document.body.classList.add('snap'); const b = shape(e); document.body.classList.remove('snap'); if (!b) return false; const ms = o.ms || 1300; gust(o.was, b, { home: homeFor(e), of: e, ...o, ms }); settle(e, ms); return true; }
export function go(e, o = {}) { const a = o.was || shape(e); if (!a) return false; gust(a, null, { ms: 1300, home: homeFor(e), of: o.was ? null : e, ...o }); return true; }
export const move = gust;
// a window that is over: its words are grains already
export function fade(e, ms = 260) { for (const [x, o] of parts(e)) { x.blown?.cancel(); x.animate([{}, { opacity: 0 }], { duration: ms, fill: 'forwards', easing: 'ease-out', ...o }); } }
// Several things that change at once: each is looked at before and after, and what is different is what the wind does.
// (born: these were not there before)
export function stir(list, change, o = {}) {
  if (!blows()) return change(); const half = new Map();          // (still settling when it is looked at: if it stays where it is, it goes on with that)
  for (const e of list) for (const [x] of parts(e)) if (x.blown) { if (x.blown.playState === 'running') { const { ms, from, currentTime: t } = x.blown; if (!half.has(e)) half.set(e, { ms, from, t, parts: [] }); half.get(e).parts.push(x); } x.blown.cancel(); }
  const was = list.map((e) => [e, !o.born?.has(e) && seen(e) ? shape(e) : null]); document.body.classList.add('snap'); change();
  for (let [e, a] of was) {
    const b = seen(e) ? shape(e) : null, ms = o.ms || 1300, on = half.get(e); if (!a && !b) continue;
    if (a && b && Math.hypot(a.box[0] - b.box[0], a.box[1] - b.box[1]) + Math.abs(a.box[2] - b.box[2]) * .3 < 30) { if (on) for (const x of on.parts) { settle(x, on.ms, on.from); x.blown.currentTime = on.t; } continue; }
    if (on && on.t < on.ms * on.from && b) a = null;          // (nobody has seen it there)
    gust(a, b, { ...o, ms, home: e.home || homeNow, of: e }); if (b) settle(e, ms);
  }
  void document.body.offsetWidth; document.body.classList.remove('snap');
}
