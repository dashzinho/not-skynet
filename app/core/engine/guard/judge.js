'use strict';
// What was said to the question that waits (engine/guard/asks.js), judged once, here, and by nothing else.
// What an answer to ONE known question means: yes | no | change | later | unsure | other. By patterns alone, and by one
// rule both ways: it is a yes, or a no, when nothing is left over once the agreement (or the refusal), the act by name and the
// filler words are taken out. Whatever says something of its own is no answer but a request: other.
const W = (s, f = 'giu') => new RegExp(`(?<![\\p{L}\\p{N}'])(?:${s})(?![\\p{L}\\p{N}'])`, f);
const AGREE = "yes|yeah|yep|yup|yea|sure thing|sure|ok|okay|go (?:right )?ahead|go for it|go on then|proceed|(?:just |let's )?do it|do (?:that|this|both|them|all of (?:it|them)|(?:it|them) (?:both|all))|please do(?! not)|run it|confirm(?:ed)?|correct|absolutely|definitely|of course|fine|it's (?:ok|okay|fine)|(?:it|that) is (?:ok|okay|fine|a yes)|that's (?:ok|okay|fine|right|correct|a yes)|alright|all right|(?:sounds|looks) good|that works|works for me|approved|i approve|i agree|i do(?=\\W*$)|i confirm(?:ed)?|i allow (?:it|you|that)|permission granted|you (?:can|may)|feel free|you(?:'ve| have)? (?:got )?my (?:permission|approval|yes|ok|okay|authori[sz]ation|consent)|mhm+|mm-?hm+|uh[- ]?huh|i(?:'m| am) sure|i (?:already |just )?said yes|exactly"
  + "|sim|claro|pode|podes|força|com certeza|(?:está|tá) (?:bem|bom)|oui|ouais|vas-?y|allez-?y|tu peux|c'est bon|d'accord|bien sûr|s[ií]|vale|dale|adelante|hazlo|por supuesto|está bien|puedes|ja|genau|klar|natürlich|gerne?|in ordnung|passt|du (?:darfst|kannst)|mach (?:das|es)|certo|va bene";
const REFUSE = "no|none|neither|nope|nah|don't|do not|not|never|cancel|stop|wait|hold on|hang on|leave (?:it|them|that|those)|keep(?:ing)? (?:it|them|that|those|these)|(?:it|that|they)(?:'s|'re| is| are)? stay(?:s|ing)?|forget it|abort|skip|scrap|can't|cannot|won't|shouldn't|isn't|ain't"
  + "|não|nao|nunca|espera|deixa estar|nem pensar|de jeito nenhum|non|pas|jamais|attends|annule|arrête|laisse tomber|hors de question|nein|nee|nicht|nie|niemals|warte|lass|auf keinen fall|ni hablar|de ninguna manera|déjalo";
