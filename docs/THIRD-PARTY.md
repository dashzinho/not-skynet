# What Not Skynet is built on, and under which licences

Nothing below is included in this repository: the installer downloads each piece from the project that publishes
it. This page is a summary read from each project's own licence statement on 24 November 2026. It is not legal
advice; check the sources before relying on it, above all for commercial use.

## What needs attention for commercial use

| Piece | Licence | Why it matters |
|---|---|---|
| The ready-made wake words, Alexa, Mycroft and Rhasspy (openWakeWord's pre-trained models) | CC BY-NC-SA 4.0 | **Non-commercial only.** The openWakeWord code is Apache 2.0, so a wake-word model you train yourself with it can be used commercially; the ready-made one cannot |
| eSpeak NG and `phonemizer-fork` (how Kokoro turns text into sounds; installed with `kokoro-onnx`) | GPL 3.0 or later | Commercial use is allowed, but distributing them, or a product that includes them, carries the GPL's conditions |
| `pystray` (the tray icon) | LGPL 3.0 | Fine to use as a library; conditions apply if you distribute it |
| `MouseInfo` and `PyMsgBox` (installed with `pyautogui`, not used by Not Skynet) | GPL 3.0 or later | As for eSpeak NG, if distributed |
| NVIDIA cuBLAS and cuDNN (optional, for hearing on the graphics card) | NVIDIA's own licence | Free to use; redistribution only under NVIDIA's terms |
| Claude Code (a harness) | Anthropic's terms | Not open source. Each person uses their own account under Anthropic's terms |
| The WeSpeaker voiceprint model | CC BY 4.0 | Commercial use allowed, with attribution |

## Everything else: permissive

| Piece | Licence |
|---|---|
| Kokoro voice model (Kokoro-82M) and `kokoro-onnx` | Apache 2.0 · MIT |
| Chatterbox, the optional natural voice (Resemble AI) | MIT |
| Whisper speech models (large-v3-turbo, small) and `faster-whisper`, CTranslate2 | MIT |
| Silero VAD (voice activity) | MIT |
| Smart Turn v3.2, by pipecat-ai (optional: hears whether you have finished) | BSD 2-Clause |
| bge-small-en-v1.5, by BAAI (optional: search by meaning) | MIT |
| openWakeWord code | Apache 2.0 |
| sherpa-onnx | Apache 2.0 |
| ONNX Runtime | MIT |
| pypdfium2 (reads PDF files for the brain), with PDFium | Apache 2.0 or BSD 3-Clause · BSD 3-Clause |
| openpyxl (reads Excel files for the brain) | MIT |
| sounddevice, pycaw, comtypes | MIT |
| NumPy, psutil, PyAutoGUI, pywebview, pywinauto | BSD |
| Pillow | MIT-CMU |
| livekit (optional, echo cancellation) | Apache 2.0 |
| node-pty, ws, xterm.js | MIT |
| OpenCode (a harness) | MIT |
| Headroom (optional proxy) | Apache 2.0 |
| Python · Node.js | PSF · MIT |

Further packages that these bring along are listed in `uv.lock` and `app/package-lock.json`, each under its own licence.

## Ideas from other projects

The design of the screen pilot, and several ideas such as the checks of a site's address and of look-alike letters in
it, come from [freefall](https://github.com/walidboulanouar/freefall) (MIT).

## Online services the shipped abilities ask

Only the place or the journey goes out. With a city in your profile its weather is fetched every half hour from 6 to 23 h,
so that it is ready when you ask (`self/settings/prefetch.json` changes that); everything else is asked when you want it.

| Service | Used for | Terms |
|---|---|---|
| [Open-Meteo](https://open-meteo.com) (forecast and place search) | `app/features/abilities/weather` | Data CC BY 4.0, credited on the weather card. The free service is for **non-commercial use**, under 10,000 calls a day |
| [transport.opendata.ch](https://transport.opendata.ch) (Swiss timetable; source: opentransportdata.swiss) | `app/features/abilities/trains`, only with Switzerland as the country in the profile | Open data, credited on the trains card |
| ESPN's public scoreboard (`site.api.espn.com`, no key) | `app/features/abilities/match`, only while a match is watched | Not a documented service, and ESPN's own terms of use apply: for personal use, and it can change or stop without notice |

`app/features/abilities/spotify`, `app/features/abilities/vscode` and `app/features/abilities/whatsapp` drive the app you installed, under that app's own terms.
WhatsApp's do not allow automated or bulk messaging and it can close an account for it: that ability is off until you
switch it on, and every message to someone else waits for your yes or falls under a rule you approved.

Voices made from recordings of real people are only ever made with that person's agreement.
