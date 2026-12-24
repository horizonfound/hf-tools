#!/usr/bin/env python3
"""The talking reel page: Nicole's handoff v24 (pages/talking-reel.html), as the Assistant's own page.

    python3 talking_page.py open "<shoot>"        prints the page's address, to load in the pane

They record themselves talking about a shoot, drag the video into the shoot's Talking folder, and this page turns
it into a script they can cut, put photos and videos on, and send to CapCut. The photographer sees her page: her
words (WORDS, word for word from her talking-reel.html, talking_core.py and server.py), her layout, her steps.
Underneath it is ours: served by the posting server like the reel page and the words page, every request behind
the pickers' guard, the record kept by talking_rec.py (one writer at a time, a counter so a page can never wipe
what the chat just wrote), no path and no file's place ever sent to or taken from the page, every word of theirs
put on the page as text.

The page is built in sub-stages (the plan, Stage C). This file, talking_css.py, talking_js_core.py and
talking_js_step1.py are C1: the whole page's structure, every route, the state and its 3-second refresh, and
step 1 (Add my video, the videos, Edit my video, the status line, who places the photos, the lines to copy).
C2 is talking_js_script.py (the sentences, a click on a word, the highlight bar, the Move row, the bars above the
words, dragging a bar, a bar's menu) and talking_js_pick.py (the photo picker and the video picker).
C3 is talking_js_preview.py (playing the cut or the whole, a photo or a video where it will sit, themselves in
the corner, the zooms, the captions, dragging and sizing on the preview, the phone guides, step 3's chips).
C4 is talking_js_timeline.py (the dock across the bottom: the ruler, the clips and the photo blocks, scrubbing, a
clip's ends and a photo block's ends, Split, Delete, Speed, Zoom, the timeline's own zoom, the keys for Undo, Redo
and Delete, and Make it in CapCut with its result box).

Routes (GET: our host, never another website's page; POST: the pickers' guard, then one JSON object; the kit by
its folder name; everything wrapped so the server stays up):
    GET  /talking.html?kit=              the page
    GET  /talking-state?kit=[&rev=&mark=][&photos=1]   talking_rec.state_for_page: everything the page draws
                                         from; with the counter and the mark the page holds, only {ok, rev, mark,
                                         working, step, make} while neither has moved (a long talk's whole state
                                         is about half a megabyte, and the page asks every 3 seconds). photos=1,
                                         sent only while the photo pop-up is open (her v27 "+ Add more photos"):
                                         photos dropped into the Photos folder are numbered first, at the end
    GET  /talking-state?kit=&only=make   only {ok, make}: what the page asks once a second while a make is at work
    GET  /talking-video?kit=             the small copy of their talking video, in pieces when asked (Range)
    POST /talking-open  {kit}            makes <kit>/Talking if it isn't there and opens it
    POST /talking-start {kit, video}     Edit my video: `video` is the key the state gave. A video whose script
                                         was made before comes back with its edit, nothing transcribed again;
                                         otherwise a job of its own turns it into words (talking_rec.start)
    POST /talking-save  {kit, base, page, saved}   talking_rec.save_from_page (up to SAVE_CAP bytes)
    POST /talking-version {kit, op: new | switch | rename, id, name}   her "Your talking reels" bar (v25):
                                         talking_rec.version_op
    POST /talking-make  {kit[, dry]}     Make it in CapCut, in a job of its own (talking_rec.start_make); the page
                                         then asks /talking-state how it stands ("make") and shows her result box.
                                         `dry: true` (hers too; her page never sends it) plans and writes nothing
    POST /talking-capcut {kit}           Open CapCut (her v27: the bar's button once a reel was made, and the
                                         result box's): the reel page's road, posting_queue.open_capcut, naming
                                         the open reel's newest project; her "I couldn't open CapCut." when this
                                         reel was never made (open_capcut_for_page)
The video picker uses the reel page's own routes: /reel-footage?kit=&for=talking (the list only: no "not ready",
the reel page's record never rewritten; asked ONLY when the picker opens, since asking gets every Footage video
ready), /reel-video, /reel-strip, /reel-open {what: "footage"}. The photos are the pickers' small copies
(/kit-photo, by number); which photos there are rides on every whole state ("photos", see _to_draw).

The path at the top (her v27, section 7; her page line 252: C([[C.postKit, C.kit], ['Reels', C.reels], ['Talking to
camera', null]])): Home › <shoot> post kit › Reels › Talking to camera, built by look.crumbs (Lane D's, with its
CSS and her Home link), the two steps after the post kit this page's own (CRUMB_WORDS). Her Back pill stays in
the bar, hidden, as on her page. Reels links to the reel page of the same shoot (the chooser, once that lands).

A Mac and a PC: the page opens on both. On a PC Edit my video needs the free add-ons: without them
it says so at once, with the words to copy into the chat (#pcSetup); "Finder" reads File Explorer and the two Undo tooltips name Ctrl.
"""
import html
import json
import os
import re
import sys
import threading
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arrange          # noqa: E402
import brand            # noqa: E402
import look             # noqa: E402
import reel_page        # noqa: E402
import kit_ready        # noqa: E402
import kit_points       # noqa: E402  (ours: a post kit that points at its photos and videos where they are)
import addons           # noqa: E402
import this_computer    # noqa: E402
import talking_rec as TR  # noqa: E402
import talking_css      # noqa: E402
import talking_js_core  # noqa: E402
import talking_js_step1  # noqa: E402
import talking_js_script  # noqa: E402
import talking_js_pick  # noqa: E402
import talking_js_preview  # noqa: E402
import talking_js_timeline  # noqa: E402

GET_PATHS = ("/talking.html", "/talking-state", "/talking-video")
POST_PATHS = ("/talking-open", "/talking-start", "/talking-save", "/talking-make", "/talking-version", "/talking-capcut",
              "/talking-choose", "/talking-autoplace", "/talking-drop", "/talking-libadd")   # v37
SAVE_CAP = 200000            # hers: a save may be this big (2000 cuts and 500 stretches)
LOOK_EVERY_MS = 3000         # hers: the page looks for the assistant's cut, and a finished script, every 3 seconds
TOAST_MS = 2600              # hers
UNDO_STEPS = 60              # hers
REV = re.compile(r"[0-9]{1,12}")
MARK = re.compile(r"[0-9a-f]{12}")
# The page's script, in the order it runs. Each later sub-stage adds its own file here.
JS_PARTS = (talking_js_core.JS, talking_js_step1.JS, talking_js_script.JS, talking_js_pick.JS, talking_js_preview.JS,
            talking_js_timeline.JS)
FOOTAGE_EVERY_MS = 4000      # hers: while the video picker is open and a video is still being got ready
COPIES_EVERY_MS = 4000       # ours: while a photo the page shows has no small copy yet, look for it again
COPIES_TRIES = 90            # ...this many times with nothing new, then no more (a copy that never comes)
START_JS = "window.Talk.start();"

