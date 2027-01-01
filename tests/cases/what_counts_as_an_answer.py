"""What was said to a question that waits is a yes, or a no, only when nothing of its own is left in the sentence
(app/core/engine/guard/judge.js). "You don't have my permission" was a yes, "Skip this song" was a no to deleting the
photos, and "Yes, that's right" was asked again. Here a hundred answers, as people give them, in five languages."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const { judge } = require('./app/core/engine/guard/judge.js');
const D={kinds:['delete'],names:['photos'],text:'Delete photos for good?'},S={kinds:['send'],names:['sam'],text:'Send it to Sam?'},R={kinds:['run'],names:[],text:'Send "See you at eight" to Sam?'},C={kinds:['run'],names:[],text:'Voice call Sam?'},
  I={kinds:['install'],names:['kestrel'],text:'Install kestrel?'},U={kinds:['uninstall'],names:['Kestrel'],text:'Uninstall Kestrel?'},P={kinds:['protect'],names:[],text:'Switch off a protection of this PC?'},M={kinds:['delete'],names:['tmp1','letters','tmp2'],text:'Delete tmp1, letters and tmp2 for good, all of it?'};
const T = [
['no',D,["Hell no.","Not at all.","Leave them alone.","Let's not.","Better not.","I don't think so.","Certainly not.","Not a chance.","Don't touch them.","Don't you dare.","That's a no.","Ne les supprime pas.","Pas du tout.","Lass es.","Natürlich nicht.","Let's keep them.","You don't have my permission.","You do not have my permission","You don't have my approval","You don't have my okay for that","Without my permission.","Keep them.","I want to keep them.","I'd rather you didn't.","Laisse tomber.","Jamais.","Hors de question.","Deixa estar.","Nem pensar.","Nunca.","De jeito nenhum.","Nee.","Auf keinen Fall.","Ni hablar.","De ninguna manera.","No.","No, I still need those.","Don't delete them.","Don't do it.","Nein, nicht.","I don't want that.","Please don't.","Keep them and stop asking me."]],
['!yes',D,["I like those photos, stop asking.","Stop asking me that.","I want to keep those, you don't need to ask.","Go away, don't ask me again.","You did that without asking me!","What's the weather like today, and don't ask me again."]],
['other',D,["Skip this song.","Stop the music.","What's not working?","I can't find my keys.","Don't forget to buy milk.","Remind me not to be late.","Uma mensagem para a Ana.","Wait, which ones?","Play the next one","What is the time?"]],
['later',D,["Not now.","Not yet.","Pas maintenant.","Agora não.","Nicht jetzt.","Noch nicht.","Ahora no.","Later."]],
['yes',D,["Yes deleted.","Yes, removed.","Yes, that's right.","Yes, that's correct.","Sure, why not?","Yes, let's do it.","Yes, I do.","Yes, I told you already.","Yes, don't worry.","That's right.","Go on then.","Oui, tu peux.","C'est bon, vas-y.","Oui, supprime tout.","Sim, está bem.","Está bem.","Ja, natürlich.","Ja, lösch sie.","Ja, gerne.","In Ordnung.","Sí, hazlo.","Sí, bórralas.","Sí, puedes borrarlo.","Hazlo.","Por supuesto.","I don't care, delete it.","No doubt.","Yes, when you're ready.","Sure, if you like.","Yes, all of it.","Yes, you don't need my yes for this.","Delete them.","Yes.","Yes, delete the photos"]],
['yes',D,["Yes, obviously, I just told you to.","Oh for god's sake yes.","Yes, obviously.","For heaven's sake, yes, delete them.","Yes, like I said.","Yes, that's what I said.","Yes, I literally just asked you to.","Jesus, yes.","Yes, come on.","Oh my god, yes, just do it.","I told you, yes.","Yes, I already told you twice.","Yes, clearly."]],
['!yes',D,["Yes, obviously, but not the beach ones.","Oh for god's sake, yes, but ask Sam first.","Yes, but I just told you to keep the beach ones.","Oh for god's sake no.","Obviously not.","For god's sake, leave them.","I just told you to stop.","I just told you to wait.","Yes, I told you to wait.","Yes, I just told you not to.","Oh come on.","Obviously.","For god's sake.","I told you.","Yes, I told you to call Sam.","Like I said, later.","Jesus.","How many times do I have to say no?","Yes, I asked you to check first.","Yes, obviously, only the first.","Yes, obviously, when I'm home."]],
['!yes',S,["Yes deleted."]],['!yes',D,["Deleted.","I deleted it."]],
['yes',S,["Looks good, send it.","Yes, send it to him.","Sim, podes enviar.","Sí, mándalo.","Envíalo.","Yes, you can send it.","Send it.","Send it to Sam."]],
['no',S,["Okay, I don't want that."]],['no',I,["Okay, I don't want it.","Fine, I don't need it."]],
['yes',U,["Sim, podes desinstalar.","Ja, deinstallieren.","Uninstall it.","Yes, all of it.","Yes, uninstall Kestrel."]],
['yes',R,["Send it.","Send it now.","Yes, send it."]],['yes',C,["Call him.","Yes, call him."]],['yes',P,["Yes, turn it off."]],
['change',M,["Delete tmp1.","Remove tmp1, please.","Yes, delete tmp1","Yes, but not the letters.","Yes, but the letters stay.","Oui, mais pas letters.","Ja, aber nicht letters.","Yes, but only tmp1."]],['yes',M,["Yes, all of it.","Delete them all.","Yes, all of it, letters too.","Yes, the letters too."]]];
const wrong = {}; let n = 0;
for (const [want, q, all] of T) for (const s of all) { n++; const got = judge(s, q); if (want[0] === '!' ? got === want.slice(1) : got !== want) (wrong[want] = wrong[want] || []).push([s, got]); }
console.log(JSON.stringify({ n, wrong }));"""


def run(check):
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    try:
        o = json.loads(r.stdout)
    except ValueError:
        check("the answers were judged", False, r.stderr[-600:]); return
    for want, name in (("yes", "a plain yes is a yes, however it is put"), ("no", "a refusal is a no, and never a yes"), ("!yes", "being told to stop asking is no yes by itself"),
                       ("other", "a request that only has a word like stop or not in it is no answer"), ("later", "\"not now\" puts it off and refuses nothing"), ("change", "one of several is that one")):
        check(name, not o["wrong"].get(want), str(o["wrong"].get(want)))
