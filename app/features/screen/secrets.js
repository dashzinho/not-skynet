// What is secret in the lines of a terminal: the assistant reads the last ones of the terminal in hand (screen/skynet.js),
// and never what looks like a key or a password, nor what was typed at a question for one.
'use strict';
// A prompt that asks for something secret: what is typed at it is never kept. The word may be followed by anything
// up to the end of the prompt ("Password for 'https://me@host':", "Enter passphrase for key 'C:\...\id_ed25519':",
// "Enter your API key >"): 25 Nov 2026 review, the colon inside those hid the prompt and the password was logged.
const SECRET = /(?:password|passphrase|passcode|\bpin\b|secret|token|api[ _-]?key|\bkey\b|credential|verification code|security code|\botp\b|one-time)[^\n]{0,160}[:?>]\s*$/i;
// what looks like a key or a token, wherever it is typed or printed (a GitHub token set in a variable, a Bearer header given to curl)
const TOKENS = [
  /\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,})/g,
  /\b((?:bearer|basic)\s+)[A-Za-z0-9._~+\/=-]{12,}/gi,
  /((?:password|passwd|passphrase|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret)(?:[_-]\w{0,12})?["']?\s*[=:]\s*)("[^"]{3,}"|'[^']{3,}'|[^\s"';&|]{3,})/gi,
  /(--(?:password|passwd|token|secret|api-?key|access-?key)(?:=|\s+))("[^"]+"|'[^']+'|\S+)/gi,
  /(\bauthorization:\s*\w+\s+)([A-Za-z0-9._~+\/=-]{8,})/gi,
  /(:\/\/[^\s\/:@]+:)([^\s\/@]+)(?=@)/g,                                  // scheme://user:PASSWORD@host
  /(\s-u\s+[^\s:]+:)(\S+)/g,                                             // curl -u user:PASSWORD
  /(\blogin\b[^\n]*?\s-p\s+)(\S+)/gi,                                    // docker login -p PASSWORD
];
// a value that is plainly not a secret: a number, a state ("password: required", "max_tokens=1024")
const NOT_SECRET = /^["']?(?:\d[\d.,]*|required|optional|true|false|null|none|yes|no|on|off|enabled|disabled|missing|invalid|expired|ok)["']?$/i;
function redact(line) {
  let s = String(line);
  s = s.replace(TOKENS[0], '[hidden]');
  for (const r of TOKENS.slice(1)) s = s.replace(r, (m, a, v) => (NOT_SECRET.test(v || '') ? m : `${a}[hidden]`));
  return s;
}
// the shell's own prompt ("PS C:\repos\api-key-rotation> ", "C:\work\pin\app>", "user@host MINGW64 ~/token-tool $"): never a
// question, whatever words its folder has (25 Nov 2026 review: every command typed in such a folder was thrown away)
const SHELL_PROMPT = /^(?:PS [^\n]*>|[A-Za-z]:\\[^\n]*>|[^\n]*[$#])\s*$/;
const asksSecret = (partial) => { const p = String(partial).slice(-200); return !SHELL_PROMPT.test(p) && SECRET.test(p); };

// a line of the screen as it stands: what follows a question for something secret is an answer to it (screen/skynet.js)
const ASKED = new RegExp(SECRET.source.replace('{0,160}', '{0,160}?').replace(/\\s\*\$$/, ''), 'i');
const STATE = new RegExp(NOT_SECRET.source.replace('\\d[\\d.,]*|', ''), 'i');       // (typed at such a question, a number is the answer)
function withoutAnswer(line) {
  const l = String(line), m = /^(?:PS [^\n>]*>|[A-Za-z]:\\[^\n>]*>|[^\n$#]*[$#])\s/.test(l) ? null : ASKED.exec(l), end = m ? m.index + m[0].length : l.length;
  const last = m ? l.slice(end).match(/^(.*[:>] )(\S+)\s*$/) : null;       // (a prompt with an address in it: the answer is after its last colon)
  if (last && !STATE.test(last[2])) return `${l.slice(0, end)}${last[1]}[hidden]`;
  const said = l.slice(end).trim();       // (one word, or anything after a password: "the key point: ..." is a sentence)
  return said && !STATE.test(said) && (!/\s/.test(said) || /^\W*(?:\w+ ){0,4}pass(?:word|phrase|code)\b/i.test(l)) ? `${l.slice(0, end)} [hidden]` : l;
}

module.exports = { redact, asksSecret, withoutAnswer, SHELL_PROMPT };