# Every line of hers a photographer can see on this page, word for word (pages/talking-reel.html, v24; the lines
# her server and her engine send are talking_rec.JOB_WORDS and MAKE_WORDS, joined in below). In a line, {b} and
# {eb} are where her bold starts and ends, {br} her line break, and any other {name} a blank the page fills in
# (always as text). tests/talking_page_check.py --only words compares these with her files, both ways.
WORDS = {
    "back_kit": "Back to the post kit",
    "eyebrow": "Talking reel",
    "title": "{short} talking reel",
    "doc_title": "{short} · talking reel",
    "lede": "Talk to the camera, as messy as you like. The Assistant cuts it for you, and can add your photos and videos "
            "with what you say. Then it's made in CapCut.",   # v37 (her approved mock-up)
    # step 1
    "s1_h2": "Your video",
    "s1_say": "Press {b}Add my video{eb} and this shoot's Talking folder opens.{br}Drag your video in, pick it here, "
              "then press {b}Edit my video{eb}.",
    "add_video": "▶ Add my video",
    "edit_video": "Edit my video",
    # v37 (Nicole's approved mock-up, Dec 2)
    "vc_none": "Choose your video", "vc_none_say": "The one where you're talking to the camera. It stays where it is.",
    "vc_choose": "Choose video", "vc_change": "Change", "vc_here": "Or one already here:", "vc_say": "{dur}in your Talking folder",
    "mode_q": "What should the Assistant do?",
    "mode_cuts": "Just the cuts", "mode_cuts_say": "It cuts out the warm-up, the restarts and the long pauses. You add any photos or videos yourself.",
    "mode_vis": "Cuts and visuals", "mode_vis_say": "It cuts it, then puts your photos and videos with what you say. You can swap any of them after.",
    "mode_vis_none": "Add photos or videos to this post first, then the Assistant can place them.",
    "vis_lab": "Anything about the visuals?", "vis_opt": "(optional)",
    "vis_ph": "For example: the behind-the-scenes clip when I talk about the shoot, only the baby photos, or open on my favorite photo.",
    "go_cuts": "The Assistant cuts it like an editor. You add any visuals yourself.",
    "go_vis": "The Assistant cuts it like an editor and places your photos and videos.", "go_first": "Choose your video first.",
    # v41 (Nicole's approved mock-up, Dec 13): no quick edit; Edit my video gives the line for the Assistant's full edit
    "ask_h": "Copy this into the chat, and the Assistant edits your video.",
    "ask_vis": "It cuts it like an editor, then places your photos and videos by what you mean.",
    "ask_vis_note": "It cuts it like an editor, then places your photos and videos by what you mean, following your note.",
    "ask_cuts": "It cuts it like an editor. You add any photos or videos yourself after.",
    "line_vis": "Edit my talking reel for {short}",
    "line_vis_note": "Edit my talking reel for {short}. About the visuals: {note}",
    "line_cuts": "Edit my talking reel for {short}, just the cuts",
    "copied_btn": "Copied",
    "ask_copied": "Copied. Paste it into the chat. Your edit shows up below when it's done.",
    "ed_h": "Editing your video…", "ed_say": "It takes a few minutes. You can leave this page open and come back.",
    "ed_words": "Writing down your words", "ed_cut": "Cutting it like an editor", "ed_place": "Placing your photos and videos",
    "ready2_h": "Your edit is ready below.",
    "ready2_vis": "Cut like an editor, with your photos and videos placed by what you mean. Watch it, and change anything you like.",
    "ready2_cuts": "Cut like an editor. Highlight any words in your script, then Add photos or Add video.",
    "wait2_h": "Your edited video shows up here when it's done.", "wait2_say": "Nothing to do here until then.",
    "ready_cuts": "Your edit is ready below: cut, no visuals yet.", "ready_cuts_say": "Highlight any words in your script, then Add photos or Add video.",
    "ready_vis": "Your quick edit is ready below: cut, with photos and videos placed by matching your words.",
    "ready_vis_say": "Want the full edit? The Assistant cuts it like an editor and places everything by what you mean, with a shape that builds. Nothing happens until you ask:",
    "ready_vis_note": "Want the full edit? The Assistant cuts it like an editor and places everything by what you mean, following your note (\u201c{note}\u201d). Nothing happens until you ask:",
    "ready_placing": "Placing your photos and videos…",
    "lib_h": "Your library", "lib_vh": "From your library", "lib_search": "Search: laughing, beach, the Hannah shoot…", "lib_every": "Every shoot",
    "lib_vsay": "Tap a clip and it plays over your video on these words.", "lib_bringing": "Bringing it in…", "lib_none": "Nothing in your library matches that.",
    "dropping": "Putting it with those words…", "drop_cut": "Every word there is cut. Drop it on words you kept.",
    "ready_none": "Your edit is ready below: cut. There are no photos or videos in this post to place yet.",
    "ready_none_say": "Add photos or videos to this post, then come back: the Assistant places them with what you say.",
    "ready_unplaced": "Your edit is ready below: cut. The Assistant couldn't place your photos and videos this time.",
    "go_chat": "Say \u201cgo\u201d in the chat for the full edit",
    "choosing": "Choose your video in the window that opened.", "chose_cant": "That video couldn't be brought in. Try another, or tell the Assistant where it is.",
    "no_videos": "No videos in the Talking folder yet.",
    "talking_open": "Your Talking folder is open in Finder",
    "swap_ask": "{b}Edit {new} instead?{eb} Your edit of {old} is kept, but this page will show the new one. Press "
                "{b}Edit my video{eb} again to go ahead.",
    "working": "Working on it…",
    "status_working": "{b}{step}{eb} A minute of video takes about a minute.",
    "status_ready": "{b}{video}{eb}: {n} words, {dur} of video",
    "status_after": ", {b}{after}{eb} after the cuts.",
    "secs": "{t} s",
    "cut_say": "Copy this into the chat, and the Assistant cuts the script like an editor: the warm-up, the restarts, "
               "the words said twice. Nothing you keep is changed.",
    "cut_line": "Cut my talking reel for {short}",
    "copy": "Copy",
    "copied": "Copied. Paste it into the chat.",
    "who_h": "Your photos and videos",
    "who_say": "Who puts them with what you say?",
    "who_me": "I'll add them",
    "who_me_say": "Highlight any words, then Add photos or Add video.",
    "who_me_toast": "Highlight any words, then Add photos or Add video",
    "who_asst": "The Assistant places them",
    "who_asst_say": "A photo with each part. Swap any you like.",
    "place_say": "Copy this into the chat, and the Assistant puts your photos with what you say:",
    "place_say_wait": "Once your script is ready, copy this into the chat and the Assistant puts your photos with what "
                      "you say:",
    "place_line": "Place the photos in my talking reel for {short}",
    "cut_place_line": "Cut my talking reel and place the photos for {short}",
    "didnt_work": "That didn't work",
    # step 2: the script and the preview
    "s2_h2": "Watch it and make it yours",
    "s2_say": "Click any word to go to it; the spacebar plays and pauses. {b}Highlight words{eb} to add photos or "
              "a video there, cut them, bring them back, or add a punch in or a slow zoom. Each photo sits above the "
              "words it goes with: click it for where it goes, drag its ends to stretch or shrink it, or drag it to move "
              "it. On the preview, drag a photo, yourself in the corner or the caption to move it; the round handle "
              "makes it bigger or smaller.",
    "punch": "Punch in",
    "slow_zoom": "Slow zoom",
    "sped_up": "Sped up",
    "cut": "Cut",
    "screen_title": "Click to play or pause",
    "knob_photo": "Drag to make the photo bigger or smaller",
    "knob_me": "Drag to make yourself bigger or smaller",
    "knob_cap": "Drag to make the captions bigger or smaller",
    "g_reels": "Reels", "g_likes": "1,204", "g_comments": "36", "g_shares": "18", "g_user": "yourname",
    "g_follow": "Follow", "g_audio": "♫ Original audio",
    "guides": "Phone guides",
    "guides_title": "Shows what Instagram covers on a reel",
    "cut_mode": "Play the cut version",
    "move": "Move",
    "move_none": "None",
    "move_part": "on part of it",
    # the highlight bar
    "sel_photo": "+ Add photos",
    "sel_video": "+ Add video",
    "sel_back": "Bring back",
    "sel_nozoom": "No zoom",
    "zoom_punch_toast": "Punch in on those words",
    "zoom_slow_toast": "Slow zoom across those words",
    "zoom_none_toast": "No zoom on those words",
    # a photo's bar, its menu, the photo picker
    "spot_full": "Full screen",
    "spot_pip": "Full screen, you in the corner",
    "spot_center": "Center",
    "spot_corner": "Small corner",
    "spot_short_pip": "You in corner",
    "spot_short_corner": "Corner",
    "now_on": "Now on “{words}”",
    "change_video": "Change video",
    "change_photos": "Change photos",
    "change_photo": "Change photo",
    "remove_one": "Remove this one",
    "remove": "Remove",
    "remove_all": "Remove all {n}",
    "put_back": "Put it back",
    "removed": "Removed. Undo brings it back.",
    "removed_many": "Removed. Undo brings them back.",
    "pm_words": "“{words}”",
    "pick_head": "Pick photos",
    "pick_alt": "Photo {n}",
    "pick_for": "Photos for “{words}”",
    "close": "Close",
    "pick_say": "Pick one, or several to flash through those words one after another, in the order you click them.",
    "pick_use": "Use this photo",
    "pick_use_many": "Use these {n}",
    "pick_count": "{n} photos, flashing through in this order",
    # her v27: + Add more photos in the photo pop-up's footer (her Add photos block, Nov 14 and 16). The two
    # "in" lines are her one template, `${k} new photo${k === 1 ? '' : 's'} in, at the end.`, held whole
    "add_photos": "+ Add more photos",
    "add_photos_title": "Opens this shoot's Photos folder in Finder",
    "add_photos_opening": "Opening your Photos folder in Finder...",
    "add_photos_open": "The Photos folder is open in Finder. Drag photos in and they show up here.",
    "add_photos_cant": "Could not open the folder. Is the photo drive plugged in?",
    "photos_in": "{k} new photos in, at the end.",
    "photo_in": "1 new photo in, at the end.",
    # the video picker
    "vp_head": "Add a video",
    "vp_for": "A video for “{words}”",
    "vp_say": "Your videos come from this shoot's Footage folder. Pick one, find where it should start, and press "
              "{b}Use from here{eb}. It plays without its sound, under what you're saying.",
    "vp_use": "Use from here",
    "vp_at": "Starts at {t}",
    "vp_wait": "{length} · getting it ready",
    "vp_none": "No videos in this shoot's Footage folder yet. Press {b}Open my Footage folder{eb}, drag your videos in, "
               "then press {b}I added videos{eb}.",
    "vp_open": "Open my Footage folder",
    "vp_refresh": "I added videos",
    "footage_open": "Your Footage folder is open in Finder",
    # step 3
    "s3_h2": "Captions",
    "s3_say": "Your words on screen one at a time, as you say them. Drag the word on the preview to put your captions "
              "wherever you like, and drag its round handle to make them bigger or smaller. They come into CapCut as "
              "plain text so you can give them your own style there.",
    "cap_on": "Captions on",
    "cap_off": "No captions",
    "cap_reset": "Put the captions back to how they were",
    # the timeline
    "play": "Play",
    "pause": "Pause",
    "split": "Split",
    "split_title": "Split the clip where the line is",
    "delete": "🗑 Delete",
    "delete_title": "Delete the clip you picked (or press Delete)",
    "delete_clip": "🗑 Delete clip",
    "delete_photo": "🗑 Delete photo",
    "speed": "Speed",
    "speed_x": "{v}×",
    "zoom": "Zoom",
    "undo": "↶ Undo",
    "redo": "↷ Redo",
    "undo_title": "Undo (⌘Z)",
    "redo_title": "Redo (⇧⌘Z)",
    "zoom_out": "Zoom out",
    "zoom_tl": "Zoom the timeline",
    "zoom_in": "Zoom in",
    # ours (Nicole's fine-tune mock-up, Dec 3): a clip's end goes by time
    "tl_hint": "Drag to scrub · drag a clip's end to fine-tune the cut, a split second at a time, and everything after it "
               "moves along · a photo's ends only move the photo · spacebar plays",
    "tl_hint_words": "Drag a clip's end to fine-tune the cut (sound and picture together) · a photo's ends only "
                     "change which words it covers · Split cuts between two words",
    "tl_photo_title": "Drag either end to change which words this covers",
    "tl_photo_x": "Delete this photo",
    "tl_clip_title": "{words} · drag an end to fine-tune the cut (sound and picture together)",
    "tl_clip_x": "Delete this clip",
    "tl_photos": "{n} photos · {spot}",
    "tl_video": "{name} · {spot}",
    "no_words_left": "That would leave the photo no words",
    "photo_now_on": "Photo now on “{words}”",
    "split_no_clip": "Move the line onto a clip to split it",
    "split_one_word": "That clip is one word, so it can't be split smaller",
    "split_before": "Split before “{word}”",
    "tl_more": "more of your video here · let go and everything after moves over",
    "tl_trimmed": "trimmed · let go and everything after moves up",
    "tl_as_was": "as it was",
    "edge_more": "{s} s more of your video, sound and picture",
    "edge_trimmed": "Trimmed {s} s, sound and picture",
    "cut_clip": "Cut. Undo brings it back, or find it crossed out in your script.",
    # fixing a word the transcriber got wrong (her v27, Nov 17): the legend, the highlight bar's fourth group, the
    # small box, its hover line and its toasts
    "legend_fixed": "Fixed word",
    "legend_fix_hint": "Wrong word? Double-click it and type the right one.",
    "sel_fix": "Fix the words",
    "fix_ok": "Fix",
    "fix_back": "Undo fix",
    "fix_back_title": "Go back to what was heard",
    "fix_in_label": "The right words",
    "fix_cancel": "Cancel",
    "fixed_title": "You fixed this. It was heard as \"{w0}\".",
    "fix_empty": "Type the right word first. To take a word out, use Cut.",
    "fix_back_toast": "Back to what was heard",
    "fixed_toast": "Fixed. Your captions use it now.",
    "photo_deleted": "Photo deleted. Undo brings it back.",
    "nothing_undo": "Nothing to undo",
    "undone": "Undone",
    "nothing_redo": "Nothing to redo",
    "redone": "Redone",
    # the make bar and the result box
    "sum": "{b}{t}{eb} of talking · {photos} · {zooms}",
    "sum_photo": "{n} photo", "sum_photos": "{n} photos",
    "sum_video": " · {n} video", "sum_videos": " · {n} videos",
    "sum_zoom": "{n} zoom", "sum_zooms": "{n} zooms",
    "sum_fast": " · {n} sped up",
    "sum_caps_on": " · captions on", "sum_caps_off": " · captions off",
    "sum_empty": "Add your video to start",
    "make": "Make it in CapCut",
    "making": "Making it…",
    "made_h2": "It's in CapCut",
    # v27: the say line names the project to click (her <b>${esc(r.project || 'your new project')}</b>)
    "made_say": "Open CapCut, click {b}{project}{eb} at the top of your projects, give your captions your look, and export.",
    "made_project_fallback": "your new project",
    # v27: Open CapCut, in the bar once a reel was made and in the result box (her openCapCut and /capcut/open)
    "open_capcut": "Open CapCut",
    "capcut_opening_say": "CapCut is opening. Your newest project is at the top of the list.",     # the box's span
    "capcut_opening_toast": "CapCut is opening. Your newest project is at the top.",             # the bar's toast
    "capcut_cant": "I couldn't open CapCut.",
    "capcut_missing": "CapCut doesn't seem to be on this Mac. It's free from capcut.com.",      # her server's; a Mac only
    # the one line her maker prints into the result box (talking_capcut.py; ours is talking_make.MADE_LISTED and
    # MADE_OPEN, the very same words: the test holds the two together)
    "made_listed": "Made \"{project}\" in CapCut. Open CapCut and it's at the top of your projects.",
    "made_open": "Made \"{project}\" in CapCut. CapCut is open, so it will show up in your projects in a moment; if it "
                 "isn't there, quit and reopen CapCut.",
}
WORDS.update({"job_" + k: v for k, v in TR.JOB_WORDS.items()})       # her engine's lines (talking_core.py)
WORDS.update({"make_" + k: v for k, v in TR.MAKE_WORDS.items()})     # her server's lines (server.py make_talking)

# Every line of ours on this page, each with why it is ours. (line, reason.) All drafts for Nicole to reword.
# Several talking reels from one shoot (her v25, Nov 12): the "Your talking reels" bar under the title. Hers,
# word for word (pages/talking-reel.html and server.py, handoff v25; tests/reels_check.py compares them with her
# page). The bar itself and its script are the reel page's (reel_page.reels_bar, REELS_JS): one bar, two pages.
REELS_WORDS = dict({k: v for k, v in reel_page.REELS_WORDS.items() if k not in ("reels_reach", "reels_failed")},
                   reels_label="Your talking reels",
                   reels_which="Which talking reel you're working on",
                   reels_new="+ Start a new talking reel",
                   reels_first=TR.TALK_FIRST,
                   reels_still_script=TR.STILL_SCRIPT)

