#!/usr/bin/env python3
"""The talking reel page."""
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
import arrange
import brand
import look
import first_time
import reel_page
import kit_ready
import kit_points
import addons
import this_computer
import talking_rec as TR
import talking_css
import talking_js_core
import talking_js_step1
import talking_js_script
import talking_js_pick
import talking_js_preview
import talking_js_timeline

GET_PATHS = ("/talking.html", "/talking-state", "/talking-video")
POST_PATHS = ("/talking-open", "/talking-start", "/talking-save", "/talking-make", "/talking-version", "/talking-capcut",
              "/talking-choose", "/talking-autoplace", "/talking-drop", "/talking-libadd")
SAVE_CAP = 200000
LOOK_EVERY_MS = 3000
TOAST_MS = 2600
UNDO_STEPS = 60
REV = re.compile(r"[0-9]{1,12}")
MARK = re.compile(r"[0-9a-f]{12}")
JS_PARTS = (talking_js_core.JS, talking_js_step1.JS, talking_js_script.JS, talking_js_pick.JS, talking_js_preview.JS,
            talking_js_timeline.JS)
FOOTAGE_EVERY_MS = 4000
COPIES_EVERY_MS = 4000
COPIES_TRIES = 90
START_JS = "window.Talk.start();"

WORDS = {
    "back_kit": "Back to the post kit",
    "eyebrow": "Talking reel",
    "title": "{short} talking reel",
    "doc_title": "{short} · talking reel",
    "lede": "Talk to the camera, as messy as you like. The Assistant cuts it for you, and can add your photos and videos "
            "with what you say. Then it's made in CapCut.",
    "s1_h2": "Your video",
    "s1_say": "Press {b}Add my video{eb} and this shoot's Talking folder opens.{br}Drag your video in, pick it here, "
              "then press {b}Edit my video{eb}.",
    "add_video": "▶ Add my video",
    "edit_video": "Edit my video",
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
    "lib_h": "Your library", "lib_vh": "From your library", "lib_search": "Search: laughing, beach, the Harper shoot…", "lib_every": "Every shoot",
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
    "s2_h2": "Watch it and make it yours",
    "s2_say": "{b}Highlight any words{eb} to change that part of your video.",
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
    "move": "Zoom",
    "move_none": "None",
    "move_part": "on part of it",
    "sel_photo": "+ Add photos",
    "sel_video": "+ Add video",
    "sel_back": "Bring back",
    "sel_nozoom": "No zoom",
    "zoom_punch_toast": "Punch in on those words",
    "zoom_slow_toast": "Slow zoom across those words",
    "zoom_none_toast": "No zoom on those words",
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
    "add_photos": "+ Add more photos",
    "add_photos_title": "Opens this shoot's Photos folder in Finder",
    "add_photos_opening": "Opening your Photos folder in Finder...",
    "add_photos_open": "The Photos folder is open in Finder. Drag photos in and they show up here.",
    "add_photos_cant": "Could not open the folder. Is the photo drive plugged in?",
    "photos_in": "{k} new photos in, at the end.",
    "photo_in": "1 new photo in, at the end.",
    "vp_head": "Add a video",
    "vp_for": "A video for “{words}”",
    "vp_say": "Move your mouse across a video to flip through it. Click where you want it to start.",
    "sel_clips": "+ Add clips", "tip_clips": "Show a clip you already made while you say these words. You'll hear your voice, not the clip.",
    "cl_head": "Add a clip", "cl_for": "A clip for “{words}”", "cl_say": "The clips you've made from this shoot. Click one to watch it, and press Add to put it in.", "cl_add": "+ Add", "cl_video": "Pick from a video instead",
    "cu_0": "Click where you want it to start.", "cu_1": "Now click where it should end. Or press Play, and press End here when it gets there.", "cu_2": "Drag the sides to change it, or slide it over. Then add it.",
    "cu_c0": "Click to start here", "cu_c1": "Click to end here", "cu_play": "Play", "cu_stop": "Stop", "cu_end": "End here", "cu_over": "Start over", "cu_match": "Match my words", "cu_match_t": "Makes it exactly as long as the words you picked",
    "cu_secs": "{s} seconds", "cu_words": "These words take {s} seconds: “{words}”", "cu_plays": "It plays while you say “{words}”", "cu_more": "That's all the room there is before the next photo or video, so the end won't show.", "cu_added": "✓ Added to your reel. It's in your clips too.", "cu_added1": "✓ Added to your reel.", "cu_k": "In your clips",
    "vp_use": "Add to my reel",
    "vp_at": "Starts at {t}",
    "vp_wait": "{length} · getting it ready",
    "vp_none": "No videos in this shoot's Footage folder yet. Press {b}Open my Footage folder{eb}, drag your videos in, "
               "then press {b}I added videos{eb}.",
    "vp_open": "Open my Footage folder",
    "vp_refresh": "I added videos",
    "footage_open": "Your Footage folder is open in Finder",
    "s3_h2": "Captions",
    "s3_say": "Your words on screen one at a time, as you say them. Drag the word on the preview to put your captions "
              "wherever you like, and drag its round handle to make them bigger or smaller. They come into CapCut as "
              "plain text so you can give them your own style there.",
    "cap_on": "Captions on",
    "cap_off": "No captions",
    "cap_reset": "Put the captions back to how they were",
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
    "tl_hint": "Drag the orange line to move through your video · click a clip to change its speed or zoom · drag a "
               "clip's end to make it longer or shorter · to zoom in on just a few words, highlight them in your script",
    "tl_hint_words": "Drag a clip's end to make it longer or shorter · Split cuts it in two, between words",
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
    "cut_clip": "Cut. Undo brings it back, or open the orange note in your script.",
    "legend_fixed": "Edited text",
    "legend_fix_hint": "Wrong word? Double-click it and type the right one.",
    "sel_fix": "Edit text",
    "sel_g_show": "Show", "sel_g_words": "Words", "sel_g_zoom": "Zoom",
    "tip_none": "Point to a button to see what it does.",
    "tip_photo": "Show photos while you say these words. Your voice keeps playing.",
    "tip_video": "Show a video while you say these words. You'll hear your voice, not the video.",
    "tip_cut": "Take these words out of your video. You can always bring them back.",
    "tip_back": "Put the crossed out words back in your video.",
    "tip_fix": "Fix a caption that's wrong. It changes the words on screen, not what you say.",
    "tip_punch": "Jump in closer to you, all at once. Good for a line you want to stand out.",
    "tip_zoom": "Move in closer to you slowly, while you say these words.",
    "tip_nozoom": "Take the zoom off these words.",
    "go_line": "Go to this line",
    "cut_a_line": "1 line cut", "cut_lines": "{n} lines cut", "cut_word": "1 word cut", "cut_words": "{n} words cut",
    "cut_show": "Click to see what was cut. Highlight any of it to bring it back.", "cut_hide": "Click to tuck this away",
    "legend_head": "What the marks mean:",
    "preview_hint": "Drag a photo, yourself or the captions to move them.",
    "fix_ok": "Save",
    "fix_back": "Undo edit",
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
    "made_say": "Open CapCut, click {b}{project}{eb} at the top of your projects, give your captions your look, and export.",
    "made_project_fallback": "your new project",
    "open_capcut": "Open CapCut",
    "capcut_opening_say": "CapCut is opening. Your newest project is at the top of the list.",
    "capcut_opening_toast": "CapCut is opening. Your newest project is at the top.",
    "capcut_cant": "I couldn't open CapCut.",
    "capcut_missing": "CapCut doesn't seem to be on this Mac. It's free from capcut.com.",
    "made_listed": "Made \"{project}\" in CapCut. Open CapCut and it's at the top of your projects.",
    "made_open": "Made \"{project}\" in CapCut. CapCut is open, so it will show up in your projects in a moment; if it "
                 "isn't there, quit and reopen CapCut.",
}
WORDS.update({"job_" + k: v for k, v in TR.JOB_WORDS.items()})
WORDS.update({"make_" + k: v for k, v in TR.MAKE_WORDS.items()})

