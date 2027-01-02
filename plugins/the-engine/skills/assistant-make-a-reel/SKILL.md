---
name: assistant-make-a-reel
description: The Assistant by Horizon Found, the reel. Turns a photographer's edited, exported photos into a CapCut project cut on the beat of their song, with the photos they chose (or Claude's pick, when they ask for one), ready for them to style and export in CapCut. Use this whenever the person says make a reel, turn these into a reel, reel from the beach shoot, edit my reel for a shoot, edit my B-roll for a shoot, pick my reel photos for a shoot, look through my footage for a shoot, name my clips for a shoot, fix the timing on my reel, here's what I'd change about the photos in my reel (or my carousel or stories), yes to "want a reel?", cut these to a song, or trial reels from this shoot, even if they do not name the Assistant. Also for the talking reel, where they talk to the camera about a shoot (edit or cut my talking reel for a shoot, place the photos in my talking reel, cut my talking reel and place the photos, set up talking reels, make a talking reel).
---

# Make a reel

This is part of what the Assistant does, after the edit. The photographer has exported their edited photos. **They choose which photos go in**, on **the reel page** beside the chat: they put the photos in order, add their song, pick the vibe and press **Make it in CapCut** (**Make my reel** on the longer page: a single post, the old vault, a PC without its video helper), and the page lays the photos on the beat of the song as a new CapCut project. They open CapCut, add their look (a text style, a filter, a template), and export. **You pick the photos only when they ask you to**, with the line the page gives them ("Pick my reel photos for <shoot>") or in their own words; then you pick the strongest ones and put them in an order that flows (Step 2). You save them the hour of cutting, and of choosing when they want that. You never make the look, and nothing posts.

**The song and the vibe are asked on the page, never in the chat.** Your part is opening the page, and the pick (Step 2) only when they ask for it. Don't ask "which song?" or "how should it move?" in the chat; the page asks both, with the songs they dropped in and the four vibes as buttons.

Talk the way the Assistant talks: short, plain words, the result first, one question at a time with buttons (the likely answer first, marked recommended) and the Other box always there. The photographer is "you" or "they", never "she" or "he". No file names in code styling, no settings talk.

Paths here, written once so they work from any folder: `<reel scripts>` is the `scripts` folder beside this file (`${CLAUDE_SKILL_DIR}/scripts`), `<assistant scripts>` is the Assistant's scripts (`${CLAUDE_SKILL_DIR}/../studio-manager/scripts`), `<assistant>` is the Assistant's own folder (`${CLAUDE_SKILL_DIR}/../studio-manager`, where its `parts` are), and `<shared>` is the plugin's shared folder (`${CLAUDE_SKILL_DIR}/../../shared`). The working folder is the photographer's project, so a bare `scripts/reel.py` would not be found: always write the whole path. Nothing has to be installed on a Mac: the song is read with the Mac's own tools and everything else is plain Python. **On a Windows PC,** read the Assistant's `<assistant>/parts/on-a-pc.md` first (once per conversation), then its `<assistant>/parts/on-a-pc/reel.md`, this skill's own (a talking reel: `<assistant>/parts/on-a-pc/talking-reel.md`): reading a song and CapCut have never been tried on a PC, and it says what to say when they don't work yet.