# The path at the top (her v27 crumbs.js, called on her page as [[post kit, kit], ['Reels', reels], ['Talking to
# camera', null]]): her two steps after the post kit, word for word; Home and the kit's crumb are look.CRUMB_WORDS.
CRUMB_WORDS = {"reels": "Reels", "here": "Talking to camera"}

OUR_WORDS = {
    # v26 drive safety (T14): Choose video pressed again while a video from another drive is still being copied in
    "chose_busy": ("A video is still being copied into this post. Give it a moment, then choose again.",
                   "a video from another drive is copied and checked, which takes a while for a long one; hers copied "
                   "under one hidden name, so a second press wrote into the first one's half-copy"),
    # several talking reels (v25): see reels.py; and a reel being made in CapCut is not left half way
    "reels_taken": (TR.reels.NAME_TAKEN, "hers lets two reels share a name; the chat tells them apart by name"),
    "reels_most": (TR.reels.TOO_MANY, "nothing can ever be removed, so there is an end to how many a shoot keeps"),
    "reels_still_making": (TR.STILL_MAKING, "hers makes a reel inside one request; ours is a job the page can ask about meanwhile"),
    "coming": ("{name} is still being copied into your Talking folder. It shows up here when it's done.",
               "hers lists a video while it is still copying in, and Edit my video then reads half a file; ours "
               "waits for it, as the reel page does for Footage"),
    "copy_failed": ("Select the words and copy them",
                    "the app's pane can refuse a copy; hers then says nothing (the words page's own line)"),
    "cant_open": ("Could not open the folder. Ask the Assistant to open it.",
                  "her talking page says its folder is open whether or not it opened; this is her reel maker's line"),
    "behind": (reel_page.OUR_WORDS["behind"],
               "the folder can open behind the Claude app; every folder button of the Assistant says so"),
    # Nicole's v36 (section 12): Use it in a reel › Talking to camera on a vault clip. The video is pointed at, never
    # copied, so a video on another drive than the vault can't be used this way (the vault's own + Add is the way).
    "use_cant_link": ("That clip's video couldn't be set as your talking video just now. It has to be on the same drive as your "
                      "vault; otherwise add it to your vault's Talking folder with Add my video.",
                      "ours: her practice copy had no way for a vault clip to become the talking video"),
    # (v36 fix round) the talking record is being written by something else at the very moment of Use it in a reel
    "use_busy": ("Your talking reel is being saved just now. Go back and press Talking to camera again in a moment.",
                 "ours: the record's lock was held; before, it said the clip had to be on the same drive"),
    "cant_reach": ("I couldn't reach the Assistant just now. Try again in a moment.",
                   "hers shows the browser's own error words when her server is not there"),
    "not_understood": (arrange.NOT_UNDERSTOOD, "a request her page could never send is refused in plain words"),
    "newer": (TR.NEWER, "hers has no counter: a save from a page that had not seen the assistant's cut wipes it"),
    "busy": (TR.BUSY, "two saves at the same moment; hers has one process and no lock across programs"),
    "trouble": (TR.TROUBLE, "a record that would not be read just now; hers shows an empty edit"),
    "vp_cant": ("{length} · I couldn't get this one ready to use here",
                "a Footage video whose small copy could not be made: her picker opens an empty player for it; the "
                "reel page's own line for it says its moments and the reel still work, which is not so on this page"),
    "vp_lowspace": ("{length} · your photo drive is almost full, so I couldn't get this one ready",
                    "the same, when the reason is a nearly full drive (her own page says \"almost full\")"),
    "asking_note": (TR.APPLE_NOTE,
                    "the Mac's box carries Apple's fixed sentence about sending speech data to Apple; ours only ever "
                    "asks the Mac to do it by itself (transcribe.swift), and a photographer reading the box needs to "
                    "hear that while they decide (seen on the real box, Nov 12)"),
    "undo_title_pc": ("Undo (Ctrl+Z)", "a PC has no ⌘ key"),
    "redo_title_pc": ("Redo (Ctrl+Shift+Z)", "a PC has no ⌘ key"),
    # several clips picked at once on the timeline (Dustin, Nov 12; hers picks one clip at a time)
    "multi_hint": ("Hold Command and click to select more than one clip · hold Shift and click to select every clip in between",
                   "hers has no way to pick several clips; a line of its own under her help line, which stays word for word"),
    "multi_hint_pc": ("Hold Ctrl and click to select more than one clip · hold Shift and click to select every clip in between",
                      "a PC has no Command key"),
    "multi_selected": ("{n} clips selected · Speed, Zoom and Delete change all of them · a Slow zoom on clips side by side is one "
                       "long zoom · press Escape to let go",
                       "what is picked, and what a press will now do, said where the help line is"),
    "delete_clips": ("🗑 Delete {n} clips", "her button reads Delete clip; with several picked it says how many it will take"),
    "delete_title_many": ("Delete the clips you picked (or press Delete)", "her tooltip, for several"),
    "cut_clips": ("Cut {n} clips. Undo brings them back, or find them crossed out in your script.", "her line for one clip, for several"),
    "zoom_joined": ("One slow zoom across {n} clips", "says that the clips side by side now share one zoom (each still shows her Slow zoom badge)"),
    "zoom_some_joined": ("Slow zoom added. Clips side by side share one long zoom; the others each have their own.",
                         "the same, when only some of the picked clips touch"),
    "zoom_all_joined": ("Slow zoom added. Clips side by side share one long zoom.",
                        "the same, when there is more than one group of clips side by side and no clip by itself"),
    # the two small menus for Speed and Zoom on the timeline (Dustin, Nov 13; hers are rows of chips)
    "menu_label": ("{name}:", "her words Speed and Zoom now sit inside a button, before what the clip has: \"Speed: 1×\", \"Zoom: Slow zoom\""),
    "mixed": ("Mixed", "what a menu's button says when the clips picked do not agree (hers picks one clip at a time)"),
    # how much and how fast a zoom moves, two rows under the Zoom menu's items (Dustin, Nov 13: presets, no
    # sliders; hers has one amount and a steady speed). Drafts for Nicole.
    "how_much": ("How much", "the name of the row that sets how far a zoom goes in"),
    "amt_subtle": ("Subtle", "the smallest of the three amounts"),
    "amt_medium": ("Medium", "the middle amount: hers, what every zoom has until one is chosen"),
    "amt_strong": ("Strong", "the largest of the three amounts"),
    "how_fast": ("How fast", "the name of the row that sets how quickly a zoom moves"),
    "pace_quick": ("Quick", "a slow zoom that moves in its first second and then holds"),
    "pace_whole": ("Whole clip", "a slow zoom that moves across its whole stretch: hers"),
    "pace_instant": ("Instant", "a punch in that is simply closer from its first frame: hers"),
    "pace_push": ("Quick push", "a punch in that pushes in over about a third of a second and then holds"),
}
# v33 and v34 (Nov 30): the first cut is the Assistant's own, made the moment the script is; the chat's cut is a
# small, optional way to improve it; and a circle beside "you in the corner". All drafts for Nicole.
OUR_WORDS["first_cut_say"] = (
    "The Assistant has already cut your script: the warm-up, filler, words said twice and restarts. What it cut is "
    "crossed out in your script below. Highlight any of it and press Bring back.",
    "her v33: \"The assistant cuts it every single time\"; her page has no line for a cut that is already made")
OUR_WORDS["finer_cut_say"] = (
    "Want a closer cut? Copy this into the chat and the Assistant goes through it like an editor:",
    "the chat's cut is no longer the required next step (her v33, section 2): a small line, for those who want it")
OUR_WORDS["spot_circle"] = ("Full screen, you in a circle",
                            "her v34, section 6: a circle beside her \"Full screen, you in the corner\", which stays word for word")
OUR_WORDS["spot_short_circle"] = ("You in circle", "the short name on a photo's bar, beside her \"You in corner\"")
# v41 (Nicole, Dec 13): the corner box, framed on them, in the photo menu ("Your corner box")
OUR_WORDS["box_head"] = ("Your corner box", "the heading over the corner box's settings in a photo's menu")
OUR_WORDS["box_sq"] = ("Square", "a corner box shape")
OUR_WORDS["box_tall"] = ("Rectangle", "a corner box shape (4:5)")
OUR_WORDS["box_circ"] = ("Circle", "a corner box shape")
OUR_WORDS["box_zoom"] = ("You in the box", "the slider: smaller or bigger inside the box")
OUR_WORDS["box_pan"] = ("Move yourself inside the box", "the tick: dragging the box on the preview moves them inside it")
OUR_WORDS["box_tip"] = ("Drag the box on the phone to move it. Drag its dot to make it bigger or smaller. "
                        "It's the same box on every corner photo, in all your talking reels.", "under the corner box settings")
OUR_WORDS["box_reset"] = ("Put it back", "puts the shape, the framing and where the box sits back to how they start")
OUR_WORDS["made_circle_square"] = (
    "One thing: your circle came into CapCut as a small square of you, not a circle. In CapCut, click that small clip of "
    "you, then Mask, then Circle.",
    "talking_make.CIRCLE_SQUARE, said after the made line in the result box when CapCut's own Circle mask could not be "
    "written (none found on this computer, or the switch is off): the page says so honestly")
OUR_WORDS["made_only"] = (
    "Made \"{project}\" in CapCut.",
    "talking_make.MADE_ONLY: the reel is made but could not be added to CapCut's list of projects, so neither of her "
    "two lines would be true")
OUR_WORDS["made_only_note"] = (
    "Made \"{project}\" in CapCut. {note}",
    "the same, with capcut.py's own note after it on the same line (what to do so the reel shows up in CapCut), as "
    "the photo reel's page shows it")
# Her v33, section 3 (last bullet): "The Assistant places them" means photos AND videos. Her own lines (who_asst_say,
# place_say, place_say_wait, place_line, cut_place_line) say photos only, and stay word for word for a post kit with
# no Footage video. With Footage videos in the kit the page says these instead, {things} and {one} filled in for
# what the kit holds: photos and videos, or (a single post: one video and no photos) videos alone. Drafts for Nicole.
OUR_WORDS["things_both"] = ("photos and videos", "what the Assistant places, in a post kit with photos and Footage videos")
OUR_WORDS["add_photos_title_single"] = ("Opens a box where you choose more photos for this post",
                                        "a talking single post: + Add more photos opens the box that adds photos (v35), never a folder, so its tooltip can't name Finder (review of v12)")
OUR_WORDS["things_videos"] = ("videos", "the same, in a post with Footage videos and no photos (a single post)")
OUR_WORDS["one_both"] = ("A photo or a video", "the start of the option's small line, beside her \"A photo with each part.\"")
OUR_WORDS["one_videos"] = ("A video", "the same, with no photos in the post")
OUR_WORDS["who_asst_say_v"] = ("{one} with each part. Swap any you like.", "her who_asst_say, for photos and videos")
OUR_WORDS["place_say_v"] = ("Copy this into the chat, and the Assistant puts your {things} with what you say:",
                            "her place_say, for photos and videos")
OUR_WORDS["place_say_wait_v"] = (
    "Once your script is ready, copy this into the chat and the Assistant puts your {things} with what you say:",
    "her place_say_wait, for photos and videos")
OUR_WORDS["place_line_v"] = ("Place the {things} in my talking reel for {short}",
                             "her place_line, for photos and videos; parts/talking-reel.md takes it as it takes hers")
OUR_WORDS["cut_place_line_v"] = ("Cut my talking reel and place the {things} for {short}", "her cut_place_line, the same way")
# (v36 fix round) A talking single post (the standing Single posts kit): its page is titled with the post's own name,
# as a single post's reel page is (before: "Single posts talking reel." for every talking post), its step says "the
# Talking folder" (there is no shoot), and its lines to copy name the post, so the chat can tell two talking posts
# apart (parts/talking-reel.md: kit "Single posts", --reel "<the post's name>"). Drafts for Nicole.
OUR_WORDS["single_short"] = ("Single posts, {post}", "the {short} of her lines to copy, on a talking single post")
OUR_WORDS["s1_say_single"] = (
    "Press {b}Add my video{eb} and the Talking folder opens.{br}Drag your video in, pick it here, then press {b}Edit my video{eb}.",
    "her s1_say on a talking single post: it has no shoot, so not \"this shoot's Talking folder\"")
