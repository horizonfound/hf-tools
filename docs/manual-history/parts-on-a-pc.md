# History removed from parts/on-a-pc.md (Dec 3 trim)

Taken out of `plugins/the-engine/skills/studio-manager/parts/on-a-pc.md` (as of e3ef740) so Claude reads less on a PC. Every passage is verbatim, under the heading it came from. Claude never reads this file. Where a sentence was only partly history, the part that stayed in the instructions is not repeated here; the removed words are given with enough around them to find their place.

Every `[check on a PC]` marker (34 bare ones) was also removed from the instructions; the ones with words after the colon are listed under their headings below. They marked a guess about a PC's screens or behavior that nobody had yet checked on a real PC.

## (top of the file)

> **Nobody has run the Assistant on a photographer's PC yet (Nov 7, 2026).** The scripts' Windows code passes its tests on GitHub's Windows machines, and this part is written from Anthropic's, Microsoft's and Python's documentation (and Python's install manager's own code). But nobody has seen the Claude app on Windows run any of it. So everything on a PC is a first: if something looks off, say so plainly in one line ("This is new on a PC; tell me if anything looks off.") and never work around a script. [check on a PC] marks a guess about a PC's screens or behavior; [Dustin and Nicole to decide] marks a choice that is theirs, with the most likely answer written in for now.

(Replaced by: "**Everything on a PC is new** (the Windows code is tested, but has not run on a photographer's PC). If something looks off, say so plainly in one line (...) and never work around a script.")

## Python, the PC's one missing piece

- In step 2, after `run \`py install default\``: "(ten minutes again; python.org's own advice over relying on the automatic install)"
- "**What the first run does** (from Python's own documentation and its install manager's code; never seen on a real PC):"
- "[check on a PC: how long it takes, and whether a Claude that was already open sees the new Python]"
- On the Store line Windows prints: "a wording seen only on other people's pages [check on a PC]"
- "[check on a PC: that the icon by the clock has Quit, and whether the ✕ alone quits Claude]"
- "[Dustin and Nicole to decide: Python Install Manager is the smallest install the PC list found.]"
- After "Never remove or change it." and after "Then stop." in "Three cases that are different": "[check on a PC]"

## The words

- On the mic key: "That is Windows' own voice typing (Microsoft's help: Windows 10 and 11)" and "[check on a PC: whether it types into the Claude app's question boxes]"
- On the browser pane: "Ctrl+Shift+B opens it on Windows (Anthropic's documentation)"
- On Claude's update menu: "(Anthropic's documentation names Help > Check for Updates; the setup guide's drawing puts the three lines at the top left) [check on a PC: where the Help menu really sits]."

## Commands

- "Anthropic's documentation for Claude Code on Windows: it runs commands in PowerShell (PowerShell 7 if the PC has it, otherwise the Windows PowerShell 5.1 every PC has), and treats PowerShell as the main shell even when Git for Windows is installed; the Bash tool is there only when Git for Windows is. [check on a PC: that the Claude app's Code tab does the same as Claude Code on its own]"
- "What the documentation says that matters here:"
- On running in the background: "the PowerShell tool takes the same "run in the background" and time limits as the Bash tool, by Anthropic's documentation [check on a PC]."
- After the bullets on what they said, the curly quotes, the empty `""` and the network drive: "[check on a PC]"

## Pictures: one more free add-on

- On "Yes, add it": "pip should come with the Python that Python Install Manager installs (read from Python's build files, not stated in its documentation [check on a PC]); by Pillow's own pages, Pillow comes ready-made for Windows on ordinary and ARM PCs (nothing is built on the PC); and since Python is installed for this person only, it goes in for them only, no administrator." and "[check on a PC: how long it really takes, and whether Auto lets it run without asking]"
- "[Dustin and Nicole to decide: the Assistant adds it on a yes, as here, or the setup guide has them do it.]"
- iPhone photos: "Until that is decided [Dustin and Nicole to decide], when a step says a HEIC photo couldn't be read"
- RAW from other makers: "Written for, never tried on a real file (Canon CR2 and CR3 and a DJI DNG have been, on a Mac with its own picture tool switched off)."

## The backup

- Windows' own box: "[check on a PC: the box's exact words]"
- After "Nothing more to save.", after the `night.py` stop line, after "may not find their folders until it has its old letter again", after "usually gives it its old letter", after "while it works": "[check on a PC]"
- "[Dustin and Nicole to decide: what to offer here, and which one is recommended.]"
- A Studio File with no name: "(set up before Nov 6, or with an older note such as ..."
- A rename stops on an open photo: "(as on a Mac; never yet seen on a PC)"

## Pages, the pane, folder windows

- After "It's in the pane beside the chat.": "[check on a PC]"
- Windows Security box: "(Windows asks once when a program starts listening for connections; whether it does for one that listens only on this PC, as the Assistant's pages do, nobody has written down) [check on a PC]" and, after "never change Windows' settings for them.": "[check on a PC]"
- "its little server has stopped [check on a PC: whether a page server keeps running after the command that started it ends]."

## Bringing finished photos in

- "[Dustin and Nicole to decide: whether Pictures in OneDrive is offered at all.]"
- "[check on a PC: that they open in front of the Claude app]"
- "**The home page's four photo tiles (Reels, Carousels, Stories and, since Nov 30, Post kits) and + A new shoot (Nicole's v30, Nov 22)** work the same on a PC, with three differences, none tried on a PC yet:" and "(the five starter photos a brand-new Assistant shows are framed by Nicole's own numbers, so those look the same on a PC)"
- "**The box that adds photos (+ New post kit, + A new shoot, + Add photos, + Single post; Nicole's v35, Dec 1)** works the same on a PC, with these differences, none tried on a PC yet:"

## The reel

- The song: "(it reads every test song on GitHub's Windows machines, with each beat in the right place; never yet on a photographer's PC)" and "[check on a PC]" and "whether a PC gets that add-on is [Dustin and Nicole to decide]."
- Screen recording sound: "[check on a PC]"
- Footage: "[check on a PC]" (twice more), "[Nicole to word it]", "**Save my video (a B-roll reel's finished MP4, Nicole's v27) isn't on a PC yet either:**", "**The page tells them before they press anything (Nicole, Nov 23: "Make sure it states that so theyre aware if they have a PC"):**"
- CapCut open and waiting, can't tell whether open, Open in CapCut, the pages that move photos: "[check on a PC]"
- "**CapCut on a PC has never been tried.** The Assistant knows where CapCut for Windows keeps its projects, but nobody has seen CapCut for Windows open one the Assistant wrote, and some versions may lock their project files."

## Post kits

- After the three cards and after the pieces: "[check on a PC]"

## Ideas and Your posting calendar (v38)

- The heading's "(v38)", and the line's opening marker: "<!-- # ours (v38 fix) -->"
- "Two things still need the Mac's own tools, as before:" (the words "as before")
- At the end: "[check on a PC]"

## The designer (laying out a carousel's slides)

- "None of it has been seen on a real PC. [check on a PC]"

## Finding photos by what is in them

- "(since Dec 1 the page carries no such line on any computer)"
- "None of this has been tried on a PC."

## The words page and posting-day reminders

- "None of it has been tried on a real PC yet."

## Everything else

- The phone tap: "nothing in Anthropic's documentation says it works differently on a PC." and "[check on a PC]"
- Permission: "(Anthropic's documentation: Auto shows only with a recent model)" and "[check on a PC]"
- Instagram grid: "[check on a PC]"
- Lightroom: "A backup writes nothing beside a photo any more (since Nov 23); a backup made before then may have left a small "sneak peek" sidecar file"
