"""19 Dec 2026: what was dictated was typed exactly as heard, every "um" and every word said twice with it. A
setting ("dictationTidy", off unless chosen) tidies it: "light" takes the fillers and the stutters out of each
sentence before it is typed, by rule, at once and with no model; "model" also has the whole text tidied once when
dictation ends, in the way that fits the app it went into, through the path "clean that up" already takes. A text
typed with "type ..." is never touched: those are the words asked for."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const cp = require('child_process');
const typed = [];
cp.execFile = (exe, args, opts, cb) => {
  const verb = args[1];
  if (verb === 'where') return cb(null, 'Notes');
  if (verb === 'type') { typed.push(args[2]); return cb(null, JSON.stringify({ typed: args[2].length, into: 'Outlook', all: true })); }
  cb(null, '');
};
const D = require('./app/core/mind/dictation.js');
const out = { tidy: {} };
for (const t of ['Um, so I think we should, uh, meet on Friday.', 'I I think the the plan is good', 'Uh.', 'hmm', 'The umbrella is in the hall.', 'He had had enough.', 'well you know it is fine',
                 'send it to to Maria and and Tom', 'Er, yes.']) out.tidy[t] = D.tidy(t);
function make(mode) {
  const sent = [], said = [], logged = [], handlers = {};
  const J = { settings: mode ? { dictationTidy: mode } : {}, P: { PY: 'py' }, abilities: { tool: () => 'typetext.py' }, log: () => {}, send: () => {}, say: (t) => said.push(t), save: () => { J.saved = (J.saved || 0) + 1; },
    brain: { logTurn: (r, t) => logged.push(t) }, setThinking: () => {}, sendRequest: (t) => sent.push(t), s: { earState: 'listening' }, isSpeaking: () => false, tellEar: () => {},
    onMessage: (t, f) => { handlers[t] = f; } };
  D(J);
  return { J, sent, said, logged, handlers };
}
const flush = () => new Promise((r) => setTimeout(r, 30));
(async () => {
  for (const mode of ['', 'light', 'model']) {
    typed.length = 0;
    const w = make(mode);
    w.J.dictation.hear('start dictating'); await flush();
    w.J.dictation.hear('Um, so I think we should, uh, meet on Friday.'); await flush();
    w.J.dictation.hear('Uh.'); await flush();
    w.J.dictation.hear('I I will bring the the slides and the budget for the whole of next year.'); await flush();
    w.J.dictation.hear('stop dictating'); await flush();
    out[mode || 'off'] = { typed: typed.slice(), sent: w.sent.slice(), logged: w.logged.slice() };
  }
  typed.length = 0;
  const w = make('light');
  w.J.dictation.hear('type um is not a word'); await flush();
  out.one = typed.slice();
  typed.length = 0;
  const n = make('');
  const name = require('./app/core/engine/settings/paths').assistant();
  n.J.dictation.hear(`${name}, start dictating`); await flush();
  n.J.dictation.hear(`${name} called me yesterday.`); await flush();
  n.J.dictation.hear(`Stop dictating, ${name}.`); await flush();
  n.J.dictation.hear('not typed any more'); await flush();
  out.named = typed.slice(); out.name = name;
  w.handlers.dictationtidy({ value: 'model' }); const a = w.J.settings.dictationTidy;
  w.handlers.dictationtidy({ value: 'everything' }); const b = w.J.settings.dictationTidy;
  w.handlers.dictationtidy({ value: 'off' }); const c = w.J.settings.dictationTidy;
  out.set = [a, b, c === undefined ? 'unset' : c, w.J.saved];
  typed.length = 0;
  const s = make('model');
  s.J.dictation.hear('start dictating'); await flush();
  s.J.dictation.hear('Uh, yes.'); await flush();
  s.J.dictation.hear('stop dictating'); await flush();
  out.short = s.sent.length;
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the dictation module runs", False, (r.stdout + r.stderr)[-400:])
        return
    t = o["tidy"]
    check("the rule takes out the sounds that are no words and what was said twice, and keeps the sentence",
          t["Um, so I think we should, uh, meet on Friday."] == "So I think we should meet on Friday." and t["I I think the the plan is good"] == "I think the plan is good"
          and t["send it to to Maria and and Tom"] == "send it to Maria and Tom" and t["Er, yes."] == "Yes.", str(t))
    check("a sentence that was only such a sound is nothing to type", t["Uh."] == "" and t["hmm"] == "", str([t["Uh."], t["hmm"]]))
    check("words that only look like it are left alone: an umbrella, \"had had\", a sentence with nothing to tidy",
          t["The umbrella is in the hall."] == "The umbrella is in the hall." and t["He had had enough."] == "He had had enough." and t["well you know it is fine"] == "well you know it is fine", str(t))
    off, light, model = o["off"], o["light"], o["model"]
    check("unless it is chosen, dictation types exactly what was heard, and nothing is sent to the mind",
          off["typed"][0] == "Um, so I think we should, uh, meet on Friday." and len(off["typed"]) == 3 and off["sent"] == [], str(off))
    check("\"light\": each sentence is typed tidied, the empty one not at all, and still no model is asked",
          light["typed"] == ["So I think we should meet on Friday.", " I will bring the slides and the budget for the whole of next year."] and light["sent"] == [], str(light))
    m = model["sent"][0] if model["sent"] else ""
    check("\"model\": typed the same way, and when dictation ends the whole text is tidied once, in place, in the way that fits the app",
          model["typed"] == light["typed"] and len(model["sent"]) == 1 and "replace" in m and "Outlook" in m and "by their setting" in m, str(model)[:400])
    check("that request is the app's own: it is not written down as something they said", model["logged"] == [], str(model["logged"]))
    check("a text too short to be worth a model's turn is left as typed", o["short"] == 0, str(o["short"]))
    check("\"type ...\" types the words asked for: nothing is taken out of them", o["one"] == ["Um is not a word"], str(o["one"]))
    check("a dictated sentence that begins with the assistant's name is typed as it was said, and the name before or after an order still works (27 Dec 2026)",
          o["named"] == [f"{o['name']} called me yesterday."] and o["name"].lower() != "assistant", str((o["name"], o["named"])))
    check("Settings sets it to one of its three values and to nothing else", o["set"][:3] == ["model", "model", "unset"] and o["set"][3] == 2, str(o["set"]))
    page, desk = open(os.path.join(ROOT, "app", "features", "screen", "os", "web", "settings.js"), encoding="utf-8").read(), open(os.path.join(ROOT, "app", "core", "engine", "settings", "settingsdesk.js"), encoding="utf-8").read()
    check("and the choice is in Settings, on the brain's screen: three lights, handed on by the desk as they are",
          all(f"choice('dictation', '{v}', '{t}')" in page for v, t in (("off", "As heard"), ("light", "Tidied by rule"), ("model", "By rule, then the model")))
          and "dictation: { kind: 'choice', of: ['off', 'light', 'model']" in desk and "as: (value) => ({ t: 'dictationtidy', value })" in desk, "")