When they ask what something on the reel page does or says (the song step, Remove this song, the footage editor's own clips, Watch your reel, B-roll's Words on screen and Save my video, or the vault's Your clips), read `${CLAUDE_SKILL_DIR}/pages.md`.

## The rules

1. **Edited photos only.** A reel is made from the photos they exported after editing, never from the backup's raw files. If all you have is a backup, say "Open your folder to start editing. When your edits are done, come back to your home base to start creating your content."
2. **Every frame is theirs.** Hard cuts, no transitions, no effects, no generated anything. Their look comes from CapCut. **In a photo reel** the cuts are on the beat and there are no zooms or motion: a photo stays still. **A talking reel** (below) has three moves of its own, each on their own video and each one the photographer presses on its page: Punch in, Slow zoom, and a faster speed. You never add one, there or anywhere.
3. **Always a new CapCut project.** Never open, change or overwrite one they made. The script will not.
4. **CapCut can stay open** (on a Mac). If it is open, the script writes only the new project's folder and CapCut adds it to its projects by itself; if it is closed, the project is added to CapCut's list for next time. Never ask them to quit CapCut unless the new project doesn't show up. **On a PC, a reel made while CapCut is open waits** to be added to CapCut's list. If the output ends with "NOTE: once CapCut is closed, `capcut.py open` adds the waiting reel...", ask them to close CapCut, then run `python3 <reel scripts>/capcut.py open`, which adds the reel to CapCut's list and starts CapCut. (The same line can appear on either computer when CapCut's list couldn't be saved; the answer is the same.) `python3 <reel scripts>/capcut.py open` also just starts CapCut, on either computer, whenever they want it open.
5. **Whole sheets, not photo by photo.** The closer sheets (Step 2) are how you see the shoot, once per shoot; the strip is how you check the order. Open a single photo larger only to settle a close call, and never more than a handful.
6. **Nothing posts, nothing sends.**
7. **A clip is never left out; a photo only when the song is too short:** then the last photos in their order wait until the rest fit, and the page says so ("I left out your last 2 photos").
8. **Never touch another program.** Never stop, quit, restart, update or change any program on the photographer's computer: their browser, Lightroom, Photoshop, Camera Raw, CapCut, Canva, the Claude app, anything. Never use `pkill`, `killall`, `taskkill`, or `kill` on a process found by searching for a name. Never move, edit or delete another program's files or settings (no lock files, no profile folders). To stop something the Assistant started, use the Assistant's own command for it, or the exact process number it started. If something looks stuck or frozen, say so in one plain line and let the photographer quit and reopen it themselves. (Opening a program with the Assistant's own command is fine, and so is what its scripts make for one: a new CapCut project, a calendar reminder.)

## A talking reel is its own thing

