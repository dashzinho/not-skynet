// The way to the assistant. This carries what its app sends to its screen, and what the page answers, and keeps the app's
// token here: the page never has it. Without the assistant this waits. Only a page that asks for it gets it (?assistant):
// the app has one screen, and the last to ask is it.
'use strict';
const fs = require('fs');
const { WebSocket } = require('ws');

const AGAIN = 1500;
const UP = new Set(['stagepainted', 'stagemisfit', 'stageclick', 'stageask', 'stageerror', 'stagevitals', 'stageclose', 'explore', 'screendone', 'screenstate', 'screenlines', 'settingsopen', 'setting', 'typed', 'talkopen', 'talkquiet']);

module.exports = function bridge(file, tell, up) {
  let ws = null, wanted = false, timer = null, at = null, kit = null, turn = 0;
  const say = (m) => tell({ t: 'assistant', m });
  const get = async (path) => { const r = await fetch(`http://127.0.0.1:${at.port}${path}`, { signal: AbortSignal.timeout(4000) }); if (!r.ok) throw new Error(`${path}: ${r.status}`); return r; };
  const later = () => { clearTimeout(timer); if (wanted) timer = setTimeout(join, AGAIN); };

  async function join() {
    const mine = ++turn; clearTimeout(timer);
    try {
      at = JSON.parse(fs.readFileSync(file, 'utf8'));
      const [css, scss, space, js] = await Promise.all(['/kit.css', '/stage-kit.css', '/space.js', '/kit.js'].map(async (p) => (await get(p)).text())); kit = { css, scss, js: `${space}\n${js}` };        // (its depth comes before the kit that asks for it)
    } catch { if (mine === turn) later(); return; }
    if (mine !== turn || !wanted) return;
    const s = ws = new WebSocket(`ws://127.0.0.1:${at.port}/?t=${at.token}&role=stage`, { origin: `http://127.0.0.1:${at.port}` });
    s.on('open', () => { if (ws === s) up(); say({ t: 'up', kit }); });
    s.on('message', (data) => {
      if (ws !== s) return; let m; try { m = JSON.parse(data); } catch { return; }
      say(m);
    });
    s.on('error', () => {}); s.on('close', () => { if (ws !== s) return; ws = null; say({ t: 'down' }); later(); });
  }
  const send = (m) => { if (ws?.readyState === 1) ws.send(JSON.stringify(m)); };
  return {
    start() { this.stop(); wanted = true; join(); },
    stop() { wanted = false; turn++; clearTimeout(timer); const s = ws; ws = null; if (s) s.terminate(); },
    send, on: () => ws?.readyState === 1,
    // from the page: only what a screen has to say to it
    async heard(m) {
      if (!m || typeof m !== 'object') return;
      if (m.t === 'home') { try { say({ t: 'home', h: await (await get(`/stagehome?t=${at.token}`)).json() }); } catch { /* asked again in a minute */ } } else if (UP.has(m.t) && m.t !== 'screenlines') send(m);
    },
  };
};
