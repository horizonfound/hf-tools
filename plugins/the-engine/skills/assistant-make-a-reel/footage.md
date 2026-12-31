The reel skill's footage sections: "Look through my footage for <shoot>" (finding the best moments in their behind-the-scenes videos) and "Name my clips for <shoot>". Read the reel skill's `SKILL.md` (in the same folder as this file) first if you have not this conversation: its rules apply here, and it sets out the paths (`<reel scripts>` is `${CLAUDE_SKILL_DIR}/scripts`, `<assistant scripts>` is `${CLAUDE_SKILL_DIR}/../studio-manager/scripts`, `<assistant>` is `${CLAUDE_SKILL_DIR}/../studio-manager`, `<shared>` is `${CLAUDE_SKILL_DIR}/../../shared`).

## Behind-the-scenes footage: "Look through my footage for <shoot>"

**On a shoot's Behind the scenes or B-roll page this look is part of the whole edit** (`${CLAUDE_SKILL_DIR}/edit-my-reel.md`, "The whole edit"): do steps 1 to 5 here, then go back there. Asked for on its own ("look through my footage"), do all of it.

A single post's page (and a PC's, and the old vault's) has a line of its own to copy once their videos are in: **"Look through my footage for <shoot>"**, with **" and follow my notes"** on the end when they wrote in "Want to direct the reel?" or picked how it should feel. When they paste it, you find the best moments in their videos and save them as cards on the page. They choose the ones they want and make the reel themselves. On a single post's page the line names the post's reel after the kit ("Look through my footage for Single posts, <reel>"): run every footage command below with `--reel "<reel>"`, and the look goes through that post's own videos only.

**The rules:**

1. **The photos are the point, with footage too.** The footage only adds behind-the-scenes moments between them. The photos are the reel's photo pick, the same with footage or without, chosen on their own merit by Step 2. **Never choose, leave out or move a photo because of a clip, and never limit the photos to the setting the footage shows** (that loses the strongest photos). If the reel has no pick of yours, that is as it should be: the photos are theirs to choose. Find the moments only; don't pick photos because they asked for a footage look.
2. **Find every moment worth having, up to 30, fewer is fine:** a long video often holds several, so go through each one from start to end and take each good stretch on its own (taking the hat off, the spin, the laugh). Engaging (something is happening), interesting, real reactions (laughing, a client seeing the back of the camera and loving it), the photographer and the clients looking good on screen.
3. **Judge each moment on how it looks.** There are no banned kinds of moment. Notes against particular clips were about those clips, not rules: someone walking back to the camera looking bad, a dog running past that has nothing to do with the shoot. Ask every time: is this one of the best-looking, most engaging spots in this footage?
4. **Their notes come first.** Find what they described in "Want to direct the reel?" before anything else, keep those moments in the order they describe, and always include them. If one can't be found, say so plainly. Never invent one.
5. **The feel steers the moments, not the photos.** Tender moments for Heartwarming, the funny bits for Fun, their own words when they typed something else. Notes or a feel written after your photo pick don't mean redoing Step 2 for the footage look: the photos stay the reel's photo pick (rule 1). Only when they ask for a fresh pick ("pick my reel photos for <shoot>") does Step 2 run again, and it reads the feel then. How a feel turns into picks is your judgment; when it's unclear, ask them.
6. **Matching a photo is never the goal.** Only The reveal uses a moment that shows a finished photo being taken. Give a moment a photo only when it is obvious (same pose, same setting, an angle that agrees with where the photographer stood; check with a close look and `--photo`). A wrong match is worse than none.
7. **Loudness is a hint for where to look,** never a reason to pick. A loud stretch is often a laugh or a cheer, and often not.
8. **Each moment is 3 to 4 seconds,** starting where the good part starts. The first one never under 3 seconds. They can make one longer or shorter on the page.
9. **The labels are what happens, in plain words** ("Showing them the back of the camera"). Never a name, an occasion or anything else the photographer didn't tell you.

**The steps.** The script is the Assistant's `footage.py` (in `<assistant scripts>`). Scripts take the stills and draw the sheets; you look only at the sheets, never at frames one by one (this skill's rule 5).

1. **Scan.** `python3 <assistant scripts>/footage.py scan "<kit>"`. It prints their notes and their feel first, then the rules, then each video: its key, its length and shape, when it was recorded, its contact sheets (a still every second for a video up to 2 minutes, every 2 seconds up to 10, more apart for longer ones; tall cells 7 across for a phone video), its loudest moments, and the finished photos taken while it was recording. Every look goes in a new folder of its own; nothing an earlier look made is changed. It stops with "there's no footage yet" when the Footage folder is empty: tell them to add their videos on the page (+ Add videos, or Add my footage), then paste the line again. Exit 3 means no sheets could be made on this computer (a PC without its free video helper, which you can offer): see `<assistant>/parts/on-a-pc/reel.md`.
   **It can take minutes** (a 7-minute phone video is a few hundred stills): run it with a 10-minute limit on the command (a timeout of 600000 ms), or in the background and wait for it to finish; never read a look that was cut off. It prints a line as it starts each video. If it says it is waiting for another video to be got ready (a preview the reel page is making), let it wait. A video still being copied into the Footage folder is left out and named: tell them to paste the line again once the copy is done. If a video says "I ran out of time on this video from 2:40", the look of that video stops there: take the rest with close looks from that time (step 3), or run the scan again.
