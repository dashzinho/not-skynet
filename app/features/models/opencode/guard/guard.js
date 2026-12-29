// Assistant's safety guard for OpenCode: the same rules as app/core/engine/guard/guard.py, which Claude Code runs as a PreToolUse hook.
// Before every tool call in a Assistant session (ASSISTANT=1), the call is passed to guard.py in Claude Code's hook format;
// if it says "deny", the call is stopped and OpenCode gets the reason ("say out loud what you are about to do, wait
// for his yes, then run it again with # assistant-confirmed"). Outside Assistant it does nothing.
// A tool that is not one of OpenCode's own is a connector's (a mail sent, an invitation answered, a file shared or
// deleted): those go to the lock for what goes out (app/core/engine/guard/guard_send.py), under the name Claude Code would give.
// OpenCode 2 plugin (id assistant.guard): loaded as a directory, app/features/models/opencode/guard, by the config Assistant
// generates for its own server (state/marks/opencode.json, see app/features/models/opencode/server.js).
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// The product folder: four levels up (app/features/models/opencode/guard), unless NOTSKYNET_ROOT says otherwise; the guard needs only
// the standard library, so it runs on the real interpreter the app names (NOTSKYNET_PY_STDLIB), else the venv's
const ROOT = process.env.NOTSKYNET_ROOT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..', '..');
const PY = process.env.NOTSKYNET_PY_STDLIB || path.join(ROOT, 'venv', 'Scripts', 'python.exe');
// OpenCode's tool names as Claude Code's (the same table the server uses)
const NAMES = JSON.parse(readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'tool-names.json'), 'utf8'));

// OpenCode's own tools that the table does not rename: never a connector's
const OWN = new Set(['bash', 'read', 'write', 'edit', 'patch', 'multiedit', 'glob', 'grep', 'list', 'ls', 'task', 'todowrite', 'todoread', 'webfetch', 'websearch', 'skill', 'question', 'lsp', 'codesearch', 'invalid']);

export default {
  id: 'assistant.guard',
  async setup(ctx) {
    await ctx.tool.hook('execute.before', (event) => {
      if (process.env.ASSISTANT !== '1') return;
      // (19 Dec 2026) a small helper's session (agent helper-*: opencode/server.js) has no tool at all, whatever it asks for
      if (String(event.agent || '').startsWith('helper-')) throw new Error('This session has no tools. Answer in words only.');
      const args = event.input || {};
      const tool_input = { ...args };
      if (args.filePath && !args.file_path) tool_input.file_path = args.filePath;
      const r = spawnSync(PY, [path.join(ROOT, 'app', 'core', 'engine', 'guard', 'guard.py')], {
        input: JSON.stringify({ tool_name: NAMES[event.tool] || event.tool, tool_input }), encoding: 'utf8', cwd: process.cwd(), timeout: 15000, windowsHide: true,   // where the command runs
      });
      // (14 Dec 2026, review: a guard that did not answer in time, could not be started or ended with an error
      // printed nothing, and nothing printed was read as "go ahead". What could not be checked is not done.)
      const failed = (x) => x.error || x.status !== 0;
      const UNCHECKED = 'The guard could not check this (it did not answer, or ended with an error), so it is not done. Say so in one sentence; do not look for a way round it.';
      if (failed(r)) throw new Error(UNCHECKED);
      let out = String(r.stdout || '');
      if (!out.includes('"deny"') && !NAMES[event.tool] && !OWN.has(String(event.tool || '').toLowerCase())) {
        const s = spawnSync(PY, [path.join(ROOT, 'app', 'core', 'engine', 'guard', 'guard_send.py')], {
          input: JSON.stringify({ tool_name: `mcp__opencode__${event.tool}`, tool_input }), encoding: 'utf8', cwd: process.cwd(), timeout: 15000, windowsHide: true,
          env: { ...process.env, PYTHONPATH: [path.join(ROOT, 'app', 'core', 'engine', 'settings'), process.env.PYTHONPATH].filter(Boolean).join(path.delimiter) },
        });
        if (failed(s)) throw new Error(UNCHECKED);
        out = String(s.stdout || '');
      }
      if (!out.includes('"deny"')) return;
      let reason = 'Stopped by Assistant safety guard.';
      try { reason = JSON.parse(out).hookSpecificOutput.permissionDecisionReason || reason; } catch {}
      throw new Error(reason);
    });
  },
};