// a refusal that needs nothing more than itself, whatever else stands in a short sentence
const NEVER = "(?:want|need|like) to keep (?:it|them|that|those|these)|i(?: would|'d) rather (?:you didn't|you don't|not)|rather not";
const NOT_YET = "not (?:now|yet|right now|today)|(?:agora|ainda) não|pas (?:maintenant|encore)|(?:nicht jetzt|noch nicht|jetzt nicht)|(?:ahora|todavía) no";
const LATER = "later|tomorrow|tonight|another time|some other time|in (?:an?|\\d+|five|ten|twenty|thirty) (?:hour|minute|min)s?|depois|amanhã|plus tard|demain|sp[aä]ter|morgen|luego|mañana";
const CHANGE = "but|only|just the|except|instead|first|without|change|apart from|keep the|if|unless|when|once|after|mas|só|mais|seulement|sauf|aber|nur|wenn|pero|solo|se";
// a refusal that is the whole sentence
const WHOLE = "(?:hell|god|oh|that's a|it's a|that is a) (?:hard |clear )?no|no way|(?:certainly|definitely|absolutely|better|probably|rather|natürlich|sicher|surtout|claro que|mejor|melhor) (?:not|nicht|pas|não|no)|not at all|not a chance|let's not|(?:let's |please )?(?:keep|leave|don't touch) (?:it|them|that|those|these)(?: alone| be| there)?|don't you dare|i don't (?:think so|agree|want to)|pas du tout|ne (?:le|la|les) \\p{L}+ (?:pas|surtout pas)|lass (?:es|sie|das)(?: sein)?";
const DOUBT = "maybe|perhaps|i think|i guess|i suppose|whatever|i heard|yeah right|yeah, right(?=\\W*$)|hmm+|talvez|peut-être|vielleicht";
const FILL = "all of (?:it|them|those)|them all|it all|for me|by all means|thank you|i (?:(?:already|just|literally) )*(?:told|asked) you(?: (?:to|so|that|already|twice))*|(?:that's )?(?:what|like|as) i (?:(?:already|just) )?(?:said|asked|told you)|for (?:god|goodness|heaven|christ|pete)(?:'?s)? sake|(?:my |good )?(?:god|lord|goodness)|jesus|christ|obviously|clearly|duh|come on|for that|por favor|s'il te plaît|uh+|um+|er+|ah+|oh|a|eh|hey|and|so(?=\\W+\\p{L})|well|look|listen|please|now|really|just|then|both|all|too|yourself|sir|honestly|literally|like|good|right|perfect|whole|entire|everything|i say|i said|thanks|also|even|including|as well|bitte|danke|merci|obrigad[oa]|gracias|already";
const VERBS = {
  delete: 'delete|remove|erase|bin|get rid of|apagar?|eliminar?|supprimer?|efface|l[oö]sch(?:e|en)?|borrar?(?:l[oa]s?)?', uninstall: 'uninstall|remove|get rid of|désinstaller?|desinstalar?|deinstallier(?:e|en)?', install: 'install|installer?|instalar?|installier(?:e|en)?',
  send: 'send|forward|enviar?|envoie|envoyer|env[ií]a|mandar?|schick(?:e|en)?', pay: 'buy|pay|order|book|compra|achète|kauf(?:e|en)?', sell: 'sell', run: 'run', publish: 'push|publish|post', protect: 'disable|turn off|switch off' };