2. **Read every sheet once** with the Read tool, in order. Each still is labelled with its time.
3. **A close look only at the promising stretches,** a handful at most: `python3 <assistant scripts>/footage.py close "<kit>" <key> <from> <to>` gives a still every half second (`--every 1` for a longer stretch; at most 48 stills a look). Give it the same 10-minute limit: it waits its turn behind any preview the reel page is making. Add `--photo N` to put finished photo N first, only to check a match for The reveal. For scale: a 7-minute video took 15 sheets and about 9 close looks; a few short clips take a sheet or two each and maybe two close looks.
4. **Choose the moments** by the rules above.
5. **Save them** with a small file you write in your own scratch folder (never in their folders):

   ```
   {"moments": [{"video": "<the key the scan printed>", "start": 42.0, "end": 46.0, "label": "Laughing at the wave", "photo": null}, ...]}
   python3 <assistant scripts>/footage.py moments "<kit>" --file <that file>
   ```

   Times are seconds or minutes and seconds ("0:42"). Leave "order" out: the page uses the reel's photo pick, which is right (the first footage rule above). It refuses, in plain words and writing nothing, more than 30 moments, a moment under 3 or over 4 seconds (a video shorter than 3 seconds may be used whole, never first), a moment past the end of its video, a video it doesn't know and a photo not on the list: fix the file and run it again. **Never write the moments into the reel page's records any other way.** The moments are the shoot's, so every reel of it can use them. Their own clips stay first, and a clip they had already selected for a style is carried over when you save the same moment again.
6. **The page shows the moments by itself** within a few seconds, under **Clips from your videos** (on the pages with a footage editor, "Your clips"). Don't reload it. Tell them in plain words, with times, in a few lines: "I found 5 moments: lining up the shot at 0:12, the laugh when they saw the back of the camera at 1:40, ... They're on the page under Clips from your videos. Press + Add on the ones you want." (With a footage editor: "under Your clips. Pick a style, press Use on the clips you want, and press Make my reel.") If something in their notes wasn't there, say so plainly ("I couldn't find the sparkler exit in these videos."). Nothing more: the page asks the rest.
7. **Then name any clips of their own that aren't named yet** (the look names them too): run `footage.py picks` as the next section says, and if it prints clips, name them. If it says "Every clip they picked has a name.", there is nothing to do.

What is said in the footage can't be heard yet (there is no speech-to-text here), so a moment chosen for what someone says is out of reach; say so if they ask for one.

## Name my clips: "Name my clips for <shoot>"

They make clips of their own on the reel page. In the footage editor each reads **"Not named yet"** until it has a name, and the page shows the line **"Name my clips for <shoot>"** with a Copy button. When they paste it (or ask in their own words: "name my clips", "what did I pick?"):

1. **See them:** `python3 <assistant scripts>/footage.py picks "<kit>"`. For every clip of theirs with no name yet, in every reel of the shoot, it prints one line (the clip's id, its reel, its label, its times) and makes one close-look sheet of it (a still every half second or so, about eight across the clip) in a new folder of its own. Give it the 10-minute limit the scan gets: it waits its turn behind any preview the reel page is making. "Every clip they picked has a name." means there is nothing to do; `--all` lists every clip of theirs, named or not, to name again.
2. **Read each sheet once** with the Read tool.
3. **Write one short plain name for each,** like the moments you find ("Walking down the kitchen to the stove", "Leg pop by the oven"): what can be seen, nothing more. Never a person's name, a feeling, an occasion, or anything you can't see in the stills (rule 11: the specifics are theirs). No description: the short name is enough, and `describe` refuses an "about". At most 80 characters, one line.
4. **Save them** with a small file in your own scratch folder, never in theirs:

   ```
   {"clips": {"u1-81563a": {"label": "Walking down the kitchen to the stove"}, "u2-0f3a9c": {"label": "Leg pop by the oven"}}}
   python3 <assistant scripts>/footage.py describe "<kit>" --file <that file>
   ```

   It checks the whole file first and writes nothing when anything is wrong (an id that isn't a clip of theirs, a long or empty name, a name over two lines, an "about", a field it doesn't know): fix the file and run it again. The names go into every reel of the shoot that holds the clip, under the record's lock, with the version before kept; the page shows them within a few seconds and the "Name my clips" line goes once every clip of theirs is named. **Never write a clip's name into the reel page's records any other way.**
5. Tell them in a line: "Named your 2 clips: walking down the kitchen to the stove, and the leg pop by the oven. They're on the page with your other clips." Nothing more.

A clip they trim afterwards keeps its name (only a "Your pick at 1:09.6" label moves). On a PC without its free video helper `picks` can't take stills, so it says so and makes no sheet: offer the helper (`<assistant>/parts/on-a-pc/reel.md`).
