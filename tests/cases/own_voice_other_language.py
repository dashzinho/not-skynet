"""22 Nov 2026, testing as the user: while Assistant read a French answer aloud, the listener's barge-in check heard his
own voice as garble ("Petita Kikon Video Finale" for "Nvidia a fini...") and logged "barge" again and again. It was
not acted on (in other languages only a cue word, "stop" or the voiceprint can cut him off), but the log said
otherwise, and his three-word French acknowledgement ("Je vérifie.") was taken for English and did duck his voice.
Now his stock lines are heard in their own language, the log shows the verdict acted on, and a new person with no
voiceprint yet is not cut off by his own French."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CODE = r"""
import sys, json
sys.path.insert(0, 'app/core/engine/settings'); sys.path.insert(0, 'app/features/ears')
import listener as L
out = {}
bw = L.BargeWatcher()
out["voice_on"] = bw.voice_on
bw.saying("Je vérifie.")
out["ack_lang"] = bw.lang
bw.saying("Le titre qui compte: Nvidia a fini en baisse après l'ouverture d'une enquête interne sur Jensen Huang.")
out["fr_lang"] = bw.lang
out["fr_garble"] = [bw.acted(bw.verdict(t)[0]) for t in ["Petita Kikon Video Finale", "Video finia abessa per l'ouvertio d'un'occhiere", "Il a fini abes apel ouverti yo, dunok e intern"]]
bw.saying("The S&P 500 is down about three point seven percent this week, and the Nasdaq is worse.")
out["en_lang"] = bw.lang
out["en_cut"] = bw.acted(bw.verdict("Okay, wait, which one did you mean?")[0])
print(json.dumps(out))
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-ownvoice-")
    r = subprocess.run([sys.executable, "-c", CODE], capture_output=True, text=True, cwd=ROOT, encoding="utf-8",
                       env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}, timeout=120)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the barge-in check ran", False, (r.stderr or r.stdout)[-300:]); return
    check("a new person (no voiceprint) is the case tested", o["voice_on"] is False, str(o))
    check("his short French acknowledgement is heard as French", o["ack_lang"] == "fr", str(o))
    check("his own French, misheard, never cuts him off", o["fr_lang"] == "fr" and o["fr_garble"] == [None, None, None], str(o))
    check("a real interruption in English still does", o["en_lang"] == "en" and o["en_cut"] in ("barge", "barge!"), str(o))
    src = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    i = src.index("kind = self.acted(kind)")
    check("the log shows the verdict acted on", src.index('emit("bargecheck"', i) > i, "")
    answered_in_his_language(check)


# 15 Dec 2026, a week of logs: 9 of 14 requests made in French were answered in English. Only the stock lines and the
# voice followed the language he spoke; nothing asked the mind to. A request in another language of his now carries a
# short note, only when the words leave no doubt: a wrong note is worse than none.
LANG_JS = r"""
const path = require('path'), root = process.argv[1];
const facts = require(path.join(root, 'app/core/mind/facts.js')), G = require(path.join(root, 'app/core/engine/settings/languages.js'));
function notes(langs, text, o) {
  const hs = {}, logs = [];
  const J = { on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, log: (m) => logs.push(m), settings: {}, L: {},
    P: { profile: () => (langs ? { languages: langs } : {}), person: () => ({ He: 'He', he: 'he' }) } };
  facts(J, { statfs: null, drives: [] });
  const r = Object.assign({ text, prefix: [] }, o || {});
  hs['request:compose'].forEach((f) => f(r));
  return [r.prefix.join(' '), logs.join(' | ')];
}
const his = ['French', 'Portuguese'];
const out = {
  fr: notes(his, 'Quel temps fait-il demain à Genève'),
  fr2: notes(his, 'Est-ce que tu peux ouvrir mes mails et le calendrier')[0],
  pt: notes(his, 'Podes ver os meus emails e o calendário?')[0],
  en: ['what is the weather in Paris tomorrow', 'open my mail and the calendar please', 'yes'].map((t) => notes(his, t)[0]),
  notHis: notes(his, 'Puedes ver el correo y la agenda')[0],            // (Spanish from the television)
  short: ['oui merci bien', 'je vérifie'].map((t) => notes(his, t)[0]),
  title: ['play la vie en rose', 'can you play je ne sais pas for me', 'what does je ne sais quoi mean'].map((t) => notes(his, t)[0]),
  quiet: notes(his, 'Quel temps fait-il demain à Genève', { quiet: true })[0],
  app: notes(his, '[He cut you off while you were saying: "x". Respond to what he said: quel temps fait-il demain à Genève]')[0],
  none: notes(null, 'Quel temps fait-il demain à Genève')[0],
  sure: typeof G.sure === 'function' ? ['Quel temps fait-il demain à Genève', 'play la vie en rose', 'open spotify'].map(G.sure) : null,
};
console.log(JSON.stringify(out));
"""


def answered_in_his_language(check):
    r = subprocess.run(["node", "-e", LANG_JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the language note ran", False, (r.stderr or r.stdout)[-300:]); return
    check("asked in French, the mind is asked to answer in French", o["fr"][0] == "[He said this in French: answer in French.]" and o["fr2"] == o["fr"][0], str([o["fr"], o["fr2"]]))
    check("...and it is logged without his words", "asked for the answer in his language (fr, " in o["fr"][1] and "Genève" not in o["fr"][1], o["fr"][1])
    check("asked in Portuguese, in Portuguese", o["pt"] == "[He said this in Portuguese: answer in Portuguese.]", o["pt"])
    check("never for English", o["en"] == ["", "", ""], str(o["en"]))
    check("never for a language that is not one of his (the television)", o["notHis"] == "", o["notHis"])
    check("never on a few words, or an English request with a French title in it", o["short"] == ["", ""] and o["title"] == ["", "", ""], str([o["short"], o["title"]]))
    check("never for a routine's request or a note of the app's", o["quiet"] == "" and o["app"] == "", str([o["quiet"], o["app"]]))
    check("with no languages in his profile, nothing", o["none"] == "", o["none"])
    check("the detector says nothing when in doubt", o["sure"] == ["fr", "", ""], str(o["sure"]))
