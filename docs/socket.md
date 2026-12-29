# The socket: plug in another way to talk

Talking is a feature, not a part of the engine. His own ears and voice plug into it, typing on the screen does, and so can
a program of yours: another voice, a chat box, a button on your desk. In `self/settings/settings.json`, by your own hand (it
starts a program, so neither he nor Settings can change it), then a restart:

```json
"features": { "voice": true }                                    his own ears and voice (also with nothing here)
"features": { "voice": false }                                   none: you type, he answers in writing
"features": { "voice": { "run": ["python", "D:/made-up/my_voice.py"] } }     your program listens and speaks instead
"features": { "chat":  { "run": ["node", "D:/made-up/my_chat.js"] } }        one more way beside his voice
```

He starts your program, starts it again if it ends, and ends it when he ends. It reads and writes JSON on its own stdin
and stdout, one object a line, UTF-8. It is given no key and no address of the app.

| Your program writes | when |
|---|---|
| `{"t":"said","text":"..."}` | the person said this; add `"barge":true` if it was said over his voice |
| `{"t":"typed","text":"..."}` | the person typed this |
| `{"t":"stop","what":"voice"}` | stop speaking; `"answer"` ends the answer too, `"all"` everything he is doing |
| `{"t":"hearing","on":true}` | it is listening to somebody now, and `false` when that is over |
| `{"t":"speaking","on":true}` | his words are being heard now, and `false` when that is over |

| It reads | meaning |
|---|---|
| `{"t":"say","text":"...","interrupt":false}` | say this (`true`: instead of what is being said). Only for the program at `voice` |
| `{"t":"hush"}` | be quiet at once. Only for the program at `voice` |
| `{"t":"doing","state":"thinking"}` | he is at work on it; `"idle"` when he is done |
| `{"t":"ask","at":1767000000.5,"what":"...","text":"..."}` | something waits for the person's yes; `{"t":"ask","over":1767000000.5}`: not any more |

**A yes.** What arrives here can ask for anything, but it is never the person's yes to something that is held (a message
to somebody, a payment, a deletion): the engine cannot know whose voice another program heard. That yes is a press on the
card on his screen, or said to his own ears.

The smallest program that does all this: [`tests/fixtures/echo_voice.js`](../tests/fixtures/echo_voice.js). The engine's
side is `app/features/socket.js`.

# The gateway: plug in another AI

Any AI that speaks MCP can look things up in the wiki: `python -m brain plug NAME`
([the brain's guide](../app/core/memory/brain/README.md)). It never writes there.

To let one also hand him something to do, type this yourself:

```
python -m brain plug NAME --act
```

It then has two more tools, `do` (one quick thing, said in full) and `result`. He does it when nothing else is going on,
under his own guards. What sends, pays, deletes or lasts still waits for your yes, asked with the name of that AI in it,
and nothing you ordered or agreed to for something else counts. The AI gets back how it ended ("Done.", "Not done: ...")
and never a word he wrote. Plug it in again without `--act`, or unplug it, and its key opens nothing. The way in is
`app/gateway/act/gate.py`, the engine's side `app/gateway/act/gate.js`.

This guards against an AI that was misled, not against a program that runs with all your rights on this PC.
