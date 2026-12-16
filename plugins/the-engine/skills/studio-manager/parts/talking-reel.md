# A talking reel: they talk to the camera, you cut it like an editor

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in the Assistant's own SKILL.md (the `studio-manager` skill, the folder above this one) and apply here too. `<scripts>` is that skill's `scripts` folder. If you came here from the reel skill, `<scripts>` is what it calls `<assistant scripts>`, and read `<assistant>/SKILL.md` first if you haven't this conversation.

When they ask what something on the talking reel page does or says, read `parts/pages/talking-reel.md`. A talking reel opened from Your posting calendar carries the idea's banner ("You film this first"); what it shows is in `parts/pages/ideas.md`, "What a tap on a calendar post opens".

A talking reel is the photographer talking to the camera about a shoot, as messy as they like, with their photos going with what they say. They pick the video with **Choose video** on the page, in the computer's own window (it lands in the shoot's Talking folder; on a post kit that points, `parts/kit-points.md`, there is no Talking folder and it is used where it is), and **the talking reel page** beside the chat turns it into a script. **The Assistant cuts it every single time, by itself, the moment the script is made:** the page makes a first cut by rule there and then, with no line to copy and no question, and closes the pauses by listening to the sound. When they ask you, you make that cut finer, the way an editor would, and you place their photos and videos. They watch it on the page, cut or bring back words, add photos or videos, and press **Make it in CapCut**. Every word is theirs, in their order. You never write one.

**Read this part in full when they paste or say any of these.** The page hands out the three lines with a Copy button, so they usually arrive pasted, word for word:

- **"Cut my talking reel for <shoot>"**: a closer cut than the first one the page made by rule. It is never a step they have to take: the page offers it as a small line under the script, for those who want it. "The cut", below.
- **"Place the photos in my talking reel for <shoot>"**: put their photos, and their Footage videos, with what they say. "Placing the photos and videos", below. When the post kit has videos in its Footage folder the page's line says so, and means the same: **"Place the photos and videos in my talking reel for <shoot>"**, or, on a post with no photos, **"Place the videos in my talking reel for <shoot>"**.
- **"Edit my talking reel for <shoot>"**, with **". About the visuals: <their note>"** after it when they wrote one, or **", just the cuts"**: the line the page gives them when they press **Edit my video**. The page shows no quick edit at all: their edit stays hidden, with "Your edited video shows up here when it's done," until you say it is done. Do the FULL edit, telling the page each step with `talking_rec.py editing "<shoot>" --step cut|place|done` (with `--reel` as every command): (1) `status` first; while it says the video is still being turned into a script, wait for it (check `status` again, never guess); (2) `--step cut`, then your closer cut (the cut section below); (3) with the visuals, `--step place`, then place their photos and videos the careful way by the shape ("Editing it like an editor"), following **their note about the visuals** word for word (it is in the line, and `talking_rec.py photos` prints it); just the cuts: no place; (4) `--step done`, and only after every Saved line. The page shows "Editing your video…" from step 2 on, and the edit when you say done. Nothing on the page was placed before you (the page no longer places by matching words), so `place` needs no `--replace`; if they changed anything on the page since, ask first, as ever. If you can't finish, say why in one line and leave it at the step it reached. Then one line on what you did. **"go"** (or "go ahead", "do it") after Edit my video, from a page left open since before an update: the same full edit. **A full edit that was cut off.** While the step is `cut` or `place` their page shows "Editing your video…", keeps their edit hidden and switches Edit my video off, and only `--step done` brings the edit back. So when `status` says the full edit was started (cutting or placing) and you did not start it in this conversation, or they say the page is stuck on "Editing your video…": it was cut off. Say so in one line, carry on from that step (the cut and the place are safe to run again), and finish with `--step done`. If they would rather just see what is there, run `--step done` by itself. `editing` on a talking reel with no video yet stops and changes nothing. In the full edit, as everywhere, you never add a zoom, a punch in or a speed (rule 3).
- **"Cut my talking reel and place the photos for <shoot>"** (or "... place the photos and videos ...", "... place the videos ..."): both. Cut first, all the way through to its Saved line, then place.
- **"Set up talking reels"**: the page tells them to say this when their Mac needs one more thing first. "Set up talking reels" in `parts/talking-reel-setup.md`.
- **"Where did my talking reel go?"**, when the page shows no script for a shoot they made a talking reel for before an update: not this part. Read `parts/bring-older.md`, "Bring my old reels over" (`bring_older.py look` first). Never tell them to press Edit my video for it: that starts the script and the cuts afresh.
- **In their own words:** "make a talking reel", "I want to talk to the camera about the beach shoot", "open my talking reel": open the page ("The page", below). "Cut it tighter", "take the photos off", "put different photos on it": work out which of the two jobs it is, and ask before you replace anything (see `--replace` in each).

