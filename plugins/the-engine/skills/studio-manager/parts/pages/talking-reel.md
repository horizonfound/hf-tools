# The talking reel page: what is on it

Look-up for `parts/talking-reel.md`. Read this only when they ask what something on the talking reel page does or says. What to run and what to say is in `parts/talking-reel.md` (setting talking reels up and the Mac's Speech Recognition box: `parts/talking-reel-setup.md`); rule 3 there stands: zooms, speeds and captions are theirs to press, and you have no command for them.

## Your talking reels (the bar under the title)

Under the page's title is a bar, **Your talking reels**: a drop-down, **+ Start a new talking reel**, and **Rename**. A new one starts at step 1 with no video chosen; the one they were on is kept exactly as it is. They are "Talking reel 1", "Talking reel 2" and so on until renamed.

## Step 1

**Choose video** opens the computer's own window for one video; the one they pick lands in this shoot's Talking folder and shows on the page by itself (on a post kit that points it is used where it is, and there is no Talking folder). A video already in the Talking folder shows under "Or one already here:" to pick. Then **What should the Assistant do?** (Just the cuts / Cuts and visuals), **Anything about the visuals?** (optional), and **Edit my video**.

**Edit my video** turns the video into a script ("Getting your video ready…", then "Turning your words into a script…"; a minute of video takes about a minute) and shows a dark card: "Copy this into the chat, and the Assistant edits your video." with the line (their visuals note in it) and Copy; after Copy, "Copied. Paste it into the chat. Your edit shows up below when it's done." There is no quick edit to look at meanwhile: step 2 shows only "Your edited video shows up here when it's done." and the Make bar is hidden. Once you start (`talking_rec.py editing "<shoot>" --step cut`), the card says "Editing your video…" with Writing down your words, Cutting it like an editor, Placing your photos and videos (ticked as you go), and Edit my video is switched off. At `--step done`: "Your edit is ready below." and the edit opens as always. Pressing Edit my video again on a video that is already edited asks for the full edit again, and hides the edit until you say done. A talking reel that was edited before the page worked this way opens as it always did.

## Step 2: the script and the preview

The script beside a preview. The first time, **How this page works** shows four steps; Got it closes it and a small link brings it back. Each line of the script is one sentence as they said it (one too long to fit breaks at a comma, then at a pause), with **the time it plays** on its left, the same time as on the timeline; a click on the time goes there. The line that is playing is highlighted. A click on a word goes to it and stops there; only the spacebar or the play button plays.

- **Highlight words** and a menu comes up, in three groups: Show (**+ Add photos**, **+ Add video**), Words (**Cut**, **Bring back**, **Edit text**) and Zoom (**Punch in**, **Slow zoom**, **No zoom**). Pointing at a button says what it does. Bring back shows only on cut words, No zoom only where there is a zoom. A zoom goes on just the words they highlighted, and the preview goes to them. (There is no Zoom row under each sentence any more; the timeline's Zoom menu still does a whole clip.)
- **Cut words are tucked away** in a small orange note where they were ("2 lines cut", "2 words cut"). A click opens it; they highlight any of those words and press Bring back.
- **A slim strip above the words is a photo or a video.** A click anywhere on it shows that photo on the preview and opens its menu; they drag it to move it, or drag an end to keep it up longer or shorter. Where two photos share a strip, Remove this one takes off the one they clicked.

- **The sound** is in the preview's bottom left corner: the speaker turns it off and on, the slider sets how loud, and that computer remembers it (never off). While it plays with no sound the preview says "Sound is off. Click here to turn it on." Nothing heard and no such line: it is the computer's own sound, or the speaker icon at the top of the browser pane.
- **A word the Mac misheard they fix themselves:** double-click it (or highlight a few and press **Edit text**), type the right words, then **Save** (or Enter). The captions, the preview and CapCut use the fixed word from then on; it wears a dotted underline, and hovering shows what was heard ("You fixed this. It was heard as …"). **Undo edit** puts the heard word back. The cuts and the timing never change.
- **+ Add more photos** sits in the photo pop-up's footer (the one that opens from + Add photos or Change photos): it opens the shoot's Photos folder, and photos put there show up in the grid at the end, with the next numbers, while the pop-up is open. On a post kit that points, and on a single post, it opens the box that adds photos instead (there is no folder); on a post kit that points, **Add videos** in the video pop-up opens the same box.

## Step 3: Captions, and the timeline

**Captions** (Captions on or No captions; one word at a time, the words they said), and **the timeline** across the bottom: Split, Delete, Speed, Zoom, Undo and Redo, and **Make it in CapCut**. Speed and Zoom are a small menu each: a press on "Speed: 1×" or "Zoom: None" opens a short list (1×, 1.25×, 1.5×, 2×; None, Punch in, Slow zoom), and they choose one. To take a zoom off, they choose None. Both are grey until a clip is picked. A clip's end drags by time (a split second); the rest moves over. When the picked clip has a zoom, the Zoom menu also shows two rows under its three choices: **How much** (Subtle, Medium, Strong) and **How fast** (for a Slow zoom: Quick, which moves in the first second and then holds, or Whole clip; for a Punch in: Instant, or Quick push, which pushes in over about a third of a second). A press saves at once; the menu stays open for both. Medium, Whole clip and Instant are what a zoom has until they choose otherwise. Every zoom that moves eases in and out instead of moving at one steady speed. The slider with the magnifying glass zooms the timeline in and out. **Phone guides** under the preview shows what Instagram covers on a reel.

## Several clips at once, on the timeline

A click picks one clip. Holding Command (Ctrl on a PC) and clicking another adds it, or takes it out; holding Shift and clicking picks every clip from the one clicked last to that one; Escape, or a click on empty timeline, lets go. Speed, Zoom and Delete then change every picked clip in one press, and one Undo takes that whole press back. **Slow zoom on clips that sit side by side becomes one long zoom across all of them** (picked clips that don't touch each get their own); Punch in punches in each one; None takes the zoom off all of them. Split is as ever: it splits the clip under the line, whatever is picked.

## You in a circle

Since the corner box (in `parts/talking-reel.md`, "You in the corner box") a circle is one of the corner box's shapes: the menu shows one corner choice with **Your corner box** under it, an older circle is drawn as that box, and what follows describes only how the circle is cut.

Beside "Full screen, you in the corner", which is exactly as it was, a photo's or video's menu has **Full screen, you in a circle**: their face and shoulders in a circle, starting just above their head. They drag it and size it with its round handle, as the corner one. Where the circle is cut from the video is worked out once per video from where their face is (the Mac's own face finder, on three stills; nothing is sent anywhere); with no face found it shows the upper middle of the video.

## Make it in CapCut and Open CapCut

**Open CapCut** sits in the bottom bar beside Make it in CapCut once this talking reel has been made, and in the result box. A press opens CapCut on their computer, with the newest project at the top of its list.
