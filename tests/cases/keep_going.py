"""What "keep going" does. "Keep going" with no presentation open ended in an error and the words were lost. Cut off, he was told not to finish, so the thread was gone. A short English line with a word said
twice was answered in French. And "catch me up" was only known in some wordings: his mind can now start it itself."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const path = require('path'), root = process.argv[1];
function requests(o = {}) {
  const hs = {}, c = { sent: [], ran: [], logs: [] };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P: require(path.join(root, 'app/core/engine/settings/paths.js')), settings: { front: false },
    s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => (hs[e] || []).slice().forEach((f) => f(a)),
    say: () => true, isSpeaking: () => false, isMuted: () => false, lastSayAt: () => 0, lastSpokenEnd: () => '', lastSpoken: () => '', route: () => {},
    walkthroughActive: () => false, send: () => {}, harness: { interrupt: () => {} }, hush: () => {}, sessionUp: () => true, sessionReady: () => true,
    sendToHarness: (t) => c.sent.push(t), recentSaid: () => [], queueRequest: () => {}, readBody: () => {}, runLocal: (li) => { if (o.broken) throw new TypeError('nothing is open'); c.ran.push(li); },
    catchUpLive: () => !!o.live, tray: { hear: () => false, cutNote: () => o.cut || '' },
    brain: { record: () => {}, recentTurns: () => [], logTurn: () => {} }, turn: { hushed: () => false, takeCutOff: () => 'The harbour opens at nine.', silence: () => {} } };
  require(path.join(root, 'app/core/mind/requests.js'))(J); c.J = J; return c;
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const out = {}, go = async (text, o, opts = { trigger: 'followup' }) => { const c = requests(o); c.J.submit(text, opts); await wait(60); return [c.sent.join(' '), c.ran.length]; };
  out.broken = await go('Okay, keep going.', { broken: true });
  out.live = [await go('Continue', { live: true }), await go('Okay, keep going.', { live: true })];
  out.plainNo = [await go('No cherry jam please.', {}, { trigger: 'followup' }), await go('Now add some bread.', {}, { trigger: 'followup' })].map((x) => x[0].includes('no, cherry jam please.'));
  out.music = [await go('Continue', {}), await go('Continue', { cut: ' NOT heard: "x"' })];
  { const c = requests({ cut: ' NOT heard: "x"' }); c.J.submit('Pause the music', { trigger: 'followup' }); await wait(30); const n = c.ran.length; c.J.submit('Continue', { trigger: 'followup' }); await wait(30); out.paused = [n, c.ran.length, c.sent.length]; }
  out.cut = (await go('is that far from here', {}, { trigger: 'followup', barge: true }))[0];
  // cut off while he was still looking the first thing up, and once his answer was finished
  { const c = requests({}); c.J.submit('Look up who won the regatta.', { trigger: 'followup' }); await wait(30); const n = c.sent.length;
    c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now(); c.J.submit('What did they sail?', { trigger: 'barge', barge: true }); await wait(800);
    c.J.s.turnOpen = true; c.J.submit('And in which year?', { trigger: 'barge', barge: true }); await wait(800);
    c.J.s.turnOpen = false; c.J.submit('Is it far?', { trigger: 'barge', barge: true }); await wait(800); out.owed = c.sent.slice(n);
    c.J.s.turnOpenAt = Date.now(); c.J.emit('turn:end'); await wait(30); c.J.s.turnOpen = true; c.J.s.turnOpenAt = Date.now(); c.J.submit('And the wind?', { trigger: 'barge', barge: true }); await wait(800); out.old = c.sent.at(-1); }
  { const c = requests({}), said = async (t) => { c.J.s.turnOpen = c.J.s.thinking = true; c.J.s.turnOpenAt = c.J.s.lastSubmit = Date.now(); c.J.submit(t, { trigger: 'open' }); await wait(2000); return c.sent.at(-1); };
    c.J.submit('Remember that Robin likes plum jam.', { trigger: 'followup' }); await wait(30);
    out.no = [await said('No cherry jam please.'), await said('Know the cherry jam.'), await said('Now add some bread.')]; }
  const LANG = require(path.join(root, 'app/core/engine/settings/languages.js'));
  out.lang = ['Lift me, lift me up.', 'Quel temps fait-il demain à Genève', 'Est-ce que tu peux me dire où est la gare'].map(LANG.sure);
  // "And sugar." while he is at work, and "next" a moment after his voice: his step, not the next song
  { const c = requests({}); c.J.submit('Put tea on the list.', { trigger: 'followup' }); await wait(30); c.J.s.turnOpen = c.J.s.thinking = true; c.J.s.turnOpenAt = c.J.s.lastSubmit = Date.now();
    c.J.submit('And sugar.', { trigger: 'open' }); c.J.submit('Twenty-two, sorry.', { trigger: 'open' }); c.J.submit('uh huh', { trigger: 'open' }); await wait(2000); out.few = c.sent.slice(1).join(' '); }
  { const c = requests({}); c.J.speechEndedAt = () => Date.now() - 3000; c.J.s.turnOpen = c.J.s.thinking = true; c.J.submit('Skip this.', { trigger: 'followup' }); await wait(30); out.skipBusy = c.ran.length; }
  { const c = requests({}); c.J.speechEndedAt = () => Date.now() - 3000; c.J.submit('Next.', { trigger: 'followup' }); await wait(30); out.nextStep = [c.sent.length, c.ran.length];
    const d = requests({}); d.J.speechEndedAt = () => Date.now() - 300e3; d.J.submit('Next.', { trigger: 'wake' }); await wait(30); out.nextSong = [d.sent.length, d.ran.length]; }
  // "Say next when it's boiling.": minutes later "next" is his step however softly said, not the next song or page, unless music is what they last spoke of
  { const said = async (text, first, busy) => { const c = requests({}); Object.assign(c.J, { onMessage() {}, onConnect() {}, save() {}, healer: {}, speechEndedAt: () => Date.now() - 300e3 });
      require(path.join(root, 'app/features/ears/ear.js'))(c.J); if (first) { c.J.submit(first, { trigger: 'wake' }); await wait(30); } const n = [c.sent.length, c.ran.length];
      c.J.emit('spoken', { text: "Say next when it's boiling." }); if (busy) { c.J.s.turnOpen = c.J.s.thinking = true; c.J.s.turnOpenAt = c.J.s.lastSubmit = Date.now(); }
      c.J.submit(text, { trigger: 'open', voice: 0.3 }); await wait(busy ? 2000 : 30); return [c.sent.length - n[0], c.ran.length - n[1]]; };
    out.told = [await said('Next.'), await said('Next step.'), await said("What's next?"), await said('Next.', 'Pause the music'), await said('Next.', '', true)]; }
  // the overview's "next" with none open
  const J = new Proxy({ P: { person: () => ({}) }, s: {}, on: () => {}, log: () => {} }, { get: (t, k) => (k in t ? t[k] : () => {}) });
  let x = null; try { x = require(path.join(root, 'app/features/screen/explore.js')); x = typeof x === 'function' ? x(J, {}) || J.explore : x; } catch (e) { x = { next: () => String(e) }; }
  out.next = x && x.next ? x.next('carry on') : 'no next';
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env={**os.environ, "NOTSKYNET_HOME": tempfile.mkdtemp(prefix="assistant-keep-")})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the test ran", False, (r.stderr or r.stdout)[-700:]); return
    check("an error in what the app answers by itself: his mind gets the words", "keep going" in o["broken"][0], str(o["broken"]))
    check("a plain \"no, ...\" said after his answer is told as a correction too", o["plainNo"] == [True, False], str(o["plainNo"]))
    check("\"continue\" and \"keep going\" while he brings them up to date are for his mind", all(s and not n for s, n in o["live"]), str(o["live"]))
    check("\"continue\" is the music's as before, but not after he was cut off", o["music"][0][1] == 1 and o["music"][1][1] == 0 and "ontinue" in o["music"][1][0], str(o["music"]))
    check("\"No, cherry jam\" written without its comma: his mind is told what it may be", '"no, cherry jam please."' in o["no"][0] and '"no, the cherry jam."' in o["no"][1] and "comma" not in o["no"][2], str(o["no"]))
    check("a question whose answer is over is not called unfinished when they cut in on something later", "And the wind?" in o["old"] and "not finished" not in o["old"], str(o["old"]))
    ow = o["owed"]
    check("cut off before he had answered: his mind is told which questions still want their answer, and none once the answer was finished",
          len(ow) == 3 and '"Look up who won the regatta."' in ow[0] and ow[0].rstrip().endswith("What did they sail?]") and "who won the regatta" in ow[1] and "What did they sail?" in ow[1] and "not finished" not in ow[2], str(ow))
    check("...and the music's when music was what they last spoke of", o["paused"] == [1, 2, 0], str(o["paused"]))
    check("cut off, he keeps the thread and knows where he was", "The harbour opens at nine." in o["cut"] and "keep the thread" in o["cut"] and "is that far from here" in o["cut"] and "Don't finish" not in o["cut"], o["cut"][:500])
    check("a word said twice makes no French of an English line, and French is still French", o["lang"] == ["", "fr", "fr"], str(o["lang"]))
    check("two words added while he works are kept, a sound is not", "And sugar" in o["few"] and "Twenty-two" in o["few"] and "uh huh" not in o["few"] and "it is a no" not in o["few"], str(o["few"]))
    check("\"next\" just after his voice is his next step; later it is the next song", o["nextStep"] == [1, 0] and o["nextSong"] == [0, 1] and o["skipBusy"] == 1, str([o["nextStep"], o["nextSong"]]))
    check("a word he told them to say is for his mind, minutes later, softly said or while he is at work; the music's when they last spoke of it", o["told"] == [[1, 0], [1, 0], [1, 0], [0, 1], [1, 0]], str(o["told"]))
    check("\"carry on\" with no overview open is no error", o["next"] is False, str(o["next"]))
