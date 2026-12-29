// The smallest "other voice" there is (docs/socket.md): it hears a line typed into the file it is given, and "speaks" by
// writing what it is told to say into another. Real ears and a real voice stand where those two files are.
//   "features": { "voice": { "run": ["node", "tests/fixtures/echo_voice.js", "heard.txt", "spoken.txt"] } }
'use strict';
const fs = require('fs');
const [heard, spoken] = process.argv.slice(2);
const tell = (m) => process.stdout.write(JSON.stringify(m) + '\n');
let buf = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (d) => {
  buf += d; let i;
  while ((i = buf.indexOf('\n')) >= 0) {
    const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1);
    fs.appendFileSync(spoken, JSON.stringify(m) + '\n');
    if (m.t === 'say') { tell({ t: 'speaking', on: true }); setTimeout(() => tell({ t: 'speaking', on: false }), 300); }
  }
});
process.stdin.on('end', () => process.exit(0));             // (the engine is gone)
let at = 0;
setInterval(() => {
  let text = ''; try { text = fs.readFileSync(heard, 'utf8').slice(at); } catch { return; }
  at += text.length;
  for (const line of text.split('\n').filter(Boolean)) { tell({ t: 'hearing', on: true }); tell({ t: 'said', text: line }); tell({ t: 'hearing', on: false }); }
}, 50);
if (process.env.NOTSKYNET_KEY) fs.appendFileSync(spoken, '{"t":"it was given a key"}\n');