REELS_WORDS = dict({k: v for k, v in reel_page.REELS_WORDS.items() if k not in ("reels_reach", "reels_failed")},
                   reels_label="Your talking reels",
                   reels_which="Which talking reel you're working on",
                   reels_new="+ Start a new talking reel",
                   reels_first=TR.TALK_FIRST,
                   reels_still_script=TR.STILL_SCRIPT)

CRUMB_WORDS = {"reels": "Reels", "here": "Talking to camera"}

OUR_WORDS = {
    "vol_mute": ("Mute", ""),
    "vol_on": ("Turn the sound on", ""),
    "vol_label": ("Volume", ""),
    "vol_off": ("Sound is off. Click here to turn it on.", ""),
    "zoom_tip": ("Zoom the timeline in or out", ""),
    "chose_busy": ("A video is still being copied into this post. Give it a moment, then choose again.",
                   ""),
    "reels_taken": (TR.reels.NAME_TAKEN, ""),
    "reels_most": (TR.reels.TOO_MANY, ""),
    "reels_still_making": (TR.STILL_MAKING, ""),
    "coming": ("{name} is still being copied into your Talking folder. It shows up here when it's done.",
               ""),
    "copy_failed": ("Select the words and copy them",
                    ""),
    "cant_open": ("Could not open the folder. Ask the Assistant to open it.",
                  ""),
    "behind": (reel_page.OUR_WORDS["behind"],
               ""),
    "use_cant_link": ("That clip's video couldn't be set as your talking video just now. It has to be on the same drive as your "
                      "vault; otherwise add it to your vault's Talking folder with Add my video.",
                      ""),
    "use_busy": ("Your talking reel is being saved just now. Go back and press Talking to camera again in a moment.",
                 ""),
    "cant_reach": ("I couldn't reach the Assistant just now. Try again in a moment.",
                   ""),
    "not_understood": (arrange.NOT_UNDERSTOOD, ""),
    "newer": (TR.NEWER, ""),
    "busy": (TR.BUSY, ""),
    "trouble": (TR.TROUBLE, ""),
    "vp_cant": ("{length} · I couldn't get this one ready to use here",
                ""),
    "vp_lowspace": ("{length} · your photo drive is almost full, so I couldn't get this one ready",
                    ""),
    "asking_note": (TR.APPLE_NOTE,
                    ""),
    "undo_title_pc": ("Undo (Ctrl+Z)", ""),
    "redo_title_pc": ("Redo (Ctrl+Shift+Z)", ""),
    "multi_hint": ("Hold Command and click to select more than one clip · hold Shift and click to select every clip in between",
                   ""),
    "multi_hint_pc": ("Hold Ctrl and click to select more than one clip · hold Shift and click to select every clip in between",
                      ""),
    "multi_selected": ("{n} clips selected · Speed, Zoom and Delete change all of them · a Slow zoom on clips side by side is one "
                       "long zoom · press Escape to let go",
                       ""),
    "delete_clips": ("🗑 Delete {n} clips", ""),
    "delete_title_many": ("Delete the clips you picked (or press Delete)", ""),
    "cut_clips": ("Cut {n} clips. Undo brings them back, or open the orange note in your script.", ""),
    "zoom_joined": ("One slow zoom across {n} clips", ""),
    "zoom_some_joined": ("Slow zoom added. Clips side by side share one long zoom; the others each have their own.",
                         ""),
    "zoom_all_joined": ("Slow zoom added. Clips side by side share one long zoom.",
                        ""),
    "menu_label": ("{name}:", ""),
    "mixed": ("Mixed", ""),
    "how_much": ("How much", ""),
    "amt_subtle": ("Subtle", ""),
    "amt_medium": ("Medium", ""),
    "amt_strong": ("Strong", ""),
    "how_fast": ("How fast", ""),
    "pace_quick": ("Quick", ""),
    "pace_whole": ("Whole clip", ""),
    "pace_instant": ("Instant", ""),
    "pace_push": ("Quick push", ""),
}
OUR_WORDS["first_cut_say"] = (
    "The Assistant has already cut your script: the warm-up, filler, words said twice and restarts. What it cut is "
    "tucked into the orange notes in your script below. Click one to see it, then highlight any words and press Bring back.",
    "")
