// what the app itself does about the parts (engine/plugs/models.js), against stand-ins: a key is found or not, and parts are put
// back at once. Made-up content; prints one JSON line of what happened
const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const ROOT = path.join(__dirname, '..', '..');
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'models-'));
process.env.NOTSKYNET_HOME = home;
const P = require(path.join(ROOT, 'app/core/engine/settings/paths.js'));
fs.mkdirSync(P.CONFIG, { recursive: true });
const sent = [], logs = [], events = [];
let saves = 0, killed = 0;
const J = Object.assign(new EventEmitter(), { P, settings: { harness: 'claude-code', frontModel: 'openrouter:meta/llama-3.3-70b' }, log: (m) => logs.push(m), save: () => { saves++; }, send: (m) => sent.push(m), harnessChosen: () => J.settings.harness,
  harnesses: new Map(['claude-code', 'opencode', 'codex'].map((id) => [id, require(path.join(ROOT, 'app/features/models', id))])), handlers: {}, onMessage: (t, fn) => { J.handlers[t] = fn; },
  ear: { proc: { kill: () => { killed++; } }, healing: false } });
J.on('models:changed', (m) => events.push(m.part));
require(path.join(ROOT, 'app/core/engine/plugs/models.js'))(J);
const out = {};
out.offers = Object.keys(J.models).sort(); out.messages = Object.keys(J.handlers);
out.parts = J.models.state().map((p) => p.part);
out.rows = [...new Set(J.models.state().map((p) => Object.keys(p).sort().join()))];
const key = (part) => J.models.state().find((p) => p.part === part).key;
out.keyMissing = key('front');
fs.writeFileSync(path.join(P.CONFIG, 'keys.json'), JSON.stringify({ openrouter: 'sk-or-SECRETSECRET' }));
out.keyFound = key('front'); out.noKeyNeeded = key('voice');
const keysBefore = fs.readFileSync(path.join(P.CONFIG, 'keys.json'), 'utf8');
// a helper lets go of its session when what fills its part is another
const helper = require(path.join(ROOT, 'app/core/mind/helpermodel.js'));
let dropped = 0; const sess = { fillId: helper.fill(J, 'front').id };
helper.follow(J, 'front', () => sess, () => { dropped++; });
J.emit('models:changed', { part: 'front' }); out.keptWhenSame = dropped === 0;
J.models.put({ front: 'claude:haiku' }); out.droppedWhenChanged = dropped === 1; events.length = 0; saves = 0;
// several parts at once, as full local puts back what was in use before: '' is "as the app does by itself"
J.settings.laneModel = 'local:tiny';
J.models.put({ front: 'claude:sonnet', hearing: 'whisper:medium', voice: 'sapi', lane: '', look: '' });
out.put = { frontModel: J.settings.frontModel, hearingEngine: J.settings.hearingEngine, voiceEngine: J.settings.voiceEngine, lane: 'laneModel' in J.settings, look: 'lookModel' in J.settings };
out.saves = saves; out.killed = killed; out.healing = J.ear.healing; out.events = events.slice();
out.keysUntouched = fs.readFileSync(path.join(P.CONFIG, 'keys.json'), 'utf8') === keysBefore;
out.leak = /SECRETSECRET/.test(JSON.stringify(sent) + JSON.stringify(J.models.state()) + logs.join('\n'));
console.log(JSON.stringify(out));
try { fs.rmSync(home, { recursive: true, force: true }); } catch {}
process.exit(0);
