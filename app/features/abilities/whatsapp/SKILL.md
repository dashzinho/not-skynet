---
name: whatsapp
description: WhatsApp through its own CLI (whatsapp.py), in the background - unread messages, what someone said, older messages, searching messages (everywhere or in one chat), sending a message now or at a set time, a file, a photo, a reply, a forward, a poll or a contact card, deleting a message, keeping one person posted, notes to their own chat, voice and video calls, muting, archiving, pinning, starring, groups, status. Use whenever they ask about or want anything done in WhatsApp.
---

Run `PY {ABILITY:whatsapp}/whatsapp.py <command>`; every command prints one line of JSON (`commands` lists them all).
Reading and most settings work in the background, and WhatsApp goes back to the tray afterwards. Whatever types a message
(`send`, `reply`, `poll`, `edit-message`, `draft`, a caption, notes, `send-allowed`), and `send-contact`, `add-member`, `call`,
`pin`, `unpin`, `unarchive`, brings it to the front for some seconds and takes the keyboard: if they are typing, say so
first. WhatsApp must be in English.

**The account is at stake.** WhatsApp does not allow automated or bulk messaging and can close an account for it. A few
messages a day that they asked for, one person at a time. Never the same text to many people, never a message to
strangers, never messages in a loop: say why, and offer to open the chat instead. The first time they use this ability to
write to someone, say this in one sentence.

## Names
Say chats as they do; accents, case and emoji do not matter. `me` is their own chat (notes to themselves). A phone number
in full, with its country code, works where a chat name does, for someone they have no chat with. If the answer is "no
single chat called ...", its hint lists the near names, or the chats that share the name: ask them which one, never pick one
yourself (a phone number tells two of the same name apart). `contacts <words>` finds people they have no chat with yet.

## Reading (nothing changes; nobody sees it)
- **What's new:** `unread` (chats with unread messages and their last message; they stay unread). It looks at the newest
  chats only: when it has a `note`, say "at least". `unread --all` finds the older ones too (it uses WhatsApp's own Unread
  filter for a moment, seen if WhatsApp is open). `chats --limit 10`; `chats --archived` for the archived ones.
- **What did X say:** `peek "<chat>"` gives the last message without opening the chat (it stays unread). For more,
  `read "<chat>" --limit 12`: it opens the chat, which marks it read on their phone too, so if `peek`/`unread` showed
  unread messages there, say so ("I've opened it, so it shows as read"). It gives the messages on screen;
  `read "<chat>" --older [--limit 60]` scrolls back past it, a page at a time, and its `note` says how far it got. It
  can take a minute.
- **Find a message:** `find <words>` searches every chat (which chat, when, the line);
  `find <words> --in "<chat>"` only that one, without opening it. `starred` lists their starred ones.
- **About a chat:** `info "<chat>"` (a contact's number, a group's members, muted, favourite; opens the chat).
- **Keep a file they were sent:** `save-file "<chat>" [words of the message, or the file's name]`: into their Downloads folder;
  it says where. Never open it unasked. It opens the chat.
- `calls` (recent calls), `statuses` (whose status updates wait; it views none, so nobody sees they looked).

## Their own settings of a chat (only they see these; each has its undo; no question needed, they asked)
`mute "<chat>" [--for 8h|1w|always]` / `unmute`, `favorite` / `unfavorite`, `archive` / `unarchive`,
`mark-unread` / `mark-read`, `star "<chat>" [words of the message]` / `unstar` (no words: the last message),
`pin` / `unpin`. `archive`, `mark-unread` and `mark-read` work on the recent chats that the list shows; for an older one,
`open-chat` it and they do it there. Never write to a chat to bring it up.
`mute-mic` silences their microphone in the WhatsApp call they are in; `unmute-mic` puts it on again (the others hear them from then on) and
`hang-up` ends the call: both at once, no question. `react "<chat>" --message <words of it, or last> --emoji 👍` reacts at once too
(the others see it): it asks nothing when the chat is named as WhatsApp shows it (`near` in an error has the name) and the message is the last one or the only one with these words. "which
message?" in its error: ask them only that, then give more of its words. Say in one sentence what was done; `undo` in the answer says how it is put back.

## Anything that reaches other people: two steps, and their order or one yes in between
`send`, `schedule-send`, `send-file`, `reply`, `edit-message`, `forward`, `poll`, `send-contact`, `call`, `new-group`, `add-member`, `leave-group`, `post-status`, `delete-message`.
1. The command without `--confirm` checks what it can (the chat, the message, the file, the people) and returns `ask`, for example
   `Send "See you at eight" to Sam?`. The app puts that question to them: say nothing about it, and end your turn.