OUR_WORDS["on_cut"] = (
    "Those words are cut, so nothing would show there. Press Bring back first.",
    "")
OUR_WORDS["finer_cut_say"] = (
    "Want a closer cut? Copy this into the chat and the Assistant goes through it like an editor:",
    "")
OUR_WORDS["spot_circle"] = ("Full screen, you in a circle",
                            "")
OUR_WORDS["spot_short_circle"] = ("You in circle", "")
OUR_WORDS["box_head"] = ("Your corner box", "")
OUR_WORDS["box_sq"] = ("Square", "")
OUR_WORDS["box_tall"] = ("Rectangle", "")
OUR_WORDS["box_circ"] = ("Circle", "")
OUR_WORDS["box_zoom"] = ("You in the box", "")
OUR_WORDS["box_pan"] = ("Move yourself inside the box", "")
OUR_WORDS["box_tip"] = ("Drag the box on the phone to move it. Drag its dot to make it bigger or smaller. "
                        "It's the same box on every corner photo, in all your talking reels.", "")
OUR_WORDS["box_reset"] = ("Put it back", "")
OUR_WORDS["made_circle_square"] = (
    "One thing: your circle came into CapCut as a small square of you, not a circle. In CapCut, click that small clip of "
    "you, then Mask, then Circle.",
    "")
OUR_WORDS["made_only"] = (
    "Made \"{project}\" in CapCut.",
    "")
OUR_WORDS["made_only_note"] = (
    "Made \"{project}\" in CapCut. {note}",
    "")
OUR_WORDS["things_both"] = ("photos and videos", "")
OUR_WORDS["add_photos_title_single"] = ("Opens a box where you choose more photos for this post",
                                        "")
OUR_WORDS["things_videos"] = ("videos", "")
OUR_WORDS["one_both"] = ("A photo or a video", "")
OUR_WORDS["one_videos"] = ("A video", "")
OUR_WORDS["who_asst_say_v"] = ("{one} with each part. Swap any you like.", "")
OUR_WORDS["place_say_v"] = ("Copy this into the chat, and the Assistant puts your {things} with what you say:",
                            "")
OUR_WORDS["place_say_wait_v"] = (
    "Once your script is ready, copy this into the chat and the Assistant puts your {things} with what you say:",
    "")
OUR_WORDS["place_line_v"] = ("Place the {things} in my talking reel for {short}",
                             "")
OUR_WORDS["cut_place_line_v"] = ("Cut my talking reel and place the {things} for {short}", "")
OUR_WORDS["single_short"] = ("Single posts, {post}", "")
OUR_WORDS["s1_say_single"] = (
    "Press {b}Add my video{eb} and the Talking folder opens.{br}Drag your video in, pick it here, then press {b}Edit my video{eb}.",
    "")
OUR_WORDS.update({"job_" + k: v for k, v in TR.OUR_JOB_WORDS.items()})
POINTS_WORDS = {
    "s1_say": "Press {b}Choose video{eb} and pick the one where you're talking to the camera, then press {b}Edit my video{eb}.",
    "vc_say": "{dur}Used where it is. Nothing is copied.",
    "vc_none_say": "The one where you're talking to the camera. It's used where it is, nothing is copied.",
    "no_videos": "No talking video yet. Press Choose video.",
    "add_photos_title": "Opens a box where you choose more photos for this shoot",
    "vp_say": "Move your mouse across a video to flip through it. Click where you want it to start.",
    "vp_none": "No videos in this post kit yet. Press {b}Add videos{eb} and choose them. They're used where they are, nothing is copied.",
    "vp_open": "Add videos",
    "vp_refresh": "Look again",
}
POINTS_CHOSE_INSIDE = ("That one is inside the Assistant's own folder, so it can't be used from there. Choose the one on your "
                       "computer or your drive.")
POINTS_NO_FOLDER = "This post kit uses your videos where they are, so there's no folder to open. Press Choose video."
OUR_WORDS.update({"make_" + k: v for k, v in TR.OUR_MAKE_WORDS.items()})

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
    try:
        import ideas_page
        return ideas_page.putday_tag()
    except (Exception, SystemExit):
        return ""

def not_ready_words(kit):
    return reel_page.VAULT_OUR_WORDS["talk_no_photos"] if reel_page.has_list(kit) else kit_ready.words(kit)


def no_photos_ok(kit):
    return reel_page.is_single_kit(kit)


def say(msg):
    TR.say(msg)


def page_words():
    w = {k: reel_page.pc_words(v) for k, v in WORDS.items()}
    for k, line in REELS_WORDS.items():
        w.setdefault(k, reel_page.pc_words(line))
    for k, (line, _why) in OUR_WORDS.items():
        w.setdefault(k, line)
    w["reels_reach"], w["reels_failed"] = w["cant_reach"], w["didnt_work"]
    if this_computer.WINDOWS:
        w["undo_title"], w["redo_title"] = w["undo_title_pc"], w["redo_title_pc"]
        w["multi_hint"] = w["multi_hint_pc"]
        w["made_open"] = w["made_open"].replace("quit and reopen", "close and reopen")
    return w


def _bad(words=NOT_UNDERSTOOD, code=400, **more):
    d = {"ok": False, "words": words}
    d.update(more)
    return code, d


def _kit_only(body, keys=("kit",)):
    if set(body) - set(keys):
        return None, _bad()
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return None, _bad(CANT_FIND, 404)
    return kit, None


def open_talking(body):
    kit, bad = _kit_only(body)
    if bad:
        return bad
    w = page_words()
    if TR.pointing(kit):
        return 200, {"ok": False, "words": POINTS_NO_FOLDER}
    if not TR.talking_ok(kit):
        arrange.log("talking page: the shoot's Talking folder is a link or not a folder, so it isn't opened")
        return 200, {"ok": False, "words": w["cant_open"]}
    d = TR.talking_dir(kit)
    try:
        d.mkdir(exist_ok=True)
    except OSError:
        return 200, {"ok": False, "words": w["cant_open"]}
    ok, note = reel_page._open_folder(d)
    if not ok:
        arrange.log(f"talking page: the Talking folder couldn't be opened: {str(note)[:200]}")
        return 200, {"ok": False, "words": w["cant_open"]}
    return 200, {"ok": True, "words": w["talking_open"] + (w["behind"] if note == "behind" else "")}


