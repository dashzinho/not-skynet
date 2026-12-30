---
name: spotify-play
description: Spotify through its CLI, spotify.py: play a song, artist, album, playlist or the Liked Songs, pause, resume, skip, seek, what is playing and on which device, queue a song or clear the queue, like it, volume up and down, sleep timer, shuffle, play on a phone, a speaker or this PC; playlists (their own by name, list, songs, create, add, remove), follow and save, facts about a song or artist. Use whenever they ask for music or anything in Spotify. Works on Spotify Free.
---

`S` is `PY {ABILITY:spotify}/spotify.py`. Every command prints one line of JSON and reads back what changed or what
plays now (`what`, `playing`, `device`). Use it instead of screenshots or clicks, and instead of the Spotify connector except for
what is not here (a playlist made from a description, a new order for one). It is built on the
command-line tool that comes with the Spotify app from the Microsoft Store.

## What to run
- **Liked songs / "play something" / no song named**: `S play`. Do not ask which song.
- **A song**: `S play <song and artist>` (it searches and plays the first track). **An artist, album, playlist**:
  `S play <words> --type artist|album|playlist`. A link they gave: `S play spotify:...`.
  Check that `what` in the answer is what they asked for; if the top hit was wrong (a cover, a fan playlist), run
  `S search <words>` (or `--type`) and `S play <the right spotify: uri>`.
- **A playlist of theirs** ("play my Gym playlist"): `S play my Gym playlist --type playlist`, keep the "my". Theirs come
  first; with "my" it never plays a stranger's instead but lists what they have (`seen`). `asked.theirs: false` = not theirs (right for
  what Spotify makes for them: Discover Weekly, Release Radar, a daylist).
- **On a speaker or phone, in one go**: `S play <words> [--type ...] --device <name>` ("phone" and "this PC" work too).
- **A mood** ("something relaxing"): `S play <their words> --type playlist`.
- **The Nth song of a list** ("my second most recent like", number fourteen of a playlist): `S shuffle off`, then
  `S play-row N --list <spotify: uri, "liked songs", or the name of their playlist>` (Liked Songs: newest first when the app
  sorts it by "Recently added"). It scrolls and double-clicks the row in the app, and warns when what plays is not that row.
  It never closes Spotify: when the rows cannot be read, a playlist's song plays by itself (`inside_list: false`), and for
  another list it says so. `S a11y` then starts Spotify again so that they can: the music stops, so ask first. `S rows`
  reads the rows now showing.
- **Pause, resume, skip, back**: `S pause|resume|next|previous`. **What's playing**, how far it is, how long is left (`left`, only for
  music on this PC): `S now`.
- **Sleep timer** ("stop the music in 30 minutes"): `S sleep 30`, `S sleep 1h30`, `S sleep 22:30`; `S sleep` says when it stops,
  `S sleep --cancel` takes it off. Say the time in `stops_at`. "Stop after this song": `S sleep --song`.
- **What's next?** `S queue`. **Play it next**: `S add-to-queue <song> --next`; a song that is in the queue already: `S queue-move <position>`.
- **A podcast**: `S episodes <show>` (the newest, with their day), `S episodes <show> --play` (the newest; `--n 2` the one before).
- **Show it** (nothing plays): `S open`, `S open liked songs`, `S open <name> --type album|artist|playlist|show`. **The songs of an album**:
  `S songs [<album>]`. **Artists they follow, albums they saved**: `S library --type artist|album|show`.
- **Queue a song**: `S add-to-queue <song>`. **Clear the queue**: `S queue-clear` (what they queued; the rest of the album stays). **Like this song**: `S like` (or `S like <song>`).
- **Volume** (Spotify's own, on the device that plays): `S volume 40|up|down|mute|unmute`, "a lot" `S volume up --by 25`, bare
  `S volume` says what it is, `--device <name>` for another one. Shuffle, repeat: `S shuffle on|off`, `S repeat off|context|track`.
- **Where it plays**: `S devices`; move it: `S move-to <device>`.
- **Their playlists**: `S playlists` (names), `S playlist <name>` (its songs, numbered). **New playlist**:
  `S create-playlist <name>` (private). **Add a song to one**: `S add-to-playlist "<playlist>" <song>` (no song = what
  plays now; it says `already_there` if it is).
- **Is it in their library**: `S is-saved [<name>] [--type album|artist]`. **Follow an artist, save an album or podcast**:
  `S save <name> --type artist|album|playlist|show`. Without a name, `--type album|artist` is the album or artist of the song that
  plays ("follow this artist", "tell me about this album"), here and in `details` and `unlike`.
- **Facts** (length, release date, plays, tempo, key, followers): `S details [<name>] [--type artist|album]`.
- **Jump in the song**: `S seek 1:30` or `S seek --by -15`. Podcast speed: `S speed 1.5`.
- **Take a song out of the queue**: `S queue` then `S queue-remove <position>`.
- **Whose account, which plan**: `S me`.
- **Taking out and renaming, done at once, no question** (say in half a sentence that "undo that" puts it back):
  `S unlike [<song>]` (also `--type album|artist|show|playlist`), `S remove-from-playlist "<playlist>" [<number or title>]` (none =
  what plays now; a file of their own on this PC they put back themself, in Spotify), `S rename-playlist "<playlist>" --name <new> | --private`.
- **Two steps, never one**: `unlike --type playlist` on a playlist of their OWN (it is deleted for good) and `rename-playlist
  --public`. The command returns `ask` instead of doing it: the app puts that
  question to them, so say nothing about it and end your turn. After their yes, the same command with `--confirm <id>`; the tool checks their recorded answer itself.

## Rules
- `device` tells you where it plays: if it is a phone, "pause" pauses the phone. Say so when it matters.
- `ad: true`: an ad is playing (Spotify Free); skipping is not possible, say it will play after the ad.
- `confirmed: false`: Spotify accepted it but cannot be asked whether it is so (shuffle, repeat, speed, seek): "shuffle is on"
  is fine, "I checked" is not. `warning`: tell them, and look before doing it again.
- `ok: false`: read `error` and `hint`, fix and retry once; if it fails again, say so plainly.
- Reply with just the result, spoken: "Playing", the song and the artist.
- With shuffle on, a playlist or the Liked Songs starts on a random track. That is fine unless they asked for one song or
  a position: then `S shuffle off` first, or play the track itself.