2. Only after they answer yes: the same command with `--confirm <id>`. The tool checks their answer itself in the record
   of what they said; if they said anything but a clear yes, it refuses and nothing happens. Never run step 2 while the answer
   has an `ask`, and never rephrase: what they approved is exactly what goes out. For a change ("say it warmer"), prepare
   again, ask again.
**What they ordered in words is not asked again**: `send`, `schedule-send`, `send-file`, `call` and `forward` answer `ordered: true` and
no `ask` when they have just said exactly this, with the person's whole name, and no other chat fits it ("tell Sam I am late", "tell
Sam tomorrow at ten that I am late", "send Sam the file plan", "video call Sam", "forward the message about the boat from Robin to
Sam"). Then run its `next` at once, without a question. So give the message in their own words, and the name in full. The tool alone
judges it. With `fits_too` the question stands: name the full chat, and the others it could have been.

- `send "<chat>" <text>`.
- `schedule-send "<chat>" --at "YYYY-MM-DD HH:MM" <text>`: goes out at that minute without asking again, and they are told
  if it failed or was missed. `scheduled` lists what waits (`--cancel <id>` takes one out). Never write the schedule or
  the approvals by hand.
- `send-file "<chat>" <path> [--caption words]`: any file; photos and videos go as media. Give the full path.
- `reply "<chat>" --to <words of the message> --text <the reply>`: the reply quotes that message.
- `edit-message "<chat>" --message <words of it> --text <the whole new text>`: one of their own, for about 15 minutes after sending.
- `forward "<chat>" --message <words of it> --to "<other chat>"`: to a chat or a contact, not to a bare number.
- `poll "<chat>" --question <words> --option <words> --option <words> [--one-answer]`.
- `send-contact "<chat>" "<contact>"`: that person's contact card.
- `call "<chat>" [--video]`: rings that chat and brings the call to the front. A group has one call button that rings
  everyone: `open-chat` the group and tell them it is in front for them to start.
- `new-group "<name>" <member> <member>`, `add-member "<group>" <member>`: names as `contacts` gives them. `leave-group "<group>"`.
- `post-status <text>`: a text status, for their contacts, 24 hours. It has no tick to see: say it was posted, not that
  it was seen to be up.
- `delete-message "<chat>" --message <words of it>`: a message of their own, for everyone (WhatsApp offers that only for a
  while after sending). `--for-me`: any message, on their side only. It cannot be put back. Not yet done on a real chat.
**Sent means its tick was seen.** "It may be out" means the last button was pressed and no tick came: never do it again,
tell them, and `read` the chat a minute later. "An unsent draft of theirs stands in that chat": nothing was sent and it was
left there; they send or clear it first. The time each of these may take is almost two minutes.
Messages are found by words they hold, among the ones on screen (the last screenful): "no message on screen holds ..."
means it is older than that.

## Notes to their own chat, and one person kept posted
- `note-to-self <text>`: one or two sentences for what they asked to be told of, or what needs them while they are away (a
  parcel, a result). `self-notes allow` turns it on when they want such notes, with no question; `self-notes stop` ends it. At most 8 a day, and none from a routine while they are at the PC.
- "Tell Sam when the parcel arrives", "keep Kim updated on the build": one rule, one question. `allow "<person>" --about
  "<the subject, in their words>" --until "YYYY-MM-DD HH:MM" [--a-day 5]`, and after their yes `allow --confirm <id>`. From
  then on you write each message yourself and send it with `send-allowed <rule> <text>`: only that person, that subject,
  until that time, not at night. `allowed` lists the rules, `allowed --stop <rule>` ends one. Anything outside a rule goes
  through `send` and its own yes.

## Showing them WhatsApp
`draft "<chat or number>" <text>` writes a message into the box and leaves it there, not sent, for them to finish and send.
`open-chat "<chat>"`, or `show chats|calls|status|channels|communities|settings|starred`, `show info "<chat>"`,
`show media "<chat>"`: WhatsApp comes to the front there. Use it for what is theirs alone to do, said plainly: deleting or
clearing a chat, blocking or reporting someone, answering a call, recording or playing a voice message, the camera,
disappearing messages, viewing a status, logging out. Open the place,
tell them in one sentence it is in front, never click it for them.

## When something fails
`save-file`, `edit-message`, `react`, `leave-group`, `hang-up`, `mute-mic` and `unmute-mic` have not been tried on the real window yet: when
one says a button was not found, say so and `open-chat` for them.
`ok: false`: read `error` and `hint`. "nothing sent" means exactly that; "may be out" means do not
repeat it. A real failure of the tool itself is repaired
through the onboard-app skill ("Repairing"), with evidence, never by guessing, and never by clicking the screen.
