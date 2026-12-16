# Post kits that point at their photos: an unplugged drive, Find my photos

Part of the Assistant's instructions. SKILL.md's checks, rules and way of talking apply here too.

**What a new post kit is.** A post kit made in the New post kit box (+ New post kit, + Build a new post kit, `new_kit_box.py new`) uses their photos and videos where they are: nothing is copied or moved. Its folder holds only hidden records and small copies, so its pages, ideas, the calendar, the grid and Your library look the same with the drive unplugged. + Add photos and videos on it points too. Older post kits that hold copies (+ Add photos still copies there), and kits made from a backed-up shoot's export folder, are as they were. `kit_points.py status "<kit>"` says which kind a kit is and how it stands.

**The drive must be plugged in to make anything from the full-size files:** Make my reel, Save my video, the talking reel's Make it in CapCut, Save slides, Save stories, the footage look, `kit.py build`, a single post made from those photos, a photo sent to Canva; and while they work in CapCut, which uses the files where they are, until they have exported. With the drive out everything else goes on: every page opens, every number, pick, clip, design and idea stays, drafts of ideas are made, days and grid photos can be picked.

**What they see, and what you say.** A strip under the page's top bar, for example "Your photos for Rachel Family are on G PAPA. Plug it in to keep going." A command that needs the files prints `STOP:` and the same line and writes nothing. Say the line (never a path); once it is plugged in, run the same thing again: nothing to redo. Other lines:
- **"The Assistant can't find ... where they were"**: the folder was moved or renamed. **Find my photos** (on the post kit page, and on the strip): they pick the folder the photos are in now; each file is matched by name, size and its first megabyte; it says how many were found and which weren't. A photo saved again before the folder moved is found by its name when it is the only file of that name there; it then shows as saved again, and **Use the new versions** takes it. Twice changes nothing. From the chat, once they have told you the folder: `kit_points.py find "<kit>" "<folder>"`.
- **"... saved again since you added them"**: **Use the new versions** (or `kit_points.py accept "<kit>"`); the numbers stay.
- **"... are in iCloud"**: the Assistant has asked for them; try again in a moment (on a PC: open them once in File Explorer).

Renaming a shoot's folder, or joining shoots, takes the post kits along. Renaming a shoot's files is refused while a post kit uses them; say its line. Never move, rename or copy their photos to make a kit work.
