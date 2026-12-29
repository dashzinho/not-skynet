# Engines you add

Hearing and speaking each come with engines built in (Whisper; Kokoro and Chatterbox) and can be pointed at a
service (`"server:..."`, `"openai:..."`, `"elevenlabs:..."`: [engine/plugs/catalogue.json](../../core/engine/plugs/catalogue.json)). A third
way is a file here: an engine that runs inside Not Skynet's own process, in Python, written by you.

```
app/features/engines/voice/NAME.py      ->  "voiceEngine": "NAME"   or  "NAME:OPTION"
app/features/engines/hearing/NAME.py    ->  "hearingEngine": "NAME" or  "NAME:OPTION"
```

`NAME` is lower-case letters, digits and `_`. What follows the colon is handed to the engine as `option` (a voice's
name, a model's size: its to decide).

## A voice

```python
def speak(text, speed=1.0, option=""):
    """-> (samples, rate): 16-bit mono samples as bytes, and how many a second."""
```

Kokoro says the line whenever the engine raises or returns no sound, and the reason is in his health report. Short
lines are kept, so the same line is not made twice. [voice/sapi.py](voice/sapi.py) is a whole engine in forty lines:
Windows' own voice.

## Hearing

```python
def transcribe(samples, rate, language=None, prompt="", option=""):
    """samples: 16-bit mono as bytes. language: a two-letter code when it is known. prompt: words to expect.
    -> the words heard, as text."""
```

When it raises, nothing was heard and that is said: a request is never invented.

## What to know

- To refuse in words the person will read, raise `engines.EngineError("why")` (`from engines import EngineError`).
- The file is loaded once, when the first line is said or heard. Load a model at import or on first use, as you like.
- It runs with the voice daemon's (or the listener's) own Python environment: a package it needs goes in
  `pyproject.toml`, in a dependency group of its own if it is large.
- This folder is part of the product: add a file through a tested change, as any other code (`CONTRIBUTING.md`).
  An engine that should not live in the product can be any program that speaks the OpenAI audio protocol instead,
  named with `"server:ADDRESS#MODEL"`.