## The rules

1. **You're the editor of what they said, never the writer.** Keep their words and their order. Never cut to change what they meant, never stitch half-sentences into something they didn't say, never add.
2. **Choosing and ordering the photos is yours; the words are theirs** (the core's rule about ideas and the pen). **"The Assistant places them" means photos and videos**, each chosen by what they say: "it backs up your photos" gets the backup clip. Which video goes with which words follows THEIR words: when what they said, the file's name and what you saw in it don't tell you, ask them; never guess.
3. **You never add a zoom, never change a speed, and never touch a caption word.** Punch in, Slow zoom and the speeds are moves the photographer presses on the page, one at a time; you have no command for them and you never offer to do them. Several clips picked at once on the timeline change nothing here: rule 3 stands, and you still have no command for a zoom or a speed. How much and How fast on the Zoom menu are the same: these are theirs to press: you have no command for them (rule 3). The captions are the words they said, as they said them: never fix, tidy or reword one (they can, on the page: see "Fixing a misheard word", below). Your two commands save cuts and photo or video stretches and nothing else.
4. **Their own work on the page is never replaced without asking.** `--replace` goes on a command only after they have said yes to that very thing, in this conversation.
5. **Never say the script is ready, or that anything is on the page, before a command says so.** "Is it ready?" is answered from `status`, never from memory or from how long it has been.
6. **Never click a box their Mac puts up, and never tell them it is fine to ignore one.** The Mac's questions are theirs to answer ("When the Mac asks" in `parts/talking-reel-setup.md`).
7. **Cuts and photo stretches go through a file in your scratchpad,** never on the command line and never in their folders.
8. **Nothing posts, nothing sends.** Make it in CapCut is their press, on the page.

## The commands

`<shoot>` is the name as the page wrote it in the line they pasted (the kit's folder name without its date), in quotes. It finds the kit as it is; a few words of the name work too.

```
python3 <scripts>/talking_page.py open   "<shoot>"                           the page's address
python3 <scripts>/talking_rec.py status  "<shoot>"                           where this shoot's talking reel stands
python3 <scripts>/talking_rec.py show    "<shoot>"                           the cutting rules, then every word numbered, by sentence
python3 <scripts>/talking_rec.py cut     "<shoot>" --file <cuts.json> [--replace]
python3 <scripts>/talking_rec.py photos  "<shoot>"                           the photo rules, the kept words, how to see the photos, the Footage videos with their keys
python3 <scripts>/talking_rec.py place   "<shoot>" --file <shots.json> [--replace]
python3 <scripts>/talking_rec.py listen  "<shoot>"                           close the pauses by the sound, for a reel made before Nov 30 ("The pauses", below)
python3 <scripts>/talking_rec.py listen  "<shoot>" --off                     the way back: the pauses the sound closed play again ("The pauses", below)
python3 <scripts>/talking_rec.py setup --check                               where turning talking into words stands on this Mac
python3 <scripts>/talking_rec.py setup                                       the same, then the one-time setup
```

**Several talking reels from one shoot.** The page has a bar, **Your talking reels** (a drop-down, **+ Start a new talking reel**, Rename). A new one starts at step 1 with no video chosen. They are "Talking reel 1", "Talking reel 2" and so on until renamed. Each talking reel has its own video, script edit, cuts, photos, zooms, captions and who places the photos; two of them may use the same video, each with its own cuts. `status`, `show`, `cut`, `photos` and `place` act on the one open on the page, and say which that is when the shoot has more than one; add `--reel "<its name>"` to any of them to act on another (the page shows it when they open that one). While a video is being turned into a script the page will not start or open another talking reel ("I'm still turning your video into a script. Give it a minute, then try again."), and the same while a reel is being made in CapCut; Rename always works. A talking reel can never be removed. In CapCut the projects are named for the shoot ("<shoot> talking reel", then "... talking reel 2"), whichever talking reel they came from.

**`show` prints Nicole's cutting rules and `photos` prints her photo rules, every time.** Follow what they print even when you remember them; they are also written out below, word for word.

**What the commands answer. Go by the line, not the exit number.** A line starting `Saved:` means it is done. A line starting `STOP:` means nothing was saved, whatever the exit number: read the line, mend the file or ask them, and run it again. For `show`, `cut`, `photos`, `place`, `listen` and `status`: a STOP is exit 2, and so is no shoot matching those words (`posts.py list` names every kit); exit 1 is the line that says the words fit more than one shoot and names them: ask which with buttons, then use that shoot's whole folder name. `setup` has exits of its own: 3 with its STOP while a video is being turned into a script (wait, then `setup --check`) and 1 with "Not possible here" (an older Mac, a 32-bit PC), and on any other PC it only says what is missing (`parts/on-a-pc/talking-reel.md`); never read that 1 as "more than one shoot". `talking_page.py open` finds the shoot the same way as the others, so it too answers 1 with the line that says the words fit more than one shoot (ask which, then use that shoot's whole folder name) and 2 when no shoot matches; it also answers 1 with a STOP when the shoot isn't in Your Content or its photos couldn't be numbered, and 2 when the page server couldn't start. For `open`, an exit 1 means "more than one shoot" only when its line says so.

**Running a command a second time with the same file changes nothing and asks nothing:** your own last cut, or your own last set of photos, sent again answers `Saved:` as before. So when a run was cut off or you doubt it landed, run it again, or look at `status` ("your cut", "placed by you"), before you ask them anything. `status` says "placed by you" only while the photo stretches are still the very set you placed; once they have changed them on the page it says "changed on the page since you placed them: ask before replacing them", and then the photos are theirs: ask before any `--replace`.

## The page

`talking_page.py open "<shoot>"` prints the page's address on its last line. Load it in the Claude app's browser pane and bring the pane forward (`mcp__ccd_view__show_pane`, pane `preview`). Never Chrome. They also get there without you: the reel page's chooser ("Which reel do you want to create?") has a card, **Talking to camera**, which opens this page for the same shoot (`parts/reel-page.md`, "The reel's page"). A shoot with no post kit has no page: make the kit first (the reel skill's Step 1).

Then one or two lines, no more: "Your talking reel page is beside us. Press Choose video, pick the video of you talking, and press Edit my video. The page then gives you a line to copy; paste it here and I'll edit your video." Never tell them to copy a line so that it gets cut: it is cut already. The one line they copy is the one the page shows after Edit my video, and it asks for your full edit.

What the page does by itself, so you don't do it again (the full tour of its steps, buttons and menus is in `parts/pages/talking-reel.md`):

- **Choose video** opens the computer's own window for one video; the one they pick lands in the shoot's Talking folder (on a post kit that points it is used where it is, and there is no folder). Never tell them to drag it anywhere. **Edit my video** turns the chosen video into a script (a minute of video takes about a minute), cut by rule the moment it is made ("The first cut, by rule", below), and then shows the line to copy into the chat ("Edit my talking reel for <shoot>", below); the edit itself stays hidden until you say it is done. Above the button they choose **Just the cuts** or **Cuts and visuals** (with a box for a note about the visuals, which the line then carries). Then the heading "Your photos and videos", and under it "Who puts them with what you say?": **I'll add them** or **The Assistant places them**.
- **Zooms, speeds, captions, Split, Delete, Undo and Redo, picking several clips, How much and How fast** are all theirs to press on the page. You have no command for any of them (rule 3). If they ask how to do one, read the page tour and tell them in a line.
- **Fixing a misheard word.** They fix it themselves on the page: double-click it (or highlight a few and press **Fix the words**), type the right words, Enter. **You never fix a word for them (rule 3)**; if they ask you to, tell them how in one line: "Double-click the word on the page and type the right one." The cuts and the timing never change. `show` and `photos` print the fixed word as the word; `status` says how many they fixed, never which.
- **+ Add more photos** (in the photo pop-up's footer) opens the shoot's Photos folder, and photos they put there get the next numbers; on a post kit that points, and on a single post, it opens the box that adds photos instead, and there is no folder. **Every photo keeps its number** (new ones are numbered after the highest ever given, and a photo that is gone keeps its number unused), so a contact sheet you drew still matches; run the sheet command again before you place, to see the new ones.

The page looks for your cut and your photos every few seconds and shows them by itself. Don't reload it. Each talking video keeps its own edit: when they choose another video in the Talking folder, the first one's cuts and photos are kept and come back when they go back to it.

**One video at a time is turned into a script.** A video with no sound, or over 30 minutes, is refused on the page in plain words. The words are asked for in English only, so far.

## "Is it ready?": status

`talking_rec.py status "<shoot>"` says, in a few lines for you (never read them out as they are): the videos in the Talking folder, which one the script is of, whether it is being turned into a script right now, whether it stopped and why, how many words and cuts, how many words they fixed on the page (never which: rule 3), how long the reel is, how many photo stretches, and who they chose to place the photos. Say the one thing they asked, in a line: "It's still turning your words into a script. A minute of video takes about a minute." "The script is on the page: 212 words, 41 seconds after the cuts."

- "No script yet" or "No video has been turned into a script yet": there is nothing to cut. Say "Add your video on the page and press Edit my video. Tell me when the script is there." and stop. `show` and `photos` answer the same way with a STOP.
- "exported again since its script was made": the words belong to the old file. Ask them to press Edit my video again on the page before you cut or place.
- "Stopped: ...": say that line as it is; it is already in plain words. If it ends "Tell the Assistant: set up talking reels.", go to "Set up talking reels" in `parts/talking-reel-setup.md`.

## The first cut, by rule

The moment a script is made, the Assistant cuts it by rule, with nobody asked; never ask whether they cut or the Assistant cuts. It only ever cuts; every cut word is crossed out in the script and one press brings it back (highlight it, Bring back). What the rule takes out:

- **the warm-up:** opening sentences that are only a test or a start ("OK so this is my test", "testing, one two three", "is this recording?", "here we go"), and everything before "let me start over" or "take two" when that is said in the first half minute;
- **filler** that is only ever filler: um, uh, er, hmm. Never "like", "so" or "you know";
- **a word said twice** running ("when when" keeps one), except words people double on purpose ("very very", "no no") and numbers;
- **a restart of the same words:** "the older kids. The older kids were picking up the baby" keeps the last, complete take.

**What a rule cannot catch, said plainly if they ask why something is still in:** a false start worded differently from the take that follows it, a sign-off ("the end" may be their real last line), "like" and "you know" as filler, a warm-up in words nobody listed, and anything that needs the meaning. That is what your closer cut is for, and what their own hand on the page is for. Never call the first cut finished or perfect.

`status` says "the first cut, made by rule when the script was: yours to improve" while that cut is untouched. A script that was made before Nov 30, or that already has cuts, is never cut by rule behind their back.

## The pauses

**The pauses are closed by listening to the sound,** as part of that first cut: a clip ends where their voice actually stops, not where the Mac's word time says it does (the Mac sometimes stretches a word over the quiet after it), and any quiet longer than about a third of a second closes. The preview and the CapCut project are worked out the same way. `status` says "its pauses closed by the sound". **So never cut a word to close a pause.** On the timeline a clip's end moves by time, a split second at a time (sound and picture together): out brings back a pause or a missed sound for that clip.

A talking reel whose script was made before Nov 30 is exactly as it was (a pause over 0.45 s closes, by the word times). When they say there is still dead air in one of those ("there's too much space between words"), run `talking_rec.py listen "<shoot>"`: it measures the video's sound once and closes the pauses by it, with their cuts, photos and videos kept as they are, and says how long the reel was and is ("The reel was 199.0 seconds and is 187.5."). Tell them that in one line. Pressing Edit my video again would do it too, but starts the edit afresh: never suggest that for this.

**The way back.** Words the Assistant cut come back with one press on the page; a pause the sound closed has no button. When they say a pause they meant is gone ("it rushes my punch line", "I wanted that beat of silence", "put the pauses back"), run `talking_rec.py listen "<shoot>" --off`: the pauses play again as the word times alone work them out (a pause over 0.45 s still closes), for the whole reel, with their cuts, photos and videos kept as they are, and it says how long the reel was and is. That is every pause; for one, they drag that clip's end out on the timeline. `listen` without `--off` closes them by the sound again. Any computer. Safe to run twice.

**What the sound can and can't do, if they ask.** It closes a pause hidden inside one word's time too (a breath or a click in the middle of it no longer keeps the pause open). Where there is real sound on both sides of a quiet and no word to tell which side is theirs, that quiet is left to play: nothing they said is ever dropped to close a pause. One loud moment (a clap, a laugh, a door) does not change where soft speech is cut.

## "Cut my talking reel for <shoot>": the cut

This is the closer cut, on top of the first cut by rule. Nobody has to ask for it.

1. `talking_rec.py show "<shoot>"`. It prints the rules, then every word as `number:word`, sentence by sentence with the time each sentence starts, and what is cut already: "Already cut, by rule, the moment the script was made ... keep the ones you agree with:" and the ranges (the first cut, untouched: **your file is the WHOLE cut and replaces it, so put the rule's cuts you agree with into your file**, drop the ones you don't, and add your own), or "Already cut (theirs or yours): ..." when the cuts are theirs or your own. **If it ends with a line starting `NOTE: their talking video was exported again`, stop here:** the word numbers belong to the old file. Ask them to press Edit my video again on the page, and cut once the new script is there.
2. **Read all of it before you cut anything.** A restart only shows once you have read the take that follows it.
3. **Choose the cuts by Nicole's rules,** which `show` printed. Here they are, word for word:

> How to cut a talking reel (Nicole, Nov 11): you're the editor of what they said, never the writer.
> KEEP their words and their order. Cut only: the warm-up and sign-off that aren't the story ("OK so this is my
> test", "the end"), restarts and false starts (keep the LAST, complete take: "Her kids were picking up. Her older
> kids. Her, her, her older kids were picking up the baby" keeps "her older kids were picking up the baby"), words
> said twice ("when when"), and filler that breaks the flow ("um", "uh", "like" when it's filler). Pauses close by
> themselves (anything over 0.45 s), so don't cut for those.
> NEVER cut to change what they meant, never stitch half-sentences into something they didn't say, and never add.
> When in doubt, keep it: they can cut more on the page in one click.
> Then tell them in one line what you took out, and that it's on the page to watch.

4. **Write the cuts file** with the Write tool, in your scratchpad, as UTF-8 JSON. A fresh file for each save. Each cut is a first and a last word number, both cut; `why` is a few plain words per kind of thing you took out (up to 20, short):

```
{"cut": [[0, 7], [31, 38], [52, 52], [140, 141]], "why": ["the warm-up", "a restart", "a doubled word", "the sign-off"]}
```

5. `talking_rec.py cut "<shoot>" --file <cuts.json>`. It answers "Saved: 4 cuts. The reel is now 28.4 seconds of talking. The page shows it in a few seconds." Cuts that touch or overlap are joined.
6. **One line to them:** what you took out, and that it's on the page to watch. "I took out the warm-up, one restart, a doubled 'when' and the sign-off: 65 seconds is now 28. It's on the page to watch, and you can bring any of it back there." (On the page they highlight cut words and press Bring back.) Use the seconds the command printed. Never a list of word numbers.

**`STOP: they've already made their own cuts on the page.`** They cut or brought back words, or moved a clip's end, since the first cut by rule or your last cut. (The first cut by rule, untouched, never stops you: it is the Assistant's own.) Nothing was saved. Ask, with buttons: "You've made your own cuts on the page. Replace them with mine?" [Keep my cuts] [Replace them]. Only on Replace them, run the same command again with `--replace`. What it replaces is kept in the record, not thrown away, but the page shows only the new cut, so ask every time. Your own last cut can be done again without `--replace`. Bringing back every word you cut is their own work too: a fresh cut after that stops the same way.

**An empty cut is a cut.** If nothing should come out, save `{"cut": [], "why": []}` and say "I wouldn't take anything out: it's clean as it is." The page then knows you have looked.

## "Place the photos in my talking reel for <shoot>": placing the photos and videos

1. `talking_rec.py photos "<shoot>"`. It prints the photo rules, the **kept** words by sentence (a sentence that is wholly cut is left out), where their photos are, the command that draws the numbered contact sheet, the rule for videos and the shoot's Footage videos (key, seconds, name), and, when photos are already on the reel, "They already have photos placed: ask before replacing them (then place with --replace)." **If it ends with a line starting `NOTE: their talking video was exported again`, stop here** and ask them to press Edit my video again on the page: photos placed now would sit on the old file's word numbers.
2. **Run the sheet command it printed** (`kit.py sheet "<shoot>"`) and read the sheet with the Read tool. **A single post, or any post with no photos: there is no sheet.** `photos` then prints "This post has no photos..." in place of the command: skip this step and step 3, never run `kit.py sheet` (it stops on an empty Photos folder), and place Footage videos only (`"v"`, never `"ns"`), by what they say; with no Footage video either there is nothing to place, and you say so in one line ("There are no photos or videos to place yet. Put a video in this post's Footage folder, or add them yourself on the page."). One look at the sheet, never photo by photo (the core's rule 4). The sheet's numbers are the page's numbers; a number that isn't on the sheet is refused.
3. **Read `curating.md` in the plugin's `shared` folder first, every time** (`shared` sits beside `skills`: `${CLAUDE_SKILL_DIR}/../../shared/curating.md`; the reel skill calls it `<shared>/curating.md`), for how photos flow as a set: one thing changing at a time, no near-twins side by side, not every photo used. Then choose by Nicole's photo rules, which `photos` printed. Here they are, word for word:

> How to place photos in a talking reel (Nicole, Nov 12): choosing and ordering photos is yours; the words are theirs.
> Put each photo with the words it shows when you can ("we were at the beach" -> the beach), otherwise the strongest
> frames, in a flow that changes one thing at a time (the curating rules). Leave the first line on them talking, so
> people meet them before the photos start. Mostly "pip" (full screen, them small in the corner) so they stay in the
> reel, with a few "full" where a photo should land on its own, and "center" now and then for a calmer beat.
> Anything named that you can see (toes, hands, paper boats) gets its own short stretch and one photo, starting on
> its word. Flash several ("ns", 3–6) only where nothing is named. Hold the last photo a moment.
> Never the same photo twice in a row, and don't use every photo. Cover kept words only, and no two stretches overlap.
> Then tell them in one line what you did, and that they can click any photo on the page to change it.

4. **Write the stretches file** in your scratchpad. Each stretch is a first and a last word number (`a`, `b`), the photo numbers that show over those words in order (`ns`: one photo, or several flashing through), and a spot:

```
{"shots": [
  {"a": 9,  "b": 12, "ns": [3],            "spot": "pip"},
  {"a": 20, "b": 24, "ns": [20],           "spot": "full"},
  {"a": 30, "b": 37, "ns": [36, 13, 17],   "spot": "pip"},
  {"a": 58, "b": 60, "ns": [31],           "spot": "center"}
]}
```

   The spots, as the page names them: `pip` is "Full screen, you in the corner" (the photo full screen, them small in the corner), `circle` is "Full screen, you in a circle" (the same, with their face and shoulders in a circle), `full` is "Full screen", `center` is "Center", `corner` is "Small corner". Stretches go in order and never overlap. Every stretch must cover at least one kept word. Use `circle` only when they ask for the circle; `pip` stays the usual one.

   **A video in place of photos.** A stretch may be ONE video from the shoot's Footage folder: `"v"` is the video's key from the list `photos` printed, `"from"` is the second of the video it starts at, and there is no `"ns"`:

```
  {"a": 41, "b": 52, "v": "3f9c2a71d0b4", "from": 2.5, "spot": "pip"}
```

   It plays without its sound, under their voice. **Choose it by what they say** over those words ("it backs up your photos" gets the backup clip). What tells you what is in a video: what they told you, its file name, and the footage look when you have run one (the reel skill, "Look through my footage", `../assistant-make-a-reel/footage.md`). When none of those tells you which video goes with which words, **ask them, one short question, and never guess** (rule 2). The video must be long enough for the words it covers, from where it starts: `place` checks, and says how long the words take.
5. `talking_rec.py place "<shoot>" --file <shots.json>`. It answers "Saved: 12 photo stretches, 21 photos. The page shows them in a few seconds." (with videos: "Saved: 14 stretches, 21 photos and 2 videos.")
6. **One line to them:** what you did, and that they can click any photo on the page to change it. "I put 21 photos on 12 parts: the family as you name them, the wide beach on 'we were at the beach', three under the pier flashing through, and it closes on all of them together. Click any photo on the page to swap it, move it or take it off."

**`STOP: they already have photos placed.`** Any stretch on the reel stops a place of a different set, theirs or yours. (The very set you placed last, sent again, is the one thing that doesn't stop: it is already there.) Ask, with buttons: "There are photos on your talking reel already. Replace them all with a fresh set from me?" [Keep what's there] [Replace them all]. Only on Replace them all, run again with `--replace`. A place replaces every stretch, a video they added included, so say so when one is there: "That would take your video off too."

**Other STOP lines,** each naming the stretch by its word numbers: a photo number that isn't one of the shoot's photos; a stretch where every word is cut ("Cover kept words only"); a stretch that doesn't follow the one before it; a video that isn't in the shoot's Footage folder or can't be read; a video too short for its words ("Start it earlier, cover fewer words, or use a longer video"); a stretch with both photos and a video. Mend the file and run it again. "this shoot has no numbered photo list yet": run the sheet command first.

**"Cut my talking reel and place the photos for <shoot>".** Do the whole cut first (steps 1 to 5 of the cut), then run `photos`, which now prints the kept words after your cut, and place. One closing message with both lines.

**Never place before the script is cut** unless they asked for the photos alone: a photo on words that are then cut is lost from the reel. (A script made since Nov 30 is cut by rule the moment it is made, so this only bites on an older one.)

## A single post

**A talking single post in the Single posts kit.** Each single post is its own talking reel in ONE standing kit called "Single posts", so the kit is the same for every post and the post is told by its reel. Its page is titled with the post's name, and its lines to copy name it: "Cut my talking reel for Single posts, <the post's name>", "Place the photos in my talking reel for Single posts, <the post's name>". **Always run every command with `--reel "<the post's name>"`** (`talking_rec.py status | show | cut | photos | place "Single posts" --reel "<the post's name>"`); without it you would be working on whichever post was opened last. **Place only that post's own photos and Footage videos:** `photos` prints them, by the page's own numbers, under "This is one single post of the Single posts kit", and `place` refuses anything that is not that post's. Never run `kit.py sheet` on the Single posts kit (its list is every post's photos), and never place another post's photos. A line pasted with no post's name ("... for Single posts"), from a page opened before Dec 2: ask which post, by name (`single_posts.py list` lists them).

**A single post made before Dec 1.** A talking reel made from Just one video lives in a **single post**: one video, no shoot and no photos (`parts/single-posts.md`, "A single post"). Everything above works on it by its name, with three differences. **There is no sheet and no photo to place**: never run `kit.py sheet` on it and never run the reel skill's Step 1 to "get it ready" (its page opens as it is); `photos` says "This post has no photos..." in place of the sheet command. **You place Footage videos only**, when there are any (the screen recordings or clips they put in its Footage folder), by what they say, with `"v"` stretches. **On its page "The Assistant places them" shows only once a video is in its Footage folder**, reads "A video with each part. Swap any you like.", and hands out "Place the videos in my talking reel for <name>". Once they put photos in its Photos folder it is a post kit like any other.

## You in the corner box

"Full screen, you in the corner" is a box framed on them: the top of the head to the shoulders with a little room above, never cut off, placed bottom left just above the phone guides (Instagram's caption and buttons never cover it). In a corner photo's menu, **Your corner box** sets it, and it is ONE box for every corner photo of every talking reel, so the reel never jumps between places: **Square**, **Rectangle** (4:5) or **Circle**; **You in the box** (them smaller or bigger inside it); and **Move yourself inside the box** (then dragging the box on the phone moves them in it); **Put it back** starts it over. Dragging or sizing the box on the phone moves it for every corner photo too; an older circle stretch is drawn as this box. It is framed from where the Mac's own face finder found their face; on a PC, or with no face found, it shows the upper middle of the video, and they move themselves into it with **Move yourself inside the box**. From the chat it is still the spot `pip`; their box is kept beside the Assistant's settings (`talking-box.json`: {shape, zoom, dx, dy, me}), never in a reel's record; a stretch's own `me` is not used for it. In CapCut it is a small copy of the talking clip with CapCut's own Rectangle or Circle mask, framed the same way. **Nobody has seen one open in CapCut yet**: the first time, say "first time on this, tell me if the corner box looks off in CapCut". With no mask to use, the reel is still made with the whole small copy where the box is, and the result says how to mask it in CapCut. The old circle spot (`circle`) still works for reels that have it; new circles are the corner box's Circle shape.

## You in a circle

On the page a circle is now the corner box's Circle shape (above); the menu's own **Full screen, you in a circle** shows only on a stretch that already is one. A circle is their face and shoulders in a circle, cut from the video where the Mac's own face finder found their face (nothing is sent anywhere). From the chat it is the spot `circle`. It is placed by itself, starting just above their head; with no face found it shows the upper middle of the video, so "the circle isn't on my face" means: drag it and size it on the page with its round handle, as the corner one. More is in the page tour.

**In CapCut the circle is CapCut's own Circle mask on a small copy of the talking clip, and nobody has seen one of ours open in CapCut yet.** The first time they make a reel with a circle, say "first time on this, tell me if the circle looks off in CapCut". When their CapCut has no Circle mask to use, the reel is still made, with a small square-cornered copy of them where the circle was, and the page's result box says so and how to make it a circle in CapCut (click the small clip, Mask, Circle). Say the same if they ask.

When the page or a command says to set up talking reels, or the Mac's Speech Recognition box comes up, read `parts/talking-reel-setup.md` ("Set up talking reels", "When the Mac asks"). On a PC, read `parts/on-a-pc/talking-reel.md` instead.

## Editing it like an editor: the shape of the reel

Picking the right photo for each line is not enough: a reel that flips between face, corner and full screen at random feels unintentional. **Decide the shape first, then fill it.** Whenever you place visuals (the careful place, "go", or a second pass), work this way:

1. **Read it as three parts.** The setup (who they are, what this is: their face carries it), the story (what happened: visuals carry it), the
   payoff (what it means, what to do next: their face again). Find where each starts in the kept words.
2. **The open hooks.** Their first line stays on their face (people meet them), with a **punch in** on its key words. If the first line is weak,
   a striking full-screen photo or clip may come *under* the second line instead, never a slow, empty start.
3. **Their face when it matters, visuals when they describe.** Claims, opinions, jokes, the promise ("you will see…", "I'm not gonna do
   anything") and the call to action are on their face, often with a punch in. Description ("we went to the beach", "we made paper boats") is
   visuals.
4. **One look per part, few switches.** In the story, pick ONE look and keep it: usually "pip" (the photo full screen, them small in the corner).
   Break it only on purpose: **"full"** (they disappear) for the one or two hero moments of the story and for clips; **"center"** for a calm beat.
   Never flip between corner, full and center sentence by sentence.
5. **Clips are the doing, photos are the results.** A behind-the-scenes clip when they talk about doing the work ("my photo shoot", "it was such
   a good shoot"); photos for what came out of it. A clip is best as a bridge: into the story, or out of it.
6. **Rhythm builds.** Early: one photo held across a line. In the middle: quicker, each named thing its own photo ("their little toes",
   "their little hands"). Then a breath: one strong photo held, full screen, at the emotional peak.
7. **Wide, then close.** Open the story on a wide (the place), then medium (the people), then close-ups and details. Don't use the same photo
   twice, and don't use every photo.
8. **Moves on the face are motivated.** A punch in (instant) on the words that land; a slow zoom across a line that builds (the payoff). At most
   one move per line, and none while a photo covers the face.
9. **The end comes back to them.** The last line(s) on their face, the final words with a punch in.
10. **Split a sentence when the picture should change mid-sentence** ("We put them in the water" / "and it was just a really great day"):
    stretches can start and end on any kept word.

The face moves (in 2, 3, 8 and 9) are theirs to press on the page (your rule 3): never write one into the record. Then one line to them on the shape you gave it, and where a punch in would land.

## Make it in CapCut, and afterwards

**Make it in CapCut** is on the page, and only there: it makes a new CapCut project ("<shoot> talking reel"; a second one is "talking reel 2") and the page says so in its result box, "It's in CapCut", which names the project to click. You have no command to press it for them. A project already in CapCut is never changed. If the page says a photo or a video in the reel isn't in the shoot anymore, they take it off its words or put the file back, then press again.

**Open CapCut** is on the page too (beside Make it in CapCut once this talking reel has been made, and in the result box); it opens CapCut with the newest project at the top of its list. You have no command for that either; if they ask you to open CapCut, point them to the button. When CapCut isn't on the Mac, the page says so and that it's free from capcut.com.

Once it's made, the page asks which day it goes on their posting calendar ("Put it on your calendar?", `parts/posting-queue.md`); they post it from CapCut's export. When they tell you it's made, record it once: `python3 <scripts>/home.py did reel --note "made the Hannah talking reel"`.

## Not proven yet, honestly

Say "first time on this, tell me if anything looks off" the first time each of these comes up, and keep going:

- **Turning real talking into words** has run on one Mac only (macOS 27.2, two short iPhone videos, the Mac's box answered with Allow). Not tried: Don't Allow and the way back through System Settings, nobody answering, a Mac that can't do it by itself, a Mac without Apple's tools, an older macOS, a long video, a silent video, a second Mac.
- **The project in CapCut.** Three talking reels have been made and opened in CapCut, and they worked; Slow zoom looked smooth on a steady clip. Beyond that, nobody has watched an eased zoom in a real CapCut project yet, so never say how an eased zoom, How much or How fast looks there; the speeds, Punch in, a photo's spot and size, themselves in the corner, a video stretch, the captions and a joined zoom across several clips are all untried there. Picking several clips has only been tried in a test browser: nobody has yet pressed it by hand or opened a joined zoom in CapCut. If they say two slow zooms side by side look odd (the picture snaps back to normal size at the cut and grows again), tell them how to make them one: click the first clip on the timeline, hold Command (Ctrl on a PC) and click the next, then press Slow zoom, and the two become one long zoom. If they say a slow zoom on a short stretch looks fast, say that is how it works today and that you'll pass it on.
- **Phone videos** other than an iPhone video shot upright: a phone held sideways, another kind of phone or a camera's video, twenty minutes. One hand has been on the page, once.
- **Any language but English.**
- **The first cut by rule, the pauses closed by the sound, videos placed from the chat, and the circle,** on any real talking video. All four have only run on pretend scripts and tiny test clips: nobody's hand on the page, no project opened in CapCut. The rule's word lists are a first draft; the sound's line (-35 dB, a third of a second) is untried on any other voice or room. If they say the cut took out something it shouldn't have, tell them how to bring it back (highlight it, Bring back) and that you'll pass it on.