// a verb with its "it" in it
const JOINED = { delete: '(?:b[oó]rra|elim[ií]na|ap[aá]ga)r?-?l?[oa]s?(?<=[oa]s?)(?<=l[oa]s?|-[oa]s?)', send: '(?:env[ií]a|m[aá]nda)r?-?(?:l[oa]s?|(?<=-)[oa]s?)', protect: '(?:turn|switch) (?:it|that|them) off' };
const NEEDLESS = /(?:(?:you|we|there's)\s+)?(?:(?:really|literally|honestly|just)\s+)*(?:(?:don't|do not)\s+(?:(?:even|really|always)\s+)*(?:need(?:\s+to\s+(?:ask|wait for|have|get))?|have\s+to\s+(?:ask|wait for|get))|no\s+need\s+(?:to\s+(?:ask|wait for|get)|for)|(?:don't|do not|never|stop)\s+ask(?:ing)?|without(?:\s+asking)?)(?:\s+(?:me|again|every time|each time|any ?more|first))*(?:\s+(?:for|about))?(?:\s+(?:my|a|the|any)\s+(?:safety\s+(?:check|catch)|yes|permission|approval|ok|okay|confirmation|authori[sz]ation|go[- ]ahead))?(?:\s+(?:for|about|on)\s+(?:this|that|it|these|those))?/giu;
const NO_ASKING = /ask|safety|yes|permission|approval|ok|confirmation|authori|ahead/;
// "I said yes to Robin": an invitation they accepted, and no yes to this question. ("I said yes to it" is one)
const TO_ANOTHER = /(?<=(?<![\p{L}'])sa(?:id|y|ying) )(?:yes|yeah|yep|ok|okay)(?= to (?!(?:it|that|this|them|both|you)(?! \p{L})))/gu;
const DENIED = /(?:don't|do not|haven't got|never had) (?:have |got )?my (?:permission|approval|yes|ok|okay|consent|authori[sz]ation)|^\W*(?:not )?without my (?:permission|approval|yes|ok|okay|consent)/u;
// "the choir's fine", "letters okay": said of a thing by its name that is as often to stay as to go. It is no yes to anything
// (a name that is a word of any answer, the "all" of "All hands", is left out: "yes, all good")
const fineAs = (names) => W(`(?:${names.split('|').filter((x) => !W(`^(?:${FILL}|${AGREE})$`, 'iu').test(x)).join('|') || '(?!)'})(?:(?:'s| is| are| sounds?| looks?| works?)? (?:still )?(?:ok|okay|fine|good|great|alright|all right|sure)| works? for me)(?: (?:with|about|by) (?:it|that|this))?`, 'iu');
const esc = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim().split(' ').filter((x) => x.length > 1 && !/^(?:with|and|for|the)$/.test(x)).join('|');
const wordsOf = (s) => String(s).match(/[\p{L}\p{N}']+/gu) || [];
const unquoted = (s) => String(s || '').replace(/["\u201c][^"\u201d]*["\u201d]/g, ' ').toLowerCase();
// the verbs the act goes by; an app's own question says its own ("Voice call Sam?")
function verbsOf(q) {
  const own = (q.kinds || []).includes('run') ? wordsOf(unquoted(q.text)).slice(0, 2) : [];
  const like = own.slice(0, 1).flatMap((w) => Object.keys(VERBS).filter((k) => W(VERBS[k], 'iu').test(w)));
  const kinds = [...new Set([...(q.kinds || []), ...like])];
  return { v: [...kinds.map((k) => VERBS[k]), ...own.filter((w) => /^[\p{L}]{3,}$/u.test(w) && !/^(?:the|and|this|that)$/.test(w))].filter(Boolean).join('|'), joined: kinds.map((k) => JOINED[k]).filter(Boolean).join('|') };
}
function judge(said, q = {}) {
  let t = String(said || '').replace(/[’`]/g, "'").replace(/\s+/g, ' ').trim().toLowerCase().replace(TO_ANOTHER, 'so');
  if (DENIED.test(t)) return 'no';
  t = t.replace(W("(?:sure,? )?why not\\?*"), ' ok ').replace(/ ok \?/, ' ok ');
  const asks = /\?/.test(t) && !/^\W*(?:assistant)?\W*(?:yes|yeah|yep|ok|okay)\W*\?\W*$/.test(t);
  t = t.replace(W(q.name || 'assistant'), ' ').replace(W("no (?:problem|worries|doubt)|pas de problème|sem problemas?|kein problem|claro que s(?:im|í|i)"), ' ok ');
  t = t.replace(W("don't worry(?: about (?:it|that))?|i (?:don't|do not) (?:care|mind)"), ' ').replace(W("(?:when|whenever|if) (?:you're ready|you(?:'d)? (?:like|want|wish)|you can)"), ' ');
  let waived = false;
  const weary = /\b(?:don't|do not|never|stop) ask(?:ing)? me to\b/.test(t);      // ("yeah, don't ask me to delete it": tired of it, and no yes)
  t = t.replace(NEEDLESS, (m) => { if (!NO_ASKING.test(m)) return m; if (/need|have to/.test(m)) waived = true; return ' '; });
  t = t.replace(/[,.;\s]+(?:but|and)\s+(?:you should (?:just )?(?:send|do it))?\W*$/, '');            // (what the words above leave hanging)
  t = t.replace(/^(\W*(?:and |so )?(?:yes|yeah|yep|go ahead)\W+(?:please )?(?:send it|send|do it|go ahead))\W+(?:and )?no\W*$/, '$1');     // "now" heard as "no"
  t = t.replace(/^(\W*(?:yes|yeah|yep)\W+(?:please )?)(delet|remov|eras)ed\W*$/, '$1$2e it');      // "yes, delete it" heard as "yes deleted"
  t = t.replace(/[,.;]?\s+(?:but|and)\s+why\s+(?:can't|can|couldn't|didn't|did|do|don't|doesn't|does)\b[^?]*\?\s*$/, '');      // a yes, then a grumble
  // (a deletion, and nothing that costs or goes out: the same yes with a sound before it, both of them by number, or said with some heat)
  if ((q.kinds || []).every((k) => k === 'delete')) t = t.replace(/^\W*mm+\W+(?=(?:yes|yeah|yep|yup|sure|that'?s)\b)/, '').replace(W('both of (?:them|those|these|it)'), 'both').replace(W('i (?:(?:already|just|literally|clearly|did|have|do) )*sa(?:id|y) yes'), 'i said yes').replace(/(?<=\p{L}\W+)go on\W*$/u, '');
  const has = (s) => W(s, 'iu').test(t), names = (q.names || []).map(esc).filter(Boolean).join('|');
  if (!/\p{L}/u.test(t)) return waived ? 'yes' : 'unsure';
  // What is said of a thing beside the yes: "Yes, delete it, Robin's fine with that". The yes has to stand without it, and to say the act
  // itself (to several: that it is all of them), or "the lunch is fine, yeah" would be one.
  const without = names ? t.replace(fineAs(names), ',') : t;
  const fine = without !== t && !(W((q.names || []).length > 1 ? 'both|all of (?:it|them)|them all|everything' : `go ahead|do it|(?:${verbsOf(q).v || '(?!)'}) (?:it|them|that|the)`, 'iu').test(without) && judge(without, q) === 'yes');
  if (without !== t && !fine) t = t.replace(W(`(${names})'s`), '$1');
  if (names) t = t.replace(W(`(${names})'s(?=\\W*$|[,.;:!]|\\s+(?:ones?|yes|yeah|yep|too|please|and|now|then|${names})(?![\\p{L}']))`), '$1');      // ("bin Robin's", and not "Robin's fine")
  const agree = has(AGREE), { v, joined } = verbsOf(q);
  // the act by its own verb ("uninstall it"): with "it" or its name behind it, and nothing before it that turns it round
  const act = v ? W(`(?:${v})(?:[ -](?:it|them|that|this|those|him|her|les?|la|lo|los|las|es|sie|das|isso|isto|tudo|tout|todo|alles|both|all(?: of (?:it|them))?|everything${names ? `|(?:the )?(?:${names})(?: (?:${names}))*` : ''}))${joined ? `|${joined}` : ''}`, 'giu') : null;
  // "yes, delete it, I don't need it any more": why, and no refusal
  const plain = t.replace(/(?:[,.;]|\s(?:because|cause|since))\s*(?:i|we)(?:'m| am|'re| are)?\s+(?:don't|do not|never|not|won't|no longer)(?:\s+(?:even|really|gonna|going to|ever))*\s+(?:need|needing|use|using|play|playing|want|wanting)(?:\s+(?:it|them|that|this|those|any ?more|any ?ways?|either|at all))*\W*$/u, '');
  const gone = (q.kinds || []).every((k) => k === 'delete' || k === 'uninstall');
  if (plain !== t && !gone) return act && t.search(act) >= 0 ? 'unsure' : 'no';                         // ("okay, I don't want it" to an install)
  if (plain !== t && (W(AGREE, 'iu').test(plain) || (act && plain.search(act) >= 0))) t = plain;
  const acts = !!act && t.search(act) >= 0;
  if (/^\W*(?:please|go|go on)\W*$/.test(t)) return 'yes';
  // ("Yes, go on." to "Delete it for good?" was "I didn't catch that"; with more behind it, "go on with the story", it is not looked at here)
  if (/^\W*(?:(?:yes|yeah|yep|yup|sure|ok|okay|alright|fine)\W+)+(?:please\W+)?(?:go|carry) on(?:\W+(?:then|please|and do (?:it|that)))*\W*$/.test(t)) return 'yes';
  if (/^\W*(?:para|pára)\W*$/.test(t)) return 'no';
  if (/^\W*(?:(?:it|that)'s|(?:it|that) is) (?:ok|okay|fine|alright)\W+(?:thanks|thank you)\W*$/.test(t) || /^\W*(?:just )?do it (?:yourself|myself)\W*$/.test(t)) return 'unsure';          // (as often a polite no)
  if (W(`^\\W*(?:(?:no|não|non|nein)\\W+)?(?:${NOT_YET})(?:\\W+(?:please|thanks))?\\W*$`, 'iu').test(t)) return 'later';
  // what the answer is made of, without what `also` names: is anything left that is a matter of its own?
  const left = (also) => {
    let rest = t; if (act) rest = rest.replace(act, ' ');
    if (v) rest = rest.replace(W(`(?:and )?(?:${v})(?=\\W*$)`), ' ');                                     // ("yes, you can uninstall.")
    rest = rest.replace(W(also), ' ').replace(W(FILL), ' '); if (names) rest = rest.replace(W(names), ' ');
    return wordsOf(rest);
  };
  // "yes, but not yet", "yes, but don't send it", "yes, but ask Sam first": no change of the thing but none of it for now
  const but = agree || acts ? /(?<![\p{L}'])(?:but|only|just|except|mas|mais|aber|pero)(?![\p{L}'])([\s\S]*)$/u.exec(t) : null, which = names && (q.names || []).length > 1 && W(names, 'iu').test(t);
  if (but && /^\W*no\W*$/.test(but[1])) return 'no';
  if (!which && ((but && /^\W*(?:please\W+)?(?:don't|do not|not (?:now|yet|today|right now|before|until)|never|wait|hold|hang|stop|no\b)/.test(but[1]))
    || ((agree || acts) && (W('once|after|when|until|if|unless|wait|não agora|pas maintenant|nicht jetzt|ainda não|pas encore|noch nicht', 'iu').test(t) || /\b(?:ask|read|check|show|tell|let me)\b[^,.;]*\bfirst\b|\bfirst\b[^,.;]*\b(?:ask|read|check|show|tell|let me)\b/.test(t)) && !/^\W*(?:(?:no|hm+|oh|uh+|um+|well|actually|sorry|hold on|hang on)\W+)*wait\b|\b(?:yes|yeah|yep)\W*$/.test(t)))) return 'later';
  const short = wordsOf(t).length;
  if (W(`^\\W*(?:(?:oh|uh+|um+|well|no|nein|non|não)\\W+)*(?:${WHOLE})(?:\\W+(?:please|thanks|thank you))?\\W*$`, 'iu').test(t)) return 'no';
  if (short <= 5 && W(`^\\W*(?:please )?(?:don't|do not|never) (?:do|${v || 'do'})`, 'iu').test(t) && !/\?/.test(t)) return 'no';
  if (W(NEVER, 'iu').test(t) && short <= 10) return 'no';
  if (has(REFUSE)) {
    if (/^\W*(?:no|wait)\b[\s,.]*(?:no\b[\s,.]*|wait\b[\s,.]*)*(?:actually\b[\s,.]*)?(?:yes|yeah|yep)\b/.test(t) && !W(REFUSE, 'iu').test(t.replace(/^\W*(?:(?:no|wait|actually)\b[\s,.]*)+/, ''))) return 'yes';
    if ((agree || which) && has(CHANGE) && (which || t.search(W(AGREE, 'iu')) < t.search(W(REFUSE, 'iu')))) return 'change';
    if (/^\W*no\b/.test(t) && acts && !new RegExp(`(?:don't|do not|not|never)\\W+(?:\\p{L}+\\W+){0,2}(?:${v})`, 'u').test(t)) return 'unsure';
    if (agree) return /\b(?:no|don't|do not|stop|wait|cancel|forget it|not)\b[^\p{L}]*$/u.test(t) || /\babsolutely not\b/.test(t) ? 'no' : 'unsure';
    if (which && !acts && has('just')) return 'other';                       // ("not the letters, just the lamps")
    if (!left(`${REFUSE}|${LATER}|i|want|do|you|to|it|that|this|them|those|the|with|delete|remove|send|run|files?|folders?|need`).length) return 'no';
    if (short <= 7 && /^\W*(?:(?:oh|uh+|um+|well|hey)\W+)*(?:no|nope|nah|não|nao|non|nein|nee|never|nunca|jamais)(?![\p{L}'])/u.test(t)) return 'no';        // ("no, I still need that")
    return new RegExp(`(?<![\\p{L}'])(?:don't|do not|not|never)\\W+(?:\\p{L}+\\W+)?(?:${v ? `${v}|` : ''}(?:do|want) (?:it|that|this|them|those|you to))(?![\\p{L}'])`, 'u').test(t) && !/\?/.test(t) ? 'no' : 'other';
  }
  if (!agree && !acts) return has(LATER) && short <= 5 && !left(`${LATER}|maybe|ask|me|again|it|that|this`).length ? 'later' : 'other';
  const over = left(AGREE);
  if (fine || weary) return 'unsure';
  if (asks && !acts && over.length >= 3) return 'other';
  if (asks || has(DOUBT)) return 'unsure';
  if (has(LATER)) return W(LATER, 'iu').test(unquoted(q.text)) ? 'unsure' : 'later';                      // ("yes, tomorrow's one", asked of an entry of tomorrow)
  // naming one of several, with a yes or by the act itself, is less than was asked
  const whole = agree && !has(CHANGE) && W('all of (?:it|them)|everything|them all|too|also|even|including|as well|aussi|auch|também|también', 'iu').test(t);      // ("yes, the letters too")
  if ((q.names || []).length > 1 && !whole) {
    const w = (n) => n.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [], all = q.names.map(w), heard = new Set(w(t));
    const own = all.map((x, i) => x.filter((y) => all.every((z, j) => j === i || !z.includes(y))));
    const hit = own.filter((x) => x.some((y) => heard.has(y))).length;
    if (hit && hit < all.length) return 'change';
  }
  if (has(CHANGE)) return agree ? 'change' : 'unsure';
  // words of the question itself are no new matter ("yes, delete the Diablo 4 folders")
  const asked = new Set(wordsOf(unquoted(q.text)).concat('the', 'to', 'folder', 'folders', 'file', 'files', 'message', 'them', 'it', 'that', 'this', 'him', 'her'));
  // ("yes, the lunch": of an entry it may as well be that they are going. The mind knows)
  if (q.entry && names && !acts && W(names, 'iu').test(t)) return 'unsure';
  if (!over.length || ((agree || acts) && over.every((x) => asked.has(x)))) return 'yes';
  return over.length >= 3 && !/^\W*(?:(?:uh+|um+|ah+|oh|and|so|well)\W+)*(?:yes|yeah|yep|yup|sure|sim|oui|s[ií]|ja|no)(?![\p{L}])/u.test(t) ? 'other' : 'unsure';
}
// Entries of the calendar ("Delete ... from your calendar?"), answered in words of their own: the mind understands those, and its step is the
// yes when it is for an entry that is left open here, in that turn alone (consent.py, given). Left out is only what the words plainly take
// away: whatever they refuse, or say is fine, by its name; all of it, when they refuse with no name, doubt it, ask, or hang it on something;
// and what is not named where something else is. -> [which entries], or null when they speak of another entry of the calendar, or say
// nothing of this one ("tell Clara I love it" has an "it" too: to be an answer it is what the sentence is about, "that one can go").
const REMOVES = '(?:delete|remove|erase|bin|ditch|dump|clear|lose|chuck|toss)\\s+(?:it|them|that|this|those|these|both|all|the|my)|get (?:rid|shot) of|(?:take|get|throw|chuck|toss|kick|knock|strike|cross)(?:\\s+[\\p{L}\\p{N}\']+){1,5}\\s+(?:off|out|away)';
const HANGS = `if|unless|until|till|when|whenever|once|after|before|instead|first|ask|check|let me|should i|not sure|don't know|${LATER}|${DOUBT.replace('|hmm+', '')}`;
// (to another day; but why it goes where they say the act as well: "it's been postponed, take it out")
const MOVES = '(?:mov|chang|postpon)(?:e[ds]?|ing)';
// ("I'm not going", "Clara can't make it": why it may go, and no refusal)
const WHY_NOT = /(?<![\p{L}'])(?:(?:i|we|he|she|they|it|that)(?:'\p{L}+)? (?:don't|do not|didn't|not|never|no)|can't|cannot|won't|isn't)(?![\p{L}'])/gu;
function leaves(said, names, agenda, text = '') {
  const words = (n) => esc(n).split('|').filter((x) => x.length > 2), all = names.map(words), own = all.map((x, i) => x.filter((w) => all.every((y, k) => k === i || !y.includes(w))));
  let others = []; try { others = JSON.parse(require('fs').readFileSync(agenda, 'utf8')).events.map((e) => String(e.title || '')).filter((n) => !names.includes(n)).map((n) => words(n).filter((w) => w.length > 3 && !W(`^(?:${FILL}|${AGREE}|${VERBS.delete})$`, 'iu').test(w))); } catch {}
  let t = String(said || '').replace(/[\u2019`]/g, "'").replace(/\s+/g, ' ').trim().toLowerCase().replace(NEEDLESS, (m) => (NO_ASKING.test(m) ? ' ' : m));
  const any = all.flat().join('|') || '(?!)', day = (unquoted(text).match(W(LATER)) || ['(?!)']).join('|');
  t = t.replace(W(`(?<=(?:ones?|${any})(?:'s)? )(?:${day})`), '');                  // ("the lunch tomorrow", asked of tomorrow's: which one, and not when)
  t = t.replace(/\b(?:the (first|second|third|last)(?: one)?|(first|second|third|last) one)\b/g, (m, a, b) => (all.flat().includes(a || b) ? [m] : own[(a || b) === 'last' ? own.length - 1 : ['first', 'second', 'third'].indexOf(a || b)] || [m]).join(' '));      // (by its place in the question)
  t = t.replace(/(?<=\b(?:all|both|everything) )but\b|\b(?:except(?: for)?|apart from)\b/g, ', not');
  const parts = t.split(/[,.;:!\u2013\u2014]+|\s(?:but|and|then|so)(?=\s)/).filter((x) => /\p{L}/u.test(x)), many = (x, c) => x.filter((w) => W(`${w}(?:'s)?`, 'iu').test(c)).length;
  const free = t.replace(W(`(?:(?:the|my|${any})[ -]+)+(?:${any})`), 'it');           // (the "check" of a lamp check is its name)
  if (/\?/.test(t) || DENIED.test(t) || W(HANGS, 'iu').test(free) || (W(MOVES, 'iu').test(free) && !W(REMOVES, 'iu').test(free)) || (t.search(TO_ANOTHER) >= 0 && !(parts.length === 1 && own.some((x) => many(x, t))))) return [];
  const named = new Set(), kept = new Set(), fine = new Set(), rest = '(?:others?|rest)(?: ones?)?', it = 'it|that|this|they|those|these'; let other = '', no = false, foreign = false;
  for (const c of parts) {
    const most = Math.max(0, ...all.map((x) => many(x, c)));
    if (others.some((x) => many(x, c) > most)) { foreign = true; continue; }          // ("band practice", asked about the choir practice)
    const its = own.flatMap((x, i) => (many(x, c) || W('both|all|everything', 'iu').test(c) ? [i] : [])), them = W(rest, 'iu').test(c);
    const bare = c.replace(W(`(?:(?:the|my|that|this) )?(?:${any}|${rest}|both)(?:'s)?(?: (?:with|ones?|${any}))*`), 'it');
    const refused = ['no', 'later'].includes(judge(bare, { kinds: ['delete'] })) || W(`${REFUSE}|still`, 'iu').test(bare.replace(WHY_NOT, ' ')), good = !refused && fineAs(`${any}|${rest}`).test(c);
    if (them) other = refused || good ? 'kept' : 'named';
    for (const i of its) (refused ? kept : good ? fine : named).add(i);
    if (refused && !its.length && !them) { no = true; named.clear(); }              // (what stood before a "no, wait" is taken back by it)
  }
  for (const i of fine) if (!named.has(i)) kept.add(i);                            // ("the lunch is fine" says it is to go as little as "yes, lunch sounds good" does)
  if (!named.size && !kept.size && !other && (foreign || !(W(AGREE, 'iu').test(t) || (W(REMOVES, 'iu').test(t) && W(`${it}|them|both`, 'iu').test(t)) || parts.some((c) => W(`^\\W*(?:${it})`, 'iu').test(c))))) return null;
  if (other === 'named') return own.flatMap((x, i) => (own.length < 2 || named.has(i) || kept.has(i) ? [] : [i]));
  return own.flatMap((x, i) => (kept.has(i) || ((no || other || foreign || named.size) && !named.has(i)) ? [] : [i]));
}
// Does he offer to take this very thing out, in a question of his own? ("Shall I delete it?")
const offersIt = (s, q) => W(REMOVES, 'iu').test(s) && W(`it|that|${(q.names || []).map(esc).filter(Boolean).join('|') || '(?!)'}`, 'iu').test(s);
module.exports = { judge, leaves, offersIt };
