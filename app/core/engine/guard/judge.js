'use strict';
// What was said to the question that waits (engine/guard/asks.js), judged once, here, and by nothing else.
// What an answer to ONE known question means: yes | no | change | later | unsure | other. By patterns alone, and by one
// rule both ways: it is a yes, or a no, when nothing is left over once the agreement (or the refusal), the act by name and the
// filler words are taken out. Whatever says something of its own is no answer but a request: other.
const W = (s, f = 'giu') => new RegExp(`(?<![\\p{L}\\p{N}'])(?:${s})(?![\\p{L}\\p{N}'])`, f);
const AGREE = "yes|yeah|yep|yup|yea|sure thing|sure|ok|okay|go (?:right )?ahead|go for it|go on then|proceed|(?:just |let's )?do it|do (?:that|this|both|them|all of (?:it|them)|(?:it|them) (?:both|all))|please do(?! not)|run it|confirm(?:ed)?|correct|absolutely|definitely|of course|fine|it's (?:ok|okay|fine)|(?:it|that) is (?:ok|okay|fine|a yes)|that's (?:ok|okay|fine|right|correct|a yes)|alright|all right|(?:sounds|looks) good|that works|works for me|approved|i approve|i agree|i do(?=\\W*$)|i confirm(?:ed)?|i allow (?:it|you|that)|permission granted|you (?:can|may)|feel free|you(?:'ve| have)? (?:got )?my (?:permission|approval|yes|ok|okay|authori[sz]ation|consent)|mhm+|mm-?hm+|uh[- ]?huh|i(?:'m| am) sure|i (?:already |just )?said yes|exactly"
  + "|sim|claro|pode|podes|força|com certeza|(?:está|tá) (?:bem|bom)|oui|ouais|vas-?y|allez-?y|tu peux|c'est bon|d'accord|bien sûr|s[ií]|vale|dale|adelante|hazlo|por supuesto|está bien|puedes|ja|genau|klar|natürlich|gerne?|in ordnung|passt|du (?:darfst|kannst)|mach (?:das|es)|certo|va bene";
const REFUSE = "no|nope|nah|don't|do not|not|never|cancel|stop|wait|hold on|hang on|leave (?:it|them|that|those)|keep (?:it|them|that|those|these)|forget it|abort|skip|scrap|can't|cannot|won't|shouldn't|isn't|ain't"
  + "|não|nao|nunca|espera|deixa estar|nem pensar|de jeito nenhum|non|pas|jamais|attends|annule|arrête|laisse tomber|hors de question|nein|nee|nicht|nie|niemals|warte|lass|auf keinen fall|ni hablar|de ninguna manera|déjalo";
// a refusal that needs nothing more than itself, whatever else stands in a short sentence
const NEVER = "(?:want|need|like) to keep (?:it|them|that|those|these)|i(?: would|'d) rather (?:you didn't|you don't|not)|rather not";
const NOT_YET = "not (?:now|yet|right now|today)|(?:agora|ainda) não|pas (?:maintenant|encore)|(?:nicht jetzt|noch nicht|jetzt nicht)|(?:ahora|todavía) no";
const LATER = "later|tomorrow|tonight|another time|some other time|in (?:an?|\\d+|five|ten|twenty|thirty) (?:hour|minute|min)s?|depois|amanhã|plus tard|demain|sp[aä]ter|morgen|luego|mañana";
const CHANGE = "but|only|just the|except|instead|first|without|change|apart from|keep the|if|unless|when|once|after|mas|só|mais|seulement|sauf|aber|nur|wenn|pero|solo|se";
// a refusal that is the whole sentence
const WHOLE = "(?:hell|god|oh|that's a|it's a|that is a) (?:hard |clear )?no|no way|(?:certainly|definitely|absolutely|better|probably|rather|natürlich|sicher|surtout|claro que|mejor|melhor) (?:not|nicht|pas|não|no)|not at all|not a chance|let's not|(?:let's |please )?(?:keep|leave|don't touch) (?:it|them|that|those|these)(?: alone| be| there)?|don't you dare|i don't (?:think so|agree|want to)|pas du tout|ne (?:le|la|les) \\p{L}+ (?:pas|surtout pas)|lass (?:es|sie|das)(?: sein)?";
const DOUBT = "maybe|perhaps|i think|i guess|i suppose|whatever|i heard|yeah right|hmm+|talvez|peut-être|vielleicht";
const FILL = "all of (?:it|them|those)|them all|it all|for me|by all means|thank you|i (?:already )?told you(?: already)?|for that|por favor|s'il te plaît|uh+|um+|er+|ah+|oh|a|eh|hey|and|so(?=\\W+\\p{L})|well|look|listen|please|now|really|just|then|both|all|too|yourself|sir|honestly|literally|like|good|right|perfect|whole|entire|everything|i say|i said|thanks|also|even|including|as well|bitte|danke|merci|obrigad[oa]|gracias|already";
const VERBS = {
  delete: 'delete|remove|erase|get rid of|apagar?|eliminar?|supprimer?|efface|l[oö]sch(?:e|en)?|borrar?(?:l[oa]s?)?', uninstall: 'uninstall|remove|get rid of|désinstaller?|desinstalar?|deinstallier(?:e|en)?', install: 'install|installer?|instalar?|installier(?:e|en)?',
  send: 'send|forward|enviar?|envoie|envoyer|env[ií]a|mandar?|schick(?:e|en)?', pay: 'buy|pay|order|book|compra|achète|kauf(?:e|en)?', sell: 'sell', run: 'run', publish: 'push|publish|post', protect: 'disable|turn off|switch off' };