# (Until Nicole's v32 this page had a "not ready ... make posts from this shoot" line of ours here. No page says
# that any more: a kit with photos and no numbered list gets its list made by the page itself. See kit_ready.py.)
OUR_WORDS.update({"job_" + k: v for k, v in TR.OUR_JOB_WORDS.items()})
# ours (kit points): a post kit that points has no Photos, Talking or Footage folder to open, so on such a kit these
# lines of the page say what is really there. Each stands in for the word of the same name, on that kit only. Drafts.
POINTS_WORDS = {
    "s1_say": "Press {b}Choose video{eb} and pick the one where you're talking to the camera, then press {b}Edit my video{eb}.",
    "vc_say": "{dur}Used where it is. Nothing is copied.",
    "vc_none_say": "The one where you're talking to the camera. It's used where it is, nothing is copied.",
    "no_videos": "No talking video yet. Press Choose video.",
    "add_photos_title": "Opens a box where you choose more photos for this shoot",
    "vp_say": "Your videos come from this post kit. Pick one, find where it should start, and press {b}Use from here{eb}. "
              "It plays without its sound, under what you're saying.",
    "vp_none": "No videos in this post kit yet. Press {b}Add videos{eb} and choose them. They're used where they are, nothing is copied.",
    "vp_open": "Add videos",
    "vp_refresh": "Look again",
}
# what the two presses answer there
POINTS_CHOSE_INSIDE = ("That one is inside the Assistant's own folder, so it can't be used from there. Choose the one on your "
                       "computer or your drive.")
POINTS_NO_FOLDER = "This post kit uses your videos where they are, so there's no folder to open. Press Choose video."
OUR_WORDS.update({"make_" + k: v for k, v in TR.OUR_MAKE_WORDS.items()})

# ours (kit points): on a pointing kit + Add more photos and Add videos open the one box that adds (there is no folder
# to open), and the page looks again the moment its files can be reached, or can't. Each press is taken before the
# page's own handler for that button, which opens a folder.
POINTS_JS = r"""
(function(){
  var T = window.Talk, kit = document.body.dataset.kit;
  function box(after){
    if (!window.open_new_kit_box) return false;
    window.open_new_kit_box({mode: 'add', kit: kit, onDone: function(j){ after((j && j.words) || ''); return false; }});
    return true;
  }
  document.addEventListener('click', function(e){
    var b = e.target && e.target.closest ? e.target.closest('#addPhotos, #vpOpen') : null;
    if (!b) return;
    var photos = b.id === 'addPhotos';
    var open = box(photos ? function(words){ document.getElementById('addPhotosSay').textContent = words; T.poll(true); }
                          : function(words){ if (words) T.toast(words); document.getElementById('vpRefresh').click(); });
    if (open) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  function again(){ if (T.quiet()) T.poll(true); }
  document.addEventListener('kit-points', again);
  document.addEventListener('kit-points-found', again);
})();
"""

CANT_FIND = arrange.CANT_FIND
NOT_UNDERSTOOD = arrange.NOT_UNDERSTOOD



def _putday():
    """round 4: the "Put it on your calendar?" pop-up (ideas_page.putday_tag), or nothing when it can't be loaded."""
    try:
        import ideas_page
        return ideas_page.putday_tag()
    except (Exception, SystemExit):  # noqa: BLE001
        return ""

def not_ready_words(kit):
    """What this page says for a post kit with no numbered photos: why it can't be used, or that its photos are
    being got ready (kit_ready.py: the page makes the list itself, Nicole's v32); for the vault with video clips
    and no photo yet (v29), that a talking reel needs photos, and that B-roll does not."""
    return reel_page.VAULT_OUR_WORDS["talk_no_photos"] if reel_page.has_list(kit) else kit_ready.words(kit)


def no_photos_ok(kit):
    """A single post (v33, "Just one video": one_video.py) is one talking video and no photos: its talking page
    opens all the same (the cut needs no photo; the photo pop-up then has nothing to offer). Every other post kit
    needs its numbered photos, as ever."""
    return reel_page.is_single_kit(kit)


def say(msg):
    TR.say(msg)


def page_words():
    """Every word the page's script may show: hers, then ours (the line only). On a PC her "Finder" is this
    computer's word for it and the two Undo tooltips name Ctrl."""
    w = {k: reel_page.pc_words(v) for k, v in WORDS.items()}
    for k, line in REELS_WORDS.items():
        w.setdefault(k, reel_page.pc_words(line))
    for k, (line, _why) in OUR_WORDS.items():
        w.setdefault(k, line)
    # the bar's two "it didn't go through" lines are this page's own (her talking page shows its own post's words)
    w["reels_reach"], w["reels_failed"] = w["cant_reach"], w["didnt_work"]
    if this_computer.WINDOWS:
        w["undo_title"], w["redo_title"] = w["undo_title_pc"], w["redo_title_pc"]
        w["multi_hint"] = w["multi_hint_pc"]
        w["made_open"] = w["made_open"].replace("quit and reopen", "close and reopen")      # decision 2b.11
    return w


# ---------- the routes ----------

def _bad(words=NOT_UNDERSTOOD, code=400, **more):
    d = {"ok": False, "words": words}
    d.update(more)
    return code, d


def _kit_only(body, keys=("kit",)):
    """The kit a POST names, or None with the answer to give: only the fields this route takes, the kit by its
    folder name in Your Content."""
    if set(body) - set(keys):
        return None, _bad()
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return None, _bad(CANT_FIND, 404)
    return kit, None


def open_talking(body):
    """POST /talking-open {kit}: makes <kit>/Talking if it isn't there and opens it (hers: /talking/open). Her
    toast, with this computer's word for Finder; ours when it could not be opened, or opened behind the window."""
    kit, bad = _kit_only(body)
    if bad:
        return bad
    w = page_words()
    if TR.pointing(kit):                      # ours (kit points): it has no Talking folder, and none is made
        return 200, {"ok": False, "words": POINTS_NO_FOLDER}
    if not TR.talking_ok(kit):                # a link, or not a folder: never opened, never written into
        arrange.log("talking page: the shoot's Talking folder is a link or not a folder, so it isn't opened")
        return 200, {"ok": False, "words": w["cant_open"]}
    d = TR.talking_dir(kit)
    try:
        d.mkdir(exist_ok=True)                # the kit's own folder is there (kit_by_name): only Talking is ever made
    except OSError:
        return 200, {"ok": False, "words": w["cant_open"]}
    ok, note = reel_page._open_folder(d)
    if not ok:
        arrange.log(f"talking page: the Talking folder couldn't be opened: {str(note)[:200]}")
        return 200, {"ok": False, "words": w["cant_open"]}
    return 200, {"ok": True, "words": w["talking_open"] + (w["behind"] if note == "behind" else "")}


def start_from_page(body):
    """v41: Edit my video also asks for the Assistant's full edit (talking_rec.set_full_edit "asked"): the page shows
    the line to copy, and keeps the edit hidden until the Assistant says it is done."""
    code, ans = _start_from_page(body)
    if code == 200 and isinstance(ans, dict) and ans.get("ok"):
        try:
            TR.set_full_edit(arrange.kit_by_name(body.get("kit")), "asked")
        except Exception as e:  # noqa: BLE001  (the video is started either way; the page says so)
            TR.log(f"Edit my video: the full edit could not be marked as asked for ({e.__class__.__name__}: {e})")
    return code, ans


def _start_from_page(body):
    """POST /talking-start {kit, video}: Edit my video. `video` is the key the state gave for a video in the
    Talking folder (never a name, never a path).
      - the video the page is already on, its script ready and made from the file as it is now: nothing to do
        ({"ok": True, "already": True}); the page scrolls to the edit instead of asking;
      - another video whose script was made before: it comes back with its edit and NOTHING is transcribed
        again ({"ok": True, "back": True}); a script that comes back with no edit of its own (another talking
        reel of the same video, say) is cut by rule there and then, as a script just made is (her v33);
      - anything else: talking_rec.start, a job of its own."""
    kit, bad = _kit_only(body, ("kit", "video"))
    if bad:
        return bad
    key = body.get("video")
    if not isinstance(key, str) or not TR.KEY.fullmatch(key):
        return _bad()
    try:
        talks = TR.list_talks(kit)
        talk = TR.talk_by_key(kit, key, talks)
        if talk is None and TR.pointing(kit):
            return TR.start(kit, key)          # ours (kit points): it says why, and writes nothing
        if talk is None:
            return 404, {"ok": False, "why": "gone", "words": TR.JOB_WORDS["not_in_folder"]}
        if TR.job_running(kit) or TR._starting(TR.read_job(kit)):
            return 409, {"ok": False, "why": "working", "words": TR.JOB_WORDS["still_working"]}
        rec = TR.load(kit)
        on_it = rec.get("video") == talk["name"]
        # ours (kit points): "away" (only ever a pointing kit's): its script is made, and needs nothing from the drive
        if on_it and rec.get("words") and rec.get("status") == "ready" and TR.video_state(kit, rec, talks) in ("here", "away"):
            return 200, {"ok": True, "already": True}
        if not on_it:                          # no transcriber is needed for this: it works on a PC too
            entry = TR.words_for(kit, talk["name"])
            if isinstance(entry, dict) and entry.get("words") and entry.get("key") == talk["key"]:
                TR.use_video(kit, talk["name"], first_cut=True)
                return 200, {"ok": True, "back": True}
    except TR.Busy:
        return 503, {"ok": False, "why": "busy", "words": TR.BUSY}
    except (TR.Unreadable, OSError) as e:
        TR.log(f"{kit.name}: Edit my video could not look at the record ({e.__class__.__name__}: {e})")
        return 503, {"ok": False, "why": "trouble", "words": TR.TROUBLE}
    return TR.start(kit, key)


def libadd_from_page(body):
    """POST /talking-libadd {kit, ids}: v37. Library photos ("p…") and clips ("c:…") into this talking single post, as links. Answers
    {ok, photos: {id: photo number}, clips: {id: {key, from}}} for the page to place them."""
    kit, bad = _kit_only(body, ("kit", "ids"))
    if bad:
        return bad
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 40 or not all(isinstance(i, str) and len(i) < 300 for i in ids):
        return _bad()
    try:
        photos, clips = TR.library_into_post(kit, ids)
    except TR.Stop as e:
        return 200, {"ok": False, "words": str(e)}
    return 200, {"ok": True, "photos": photos, "clips": clips}


def drop_from_library(body):
    """POST /talking-drop {kit, id, a, b}: v37. A library photo dragged onto the script: linked into this single post and placed on
    words a to b (any photo or video already on those words gives way)."""
    kit, bad = _kit_only(body, ("kit", "id", "a", "b"))
    if bad:
        return bad
    pid, a, b = body.get("id"), body.get("a"), body.get("b")
    if not (isinstance(pid, str) and re.fullmatch(r"p[0-9]{1,6}", pid) and type(a) is int and type(b) is int and 0 <= a <= b):
        return _bad()
    try:
        TR.place_library_photo(kit, pid, a, b)
    except TR.Stop as e:
        return 200, {"ok": False, "words": str(e)}
    return 200, {"ok": True}