def start_from_page(body):
    code, ans = _start_from_page(body)
    if code == 200 and isinstance(ans, dict) and ans.get("ok"):
        try:
            TR.set_full_edit(arrange.kit_by_name(body.get("kit")), "asked")
        except Exception as e:
            TR.log(f"Edit my video: the full edit could not be marked as asked for ({e.__class__.__name__}: {e})")
    return code, ans


def _start_from_page(body):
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
            return TR.start(kit, key)
        if talk is None:
            return 404, {"ok": False, "why": "gone", "words": TR.JOB_WORDS["not_in_folder"]}
        if TR.job_running(kit) or TR._starting(TR.read_job(kit)):
            return 409, {"ok": False, "why": "working", "words": TR.JOB_WORDS["still_working"]}
        rec = TR.load(kit)
        on_it = rec.get("video") == talk["name"]
        if on_it and rec.get("words") and rec.get("status") == "ready" and TR.video_state(kit, rec, talks) in ("here", "away"):
            return 200, {"ok": True, "already": True}
        if not on_it:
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
        return _point_at(kit, src, w)
    d = TR.talking_dir(kit)
    try:
        d.mkdir(exist_ok=True)
        same = _same_file_in(d, src)
        if same is not None:
            return 200, {"ok": True, "name": same}
        name, k = src.name, 1
        while (d / name).exists():
            k += 1
            name = f"{src.stem} ({k}){src.suffix}"
        dest = d / name
        reel_page._link_or_copy(src, dest, kit)
    except reel_page.BringingNow:
        return 200, {"ok": False, "words": w["chose_busy"]}
    except OSError as e:
        arrange.log(f"talking page: a chosen video couldn't come in: {e.__class__.__name__}")
        return 200, {"ok": False, "words": w["chose_cant"]}
    return 200, {"ok": True, "name": name}


def _point_at(kit, src, w):
    try:
        res = kit_points.point(kit, [src], role="talking")
    except kit_points.Trouble as e:
        return 200, {"ok": False, "words": str(e)}
    except OSError as e:
        arrange.log(f"talking page: a chosen video couldn't be pointed at: {e.__class__.__name__}")
        return 200, {"ok": False, "words": w["chose_cant"]}
    if not res["ids"]:
        return 200, {"ok": False, "words": POINTS_CHOSE_INSIDE if res["left"] and not res["unread"] and not src.is_symlink() else w["chose_cant"]}
    pid = res["ids"][0]
    try:
        kit_points.warm(kit, ids=[pid])
    except (Exception, SystemExit) as e:
        arrange.log(f"talking page: a chosen video couldn't be read yet: {e.__class__.__name__}")
    name = next((v["name"] for v in kit_points.videos(kit, "talking") if v["kp"] == pid), src.name)
    return 200, {"ok": True, "name": name}


def autoplace_from_page(body):
    kit, bad = _kit_only(body)
    if bad:
        return bad
    try:
        n = TR.auto_place(kit)
    except TR.Stop as e:
        return 200, {"ok": False, "words": str(e)}
    out = {"ok": True, "placed": n}
    try:
        st = TR.state_for_page(kit)
        if st.get("ok"):
            out["state"] = _with_make(kit, st)
    except (OSError, ValueError, TR.Unreadable, TR.Busy):
        pass
    return 200, out


def save_from_page(body):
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
    kit, bad = _kit_only(body, ("kit", "dry"))
    if bad:
        return bad
    dry = body.get("dry", False)
    if not isinstance(dry, bool):
        return _bad()
    return TR.start_make(kit, dry=dry)


def _with_make(kit, st):
    try:
        st["make"] = TR.make_for_page(kit)
    except (OSError, ValueError):
        st["make"] = None
    if TR.pointing(kit):
        try:
            st["pts"] = kit_points.status(kit)
        except (Exception, SystemExit):
            pass
    if isinstance(st.get("rec"), dict):
        _to_draw(kit, st)
    return st


def _to_draw(kit, st):
    photos, stills = [], {}
    try:
        got, _made = arrange.page_photos(kit, TR.kitmod.load_rec(kit), arrange.sheet_rows(kit))
        photos = [{"n": p["n"], "w": p["w"], "h": p["h"], "v": p["v"], "have": bool(p["have"]), "missing": bool(p["missing"])} for p in got]
    except (Exception, SystemExit) as e:
        arrange.log(f"talking page: the photos couldn't be listed ({e.__class__.__name__})")
    for x in st.get("shots") or []:
        v = x.get("v") if isinstance(x, dict) else None
        if not isinstance(v, dict) or v.get("gone") or not isinstance(v.get("key"), str) or v["key"] in stills:
            continue
        try:
            strip = reel_page.strip_for_page(kit, v["key"])
        except (Exception, SystemExit):
            strip = []
        if strip:
            stills[v["key"]] = strip[0]["n"]
    try:
        import single_posts
        own = single_posts.scope(kit, "talk", TR.reel_info(kit)["current"])
    except (Exception, SystemExit):
        own = None
    if own is not None:
        photos = [p for p in photos if p["n"] in own["photos"]]
        if isinstance(st.get("videos"), list):
            st["videos"] = [v for v in st["videos"] if isinstance(v, dict) and v.get("name") in own["videos"]]
    st["photos"], st["stills"] = photos, stills
    st["footage"] = footage_count(kit)
    if own is not None:
        try:
            st["footage"] = len([v for v in TR.footage_list(kit) if v["name"] in own["videos"] and not v["refused"]])
        except Exception:
            st["footage"] = 0


def footage_count(kit):
    if TR.pointing(kit):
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
    return _with_make(kit, TR.state_for_page(kit, rev, mark, photos=photos))


