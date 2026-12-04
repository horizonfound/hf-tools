# History removed from parts/photos-in.md

Verbatim passages taken out of `plugins/the-engine/skills/studio-manager/parts/photos-in.md` in the Dec 3 trim (version 18). Never shipped; Claude never reads this. Page descriptions moved to `plugins/the-engine/skills/studio-manager/parts/pages/photos-in.md`.

## Finished photos in, with no card (the opening paragraph)

From the "Make my posts" rule:

> **"Make my posts" only brings the photos in and opens the post kit (Nicole, Nov 13: "I choose, not you."):**

From the post kits screen's button:

> **+ New post kit** on the post kits page (Nicole's v35, Dec 1; "Select the folder with your finished photos" before that) makes the shoot itself

> "make my posts" typed in the chat still works exactly as before; it is the way for a folder that holds several shoots.

## Finished photos in: "make my posts" / "I've got photos" / "I dropped something in" / "can you sort these"

From the drop box's copy rule:

> What they dropped stays in the drop box exactly as they dropped it, because Finder (and File Explorer on a PC) moves a folder dragged within the same drive, and a photographer who did that by accident needs it right there to drag back (Dustin, Oct 30).

## + A new shoot, from the home page's tiles

> **+ A new shoot, from the home page's tiles (Nicole's v30, Nov 21).**

> and **+ A new shoot** opens the **New post kit** box (since Dec 1, Nicole's v35: the next paragraph says what the box does; until then it opened the folder picker).

> **A name that is already taken (Nicole, Nov 23).**

(The test-checked phrase "since Nov 30 there is no Captions tile" was left in the main file.)

## + New post kit: adding photos is like Lightroom, everywhere

> **+ New post kit: adding photos is like Lightroom, everywhere (Nicole's v35, Dec 1).** Nicole: "you should be able to add 1 photo, you should be able to add 10 photos... You don't have to do a full folder."

> **My vault through the box points, it does not copy (her section 4):**

> In the box: **Choose your photos and videos** (v37, Nicole, Dec 2: no dragging into the box; a drag is answered with "Use Choose photos, so the Assistant can find your photos where they are. It's opening now."):

(The rest of that "In the box" passage, a description of the box, is in the page look-up file.)

## Single posts

> **Single posts (Nicole's v35, Dec 1; it replaces "Just one video").** For one thing that isn't from a shoot: a talking video, a few clips just taken, a handful of photos. Nicole: "Want to make a single post without building a whole post kit? You can do that here." **+ New single post** (**+ Single post** before v36; on the post kits page's Single posts card, on the Single posts page, and as **Single post** in the box a home tile opens) opens the same box as "New single post" in Nicole's v36 order: **1 · What do you want to make?** A reel, four across with the reel page's own kinds (**Just photos**, **Behind the scenes**, **B-roll**, **Talking to camera**, in her section 2 order), or **Carousel** or **Stories** (from Create a reel only the four reel kinds show; from Create a carousel or Create your stories that kind is already picked); then **2 · Add your photos and videos**, two ways side by side: **Your own photos and videos** (**Choose photos**; v37: no dragging in; "They're saved to your library too, so you can find them again."; no folder button, no name to type)

> There is no "single post" choice (Nicole: "If it's a single post, they're just going to post the photo.").

## The single posts made before Dec 1 ("Just one video")

> **The single posts made before Dec 1 ("Just one video", Nicole's v33, Nov 30).** Until v35 the box the **Reels** tile opens had **Just one video** under + A new shoot: it asked "What kind of video is it?" (**Talking to camera**, or **A clip, no talking**), opened the computer's own file window for ONE video (.mov, .mp4 or .m4v, from anywhere on their computer), and `one_video.py` made its home by itself: a **single post**, which is a post kit folder of its own in Your Content named for the video's file name, marked single in its record.

> From the chat ("I just have one video", "make a reel from this one video", a video's path with nothing else): ask only what you can't tell, **is it them talking to the camera, or a clip?**, then `python3 <scripts>/one_video.py make "<the video>" --as talking` (or `--as clip`).

> The page no longer has a Just one video button; `one_video.py make` still works from the chat, but a new single post is made the v35 way, above.

> (Until Dec 1 a single post could only be one video. Photos for a single post, a carousel or stories with no shoot, are the v35 box's, above.)