def choose_video(body):
    """POST /talking-choose {kit}: v37. The computer's own window for one video; it is LINKED into the post's Talking folder
    (the same file, no copy; a checked copy only across drives), never over a file of another name's. Answers {ok, name}."""
    kit, bad = _kit_only(body)
    if bad:
        return bad
    w = page_words()
    if not TR.talking_ok(kit) and not TR.pointing(kit):
        return 200, {"ok": False, "words": w["cant_open"]}
    got, why = this_computer.pick_files(w["choosing"], this_computer.VIDEO_PICKS)
    if not got:
        return 200, {"ok": False, "cancelled": why == "cancelled", "words": "" if why == "cancelled" else w["chose_cant"]}
    src = Path(got[0])
    if TR.pointing(kit):
        return _point_at(kit, src, w)          # ours (kit points)
    d = TR.talking_dir(kit)
    try:
        d.mkdir(exist_ok=True)
        same = _same_file_in(d, src)
        if same is not None:
            # (v26 drive safety, T14: "the same video chosen again is recognised and reused") _same_file_in answers
            # the NAME; this read same.name, which raised, so the page said it didn't work
            return 200, {"ok": True, "name": same}
        name, k = src.name, 1
        while (d / name).exists():
            k += 1
            name = f"{src.stem} ({k}){src.suffix}"
        dest = d / name
        # v26 drive safety (T14): the same file (a link) on one drive, as before; across drives the one checked
        # copy (read back and compared, its own part file taken away on any failure), one at a time for a post kit
        reel_page._link_or_copy(src, dest, kit)
    except reel_page.BringingNow:
        return 200, {"ok": False, "words": w["chose_busy"]}
    except OSError as e:
        arrange.log(f"talking page: a chosen video couldn't come in: {e.__class__.__name__}")
        return 200, {"ok": False, "words": w["chose_cant"]}
    return 200, {"ok": True, "name": name}


def _point_at(kit, src, w):
    """choose_video on a pointing kit (ours): the video is POINTED AT as a talking video, where it is: no Talking
    folder, no link, no copy. Its facts are read now, while it can be reached. Answers {ok, name}, as choose_video."""
    try:
        res = kit_points.point(kit, [src], role="talking")
    except kit_points.Trouble as e:
        return 200, {"ok": False, "words": str(e)}
    except OSError as e:
        arrange.log(f"talking page: a chosen video couldn't be pointed at: {e.__class__.__name__}")
        return 200, {"ok": False, "words": w["chose_cant"]}
    if not res["ids"]:
        # inside the Assistant's own folder (the one kind of video the box leaves out), or not readable right now
        return 200, {"ok": False, "words": POINTS_CHOSE_INSIDE if res["left"] and not res["unread"] and not src.is_symlink() else w["chose_cant"]}
    pid = res["ids"][0]
    try:
        kit_points.warm(kit, ids=[pid])
    except (Exception, SystemExit) as e:  # noqa: BLE001  (its facts are read again when it is listed)
        arrange.log(f"talking page: a chosen video couldn't be read yet: {e.__class__.__name__}")
    name = next((v["name"] for v in kit_points.videos(kit, "talking") if v["kp"] == pid), src.name)
    return 200, {"ok": True, "name": name}


def autoplace_from_page(body):
    """POST /talking-autoplace {kit}: v37, Cuts and visuals: the page's own placing, once the script is ready."""
    kit, bad = _kit_only(body)
    if bad:
        return bad
    try:
        n = TR.auto_place(kit)
    except TR.Stop as e:
        return 200, {"ok": False, "words": str(e)}
    out = {"ok": True, "placed": n}
    # ours (v18 fix): the record as it now is, so the page takes it before its next save (that save then carries the
    # counter the placing moved on; before, it went out on the old one and was refused as changed somewhere else)
    try:
        st = TR.state_for_page(kit)
        if st.get("ok"):
            out["state"] = _with_make(kit, st)
    except (OSError, ValueError, TR.Unreadable, TR.Busy):
        pass                                                   # the page looks again by itself, as before
    return 200, out


def save_from_page(body):
    """POST /talking-save {kit, base, page, saved}: talking_rec.save_from_page, which checks every field."""
    if not isinstance(body.get("kit"), str):
        return _bad()
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    code, out = TR.save_from_page(kit, body)
    if code == 200 and out.get("ok"):
        out = _with_make(kit, out)
    elif isinstance(out.get("state"), dict) and out["state"].get("ok"):
        out["state"] = _with_make(kit, out["state"])
    return code, out


def make_from_page(body):
    """POST /talking-make {kit[, dry]}: Make it in CapCut, in a job of its own (talking_rec.start_make). The answer
    is {"ok": True, "job": how it stands} or {"ok": False, "why", "words"} with her line and nothing made. `dry`
    (true or false, nothing else) plans and writes nothing, as hers; her page never sends it."""
    kit, bad = _kit_only(body, ("kit", "dry"))
    if bad:
        return bad
    dry = body.get("dry", False)
    if not isinstance(dry, bool):
        return _bad()
    return TR.start_make(kit, dry=dry)


def _with_make(kit, st):
    """The state, with how the newest Make it in CapCut stands beside it (small: it rides on every answer). A
    WHOLE state (one with the record in it) also gets what the script and the pickers draw with (_to_draw)."""
    try:
        st["make"] = TR.make_for_page(kit)
    except (OSError, ValueError):
        st["make"] = None
    if TR.pointing(kit):                       # ours (kit points): where its files stand, for the strip (never a path)
        try:
            st["pts"] = kit_points.status(kit)
        except (Exception, SystemExit):  # noqa: BLE001
            pass
    if isinstance(st.get("rec"), dict):
        _to_draw(kit, st)
    return st


def _to_draw(kit, st):
    """Beside a whole state: "photos", the shoot's photos as the pickers know them ({n, w, h, v, have, missing},
    numbered as the sheet; the page asks for each small copy by its number, /kit-photo), and "stills", for each
    Footage video on a stretch the number of its first still when one is made ({key: n}; the page asks for it by
    /reel-strip). Only read: nothing is made, started or written here, and no path or file name is in it."""
    photos, stills = [], {}
    try:
        got, _made = arrange.page_photos(kit, TR.kitmod.load_rec(kit), arrange.sheet_rows(kit))
        photos = [{"n": p["n"], "w": p["w"], "h": p["h"], "v": p["v"], "have": bool(p["have"]), "missing": bool(p["missing"])} for p in got]
    except (Exception, SystemExit) as e:  # noqa: BLE001  (the page still works: the pickers show nothing to pick)
        arrange.log(f"talking page: the photos couldn't be listed ({e.__class__.__name__})")
    for x in st.get("shots") or []:
        v = x.get("v") if isinstance(x, dict) else None
        if not isinstance(v, dict) or v.get("gone") or not isinstance(v.get("key"), str) or v["key"] in stills:
            continue
        try:
            strip = reel_page.strip_for_page(kit, v["key"])
        except (Exception, SystemExit):  # noqa: BLE001
            strip = []
        if strip:
            stills[v["key"]] = strip[0]["n"]
    # the standing Single posts kit (v35): this talking single post's own photos and videos, not every single post's
    # (only what the page draws; every save is still checked against the whole list)
    try:
        import single_posts
        own = single_posts.scope(kit, "talk", TR.reel_info(kit)["current"])
    except (Exception, SystemExit):  # noqa: BLE001
        own = None
    if own is not None:
        photos = [p for p in photos if p["n"] in own["photos"]]
        if isinstance(st.get("videos"), list):
            st["videos"] = [v for v in st["videos"] if isinstance(v, dict) and v.get("name") in own["videos"]]
    st["photos"], st["stills"] = photos, stills
    st["footage"] = footage_count(kit)
    if own is not None:      # v37: a single post counts only its OWN Footage videos (not the talking video, not other posts')
        try:
            st["footage"] = len([v for v in TR.footage_list(kit) if v["name"] in own["videos"] and not v["refused"]])
        except Exception:  # noqa: BLE001
            st["footage"] = 0


def footage_count(kit):
    """How many videos are in this post kit's own Footage folder, from a plain listing (nothing opened, nothing
    made): what "The Assistant places them" goes by (her v33: it means photos and videos). 0 when it can't tell."""
    if TR.pointing(kit):                       # ours (kit points): its record's, the same with the drive unplugged
        return len(kit_points.videos(kit, "footage"))
    try:
        d = Path(kit) / reel_page.FOOTAGE
        if not reel_page._own_folder(Path(kit), reel_page.FOOTAGE) or not d.is_dir():
            return 0
        n = 0
        for f in reel_page._listing(d):
            p = d / f
            if not f.startswith(".") and f.lower().endswith(reel_page.VIDEO_EXTS) and not p.is_symlink() and p.is_file():
                n += 1
        return n
    except OSError:
        return 0


def state(kit, rev=None, mark=None, photos=False):
    """What GET /talking-state answers (see the top of this file). `photos` (the page's photos=1, sent only
    while its photo pop-up is open): photos dropped into the Photos folder join the numbered list at the end
    first (talking_rec.photos_landed), so the list's new mark comes back with the whole state."""
    return _with_make(kit, TR.state_for_page(kit, rev, mark, photos=photos))


def make_only(kit):
    """What GET /talking-state?kit=&only=make answers: {"ok": True, "make": how the newest make stands, or None}.
    Nothing else, and nothing is read but the make's own small files."""
    try:
        return {"ok": True, "make": TR.make_for_page(kit)}
    except (OSError, ValueError):
        return {"ok": True, "make": None}


def _one(q, key):
    v = q.get(key, [""])
    return v[0] if v else ""


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _get_page(handler, q):
    import arrange_page
    if _cross_site(handler):
        # a link from another website: the plain "can't find" page, and nothing is looked at or started
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
    rows = arrange.sheet_rows(kit)
    if not rows:
        # Nicole's v32: a kit with photos and no numbered list yet gets its list made here and now, and the page
        # opens (her "Getting your photos ready…" while it does); never "say make posts from this shoot"
        # (the vault with no photo yet has a list, an empty one: its own plain line, as before; a single post,
        # v33, is one talking video and opens with no photo at all: it only ever waits for a list being made)
        single = no_photos_ok(kit)
        instead = (kit_ready.page_instead(kit, arrange_page.plain_page, opens_without=True) if single
                   else None if reel_page.has_list(kit) else kit_ready.page_instead(kit, arrange_page.plain_page))
        rows = arrange.sheet_rows(kit)
        if single and instead is not None:
            return arrange._send_page(handler, instead)
        if not rows and not single:
            if instead is None or reel_page.has_list(kit):
                instead = arrange_page.plain_page(not_ready_words(kit))
            return arrange._send_page(handler, instead)
    if TR.OPEN_BROUGHT:
        try:
            TR.open_brought(kit)     # v32: the open talking reel has no video and one brought from the older pages is there
        except (Exception, SystemExit) as e:  # noqa: BLE001  (the page still opens, on the reel it was on)
            arrange.log(f"talking page: the brought talking reel couldn't be opened ({e.__class__.__name__})")
    try:
        photos, _made = arrange.page_photos(kit, TR.kitmod.load_rec(kit), rows)
        if any(not x["have"] and not x["missing"] for x in photos) and not arrange.cant_make(kit, rows):
            arrange.start_previews(kit)          # the photos' small copies, made in the background, as the pickers do
    except (Exception, SystemExit) as e:  # noqa: BLE001  (the photos' small copies only; the page still opens)
        arrange.log(f"talking page: the small copies couldn't be started ({e.__class__.__name__})")
    use = _one(q, "use")
    if use and reel_page.is_vault_kit(kit) and not reel_page._may_write(handler):
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))     # (fix round) a GET that writes: own links only
    if use and reel_page.is_vault_kit(kit):
        # Nicole's v36 (section 12): a vault clip of the photographer talking, from Use it in a reel › Talking to
        # camera, as the talking video: pointed at (a second name for the shoot's own file), never copied
        ok, words = use_vault_clip(kit, use)
        if not ok:
            return arrange._send_page(handler, arrange_page.plain_page(words))
        handler.send_response(303)          # the page by its own address, on that video
        handler.send_header("Location", "/talking.html?kit=" + quote(kit.name))
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return
    arrange._send_page(handler, page_html(kit.name, idea=_one(q, "idea") or None))


_USE_LOCK = threading.Lock()      # (v36 fix round) one Use it in a reel at a time on this server: a double click is one


