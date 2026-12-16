# On a Windows PC

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. **On a PC, read this once per conversation, before the first command,** and keep it in mind for every part you read after it: the parts were written on a Mac and say "Mac", "Finder" or a Mac command in places. This is how each of those works on a PC. `<scripts>` here is the Assistant's `scripts` folder, beside this `parts` folder (also when the reel skill sent you here).

**Everything on a PC is new** (the Windows code is tested, but has not run on a photographer's PC). If something looks off, say so plainly in one line ("This is new on a PC; tell me if anything looks off.") and never work around a script.

The photographer may be following the PC setup guide (the PDF "The Assistant - Setup Guide for PC"). Where this part gives words to say, the guide tells them to expect those words, so keep them as written: "Your PC needs one free piece from Microsoft" and "It's called Pillow, and I can add it now".

## The first conversation on a PC, in order

From nothing (a PC that has never run the Assistant), the first conversation goes in this order, one thing at a time, and each step below says what to do:

1. **Read this part** (done, if you are reading it). It needs no Python.
2. **Python.** Find it, or ask them to add it ("Python, the PC's one missing piece" below). If it isn't there, that is the whole conversation: the Store, then they close Claude and come back.
3. **Python's first run.** The first time anything runs Python, Python downloads and sets itself up, which can take a few minutes. That happens inside step 2's first command; nothing to say about it unless it fails.
4. **What kind of computer:** `python3 "<scripts>/this_computer.py"` (below). It says whether the pictures add-on (Pillow) and its two helpers are there.
5. **The first-thing checks** from SKILL.md (`edit_queue.py offers --mark`, `updates.py check`, `home.py pending`; never the reminders, which the chat no longer opens with).
6. **Pillow, on a yes,** only when step 4 said "Pillow (pictures on a PC): not here" and this is their very first hello: `python3 "<scripts>/home.py" hello` (without `--mark`; it only reads) says `"stage": "first"`. Ask it now, before the hello, in the first-hello words ("Pictures: one more free add-on" below has the words and the buttons), so their setup is finished in one sitting while they have the guide open (the one yes covers Pillow and its two helpers). The setup guide's Step 6 tells them this question comes right after hi. If they say "Not now", don't ask again at a later hello; it is asked again before the first step that needs pictures, as that section says.
7. **The hello,** as `parts/hello.md` says: the home page in the pane, then `home.py hello --mark` and its words.

If what they first said was not "hi" ("backup now", "make my posts"), steps 1 to 5 are the same, step 7 is what they asked for, and the Pillow question comes when that needs pictures (a backup and posts both do), as "Pictures: one more free add-on" says.

## Python, the PC's one missing piece

A PC comes with no Python. The Assistant needs Python 3.9 or newer. **The first Python command of every conversation on a PC finds it,** in this order, each one on its own, each with the longest wait the command tool allows (ten minutes, a timeout of 600000 ms), since the very first run downloads Python:

1. `python3 --version`. "Python 3.9" or newer: use `python3`, and you're done here.
2. Otherwise `py --version`. "Python 3.9" or newer: use `py`. If `py` answers instead that no Python is installed yet, or tells you to use `py install` (Python Install Manager is there, but its automatic install didn't run), run `py install default` (ten minutes again), then `py --version` again, and use `py`.
3. Otherwise `python --version`. "Python 3.9" or newer: use `python`.

Use the name that answered in place of `python3` in every command in these instructions, and in every command a script prints for you to run next. Then carry on with what they first asked, as if nothing happened.

**What the first run does:** the Microsoft Store puts in only Python's installer, Python Install Manager. The first time `python3` or `python` runs, it downloads the newest Python (about 37 MB) and sets it up for this person only: no administrator, no questions, and with no internet it uses the copy of Python that came with the Store app. That is why the first command may take a few minutes. If the photographer has just told you in this conversation that they added it, say one line first: "Getting Python ready. The first time takes a few minutes." Any question the installer asks (rare: replacing an install it finds broken) gets "no" by itself, because Claude's command tool gives a command nothing to read; never answer one for them. If the first command is cut off at ten minutes, say "Python is still setting itself up; that can take a while on a slow connection." and run it once more; if it is cut off again, say so plainly and stop.

**When none of the three answers with Python 3.9 or newer.** Windows answers `python3` and `python` with a line about the Microsoft Store (something like "Python was not found; run without arguments to install from the Microsoft Store..."), and `py` with "not recognized". That is not a problem. Say, in these words or close to them:

> Your PC needs one free piece from Microsoft that I run on. Open the Microsoft Store, search for Python Install Manager, and click Get (pick the one called Python Install Manager, not the ones called Python with a number after it). When it has finished, quit Claude: right-click its icon by the clock, bottom right, and choose Quit (the ✕ on this window may leave it running). Then open it again from the Start menu, and say hi again.

If they first asked for something else, the last words are that instead ("...and say backup now again"). Then stop and wait. Never send them to a terminal, a website or a download page, and never tell them to press Open in the Store (that opens Python's own setup questions, which they don't need). If they come back in this same conversation and say it's done, try the three again once; if one answers, carry on. If not, don't repeat the same words: say "Python is in, but this Claude can't see it yet. Quit Claude from its icon by the clock (or, if you already did, restart your PC), open Claude, and say hi again." And in a new conversation, when they say they have already added it and restarted and none of the three answers, say so plainly in one line and stop.

**Three cases that are different:**
- **Only an older Python answers** (3.8 or older, or Python 2): say "This PC has an older Python than I can use (version 3.8)" (the version it printed), then "Your PC needs one free piece from Microsoft that I run on..." and the same Store words. After they come back, try the three again; if only the old one still answers, say plainly that an older Python on this PC is in the way, and stop. Never remove or change it.
- **The installer says it isn't allowed to install** (its words mention automatic installs being turned off, or a policy): often a work computer's rule. Say: "This PC is set up not to add Python on its own, which is usually a workplace's rule. Whoever looks after this PC can add Python Install Manager from the Microsoft Store and let it install Python." Then stop.
- **Anything else goes wrong** on the way: say what it said in one plain line, and stop. Never try a fourth way to get Python.

## What kind of computer, and what it can see

Once per conversation, right after Python: `python3 "<scripts>/this_computer.py"`. It says Mac or PC, lists the drives by letter and any memory card, says where Pictures really is (Windows often keeps it in OneDrive), and which add-ons are there ("Pillow (pictures on a PC): not here" or its version). It changes nothing.

## The words

Wherever a part says:

- "Mac" or "this Mac": say "PC" or "this PC". "Finder": "File Explorer". "The Dock": "the taskbar".
- Cmd: Ctrl (undo is Ctrl+Z, paste is Ctrl+V). The Option key (held so a drag copies instead of moving): Ctrl. Return: Enter.
- "The mic key" (dictation): "the Windows key and H". That is Windows' own voice typing (Windows 10 and 11); it needs the internet and the cursor in a text box.
- The browser pane, if they can't see it: Ctrl+Shift+B opens it on Windows, or the Browser button at the top of the session.
- Claude's own menu for updates: the three lines at the top left of the Claude window, then Help, then Check for Updates.
- A drive: its name and its letter, the way `studio_file.py drives` prints it: "Big Kahuna (E:)". A memory card often has a name like EOS_DIGITAL, or none ("Card (F:)").
- `~/.studio/`, the Assistant's own folder: on a PC it is the `.studio` folder in their user folder, `C:\Users\<their name>\.studio\`. The scripts find it themselves; never ask them to look in it. When a part has you read a file in it yourself (`~/.studio/posting-url.txt`, `~/.studio/queue-url.txt`), use its full path: `python3 -c "import pathlib; print(pathlib.Path.home())"` prints their user folder once per conversation, and the file is in `.studio` inside it. Never write it as `%USERPROFILE%` in a command (PowerShell doesn't read that form; the setup guide uses it only in the folder window's address bar, which does), and never hand a script a path that starts with `~` on a PC (the PowerShell every PC has passes the `~` on as it is).

## Commands

Every command in the parts is written the way a Mac's command line reads it. **On a PC, run every command with the PowerShell tool.** On Windows, Claude runs commands in PowerShell (PowerShell 7 if the PC has it, otherwise the Windows PowerShell 5.1 every PC has), and treats PowerShell as the main shell even when Git for Windows is installed; the Bash tool is there only when Git for Windows is. Write every command so it works in PowerShell 5.1, the oldest one. Only when this session has no PowerShell tool and only a Bash tool (Git Bash) quote as on a Mac. What matters here: PowerShell's own startup settings are not loaded; `>` and `>>` write UTF-8 text; a command that waits for something typed gets an empty answer instead of waiting forever; and a search that finds nothing can show "Error: Exit code 1" without anything having failed. The rest, in PowerShell:

- **Double quotes around every path, and around anything with a comma in it** (`"s1=14,3,27,9,41,18"`, `--reel "7,2,11+,4,9-"`). PowerShell cuts a bare comma list into pieces. The scripts folder is in their user folder, and a user folder often has a space in it ("C:\Users\Jane Doe"), so `"<scripts>/night.py"` always goes in quotes too.
- **Quotes around everything that came from them, even one plain word:** a name, a shoot name, an Instagram handle, a caption, what they said. In PowerShell a bare word that starts with `@`, `$`, `#` or a bracket means something else: `--handle @horizonfound` hands the script nothing at all. In PowerShell these go in single quotes (see "What they said" below): `--handle '@horizonfound'`.
- **A path never ends in a backslash inside quotes.** A backslash right before the closing quote swallows the quote. Write a card or a drive as `"E:/"`, never `"E:\"`, and never a bare `E:` (Python reads a bare `E:` as "wherever I last was on drive E", not the top of it). Forward slashes work in any path on a PC. So the card from `studio_file.py cards` (`E:\   EOS_DIGITAL (E:)`) goes in as `--source "E:/"`, the same way every time.
- **One command per call.** No `&&` between commands (the PowerShell every PC has refuses it), no `| head` or `| tail` (PowerShell has neither), and no `\` at the end of a line to carry a long command onto the next: write it on one line.
- **Never stop a program by its name** (the rule "never touch another program"): no `taskkill`, no `Stop-Process -Name`, no `Get-Process ... | Stop-Process`. Only something you started, by its exact number: `Stop-Process -Id <number>`.
- **Running a command in the background** (the backup, a page server): the PowerShell tool takes the same "run in the background" and time limits as the Bash tool. Never add `&` or `Start-Process` yourself.
- **What they said about a card** (with "backup now", without being asked): write it word for word to a text file with your file-writing tool (for example `said.txt` in their `.studio` folder), then `client_note.py told --night "<backup>" --text-file "<that file>"`. It never passes through the command line, so nothing in it can change on the way. The same for what they say about a shoot for its post kit (`parts/post-kit.md`): write it to a file, then `kit.py told "<kit>" --text-file "<that file>"`.
- **Anything else of theirs, word for word** (`rename_shoot.py --name`, `posting_queue.py feed --handle`): in PowerShell, put it in single quotes, because inside double quotes PowerShell reads `$` and the backtick as instructions and the words would change. Inside the single quotes, double every apostrophe, straight or curly (`'Sarah''s twins turn two'`): PowerShell counts both kinds as quote marks. Write any straight double quotes in what they said as curly ones (“ ”): PowerShell 5.1 can lose straight ones on the way into a script, and curly ones keep the words the same. In Git Bash, quote as on a Mac.
- **A list for a script** (Canva's download links for `canva_kit.py fetch --urls`): save the list to a file and pass the file's path. The script takes either; on a PC the quotes inside a list can be stripped on the way in.
- **Never an empty `""` as a value.** The PowerShell every PC has drops it on the way into a script, which leaves the option before it with nothing after it, and the script stops. When there is nothing to give (no name yet), leave the option out.
- **A folder on another computer** (a network drive): give it by its drive letter when it has one (`"Z:/Shoots"`). In Git Bash never as `//server/share`: Git Bash changes a path that starts with two slashes on the way in (PowerShell passes it on as it is).
- **Opening an address in the default browser** (only ever where there is no browser pane, outside the Claude app): `python3 -m webbrowser "<address>"` where a part says `open` it.

## Pictures: one more free add-on

On a Mac, previews, contact sheets and the first-look photos are made with the Mac's own picture tool. A PC has none, so there they need one free add-on called Pillow. For camera RAW files the Assistant uses the small JPEG every camera tucks inside the RAW (what the back of the camera shows); the RAW itself is only ever read. Two small free helpers go with Pillow: one opens iPhone photos (pillow-heif), and one plays iPhone videos and takes stills from a video (imageio-ffmpeg). `addons.py` knows which are there and adds what is missing, from Python's own library and nowhere else. **Nothing is ever added without their yes,** and everything that doesn't need them works without them.

**When to ask.** At their very first hello, before it, when `this_computer.py` says Pillow isn't there (step 6 of "The first conversation on a PC"). And before the first backup, drop, post kit, reel page, carousel or story designer in any conversation: run `python3 "<scripts>/addons.py" check` first. It changes nothing.

- "READY": carry on. (The backup's preflight, `night.py --check`, says the same thing as a STOP when Pillow is missing: answer it the same way, below. So do the pages and `kit.py build` when it is missing: their words say this PC "needs one free add-on" (Pillow).)
- "MISSING", and Pillow is one of them: ask, with the question tool, in the words of its ASK line: "Your PC needs one more free piece so I can work with your photos. It's called Pillow, and I can add it now, with two small helpers for iPhone photos and videos (pillow-heif and imageio-ffmpeg). About 54 MB, a minute or two. OK?" At their very first hello, before you have introduced yourself, start it "Before we start: your PC needs...". Either way [Yes, add it (recommended)] [Not now].
- "MISSING", and Pillow is there (a PC set up before the two helpers were part of it): say nothing yet, and carry on. Ask in the words of the ASK line only when something they want needs one: an iPhone photo that couldn't be read, a video the reel page can't play, "look through my footage", "name my clips", a song this PC can't read. Once; after a "Not now", only when they bring it up.
- "WON'T RUN": that one was added and this PC won't let it run. Never ask for it again and never add it again. Say it in one plain line, only when what they want needs it ("Windows won't let the add-on that reads videos run on this PC, so I can't look through your videos here."), and carry on with what works. (Only if they say they have changed something on their PC since: run the `add` command it printed.)
- **On "Yes, add it":** run `python3 "<scripts>/addons.py" add basics` with the longest wait (a timeout of 600000 ms), and then carry on with what was next, without a line about it. Run it again if it is cut off: it adds only what is still missing. An open page sees it within seconds; reload the reel page if one is open.
- **"COULDN'T ADD ...":** it needs the internet, most often. Say in one plain line which one and why, as it printed, and carry on with what works. When it says Windows stopped it or won't let it run, that is the end of it: say so, and never suggest switching off anything of Windows' own protection, and never try another way. Exit 2 means another conversation is adding them now: give it a few minutes.
- **On "Not now", or when Pillow couldn't be added:** say in one plain line that photos can't be shown on this PC until it is added, and that you'll ask again when a step needs it; then carry on with anything that doesn't need pictures (the hello, the queues), and stop before anything that does. Never download anything else, and never work around it.

**"Set up my PC"** (they say it, because a page told them to): the same thing. Run `addons.py check`, ask its question, and add on their yes. READY already: "Your PC has everything it needs." and reload the page they were on. WON'T RUN: say which and why, as it printed; that is the end of it.

What a PC may not read, and what to say:

- **iPhone photos (HEIC).** With the helper they work like any photo (a reel on a PC takes them into CapCut as JPEG copies, in the CapCut project's own folder; the photo is never changed). Without it a step says the photo needs one free add-on (`pillow-heif`): ask, as above. On "Not now": "If you export them as JPEGs, I can use those."
- **RAW from Nikon, Sony, Fuji, Olympus, Panasonic or Pentax.** If a step says a photo had no picture inside it, say which, plainly; never guess.

## Pages, the pane, folder windows

- The pages work the same way: a little server on this PC, shown in the Claude app's browser pane, never in an outside browser like Edge or Chrome. If the tool that brings the pane forward (`mcp__ccd_view__show_pane`) isn't in this session, load the page in the pane and say "It's in the pane beside the chat."
- **A Windows Security box about Python and networks** may come up the first time one of the Assistant's pages starts. The setup guide tells them what to do; if they ask, say the same: "Leave Private networks ticked and click Allow access. It's for my own pages, which run on this PC only." If they clicked Cancel and a page then won't show, say so plainly and stop; never change Windows' settings for them.
- **The pane is blank, or shows a play button:** as on a Mac, load the page fresh (never press the play button; it is not the Assistant's). "Show the Assistant" means the home page. Ctrl+Shift+B opens the pane if it is closed.
- **A page that says it can't be reached:** its little server has stopped. Run the command that starts it again (`home.py url`, `serve_report.py "<backup>"`, `edit_queue.py serve`, `posting_queue.py serve`) and load the address it prints.
- **A folder button** opens File Explorer. If they say nothing opened, the window may be behind the Claude window: "Click File Explorer on the taskbar to see it."

## The rest, one file per topic

What a PC changes for one kind of request is in a file of its own in `parts/on-a-pc/` (from the reel skill, `<assistant>/parts/on-a-pc/`). Read the one you need when you reach that request, in full, after this part; everything above applies in it.

- For the backup on a PC, and for renaming or joining shoots after it (finding the card, drive letters, a drive with a new letter, staying awake, held-open folders, long paths, hidden folders), read `parts/on-a-pc/backup.md` when you reach it.
- For bringing finished photos in on a PC (where their posts live, OneDrive, the box that adds photos, the Single post box of + New single post, the home page's tiles and + A new shoot), read `parts/on-a-pc/photos-in.md` when you reach it.
- For a reel on a PC (the song, footage, B-roll, CapCut, the photo pickers), read `parts/on-a-pc/reel.md` when you reach it.
- For a talking reel on a PC, read `parts/on-a-pc/talking-reel.md` when you reach it.
- For post kits on a PC (the kit page's cards, the pieces, a kit folder too deep), read `parts/on-a-pc/post-kit.md` when you reach it.
- For ideas, Your posting calendar and the drafts on a PC, read `parts/on-a-pc/ideas.md` when you reach it.
- For the carousel and stories designers on a PC, read `parts/on-a-pc/designer.md` when you reach it.
- For finding photos by what is in them on a PC (search, Your library, single posts, lines and shoot notes), read `parts/on-a-pc/library.md` when you reach it.
- For Your grid and posting-day reminders on a PC, read `parts/on-a-pc/posting-queue.md` when you reach it.

## "What can't you do on a PC?"

When they ask what doesn't work on a PC (or "is there anything I'm missing?"), say it plainly, short, in these words or close to them. The list is the setup guide's own "Not on a PC yet" list:

> A few things don't work on a PC yet:
> - Posting-day reminders don't reach your calendar by themselves. I make a calendar file for it, and you add it to your calendar yourself, and again after any change. Check that it has an alert.
> - Saving a B-roll reel as a finished video. Saving a finished video isn't on a PC yet: it needs a part only a Mac has today. Make this one in CapCut works here, and your words go with it.
> - Photo tags for search. On a PC, search finds your photos by shoot name and by what I wrote about them when I looked at that shoot. A Mac also looks at each photo by itself and tags what is in it; a PC can't yet.
>
> And you're one of the first to use me on a PC, so the rest is new here too, CapCut for Windows most of all. If anything looks off, tell me.

Say only what they asked about when they asked about one thing ("can I save my B-roll as a video?": that line only). iPhone photos, iPhone videos, looking through footage and naming clips all work on a PC once the free add-ons are there ("Pictures: one more free add-on"): when they ask about one of those, run `addons.py check`, and if something is missing offer it rather than saying it can't be done. Talking reels work too, with an add-on of their own (`parts/on-a-pc/talking-reel.md`). Never promise when any of the list will come. RAW files from cameras other than Canon and DJI (Nikon, Sony, Fuji and the rest) are written for and never tried on a real file; mention that only if they shoot one of those.

## Everything else

- **The phone tap** (the notification tool, and Remote Control for the phone): works as on a Mac. The setup guide's optional page has them turn on "Connect new sessions to Remote Control" in Claude's Settings, under Code, and type the two `/config` lines; if they ask how, point them to that page of the guide. The PC has to stay on and awake with Claude open, and the tap is skipped while they are at the PC.
- **Claude keeps stopping to ask permission:** the word under the message box, at the right, has slipped back from Auto. Say: "Say yes to the one on screen, then click the word under the message box, at the right, and pick Auto." If Auto isn't in that list: pick the newest Claude in the list just left of it (Auto shows only with a recent model), or update Claude (the three lines at the top left, then Help, then Check for Updates; an older Claude on Windows also starts in Manual rather than Auto).
- **Reading their Instagram grid** fetches the pictures with curl, which comes with Windows 10 and 11.
- **Canva:** the same connector as on a Mac; for `canva_kit.py fetch`, the links always go in a file (see Commands).
- **Lightroom:** the same on both. A backup writes nothing beside a photo any more; an older backup may have left a small "sneak peek" sidecar file beside a few photos, which Lightroom reads on import and which is left where it is.
- **Anything else that stops by naming a Mac tool** (`sips`, `afconvert`, `osascript`, "the Mac's own..."): that step hasn't been switched over for a PC yet. Say plainly that this part isn't ready on a PC yet, keep everything as it is, and carry on with what does work. Never write your own replacement.
