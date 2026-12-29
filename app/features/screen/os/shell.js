// One terminal in a process of its own (terminals.js starts it). node-pty can end the whole process it is in when a
// program ends at a bad moment, and always keeps something of a program that ended: here that takes no other terminal along.
'use strict';
const pty = require('node-pty');
const { file, args, cwd, cols, rows } = JSON.parse(process.argv[2]);

let p; const done = () => process.exit(0), last = (m) => process.send(m, done);
const close = () => { try { p.kill(); } catch { return done(); } setTimeout(done, 1500); };        // its kill() looks up what runs in there, and ends that too
process.on('disconnect', close);                // terminals.js has gone, however it went
const on = {
  in: (d) => p.write(d),
  size: ([c, r]) => { try { p.resize(c, r); process.send({ size: [c, r] }, () => {}); } catch { /* it has just ended */ } },
  hold: (yes) => (yes ? p.pause() : p.resume()),
  close,
};
try {
  p = pty.spawn(file, args, { name: 'xterm-256color', cols, rows, cwd, env: process.env });
  p.onData((out) => { if (process.connected) process.send({ out }); });
  // node-pty has no public hold of this one: a program that ends before its output is joined up is told of nowhere else
  p._agent.outSocket.on('close', () => last({}));
  process.on('message', (m) => { for (const k in m) on[k](m[k]); });
} catch (e) { last({ out: `The terminal did not start: ${e.message}` }); }