def make_only(kit):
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
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
    rows = arrange.sheet_rows(kit)
    if not rows:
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
            TR.open_brought(kit)
        except (Exception, SystemExit) as e:
            arrange.log(f"talking page: the brought talking reel couldn't be opened ({e.__class__.__name__})")
    try:
        photos, _made = arrange.page_photos(kit, TR.kitmod.load_rec(kit), rows)
        if any(not x["have"] and not x["missing"] for x in photos) and not arrange.cant_make(kit, rows):
            arrange.start_previews(kit)
    except (Exception, SystemExit) as e:
        arrange.log(f"talking page: the small copies couldn't be started ({e.__class__.__name__})")
    try:
        reel_page.share_once(kit)
    except (Exception, SystemExit) as e:
        arrange.log(f"talking page: the shoot's clips couldn't be put in one list ({e.__class__.__name__})")
    if _one(q, "new") == "1" and not reel_page.is_vault_kit(kit) and not reel_page._standing(kit.name) and reel_page._may_write(handler):
        try:
            if TR.load(kit).get("video"):
                TR.version_op(kit, {"op": "new"})
        except (Exception, SystemExit) as e:
            arrange.log(f"talking page: a new talking reel couldn't be started ({e.__class__.__name__})")
        handler.send_response(303)
        handler.send_header("Location", "/talking.html?kit=" + quote(kit.name))
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return
    use = _one(q, "use")
    if use and reel_page.is_vault_kit(kit) and not reel_page._may_write(handler):
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
    if use and reel_page.is_vault_kit(kit):
        ok, words = use_vault_clip(kit, use)
        if not ok:
            return arrange._send_page(handler, arrange_page.plain_page(words))
        handler.send_response(303)
        handler.send_header("Location", "/talking.html?kit=" + quote(kit.name))
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return
    arrange._send_page(handler, page_html(kit.name, idea=_one(q, "idea") or None))


_USE_LOCK = threading.Lock()


def use_vault_clip(kit, use):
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
        except (Exception, SystemExit) as e:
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
                    name = _same_file_in(talking, src)
                    if name is None:
                        return False, OUR_WORDS["use_cant_link"][0]
        except OSError:
            return False, OUR_WORDS["use_cant_link"][0]
        try:
            if rec.get("video") == name:
                return True, ""
            if rec.get("video"):
                code, out = TR.version_op(kit, {"op": "new"})
                if code != 200:
                    return False, str((out or {}).get("words") or OUR_WORDS["use_cant_link"][0])
            TR.use_video(kit, name)
        except TR.Unreadable:
            return False, TR.TROUBLE
        except TR.Busy:
            return False, OUR_WORDS["use_busy"][0]
        except (Exception, SystemExit) as e:
            arrange.log(f"talking page: the vault clip's video couldn't be used ({e.__class__.__name__}: {str(e)[:120]})")
            return False, TR.TROUBLE
    return True, ""


def _same_file_in(folder, src):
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
        if only != "make":
            return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 400)
        return arrange._send_json(handler, make_only(kit))
    rev, mark = _one(q, "rev"), _one(q, "mark")
    photos = _one(q, "photos") == "1"
    held = REV.fullmatch(rev) and MARK.fullmatch(mark)
    arrange._send_json(handler, state(kit, int(rev), mark, photos) if held else state(kit, photos=photos))


def _get_video(handler, q):
    if _cross_site(handler) or set(q) - {"kit", "v"}:
        return handler.send_error(404)
    kit = arrange.kit_by_name(_one(q, "kit"))
    copy = TR.preview_for(kit) if kit is not None else None
    if copy is None:
        return handler.send_error(404)
    return reel_page.send_range(handler, copy, "video/mp4")


def handle_get(handler, path, query):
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
    except (Exception, SystemExit) as e:
        arrange.log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            if path == "/talking-video":
                handler.send_error(404)
            elif path.endswith(".html"):
                import arrange_page
                arrange._send_page(handler, arrange_page.plain_page(arrange.trouble_words(e, CANT_FIND)))
            else:
                arrange._send_json(handler, {"ok": False, "words": arrange.trouble_words(e, OUR_WORDS["cant_reach"][0])}, 500)
        except (Exception, SystemExit):
            pass


def version_from_page(body):
    if not isinstance(body, dict) or set(body) - {"kit", "op", "id", "name"}:
        return _bad()
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if reel_page._standing(kit.name):
        import single_posts
        return _bad(single_posts.OUR_WORDS["one_piece"], 409)
    return TR.version_op(kit, {k: v for k, v in body.items() if k != "kit"})


def open_capcut_for_page(body):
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
    if this_computer.MAC and said.startswith(CAPCUT_NOT_INSTALLED):
        return 200, {"ok": False, "words": WORDS["capcut_missing"]}
    return 200, {"ok": False, "words": said or WORDS["capcut_cant"]}


CAPCUT_NOT_INSTALLED = "CapCut doesn't seem to be installed"

ROUTES = {"/talking-open": open_talking, "/talking-start": start_from_page, "/talking-save": save_from_page,
          "/talking-make": make_from_page, "/talking-version": version_from_page, "/talking-capcut": open_capcut_for_page,
          "/talking-choose": choose_video, "/talking-autoplace": autoplace_from_page, "/talking-drop": drop_from_library, "/talking-libadd": libadd_from_page}


def handle_post(handler, path, query):
    try:
        route = ROUTES.get(path)
        body = reel_page._json_body(handler, path, SAVE_CAP if path == "/talking-save" else reel_page.POST_CAP)
        if body is None:
            return
        if path == "/talking-version" and _cross_site(handler):
            return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
        if route is None:
            return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 404)
        code, out = route(body)
        return arrange._send_json(handler, out, code)
    except (Exception, SystemExit) as e:
        arrange.log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            arrange._send_json(handler, {"ok": False, "words": OUR_WORDS["cant_reach"][0]}, 500)
        except (Exception, SystemExit):
            pass


def _json_for_script(obj):
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def rich(line, **blanks):
    s = html.escape(line, quote=False)
    for k, v in blanks.items():
        s = s.replace("{" + k + "}", html.escape(str(v), quote=False))
    return s.replace("{b}", "<b>").replace("{eb}", "</b>").replace("{br}", "<br>")


