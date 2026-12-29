// The local web server: the main window, the orb, the pop-up and the tools talk to Assistant through it. It only listens
// on 127.0.0.1 and needs a per-launch secret token, because the harness behind it can run anything.
// Modules register what they handle instead of editing this file:
//   J.route('/path', (req, res, url) => ...)   an HTTP endpoint (token checked here)
//   J.onMessage('type', (m, ws) => ...)         a WebSocket message from a window
//   J.onMessage('type', fn, 'inner')            a message only a part of the app may make: no window can send it
//   J.onConnect((ws) => ...)                    a window connected (send it its starting state)
// and send with J.send(msg) (every window), J.sendTo(role, msg), J.hasMain() (the main window is open).
// J.handle(msg, ws) gives a message a part made itself to the part that takes it, an inner one too.
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { WebSocketServer } = require('ws');

module.exports = function web(J) {
  const TOKEN = crypto.randomBytes(24).toString('hex');
  // The token is in a file (endpoint.json) and on the command line of every window: anything running as them can
  // read it, a routine or a worker beside the conversation too (10 Dec 2026: such a run could make the app speak,
  // type into its terminal and start work). So what speaks, shows or steers also needs the key of this run of the
  // app: it lives only in the environment of the app's own children, and a run nobody attends is started
  // without it (mind/claude-code: side).
  const KEY = crypto.randomBytes(24).toString('hex');
  process.env.NOTSKYNET_KEY = KEY;
  // What they said is signed (memory: logTurn; engine/guard/consent.py), and not with that key: the conversation's own
  // session holds it, and a key that checks an HMAC also makes one, so its shell could have signed a "yes" of its
  // own (14 Dec 2026, review). The key that signs stays in this process and is handed to nobody; the children get
  // only the one that checks (engine/guard/turnsig.py), and with that nothing can be signed.
  const SIGN = crypto.generateKeyPairSync('ed25519');
  process.env.NOTSKYNET_SIGN_PUB = SIGN.publicKey.export({ type: 'spki', format: 'der' }).subarray(-32).toString('hex');
  const signTurn = (t, text) => crypto.sign(null, Buffer.from(`${t}|${text}`, 'utf8'), SIGN.privateKey).toString('hex');
  // what only looks, or only brings a window up: the token is enough (the windows' own pages ask these)
  const LOOKS = new Set(['/state', '/stagestate', '/orbstate', '/stagehome', '/open', '/gate', '/calendar', '/incoming']);          // (/gate and /incoming have keys of their own: mind/gate.js, incoming.js)
  const keyed = (url) => LOOKS.has(url.pathname) || (url.pathname === '/work' && (url.searchParams.get('do') || 'list') === 'list') || url.searchParams.get('k') === KEY;
  const NM = path.join(J.P.APP, 'node_modules');
  const PUB = J.P.WEB;
  const STATIC = {
    '/': [path.join(PUB, 'index.html'), 'text/html; charset=utf-8', true],
    '/popup': [path.join(PUB, 'popup.html'), 'text/html; charset=utf-8', true],
    '/stage-kit.css': [path.join(PUB, 'stage-kit.css'), 'text/css; charset=utf-8'],
    '/xterm.js': [path.join(NM, '@xterm', 'xterm', 'lib', 'xterm.js'), 'text/javascript'],
    '/xterm.css': [path.join(NM, '@xterm', 'xterm', 'css', 'xterm.css'), 'text/css'],
    '/addon-fit.js': [path.join(NM, '@xterm', 'addon-fit', 'lib', 'addon-fit.js'), 'text/javascript'],
    '/kit.css': [path.join(PUB, 'kit.css'), 'text/css; charset=utf-8'],
    '/kit.js': [path.join(PUB, 'kit.js'), 'text/javascript; charset=utf-8'],
    '/space.js': [path.join(PUB, 'space.js'), 'text/javascript; charset=utf-8'],
    '/orb-draw.js': [path.join(PUB, 'orb-draw.js'), 'text/javascript; charset=utf-8'],
    '/favicon.ico': [path.join(J.P.DESKTOP, 'shortcut.ico'), 'image/x-icon'],
  };
  const routes = new Map(), handlers = new Map(), inner = new Map(), connects = [];
  const clients = new Set();

  const server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://x');
    const r = routes.get(url.pathname);
    if (r) {
      if (url.searchParams.get('t') !== TOKEN) { res.writeHead(403).end('Forbidden'); return; }
      if (!keyed(url)) { J.log(`route ${url.pathname}: refused (asked without the key of this run: not one of the app's own)`); res.writeHead(403).end('Forbidden'); return; }
      try { r(req, res, url); } catch (e) { J.log(`route ${url.pathname}: ${e.message}`); try { res.writeHead(500).end(); } catch {} }
      return;
    }
    const entry = STATIC[url.pathname];
    if (!entry) { res.writeHead(404).end(); return; }
    if (entry[2] && url.searchParams.get('t') !== TOKEN) { res.writeHead(403).end('Forbidden'); return; }   // pages need the token; assets are library files
    fs.readFile(entry[0], (err, data) => {
      if (err) { res.writeHead(404).end(); return; }
      // (18 Dec 2026: the windows show the name the person gave the assistant, not one written into the pages. A name
      // is letters, digits, spaces and dashes only (engine/settings/paths.js), so it needs no escaping where it lands.)
      if (entry[2]) data = Buffer.from(data.toString('utf8').split('%ASSISTANT%').join(J.P.assistant()), 'utf8');
      res.writeHead(200, { 'Content-Type': entry[1], 'Cache-Control': 'no-store' }).end(data);
    });
  });

  const wss = new WebSocketServer({ noServer: true });
  server.on('upgrade', (req, socket, head) => {
    const url = new URL(req.url, 'http://x');
    const ok = url.searchParams.get('t') === TOKEN && (req.headers.origin || '') === `http://127.0.0.1:${server.address().port}`;
    if (!ok) { socket.destroy(); return; }
    wss.handleUpgrade(req, socket, head, (ws) => wss.emit('connection', ws, req));
  });
  wss.on('connection', (ws, req) => {
    const role = new URL(req.url, 'http://x').searchParams.get('role');
    ws.role = role === 'orb' || role === 'popup' || role === 'stage' ? role : 'main';
    ws.slot = +(new URL(req.url, 'http://x').searchParams.get('slot') || 0);   // which pop-up window (screen/popup.pyw)
    if (ws.role === 'main' || ws.role === 'stage') for (const c of clients) if (c.role === ws.role) c.close();
    clients.add(ws);
    for (const fn of connects) { try { fn(ws); } catch (e) { J.log(`connect handler: ${e.message}`); } }
    ws.on('message', (raw) => {
      let m; try { m = JSON.parse(raw); } catch { return; }
      const h = handlers.get(m.t);
      if (h) { try { h(m, ws); } catch (e) { J.log(`message ${m.t}: ${e.message}`); } }
    });
    ws.on('close', () => { clients.delete(ws); J.emit('window:closed', ws.role); });
  });

  const readBody = (req, cb) => { let b = ''; req.on('data', (d) => { b += d; if (b.length > 20000) req.destroy(); }); req.on('end', () => { let m = {}; try { m = JSON.parse(b); } catch {} cb(m); }); };
  Object.assign(J, {
    TOKEN, server, clients, readBody, signTurn,
    route: (p, fn) => routes.set(p, fn),
    // (26 Dec 2026: what changes a setting is 'inner'. A socket with the token, whatever window it says it is, sent "set" and
    // "mute" straight to their handlers, past the desk's list and with no line in the log)
    onMessage: (t, fn, how) => (how === 'inner' ? inner : handlers).set(t, fn),
    // a message made by a part of the app itself, for the part that takes it (engine/settings/settingsdesk.js, once its list has said yes)
    handle: (m, ws) => { const h = inner.get(m.t) || handlers.get(m.t); if (h) h(m, ws); },
    onConnect: (fn) => connects.push(fn),
    // to every window, except the stage: it is told what concerns it by name (sendTo), and the eleven messages a second
    // every window gets at rest (the microphone's level, the voice's state) only woke its page up to be thrown away
    send: (msg) => { let j = null; for (const c of clients) if (c.readyState === 1 && c.role !== 'stage') c.send(j || (j = JSON.stringify(msg))); },
    sendTo: (role, msg) => { const j = JSON.stringify(msg); for (const c of clients) if (c.role === role && c.readyState === 1) c.send(j); },
    hasMain: () => [...clients].some((c) => c.role === 'main'),
    hasRole: (role) => [...clients].some((c) => c.role === role),
    url: (page = '/') => `http://127.0.0.1:${server.address().port}${page}${page.includes('?') ? '&' : '?'}t=${TOKEN}`,
  });
};
