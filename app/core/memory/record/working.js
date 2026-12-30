// What still runs under the mind's session (memory/record/index.js asks before it starts a fresh one): every process below
// the session's own, started well after the session began (its connectors start with it), that is not a connector or the harness's own search helper (it starts late and stays).
// list: [{ ProcessId, ParentProcessId, Name, At (ms), Cmd }], rootPid: the app's own process. Returns their command lines.
'use strict';
module.exports = function stillWorking(list, rootPid) {
  const kids = (pid) => list.filter((p) => p.ParentProcessId === pid && p.ProcessId !== pid);
  const under = (pid, seen = new Set()) => { const out = []; for (const k of kids(pid)) { if (seen.has(k.ProcessId)) continue; seen.add(k.ProcessId); out.push(k, ...under(k.ProcessId, seen)); } return out; };
  const out = [];
  for (const c of under(rootPid).filter((p) => /^claude(?:\.exe)?$/i.test(String(p.Name)) && /claude-code-settings\.json/i.test(String(p.Cmd)))) {
    for (const p of under(c.ProcessId)) {
      if (/^conhost\.exe$/i.test(String(p.Name)) || /\bmcp\b|mcp[-_]|[-_]mcp|modelcontextprotocol|headroom|claude-code-settings|--ant-search-server\b/i.test(String(p.Cmd))) continue;
      if (Number(p.At) - Number(c.At) < 120e3) continue;
      out.push(String(p.Cmd || p.Name).replace(/\s+/g, ' ').slice(0, 90));
    }
  }
  return out;
};
// 15 Dec 2026: when the list of processes could not be read (PowerShell slow or failing, nothing printed) the answer
// was an empty list, "nothing runs", and the session was refreshed: the 9 Dec protection of background work was gone
// exactly when nothing was known. Not known is not "nothing": a list that did not come, is not a list, or does not
// even hold the app itself comes back as one line saying so, and the refresh waits like for any work (its two-hour
// limit, memory/record/index.js, still keeps it from waiting for ever). procs: () => Promise of the list. Never throws.
const UNKNOWN = 'the list of what runs could not be read';
module.exports.sure = async function sure(procs, rootPid) {
  let list = null;
  try { list = await procs(); } catch { list = null; }
  if (!Array.isArray(list) || !list.some((p) => p && p.ProcessId === rootPid)) return [UNKNOWN];
  try { return module.exports(list, rootPid); } catch { return [UNKNOWN]; }
};
module.exports.UNKNOWN = UNKNOWN;