_SVG = "<svg viewBox='0 0 24 24' fill='none' stroke='#fff' stroke-width='2' stroke-linejoin='round'>%s</svg>"
_G_CAMERA = _SVG % "<rect x='3' y='7' width='18' height='13' rx='3'/><circle cx='12' cy='13.5' r='3.5'/><path d='M8.5 7l1.5-2.5h4L15.5 7'/>"
_G_HEART = _SVG % "<path d='M12 20s-7-4.4-9-8.6A4.8 4.8 0 0 1 12 6.6a4.8 4.8 0 0 1 9 4.8C19 15.6 12 20 12 20z'/>"
_G_TALK = _SVG % "<path d='M4 12a8 8 0 1 1 3.6 6.7L3.5 20l1.3-4A8 8 0 0 1 4 12z'/>"
_G_SEND = _SVG % "<path d='M21 3 3 10.5l7 2.5 2.5 7z M10 13l11-10'/>"
_G_DOTS = "<svg viewBox='0 0 24 24' fill='#fff'><circle cx='5' cy='12' r='1.8'/><circle cx='12' cy='12' r='1.8'/><circle cx='19' cy='12' r='1.8'/></svg>"


def _step1(w, short):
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
        "<div class='ask2' id='ask2' hidden><b class='h'>" + e(w["ask_h"]) + "</b><p id='askSay'></p>"
        "<div class='line2'><span id='editLine'></span><button type='button' id='copyEdit'>" + e(w["copy"]) + "</button></div>"
        "<div class='after2' id='askAfter' hidden>" + e(w["ask_copied"]) + "</div></div>"
        "<div class='ask2' id='edWork' hidden><div class='work2'><i class='spin2' aria-hidden='true'></i><div><b class='h'>" + e(w["ed_h"]) + "</b>"
        "<p>" + e(w["ed_say"]) + "</p><ul class='steps2' id='edSteps'><li id='edWords'><i></i>" + e(w["ed_words"]) + "</li>"
        "<li id='edCut'><i></i>" + e(w["ed_cut"]) + "</li><li id='edPlace'><i></i>" + e(w["ed_place"]) + "</li></ul></div></div></div>"
        "<div class='ask2' id='edDone' hidden><b class='h'>" + e(w["ready2_h"]) + "</b><p id='edDoneSay'></p></div>"
        "<div hidden><div id='askCut'><span id='cutLine'></span><button id='copyCut' type='button'></button></div>"
        "<div id='askFiner'><span id='finerLine'></span><button id='copyFiner' type='button'></button></div>"
        "<div id='placeAsk'><p id='placeSay'></p><span id='placeLine'></span><button id='copyPlace' type='button'></button></div></div>"
        "</div></section>"
        "<section class='step wait2' id='wait2' hidden><h2><span class='num'>2</span>" + e(w["s2_h2"]) + "</h2>"
        "<div class='wait2box'><b>" + e(w["wait2_h"]) + "</b>" + e(w["wait2_say"]) + "</div></section>")


_SPEAKER = ("<svg viewBox='0 0 24 24' width='17' height='17' aria-hidden='true' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
            "<path d='M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z' fill='currentColor'/>"
            "<path class='v-on' d='M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11'/><path class='v-off' d='M16 9.5l5 5M21 9.5l-5 5'/></svg>")
_GLASS = ("<svg class='tl-glass' viewBox='0 0 24 24' width='16' height='16' aria-hidden='true' fill='none' stroke='currentColor' stroke-width='2.2' stroke-linecap='round'>"
          "<circle cx='10.5' cy='10.5' r='6.5'/><path d='M15.5 15.5L21 21'/></svg>")