def use_vault_clip(kit, use):
    """A shoot's video, by one of its clips ("<shoot's folder>:<clip id>"), as the vault's talking video (Nicole's
    v36, section 12: "a clip of the photographer talking to the camera should be usable as the talking video ...
    point to it, don't copy it"). The whole video (a talking reel is cut from its script, not from the clip's
    start and end) gets a second name in the vault's Talking folder, a hard link on the same drive (reel_page
    .hard_link: never over a file, nothing copied); a video already there under that name IS the same file, or the
    link gets the next free name. Then the open talking reel takes it when it has no video yet, else a new talking
    reel is started on it (the card she presses wins, as on the reel page). (True, "") or (False, words).
    (v36 fix round) All of it one press at a time on this server (a double click made two links' worth of trouble
    and a wrong "same drive" line); the talking record is read BEFORE anything is linked, and a record that can't be
    read or is busy says so in its own words; the clip's shoot must be in the vault; when the open talking reel is
    already on that very video nothing new is started (the address loaded again, or pressed twice)."""
    folder, sep, cid = str(use).rpartition(":")
    if not sep or not folder or not cid:
        return False, NOT_UNDERSTOOD
    why = reel_page.use_clip_words(kit, use)
    if why:
        return False, why
    m, where = reel_page.shoot_clip(folder, cid)
    if m is None:
        return False, where
    with _USE_LOCK:
        try:
            rec = TR.load(kit)
        except TR.Unreadable:
            return False, TR.TROUBLE
        except TR.Busy:
            return False, OUR_WORDS["use_busy"][0]
        except (Exception, SystemExit) as e:  # noqa: BLE001
            arrange.log(f"talking page: the talking record couldn't be read ({e.__class__.__name__})")
            return False, TR.TROUBLE
        talking = kit / TR.TALKING
        src = Path(where)
        try:
            talking.mkdir(exist_ok=True)
            name = _same_file_in(talking, src)
            if name is None:
                base, i = src.name, 2
                name = base
                while (talking / name).exists():
                    name = "%s %d%s" % (src.stem, i, src.suffix)
                    i += 1
                if reel_page.hard_link(src, talking / name) is None:
                    # something else may have put the very same file there a moment ago: look again before saying no
                    name = _same_file_in(talking, src)
                    if name is None:
                        return False, OUR_WORDS["use_cant_link"][0]
        except OSError:
            return False, OUR_WORDS["use_cant_link"][0]
        try:
            if rec.get("video") == name:
                return True, ""                  # already the open talking reel's video: nothing new is started
            if rec.get("video"):
                code, out = TR.version_op(kit, {"op": "new"})
                if code != 200:
                    return False, str((out or {}).get("words") or OUR_WORDS["use_cant_link"][0])
            TR.use_video(kit, name)
        except TR.Unreadable:
            return False, TR.TROUBLE
        except TR.Busy:
            return False, OUR_WORDS["use_busy"][0]
        except (Exception, SystemExit) as e:  # noqa: BLE001
            arrange.log(f"talking page: the vault clip's video couldn't be used ({e.__class__.__name__}: {str(e)[:120]})")
            return False, TR.TROUBLE
    return True, ""


def _same_file_in(folder, src):
    """The name in `folder` that is the very same file as `src` (same inode on the same drive), or None. Only read."""
    want = Path(src).stat()
    for n in sorted(os.listdir(folder)):
        if n.startswith("."):
            continue
        try:
            st = (Path(folder) / n).stat()
        except OSError:
            continue
        if (st.st_ino, st.st_dev) == (want.st_ino, want.st_dev):
            return n
    return None


def _get_state(handler, q):
    if _cross_site(handler):
        return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    if not arrange.sheet_rows(kit) and not no_photos_ok(kit):
        return arrange._send_json(handler, {"ok": False, "words": not_ready_words(kit)}, 404)
    only = _one(q, "only")
    if only:
        # while a make is at work the page asks once a second, and wants nothing but how the make stands: never
        # the whole state (half a megabyte on a long talk), whatever has moved since the page last looked
        if only != "make":
            return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 400)
        return arrange._send_json(handler, make_only(kit))
    rev, mark = _one(q, "rev"), _one(q, "mark")
    photos = _one(q, "photos") == "1"             # the photo pop-up is open: new photos in the Photos folder are numbered first
    # the counter and the mark the page holds: only when both arrive whole is the short answer ever given
    held = REV.fullmatch(rev) and MARK.fullmatch(mark)
    arrange._send_json(handler, state(kit, int(rev), mark, photos) if held else state(kit, photos=photos))


def _get_video(handler, q):
    """GET /talking-video?kit=: the small copy of the record's talking video (the Assistant's own file, made by
    the job), in pieces when the player asks. Never a path in or out; a `v` beside the kit only tells the browser
    it is a new video."""
    if _cross_site(handler) or set(q) - {"kit", "v"}:
        return handler.send_error(404)
    kit = arrange.kit_by_name(_one(q, "kit"))
    copy = TR.preview_for(kit) if kit is not None else None
    if copy is None:
        return handler.send_error(404)
    return reel_page.send_range(handler, copy, "video/mp4")


