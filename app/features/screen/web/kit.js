// Assistant display kit. Runs inside each display page (sandboxed frame). Assistant writes plain HTML with data-*
// attributes; this turns them into visuals, so he never has to write chart code:
//   <div class="stat" data-label="Revenue" data-value="$115.8B" data-delta="+103%" data-note="vs last year" data-spark="1,3,2,5"
//        data-max="200" (a small ring: value out of max) data-ring="0.62" (or a ring of its own) data-focus (the card's headline)></div>
//   <div class="chart" data-type="line|area|bar|hbar|donut|ring|radial" data-title="Last 5 days" data-labels="Mon,Tue" data-values="1,2"
//        data-series='[{"name":"A","values":[1,2]}]' data-unit="$" data-target="150"></div>
//     ring:   one value out of a maximum, a glowing arc around the centre value: data-value="62" data-max="100" data-centre="used"
//     radial: one arc per category, around a total (portfolio split, time spent): data-labels="A,B,C" data-values="5,3,2"
//   <div class="progress" data-label="Budget used" data-value="620" data-max="1000" data-unit="CHF"></div>
//   <div class="match" data-home="Benfica" data-away="Porto" data-hs="2" data-as="1" data-state="live|post|pre" data-status="72'" data-league="Liga"></div>
//   <span class="countdown" data-to="2026-11-21T12:00:00"></span>  <span class="clock"></span>
//   <div class="verdict" data-answer="Hold" data-why="Earnings beat and the trend is intact." data-catch="Results on the 12th could change it."
//        data-tone="good|bad|warn" data-label="My view"></div>   the answer first, large: what he would do, why, and the catch
//   <div class="compare" data-pick="Roborock Q7">               options side by side, the pick lit, the best of each row marked
//     <div data-option="Roborock Q7" data-price="CHF 299" data-note="Best overall"></div>   (one per option, two to four)
//     <div data-row="Suction" data-best="high">4000 Pa | 5300 Pa | 2000 Pa</div>           (one per criterion: a value per option,
//   </div>                                              split by |; data-best: high, low, or the option's number 1..4; none: no mark)
//   <section data-step data-say="the sentence he says while this is shown">...</section> (several): a walkthrough, shown one
//   step at a time; the window or pop-up moves to the next step as he starts saying its sentence ({t:'step', i}).
// It also listens to the Assistant window: {t:'spot', text} highlights the part he is talking about, {t:'scroll', dir} scrolls,
// {t:'update', html} swaps in a newer version of the same page in place: changed numbers count to their new value and
// glow green or red for a moment, charts redraw without the entrance.
(() => {
  const NS = 'http://www.w3.org/2000/svg';
  // Few colours: one accent (blue) with its shades and greys for series; amber only for a warning, red for an alert,
  // green and red for a change up or down
  const PAL = ['#7aa7ff', '#a5a7b4', '#4f7fd8', '#c9d6ff', '#6b6d78', '#9bbcff', '#f5b041'];
  // Several things side by side (series, categories, slices) each get a colour of their own: shades of one blue were
  // impossible to tell apart (30 Nov 2026: "everything is blue and white, it's hard to understand"). No red or green
  // here: those mean down and up.
  const CAT = ['#7aa7ff', '#f5b041', '#4fd1c5', '#b48cff', '#ff8fab', '#a3d977', '#a5a7b4', '#e8c07a'];
  const TONE = { good: '#3ecf8e', bad: '#f16a6a', warn: '#f5b041', accent: '#7aa7ff', muted: '#8b8d98', violet: '#a5a7b4' };
  const ACC = TONE.accent;
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const num = (s) => { if (s == null) return null; const v = parseFloat(String(s).replace(/[−–]/g, '-').replace(/[^0-9.\-eE]/g, '')); return Number.isFinite(v) ? v : null; };
  const list = (s) => String(s || '').split(/\s*[,;|]\s*/).filter((x) => x !== '');
  const nums = (s) => list(s).map(num).filter((v) => v !== null);
  const svg = (tag, a = {}) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); return e; };
  const h = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const PREFIX = /^(\$|€|£|¥|CHF\s?|USD\s?|EUR\s?)$/i;
  const still = () => document.body.classList.contains('k-still');
  // on the stage the bodies of the charts are drawn with depth (space.js, loaded before this); elsewhere: null, flat as ever
  const space = (holder, W, H, o) => (window.kSpace && kSpace.on() ? kSpace.scene(holder, W, H, o) : null);
  const ghost = (sp, node, it) => { node.setAttribute('class', 'k-ghost'); sp.touch(node, it); };      // the upright shape stays, unseen, for the tooltip
  function fmt(v, unit, dec) {
    if (v == null || !Number.isFinite(v)) return '–';
    const a = Math.abs(v);
    let s;
    if (dec != null) s = v.toFixed(dec);
    else if (a >= 1e9) s = (v / 1e9).toFixed(a >= 1e10 ? 0 : 1) + 'B';
    else if (a >= 1e6) s = (v / 1e6).toFixed(a >= 1e7 ? 0 : 1) + 'M';
    else if (a >= 1e5) s = (v / 1e3).toFixed(0) + 'k';
    else if (a >= 100) s = Math.round(v).toLocaleString('en-GB');
    else if (a >= 10) s = (Math.round(v * 10) / 10).toString();
    else s = (Math.round(v * 100) / 100).toString();
    if (!unit) return s;
    return PREFIX.test(unit) ? unit.trim() + (unit.length > 1 ? ' ' : '') + s : s + (unit === '%' || unit === '°' ? unit : ' ' + unit);
  }
  function ticks(lo, hi, n = 4) {
    if (lo === hi) { lo -= 1; hi += 1; }
    const raw = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / mag;
    const step = (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * mag;
    const out = []; for (let v = Math.floor(lo / step) * step; v <= hi + step * .5; v += step) out.push(+v.toFixed(10));
    return out;
  }
  const toneOf = (el, fallback) => TONE[el.dataset.tone] || el.dataset.color || fallback;

  // ---------- numbers that count up to their value (from the old value when a live tile changes) ----------
  const NUMRX = /-?\d[\d,']*(?:\.\d+)?/;
  function countUp(el, text, fromText, ms = 900) {
    text = String(text);
    const m = NUMRX.exec(text);
    const reduce = matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!m || /\d{1,2}:\d{2}/.test(text) || reduce || (still() && fromText == null)) { el.textContent = text; return; }
    const raw = m[0], to = parseFloat(raw.replace(/[,']/g, ''));
    const fm = fromText != null ? NUMRX.exec(String(fromText)) : null;
    const from = fm ? parseFloat(fm[0].replace(/[,']/g, '')) : 0;
    if (!Number.isFinite(to) || from === to) { el.textContent = text; return; }
    const dec = (raw.split('.')[1] || '').length, sep = /[,']/.test(raw) ? (raw.includes("'") ? "'" : ',') : '';
    const pre = text.slice(0, m.index), post = text.slice(m.index + raw.length);
    const show = (v) => { let s = Math.abs(v).toFixed(dec); if (sep) { const [a, b] = s.split('.'); s = a.replace(/\B(?=(\d{3})+(?!\d))/g, sep) + (b ? '.' + b : ''); } el.textContent = pre + (v < 0 ? '-' : '') + s + post; };
    const t0 = performance.now();
    const step = (now) => { const k = Math.min(1, (now - t0) / ms), e = 1 - Math.pow(1 - k, 3); show(from + (to - from) * e); if (k < 1) requestAnimationFrame(step); else el.textContent = text; };
    show(from); requestAnimationFrame(step);
  }

  // ---------- rings: arcs around a centre (shared by ring and radial charts and stat tiles) ----------
  // arcs: [{ f: 0..1 of the full circle, color, r: radius fraction (default outer), w: stroke width }]
  function ringSvg(arcs, S, centre, sub, opts = {}) {
    const s = svg('svg', { viewBox: `0 0 ${S} ${S}`, width: S, height: S, class: 'k-ring' });
    const c = S / 2, box = h('div', 'k-ring3'), sp = space(box, S, S, { margin: S < 120 ? 8 : 20 });
    if (sp) { box.style.width = box.style.height = S + 'px'; box.append(s); }
    if (!sp && opts.ticks !== false && S >= 120) {
      for (let i = 0; i < 60; i++) {
        const a = i / 60 * Math.PI * 2 - Math.PI / 2, major = i % 5 === 0, r1 = c - 2, r0 = c - (major ? 9 : 6);
        s.append(svg('line', { x1: c + Math.cos(a) * r0, y1: c + Math.sin(a) * r0, x2: c + Math.cos(a) * r1, y2: c + Math.sin(a) * r1, class: 'k-tick', 'stroke-width': major ? 1.2 : 0.7 }));
      }
    }
    arcs.forEach((a, i) => {
      const w = a.w || Math.max(3, S * (arcs.length > 1 ? 0.045 : 0.07));
      const r = (a.r || (S >= 120 ? 0.78 : 0.86)) * (c - w / 2);
      const len = 2 * Math.PI * r;
      const f = Math.max(0, Math.min(1, a.f || 0));
      if (sp) {
        const hit = svg('path', { class: 'k-ghost' }), fat = arcs.length > 1 ? 1.15 : S < 120 ? 1.35 : 1.7, r1 = Math.min(r + w / 2, c - 2), it = sp.add('ring', { a0: -Math.PI / 2, a1: -Math.PI / 2 + f * Math.PI * 2, r1, r0: r1 - w * fat, color: a.color || ACC, delay: i * 90, track: true, hit });
        sp.touch(hit, it); if (a.tip) { hit.addEventListener('mousemove', (e) => showTip(e, a.tip)); hit.addEventListener('mouseleave', hideTip); }
        s.append(hit); return;
      }
      s.append(svg('circle', { cx: c, cy: c, r, class: 'k-track', 'stroke-width': w }));
      if (f <= 0) return;
      const arc = svg('circle', { cx: c, cy: c, r, class: 'k-arc k-sweep', stroke: a.color || ACC, 'stroke-width': w,
        'stroke-dasharray': `${(f * len).toFixed(2)} ${len.toFixed(2)}`, transform: `rotate(-90 ${c} ${c})` });
      arc.style.setProperty('--len', (f * len).toFixed(2));
      arc.style.strokeDashoffset = 0;
      arc.style.animationDelay = (i * 0.12) + 's';
      if (a.tip) { arc.addEventListener('mousemove', (e) => showTip(e, a.tip)); arc.addEventListener('mouseleave', hideTip); }
      s.append(arc);
    });
    if (centre) { const t = svg('text', { x: c, y: c + (sub ? 3 : 8), 'text-anchor': 'middle', class: 'k-centre' }); t.textContent = centre; if (S < 120) t.style.fontSize = Math.round(S * 0.24) + 'px'; s.append(t); }
    if (sub) { const t = svg('text', { x: c, y: c + 20, 'text-anchor': 'middle', class: 'k-sub' }); t.textContent = sub; s.append(t); }
    return sp ? box : s;
  }

  // ---------- sparkline (inside stats, or inline <span class="spark">) ----------
  function spark(values, color, w = 160, hgt = 34) {
    const s = svg('svg', { viewBox: `0 0 ${w} ${hgt}`, preserveAspectRatio: 'none', class: 'k-spark' });
    if (values.length < 2) return s;
    const lo = Math.min(...values), hi = Math.max(...values), r = hi - lo || 1;
    const pts = values.map((v, i) => [i / (values.length - 1) * w, hgt - 3 - (v - lo) / r * (hgt - 6)]);
    const id = 'g' + Math.random().toString(36).slice(2);
    const defs = svg('defs'); const g = svg('linearGradient', { id, x1: 0, y1: 0, x2: 0, y2: 1 });
    g.append(svg('stop', { offset: '0', 'stop-color': color, 'stop-opacity': .3 }), svg('stop', { offset: '1', 'stop-color': color, 'stop-opacity': 0 }));
    defs.append(g); s.append(defs);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('');
    s.append(svg('path', { d: d + `L${w} ${hgt}L0 ${hgt}Z`, fill: `url(#${id})`, class: 'k-fade' }));
    if (window.kSpace && kSpace.on()) {                       // a narrow ribbon behind the line
      const dx = 3.5 * w / 300, back = pts.map((p) => [p[0] - dx, p[1] - 3.5]);
      for (let i = 1; i < pts.length; i++) s.append(svg('path', { d: 'M' + [pts[i - 1], pts[i], back[i], back[i - 1]].map((p) => p.map((v) => v.toFixed(1)).join(' ')).join('L') + 'Z', fill: color, 'fill-opacity': pts[i][1] < pts[i - 1][1] ? .5 : .26, class: 'k-fade' }));
    }
    const line = svg('path', { d, class: 'k-line k-draw', stroke: color, 'stroke-width': 1.6, 'vector-effect': 'non-scaling-stroke' });
    s.append(line);
    requestAnimationFrame(() => { try { line.style.setProperty('--len', Math.ceil(line.getTotalLength() * (window.kSpace && kSpace.on() ? 3 : 1))); } catch {} });
    return s;
  }

  // ---------- stat tiles ----------
  function stat(el, fromValue) {
    const d = el.dataset;
    el.textContent = '';
    el.append(h('div', 'k-label', d.label || ''));
    const v = h('div', 'k-value', '');
    countUp(v, d.value || '–', fromValue);
    if (d.tone && TONE[d.tone]) v.style.color = TONE[d.tone];
    el.append(v);
    if (d.delta || d.note) {
      const row = h('div', 'k-row');
      if (d.delta) {
        const neg = /^\s*[-−–▼↓]/.test(d.delta), pos = /^\s*[+▲↑]/.test(d.delta);
        const goodDown = d.good === 'down';
        const chip = h('span', 'k-delta' + (pos || neg ? ((pos !== goodDown) ? ' up' : ' down') : ''), (pos ? '▲ ' : neg ? '▼ ' : '') + d.delta.replace(/^\s*[+▲↑\-−–▼↓]\s*/, ''));
        row.append(chip);
      }
      if (d.note) row.append(h('span', '', d.note));
      el.append(row);
    }
    // a small ring next to the number: data-max (value out of max) or data-ring (0..1, or a percentage)
    let rv = null;
    if (d.ring != null) { rv = num(d.ring); if (rv != null && rv > 1) rv /= 100; }
    else if (d.max != null && num(d.max)) rv = (num(d.value) || 0) / num(d.max);
    if (rv != null && Number.isFinite(rv)) { el.classList.add('k-has-ring'); el.append(ringSvg([{ f: rv, color: TONE[d.tone] || ACC }], 58, '', '', { ticks: false })); }
    if (d.spark) el.append(spark(nums(d.spark), toneOf(el, ACC)));
  }

  // ---------- charts ----------
  const tip = () => { let t = document.querySelector('.k-tip-global'); if (!t) { t = h('div', 'k-tip k-tip-global'); document.body.append(t); } return t; };
  function showTip(evt, html) { const t = tip(); t.innerHTML = html; t.style.opacity = 1; const x = evt.clientX + 14, y = evt.clientY - 10; t.style.left = Math.min(x, innerWidth - t.offsetWidth - 8) + scrollX + 'px'; t.style.top = y + scrollY - t.offsetHeight + 'px'; }
  const hideTip = () => { const t = document.querySelector('.k-tip-global'); if (t) t.style.opacity = 0; };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  // ---------- chart helpers (pure) ----------
  // stacked bars: the total of each column (what is above zero)
  const stackTotals = (series, n) => Array.from({ length: n }, (_, i) => series.reduce((a, s) => a + Math.max(0, s.values[i] || 0), 0));
  // a straight line through the points (least squares), skipping the gaps: [value at the first, value at the last]
  function trendOf(values) {
    const pts = values.map((v, i) => [i, v]).filter((p) => p[1] != null && Number.isFinite(p[1]));
    if (pts.length < 2) return null;
    const n = pts.length, sx = pts.reduce((a, p) => a + p[0], 0), sy = pts.reduce((a, p) => a + p[1], 0);
    const sxx = pts.reduce((a, p) => a + p[0] * p[0], 0), sxy = pts.reduce((a, p) => a + p[0] * p[1], 0);
    const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx || 1), icpt = (sy - slope * sx) / n;
    return { slope, at: (i) => icpt + slope * i };
  }
  // the values the scale is made of: one far bigger than the rest is shown up to the cap, with its real figure
  const capped = (values, cap) => (cap == null ? values : values.map((v) => (v == null ? v : Math.min(v, cap))));
  const average = (values) => { const v = values.filter((x) => x != null && Number.isFinite(x)); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
  // ---------- end of chart helpers ----------

  function seriesOf(el) {
    const d = el.dataset;
    let series = [];
    if (d.series) { try { series = JSON.parse(d.series); } catch { series = []; } }
    if (!series.length && d.values) series = [{ name: d.name || '', values: nums(d.values) }];
    if (!series.length && d.value != null) series = [{ name: d.name || '', values: [num(d.value)] }];
    series = series.map((s, i) => ({ name: s.name || '', values: (s.values || []).map(num), color: s.color || TONE[s.tone] || (series.length === 1 ? toneOf(el, PAL[0]) : CAT[i % CAT.length]) }));
    const n = Math.max(0, ...series.map((s) => s.values.length));
    let labels = list(d.labels);
    if (labels.length < n) labels = labels.concat(Array.from({ length: n - labels.length }, (_, i) => String(labels.length + i + 1)));
    return { series, labels: labels.slice(0, n), n };
  }

  function chart(el) {
    const d = el.dataset, type = (d.type || 'line').toLowerCase();
    const { series, labels, n } = seriesOf(el);
    el.textContent = '';
    const round = type === 'ring' || type === 'radial' || type === 'gauge';
    el.classList.toggle('k-ringwrap', round);
    if (d.title || series.some((s) => s.name)) {
      const t = h('div', 'k-title', d.title || '');
      if (series.length === 1 && n && !round && type !== 'donut' && type !== 'hbar' && d.headline !== 'off') {
        const last = series[0].values[n - 1], first = series[0].values.find((v) => v != null);
        const b = h('b', '', fmt(last, d.unit));
        t.append(b);
        // a % change only where it means something (prices, totals): not for temperatures, rates, scores or values
        // around zero (22 Nov 2026: "▼ 20%" on a temperature chart)
        const pctOk = series[0].values.every((v) => v == null || v > 0) && !/°|%|temp|rain|wind|humid|rank|score|rate/i.test(`${d.unit || ''} ${d.title || ''}`);
        if (first && pctOk && type !== 'bar') { const ch = (last - first) / Math.abs(first) * 100; const sp = h('span', ch >= 0 ? 'good' : 'bad', (ch >= 0 ? '▲ ' : '▼ ') + Math.abs(ch).toFixed(1) + '%'); sp.style.letterSpacing = '0'; sp.style.fontSize = '13px'; sp.style.fontFamily = 'var(--num)'; t.append(sp); }
      }
      el.append(t);
    }
    if (!n) { el.append(h('p', 'muted', 'No data')); return; }
    if (round) return type === 'radial' ? radial(el, series[0], labels, d) : ring(el, series[0], d);
    if (series.length > 1 || type === 'donut') {
      const lg = h('div', 'k-legend');
      const items = type === 'donut' ? labels.map((l, i) => [l, CAT[i % CAT.length]]) : series.map((s) => [s.name, s.color]);
      for (const [name, c] of items) { const it = h('span'); const sw = h('i'); sw.style.background = c; it.append(sw, document.createTextNode(name)); lg.append(it); }
      el.append(lg);
    }
    const holder = h('div'); holder.style.position = 'relative'; el.append(holder);
    const draw = () => {
      holder.textContent = '';
      const W = Math.max(240, holder.clientWidth || el.clientWidth - 28);
      if (type === 'hbar') return hbar(holder, W, series[0], labels, d);
      if (type === 'donut') return donut(holder, W, series[0], labels, d);
      return xy(holder, W, series, labels, type, d);
    };
    draw();
    let lastW = holder.clientWidth;
    new ResizeObserver(() => { if (Math.abs(holder.clientWidth - lastW) > (window.kSpace && kSpace.on() ? 1 : 30)) { lastW = holder.clientWidth; draw(); } }).observe(holder);
  }

  // one value out of a maximum, as a glowing arc around the centre value
  function ring(el, se, d) {
    const v = se.values[se.values.length - 1] || 0, max = num(d.max) || (d.unit === '%' ? 100 : Math.max(v, 1));
    const f = v / max;
    const color = TONE[d.tone] || (d.tone === undefined && d.alert != null && f >= num(d.alert) ? TONE.bad : ACC);
    const S = Math.min(+d.size || 190, 240);
    el.append(ringSvg([{ f, color, tip: `<b>${fmt(v, d.unit)}</b> <span class="muted">of ${fmt(max, d.unit)}</span>` }], S, d.centreValue || d.centervalue || fmt(v, d.unit), d.centre || d.center || (d.max ? `of ${fmt(max, d.unit)}` : '')));
  }

  // one arc per category, around the total: the biggest share is the outermost arc
  function radial(el, se, labels, d) {
    const vals = se.values.map((v) => Math.max(0, v || 0)), tot = vals.reduce((a, b) => a + b, 0) || 1;
    const order = vals.map((v, i) => i).sort((a, b) => vals[b] - vals[a]).slice(0, 6);
    const S = Math.min(+d.size || 220, 260), k = order.length;
    const arcs = order.map((i, j) => ({ f: vals[i] / tot, color: CAT[j % CAT.length], r: 0.92 - j * (0.5 / Math.max(1, k)), w: Math.max(4, S * 0.04),
      tip: `<span class="muted">${esc(labels[i])}</span><br><b>${fmt(vals[i], d.unit)}</b> · ${(vals[i] / tot * 100).toFixed(0)}%` }));
    el.append(ringSvg(arcs, S, fmt(tot, d.unit), d.centre || d.center || 'total', { ticks: false }));
    const lg = h('div', 'k-radial-legend');
    order.forEach((i, j) => { const sw = h('i'); sw.style.background = CAT[j % CAT.length]; lg.append(sw, h('span', '', labels[i]), h('b', '', d.unit === '%' ? fmt(vals[i], '%') : `${fmt(vals[i], d.unit)} · ${(vals[i] / tot * 100).toFixed(0)}%`)); });
    el.append(lg);
  }

  function xy(holder, W, series, labels, type, d) {
    const deep = !!(window.kSpace && kSpace.on()), H = +d.height || (deep ? 262 : 220), L = 46, R = deep ? 20 : 14, T = deep ? 22 : 10, B = deep ? 32 : 26;
    const yes = (x) => /^(1|true|yes|on)$/i.test(String(x || ''));
    const stack = type === 'bar' && series.length > 1 && yes(d.stack);
    const cap = num(d.cap), n0 = Math.max(0, ...series.map((s) => s.values.length));
    const totals = stack ? stackTotals(series, n0) : null;
    // (one series, or the columns of a stack: what the average, the trend and the labels are about)
    const main = stack ? totals : series.length === 1 ? series[0].values : null;
    const all = (stack ? totals : series.flatMap((s) => capped(s.values, cap))).map((v) => (cap != null && v != null ? Math.min(v, cap) : v)).filter((v) => v != null);
    let lo = Math.min(...all), hi = Math.max(...all);
    // room above the tallest bar for its figure (30 Nov 2026: the tallest bar's label was cut off at the top)
    if (type === 'bar' && hi > 0) hi *= 1.12;
    if (deep && type === 'bar' && lo < 0) lo *= 1.12;                   // and under the lowest
    const target = num(d.target);
    if (target != null) { lo = Math.min(lo, target); hi = Math.max(hi, target); }
    if (type === 'bar' || d.zero === '1' || d.zero === 'true') { lo = Math.min(0, lo); hi = Math.max(0, hi); }
    else { const pad = (hi - lo) * .12 || Math.abs(hi) * .05 || 1; lo -= pad; hi += pad; }
    if (d.min != null) lo = num(d.min); if (d.max != null) hi = num(d.max);
    const tk = ticks(lo, hi, 4); lo = Math.min(lo, tk[0]); hi = Math.max(hi, tk[tk.length - 1]);
    const n = labels.length, iw = W - L - R, ih = H - T - B;
    const X = type === 'bar' ? (i) => L + (i + .5) * iw / n : (i) => L + (n === 1 ? iw / 2 : i * iw / (n - 1));
    const Y = (v) => T + ih - (v - lo) / (hi - lo || 1) * ih;
    const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, height: H });
    const base = type === 'bar' ? Y(Math.max(0, lo)) : T + ih, sp = space(holder, W, H, { eye: type === 'bar' ? { x: -340, y: base - 640 } : { x: L + iw * .12, y: base - 430, sx: 380, sy: 160 }, deep: 230 });
    if (sp) { sp.add('floor', { y: base, x0: L - 6, x1: W - R + 6, step: 62 }); if (target != null) sp.add('sheet', { y: Y(target), x0: L, x1: W - R, color: TONE.warn }); }
    for (const v of tk) { if (v < lo || v > hi) continue; if (sp) sp.add('level', { y: Y(v), x0: L, x1: W - R }); else s.append(svg('line', { x1: L, x2: W - R, y1: Y(v), y2: Y(v), class: 'k-grid' })); const t = svg('text', { x: L - 8, y: Y(v) + 4, 'text-anchor': 'end', class: 'k-axis' }); t.textContent = fmt(v, d.unit && PREFIX.test(d.unit) ? '' : ''); s.append(t); }
    const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(iw / 70))));
    labels.forEach((lb, i) => { if (i % every && i !== n - 1) return; if (i !== n - 1 && n - 1 - i < every * .75) return; const t = svg('text', { x: X(i), y: H - 6, 'text-anchor': type === 'bar' ? 'middle' : i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle', class: 'k-axis' }); t.textContent = lb; s.append(t); });
    if (target != null) { s.append(svg('line', { x1: L, x2: W - R, y1: Y(target), y2: Y(target), stroke: TONE.warn, 'stroke-dasharray': '4 5', 'stroke-opacity': .7 })); }
    // what the dashed lines are: said under the chart, never written over the bars
    const notes = [];
    const lineLabel = (y, text, color) => notes.push([text, color]);
    // a figure on each bar only where there is room for it (narrow charts side by side crowded them into each other)
    const roomFor = (vals) => { const w = Math.max(...vals.filter((v) => v != null).map((v) => fmt(v, d.unit).length)) * 6.8 + 6; return iw / Math.max(1, n) >= w; };
    // "a month" when the labels are months, "a quarter" for quarters
    const per = /^(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)/i.test(labels[0] || '') ? 'a month' : /^q[1-4]/i.test(labels[0] || '') ? 'a quarter' : 'a step';
    const room = type === 'bar' && roomFor(stack ? totals : series.length === 1 ? series[0].values : [0]);
    // a column's body, and how much its lid rises above its front edge (the figure stands clear of it)
    const thick = (w) => Math.max(7, Math.min(28, w * .7)), lid = (w, y) => (sp ? (y - base + 740) * thick(w) / (1400 + thick(w)) : 0);
    const column = (r, x, w, y0, y1, color, i) => { const it = sp.add('box', { x0: x, x1: x + w, y0, y1, from: base, deep: thick(w) * (y1 > y0 ? .5 : 1), color, foot: y0 === base && y1 < y0, delay: i * 330 / n }); ghost(sp, r, it); };
    if (type === 'bar' && stack) {
      const bw = Math.min(46, iw / n * .62);
      for (let i = 0; i < n; i++) {
        let base0 = 0;
        const x = X(i) - bw / 2, tot = totals[i], shown = cap != null ? Math.min(tot, cap) : tot, f = tot ? shown / tot : 0;
        series.forEach((se) => {
          const v = Math.max(0, se.values[i] || 0) * f;
          if (!v) return;
          const r = svg('rect', { x: x + 1, y: Y(base0 + v), width: Math.max(2, bw - 2), height: Math.max(1, Y(base0) - Y(base0 + v)), fill: se.color, class: 'k-bar', 'fill-opacity': .88 });
          r.style.animationDelay = (i * 0.04) + 's';
          if (sp) column(r, x + 1, Math.max(2, bw - 2), Y(base0), Y(base0 + v), se.color, i);
          r.addEventListener('mousemove', (e) => showTip(e, `<span class="muted">${esc(labels[i])} · ${esc(se.name)}</span><br><b>${fmt(se.values[i], d.unit)}</b>`));
          r.addEventListener('mouseleave', hideTip);
          s.append(r);
          base0 += v;
        });
        if (cap != null && tot > cap) breakMark(x + 1, Y(shown), bw - 2);
        if (room && tot) { const t = svg('text', { x: X(i), y: Y(shown) - 6 - lid(bw, Y(shown)), 'text-anchor': 'middle', class: 'k-axis k-fade' }); t.textContent = fmt(tot, d.unit); t.style.fill = '#c9d4de'; if (sp) t.classList.add('k-figure'); s.append(t); }
      }
    } else if (type === 'bar') {
      const k = series.length, bw = Math.min(40, iw / n * .62 / k);
      series.forEach((se, j) => se.values.forEach((v, i) => {
        if (v == null) return;
        const vv = cap != null ? Math.min(v, cap) : v;
        const x = X(i) - bw * k / 2 + j * bw, y0 = Y(Math.max(0, lo)), y1 = Y(vv);
        const r = svg('rect', { x: x + 1, y: Math.min(y0, y1), width: Math.max(2, bw - 2), height: Math.max(1, Math.abs(y0 - y1)), rx: Math.min(3, bw / 4), fill: v < 0 ? TONE.bad : se.color, class: 'k-bar', 'fill-opacity': .82 });
        r.style.animationDelay = (i * 0.04) + 's';
        if (sp) column(r, x + 1, Math.max(2, bw - 2), y0, y1, v < 0 ? TONE.bad : se.color, i);
        r.addEventListener('mousemove', (e) => showTip(e, `<span class="muted">${esc(labels[i])}${se.name ? ' · ' + esc(se.name) : ''}</span><br><b>${fmt(v, d.unit)}</b>`));
        r.addEventListener('mouseleave', hideTip);
        s.append(r);
        if (v !== 0 && !sp) s.append(svg('rect', { x: x + 1, y: Math.min(y0, y1), width: Math.max(2, bw - 2), height: 1.5, fill: v < 0 ? TONE.bad : se.color, class: 'k-fade' }));
        if (cap != null && v > cap) breakMark(x + 1, y1, Math.max(2, bw - 2));
        if (room && k === 1) { const t = svg('text', { x: x + bw / 2, y: sp && v < 0 ? y1 + 16 : Math.min(y0, y1) - 6 - lid(bw, y1), 'text-anchor': 'middle', class: 'k-axis k-fade' }); t.textContent = fmt(v, d.unit); t.style.fill = '#c9d4de'; if (sp) t.classList.add('k-figure'); s.append(t); }
      }));
    } else {
      // several curtains stand one behind another, the highest at the back, close enough together to be read on one scale
      const back = series.map((se, j) => [j, average(se.values) ?? 0]).sort((a, b) => a[1] - b[1]).map((p) => p[0]), Z = series.map((_, j) => back.indexOf(j) * 17);
      series.forEach((se, j) => {
        const pts = se.values.map((v, i) => v == null ? null : [X(i), Y(v)]).filter(Boolean);
        if (!pts.length) return;
        if (sp) { sp.add('curtain', { pts, z: Z[j], deep: series.length > 1 ? 12 : 20, base, color: se.color, full: series.length === 1 || type === 'area', delay: 250 - Z[j] * 3 }); return; }
        const dd = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('');
        if (type === 'area' || (type === 'line' && series.length === 1)) {
          const id = 'a' + Math.random().toString(36).slice(2), defs = svg('defs'), g = svg('linearGradient', { id, x1: 0, y1: 0, x2: 0, y2: 1 });
          g.append(svg('stop', { offset: '0', 'stop-color': se.color, 'stop-opacity': type === 'area' ? .3 : .16 }), svg('stop', { offset: '1', 'stop-color': se.color, 'stop-opacity': 0 }));
          defs.append(g); s.append(defs);
          s.append(svg('path', { d: dd + `L${pts[pts.length - 1][0]} ${T + ih}L${pts[0][0]} ${T + ih}Z`, fill: `url(#${id})`, class: 'k-fade' }));
        }
        const p = svg('path', { d: dd, class: 'k-line k-draw', stroke: se.color });
        s.append(p);
        requestAnimationFrame(() => { try { p.style.setProperty('--len', Math.ceil(p.getTotalLength())); } catch {} });
        const lp = pts[pts.length - 1];
        s.append(svg('circle', { cx: lp[0], cy: lp[1], r: 3.5, fill: se.color, class: 'k-fade' }));
        s.append(svg('circle', { cx: lp[0], cy: lp[1], r: 9, fill: se.color, 'fill-opacity': .16, class: 'k-fade k-pulse-dot' }));
      });
      // hover: guide line and values at the nearest point
      const guide = svg('line', { y1: T, y2: T + ih, stroke: 'rgba(255,255,255,.25)', 'stroke-dasharray': '3 4', opacity: 0 });
      const dots = series.map((se) => { const c = svg('circle', { r: 4.5, fill: '#191a20', stroke: se.color, 'stroke-width': 2, opacity: 0 }); s.append(c); return c; });
      s.append(guide);
      const hit = svg('rect', { x: L, y: T, width: iw, height: ih, fill: 'transparent' });
      hit.addEventListener('mousemove', (e) => {
        const r = s.getBoundingClientRect(), x = (e.clientX - r.left) * W / r.width;
        const i = Math.max(0, Math.min(n - 1, Math.round((x - L) / (iw / Math.max(1, n - 1)))));
        guide.setAttribute('x1', X(i)); guide.setAttribute('x2', X(i)); guide.setAttribute('opacity', 1);
        series.forEach((se, j) => { const v = se.values[i]; if (v == null) { dots[j].setAttribute('opacity', 0); return; } const p = sp ? sp.at(X(i), Y(v), Z[j]) : [X(i), Y(v)]; dots[j].setAttribute('cx', p[0]); dots[j].setAttribute('cy', p[1]); dots[j].setAttribute('opacity', 1); });
        showTip(e, `<span class="muted">${esc(labels[i])}</span><br>` + series.map((se) => `${se.name ? `<span style="color:${se.color}">●</span> ${esc(se.name)} ` : ''}<b>${fmt(se.values[i], d.unit)}</b>`).join('<br>'));
      });
      hit.addEventListener('mouseleave', () => { guide.setAttribute('opacity', 0); dots.forEach((c) => c.setAttribute('opacity', 0)); hideTip(); });
      s.append(hit);
    }
    // the average and the trend (of the one series, or of the stacked columns); a capped value does not count in either
    if (main && (yes(d.avg) || yes(d.trend))) {
      const vals = cap != null ? main.map((v) => (v != null && v > cap ? null : v)) : main;
      if (yes(d.avg)) { const a = average(vals); if (a != null) { s.append(svg('line', { x1: L, x2: W - R, y1: Y(a), y2: Y(a), stroke: '#e6edf4', 'stroke-dasharray': '2 5', 'stroke-opacity': .6 })); lineLabel(Y(a), `average ${fmt(a, d.unit)}`, '#e6edf4'); } }
      if (yes(d.trend)) {
        const tr = trendOf(vals);
        if (tr) {
          s.append(svg('line', { x1: X(0), x2: X(n - 1), y1: Y(tr.at(0)), y2: Y(tr.at(n - 1)), stroke: TONE.warn, 'stroke-width': 2, 'stroke-dasharray': '7 5', 'stroke-opacity': .85 }));
          const step = Math.abs(tr.slope) >= 10 ? Math.round(Math.abs(tr.slope)) : Math.abs(tr.slope);
          lineLabel(0, `trend ${tr.slope >= 0 ? '+' : '−'}${fmt(step, d.unit)} ${per}`, TONE.warn);
        }
      }
    }
    if (sp) for (const t of $$('.k-figure', s)) s.append(t);       // the figures in front of the average and the trend
    holder.append(s);
    if (notes.length || (cap != null && main && main.some((v) => v != null && v > cap)) || (cap != null && !main)) {
      const lg = h('div', 'k-legend k-notes');
      for (const [text, color] of notes) { const it = h('span'); const sw = h('i', 'k-dash'); sw.style.borderColor = color; it.append(sw, document.createTextNode(text)); lg.append(it); }
      if (cap != null) lg.append(h('span', 'muted', `bars over ${fmt(cap, d.unit)} are cut, with their real figure`));
      holder.append(lg);
    }
    // a bar cut at the cap: two slanted strokes across its top
    function breakMark(x, y, w) {
      for (const dy of [7, 13]) s.append(svg('line', { x1: x - 2, x2: x + w + 2, y1: y + dy + 3, y2: y + dy - 3, stroke: '#191a20', 'stroke-width': 3 }));
    }
  }

  function hbar(holder, W, se, labels, d) {
    const vals = se.values, n = labels.length, deep = !!(window.kSpace && kSpace.on()), rowH = deep ? 34 : 30, H = n * rowH + 4;
    const max = Math.max(...vals.map((v) => Math.abs(v || 0))) || 1;
    const lw = Math.min(180, Math.max(70, ...labels.map((l) => l.length * 7.4))), vw = 78, bw = W - lw - vw - 16;
    const sp = space(holder, W, H, { eye: { x: W + 500, y: -330 } });
    const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, height: H });
    labels.forEach((lb, i) => {
      const y = i * rowH + 4, v = vals[i] || 0;
      const t = svg('text', { x: 0, y: y + 17, class: 'k-axis' }); t.textContent = lb.length > 26 ? lb.slice(0, 25) + '…' : lb; t.style.fill = '#c9d4de'; t.style.font = '400 13px var(--text)'; s.append(t);
      s.append(svg('rect', { x: lw, y: y + (sp ? 17.5 : 10), width: bw, height: sp ? 1 : 6, rx: sp ? 0 : 3, fill: 'rgba(255,255,255,.06)' }));
      const r = svg('rect', { x: lw, y: y + 10, width: Math.max(3, Math.abs(v) / max * bw), height: 6, rx: 3, fill: v < 0 ? TONE.bad : (d.colors ? list(d.colors)[i % list(d.colors).length] : se.color), class: 'k-hbar', 'fill-opacity': .9 });
      r.style.animationDelay = (i * 0.05) + 's';
      if (sp) ghost(sp, r, sp.add('box', { lying: true, x0: lw, x1: lw + Math.max(3, Math.abs(v) / max * bw), y0: y + 7, y1: y + 18, deep: 26, color: r.getAttribute('fill'), delay: i * 60 }));
      s.append(r);
      const vt = svg('text', { x: W, y: y + 17, 'text-anchor': 'end', class: 'k-axis' }); vt.textContent = fmt(v, d.unit); vt.style.fill = '#e6edf4'; vt.style.fontSize = '13px'; s.append(vt);
    });
    holder.append(s);
  }

  // shares of a whole, as thin glowing segments with small gaps
  function donut(holder, W, se, labels, d) {
    const vals = se.values.map((v) => Math.max(0, v || 0)), tot = vals.reduce((a, b) => a + b, 0) || 1;
    const S = Math.min(220, W * .55), R = S / 2 - 6, r0 = R * .8, c = S / 2;
    const s = svg('svg', { viewBox: `0 0 ${S} ${S}`, height: S, width: S, class: 'k-ring' }); s.style.width = S + 'px'; s.style.margin = '6px auto';
    const box = h('div', 'k-ring3'), sp = space(box, S, S); if (sp) { box.style.cssText = `width:${S}px;height:${S}px;margin:6px auto`; s.style.margin = 0; }
    let a0 = -Math.PI / 2;
    vals.forEach((v, i) => {
      const a1 = a0 + v / tot * Math.PI * 2, gap = Math.min(0.04, (a1 - a0) / 4), big = a1 - a0 - gap > Math.PI ? 1 : 0;
      const p = (a, rr) => [c + Math.cos(a) * rr, c + Math.sin(a) * rr];
      const [x0, y0] = p(a0, R), [x1, y1] = p(a1 - gap, R), [x2, y2] = p(a1 - gap, r0), [x3, y3] = p(a0, r0);
      const path = svg('path', { d: `M${x0} ${y0}A${R} ${R} 0 ${big} 1 ${x1} ${y1}L${x2} ${y2}A${r0} ${r0} 0 ${big} 0 ${x3} ${y3}Z`, fill: PAL[i % PAL.length], 'fill-opacity': .88, class: 'k-fade' });
      if (sp && v) ghost(sp, path, sp.add('ring', { a0, a1: a1 - gap, r1: R, r0: R * .72, color: CAT[i % CAT.length], delay: i * 70, hit: path }));      // (the legend's colours)
      path.addEventListener('mousemove', (e) => showTip(e, `<span class="muted">${esc(labels[i])}</span><br><b>${fmt(v, d.unit)}</b> · ${(v / tot * 100).toFixed(0)}%`));
      path.addEventListener('mouseleave', hideTip);
      s.append(path); a0 = a1;
    });
    const t1 = svg('text', { x: c, y: c + 4, 'text-anchor': 'middle', class: 'k-centre' }); t1.textContent = fmt(tot, d.unit);
    const t2 = svg('text', { x: c, y: c + 22, 'text-anchor': 'middle', class: 'k-sub' }); t2.textContent = d.centre || d.center || 'total';
    s.append(t1, t2);
    if (sp) { box.append(s); holder.append(box); } else holder.append(s);
  }

  // ---------- progress ----------
  function progress(el) {
    const d = el.dataset, v = num(d.value) || 0, max = num(d.max) || 100, pct = Math.max(0, Math.min(1, v / max));
    const color = TONE[d.tone] || (pct >= .9 ? TONE.bad : pct >= .75 ? TONE.warn : TONE.accent);
    el.textContent = '';
    const top = h('div', 'k-top'); top.append(h('span', '', d.label || ''), h('span', '', d.text || `${fmt(v, d.unit)} / ${fmt(max, d.unit)}`));
    const tr = h('div', 'k-track'), f = h('div', 'k-fill'); f.style.color = color; tr.append(f);
    el.append(top, tr);
    if (still()) f.style.transition = 'none';
    requestAnimationFrame(() => requestAnimationFrame(() => { f.style.width = (pct * 100).toFixed(1) + '%'; }));
  }

  // ---------- the verdict: the answer first, large ----------
  function verdict(el) {
    const d = el.dataset;
    if (!d.answer) return;
    el.textContent = '';
    if (TONE[d.tone]) el.style.setProperty('--tone', TONE[d.tone]);
    el.append(h('div', 'k-vlabel', d.label || 'Verdict'), h('div', 'k-answer', d.answer));
    if (d.why) el.append(h('div', 'k-why', d.why));
    if (d.catch) { const c = h('div', 'k-catch'); c.append(h('b', '', d.catchLabel || 'The catch'), h('span', '', d.catch)); el.append(c); }
  }

  // ---------- options side by side ----------
  // The number a value starts to say, for finding a row's winner: the first one only ("4.6 of 5 (2,100)" is 4.6, not
  // every digit run together), whatever stands before it ($999, +12%, CHF1299); a hyphen inside a word is no minus
  // ("Wi-Fi 6"); 1,299 and 1'299 and 1 299 and 1.299,00 are thousands, 0.980 is not; 12.5k is 12,500; "free" is
  // nothing to pay. Values in different units cannot be compared: he is told to use one.
  function firstNum(t) {
    t = String(t == null ? '' : t).replace(/[−–]/g, '-').replace(/[\u00a0\u2009\u202f]/g, ' ').replace(/’/g, "'")
      .replace(/(^|[\s(])-\s?((?:[$€£¥]|[A-Z]{3})\s?)(?=\d)/g, '$1$2-');                 // -$120, -CHF 120: the minus belongs to the number
    if (/^\s*free(?![\w-])/i.test(t)) return 0;
    const m = /(-)?(\d[\d.,']*(?: \d{3}(?!\d))*(?:[.,]\d+)?|\.\d+)\s?([kKmM](?![a-zA-Z]))?/.exec(t);
    if (!m) return null;
    const neg = m[1] && (m.index === 0 || /[\s($€£¥]/.test(t[m.index - 1]) || /(?:^|[\s(])[A-Z]{3} ?$/.test(t.slice(0, m.index)));   // a minus, not the hyphen of a word
    let x = m[2].replace(/[.,']+$/, '').replace(/ /g, '');
    if (/^\d{1,3}(?:\.\d{3})+,\d+$/.test(x) || /^[1-9]\d{0,2}(?:\.\d{3}){2,}$/.test(x)) x = x.replace(/\./g, '').replace(',', '.');   // 1.299,00  1.299.000
    else if (/^\d+,\d{1,2}$/.test(x)) x = x.replace(',', '.');                                         // 999,00  1,5
    else x = x.replace(/[,']/g, '');                                                                   // 1,299  1'299  0.980
    const v = parseFloat(x) * (m[3] ? (/k/i.test(m[3]) ? 1e3 : 1e6) : 1);
    return Number.isFinite(v) ? (neg ? -v : v) : null;
  }
  function compare(el) {
    const opts = $$(':scope > [data-option]', el), rows = $$(':scope > [data-row]', el);
    if (opts.length < 2) return;
    const n = Math.min(4, opts.length), cut = (s) => String(s || '').split('|').map((x) => x.trim());
    const names = opts.slice(0, n).map((o) => String(o.dataset.option || '').trim()), want = String(el.dataset.pick || '').trim();
    let pick = names.findIndex((x) => x.toLowerCase() === want.toLowerCase());
    if (pick < 0 && /^[1-4]$/.test(want)) pick = +want - 1;
    const grid = h('div', 'k-cmp'); grid.style.setProperty('--n', n);
    const cell = (cls, i) => h('div', cls + (i === pick ? ' k-pick' : ''));
    grid.append(h('div', 'k-cmp-corner'));
    const heads = opts.slice(0, n).map((o, i) => {
      const c = cell('k-cmp-head', i);
      if (i === pick) c.append(h('span', 'k-cmp-tag', el.dataset.pickLabel || 'My pick'));
      c.append(h('div', 'k-cmp-name', names[i]));
      if (o.dataset.note) c.append(h('div', 'k-cmp-note', o.dataset.note));
      if (o.dataset.price) c.append(h('div', 'k-cmp-price', o.dataset.price));
      grid.append(c);
      return c;
    });
    const wins = heads.map(() => []);
    for (const r of rows) {
      const vals = cut(r.textContent).slice(0, n), b = String(r.dataset.best || '').trim().toLowerCase();
      while (vals.length < n) vals.push('–');
      let best = -1;
      if (/^[1-4]$/.test(b)) best = +b - 1 < n ? +b - 1 : -1;
      else if (b === 'high' || b === 'low') {
        const v = vals.map(firstNum), got = v.filter((x) => x != null);
        if (got.length >= 2) {
          const top = (b === 'high' ? Math.max : Math.min)(...got);
          if (got.filter((x) => x === top).length === 1) best = v.indexOf(top);      // a tie is nobody's win
        }
      }
      if (best >= 0) wins[best].push(r.dataset.row || '');
      grid.append(h('div', 'k-cmp-label', r.dataset.row || ''));
      vals.forEach((t, i) => { const c = cell('k-cmp-val' + (i === best ? ' k-best' : ''), i); c.textContent = t || '–'; grid.append(c); });
    }
    // what he says about an option ("the Dreame has the strongest suction") lights its column's head
    heads.forEach((c, i) => { c.dataset.name = names[i]; c.dataset.title = [names[i], ...wins[i]].join(' '); });
    Array.from(grid.children).slice(-n).forEach((c) => c.classList.add('k-last'));
    el.textContent = ''; el.append(grid);
  }

  // ---------- match cards ----------
  function match(el) {
    const d = el.dataset, state = (d.state || (d.hs != null && d.hs !== '' ? 'post' : 'pre')).toLowerCase();
    el.classList.add('st-' + state);
    el.textContent = '';
    const lg = h('div', 'k-league'); lg.append(h('span', '', d.league || ''));
    const st = h('b', '', state === 'live' ? (d.status || 'Live') : state === 'pre' ? (d.when || d.status || '') : (d.status || 'Full time'));
    st.style.fontWeight = 600; if (state === 'live') st.style.color = TONE.accent; lg.append(st);
    const hs = num(d.hs), as = num(d.as);
    const row = h('div', 'k-teams');
    const home = h('div', 'k-team', d.home || ''), away = h('div', 'k-team away', d.away || '');
    if (state !== 'pre' && hs != null && as != null) { if (hs > as) home.classList.add('win'); else if (as > hs) away.classList.add('win'); }
    row.append(home, h('div', 'k-score', state === 'pre' ? (d.time || 'vs') : `${hs ?? '–'} – ${as ?? '–'}`), away);
    el.append(lg, row);
  }

  // ---------- live text ----------
  function tickLive() {
    const now = Date.now();
    for (const el of $$('.countdown')) {
      const to = Date.parse(el.dataset.to);
      if (!to) continue;
      let s = Math.round((to - now) / 1000);
      if (s <= 0) { el.textContent = el.dataset.past || 'now'; continue; }
      const dd = Math.floor(s / 86400), hh = Math.floor(s % 86400 / 3600), mm = Math.floor(s % 3600 / 60), ss = s % 60;
      el.textContent = dd ? `${dd}d ${hh}h ${String(mm).padStart(2, '0')}m` : hh ? `${hh}h ${String(mm).padStart(2, '0')}m` : `${mm}m ${String(ss).padStart(2, '0')}s`;
    }
    for (const el of $$('.clock')) el.textContent = new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: el.dataset.seconds === 'off' ? undefined : '2-digit' });
  }

  // How tall the page's content is (the pop-up window fits itself to it)
  function contentBottom() {
    let bottom = 0;
    for (const el of document.body.children) {
      if (el.classList.contains('k-tip') || el.classList.contains('k-updated') || el.tagName === 'SCRIPT' || !el.offsetParent && getComputedStyle(el).position !== 'fixed') continue;
      bottom = Math.max(bottom, el.getBoundingClientRect().bottom + scrollY);
    }
    return bottom;
  }
  // The stage: the largest scale at which the whole page is inside its pane, found by trying scales on the real layout
  // (23 Nov 2026: scaling from the height alone was wrong whenever the scale changed the layout: six tiles went from
  // three a row to two, grew taller, and the last row fell off the bottom). Tried in one go, before anything is drawn.
  // What sticks out of the page: things of a fixed size that the layout cannot shrink (a hand-made SVG 1000 wide, a
  // wide table, a picture, a long line that cannot break) and anything placed by hand. Their real edges, so the
  // scale is found on what is really drawn, not on the boxes of the page's top-level blocks alone.
  // (1 Dec 2026: "sometimes they are too zoomed in or info is cut off": the fit looked only at the height, and only
  // at the top-level blocks, so a chart wider than the pane, or a label drawn above its box, was cut.)
  function extent() {
    let bottom = contentBottom(), right = 0;
    for (const el of document.body.querySelectorAll('svg, img, canvas, table, pre, video, iframe, [style*="width"], [style*="position"]')) {
      if (el.closest('.k-tip, .k-tip-global, .k-updated')) continue;
      const r = el.getBoundingClientRect();
      if (!r.width && !r.height) continue;
      // (inside something that clips or scrolls on purpose, it is not sticking out of the page)
      let clipped = false;
      for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) { const o = getComputedStyle(p).overflow; if (o !== 'visible') { clipped = true; break; } }
      if (clipped) continue;
      bottom = Math.max(bottom, r.bottom + scrollY); right = Math.max(right, r.right + scrollX);
    }
    return { bottom, right: Math.max(right, document.documentElement.scrollWidth) };
  }
  function fitTo(h, up) {
    const b = document.body, lo0 = 0.55;
    // (body zoom: the window's width in the page's own units shrinks as the scale grows, so both are compared in window pixels)
    const fits = (z) => { b.style.zoom = z; const e = extent(); return e.bottom + 30 * z <= h && e.right <= innerWidth + 3; };
    let lo = lo0, hi = Math.max(lo0, Math.min(1.8, +up || 1));
    if (!fits(hi)) { for (let i = 0; i < 9; i++) { const mid = (lo + hi) / 2; if (fits(mid)) lo = mid; else hi = mid; } hi = lo; }
    let z = Math.floor(hi * 100) / 100;                       // rounded down: a hair wider can be a tile fewer per row
    while (z > lo0 && !fits(z)) z = Math.round((z - 0.02) * 100) / 100;
    // Too long for the pane even at the smallest scale: never cut off. It is shown at a size that can be read (as
    // wide as the pane allows, at most 0.85) and the pane scrolls: the mouse wheel, or "scroll down".
    let scrolls = false;
    if (!fits(z)) {
      const wfits = (q) => { b.style.zoom = q; return extent().right <= innerWidth + 3; };
      z = 0.85; while (z > lo0 && !wfits(z)) z = Math.round((z - 0.05) * 100) / 100;
      scrolls = extent().bottom + 30 * z > h;
    }
    document.documentElement.classList.toggle('k-overflows', scrolls);
    b.style.zoom = z; document.documentElement.classList.toggle('k-zoomed', z < 1);
    if (window.kSpace) kSpace.refresh();
    // Even at the smallest scale it does not fit: the app is told, and through it the mind (too much for one page),
    // so the next page is made to fit instead of being cut again.
    const e = extent(), overH = Math.round((e.bottom + 30 * z) / h * 100), overW = Math.round(e.right / (innerWidth || 1) * 100);
    const small = z < 0.7 && !scrolls;                         // it fits, but only by being shrunk until it is hard to read
    if (overH > 103 || overW > 103 || small) {
      try { parent.postMessage({ t: 'misfit', tall: overH, wide: overW, zoom: z }, '*'); } catch {}
    }
  }
  function reportHeight() {
    requestAnimationFrame(() => {
      const bottom = contentBottom();
      const z = parseFloat(document.body.style.zoom) || 1;
      const wide = document.documentElement.scrollWidth > innerWidth + 4 ? Math.ceil(document.documentElement.scrollWidth / z) + 8 : 0;
      parent.postMessage({ t: 'height', h: Math.ceil((bottom + 34) / z), w: wide, z }, '*');   // its natural size, unscaled
    });
  }
  function build(old) {
    $$('.stat').forEach((el) => stat(el, old && old.get(statKey(el)) != null ? old.get(statKey(el)) : undefined));
    $$('.chart').forEach(chart);
    $$('.progress').forEach(progress);
    $$('.match').forEach(match);
    $$('.verdict').forEach(verdict);
    $$('.compare').forEach(compare);
    $$('span.spark, div.spark').forEach((el) => { const s = spark(nums(el.dataset.values), toneOf(el, ACC), 120, 24); s.style.width = '120px'; s.style.height = '24px'; s.style.display = 'inline-block'; s.style.verticalAlign = 'middle'; el.textContent = ''; el.append(s); });
    const up = document.querySelector('meta[name="updated"]');
    $$('.k-updated').forEach((e) => e.remove());
    if (up) { const u = h('div', 'k-updated'); u.textContent = 'Updated ' + up.content; document.body.append(u); }
    tickLive();
    steps();
    reportHeight(); setTimeout(reportHeight, 700);       // again once charts and fonts have settled
  }

  // ---------- live pages: a newer version of the same page swapped in place ----------
  const statKey = (el) => (el.dataset.label || '') + '|' + Array.prototype.indexOf.call(el.parentNode ? el.parentNode.children : [], el);
  function update(html) {
    const old = new Map();
    $$('.stat').forEach((el) => old.set(statKey(el), el.dataset.value));
    const y = scrollY;
    document.body.classList.add('k-still');
    // keep the page's own scripts out: only the markup is swapped (the kit is already running)
    const tpl = document.createElement('template'); tpl.innerHTML = html;
    tpl.content.querySelectorAll('script').forEach((s) => s.remove());
    const keep = $$('.k-tip-global');
    document.body.replaceChildren(...tpl.content.childNodes, ...keep);
    build(old);
    scrollTo(0, y);
    // changed numbers glow for a moment: green when they went up, red when down (data-good="down" flips it)
    $$('.stat').forEach((el) => {
      const was = old.get(statKey(el)), now = el.dataset.value;
      if (was == null || was === now) return;
      const a = num(was), b = num(now);
      if (a == null || b == null || a === b) return;
      const up = (b > a) !== (el.dataset.good === 'down');
      el.classList.add(up ? 'k-flash-up' : 'k-flash-down');
      setTimeout(() => el.classList.remove('k-flash-up', 'k-flash-down'), 1600);
    });
  }

  // ---------- walkthroughs: one step at a time, in time with what he says ----------
  let stepNow = -1;
  function steps() {
    const ss = $$('section[data-step], article[data-step]');
    if (!ss.length) return;
    document.body.classList.add('k-steps');
    if (stepNow < 0) stepNow = 0;
    showStep(Math.min(stepNow, ss.length - 1), true);
    // <h1 data-autoplay="900">: the steps build up on their own, one every 900 ms (a page nobody narrates)
    const auto = document.querySelector('[data-autoplay]');
    const ms = auto ? Math.max(300, +auto.dataset.autoplay || 900) : 0;
    if (ms && !steps.auto) steps.auto = setInterval(() => { if (stepNow >= ss.length - 1) { clearInterval(steps.auto); return; } showStep(stepNow + 1); }, ms);
  }
  function showStep(i, first) {
    const ss = $$('section[data-step], article[data-step]');
    if (!ss.length) return;
    i = Math.max(0, Math.min(ss.length - 1, i));
    if (i === stepNow && !first) return;
    stepNow = i;
    // slides (the floater, 22 Nov 2026): the step he leaves slides out, then the next slides in, like a presenter's
    // deck; elsewhere they page at once
    const prev = ss.find((el) => el.classList.contains('k-step-on'));
    const swap = () => {
      ss.forEach((el, j) => { el.classList.remove('k-step-out'); el.classList.toggle('k-step-on', j === stepNow); el.classList.toggle('k-step-done', j < stepNow); });
      ss[stepNow].querySelectorAll('.chart').forEach(chart);    // drawn while hidden: again at their real size
      reportHeight(); setTimeout(reportHeight, 450);
    };
    clearTimeout(showStep.t);
    if (!first && prev && prev !== ss[i] && document.body.classList.contains('k-slides')) {
      prev.classList.add('k-step-out');
      showStep.t = setTimeout(swap, 260);
    } else {
      ss.forEach((el, j) => { el.classList.remove('k-step-out'); el.classList.toggle('k-step-on', j === i); el.classList.toggle('k-step-done', j < i); });
      if (!first) ss[i].querySelectorAll('.chart').forEach(chart);
    }
    // in the floater the steps build up, each new one popping in under the last; elsewhere they page
    if (document.body.classList.contains('k-build') && i > 0) setTimeout(() => ss[i].scrollIntoView({ behavior: 'smooth', block: 'end' }), 60);
    else scrollTo({ top: 0 });
    hideTip();
    parent.postMessage({ t: 'steps', n: ss.length, i }, '*');
    reportHeight(); setTimeout(reportHeight, 450);
  }

  // ---------- following his voice: highlight what he is talking about ----------
  const STOP = new Set('the a an and or but of to in on at for with is are was were be it its this that these those you your his her he she they we i my me our there here have has had will would can could just about from by as so not no yes than then into over also'.split(' '));
  const keyWords = (t) => (String(t).normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().match(/[a-z0-9][a-z0-9'.%$€£]*/g) || []).map((w) => w.replace(/[.']+$/, '')).filter((w) => (w.length > 3 || /\d/.test(w)) && !STOP.has(w));
  // numbers as he says them ("about twelve thousand francs", "three hundred and twenty dollars", "eighteen
  // percent") and as the page writes them ("CHF 12,480", "-$320", "18%"): the tile he means lights up (22 Nov 2026)
  const UNITS = { zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19 };
  const TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
  const SCALES = { thousand: 1e3, million: 1e6, billion: 1e9, k: 1e3, m: 1e6, bn: 1e9 };
  function numbersIn(t) {
    const out = [];
    const s = String(t || '').toLowerCase().replace(/(\d),(?=\d{3}\b)/g, '$1');
    for (const m of s.matchAll(/(\d+(?:\.\d+)?)\s*(k|m|bn|thousand|million|billion)?\b/g)) out.push(parseFloat(m[1]) * (SCALES[m[2]] || 1));
    let total = 0, cur = 0, any = false, dec = null;
    const flush = () => { if (any) out.push(total + cur + (dec || 0)); total = 0; cur = 0; any = false; dec = null; };
    const words = s.replace(/-/g, ' ').match(/[a-z]+/g) || [];
    for (let i = 0; i < words.length; i++) {
      const w = words[i];
      if (w in UNITS && dec !== null) { dec = parseFloat('0.' + String(UNITS[w])); continue; }
      if (w in UNITS) { cur += UNITS[w]; any = true; }
      else if (w in TENS) { cur += TENS[w]; any = true; }
      else if (w === 'hundred' && (any || words[i - 1] === 'a')) { cur = (cur || 1) * 100; any = true; }
      else if ((w === 'thousand' || w === 'million' || w === 'billion') && (any || words[i - 1] === 'a')) { total += (cur || 1) * SCALES[w]; cur = 0; any = true; }
      else if (w === 'and' && any && (words[i + 1] in UNITS || words[i + 1] in TENS)) continue;
      else if (w === 'point' && any && words[i + 1] in UNITS) { dec = 0; }
      else flush();
    }
    flush();
    return out;
  }
  const sameNumber = (a, b) => a === b || (Math.max(a, b) >= 100 && Math.abs(a - b) / Math.max(a, b) <= 0.04);
  function spot(text) {
    const want = new Set(keyWords(text)), nums = numbersIn(text).filter((n) => n >= 2);
    if (want.size < 2 && !nums.some((n) => n >= 100)) return;
    let best = null, bestScore = 0;
    for (const el of $$('.stat, .chart, .match, .card, .callout, .verdict, .k-cmp-head, tr, li, p, h2, h3, .progress')) {
      if (el.closest('.k-tip') || !el.offsetParent) continue;
      if (el.matches('p, li, h2, h3') && el.closest('.stat, .card, .match')) continue;
      const head = el.classList.contains('k-cmp-head');       // an option's column: only when he names the option
      if (head && !keyWords(el.dataset.name || '').some((w) => want.has(w))) continue;
      const words = new Set(keyWords((el.dataset.label || '') + ' ' + (el.dataset.title || '') + ' ' + (el.dataset.home || '') + ' ' + (el.dataset.away || '') + ' ' + (el.innerText || el.textContent)));   // innerText: table cells stay separate words
      let sc = 0; for (const w of want) if (words.has(w) && !/\d/.test(w)) sc += 1;
      if (nums.length) {               // a number he says, written on the page (roughly: "about twelve thousand")
        const own = numbersIn((el.dataset.value || '') + ' ' + (el.dataset.note || '') + ' ' + (el.innerText || el.textContent));
        for (const n of nums) if (own.some((o) => sameNumber(n, Math.abs(o)))) sc += n >= 100 ? 2.5 : 1;
      }
      if (!head) sc = sc / Math.sqrt(Math.max(4, words.size) / 4);   // prefer the specific block over the whole page (a column is one already)
      if (sc > bestScore) { bestScore = sc; best = el; }
    }
    if (!best || bestScore < 1.6) return;
    $$('.spot').forEach((e) => e.classList.remove('spot'));
    best.classList.add('spot');
    best.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    clearTimeout(spot.t); spot.t = setTimeout(() => best.classList.remove('spot'), 6000);
  }
  addEventListener('message', (e) => {
    const m = e.data || {};
    if (m.t === 'spot') spot(m.text || '');
    else if (m.t === 'measure') reportHeight();
    else if (m.t === 'bodyclass' && m.name) { document.body.classList.toggle(String(m.name), !!m.on); reportHeight(); }   // the stage folds an overview beside a topic                    // the stage asks again once charts have drawn
    else if (m.t === 'step') showStep(+m.i || 0);
    else if (m.t === 'mode') { document.body.classList.toggle('k-floater', !!m.floater); document.body.classList.toggle('k-slides', !!m.floater); if (stepNow >= 0) showStep(stepNow, true); }
    else if (m.t === 'update' && typeof m.html === 'string') { try { update(m.html); parent.postMessage({ t: 'updated' }, '*'); } catch (err) { parent.postMessage({ t: 'updatefailed' }, '*'); } }
    else if (m.t === 'scrollto') scrollTo({ top: m.y || 0 });
    // the floater got less room than the page needs: scale it down to fit (22 Nov 2026: "no scrolling, he is the OS")
    // the stage also scales a small page up to its canvas
    else if (m.t === 'fit' && m.h > 0) fitTo(+m.h, +m.up);
    else if (m.t === 'zoom') { const z = Math.max(0.55, Math.min(document.body.classList.contains('k-stage') ? 1.8 : 1, +m.z || 1)); if (Math.abs((parseFloat(document.body.style.zoom) || 1) - z) > 0.01) { document.body.style.zoom = z; document.documentElement.classList.toggle('k-zoomed', z < 1); if (window.kSpace) kSpace.refresh(); } }
    else if (m.t === 'scroll') {
      const dy = innerHeight * .8;
      if (m.dir === 'top') scrollTo({ top: 0, behavior: 'smooth' });
      else if (m.dir === 'bottom') scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' });
      else scrollBy({ top: m.dir === 'up' ? -dy : dy, behavior: 'smooth' });
    }
  });

  // an overview's tiles and topics open their detail beside it (screen/explore.js): any element with data-open
  addEventListener('click', (e) => {
    // on the stage and in a pop-up (22 Nov 2026: "he understands what's on the space and what I am clicking on"):
    // whatever he clicks is told to Assistant, as the thing it is (a tile, a row, a card), and lights up for a moment;
    // data-ask="..." asks it
    if (document.body.matches('.k-stage, .k-popup')) {
      const ask = e.target.closest && e.target.closest('[data-ask]');
      if (ask && !ask.classList.contains('k-asked')) {          // one tap asks once: it shows it was taken, and rests a moment
        parent.postMessage({ t: 'ask', text: ask.getAttribute('data-ask') }, '*');
        ask.classList.add('k-asked'); setTimeout(() => ask.classList.remove('k-asked'), 6000);
      }
      const it = e.target.closest && e.target.closest('[data-open],[data-ask],.stat,.card,.match,.callout,.chart,.verdict,.k-cmp-head,tr,li,h1,h2,h3,p,figure,img');
      if (it && !it.closest('[data-open]')) {
        const lab = it.classList.contains('stat') ? [it.dataset.label, it.dataset.value, it.dataset.note].filter(Boolean).join(' · ') : '';
        const text = (lab || it.innerText || it.getAttribute('alt') || '').replace(/\s+/g, ' ').trim().slice(0, 200);
        const kind = it.classList.contains('stat') ? 'tile' : it.classList.contains('card') ? 'card' : it.classList.contains('chart') ? 'chart' : it.tagName.toLowerCase();
        if (text) parent.postMessage({ t: 'clicked', text, kind, id: it.id || '' }, '*');
        $$('.k-picked').forEach((x) => x.classList.remove('k-picked')); it.classList.add('k-picked');
        clearTimeout(window.__kp); window.__kp = setTimeout(() => it.classList.remove('k-picked'), 2400);
      }
    }
    const el = e.target && e.target.closest && e.target.closest('[data-open]');
    if (!el) return;
    e.preventDefault();
    $$('[data-open].on').forEach((x) => x.classList.remove('on')); el.classList.add('on');
    parent.postMessage({ t: 'open', key: el.getAttribute('data-open') }, '*');
  });

  for (const [ev, on] of [['mouseenter', true], ['mouseleave', false]]) document.documentElement.addEventListener(ev, () => parent.postMessage({ t: 'over', on }, '*'));      // the window it stands in turns to face them (os/web/windows.js)
  let sy = -1;
  addEventListener('scroll', () => { clearTimeout(sy); sy = setTimeout(() => parent.postMessage({ t: 'scrollpos', y: scrollY }, '*'), 120); }, { passive: true });
  const start = () => { build(); setInterval(tickLive, 1000); parent.postMessage({ t: 'ready' }, '*'); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
