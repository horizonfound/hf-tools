# On a Windows PC: talking reels. Read with `parts/on-a-pc.md`, whose words, commands and `<scripts>` apply here.

Talking reels work on a PC as on a Mac, so `parts/talking-reel.md` is the way. Three things differ: one free add-on first, no Speech Recognition box (nothing on a PC asks them to Allow anything), and Make it in CapCut, which nobody has yet opened in CapCut for Windows (`parts/on-a-pc/reel.md` says what to say about CapCut there). **Their video and their voice stay on their PC.** English only.

## "Set up talking reels" on a PC

The page says it when the add-on isn't there: "Turning your talking into a script needs a free add-on on this PC first (about 600 MB, just once). Tell the Assistant: set up talking reels." Never run anything until they have said yes to the question below, and never ask it unless they asked for a talking reel.

1. `python3 "<scripts>/addons.py" check talking`. It changes nothing.
   - **READY:** "Talking reels are set up. Press Edit my video on the page." and stop.
   - **NOT POSSIBLE HERE** (a 32-bit PC): say the line it printed, and stop.
   - **WON'T RUN:** say which and why in one plain line, as it printed, and that talking reels can't be made on this PC; their photo reel, carousel and stories all work. Never ask, never add it again.
   - **MISSING:** ask, with the question tool, in the words of its ASK line, [Yes, add it (recommended)] [Not now].
2. **On yes:** say "Adding it now. It's a big download, so give it a few minutes." and run `python3 "<scripts>/addons.py" add talking` **in the background** (it can take half an hour on slow internet; they can carry on with anything else). When it ends with **READY**: "That's done. Press Edit my video on the page."
3. **On "Not now":** "No problem. Your photo reel, carousel and stories all work without it." Don't ask again until they bring it up.

**"COULDN'T ADD ..."**: say which and why in one plain line, as it printed. When the download stopped part way, it carries on from there: offer to run it again. When it couldn't reach the internet: once they are online. When the file isn't where it should be any more: don't offer to try again; tell them to let Horizon Found know. When Windows stopped it or won't let it run, that is the end of it: say so, never suggest switching off anything of Windows' own protection, and never try another way. Exit 2: another conversation is adding it now.

## When Edit my video stops

The page's own line says why. If they ask:

- **"Windows won't let the add-on ... run on this PC":** their PC's protection is stopping it. Say so; talking reels can't be made on this PC. Never try a way round.
- **"This PC is low on memory just now. Close a few programs...":** a photo editor or a lot of browser tabs, most often; then Edit my video again.
- **"That took too long":** an older PC, or a busy one. A shorter video, or trying again with other programs closed.
- **"I couldn't turn the talking into words just now":** try it once more; if it says it again, read the end of `logs/talking.log` in their `.studio` folder and tell them plainly what is in the way.

`talking_rec.py setup` and `setup --check` on a PC only say what is missing; they never add anything.
