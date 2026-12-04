# Talking reels: setting them up, the Mac's Speech Recognition box, and a PC

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. Everything else about a talking reel (the cut, placing the photos, the page, Make it in CapCut) is in `parts/talking-reel.md`. When they ask what something on the talking reel page does or says, read `parts/pages/talking-reel.md`.

## "Set up talking reels"

Turning their talking into words is done by the Mac's own Speech Recognition, in a small app the Assistant builds on their Mac the first time (the Mac calls it Assistant Transcriber: that is the name in the Mac's box and in System Settings). Building it needs one free piece from Apple (its Command Line Tools: the same piece a Mac's Python comes with, so most Macs running the Assistant already have it). When it is missing, the page says "Talking reels need one more thing from Apple on this Mac before the first one. Tell the Assistant: set up talking reels."

1. `talking_rec.py setup --check`. It says, for you: whether Apple's tools were found, whether the small app that listens is built, and what the Mac last said about Speech Recognition. It sets nothing up.
2. **Everything found and built:** "Nothing to set up: it is ready." Say "Talking reels are set up. Press Edit my video on the page." and stop.
3. **Otherwise `talking_rec.py setup`.** It builds the small app and says "Set up." Then: "That's done. Press Edit my video on the page. The first time, your Mac will ask once if Assistant Transcriber may use Speech Recognition: press Allow in that box."
4. **If it stops because Apple's tools are not on this Mac,** ask first, with buttons: "Your Mac needs one free piece from Apple for talking reels. I can bring up Apple's window for it. OK?" [Yes, bring it up] [Not now]. **Never run `xcode-select --install` without their yes:** it puts Apple's own install window on their screen. On yes, run it once, and say: "A window just popped up from Apple: click Install, then Agree. It takes five to ten minutes. Tell me when it says it's done." Then stop and wait. When they say it's done, run `talking_rec.py setup` again.
5. **Any other stop** names what is in the way and what to ask them for (Apple's licence not accepted yet: open Xcode once and agree; Apple's tools older than this macOS: run Software Update). Say it in one plain line. When it says the Mac's own words are at the end of the talking log, read the log's last lines and tell them plainly what is in the way; don't send them round again with nothing changed. Their photo reel, carousel and stories are not affected, and say so.

`STOP: a talking video is being turned into a script right now`: that job does the setup itself. Wait for it, then `setup --check`.

Never send them to a terminal, a download page or anything else to install.

## When the Mac asks

The first time a video is turned into a script, their Mac asks: Allow "Assistant Transcriber" to access what is said using speech recognition? with two buttons, Don't Allow and Allow (seen Nov 12 on macOS 27.2). **That box is theirs to answer. You never click it, and you never use computer control on any system box or on System Settings.** The page says what is happening while it waits; if they ask you, say the same in your own line:

- **The Mac is asking:** "Your Mac is asking if Assistant Transcriber may use Speech Recognition. Press Allow in that box and it carries on. The box may be behind this window."
- **They ask about "sent to Apple":** the box says "Speech data from this app will be sent to Apple to process your requests." That sentence is Apple's, the same on every box like this. Say: "That's Apple's wording on every box like this. The Assistant only asks your Mac to do it by itself, and stops if your Mac can't." Never say nothing is sent, and never say it is fine to ignore the box: say what the Assistant asks for, and that the choice is theirs.
- **Nobody answered, so it stopped:** "Press Edit my video again, and press Allow when the Mac asks."
- **They said no, or it is switched off:** the Mac never asks twice. "Open System Settings, then Privacy & Security, then Speech Recognition, and switch on Assistant Transcriber. Then press Edit my video again."
- **Dictation is off:** "Open System Settings, then Keyboard, and switch on Dictation. Then press Edit my video again."
- **Screen Time or a work profile holds it off,** or **this Mac can only do it by sending the sound to Apple:** it can't be done on this Mac, and the Assistant won't send their video's sound anywhere. Say so plainly; don't look for a way round.

The video itself is read as a file. The microphone is never used. The Assistant only asks the Mac to turn the talking into words by itself, and stops if the Mac can't.

## On a PC

What a PC changes for talking reels is also in `parts/on-a-pc/talking-reel.md`.

Talking reels aren't on a PC yet. The chooser's card and the page open there, and Edit my video answers at once: "Talking reels aren't on a PC yet: turning your talking into words needs a part only a Mac has today. Your photo reel, carousel and stories all work here." Say the same if they ask you, and never promise when it will come. `talking_rec.py setup` says "Not possible here" on a PC; don't try anything else.
