# Harnesses

A harness is the agent program that does the assistant's thinking and acting: it takes his request as text, uses its tools,
and answers. Everything specific to one harness lives in its folder here. The rest of the product (voice, conversation,
display, brain) never knows which one is running.

| Folder | Harness | Models |
| --- | --- | --- |
| `claude-code/` | Claude Code in a terminal session, or as a streaming session (`"stream": true`, `stream.js`) | any Anthropic-compatible provider: Claude (his login), more in `self/settings/providers.json` |
| `opencode/` | a headless OpenCode server | any `provider/model` OpenCode knows, with free-model fallback |
| `codex/` | OpenAI's Codex, one `codex exec --json` per request | whatever a ChatGPT plan or an OpenAI key gives (`codex login`) |

The app finds every `app/features/models/<name>/index.js` by itself. Adding a harness is adding a folder.

## The contract

`index.js` exports `{ id, label, describe(J), create(J) }`; `create` returns an object with these. The first four are needed; the
rest may be left out, and the manager puts something harmless in their place (`OPTIONAL` in `engine/plugs/harness.js`):

| Member | What it does |
| --- | --- |
| `start({cols, rows})` | start a session. Call `J.harnessReady()` when it can take requests and `J.harnessExited(why)` if it dies by itself |
| `stop()` | end the session and everything it started |
| `alive()` | the session is running |
| `send(text)` | hand over one request (already carrying the assistant's context notes) |
| `interrupt(stop)` | stop the request in progress ("stop", he cut in); `stop`: they said stop, so words queued behind it are dropped too |
| `input(data)`, `resize(cols, rows)` | the terminal pane (optional) |
| `promptAddendum()` | text added to his instructions for this harness (its tool names, what it cannot do) |
| `note()` | a one-off note for the next request (for example "web search does not work on this model") |
| `handleError(text, kind, { asked })` | `true` if it dealt with an error itself (a usage limit: it tells `J.usage` (`features/models/usage.js`) and says when it is back; with `asked: false`, a turn nobody asked for, it says nothing) |
| `errorLine(text)` | how to say an error out loud |
| `options()` | what can be switched inside it: `[{ id, label, active, available }]` (providers, models) |
| `select(id)` | switch to one of those options (`true` when something changed) |
| `checks()` | problems to report in the self-check, as short phrases |
| `watch(now)` | its own self-healing, called every 10 s |
| `hungAfter()` | how many ms without a sign of life count as a hang, when its model needs longer than the usual 90 s (0 = the usual) |
| `status()` | how it stands, for the app: `{ proxy }`, of which the old full window shows the model the session runs through |
| `mini(J, { part, weight, sees, model })` (on the module, beside `create`) | optional: what a small helper runs on when this is the harness in use (`mind/helpermodel.js`, fill). Returns `{ id, label, model, exe }` for a Claude model, or `{ id, label, model, make(h) }` where `make` returns a session with `start()`, `alive()`, `stop()`, `interrupt()`, `send(text)` and `busy`, reporting through `h.onEvent` (`text` with `final`, `end`) and `h.onExit`; or `null` when it cannot (no model that sees, for `sees`). **Such a session must have no tool at all**: a helper is handed text from pages and windows. |
| `side({ text, promptFile, model, wall, timeoutMs, onDone })` | optional: run one routine beside the session, as a process of its own with no conversation (`mind/side.js`). `promptFile` holds his instructions for a routine; the run must have `NOTSKYNET_UNATTENDED=1` (and `NOTSKYNET_WALL=1` when `wall`) in the environment of its guards, and must keep no session record that could be taken for the session. Call `onDone({ ok, text, calls, tokens, usd, why, started })` once; return `{ stop() }`, or `null` if it cannot start. A harness without it runs routines in the session |
| `followsLog()` | the harness's replies are followed live (so end-of-reply hooks need not speak) |
| `signIn` | `{ to, run, needs }`: what a person signs in to, the command that does it, and what it takes; said when a reply fails with `err: 'auth'` |
| `signedIn(cb)` | `cb(true)`, `cb(false)`, or `cb(null)` when it cannot be told: on a new PC he waits for the login before he introduces himself, and once a day he looks whether it ran out |

It reports what it is doing with `J.emit('harness', ev)`:

- `{ k: 'user', text }` a request arrived (`text`: what the session took, when the harness knows it)
- `{ k: 'user', text, queued }`: `queued` when it was handed over while a turn was running; `{ k: 'read' }` follows when the model takes it in. A harness that gives `user` only when the request really starts (codex, the terminal session) sends neither
- `{ k: 'turn' }` optional: a turn that the session begins by itself, with nothing sent (a helper's report)
- `{ k: 'calling', name }` optional, from a harness that streams: a tool call has begun to be written; its `tool` follows. Only what is said while they wait uses it
- `{ k: 'tool', name, input }` a tool call, with Claude Code's tool names (Bash, Read, Write, Edit, WebSearch, Task...)
- `{ k: 'text', text, final }` text: narration before a tool call (`final: false`) or the answer (`final: true`)
- `{ k: 'text', text, final: false, partial: true, id }` optional, from a harness that streams: the text of a block so far (the same `id` as the finished block that follows). The app says each sentence as it completes and leaves it out of the finished block
- `{ k: 'end', more }` the request is finished; `more` when queued words get a turn of their own right after it
- `{ k: 'usage', tokens, input, cache_read, cache_write, output }` optional: one step of the model, what it read (`tokens`) and that in its parts (`engine/run/meter.js`)
- `{ k: 'ratelimit', status, until, keys }` optional: the provider's own notice of the usage limit (`status`: `out`, `near`, `ok` or empty; `features/models/usage.js`)

Terminal output for the main window goes through `J.termOut(data)`.

## Before any harness is started

The manager (`engine/plugs/harness.js`) asks the safety guard two questions the way a hook asks them (`engine/guard/guardproof.js`): a
command it must stop and a harmless one it must not. A harness is started only when both come back right, so a
harness's own hook can rely on a guard that starts. A harness whose hook is reached some other way (through another
shell, as Codex's is) proves that way itself as well, before it reports ready.

## Shared parts

- His instructions: `self/instructions.md` in his instance (harness-agnostic, with the ABILITIES block) plus `promptAddendum()`.
- Skills: his own (`self/skills/<name>/SKILL.md`) and those of enabled abilities (`J.abilities.allSkills()`). Claude Code gets them as a plugin; OpenCode gets a list in its instructions.
- Safety: `app/core/engine/guard/guard.py`. Claude Code calls it as a PreToolUse hook, OpenCode through its plugin, Codex as a PreToolUse hook through `codex/guard.py` (Codex skips a hook it cannot start without a word, so that harness asks the guard a question it must refuse before it takes a request).