def _step2(w):
    e = html.escape
    q = lambda s: e(s, quote=True)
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
        + first_time.block("This is where you watch your video and change anything you want.", [
            ["Watch it.", "Press play, or click any word to go to that spot."],
            ["Highlight the words you want to change.", "A menu pops up. You can add photos or a video there, cut the words, fix a caption or zoom in. To see what was cut, click an orange note."],
            ["Click a photo to change it.", "Swap it, take it off, or pick where it goes on the screen. Drag its ends to keep it up longer or shorter."],
            ["Make it in CapCut.", "When you like it, press the button at the bottom. It opens as a CapCut project you can keep editing."]],
            "", ident="ftTalk", page="talking") +
        "<div class='legend'><span class='lhead'>" + e(w["legend_head"]) + "</span><span class='z-punch'>" + e(w["punch"]) + "</span><span class='z-zoom'>" + e(w["slow_zoom"]) + "</span>"
        "<span class='fast'>" + e(w["sped_up"]) + "</span>"
        "<span class='fixed'>" + e(w["legend_fixed"]) + "</span></div>"
        "<div class='edit'><div class='phone'>"
        "<div class='screen' id='screen' title='" + q(w["screen_title"]) + "'>"
        "<video id='vid' playsinline preload='auto'></video>"
        "<div class='phw' id='phFront'><img alt=''><video id='bvid' muted playsinline preload='auto'></video></div>"
        "<i class='knob' id='phKnob' title='" + q(w["knob_photo"]) + "'></i>"
        "<i class='knob' id='meKnob' title='" + q(w["knob_me"]) + "'></i>"
        "<i class='knob' id='capKnob' title='" + q(w["knob_cap"]) + "'></i>"
        "<div class='cap' id='cap'></div>" + guides + "<i class='cline' id='cline' aria-hidden='true'></i>"
        "<div class='vol' id='vol'><button class='volsay' id='volSay' type='button' hidden>" + e(w["vol_off"]) + "</button>"
        "<div class='volbar'><button id='volBtn' type='button'>" + _SPEAKER + "</button>"
        "<input type='range' id='volRange' min='0' max='100' step='5' value='100' autocomplete='off' title='" + q(w["vol_label"]) + "' aria-label='" + q(w["vol_label"]) + "'></div></div></div>"
        "<div class='controls'><label title='" + q(w["guides_title"]) + "'><input type='checkbox' id='guidesOn' autocomplete='off'> " + e(w["guides"]) + "</label>"
        "<label><input type='checkbox' id='cutMode' checked autocomplete='off'> " + e(w["cut_mode"]) + "</label></div><p class='phint'>" + e(w["preview_hint"]) + "</p>"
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
    e = html.escape
    q = lambda s: e(s, quote=True)
    head = "<div style='display:flex;justify-content:space-between;align-items:center;gap:1rem'>"
    return (
        "<div class='sel' id='selBar'><div class='sgs'>" + "<div class='sg'><small>" + e(w["sel_g_show"]) + "</small><div>" + "<button id='selPhoto' type='button' data-tip='" + q(w["tip_photo"]) + "'>" + e(w["sel_photo"]) + "</button>" + "<button id='selVideo' type='button' data-tip='" + q(w["tip_video"]) + "'>" + e(w["sel_video"]) + "</button>" + "<button id='selClips' type='button' hidden data-tip='" + q(w["tip_clips"]) + "'>" + e(w["sel_clips"]) + "</button>" + "</div></div>" + "<div class='sg'><small>" + e(w["sel_g_words"]) + "</small><div>" + "<button id='selCut' type='button' data-tip='" + q(w["tip_cut"]) + "'>" + e(w["cut"]) + "</button>" + "<button id='selBack' type='button' data-tip='" + q(w["tip_back"]) + "'>" + e(w["sel_back"]) + "</button>" + "<button id='selFix' type='button' data-tip='" + q(w["tip_fix"]) + "'>" + e(w["sel_fix"]) + "</button>" + "</div></div>" + "<div class='sg'><small>" + e(w["sel_g_zoom"]) + "</small><div>" + "<button id='selPunch' type='button' data-tip='" + q(w["tip_punch"]) + "'>" + e(w["punch"]) + "</button>" + "<button id='selZoom' type='button' data-tip='" + q(w["tip_zoom"]) + "'>" + e(w["slow_zoom"]) + "</button>" + "<button id='selNoZoom' type='button' data-tip='" + q(w["tip_nozoom"]) + "'>" + e(w["sel_nozoom"]) + "</button>" + "</div></div>" + "</div><p id='selTip'>" + e(w["tip_none"]) + "</p></div>"
        "<div class='fixbox' id='fixBox' hidden><input id='fixIn' type='text' maxlength='80' aria-label='" + q(w["fix_in_label"]) + "'>"
        "<button id='fixOk' type='button'>" + e(w["fix_ok"]) + "</button>"
        "<button class='fx' id='fixBack' type='button' hidden title='" + q(w["fix_back_title"]) + "'>" + e(w["fix_back"]) + "</button>"
        "<button class='fx' id='fixNo' type='button' aria-label='" + q(w["fix_cancel"]) + "'>×</button></div>"
        "<div class='modal' id='pick'><div class='sheet'>" + head +
        "<b id='pickHead'>" + e(w["pick_head"]) + "</b><button class='btn small' id='pickClose' type='button'>" + e(w["close"]) + "</button></div>"
        "<p class='say' style='margin:.3rem 0 0'>" + e(w["pick_say"]) + "</p><div class='grid' id='pickGrid'></div>"
        "<div class='plib' id='pickLib' hidden><b class='plib-h'>" + e(w["lib_h"]) + "</b><div class='plib-tools'><input type='search' id='pickQ' placeholder='" + q(w["lib_search"]) + "' aria-label='" + q(w["lib_search"]) + "'><select id='pickShoot' aria-label='" + q(w["lib_every"]) + "'></select></div><div class='grid' id='pickLibGrid'></div></div>"
        "<div class='pickfoot'><span class='addph'><button class='btn small' id='addPhotos' type='button' title='" + q(w["add_photos_title"]) + "'>"
        + e(w["add_photos"]) + "</button><span class='hintsm' id='addPhotosSay'></span></span>"
        "<span class='hintsm' id='pickCount'></span>"
        "<button class='btn main' id='pickUse' type='button' disabled>" + e(w["pick_use"]) + "</button></div></div></div>"
        "<div class='modal' id='vpick'><div class='sheet'>" + head +
        "<b id='vpHead'>" + e(w["vp_head"]) + "</b><button class='btn small' id='vpClose' type='button'>" + e(w["close"]) + "</button></div>"
        "<p class='say sm' style='margin-top:.3rem' id='vpSay'>" + rich(w["vp_say"]) + "</p><div class='cutter' id='vpCut' hidden></div><div class='vlist' id='vpList'></div>"
        "<div class='plib' id='vpLib' hidden><b class='plib-h'>" + e(w["lib_vh"]) + "</b><p class='say sm'>" + e(w["lib_vsay"]) + "</p><div class='plib-tools'><input type='search' id='vpQ' placeholder='" + q(w["lib_search"]) + "' aria-label='" + q(w["lib_search"]) + "'></div><div class='vlist' id='vpLibList'></div></div>"
        "<div class='s1-row' style='margin-top:.7rem'><button class='btn small' id='vpOpen' type='button'>" + e(w["vp_open"]) + "</button>"
        "<button class='btn small' id='vpRefresh' type='button'>" + e(w["vp_refresh"]) + "</button></div></div></div>"
        "<div class='pmenu' id='pmenu'></div><div class='toast' id='toast' role='status'></div>")