// a verb with its "it" in it
const JOINED = { delete: '(?:b[oó]rra|elim[ií]na|ap[aá]ga)r?-?l?[oa]s?(?<=[oa]s?)(?<=l[oa]s?|-[oa]s?)', send: '(?:env[ií]a|m[aá]nda)r?-?(?:l[oa]s?|(?<=-)[oa]s?)', protect: '(?:turn|switch) (?:it|that|them) off' };
const NEEDLESS = /(?:(?:you|we|there's)\s+)?(?:(?:really|literally|honestly|just)\s+)*(?:(?:don't|do not)\s+(?:(?:even|really|always)\s+)*(?:need(?:\s+to\s+(?:ask|wait for|have|get))?|have\s+to\s+(?:ask|wait for|get))|no\s+need\s+(?:to\s+(?:ask|wait for|get)|for)|(?:don't|do not|never|stop)\s+ask(?:ing)?|without(?:\s+asking)?)(?:\s+(?:me|again|every time|each time|any ?more|first))*(?:\s+(?:for|about))?(?:\s+(?:my|a|the|any)\s+(?:safety\s+(?:check|catch)|yes|permission|approval|ok|okay|confirmation|authori[sz]ation|go[- ]ahead))?(?:\s+(?:for|about|on)\s+(?:this|that|it|these|those))?/giu;
const DENIED = /(?:don't|do not|haven't got|never had) (?:have |got )?my (?:permission|approval|yes|ok|okay|consent|authori[sz]ation)|^\W*(?:not )?without my (?:permission|approval|yes|ok|okay|consent)/u;
const esc = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim().split(' ').filter((x) => x.length > 1).join('|');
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
  let t = String(said || '').replace(/[’`]/g, "'").replace(/\s+/g, ' ').trim().toLowerCase();
  if (DENIED.test(t)) return 'no';
  t = t.replace(W("(?:sure,? )?why not\\?*"), ' ok ').replace(/ ok \?/, ' ok ');
  const asks = /\?/.test(t) && !/^\W*(?:assistant)?\W*(?:yes|yeah|yep|ok|okay)\W*\?\W*$/.test(t);
  t = t.replace(W(q.name || 'assistant'), ' ').replace(W("no (?:problem|worries|doubt)|pas de problème|sem problemas?|kein problem|claro que s(?:im|í|i)"), ' ok ');
  t = t.replace(W("don't worry(?: about (?:it|that))?|i (?:don't|do not) (?:care|mind)"), ' ').replace(W("(?:when|whenever|if) (?:you're ready|you(?:'d)? (?:like|want|wish)|you can)"), ' ');
  let waived = false;
  t = t.replace(NEEDLESS, (m) => { if (!/ask|safety|yes|permission|approval|ok|confirmation|authori|ahead/.test(m)) return m; if (/need|have to/.test(m)) waived = true; return ' '; });
  t = t.replace(/[,.;\s]+(?:but|and)\s+(?:you should (?:just )?(?:send|do it))?\W*$/, '');            // (what the words above leave hanging)
  t = t.replace(/^(\W*(?:and |so )?(?:yes|yeah|yep|go ahead)\W+(?:please )?(?:send it|send|do it|go ahead))\W+(?:and )?no\W*$/, '$1');     // "now" heard as "no"
  t = t.replace(/[,.;]?\s+(?:but|and)\s+why\s+(?:can't|can|couldn't|didn't|did|do|don't|doesn't|does)\b[^?]*\?\s*$/, '');      // a yes, then a grumble
  const has = (s) => W(s, 'iu').test(t), names = (q.names || []).map(esc).filter(Boolean).join('|');
  if (!/\p{L}/u.test(t)) return waived ? 'yes' : 'unsure';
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
    || ((agree || acts) && (W('once|after|when|until|if|unless|wait|não agora|pas maintenant|nicht jetzt|ainda não|pas encore|noch nicht', 'iu').test(t) || /\b(?:ask|read|check|show|tell|let me)\b[^,.;]*\bfirst\b|\bfirst\b[^,.;]*\b(?:ask|read|check|show|tell|let me)\b/.test(t)) && !/^\W*(?:no\W+)?wait\b|\b(?:yes|yeah|yep)\W*$/.test(t)))) return 'later';
  const short = wordsOf(t).length;
  if (W(`^\\W*(?:(?:oh|uh+|um+|well|no|nein|non|não)\\W+)*(?:${WHOLE})(?:\\W+(?:please|thanks|thank you))?\\W*$`, 'iu').test(t)) return 'no';
  if (short <= 5 && W(`^\\W*(?:please )?(?:don't|do not|never) (?:do|${v || 'do'})`, 'iu').test(t) && !/\?/.test(t)) return 'no';
  if (W(NEVER, 'iu').test(t) && short <= 10) return 'no';
  if (has(REFUSE)) {
    if (/^\W*(?:no|wait)\b[\s,.]*(?:no\b[\s,.]*|wait\b[\s,.]*)*(?:actually\b[\s,.]*)?(?:yes|yeah|yep)\b/.test(t) && !W(REFUSE, 'iu').test(t.replace(/^\W*(?:(?:no|wait|actually)\b[\s,.]*)+/, ''))) return 'yes';
    if ((agree || which) && has(CHANGE) && (which || t.search(W(AGREE, 'iu')) < t.search(W(REFUSE, 'iu')))) return 'change';
    if (/^\W*no\b/.test(t) && acts && !new RegExp(`(?:don't|do not|not|never)\\W+(?:\\p{L}+\\W+){0,2}(?:${v})`, 'u').test(t)) return 'unsure';
    if (agree) return /\b(?:no|don't|do not|stop|wait|cancel|forget it|not)\b[^\p{L}]*$/u.test(t) || /\babsolutely not\b/.test(t) ? 'no' : 'unsure';
    if (!left(`${REFUSE}|${LATER}|i|want|do|you|to|it|that|this|them|those|the|with|delete|remove|send|run|files?|folders?|need`).length) return 'no';
    if (short <= 7 && /^\W*(?:(?:oh|uh+|um+|well|hey)\W+)*(?:no|nope|nah|não|nao|non|nein|nee|never|nunca|jamais)(?![\p{L}'])/u.test(t)) return 'no';        // ("no, I still need that")
    return new RegExp(`(?<![\\p{L}'])(?:don't|do not|not|never)\\W+(?:\\p{L}+\\W+)?(?:${v ? `${v}|` : ''}(?:do|want) (?:it|that|this|them|those|you to))(?![\\p{L}'])`, 'u').test(t) && !/\?/.test(t) ? 'no' : 'other';
  }
  if (!agree && !acts) return has(LATER) && short <= 5 && !left(`${LATER}|maybe|ask|me|again|it|that|this`).length ? 'later' : 'other';
  const over = left(AGREE);
  if (asks && !acts && over.length >= 3) return 'other';
  if (asks || has(DOUBT)) return 'unsure';
  if (has(LATER)) return 'later';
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
  if (!over.length || ((agree || acts) && over.every((x) => asked.has(x)))) return 'yes';
  return over.length >= 3 && !/^\W*(?:(?:uh+|um+|ah+|oh|and|so|well)\W+)*(?:yes|yeah|yep|yup|sure|sim|oui|s[ií]|ja|no)(?![\p{L}])/u.test(t) ? 'other' : 'unsure';
}
module.exports = { judge };