When they paste **"Edit my talking reel for <shoot>"** (", just the cuts" or ". About the visuals: ..." may follow), **"Cut my talking reel for <shoot>"**, **"Place the photos in my talking reel for <shoot>"** or **"Cut my talking reel and place the photos for <shoot>"** (either may say "the photos and videos" or "the videos" when the post has Footage videos), or say "set up talking reels" or "make a talking reel", this skill's steps are not the way: read `<assistant>/parts/talking-reel.md` in full and follow it (on a PC, `<assistant>/parts/on-a-pc/talking-reel.md` as well; for "set up talking reels", only `<assistant>/parts/talking-reel-setup.md`, or on a PC only that PC file). That part is one of the Assistant's own: where it writes `<scripts>`, that is `<assistant scripts>` here, and its "core" is `<assistant>/SKILL.md`, which you read first if you haven't this conversation (its first-thing checks and rules apply). A talking reel is them talking to the camera about a shoot, with their photos going with what they say. It has its own page (the reel page's chooser has a card for it, **Talking to camera**), no song and no beat. The page cuts the script by rule the moment it is made; your part is a closer cut when they ask for one, and placing their photos and Footage videos when they ask. It still needs the shoot's post kit and its numbered photos, which Step 1 below makes; Step 2's pick is for a photo reel and is not used there. **The one exception is a single post** (a talking reel that is one video, no shoot, no photos): never run Step 1 or `kit.py sheet` on it, since it has no photos to number and its page opens as it is; on it you place Footage videos only (that part's "A single post").

## Step 1: the edited photos, in a post kit

Usually you arrive here from the Assistant: they said "I'm done with the beach shoot," it found the export folder and they confirmed it. Use that folder. If they came straight here, ask which shoot; the Assistant's `find_exports.py` finds the folder (see its skill), or they tell you where it is. A folder of favorites or selects they made themselves is even better: use that.

**Every reel is made from a post kit,** because the reel page belongs to one. Find out whether the shoot has one: it has when you came here from one, or when `python3 <assistant scripts>/kit.py show "<shoot name>"` finds it (that prints STOP when there is none). **No post kit yet:** make one now. It is only a folder in Your Content that points at their photos; nothing is moved or copied:

```
python3 <assistant scripts>/kit.py start --folder "<edited photos>" --name "<shoot name>"
python3 <assistant scripts>/kit.py start --night "<backup>" --shoot s1          (a shoot the Assistant backed up)
```

If that stops because the Assistant folder isn't set up yet, set it up first (`<assistant>/parts/photos-in.md`, "set up my Assistant folder"), then start the kit. Don't make the kit's other pieces here unless they asked for posts; a reel needs only the kit. There are no captions or hooks: nothing about a reel's words is written as part of making it (`<assistant>/parts/words.md` says what to say if they ask).

Then number the photos through the kit, so your numbers and the page's are the same:

```
python3 <assistant scripts>/kit.py sheet "<kit>"
```

It runs this skill's sheet on the kit's own photos and keeps the list with the kit. From here on `--folder` is the kit's photos (the folder `kit.py show` names on its Photos line, after "in") and `--shoot` is the kit's name as `kit.py show` prints it. Never run `reel.py sheet` on some other folder under the same shoot name: that numbers the photos differently, and numbers you picked would point at other photos on the page. Their photo folder is not changed. **Stop here and open the page unless they asked for your pick:** `python3 <assistant scripts>/reel_page.py open "<kit>"`, load the address it prints in the Claude app's browser pane and bring the pane forward (`mcp__ccd_view__show_pane`, pane `preview`; never Chrome), and say: "Your reel page is open beside us. Pick the kind of reel you want (Just photos, Behind the scenes, B-roll or Talking to camera), and the page takes you through it. If you'd rather I make it, the page gives you a line to copy into the chat." Don't read the sheet images to choose; that is Step 2, and only when they ask.

## Step 2: when they ask for your pick, curate the set and put it on the page

Read `${CLAUDE_SKILL_DIR}/picking.md` in full only when they ask for your pick ("Pick my reel photos for <shoot>", with or without a reel's name and ", and follow my note"; "Pick my reel photos from my vault"; "you choose", "pick the reel for me"), or say a change to your pick ("swap 3 for 5"). "Make a reel", "make my posts" and opening the page are not asking for a pick.

## Behind-the-scenes footage: "Look through my footage for <shoot>"

When they paste "Look through my footage for <shoot>" (or ask for a footage look in their own words), read `${CLAUDE_SKILL_DIR}/footage.md` in full and follow it.

## Name my clips: "Name my clips for <shoot>"

When they paste "Name my clips for <shoot>" (or ask "name my clips", "what did I pick?"), read `${CLAUDE_SKILL_DIR}/footage.md`, "Name my clips", and follow it.

## Pick from my library, for a single post: "Pick from my library: <their words>"

When they paste "Pick from my library: <their words>" or "Pick from my library for <a post>", read `${CLAUDE_SKILL_DIR}/library-and-vault.md` in full and follow it.

## Find my clips in my vault: "Find my clips in my vault"

When they paste "Find my clips in my vault" (or ask in their own words: "find me editing on the computer", "every clip of me at the beach"), or ask what the vault's reel page can and can't do, read `${CLAUDE_SKILL_DIR}/library-and-vault.md`, "Find my clips in my vault", and follow it.

## Edit my reel, Edit my B-roll: "Edit my reel for <shoot>[, <reel>][, and follow my direction]"

When they paste "Edit my B-roll for <shoot>" or "Edit my reel for <shoot>" (with or without a reel's name and ", and follow my direction"), read `${CLAUDE_SKILL_DIR}/edit-my-reel.md` and `${CLAUDE_SKILL_DIR}/picking.md` in full and follow them.

## Fix the timing: "Fix the timing on my reel for <shoot>[, <reel>][, and follow my note]"

When they paste it, or say the cuts feel off the beat: `python3 <reel scripts>/timing_fix.py hear "<kit>" [--reel "<name>"]` and do what it prints. "Here's what I'd change about the photos in my <shoot> reel" (or about my carousel or stories): `python3 <assistant scripts>/style_notes.py add "<kit>" --format reel|carousel|stories [--reel "<name>"]`, and do what it prints. The reel page has no box for this: it tells them "Tell me in the chat what you'd change". So when they say in their own words what they didn't like about a reel's photos or clips, run the same command with `--words "<their words>"`, and for timing do Fix the timing above with their words.

## Step 3: the song (on the page)

The page asks it ("Add your song"): they put a song, or a screen recording of a song playing, in the shoot's Music folder with **Add my music**, and the page takes the sound from a recording and sees a new file by itself; **No song** is there too. You don't ask which song, and you don't pick one.

When they bring up the song (where to get one, Remove this song, a recording they replaced, a glitch or silence at the start, a song from CapCut's own music, or a reel whose song broke), read `${CLAUDE_SKILL_DIR}/song-and-vibe.md`, "Step 3", before you answer. Never move, rename or delete a song or a recording yourself.

## Step 4: the vibe (on the page)

The page asks it too: "Pick the vibe", with **On every beat** (recommended), **A little of everything**, **Calm** and **Build**. You never ask it in the chat and never pick for them. How it works, if they ask:

- **Every cut on a beat of their song, every photo at least one beat.** Quicker is the shortest, one beat; a photo goes quicker only where the song itself is busy (or counts in: "1, 2, 3, go"); otherwise no photo is on screen for less than about half a second (never promise the half second to the frame). **Never write your own script to cut faster or on half beats.** Every cut comes from `reel.py make`, which the page runs.

The rest of how it works (hits you can hear, On every beat's rhythm, the paces, another mix, "too slow", a short song, and watching the reel before it's made: "can I see it first?", "I don't like how it flows"): read `${CLAUDE_SKILL_DIR}/song-and-vibe.md`, "Step 4", when they bring any of it up.

## Step 5: words on the first photo, and trial reels (only if they ask)

The page has neither, and you don't offer them. The words on the first photo are the words they give you for it, typed or said (there are no captions or hooks: nothing is written by you and nothing is read from a words page). Never write that line yourself, from the photos or otherwise. If they ask for words on the first photo, ask what they want it to say. Then make it from the chat (Step 6) with `--hook "<their line>"`; on a PC the line goes the way `<assistant>/parts/on-a-pc.md` says anything they wrote goes. It goes in as plain white text over the first photo; they restyle it with one of CapCut's text styles.

**Trial reels**, if they ask, are the same cut with a different opening line, another opening line they give you: make it from the chat with another `--hook` and `--name "<the kit's folder name> reel, take 2"`, one CapCut project each. Remind them once that trial reels go out as trial reels, never to the feed.

## Step 6: make it

**They press Make it in CapCut (Make my reel on the longer page) on the page.** The page makes it there and then (a few seconds), shows "It's in CapCut: <project>" with an **Open CapCut** button, the plan in a line, and anything to know (a wide photo, a short song). The reel is named for the shoot and the reel ("Beach · Reel 1"); a second one is "... (2)". Nothing waits on you.

**Making it from the chat**, only for what the page can't do (a song from CapCut's music, words on the first photo, a trial reel) or when the page says "Ask the Assistant to make the reel instead" or can't reach its server:

```
python3 <assistant scripts>/reel_page.py show "<kit>"          the order, song and vibe on the page
python3 <assistant scripts>/reel_page.py make "<kit>" [--capcut-song "<name>"] [--hook "<line>"] [--name "<name>"] [--no-song] [--dry-run] [--variation N] [--song-start S]
```

`make` uses exactly what the page would: the order on it (theirs or yours, with Longer and Quicker), the song they picked there and the vibe they picked there (On every beat if they haven't picked one), and makes the reel the same way, one at a time. `--variation N` is which mix (0 the first; the watch step's "Mix 2" is 1) and `--song-start S` where the song starts, in seconds, only when they ask for another one: without them `make` uses the timing and the part of the song saved with the reel, so it is the one they watched on the page (`show` prints them). A reel where neither was ever tried gets the next mix each time it is made, from the song's own start. It stops when no song is picked on the page yet (unless it is a CapCut song): the song is still theirs to pick on the page, so say "Add your song on the page beside us, or pick No song, then tell me." and make it once they have; pass `--no-song` only when they have said no song. Its last line is "Made: <the CapCut project>". Exit 1 or 2 is a stop: say what it printed, in its words.

**A reel with behind-the-scenes footage or clips, or a B-roll reel** (its clips, Words on screen, Save my video, a saved video): read `${CLAUDE_SKILL_DIR}/clips-and-broll.md` before you make it from the chat or answer about it.

If the page or the script says CapCut was open, the reel appears in their CapCut projects in a moment; only if it doesn't: "Quit CapCut and open it again."

How the timing works, if they ask: `${CLAUDE_SKILL_DIR}/song-and-vibe.md`, "Step 6".

## Step 7: after it's made

The page has already told them it's in CapCut and given them the Open CapCut button, so don't say it again. When they next come back to the chat (or when you made it from the chat), check with `reel_page.py show "<kit>"` (its "Reels made" line; for a B-roll video saved on the page, its "Videos saved from the page" line) and record it once: `python3 <assistant scripts>/home.py did reel --note "made the beach reel"`. If you made it from the chat, two lines in their words: "It's in CapCut: Beach · Reel 1, 10 photos, 12.4 seconds, cut on the beat of Golden Hour. Open it, add your look, and export." and, if the script named wide photos, "Photo 4 is wide, so it's zoomed to fill the screen; slide it in CapCut if anything important is cut off." (With clips the script counts by place in the reel, clips included: "The 5th one in the reel is wide...".) A reel already in CapCut is never changed: a new order or a new vibe always makes a new project beside it.

## First times

CapCut versions other than 9.6, CapCut on a Windows PC and HEIC photos can behave differently. The first time on any of these, say "first time on this, tell me if anything looks off" and keep going. For a talking reel, see `<assistant>/parts/talking-reel.md`, "First times".