def _dock(w):
    e = html.escape
    q = lambda s: e(s, quote=True)
    return (
        "<div class='dock' id='dock'><div class='tl' id='tl' hidden><div class='tl-in'><div class='tl-row'>"
        "<button class='tl-play' id='tlPlay' type='button' aria-label='" + q(w["play"]) + "'>&#9654;</button>"
        "<span class='tl-time' id='tlTime'>0:00.0 / 0:00.0</span><span class='tl-sep'></span>"
        "<button class='btn small' id='tlSplit' type='button' title='" + q(w["split_title"]) + "'>" + e(w["split"]) + "</button>"
        "<button class='btn small' id='tlCut' type='button' disabled title='" + q(w["delete_title"]) + "'>" + e(w["delete_clip"]) + "</button>"
        "<span class='tl-sep'></span>"
        "<span class='tl-group' id='tlSpeed'></span><span class='tl-group' id='tlZoom'></span>"
        "<span class='tl-ur'>"
        "<button class='btn small' id='tlUndo' type='button' disabled title='" + q(w["undo_title"]) + "'>" + e(w["undo"]) + "</button>"
        "<button class='btn small' id='tlRedo' type='button' disabled title='" + q(w["redo_title"]) + "'>" + e(w["redo"]) + "</button></span>"
        "<span class='tl-scale' title='" + q(w["zoom_tip"]) + "'>" + _GLASS + "<button id='tlOut' type='button' aria-label='" + q(w["zoom_out"]) + "'>&minus;</button>"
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
    e = html.escape
    idea_html = idea_css = idea_say = idea_photos = ""
    if idea:
        try:
            import ideas_page
            got = ideas_page.talk_parts(kit_name, idea)
        except (Exception, SystemExit):
            got = None
        if got:
            idea_html, idea_say, idea_photos, idea_css = got
    w = page_words()
    short = look.kit_shown(kit_name)
    kq = quote(kit_name, safe="")
    single = reel_page._standing(kit_name)
    post = reel_page.single_post_name(kit_name, "talk") if single else None
    title = w["title"].replace("{short}", short)
    doc_title = w["doc_title"].replace("{short}", short)
    if single:
        w = dict(w, s1_say=w["s1_say_single"])
        if post:
            title = doc_title = post
            short = w["single_short"].replace("{post}", post)
    kdir = arrange.kit_by_name(kit_name)
    points = kdir is not None and TR.pointing(kdir)
    if points:
        w = dict(w, **{k: reel_page.pc_words(v) for k, v in POINTS_WORDS.items()})
    eng = TR._engine()
    zoom = {"amount": eng.ZOOM_AMOUNT, "amounts": list(eng.ZOOM_AMOUNTS), "amountDefault": eng.AMOUNT_DEFAULT,
            "pace": {k: list(v) for k, v in eng.ZOOM_PACE.items()}, "paceDefault": eng.PACE_DEFAULT, "secs": eng.MOVE_SECS}
    cw, ch = 1080, 1920
    circle = {"w": eng.ME_CIRCLE_W, "x": (50 + cw * eng.ME_CIRCLE_W / 2) / cw, "y": (ch - 60 - cw * eng.ME_CIRCLE_W / 2) / ch,
              "none": dict(eng.CIRCLE_NO_FACE)}
    data = {"kit": kit_name, "short": short, "words": w, "lookEvery": LOOK_EVERY_MS, "toastMs": TOAST_MS, "zoom": zoom,
            "undoSteps": UNDO_STEPS, "pc": bool(this_computer.WINDOWS), "footageEvery": FOOTAGE_EVERY_MS,
            "copiesEvery": COPIES_EVERY_MS, "copiesTries": COPIES_TRIES,
            "previewDone": list(reel_page.DONE_STATES), "circle": circle,
            "box": {"aspect": dict(eng.BOX_ASPECT), "def": {k: eng.me_box_default(k) for k in eng.BOX_ASPECT},
                    "look": dict(eng.LOOK_DEFAULT), "zoom": list(eng.LOOK_ZOOM)}}
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>" + e(doc_title) + "</title>"
        "<style>" + look.head_css() + first_time.CSS + talking_css.css() + idea_css + "</style></head>"
        "<body data-kit='" + e(kit_name, quote=True) + "'" + (" data-single='1'" if single else "") + (" data-points='1'" if points else "") + ">"
        "<div class='wrap'>"
        "<div class='bar'><a class='homelink' id='back' style='display:none' href='/content/" + kq + "/Post%20kit.html'><span aria-hidden='true'>&larr;</span> "
        + e(w["back_kit"]) + "</a>"
        + look.crumbs(reel_page.single_trail(kit_name, "talking", what="talk")
                      or look.kit_trail(kit_name) + [(CRUMB_WORDS["reels"], "/reel.html?kit=" + kq), (CRUMB_WORDS["here"], None)])
        + brand.bar() + "</div>" + (kit_points.banner_tag(kdir) if points else "") +
        "<header class='head'><span class='eyebrow'>" + e(w["eyebrow"]) + "</span>"
        "<h1 id='title'>" + e(title) + "<em>.</em></h1>"
        "<p class='lede'>" + e(w["lede"]) + "</p>" + reel_page.reels_bar(w, hide=single) + "</header>"
        + idea_html + _idea_step1(_step1(w, short), idea_say, idea_photos)
        + _step2(w) + _step3(w) +
        "<div class='result' id='result'></div></div>"
        + _floating(w) + _dock(w) +
        "<script type='application/json' id='talkData'>" + _json_for_script(data) + "</script>"
        + ("<script src='/box.js'></script>" if single or points else "") +
        first_time.script_tag() + "<script>" + reel_page.REELS_JS + "</script>"
        "<script>" + "\n".join(JS_PARTS) + "\n" + START_JS + (POINTS_JS if points else "") + "</script>"
        + _putday() + "</body></html>")


def _idea_step1(step1, say, photos):
    if say:
        step1 = step1.replace("</h2>", "</h2>" + say, 1)
    if photos and step1.count("<div class='go'>") == 1:
        step1 = step1.replace("<div class='go'>", photos + "<div class='go'>", 1)
    return step1


def _library_tray(kit_name):
    try:
        import library_page
        return library_page.single_tray_part("talk", "talking", kit_name, "photos")
    except Exception:
        return ""


def page_address(kit):
    base = arrange.server_base()
    return f"{base}/talking.html?kit={quote(kit.name)}" if base else None


def cmd_open(kit):
    listed = arrange.kit_by_name(kit.name)
    if listed is None or listed.resolve() != kit.resolve():
        say(f"STOP: \"{kit.name}\" isn't in Your Content, so the page can't show it.")
        return 1
    if not arrange.sheet_rows(kit) and not no_photos_ok(kit):
        if TR.kitmod.sheet(kit) != 0 or not arrange.sheet_rows(kit):
            if reel_page.has_list(kit):
                say("STOP: " + not_ready_words(kit))
                return 1
            if TR.kitmod.list_unread(kit):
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