def handle_get(handler, path, query):
    """Every GET for the talking reel page. Whatever goes wrong, the server answers and stays up."""
    try:
        if not arrange.our_host(handler):
            return handler.send_error(403)
        q = parse_qs(query or "", keep_blank_values=True)
        if path == "/talking.html":
            return _get_page(handler, q)
        if path == "/talking-state":
            return _get_state(handler, q)
        if path == "/talking-video":
            return _get_video(handler, q)
        return handler.send_error(404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            if path == "/talking-video":
                handler.send_error(404)
            elif path.endswith(".html"):
                import arrange_page
                arrange._send_page(handler, arrange_page.plain_page(arrange.trouble_words(e, CANT_FIND)))
            else:
                arrange._send_json(handler, {"ok": False, "words": arrange.trouble_words(e, OUR_WORDS["cant_reach"][0])}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def version_from_page(body):
    """POST /talking-version {kit, op: new | switch | rename, id, name}: hers (/talking/version). Start a new
    talking reel, work on another, or rename one (talking_rec.version_op checks every field)."""
    if not isinstance(body, dict) or set(body) - {"kit", "op", "id", "name"}:
        return _bad()
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if reel_page._standing(kit.name):
        # the standing Single posts kit (v35): each talking reel is one single post, started from Single posts
        import single_posts
        return _bad(single_posts.OUR_WORDS["one_piece"], 409)
    return TR.version_op(kit, {k: v for k, v in body.items() if k != "kit"})


def open_capcut_for_page(body):
    """POST /talking-capcut {kit}: Open CapCut (her v27 /capcut/open, which only runs `open -a CapCut`). Ours goes the
    reel page's road (reel_page.open_capcut_for_page): posting_queue.open_capcut -> capcut.open_capcut, which starts
    CapCut on a Mac or a PC, first adds a reel still waiting for CapCut's list when CapCut is surely closed, says
    "taking a while" when the Mac's open was slow, and names the project to click. The project named is the open
    talking reel's newest make (talking_rec.last_made); her "I couldn't open CapCut." when this reel was never
    made (her route would open CapCut anyway; the page's button is hidden then, so only a crafted request gets
    here). What worked reads her line (capcut_opening_say, with capcut.py's note after it when a reel was
    waiting); a Mac with no CapCut reads her line too; everything else is posting_queue's own plain words (a PC,
    a slow start, CapCut there but not starting). reel_page.TEST_CAPCUT: CapCut is never started from a test.
    Answers {ok, words}."""
    kit, bad = _kit_only(body)
    if bad:
        return bad
    try:
        project = TR.last_made(kit)
    except TR.Unreadable:
        return 200, {"ok": False, "words": TR.TROUBLE}
    if not project:
        return 200, {"ok": False, "words": WORDS["capcut_cant"]}
    if os.environ.get(reel_page.TEST_CAPCUT):
        arrange.log("talking page (test): would open CapCut")
        return 200, {"ok": True, "words": WORDS["capcut_opening_say"]}
    import posting_queue
    ok, said = posting_queue.open_capcut({"reel": {"project": project}}, ok_words=WORDS["capcut_opening_say"],
                                         button=WORDS["open_capcut"])
    if ok:
        return 200, {"ok": True, "words": said or WORDS["capcut_opening_say"]}
    if this_computer.MAC and said.startswith(CAPCUT_NOT_INSTALLED):   # no CapCut on this Mac: her words for it
        return 200, {"ok": False, "words": WORDS["capcut_missing"]}
    return 200, {"ok": False, "words": said or WORDS["capcut_cant"]}


# The start of posting_queue.open_capcut's line when no CapCut was found to start on a Mac ("CapCut doesn't seem to
# be installed on this Mac. It's free from capcut.com."): on a Mac that answer is given in her words instead
# (WORDS capcut_missing). tests/talking_page_check.py holds posting_queue to this start.
CAPCUT_NOT_INSTALLED = "CapCut doesn't seem to be installed"

ROUTES = {"/talking-open": open_talking, "/talking-start": start_from_page, "/talking-save": save_from_page,
          "/talking-make": make_from_page, "/talking-version": version_from_page, "/talking-capcut": open_capcut_for_page,
          "/talking-choose": choose_video, "/talking-autoplace": autoplace_from_page, "/talking-drop": drop_from_library, "/talking-libadd": libadd_from_page}   # v37


def handle_post(handler, path, query):
    """Every POST for the talking reel page, after the pickers' guard (reel_page._json_body: arrange.guard, then
    the body as one JSON object; a save may be SAVE_CAP bytes, everything else the usual small cap). Whatever goes
    wrong, the server answers and stays up."""
    try:
        route = ROUTES.get(path)
        body = reel_page._json_body(handler, path, SAVE_CAP if path == "/talking-save" else reel_page.POST_CAP)
        if body is None:
            return
        if path == "/talking-version" and _cross_site(handler):      # a press from another website's page
            return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
        if route is None:
            return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 404)
        code, out = route(body)
        return arrange._send_json(handler, out, code)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            arrange._send_json(handler, {"ok": False, "words": OUR_WORDS["cant_reach"][0]}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


# ---------- the page ----------

def _json_for_script(obj):
    """JSON that is safe inside a <script> element (no "</script>", no "<!--")."""
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def rich(line, **blanks):
    """One of the lines above as HTML: everything escaped, then {b}, {eb} and {br} as her bold and her line
    break. A blank is filled with text (escaped)."""
    s = html.escape(line, quote=False)
    for k, v in blanks.items():
        s = s.replace("{" + k + "}", html.escape(str(v), quote=False))
    return s.replace("{b}", "<b>").replace("{eb}", "</b>").replace("{br}", "<br>")


# Her little pictures on the phone guides (what Instagram draws over a reel): shapes, no words.
_SVG = "<svg viewBox='0 0 24 24' fill='none' stroke='#fff' stroke-width='2' stroke-linejoin='round'>%s</svg>"
_G_CAMERA = _SVG % "<rect x='3' y='7' width='18' height='13' rx='3'/><circle cx='12' cy='13.5' r='3.5'/><path d='M8.5 7l1.5-2.5h4L15.5 7'/>"
_G_HEART = _SVG % "<path d='M12 20s-7-4.4-9-8.6A4.8 4.8 0 0 1 12 6.6a4.8 4.8 0 0 1 9 4.8C19 15.6 12 20 12 20z'/>"
_G_TALK = _SVG % "<path d='M4 12a8 8 0 1 1 3.6 6.7L3.5 20l1.3-4A8 8 0 0 1 4 12z'/>"
_G_SEND = _SVG % "<path d='M21 3 3 10.5l7 2.5 2.5 7z M10 13l11-10'/>"
_G_DOTS = "<svg viewBox='0 0 24 24' fill='#fff'><circle cx='5' cy='12' r='1.8'/><circle cx='12' cy='12' r='1.8'/><circle cx='19' cy='12' r='1.8'/></svg>"


def _step1(w, short):
    """v37 (Nicole's approved mock-up, Dec 2): Choose video, What should the Assistant do?, the visuals note, Edit my
    video, and the ready card. Her old copy lines stay in the page, hidden, for nothing else to break."""
    e = html.escape
    return (
        "<section class='step s1step' id='step1'><div class='n1'>"
        "<h2><span class='num'>1</span>" + e(w["s1_h2"]) + "</h2>"
        "<div class='vchoose' id='vc'><div class='ic' id='vcIc' aria-hidden='true'>&#127909;</div>"
        "<div class='grow'><b id='vcB'>" + e(w["vc_none"]) + "</b><small id='vcS'>" + e(w["vc_none_say"]) + "</small></div>"
        "<button class='btn main' id='addVideo' type='button'>" + e(w["vc_choose"]) + "</button></div>"
        "<div class='vids-wrap' id='vidsWrap' hidden><span class='vids-lab'>" + e(w["vc_here"]) + "</span><div class='vids' id='vids'></div></div>"
        "<p class='coming' id='coming' hidden></p>"
        "<div><p class='q'>" + e(w["mode_q"]) + "</p><div class='modes'>"
        "<button class='mode' id='whoMe' type='button' aria-pressed='false'><i class='dot'></i><div><b>" + e(w["mode_cuts"]) + "</b>"
        "<span>" + e(w["mode_cuts_say"]) + "</span><div class='pics'><i class='v'></i><i class='v'></i><i class='v'></i></div></div></button>"
        "<button class='mode' id='whoAsst' type='button' aria-pressed='false'><i class='dot'></i><div><b>" + e(w["mode_vis"]) + "</b>"
        "<span id='whoAsstSay'>" + e(w["mode_vis_say"]) + "</span><div class='pics'><i class='v'></i><i></i><i></i><i class='v'></i><i></i></div></div></button>"
        "</div><div class='vis' id='vis' hidden><label for='visNote'>" + e(w["vis_lab"]) + " <small>" + e(w["vis_opt"]) + "</small></label>"
        "<textarea id='visNote' maxlength='400' placeholder='" + e(w["vis_ph"], quote=True) + "'></textarea></div></div>"
        "<div class='go'><button class='btn main' id='startBtn' type='button' disabled>" + e(w["edit_video"]) + "</button><small id='goSay'></small></div>"
        "<p class='status' id='status' role='status'></p>"
        + ("<p class='pcsetup' id='pcSetup' hidden><b>" + e(this_computer.TALKING_SETUP_SAY) + "</b> <button class='btn' id='copySetup' "
           "type='button'>" + e(w["copy"]) + "</button></p>" if addons.needed() else "") +
        "<div class='ready' id='ready' hidden><b id='readyB'></b><p id='readyP'></p><span class='go-chat' id='goChat' hidden>" + e(w["go_chat"]) + "</span></div>"
        # v41 (Nicole's approved mock-up, Dec 13): the line for the full edit, the Assistant working, and done
        "<div class='ask2' id='ask2' hidden><b class='h'>" + e(w["ask_h"]) + "</b><p id='askSay'></p>"
        "<div class='line2'><span id='editLine'></span><button type='button' id='copyEdit'>" + e(w["copy"]) + "</button></div>"
        "<div class='after2' id='askAfter' hidden>" + e(w["ask_copied"]) + "</div></div>"
        "<div class='ask2' id='edWork' hidden><div class='work2'><i class='spin2' aria-hidden='true'></i><div><b class='h'>" + e(w["ed_h"]) + "</b>"
        "<p>" + e(w["ed_say"]) + "</p><ul class='steps2' id='edSteps'><li id='edWords'><i></i>" + e(w["ed_words"]) + "</li>"
        "<li id='edCut'><i></i>" + e(w["ed_cut"]) + "</li><li id='edPlace'><i></i>" + e(w["ed_place"]) + "</li></ul></div></div></div>"
        "<div class='ask2' id='edDone' hidden><b class='h'>" + e(w["ready2_h"]) + "</b><p id='edDoneSay'></p></div>"
        # her copy lines, kept for nothing else to break; never shown since v37
        "<div hidden><div id='askCut'><span id='cutLine'></span><button id='copyCut' type='button'></button></div>"
        "<div id='askFiner'><span id='finerLine'></span><button id='copyFiner' type='button'></button></div>"
        "<div id='placeAsk'><p id='placeSay'></p><span id='placeLine'></span><button id='copyPlace' type='button'></button></div></div>"
        "</div></section>"
        "<section class='step wait2' id='wait2' hidden><h2><span class='num'>2</span>" + e(w["s2_h2"]) + "</h2>"
        "<div class='wait2box'><b>" + e(w["wait2_h"]) + "</b>" + e(w["wait2_say"]) + "</div></section>")


def _step2(w):
    e = html.escape
    q = lambda s: e(s, quote=True)  # noqa: E731
    guides = (
        "<div class='guides' id='guides' hidden aria-hidden='true'>"
        "<div class='g-top'><b>" + e(w["g_reels"]) + "</b>" + _G_CAMERA + "</div>"
        "<div class='g-side'><span>" + _G_HEART + "<i>" + e(w["g_likes"]) + "</i></span>"
        "<span>" + _G_TALK + "<i>" + e(w["g_comments"]) + "</i></span>"
        "<span>" + _G_SEND + "<i>" + e(w["g_shares"]) + "</i></span>"
        "<span>" + _G_DOTS + "</span><span class='g-sq'></span></div>"
        "<div class='g-bottom'><div class='g-user'><i class='g-av'></i><b>" + e(w["g_user"]) + "</b><em>" + e(w["g_follow"]) + "</em></div>"
        "<div class='g-cap'></div><div class='g-cap s'></div><div class='g-audio'>" + e(w["g_audio"]) + "</div></div>"
        "<div class='g-nav'></div></div>")
    return (
        "<section class='step' id='editStep' hidden><h2><span class='num'>2</span>" + e(w["s2_h2"]) + "</h2>"
        "<p class='say'>" + rich(w["s2_say"]) + "</p>"
        "<div class='legend'><span class='z-punch'>" + e(w["punch"]) + "</span><span class='z-zoom'>" + e(w["slow_zoom"]) + "</span>"
        "<span class='fast'>" + e(w["sped_up"]) + "</span>"
        "<span style='text-decoration:line-through;color:#a7a2a0;text-decoration-color:#d4643f'>" + e(w["cut"]) + "</span>"
        # her v27: a fixed word, and the hint at the legend's right (her margin-left:auto; it wraps under at phone width)
        "<span class='fixed'>" + e(w["legend_fixed"]) + "</span><span class='lfix'>" + e(w["legend_fix_hint"]) + "</span></div>"
        "<div class='edit'><div class='phone'>"
        "<div class='screen' id='screen' title='" + q(w["screen_title"]) + "'>"
        "<video id='vid' playsinline preload='auto'></video>"
        "<div class='phw' id='phFront'><img alt=''><video id='bvid' muted playsinline preload='auto'></video></div>"
        "<i class='knob' id='phKnob' title='" + q(w["knob_photo"]) + "'></i>"
        "<i class='knob' id='meKnob' title='" + q(w["knob_me"]) + "'></i>"
        "<i class='knob' id='capKnob' title='" + q(w["knob_cap"]) + "'></i>"
        "<div class='cap' id='cap'></div>" + guides + "<i class='cline' id='cline' aria-hidden='true'></i></div>"
        # nothing but these two checkboxes ever sits under the preview (her v24, section 3). autocomplete off: a
        # browser must not put back, on a reload, a tick it remembers ("Play the cut version" is remembered nowhere,
        # and the guides only under the key the page itself keeps)
        "<div class='controls'><label title='" + q(w["guides_title"]) + "'><input type='checkbox' id='guidesOn' autocomplete='off'> " + e(w["guides"]) + "</label>"
        "<label><input type='checkbox' id='cutMode' checked autocomplete='off'> " + e(w["cut_mode"]) + "</label></div>"
        "</div><div class='script' id='script'></div></div></section>")


def _step3(w):
    e = html.escape
    return (
        "<section class='step' id='capStep' hidden><h2><span class='num'>3</span>" + e(w["s3_h2"]) + "</h2>"
        "<p class='say'>" + e(w["s3_say"]) + "</p>"
        "<button class='chip on' id='capOn' type='button'>" + e(w["cap_on"]) + "</button> "
        "<button class='chip' id='capOff' type='button'>" + e(w["cap_off"]) + "</button> "
        "<button class='chip' id='capReset' type='button' hidden>" + e(w["cap_reset"]) + "</button></section>")


def _floating(w):
    """The highlight bar, the fix box (her v27), the photo picker, the video picker, the photo menu and the
    toast: all hidden until the page's script opens them."""
    e = html.escape
    q = lambda s: e(s, quote=True)  # noqa: E731
    head = "<div style='display:flex;justify-content:space-between;align-items:center;gap:1rem'>"
    return (
        "<div class='sel' id='selBar'><button id='selPhoto' type='button'>" + e(w["sel_photo"]) + "</button>"
        "<button id='selVideo' type='button'>" + e(w["sel_video"]) + "</button><i></i>"
        "<button id='selCut' type='button'>" + e(w["cut"]) + "</button><button id='selBack' type='button'>" + e(w["sel_back"]) + "</button><i></i>"
        "<button id='selPunch' type='button'>" + e(w["punch"]) + "</button><button id='selZoom' type='button'>" + e(w["slow_zoom"]) + "</button>"
        "<button id='selNoZoom' type='button'>" + e(w["sel_nozoom"]) + "</button><i></i>"
        "<button id='selFix' type='button'>" + e(w["sel_fix"]) + "</button></div>"
        # the fix box (her v27, Nov 17): her markup, built from parts; the × is her &times;
        "<div class='fixbox' id='fixBox' hidden><input id='fixIn' type='text' maxlength='80' aria-label='" + q(w["fix_in_label"]) + "'>"
        "<button id='fixOk' type='button'>" + e(w["fix_ok"]) + "</button>"
        "<button class='fx' id='fixBack' type='button' hidden title='" + q(w["fix_back_title"]) + "'>" + e(w["fix_back"]) + "</button>"
        "<button class='fx' id='fixNo' type='button' aria-label='" + q(w["fix_cancel"]) + "'>×</button></div>"
        "<div class='modal' id='pick'><div class='sheet'>" + head +
        "<b id='pickHead'>" + e(w["pick_head"]) + "</b><button class='btn small' id='pickClose' type='button'>" + e(w["close"]) + "</button></div>"
        "<p class='say' style='margin:.3rem 0 0'>" + e(w["pick_say"]) + "</p><div class='grid' id='pickGrid'></div>"
        "<div class='plib' id='pickLib' hidden><b class='plib-h'>" + e(w["lib_h"]) + "</b><div class='plib-tools'><input type='search' id='pickQ' placeholder='" + q(w["lib_search"]) + "' aria-label='" + q(w["lib_search"]) + "'><select id='pickShoot' aria-label='" + q(w["lib_every"]) + "'></select></div><div class='grid' id='pickLibGrid'></div></div>"   # v37
        # her v27 footer: + Add more photos and its line at the left (her .addph span), then the count and Use
        "<div class='pickfoot'><span class='addph'><button class='btn small' id='addPhotos' type='button' title='" + q(w["add_photos_title"]) + "'>"
        + e(w["add_photos"]) + "</button><span class='hintsm' id='addPhotosSay'></span></span>"
        "<span class='hintsm' id='pickCount'></span>"
        "<button class='btn main' id='pickUse' type='button' disabled>" + e(w["pick_use"]) + "</button></div></div></div>"
        "<div class='modal' id='vpick'><div class='sheet'>" + head +
        "<b id='vpHead'>" + e(w["vp_head"]) + "</b><button class='btn small' id='vpClose' type='button'>" + e(w["close"]) + "</button></div>"
        "<p class='say sm' style='margin-top:.3rem'>" + rich(w["vp_say"]) + "</p><div class='vlist' id='vpList'></div>"
        "<div class='plib' id='vpLib' hidden><b class='plib-h'>" + e(w["lib_vh"]) + "</b><p class='say sm'>" + e(w["lib_vsay"]) + "</p><div class='plib-tools'><input type='search' id='vpQ' placeholder='" + q(w["lib_search"]) + "' aria-label='" + q(w["lib_search"]) + "'></div><div class='vlist' id='vpLibList'></div></div>"   # v37
        "<div class='vplayer' id='vpPlayer' hidden><video id='vpVid' controls playsinline muted></video>"
        "<div class='pickfoot'><span class='hintsm' id='vpAt'></span>"
        "<button class='btn main' id='vpUse' type='button'>" + e(w["vp_use"]) + "</button></div></div>"
        "<div class='s1-row' style='margin-top:.7rem'><button class='btn small' id='vpOpen' type='button'>" + e(w["vp_open"]) + "</button>"
        "<button class='btn small' id='vpRefresh' type='button'>" + e(w["vp_refresh"]) + "</button></div></div></div>"
        "<div class='pmenu' id='pmenu'></div><div class='toast' id='toast' role='status'></div>")


def _dock(w):
    """The timeline, then the make bar, fixed across the bottom. The timeline is hidden until there is a script;
    Make it in CapCut is off until there is something to make, and her Open CapCut (v27) beside it is hidden
    until this reel has been made (talking_js_timeline.py)."""
    e = html.escape
    q = lambda s: e(s, quote=True)  # noqa: E731
    return (
        "<div class='dock' id='dock'><div class='tl' id='tl' hidden><div class='tl-in'><div class='tl-row'>"
        "<button class='tl-play' id='tlPlay' type='button' aria-label='" + q(w["play"]) + "'>&#9654;</button>"
        "<span class='tl-time' id='tlTime'>0:00.0 / 0:00.0</span><span class='tl-sep'></span>"
        "<button class='btn small' id='tlSplit' type='button' title='" + q(w["split_title"]) + "'>" + e(w["split"]) + "</button>"
        "<button class='btn small' id='tlCut' type='button' disabled title='" + q(w["delete_title"]) + "'>" + e(w["delete_clip"]) + "</button>"
        "<span class='tl-sep'></span>"
        # Speed and Zoom: a small menu each, made by talking_js_timeline.py (her words inside; Dustin, Nov 13)
        "<span class='tl-group' id='tlSpeed'></span><span class='tl-group' id='tlZoom'></span>"
        # Undo and Redo wrap as a pair, never one alone on a row (review, Nov 13)
        "<span class='tl-ur'>"
        "<button class='btn small' id='tlUndo' type='button' disabled title='" + q(w["undo_title"]) + "'>" + e(w["undo"]) + "</button>"
        "<button class='btn small' id='tlRedo' type='button' disabled title='" + q(w["redo_title"]) + "'>" + e(w["redo"]) + "</button></span>"
        "<span class='tl-scale'><button id='tlOut' type='button' aria-label='" + q(w["zoom_out"]) + "'>&minus;</button>"
        "<input type='range' id='tlScale' min='0' max='100' value='0' aria-label='" + q(w["zoom_tl"]) + "'>"
        "<button id='tlIn' type='button' aria-label='" + q(w["zoom_in"]) + "'>+</button></span></div>"
        "<div class='tl-track' id='tlTrack'><div class='tl-inner' id='tlInner'><div class='tl-ruler' id='tlRuler'></div>"
        "<div class='tl-photos' id='tlPhotos'></div><div class='tl-clips' id='tlClips'></div>"
        "<div class='tl-words off' id='tlWords'></div><div class='tl-head' id='tlHead'></div></div></div>"
        "<div class='tl-hint' id='tlHint'>" + e(w["tl_hint"]) + "</div><div class='tl-tip' id='tlTip' hidden></div>"
        "<div class='tl-hint more' id='tlMulti' aria-live='polite'>" + e(w["multi_hint"]) + "</div></div></div>"
        "<div class='make'><div class='in'><span class='sum' id='sum'>" + e(w["sum_empty"]) + "</span>"
        "<button class='btn' id='openCC' type='button' hidden>" + e(w["open_capcut"]) + "</button>"
        "<button class='btn main' id='makeBtn' type='button' disabled>" + e(w["make"]) + "</button></div></div></div>")


def page_html(kit_name, idea=None):
    """The talking reel page for one kit. Everything that changes arrives by /talking-state. `idea` (v38 section 5):
    opened from a post on the posting calendar, the idea's banner and its photos to lay over what they say."""
    e = html.escape
    idea_html = idea_css = idea_say = idea_photos = ""
    if idea:
        try:
            import ideas_page
            got = ideas_page.talk_parts(kit_name, idea)
        except (Exception, SystemExit):  # noqa: BLE001  (the page opens as it always did)
            got = None
        if got:
            idea_html, idea_say, idea_photos, idea_css = got
    w = page_words()
    short = look.kit_shown(kit_name)                 # (Nicole, Dec 2) the shoot's name as the Assistant shows it, never the folder's
    kq = quote(kit_name, safe="")
    single = reel_page._standing(kit_name)            # the standing Single posts kit (v35): this talking reel is one single post
    post = reel_page.single_post_name(kit_name, "talk") if single else None
    title = w["title"].replace("{short}", short)
    doc_title = w["doc_title"].replace("{short}", short)
    if single:
        w = dict(w, s1_say=w["s1_say_single"])
        if post:
            title = doc_title = post                    # (v36 fix round) the post's own name, as its reel page has
            short = w["single_short"].replace("{post}", post)
    kdir = arrange.kit_by_name(kit_name)
    points = kdir is not None and TR.pointing(kdir)    # ours (kit points)
    if points:
        w = dict(w, **{k: reel_page.pc_words(v) for k, v in POINTS_WORDS.items()})
    eng = TR._engine()                                 # how much and how fast a zoom moves: the engine's own numbers
    zoom = {"amount": eng.ZOOM_AMOUNT, "amounts": list(eng.ZOOM_AMOUNTS), "amountDefault": eng.AMOUNT_DEFAULT,
            "pace": {k: list(v) for k, v in eng.ZOOM_PACE.items()}, "paceDefault": eng.PACE_DEFAULT, "secs": eng.MOVE_SECS}
    cw, ch = 1080, 1920                                # the reel's frame; the circle sits where capcut.ME_CIRCLE puts it
    circle = {"w": eng.ME_CIRCLE_W, "x": (50 + cw * eng.ME_CIRCLE_W / 2) / cw, "y": (ch - 60 - cw * eng.ME_CIRCLE_W / 2) / ch,
              "none": dict(eng.CIRCLE_NO_FACE)}
    data = {"kit": kit_name, "short": short, "words": w, "lookEvery": LOOK_EVERY_MS, "toastMs": TOAST_MS, "zoom": zoom,
            "undoSteps": UNDO_STEPS, "pc": bool(this_computer.WINDOWS), "footageEvery": FOOTAGE_EVERY_MS,
            "copiesEvery": COPIES_EVERY_MS, "copiesTries": COPIES_TRIES,
            "previewDone": list(reel_page.DONE_STATES), "circle": circle,
            # v41 (Nicole, Dec 13): the corner box framed on them; where it starts for each shape, and its look's limits
            "box": {"aspect": dict(eng.BOX_ASPECT), "def": {k: eng.me_box_default(k) for k in eng.BOX_ASPECT},
                    "look": dict(eng.LOOK_DEFAULT), "zoom": list(eng.LOOK_ZOOM)}}
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>" + e(doc_title) + "</title>"
        "<style>" + look.head_css() + talking_css.css() + idea_css + "</style></head>"
        "<body data-kit='" + e(kit_name, quote=True) + "'" + (" data-single='1'" if single else "") + (" data-points='1'" if points else "") + ">"
        "<div class='wrap'>"
        # her v27 bar: her Back pill kept and hidden (style="display:none", as hers), then the path at the top
        # (look.crumbs: every link a path of this server, the kit by its folder name, never a path on the disk)
        "<div class='bar'><a class='homelink' id='back' style='display:none' href='/content/" + kq + "/Post%20kit.html'><span aria-hidden='true'>&larr;</span> "
        + e(w["back_kit"]) + "</a>"
        + look.crumbs(reel_page.single_trail(kit_name, "talking", what="talk")
                      or look.kit_trail(kit_name) + [(CRUMB_WORDS["reels"], "/reel.html?kit=" + kq), (CRUMB_WORDS["here"], None)])
        + brand.bar() + "</div>" + (kit_points.banner_tag(kdir) if points else "") +      # ours (kit points): the strip
        "<header class='head'><span class='eyebrow'>" + e(w["eyebrow"]) + "</span>"
        "<h1 id='title'>" + e(title) + "<em>.</em></h1>"
        "<p class='lede'>" + e(w["lede"]) + "</p>" + reel_page.reels_bar(w, hide=single) + "</header>"
        + idea_html + _idea_step1(_step1(w, short), idea_say, idea_photos)
        + _step2(w) + _step3(w) +   # v37: the library is in the Add photos and Add video pop-ups (section 19), not under the page
        "<div class='result' id='result'></div></div>"
        + _floating(w) + _dock(w) +
        "<script type='application/json' id='talkData'>" + _json_for_script(data) + "</script>"
        + ("<script src='/box.js'></script>" if single or points else "") +       # + Add more photos opens the one box, for this single post
        "<script>" + reel_page.REELS_JS + "</script>"
        "<script>" + "\n".join(JS_PARTS) + "\n" + START_JS + (POINTS_JS if points else "") + "</script>"
        + _putday() + "</body></html>")       # round 4: "Put it on your calendar?" once it's made


def _idea_step1(step1, say, photos):
    """v38 section 5 (her round 7b): opened from a calendar post, step 1 says what to film (her line and the idea's why)
    under its heading, and the idea's photos to lay over what they say sit between its choices and Edit my video."""
    if say:
        step1 = step1.replace("</h2>", "</h2>" + say, 1)
    if photos and step1.count("<div class='go'>") == 1:
        step1 = step1.replace("<div class='go'>", photos + "<div class='go'>", 1)
    return step1


# ---------- the chat's side ----------

def _library_tray(kit_name):
    """v37: From your library on a talking single post (library_page.single_tray_part, the talking piece)."""
    try:
        import library_page
        return library_page.single_tray_part("talk", "talking", kit_name, "photos")
    except Exception:  # noqa: BLE001  (the page works without it)
        return ""


def page_address(kit):
    base = arrange.server_base()
    return f"{base}/talking.html?kit={quote(kit.name)}" if base else None


def cmd_open(kit):
    """`talking_page.py open "<shoot>"`: the page's address, once the shoot's photos are numbered and their small
    copies made (the reel page's own way)."""
    listed = arrange.kit_by_name(kit.name)
    if listed is None or listed.resolve() != kit.resolve():
        say(f"STOP: \"{kit.name}\" isn't in Your Content, so the page can't show it.")
        return 1
    if not arrange.sheet_rows(kit) and not no_photos_ok(kit):
        if TR.kitmod.sheet(kit) != 0 or not arrange.sheet_rows(kit):
            if reel_page.has_list(kit):             # the vault with no photo yet: its own plain line, not "couldn't number"
                say("STOP: " + not_ready_words(kit))
                return 1
            if TR.kitmod.list_unread(kit):          # (T46: kit.sheet has just said it can't be read, and the way on)
                return 1
            say("STOP: couldn't number this shoot's photos. Are they where the kit says they are?")
            return 1
    got = arrange.make_previews(kit)
    lost = 0 if got.get("cant") else int(got.get("missing") or 0) + int(got.get("failed") or 0)
    if lost:
        say(f"({lost} of {got.get('of')} photos couldn't be read right now.)")
    addr = page_address(kit)
    if not addr:
        say("STOP: couldn't start the page server.")
        return 2
    say(addr)
    return 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("open", help="print the page's address").add_argument("words")
    a = ap.parse_args(argv)
    import fresh
    fresh.announce()
    kit = TR.find(a.words)
    return cmd_open(kit)


if __name__ == "__main__":
    sys.exit(main())
