#!/usr/bin/env python3
"""The reel page."""
import argparse
import copy
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer
import record_file
import arrange
import kit as kit_mod
import reels
import first_time
import reel_simple
import brand
import look
import kit_ready

this_computer.utf8_output()

KIT_OPEN_CAPCUT = "Open in CapCut"
MAX_PICKS = 40
DRAG_OUT = False
REV_CHECK = True
UNDO_STEPS = 60
SAVE_AFTER_MS = 500
FOLLOW_MS = 4000
SHORT_SONG_FROM_TOP = 40
SOUND_BESIDE_OUTSIDE = False
PLAN_WORDS = "short"
MAKE_LIMIT = 600
JOB_GRACE = 30
SONG_EVERY_MS = 3000
JOB_EVERY_MS = 700
JOB_BOOT = 20.0

REEL_FIRST = "Reel 1"
REEL_WORD = "Reel"
REEL_KEYS = ("saved", "moments", "moments_at", "claude_bts", "removed", "claude", "claude_earlier", "claude_marks_theirs", "claude_at")
REEL_LIVE = lambda rec: REEL_KEYS
CLAUDE_EARLIER_KEPT = 12
RECORD = "reel-page.json"
PREV = "reel-page.prev.json"
LOCK = "reel-page.lock"
JOB = "reel-job.json"
JOB_LOCK = "reel-job.lock"
JOB_STATUS = "reel-job-status.json"
MAKE_LOCK = arrange.HOME / "reel-make.lock"
SONG_EXTS = (".m4a", ".mp3", ".wav", ".aif", ".aiff", ".aac")
VIDEO_EXTS = (".mov", ".mp4", ".m4v")
SOUND = " sound"
SOUND_NAME = re.compile(r"(.+) sound(?: (\d{1,2}))?")
SOUND_SPARES = 98
SOUNDS = "reel-sounds.json"
SOUNDS_PREV = "reel-sounds.prev.json"
SOUNDS_LOCK = "reel-sounds.lock"
SOUND_HEAD = 1 << 20
SONG_ID = re.compile(r"[0-9a-f]{12}")
JOB_ID = re.compile(r"[0-9a-f]{12}")
HER_KINDS = ("Plan:", "Made", "Wide", "Dry run", "Beats per piece", "Your song is only", "I left out")
SHOWN_MADE = ("Plan", "Your song is only", "I left out")
NOT_SHOWN = ("Wide",)
LEFT_OUT = ("Your song is only", "I left out")
TEST_OPEN = "ASSISTANT_TEST_OPEN"
TEST_CAPCUT = "ASSISTANT_TEST_CAPCUT"
TEST_LIMIT = "ASSISTANT_TEST_MAKE_LIMIT"
try:
    if float(os.environ.get(TEST_LIMIT) or 0) > 0:
        MAKE_LIMIT, JOB_GRACE = float(os.environ[TEST_LIMIT]), 2
except ValueError:
    pass
POST_CAP = 65536
VIBES = ("beat", "mixed", "calm", "build")
STYLES = ("first", "reveal", "backforth", "bookends")
BROLL_STYLE = "broll"
MOMENT_ID = re.compile(r"[mu][0-9]{1,4}-[0-9a-f]{6}")
FOOTAGE = "Footage"
NOT_IN_TALKING = "That video isn't in this shoot's Talking folder."
FOOT_WORK = "footage"
FOOT_EVERY_MS = 4000
STRIP_EVERY = 2.0
USE_SECONDS = 4.0
PREVIEW_WAIT = 3600
MOMENT_WAIT = 2
COMING_RECENT = 120
MOMENT_STEP = 0.5
MOMENT_MIN, MOMENT_MAX = 1.0, 3600.0
ADD_MIN, ADD_MAX = 1.0, 3600.0
ZOOM_OVER = 60.0
ZOOM_WINDOW = 40.0
TAP_PX = 4
TRIM_PANEL = False
MAX_CLIPS = 30
PREVIEW_LIMIT = 30
PREVIEW_WORK = "reel-preview"
PREVIEW_AFTER_MS = 250
VIDEO_WORK = "reel-video"
VIDEO_LIMIT = 900
REELS = "Reels"
VIDEO_NAME_SPARES = 998
PV_UNDO = 40
PART_MIN = 8.0
PART_SHARE = 0.6
PART_END = 1.0
MIX_MOST = 999
DIRECT_MAX = 800
ONSCREEN_TEXT_MAX = 300
OS_FONTS = ("avenir", "helvetica", "georgia")
OS_STYLES = ("white", "black", "whitebox", "blackbox")
OS_X = (0.12, 0.88)
OS_Y = (0.05, 0.95)
OS_SIZE = (0.5, 2.6)
STYLE_MAX = {"first": 1, "reveal": MAX_CLIPS, "backforth": MAX_CLIPS, "bookends": 2, "broll": MAX_CLIPS}
FEELS = ("heartwarming", "nostalgic", "fun", "dreamy")
UNDO_NOTE_MS = 10000
KEY = re.compile(r"[0-9a-f]{12}")
PAGE_ID = arrange.PAGE_ID
FONT_DIR = HERE.parent.parent.parent / "shared" / "fonts"
FACES = [
    ("DM Sans", 400, "normal", "DMSans-Regular"),
    ("DM Sans", 500, "normal", "DMSans-Medium"),
    ("DM Sans", 600, "normal", "DMSans-SemiBold"),
    ("Fraunces", 400, "normal", "Fraunces-Regular"),
    ("Fraunces", 400, "italic", "Fraunces-Italic"),
]
FACE_FILES = tuple(f[3] for f in FACES)

GET_PATHS = ("/reel.html", "/reel-state", "/reel-font", "/reel-job", "/reel-songs", "/reel-footage", "/reel-video",
             "/reel-strip", "/reel-moment-still", "/reel-song", "/reel-song-wave", "/reel-frame", "/reel-vault-clips", "/reel-vault-photos", "/reel-vault-still")
POST_PATHS = ("/reel-save", "/reel-open", "/reel-make", "/reel-capcut", "/reel-moment", "/reel-version", "/reel-song-remove",
              "/reel-preview", "/reel-video", "/reel-song-bring", "/reel-song-trim", "/reel-song-list", "/reel-frame",
              "/reel-showing", "/reel-editing")

WORDS = {
    "page_title": "Make my reel",
    "back_kit": "Back to the post kit",
    "eyebrow": "Reel",
    "h1": "Your reel",
    "lede_html": "A few quick steps, then press <b>Make my reel</b> and it's cut on the beat in CapCut, ready for your look.",
    "reach": "I can't reach this shoot right now. Check that the photo drive is plugged in, then reload.",

    "foot_h2": "Choose your behind-the-scenes footage",
    "foot_say2_html": "Press <b>Add my footage</b> and a Footage folder for this shoot opens in Finder. Drag your behind-the-scenes videos into it.",
    "add_footage": "▶ Add my footage",
    "opening_footage": "Opening your Footage folder in Finder...",
    "footage_open": "Your Footage folder is open in Finder. Drag your videos in, and they will show up here by themselves.",
    "insight_b": "Good to know: longer footage takes longer",
    "insight_words": "Longer videos take me longer to look through and use more of your plan. A few minutes of footage takes a few minutes. A 20-minute video takes about 10 minutes or more.",
    "insight_added": "You've added {total} of footage. That takes me {est} to look through, and longer footage uses more of your plan.",
    "insight_trim": " Trimming it first will make it quicker.",
    "est_1": "about a minute or two",
    "est_2": "about 3 to 5 minutes",
    "est_3": "about 8 to 12 minutes",
    "est_4": "about 15 minutes or more",
    "quick_fix_html": "<b>Quick fix:</b> trim it first and keep just the parts you like. On your iPhone, open the video in Photos, tap Edit, and drag the ends of the timeline in. On a Mac, open it in QuickTime Player and choose Edit › Trim. A few short clips are quicker for me than one long video.",
    "paste_say": "Then, once your footage is in, copy this into the chat so I can look through it:",
    "paste_plain": "Look through my footage",
    "paste_for": "Look through my footage for {short}",
    "paste_notes": " and follow my notes",
    "copy": "Copy",
    "copied": "Copied",
    "ask_label_html": "<b>Is there anything specific you'd like the Assistant to look for?</b> Optional. Certain moments from the shoot, something funny you remember, or a special moment you'd love to have as a clip to choose from.",
    "ask_ex1": "For example: “Find the first kiss.” or “Find the part where the baby grabs the camera strap.”",
    "ask_ex2": "Another example: “Find the footage of me walking into the frame with my camera.”",
    "ask_placeholder": "Optional: the moments you'd like me to look for",
    "feel_b": "How should it feel?",
    "feel_heartwarming": "Heartwarming",
    "feel_nostalgic": "Nostalgic",
    "feel_fun": "Fun",
    "feel_dreamy": "Dreamy",
    "feel_own": "Something else",
    "feel_placeholder": "Your words, like joyful or cozy",
    "feel_small_html": "Optional. Pick one, or tap <b>Something else</b> and type your own. I'll pick the photos and moments that bring out that feeling. Tap it again to clear it.",
    "clips_h3": "Select your clips",
    "moments_first": "The moments I find will show up here.",
    "moments_none": "The moments I find, and any you pick yourself below, show up here.",
    "n_found": "{n} I found",
    "n_yours": "{n} you picked",
    "n_and": " and ",
    "moments_tail": "Press ▶ to preview one, use − and + to make it shorter or longer, or Remove it.",
    "pick_first": "Select the clip that opens your reel.",
    "pick_reveal": "Select the moments where you took one of your photos; each one is followed by that photo.",
    "pick_backforth": "Select the clips to go between your photos. Two or three is usually plenty. They play in the order shown.",
    "pick_bookends": "Select two clips: the first one shown opens your reel and the second closes it.",
    "style_full": "This style uses {max} clips. Unselect one first, then select the one you want.",
    "badge_opens": "Opens",
    "badge_closes": "Closes",
    "badge_clip": "Clip {k}",
    "no_match": "No matching photo",
    "selected": "✓ Selected",
    "select": "Select",
    "preview_moment": "Preview this moment",
    "your_pick": "Your pick",
    "a_moment": "A moment",
    "span": "{a} to {b}",
    "shorter": "Shorter",
    "shorter_label": "Make it shorter",
    "longer_label": "Make it longer",
    "remove": "Remove",
    "removed": "Removed “{label}”.",
    "that_moment": "that moment",
    "undo_b": "Undo",
    "watch_h3": "Watch your footage and pick your own",
    "watch_say_html": "Play it here, or tap a still to jump there. When you see a part you love, press <b>Use this moment</b>. It shows up first in your clips, 4 seconds long and selected. Use <b>−</b> and <b>+</b> on its card to make it shorter or longer.",
    "vids_one": "1 video added",
    "vids_n": "{n} videos added",
    "vids_total": "{total} of footage",
    "vids_ready": " · all ready to watch below",
    "vids_getting": " · getting {n} ready",
    "vid_ready": "ready to watch below",
    "vid_added": "added",
    "vid_getting_it": "getting it ready",
    "vid_lowspace": "Your photo drive is nearly full, so I didn't make a preview of this one. The moments and your reel still work; you just can't watch it here.",
    "vid_failed": "I couldn't make a preview of this one. The moments and your reel still work; you just can't watch it here.",
    "vid_getting": "Getting {name} ready so you can watch it here. This happens once.",
    "vid_tap": "{length} · tap a still to jump there",
    "mb": "{n} MB",
    "use_moment": "+ Use this moment",
    "starts_at": "Starts at {t} · 4 seconds",
    "added_at": "Added and selected: {t}. Use − and + on its card above to change the length.",
    "didnt_work": "That didn't work.",
    "no_server_short": "I couldn't reach the page server.",
    "sum_clip": " + {n} clip{s}",
    "clips_need_h3": "One more thing: your clips",
    "clips_need_html": "Select the clip or clips to use under <b>Select your clips</b> in step 1, or choose <b>Just photos</b>.",
    "not_looked_h3": "I haven't looked through your footage yet",
    "not_looked_html": "Add your videos in step 1, then copy the line into the chat. The moments I find show up under <b>Select your clips</b> in step 1. Or choose <b>Just photos</b>.",
    "your_pick_at": "Your pick at {t}",
    "moment_gone": "That moment isn't there anymore. Reload the page.",
    "video_not_here": "That video isn't in this shoot's Footage folder.",
    "cant_put_back": "That moment can't be put back.",
    "no_moments": "There are no footage moments to use yet. Add your footage, copy the line into the chat, {_}and the moments the Assistant finds will show up here. Or choose Just photos.",
    "select_clips": "Select the clip or clips to use for this style.",
    "pick_style": "Pick how the footage goes in.",
    "reveal_none": "The reveal needs footage moments that match one of your final photos, and none of these do. {_}Try Moment first or Back and forth.",
    "photo_not_here": "Photo {n} isn't in this shoot.",

    "order_h2": "Choose your photos",
    "order_say": "What order would you like your photos in? The Assistant can choose them and their order for you, or you can drag them in yourself. Whichever you pick, the other one is kept, so you can switch back and forth to compare.",
    "add_photos": "+ Add photos",
    "add_photos_say": "Opens this shoot's Photos folder in Finder. Drag in more finished photos and they show up here.",
    "new_photo": "{k} new photo in.",
    "new_photos": "{k} new photos in.",
    "show_new": "Show my new photos",
    "opening_photos": "Opening your Photos folder in Finder...",
    "photos_open": "Your Photos folder is open in Finder. Drag your finished photos in, and I'll show them here.",
    "cant_open_photos": "Could not open the folder. Is the photo drive plugged in?",
    "claude_b": "Let the Assistant choose",
    "claude_rec": "Recommended for behind-the-scenes reels",
    "claude_words": "The Assistant picks the strongest photos and orders them so each one flows into the next.",
    "claude_words_bts": "The Assistant picks your strongest photos, the ones with the most feeling and the best story, and fits your behind-the-scenes moments in between.",
    "mine_b": "I'll drag them in myself",
    "mine_words": "Drag any photo to move it, or drag one up from all your photos below. Tap × to take one out.",
    "tip_html": "If there's a photo you really want on screen a little longer, tap <b>Longer</b> under it. If there are ones you'd like to flash by quicker, tap <b>Quicker</b>. Leave the rest alone.",
    "legend_long": "Longer stays on screen about twice as long",
    "legend_quick": "Quicker gets the shortest time, one beat",
    "undo": "↶ Undo",
    "undone": "Undone.",
    "empty": "Your reel is empty. Tap photos below to add them.",
    "take_out": "Take it out",
    "take_out_label": "Take photo {n} out",
    "photo_alt": "Photo {n}",
    "longer": "Longer",
    "quicker": "Quicker",
    "one_photo": "{n} photo",
    "photos": "{n} photos",
    "n_longer": " · {k} longer",
    "n_quicker": " · {k} quicker",
    "few": " · 6 or more works best",
    "lots": " · that's a lot for one reel",
    "all_summary": "All your photos (drag one up into your order, or tap to add it and tap again to take it out)",
    "zoom": "See it bigger",

    "song_h2": "Add your song",
    "song_say1": "The music you choose shapes how your reel feels, so pick a song that helps tell your story.",
    "song_say2_html": "Press <b>Add my music</b> and a Music folder for this shoot opens. Drag your song into it. A screen recording of the song playing works fine: I'll take the sound from it and keep it right beside the recording.",
    "add_music": "♫ Add my music",
    "licence_html": "Posting from a business account? Music you didn't license can get your reel muted. The always-safe way: pick <b>No song</b>, make the reel, and add a song from Instagram's own music when you post.",
    "song_choose": "Choose a song…",
    "song_rec_tag": " (screen recording)",
    "song_others": "Songs from your other reels",
    "song_bringing": "Adding it to this reel…",
    "trim": "✂ Trim", "trim_tag": " (trimmed)",
    "frame_move": "Crop", "frame_h3": "Crop this photo", "frame_say": "Drag it until it looks right. Your reel and CapCut show it just like this.",
    "frame_zoom": "Zoom", "frame_done": "Done", "frame_cancel": "Cancel", "frame_auto_btn": "Let the Assistant place it",
    "frame_on_faces": "The Assistant placed it on the people.", "frame_yours": "This is where you put it.",
    "song_rename": "Rename", "song_rename_save": "Save", "song_rename_cancel": "Cancel", "song_undo": "Undo",
    "song_rename_aria": "The song's name on your list",
    "trim_say": "Drag the two handles to where your song starts and ends. Anything outside them is left out of your reel.",
    "trim_hear_a": "▶ Listen from the start", "trim_hear_b": "▶ Hear the end", "trim_stop": "❚❚ Stop",
    "trim_save": "Save", "trim_whole": "Use the whole song", "trim_cancel": "Cancel",
    "trim_times": "Starts {a} · Ends {b} · {len} long", "trim_reading": "Reading your song…",
    "trim_start_lab": "Song starts here", "trim_end_lab": "Song ends here",
    "song_none": "No song, I'll add music in Instagram",
    "song_aria": "Your song",
    "listen": "▶ Listen",
    "stop": "❚❚ Stop",
    "song_off_list": "Take this song off the list",
    "got_it": "Got it: {name}.",
    "opening_music": "Opening your Music folder in Finder...",
    "music_open": "Your Music folder is open in Finder. Drag your song in, and it will show up here by itself.",
    "cant_open": "Could not open the folder. Ask the Assistant to open it.",
    "song_remove": "Remove this song",
    "song_sure": "Move it to the Trash?",
    "song_removing": "Removing…",
    "song_trashed": "Moved to the Trash. To get it back, open the Trash in Finder and choose Put Back.",
    "song_not_here": "That song isn't in this shoot's folder anymore.",
    "song_cant_trash": "I couldn't move that song to the Trash. Drag it out of the shoot's Music folder in Finder instead.",

    "style_h2": "What style of behind the scenes is this?",
    "style_say": "Pick a style. It uses the clips you selected in step 1. Style and vibe come last so you can try a few versions: change them and press Make my reel again. Every cut still lands on the beat. With a song, the footage plays muted so your song carries the reel; with No song, it keeps its own sound.",
    "style_first_b": "Moment first",
    "style_first_s": "A few seconds of footage opens the reel, then your photos.",
    "style_reveal_b": "The reveal",
    "style_reveal_s": "The moment the photo was taken, then the finished photo. A few times through.",
    "style_backforth_b": "Back and forth",
    "style_backforth_s": "Your clips spread out between your photos, so it feels like being there.",
    "style_bookends_b": "Bookends",
    "style_bookends_s": "Footage opens and closes the reel, with your photos in the middle. Works with any footage.",

    "vibe_h2": "Pick the vibe",
    "vibe_say": "How should it move? Every cut lands on the beat, whichever you pick. None of these is a fixed template: the timing is worked out for your song, your photos and your clips, so every reel comes out its own way.",
    "vibe_beat_b": "On every beat",
    "vibe_rec": "Recommended",
    "vibe_beat_s": "Quick and punchy, a new photo on the beat, with a longer hold where the song hits.",
    "vibe_mixed_b": "A little of everything",
    "vibe_mixed_s": "Some quick, some longer, and every change lands on a beat you can hear in your song.",
    "vibe_calm_b": "Calm",
    "vibe_calm_s": "Longer looks, room to breathe. Best with fewer photos or a longer song.",
    "vibe_build_b": "Build",
    "vibe_build_s": "Starts calm, speeds up toward the end, then lands on the last photo.",

    "make": "Make my reel",
    "make_test": "Make my reel (test: nothing is made)",
    "making": "Making your reel...",
    "finding_beat": "Finding the beat and cutting your photos to it. This takes a few seconds.",
    "sum_no_song_yet": "no song picked yet",
    "sum_no_song": "no song",
    "vibe_word_beat": "on every beat",
    "vibe_word_mixed": "a little of everything",
    "vibe_word_calm": "calm",
    "vibe_word_build": "build",
    "need_song_h3": "One more thing: your song",
    "need_song_html": "Add your song under <b>Add your song</b>, or pick <b>No song</b> if you'll add music in Instagram.",
    "short_h3": "Your song is a little short for this",
    "short_more_html": "Add a longer version of the song under <b>Add your song</b>, or take a few photos out.",
    "didnt_work_h3": "That didn't work yet",
    "went_wrong": "Something went wrong.",
    "test_h3": "Test run: nothing was made",
    "in_capcut_h3": "It's in CapCut: {project}",
    "new_reel": "your new reel",
    "open_capcut_say": "Open CapCut, click it at the top of your projects, add your look, and export.",
    "open_capcut": "Open CapCut",
    "no_server": "I couldn't reach the page server. Ask the Assistant to make the reel instead.",
    "capcut_opening": "CapCut is opening. Your newest reel is at the top of your projects.",

    "pick_photos": "Pick a few photos for the reel first.",
    "pick_vibe": "Pick a vibe first.",
    "song_gone": "That song isn't there anymore. Press Add my music and drag it in again.",
    "no_sound": "I couldn't take the sound out of that recording. Try saving the song as an audio file.",
    "went_wrong_make": "Something went wrong making the reel. Ask the Assistant to make it instead.",
    "too_long": "That took too long. Ask the Assistant to make the reel instead.",

    "toq_btn": "Put this reel on my calendar",
    "toq_result": "Put it on my calendar",
    "q_adding": "Adding it…",
    "q_how": "How often do you want to post?",
    "q_how_b": " I'll give each post a date.",
    "q_in": "It's on your calendar: {label}{going}.",
    "q_going": ", going out {day}",
    "q_already": "It's already on your calendar{set}.",
    "q_set": ", set for {day}",
    "q_open": "Open my posting calendar",
    "q_done": "On your calendar ✓",
    "q_cant": "I couldn't add it. Try again in a moment.",
    "q_label": "{short} · {name}",
    "q_label_one": "{short} reel",

    "plan_start": "Plan: ",
    "plan_clip": "{n} clip",
    "plan_clips": "{n} clips",
    "plan_and": " and ",
    "plan_body": ", {secs} seconds, every cut on the beat",
    "plan_body_own": ", {secs} seconds, every cut on the beat except the lengths you set,",
    "plan_tempo": " at about {bpm} beats a minute",
    "plan_top": ", starting the song at the top",
    "plan_in": ", starting the song {s} seconds in",
    "plan_no_song": ", no song",
    "plan_own_sound": " (the footage keeps its own sound).",
}

KINDS = ("bts", "photos", "broll")
KIND_WORDS = {
    "chooser_h2": "Which reel do you want to create?",
    "chooser_say": "This is where you create the reels for this shoot's post kit. You can make as many as you like, of any kind. Each one is cut on the beat of your song and made in CapCut, ready for your look.",
    "kind_bts_b": "Behind the scenes",
    "kind_bts_s": "Video clips from the shoot, mixed with your finished photos.",
    "kind_photos_b": "Just photos",
    "kind_photos_s": "Your finished photos, cut on the beat.",
    "kind_talk_b": "Talking to camera",
    "kind_talk_s": "You talk about the shoot, and your photos go with what you say.",
    "kind_broll_b": "B-roll",
    "kind_broll_s": "Only video clips from the shoot, cut on the beat. No photos.",
    "chooser_lede": "Pick the kind of reel you want to make. You can come back here and make another one any time.",
    "title_chooser": "{short} reels",
    "title_bts": "{short} behind the scenes",
    "title_photos": "{short} reel",
    "title_broll": "{short} B-roll",
    "lede_bts": "Video clips from your shoot, mixed with your finished photos. Choose your footage and the clips you want, put your photos in order, pick your song, then watch it and make it in CapCut. You can make several: each one keeps its own name under Your reels.",
    "lede_photos": "Your finished photos, cut on the beat of your song. Put your photos in order, pick your song and the pace, then watch it and make it in CapCut. You can make several: each one keeps its own name under Your reels.",
    "lede_broll": "Only video clips from your shoot, cut on the beat of your song, with no photos. Choose your footage and the clips you want, pick your song, then watch it and make it in CapCut. You can make several: each one keeps its own name under Your reels.",
    "all_reels": "← All the reels you can make for this shoot",
    "crumb_reels": "Reels",
}

VAULT_KIND_WORDS = {
    "eyebrow": "My vault · Reel",
    "title_vault": "Make my reel",
    "lede_vault": "From your vault: any clips and photos, from any of your shoots.",
    "chooser_say": "The same four reels as every post kit. In your vault, each one can use clips and photos from any of your shoots.",
    "kind_bts_s": "Video clips from your vault, mixed with your finished photos.",
    "kind_photos_s": "Your finished photos from any shoot, cut on the beat.",
    "kind_talk_s": "You talk about your work, and photos from your vault go with what you say.",
    "kind_broll_s": "Only video clips from your vault, cut on the beat. No photos.",
}
VAULT_CLIP_WORDS = {
    "foot_h2": "Your clips",
    "vc_search_b": "Search your clips",
    "vc_search_s": "Type what you're looking for. Results show up right away.",
    "vc_search_ph": "me with my camera, laughing, kitchen, beach",
    "vc_ask_b": "Or tell the Assistant what to look for",
    "vc_ask_s": "For example: “Find me editing on the computer.” or “Every clip of me shooting at the beach.”",
    "vc_ask_ph": "Optional: what you'd like the Assistant to find",
    "vc_line": "Find my clips in my vault",
    "vc_every": "Every shoot",
    "vc_added": "Added to my vault",
    "vc_added_say": "Clips you add to your vault show up here, open and ready.",
    "vc_add_clips": "+ Add clips",
    "vc_n_clips": "{n} clips",
    "vc_from": "From its post kit · {n} clips",
    "vc_found": "{n} found",
    "vc_add": "+ Add",
    "vc_added_tile": "✓ Added",
    "clips_wl": "Your clips for this reel",
    "vc_n_added": "{n} added",
    "clips_empty": "Add clips from your search above.",
    "vc_nothing": "Nothing matches that yet. Try other words, or tell the Assistant what to look for.",
}
VAULT_PICK_WORDS = {
    "order_h2": "Choose your photos",
    "order_say": "The Assistant can choose the photos and their order for you, or you can drag them in yourself.",
    "claude_b": "Let the Assistant choose",
    "claude_words": "The Assistant picks the strongest photos from your vault and orders them so each one flows into the next.",
    "mine_b": "I'll drag them in myself",
    "mine_words": "Search or browse all your photos below, and tap to add.",
    "photo_ask_b": "Tell the Assistant which photos you'd like in this reel",
    "photo_ask_opt": " Optional, and only for this reel.",
    "photo_ask_ex": "For example: “My favorite maternity photos from this year.” or “Moms laughing, from any shoot.”",
    "photo_ask_placeholder": "Optional: which photos to use, or leave out",
    "photo_then": "Then copy this into the chat, and the Assistant picks the photos for this reel:",
    "photo_plain": "Pick my reel photos from my vault",
    "photo_for": "Pick my reel photos from my vault",
    "vp_for_reel": "Your photos for this reel",
    "vp_for_say": "The Assistant will pick these, or tap photos below to add your own.",
    "all_summary": "All your photos, from every shoot in your vault",
    "vp_added": "Added to my vault",
    "vp_added_say": "Photos you add to your vault show up here, open and ready.",
    "vp_add_photos": "+ Add photos",
    "vp_from": "From its post kit · {n} photos",
    "vp_talk_h2": "Your talking video",
    "vp_talk_say": "Record yourself talking to the camera, the same as a talking reel in any post kit. The Assistant places photos from your vault with what you say, from any shoot.",
}
VAULT_PICK_OUR_WORDS = {
    "vp_search_ph": "laughing, a kiss, green backdrop, Harper",
    "vp_search_label": "Search your photos",
    "vp_from_one": "From its post kit · 1 photo",
    "vp_loading": "Finding your photos…",
    "vp_opening": "Opening your vault's Photos folder in Finder...",
    "vp_cant_open": "I couldn't open your vault's Photos folder just now. Try again in a moment.",
}
VAULT_ASK_MAX = 600
VAULT_OUR_WORDS = {
    "foot_say2_html": "Videos you add show up in Your footage below. Make clips from them there, or ask the Assistant to look through them.",
    "vc_from_one": "From its post kit · 1 clip",
    "vc_one_clip": "1 clip",
    "vc_loading": "Finding your clips…",
    "vc_cant_load": "I couldn't read your clips just now. Reload the page.",
    "vc_full": "This reel has all the clips it can use. Take one out of your clips for this reel first.",
    "vault_only": "That only works in your vault.",
    "vault_not_in": "That shoot isn't in your vault.",
    "vc_video_gone": "That clip's video isn't where it was, so it can't be added. Tell the Assistant and it'll sort it out.",
    "talk_no_photos": "Your vault has no photos yet, and a talking reel puts your photos with what you say. Add a shoot to your vault first. A B-roll reel works with video clips alone.",
}

LIB_WORDS = {
    "lib_pick_for": "Pick from my library: {note}",
    "lib_photo_ask_ex": "For example: “My 10 best photos of moms laughing, from any shoot.”",
}

USE_WORDS = {
    "use_say": "Pick the kind of reel. Behind the scenes and B-roll open with your clip already in, and everything else in your vault there to add.",
    "vc_empty_say": "Have a clip that isn’t in a post kit? Add it to your vault.",
    "vp_empty_say": "Have photos that aren’t in a post kit? Add them to your vault.",
}

REELS_WORDS = {
    "reels_first": REEL_FIRST,
    "reels_label": "Your reels",
    "reels_which": "Which reel you're working on",
    "reels_new": "+ Start a new reel",
    "reels_rename": "Rename",
    "reels_name": "The reel's name",
    "reels_save": "Save",
    "reels_cancel": "Cancel",
    "reels_starting": "Saving this reel and starting a new one…",
    "reels_opening": "Opening that reel…",
    "reels_reach": "I can't reach the page right now. Check the photo drive is plugged in.",
    "reels_failed": "That didn't work.",
    "reels_no_name": reels.NO_NAME,
    "reels_gone": reels.GONE,
}

PICK_WORDS = {
    "not_picked": "The Assistant hasn't picked for this reel yet. Tell it which photos you'd like below, then copy the line into the chat.",
    "photo_ask_b": "Tell the Assistant which photos you'd like in this reel",
    "photo_ask_opt": " Optional, and only for this reel.",
    "photo_ask_ex": "For example: “Only the ones in front of the white backdrop.” or “Just the kitchen and the cupcakes.”",
    "photo_ask_placeholder": "Optional: which photos to use, or leave out",
    "photo_then": "Then copy this into the chat, and the Assistant picks the photos for this reel:",
    "photo_plain": "Pick my reel photos",
    "photo_for": "Pick my reel photos for {short}",
    "photo_reel": ", {name}",
    "photo_note": ", and follow my note",
}
PHOTO_ASK_MAX = 600

DIRECT_WORDS = {
    "direct_h2": "Would you like to direct this edit?",
    "direct_say": "Optional. Tell the Assistant how you'd like the reel to go, and it puts your clips and photos together that way.",
    "direct_b": "How should this reel go?",
    "direct_ex": "For example: “Start with the video of me shooting the first kiss, then the photos of the first kiss, then into the party after the ceremony.”",
    "direct_placeholder": "Optional: how you'd like the reel to go",
    "direct_then": "Then copy this into the chat, and the Assistant edits it your way:",
    "direct_plain": "Edit my reel and follow my direction",
    "direct_for": "Edit my reel for {short}",
    "direct_reel": ", {name}",
    "direct_note": ", and follow my direction",
}

FEEDBACK_WORDS = {
    "timing_b": "Is the timing off for your song?",
    "timing_say": "If the cuts aren't landing where you hear the beat, tell me where it feels off and I'll fine-tune it for this song.",
    "timing_placeholder": "For example: \u201cIt misses right at the start, the song counts 1, 2, 3, go.\u201d or \u201cIt drifts after the first few photos.\u201d",
    "timing_plain": "Fix the timing on my reel",
    "timing_for": "Fix the timing on my reel for {short}",
    "timing_small": "Copy it into the chat. I'll make a couple of test versions for you to watch, and you tell me which one lands.",
    "likes_b": "Do you like the photos I picked?",
    "likes_say": "If not, tell me why. I'll learn your style and get closer every time.",
    "likes_placeholder": "For example: \u201cOpen on the one of her holding the baby with her eyes closed.\u201d or \u201cMore of the kids playing, less posed.\u201d",
    "likes_plain": "Here's what I'd change about the photos in my reel",
    "likes_for": "Here's what I'd change about the photos in my {short} reel",
    "likes_small": "Your words are kept in your style notes, exactly as you said them, and read before every pick.",
}
FEEDBACK_MAX = 600

WATCH_WORDS = {
    "watch_h2": "Watch your reel before you make it",
    "pv_say_reel_html": "Press play to see it cut on your song, exactly the way <b>Make my reel</b> will make it. Change the song, the pace or the mix here, and it updates. Your look and filters come later, in CapCut.",
    "pv_say_broll_html": "Press play to see it cut on your song. Add your words if you'd like, then press <b>Save my video</b>: it's finished and ready to post, no CapCut needed. Changed something you didn't mean to? <b>Undo</b> takes you back a step.",
    "pv_empty": "Pick your photos below, and your reel shows up here.",
    "pv_working": "Working out the cut…",
    "pv_play": "Play the reel",
    "pv_song": "Song",
    "pv_part": "Another part of this song",
    "pv_pace": "Pace",
    "pv_style": "Behind the scenes",
    "pv_mix": "Try another mix",
    "pv_undo": "↶ Undo",
    "pv_redo": "Redo ↷",
    "pv_undo_title": "Go back to what you had",
    "pv_mix_n": "Mix {n}",
    "pv_pick_song": "Pick a song first.",
    "pv_one_part": "Your song is only {len} seconds and this reel is {n}, so there's only one part of it that fits. A longer song gives you more parts to try.",
    "pv_words_b": "{pace}: {secs} seconds{was}",
    "pv_words_tail": ", photos about {avg} s each.",
    "pv_was": " ({pace}: {secs} s)",
    "pv_marks_quick": "{k} of your {n} photos are set to Quicker",
    "pv_marks_long": "{j} to Longer",
    "pv_marks_and": " and ",
    "pv_marks_tail": ", and those stay that way in every pace, so the paces feel closer together. Clear some of them in step 2 to let the pace decide.",
    "pv_broll_words": "B-roll: {secs} seconds, {n} clip{s}, each cut on the beat.",
    "pv_couldnt": "I couldn't work out the cut just now. Try again in a moment.",
    "pv_cant": "This one can't be cut yet.",
    "pv_make": "Make this one in CapCut",
    "tx_font": "Font", "tx_clean": "Clean", "tx_bold": "Bold", "tx_type": "Typewriter", "tx_hand": "Handwritten",
    "tx_capcut": "Your text goes into your CapCut project as text, so you can still change the words, the font and the size there too.",
    "tx_move": "Drag the text to move it, and drag its corner to make it bigger or smaller. It changes all the text in this reel.",
    "tx_back": "Put it back", "tx_add": "+ Add text", "tx_del": "Delete text", "tx_undo": "↶ Undo", "tx_redo": "↷ Redo",
    "tx_lane": "TEXT", "tx_new": "your text", "tx_field": "Text",
    "fr_say": "Drag the photo to move it", "fr_in": "Zoom in", "fr_out": "Zoom out", "fr_fits": "All of this photo shows. Zoom in to move it.",
    "tx_edge": "Drag to make it longer or shorter", "tx_onbeat": "on the beat",
    "tx_hint": "Drag to scrub · drag the edge of a photo to make it longer or shorter · drag a text box to move it, it lands on the photos under it · drag its ends to stretch it · text that overlaps drops to a row below · double-click or the space bar plays and pauses",
    "tx_clip": "Clip", "tx_photo": "Photo",
}

ONSCREEN_WORDS = {
    "os_wl": "Words on screen",
    "os_placeholder": "Optional: the words on your reel",
    "os_hint_html": "Your words stay on the whole reel. Drag them on the video to put them anywhere, and drag the dot in their corner to make them bigger or smaller. Want a different font or look? Press <b>Make this one in CapCut</b> and change it there: your words go with it.",
    "os_font": "Font",
    "os_style": "Text style",
    "os_avenir": "Avenir",
    "os_helvetica": "Helvetica",
    "os_georgia": "Georgia",
    "os_white": "White text",
    "os_black": "Black text",
    "os_whitebox": "White text on black",
    "os_blackbox": "Black text on white",
    "os_move": "Drag to move your words",
    "os_size": "Drag to make your words bigger or smaller",
    "os_clips_first": "Choose a clip or two first.",
    "os_save": "Save my video",
    "os_saving": "Saving your video, with your song and words. This takes about a minute.",
    "os_saved": "Saved \"{file}\" ({secs} seconds) in this shoot's Reels folder. It's ready to post.",
    "os_open_folder": "Open the folder",
    "sum_broll": "{n} clip{s} · B-roll",
}

VIDEO_WORDS = {
    "file": "{short} B-roll",
    "file_reel": "{short} B-roll - {reel}",
    "no_clips": "There are no clips in this reel yet.",
}

TRIM_WORDS = {
    "trim_btn": "✂ Trim",
    "trim_btn_title": "Trim the start and the end",
    "trim_title": "Your clip",
    "trim_close": "Close",
    "trim_hint": "Drag the left handle to choose where it starts and the right handle to choose where it ends. Drag the middle to slide the whole clip. It plays on a loop as you go.",
    "trim_novid": "The preview of this video is still being made. You can still trim it with the timeline.",
    "trim_start_title": "Where it starts",
    "trim_end_title": "Where it ends",
    "trim_start": "Start",
    "trim_end": "End",
    "trim_earlier": "A quarter second earlier",
    "trim_later": "A quarter second later",
    "trim_play": "▶ Play it again",
    "trim_cancel": "Cancel",
    "trim_done": "Done",
    "trim_say_html": "Starts <b>{a}</b> · ends <b>{b}</b> · <b>{len} s</b>",
    "moments_tail": "Press ▶ to preview one, use − and + to make it shorter or longer, Trim to pick exactly where it starts and ends, or Remove it.",
}
EDITOR_WORDS = {
    "ed_h3": "Your footage",
    "ed_say": "Play your footage, or drag along the timeline to find a moment. Then choose the clip or clips you'd like in your reel: use the ones the Assistant found, or make your own with Start here and End here.",
    "ed_wait": "Your footage shows up here once it's added.",
    "ed_play": "Play",
    "ed_back": "Back 1 second",
    "ed_back_b": "↶ 1s",
    "ed_fwd": "Forward 1 second",
    "ed_fwd_b": "1s ↷",
    "ed_footage": "Footage",
    "ed_none_b": "No footage yet",
    "ed_none_s": "Press Add my footage above",
    "ed_clip": " · {n} clip",
    "ed_clips": " · {n} clips",
    "ed_videos": " · {n} videos",
    "ed_getting_ready": " · getting ready",
    "ed_make": "Make a clip",
    "ed_in": "⟦ Start here",
    "ed_out": "End here ⟧",
    "ed_add": "+ Add clip",
    "ed_clear": "Clear",
    "ed_find": "Drag along the timeline to find a moment, then press Start here.",
    "ed_started_html": "Your clip starts here. Press play (or drag along the timeline), and press <b>End here</b> where you want it to stop.",
    "ed_sofar_html": "Your clip: <b>{secs} s</b> so far. Press <b>End here</b> where you want it to stop.",
    "ed_set_html": "Your clip: {a} to {b}, <b>{secs} s</b>. Drag its orange ends on the timeline to fine-tune it, then press <b>Add clip</b>.",
    "ed_fifteen": "That's the longest a clip can be. Drag its ends to change it, or press Add clip.",
    "ed_added": "✓ Added",
    "ed_added_html": "Added to your clips. <b>To make another</b>, drag the orange trim to a new moment (or drag its ends), then press <b>Add clip</b>. Or find a moment and press <b>Start here</b>.",
    "ed_end_after": "The end has to be at least a second after the start.",
    "ed_second": "Make it at least a second long first.",
    "ed_adding": "Adding your clip…",
    "ed_drag": "{a} to {b}, {secs} s",
    "ed_zoom": "Zoom in",
    "ed_whole": "Show the whole video",
    "ed_win": "{video} · {length}",
    "ed_zoomed": "{video} · zoomed in on {a} to {b}",
    "ed_tip": "Drag along the timeline to scrub. Click a clip to pick it, drag its ends to trim it, or drag the middle to slide it.",
    "clips_wl": "Your clips",
    "clips_empty": "Your clips show up here: the moments I find, and the ones you add.",
    "pick_broll": "Choose the clips you'd like in your B-roll reel. They play in the order shown, each cut on the beat.",
    "use": "Use",
    "in_reel": "✓ In reel",
    "use_title": "Use it in your reel",
    "out_title": "Take it out of your reel",
    "no_photo": "No photo",
    "remove_clip": "Remove this clip",
    "play_clip": "▶ Play this clip",
    "edsel": "{a} to {b} · {secs} s. On the timeline, drag its ends to trim it or its middle to slide it.",
    "not_named": "Not named yet",
    "desc_say": "Want me to name the clips you made? Copy this into the chat:",
    "desc_line": "Name my clips for {short}",
}
TRIM_WINDOW = 16.0
TRIM_SPAN_MIN = 20.0
TRIM_NUDGE = 0.25
TRIM_GRID = 0.05

SELECT_WORDS = {
    "sel_n": "{n} selected.",
    "sel_reel_say": " Drag any of them and they all move together. ",
    "sel_longer": "Longer",
    "sel_quicker": "Quicker",
    "sel_neither": "Neither",
    "sel_out": "Take them out",
    "sel_clear": "Clear",
    "sel_all_say": " Drag any of them up into your order, or ",
    "sel_add": "Add them to the end",
}

OUR_WORDS = {
    "note_ok": "OK",
    "note_edit": "Edit",
    "song_brought": "{name} is in this reel's music now. It's the same file as in your other reel, so nothing was copied.",
    "song_brought_copy": "{name} is in this reel's music now. Your other reel is on another drive, so I copied it and checked the copy.",
    "song_brought_bare": "Its trim or its new name from the other reel couldn't come along, so check them in the song list.",
    "song_bring_busy": "A song or video is still being copied into this shoot. Give it a moment, then try again.",
    "song_bring_gone": "That song isn't in your other reel any more. Pick another, or press Add my music.",
    "song_bring_cant": "I couldn't add that song here. Press Add my music and drag it in instead.",
    "trim_saved": "Trimmed. Your reel uses {a} to {b} of this song.",
    "frame_saved": "Cropped. Your reel shows it there now.",
    "frame_auto": "The Assistant places it on the people again.",
    "frame_middle": "Back in the middle.",
    "song_off": "Taken off your list. The song itself is still in the Music folder.",
    "song_back": "It's back on your list.",
    "song_renamed": "Renamed to {name}. The file keeps its own name.",
    "song_name_back": "It has its own name again.",
    "song_name_bad": "A song's name can't have a slash in it.",
    "trim_cleared": "The whole song is back.",
    "trim_cant": "I couldn't read this song to trim it.",
    "trim_short": "Keep at least a second of the song.",
    "add_photos_box_say": "Opens a box where you choose more finished photos. They show up here.",
    "single_chooser": ("This post is one video with no photos, so it can be a talking reel or a B-roll reel. Just photos "
                       "and Behind the scenes need photos: put some in this post's Photos folder and they show up here."),
    "broll_card_pc": "On a PC it's made in CapCut: saving it as a finished video is Mac only for now.",
    "pv_say_broll_pc_html": "Press play to see it cut on your song. Add your words if you'd like, then press <b>Make this one in CapCut</b>. Changed something you didn't mean to? <b>Undo</b> takes you back a step.",
    "reels_taken": reels.NAME_TAKEN,
    "cant_open_kind": "I couldn't open a {kind} reel for this shoot just now. Go back and press the card again, or tell the Assistant.",
    "single_other_kind": "Each single post is one reel of its own. To make a {kind} reel, start a new single post.",
    "crumb_single_posts": "Single posts",
    "crumb_single_post": "Single post",
    "lib_pick_plain": "Pick from my library for this single post",
    "lib_claude_words": "The Assistant looks through your whole library, picks the strongest photos for this post and orders them so each one flows into the next.",
    "lib_not_single": "That only works on a single post of the Single posts kit.",
    "lib_nothing": "None of those could be added to this post.",
    "lib_design_photos": "A carousel or stories takes photos. The clips wait in your library.",
    "record_unreadable": "This shoot's reels couldn't be read just now. Nothing was changed. Try again in a moment.",
    "record_damaged": "This shoot's reels can't be read, and there is no earlier save to put back. Nothing was changed. Tell the Assistant.",
    "put_back": "The newest save of this shoot's reels couldn't be read, so I put it back from the last good save. Have a look that everything is how you left it.",
    "reels_most": reels.TOO_MANY,
    "too_many": f"A reel holds up to {MAX_PICKS} photos. Take one out first.",
    "newer": arrange.NEWER,
    "back_home": "Back to home",
    "retry": "Not saved yet. Trying again...",
    "cant_reach": arrange.CANT_REACH,
    "photos_changed": arrange.PHOTOS_CHANGED,
    "reload": "Reload",
    "getting_ready": "Getting this photo ready...",
    "cant_read": "Can't read this photo right now",
    "behind": "",
    "already_making": "Your reel is already being made. One moment.",
    "interrupted": "Making your reel stopped before it finished. Nothing was made. Press Make my reel again.",
    "made_not_noted": "It's in CapCut as {project}, but I couldn't note it on this page. Don't make it again: open CapCut to see it.",
    "interrupted_made": "Making your reel stopped right at the end. It's in CapCut as {project}, but I didn't get to note it here. Open CapCut to see it.",
    "waiting": "CapCut was open, so your reel is waiting to go into its list. {Quit} CapCut, then press Open CapCut and it will be added at the top of your projects.",
    "not_listed": "Open CapCut. If your reel isn't at the top of your projects, {quit} CapCut and open it again.",
    "trim_pc": "On a PC, open it in the Photos app and choose Trim.",
    "trim_stuck": "This video can't be played here. You can still trim it with the timeline.",
    "trim_no_stills_pc": "The timeline has no pictures along it on this PC yet. The handles, the arrows and the times work the same.",
    "trim_length": "A clip is at least 1 second long.",
    "editor_no_stills_pc": "The timeline has no pictures along it on this PC yet. The trim, its ends and the times work the same.",
    "coming_small": "still copying in",
    "song_remove_soon": "Remove this song isn't finished yet, so nothing was moved. For now, drag the song out of the shoot's Music folder in Finder yourself.",
    "coming": "{name} is still being copied into your Footage folder. It shows up here when it's done.",
    "song_in_photos_stays": "That one's in your Photos folder, so it stays. Take it out of that folder yourself if you'd like it off the list.",
    "song_part_moved": "Already in the Trash: {names}.",
    "song_start_past": "That part of the song is past its end. Pick another part.",
    "video_making": "Your video is already being saved. One moment.",
    "video_interrupted": "Saving your video stopped before it finished. Nothing was saved. Press Save my video again.",
    "video_too_long": "Saving your video took too long and was stopped. Nothing was saved. Try again, or press Make this one in CapCut.",
    "video_already": "This one is already saved as \"{file}\", in this shoot's Reels folder. I didn't make it again.",
    "video_unsure": "Saving your video stopped right at the end, and I can't tell whether it was finished. Look for \"{file}\" in this shoot's Reels folder before you save it again.",
    "video_broll_only": "Save my video is for a B-roll reel. For this kind, press Make this one in CapCut.",
    "video_name_taken": "A file with that name appeared in the Reels folder just now, so the video was saved under the next number.",
    "video_many": "This shoot's Reels folder already holds {n} B-roll videos. Tidy it, then save again.",
    "reels_open": "Your Reels folder is open in Finder.",
    "cant_open_reels": "I couldn't open the Reels folder. It's inside this shoot's post kit folder.",
}

def _behind():
    try:
        import finder
        return finder.behind_words()
    except Exception:
        return f", behind this window. Click {this_computer.FILES_APP} in {this_computer.APP_BAR} to see it."


OUR_WORDS["behind"] = _behind()

KP_WORDS = {
    "foot_say_html": "Press <b>Add my footage</b> and choose your behind-the-scenes videos. They stay where they are, and they show up here.",
    "add_footage": "This post kit uses your videos where they are, so it has no Footage folder. Press Add my footage to choose more.",
    "add_photos": "This post kit uses your photos where they are, so it has no Photos folder. Press + Add photos to choose more.",
}


def _capcut_words(key):
    try:
        quit_ = _reel_module("capcut").QUIT
    except Exception:
        quit_ = "close" if this_computer.WINDOWS else "quit"
    return OUR_WORDS[key].replace("{Quit}", quit_.capitalize()).replace("{quit}", quit_)


def pc_words(s):
    return s.replace("Finder", this_computer.FILES_APP) if this_computer.WINDOWS else s


def trash_words(s):
    if not this_computer.WINDOWS:
        return s
    s = s.replace("open the Trash in Finder and choose Put Back", this_computer.TRASH_BACK)
    return pc_words(s.replace("the Trash", this_computer.TRASH_WORD))


CANT_FIND = WORDS["reach"]
NOT_YET = "This part isn't ready yet."
NOT_UNDERSTOOD = arrange.NOT_UNDERSTOOD

_LOCK = threading.RLock()


def say(msg):
    arrange.say(msg)


def short_name(name):
    return re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", name) or name


def record_path(kit):
    return kit / ".kit" / RECORD


def prev_path(kit):
    return kit / ".kit" / PREV


def lock_path(kit):
    return kit / ".kit" / LOCK


def load(kit):
    try:
        d = json.loads(record_path(kit).read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return d
    except (OSError, ValueError):
        pass
    return {"v": 1}


class RecordUnreadable(Exception):
    damaged = False

    def __init__(self, name="", damaged=False):
        super().__init__(name)
        self.damaged = bool(damaged)

    @property
    def words(self):
        return OUR_WORDS["record_damaged" if self.damaged else "record_unreadable"]


STRICT_WAIT = 0.3
PUT_BACK = "reel-page.put-back.json"
_PUT_BACK_NOW = []


def _strict(kit):
    p = record_path(kit)
    state, obj = record_file.look(p, wait=STRICT_WAIT)
    if state == "ok":
        return obj, "ok"
    if state == "missing":
        return {"v": 1}, "missing"
    if state == "damaged":
        pstate, prev = record_file.look(prev_path(kit), wait=0.0)
        if pstate == "ok":
            try:
                rev = int(prev.get("rev") or 0)
            except (TypeError, ValueError):
                rev = 0
            prev["rev"] = rev + 2
            prev.pop("from", None)
            return prev, "prev"
        raise RecordUnreadable(str(p.name), damaged=True)
    raise RecordUnreadable(str(p.name))


def load_strict(kit):
    return _strict(kit)[0]


def put_back_path(kit):
    return kit / ".kit" / PUT_BACK


def _put_back(kit, rec):
    try:
        save(kit, rec)
    except OSError:
        raise RecordUnreadable(RECORD)
    _PUT_BACK_NOW.append(kit.name)
    arrange.log(f"reel page: {kit.name}: the reel record was damaged and was put back from its earlier copy")
    try:
        record_file.write_whole(put_back_path(kit), {"when": time.time(), "said": False}, patient=False)
    except (OSError, ValueError, TypeError):
        pass


def put_back_words(kit):
    try:
        state, note = record_file.look(put_back_path(kit), wait=0.0)
    except (OSError, ValueError):
        return None
    return OUR_WORDS["put_back"] if state == "ok" and note.get("said") is not True else None


def _put_back_seen(kit):
    try:
        state, note = record_file.look(put_back_path(kit), wait=0.0)
        if state == "ok" and note.get("said") is not True:
            record_file.write_whole(put_back_path(kit), dict(note, said=True), patient=False)
    except (OSError, ValueError, TypeError):
        pass


def readable(kit):
    p = record_path(kit)
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    try:
        return isinstance(json.loads(raw.decode("utf-8")), dict)
    except (ValueError, UnicodeDecodeError):
        return False


def _write_bytes_whole(path, data):
    arrange.make_folder(path.parent)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_bytes(data)
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _damaged_kept(p, data):
    for n in _listing(p.parent):
        if n.startswith("reel-page.damaged-") and n.endswith(".json"):
            try:
                f = p.with_name(n)
                if f.stat().st_size == len(data) and f.read_bytes() == data:
                    return True
            except OSError:
                continue
    return False


def save(kit, rec):
    rec["v"] = 1
    p = record_path(kit)
    try:
        before = p.read_bytes()
    except FileNotFoundError:
        before = None
    except OSError:
        raise RecordUnreadable(str(p.name))
    if before is not None:
        try:
            good = isinstance(json.loads(before.decode("utf-8")), dict)
        except (ValueError, UnicodeDecodeError):
            good = False
        if not good:
            arrange.make_folder(p.parent)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            for i in () if _damaged_kept(p, before) else range(1, 1000):
                aside = p.with_name("reel-page.damaged-%s%s.json" % (stamp, "" if i == 1 else "-%d" % i))
                if not aside.exists():
                    _write_bytes_whole(aside, before)
                    break
        else:
            _write_bytes_whole(prev_path(kit), before)
    arrange.write_whole(p, rec)


def claude_order(kit, rec_kit=None, on_sheet=None):
    rec_kit = rec_kit if rec_kit is not None else kit_mod.load_rec(kit)
    nums, marks = arrange.kit_pick(rec_kit, "reel")
    out = []
    for n, m in zip(nums, marks):
        if on_sheet is None or n in on_sheet:
            out.append({"n": n, "h": m})
    return out


def _clean_order(lst, on_sheet=None):
    out, seen = [], set()
    for x in lst if isinstance(lst, list) else []:
        if isinstance(x, dict) and type(x.get("n")) is int and x["n"] not in seen and (on_sheet is None or x["n"] in on_sheet):
            seen.add(x["n"])
            out.append({"n": x["n"], "h": x.get("h") if x.get("h") in ("+", "-") else ""})
    return out


def _lines_as_orders(got, on_sheet=None):
    out = []
    for text in got if isinstance(got, list) else []:
        if not isinstance(text, str):
            continue
        one = [{"n": int(n), "h": m} for n, m in re.findall(r"(\d+)([+-]?)", text)]
        if on_sheet is not None:
            one = [x for x in one if x["n"] in on_sheet]
        if one:
            out.append(one)
    return out


def assistant_pick(kit, rec, rec_kit=None, on_sheet=None):
    if reels.current(rec, REEL_FIRST) == reels.FIRST_ID:
        return claude_order(kit, rec_kit, on_sheet)
    return _clean_order(rec.get("claude"), on_sheet)


def assistant_earlier(rec, rec_kit, on_sheet=None):
    first = reels.current(rec, REEL_FIRST) == reels.FIRST_ID
    if (rec_kit or {}).get(kit_mod.MARKS_THEIRS) if first else rec.get("claude_marks_theirs"):
        return []
    return earlier_orders(rec_kit, on_sheet) if first else _lines_as_orders(rec.get("claude_earlier"), on_sheet)


def assistants_orders(kit, vid, rec=None, rec_kit=None):
    rec = rec if rec is not None else as_reel(load(kit), vid)
    rec_kit = rec_kit if rec_kit is not None else kit_mod.load_rec(kit)
    if (rec_kit or {}).get(kit_mod.MARKS_THEIRS) if vid == reels.FIRST_ID else rec.get("claude_marks_theirs"):
        return []
    got = earlier_orders(rec_kit) if vid == reels.FIRST_ID else _lines_as_orders(rec.get("claude_earlier"))
    now = claude_order(kit, rec_kit) if vid == reels.FIRST_ID else _clean_order(rec.get("claude"))
    return got + ([now] if now else [])


def with_their_marks(kit, text):
    rec_kit = kit_mod.load_rec(kit)
    saved = as_reel(load(kit), reels.FIRST_ID).get("saved")
    if not (rec_kit or {}).get(kit_mod.MARKS_THEIRS) or isinstance(saved, dict) and isinstance(saved.get("picks"), list):
        return text
    nums, marks = kit_mod.parse_reel(text)
    had = {x["n"]: x["h"] for x in claude_order(kit, rec_kit)}
    return ",".join(f"{n}{marks.get(str(n)) or had.get(n, '')}" for n in nums) or text


def _order_text(lst):
    return ",".join(f"{x['n']}{x.get('h') or ''}" for x in lst or [])


def _pick_into_layout(layout, nums):
    todo, out = ["p:%d" % n for n in nums], []
    for x in layout:
        if not (isinstance(x, str) and x.startswith("p:")):
            out.append(x)
        elif todo:
            out.append(todo.pop(0))
    return out + todo


MINE_BEFORE_KEPT = 5


def to_assistant_pick(saved, order, earlier=None):
    order = [{"n": x["n"], "h": x.get("h") or ""} for x in order or [] if isinstance(x, dict) and type(x.get("n")) is int]
    if not order:
        return False
    before = copy.deepcopy(saved)
    back = any(x["h"] for x in order) and any(_marked(order) == _marked(x) for x in (saved.get("mine_before") if isinstance(saved.get("mine_before"), list) else []) if isinstance(x, list))
    if saved.get("mine") and saved.get("picks"):
        saved["mine_picks"] = copy.deepcopy(saved["picks"])
        kept = [x for x in (saved.get("mine_before") if isinstance(saved.get("mine_before"), list) else []) if x != saved["picks"]]
        saved["mine_before"] = (kept + [copy.deepcopy(saved["picks"])])[-MINE_BEFORE_KEPT:]
    page = [x for x in (saved.get("picks") if isinstance(saved.get("picks"), list) else []) if isinstance(x, dict)]
    given = {m for e in earlier or [] for m in _marked(e) if m[1]}
    theirs = {n: h for n, h in _marked(page) if h and (n, h) not in given} if earlier is not None and not back else {}
    saved["mine"] = False
    saved["picks"] = [{"n": x["n"], "h": x["h"] or theirs.get(x["n"], "")} for x in order]
    if isinstance(saved.get("layout"), list) and saved["layout"]:
        saved["layout"] = _pick_into_layout(saved["layout"], [x["n"] for x in order])
    if saved != before:
        saved["updated"] = time.time()
        return True
    return False


def assistant_picked(kit, vid, before=()):
    st = state(kit, vid)
    claude = [{"n": x["n"], "h": x.get("h") or ""} for x in (st or {}).get("claude") or []]
    if not claude or not isinstance(st.get("saved"), dict):
        return False
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if not rows:
            return False
        with reels.turned(rec, vid, REEL_LIVE, REEL_FIRST):
            sv = rec.get("saved") if isinstance(rec.get("saved"), dict) else {}
            changed = to_assistant_pick(sv, claude, before)
            if changed:
                rec["saved"] = sv
        if not changed:
            return False
        rec["rev"] = int(rec.get("rev") or 0) + 1
        rec.pop("from", None)
        _stamp_names(rec, rows, stamp)
        save(kit, rec)
        return True


def set_assistant_pick(kit, vid, text):
    nums, marks = kit_mod.parse_reel(text)
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if not rows:
            raise ValueError("couldn't read this shoot's numbered list")
        on_sheet = {x["n"] for x in rows}
        bad = [n for n in nums if n not in on_sheet]
        if bad:
            raise ValueError(f"no photo numbered {bad[0]} on the sheet.")
        if len(set(nums)) != len(nums):
            raise ValueError("a photo is in that pick twice.")
        if len(nums) > MAX_PICKS:
            raise ValueError(OUR_WORDS["too_many"])
        if vid == reels.FIRST_ID or vid not in {v["id"] for v in reels.listed(rec, REEL_FIRST)}:
            raise ValueError(reels.GONE)
        name = reels.name_of(rec, vid, REEL_FIRST)
        new = [{"n": n, "h": marks.get(str(n), "")} for n in nums]
        try:
            with reels.turned(rec, vid, REEL_LIVE, REEL_FIRST):
                old = _clean_order(rec.get("claude"))
                sv = rec.get("saved") if isinstance(rec.get("saved"), dict) else {}
                before = assistants_orders(kit, vid, rec, {})
                chose = to_assistant_pick(sv, new, before)
                if chose:
                    rec["saved"] = sv
                word = kit_mod.theirs_from_now(rec.get("claude_marks_theirs"), marks, any(x["h"] for x in old), rec.get("claude_earlier"))
                if old == new and not chose and not (word and marks):
                    return len(new), name
                if old and old != new:
                    line = _order_text(old)
                    kept = [t for t in (rec.get("claude_earlier") if isinstance(rec.get("claude_earlier"), list) else [])
                            if isinstance(t, str) and t != line]
                    rec["claude_earlier"] = (kept + [line])[-CLAUDE_EARLIER_KEPT:]
                rec["claude"] = new
                if word:
                    rec["claude_marks_theirs"] = True
                rec["claude_at"] = time.time()
        except reels.Wrong as e:
            raise ValueError(str(e))
        rec["rev"] = int(rec.get("rev") or 0) + 1
        rec.pop("from", None)
        _stamp_names(rec, rows, stamp)
        save(kit, rec)
        return len(new), name


def earlier_orders(rec_kit, on_sheet=None):
    out = []
    got = (rec_kit or {}).get("reel_earlier")
    for text in got if isinstance(got, list) else []:
        if not isinstance(text, str):
            continue
        one = [{"n": int(n), "h": m} for n, m in re.findall(r"(\d+)([+-]?)", text)]
        if on_sheet is not None:
            one = [x for x in one if x["n"] in on_sheet]
        if one:
            out.append(one)
    return out


def _numbers_in(saved, rec=None):
    out = set()
    for key in ("claude",):
        for x in (rec or {}).get(key) or []:
            if isinstance(x, dict) and type(x.get("n")) is int:
                out.add(x["n"])
    for text in (rec or {}).get("claude_earlier") or []:
        if isinstance(text, str):
            out.update(int(n) for n in re.findall(r"(\d+)[+-]?", text))
    for key in ("picks", "mine_picks"):
        for x in (saved or {}).get(key) or []:
            if isinstance(x, dict) and type(x.get("n")) is int:
                out.add(x["n"])
    for one in (saved or {}).get("mine_before") if isinstance((saved or {}).get("mine_before"), list) else []:
        out.update(x["n"] for x in _clean_order(one))
    for x in (rec or {}).get("claude_bts") or []:
        if isinstance(x, dict) and type(x.get("n")) is int:
            out.add(x["n"])
    for m in (rec or {}).get("moments") or []:
        if isinstance(m, dict) and type(m.get("photo")) is int:
            out.add(m["photo"])
    return out


def _refind(lst, old_names, n_of):
    if not isinstance(lst, list):
        return lst
    out, seen = [], set()
    for x in lst:
        if not isinstance(x, dict):
            continue
        nm = old_names.get(str(x.get("n")))
        n = n_of.get(nm) if nm else None
        if n is None or n in seen:
            continue
        seen.add(n)
        out.append({"n": n, "h": x.get("h") if x.get("h") in ("+", "-") else ""})
    return out


def has_list(kit, rows=None):
    rows = arrange.sheet_rows(kit) if rows is None else rows
    if rows:
        return True
    if not (is_vault_kit(kit) or is_single_kit(kit)):
        return False
    try:
        d = json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and isinstance(d.get("photos"), list)


def sync(kit):
    rec, how = _strict(kit)
    if how == "prev":
        _put_back(kit, rec)
    rows = arrange.sheet_rows(kit)
    stamp = arrange.sheet_stamp(kit)
    if not has_list(kit, rows) or not stamp:
        return rec, [], ""
    if rec.get("stamp") and rec.get("stamp") != stamp and (isinstance(rec.get("saved"), dict) or reels.several(rec)):
        n_of = {}
        for x in rows:
            n_of.setdefault(arrange.photo_key(x), x["n"])
        old = rec.get("names") or {}
        for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
            s = d.get("saved")
            for key in ("picks", "mine_picks"):
                if isinstance(s, dict) and isinstance(s.get(key), list):
                    s[key] = _refind(s[key], old, n_of)
            if isinstance(s, dict) and isinstance(s.get("mine_before"), list):
                s["mine_before"] = [x for x in (_refind(x, old, n_of) for x in s["mine_before"] if isinstance(x, list)) if x]
            for key in ("claude_bts", "claude"):
                if isinstance(d.get(key), list):
                    d[key] = _refind(d[key], old, n_of)
            if isinstance(d.get("claude_earlier"), list):
                d["claude_earlier"] = [t for t in (_order_text(_refind(one, old, n_of)) for one in _lines_as_orders(d["claude_earlier"])) if t]
            for m in d.get("moments") or []:
                if isinstance(m, dict) and type(m.get("photo")) is int:
                    nm = old.get(str(m["photo"]))
                    m["photo"] = n_of.get(nm) if nm else None
        _stamp_names(rec, rows, stamp)
        rec["rev"] = int(rec.get("rev") or 0) + 1
        rec.pop("from", None)
        save(kit, rec)
    return rec, rows, stamp


def _names(saved, name_of, rec=None):
    return {str(n): name_of[n] for n in sorted(_numbers_in(saved, rec)) if n in name_of}


def _stamp_names(rec, rows, stamp):
    name_of = {x["n"]: arrange.photo_key(x) for x in rows}
    names = {}
    for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
        names.update(_names(d.get("saved") if isinstance(d.get("saved"), dict) else {}, name_of, d))
    rec["names"] = {k: names[k] for k in sorted(names, key=int)}
    rec["stamp"] = stamp


def reel_kind(saved):
    saved = saved if isinstance(saved, dict) else {}
    k = saved.get("kind")
    if k in KINDS:
        return k
    if saved.get("footage") is True:
        return "bts"
    if saved.get("footage") is False:
        return "photos"
    return None


def kinds_of(rec):
    return {vid: reel_kind(d.get("saved")) for vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST)}


def as_reel(rec, vid):
    if vid is None or vid == reels.current(rec, REEL_FIRST):
        return rec
    rec = copy.deepcopy(rec)
    reels.switch(rec, vid, REEL_LIVE, REEL_FIRST)
    return rec


def chat_words(kit, e):
    line = e.words
    if e.damaged:
        line += (f" (The file is damaged and there is no earlier save beside it. With their yes, "
                 f"`reel_page.py set-aside \"{kit.name}\"` keeps the damaged file aside and starts this shoot's reel page afresh.)")
    return line


def which_reel(kit, words):
    try:
        rec = load_strict(kit)
    except RecordUnreadable as e:
        return None, chat_words(kit, e)
    if not words:
        return reels.current(rec, REEL_FIRST), None
    return reels.find(rec, words, REEL_FIRST)


def reel_names(kit):
    try:
        rec = load_strict(kit)
    except RecordUnreadable:
        rec = load(kit)
    return reels.listed(rec, REEL_FIRST), reels.current(rec, REEL_FIRST)


def found_moments(rec):
    got = rec.get("moments_found")
    if isinstance(got, list) and got:
        return [m for m in got if isinstance(m, dict)]
    seen, out = set(), []
    for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
        for m in moments_of(d):
            if m.get("by") != "you" and m["id"] not in seen:
                seen.add(m["id"])
                out.append(m)
    return out


def _same_clip(a, b):
    if a["id"] == b["id"]:
        return True
    if a["video"] != b["video"]:
        return False
    s, e = max(float(a["start"]), float(b["start"])), min(float(a["end"]), float(b["end"]))
    return e - s >= (0.8 if "you" in (a.get("by"), b.get("by")) else 0.45) * max(float(a["end"]) - float(a["start"]), float(b["end"]) - float(b["start"]))


def _hold_clips(d, have):
    sv = d.get("saved") if isinstance(d.get("saved"), dict) else None
    if sv is None or sv.get("footage") is not True:
        return
    style, sel = style_of(sv), sv.get("sel") if isinstance(sv.get("sel"), dict) else {}
    if not isinstance(sel.get(style), list):
        d["saved"] = dict(sv, sel=dict(sel, **{style: default_sel(style, have)}))


def share_clips(rec, only=None, but=None):
    all_ = []
    for m in only if only is not None else [m for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST) for m in moments_of(d)]:
        if not any(_same_clip(m, x) for x in all_):
            all_.append(m)
    for vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
        if vid == but or not isinstance(d, dict):
            continue
        have = moments_of(d)
        new = [copy.deepcopy(m) for m in all_ if not any(_same_clip(m, x) for x in have)]
        if new:
            _hold_clips(d, have)
            d["moments"] = (d.get("moments") if isinstance(d.get("moments"), list) else []) + new
    rec["clips_shared"] = 1


def shares(kit):
    return not is_vault_kit(kit) and not _standing(kit.name)


def share_once(kit):
    rec = load(kit)
    if rec.get("clips_shared") or not shares(kit) or not any(moments_of(d) for _v, d in reels.each(rec, REEL_LIVE, REEL_FIRST)):
        return
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if stamp and not rec.get("clips_shared") and readable(kit):
            share_clips(rec)
            save(kit, rec)


def _uses(d, mid, by_default=True):
    sv = d.get("saved") if isinstance(d.get("saved"), dict) else {}
    sel = sv.get("sel") if isinstance(sv.get("sel"), dict) else {}
    if any(isinstance(ids, list) and mid in ids for ids in sel.values()) or "c:" + mid in (sv.get("layout") if isinstance(sv.get("layout"), list) else []):
        return True
    return by_default and sv.get("footage") is True and mid in chosen_clips(sv, moments_of(d))


def reel_fresh(rec):
    ms = []
    if rec.get("clips_shared"):
        all_ = []
        for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
            all_ += [m for m in moments_of(d) if not any(_same_clip(m, x) for x in all_)]
    else:
        all_ = found_moments(rec)
    for m in copy.deepcopy(all_):
        m["keep"] = True
        m.pop("set", None)
        ms.append(m)
    return {"moments": ms,
            "saved": {"picks": [], "mine": True, "mine_picks": [], "song": None, "vibe": "beat", "footage": None,
                      "style": "first", "ask": "", "feel": "", "sel": {}, "updated": time.time()}}


def start_as(saved, kind):
    saved["kind"] = kind
    saved["footage"] = kind != "photos"
    if kind == "broll":
        saved["style"] = BROLL_STYLE
    elif saved.get("style") == BROLL_STYLE:
        saved["style"] = "first"


def _standing(kit_name):
    try:
        import single_posts
        return single_posts.is_standing_name(kit_name)
    except (Exception, SystemExit):
        return False


def version_route(body):
    if isinstance(body, dict) and _standing(body.get("kit")):
        import single_posts
        return _bad(single_posts.OUR_WORDS["one_piece"], 409)
    return version_from_page(body)


def version_from_page(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    ask = {k: v for k, v in body.items() if k != "kit"}
    kind = ask.pop("kind", None)
    if kind is not None and (kind not in KINDS or ask.get("op") != "new"):
        return _bad()
    with arrange.locked(lock_path(kit)):
        if not readable(kit):
            return _bad(OUR_WORDS["record_unreadable"], 409)
        rec, rows, stamp = sync(kit)
        if not stamp:
            return _bad(kit_ready.words(kit), 404)
        try:
            changed = reels.op(rec, ask, REEL_LIVE, reel_fresh, REEL_FIRST, REEL_WORD)
        except reels.Wrong as e:
            return _bad(str(e) or NOT_UNDERSTOOD)
        if changed and kind and isinstance(rec.get("saved"), dict):
            start_as(rec["saved"], kind)
        if changed:
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            _stamp_names(rec, rows, stamp)
            save(kit, rec)
        out = {"ok": True, "rev": int(rec.get("rev") or 0), "kind": reel_kind(rec.get("saved"))}
        out.update(reels.info(rec, REEL_FIRST))
        out["versions"] = _showing(kit, out["versions"], out["current"])
    return 200, out


def _showing(kit, versions, current):
    try:
        import kit_covers
        gone = kit_covers.away(kit)["reel"]
    except (Exception, SystemExit):
        gone = set()
    return [v for v in versions if v["id"] not in gone or v["id"] == current]


def listed_reels(kit):
    rec = load(kit)
    return reels.listed(rec, REEL_FIRST), reels.current(rec, REEL_FIRST)


OPEN_BROUGHT = True
BROUGHT_MARK = "brought_from"
BROUGHT_OPENED = "brought_opened"


def _holds_nothing(rec, vid, rec_kit):
    import bring_older
    found = {m.get("id") for m in (rec.get("moments_found") if isinstance(rec.get("moments_found"), list) else [])
             if isinstance(m, dict) and isinstance(m.get("id"), str)}
    if not bring_older.reel_blank(reels.data_of(rec, vid, REEL_LIVE, REEL_FIRST), found):
        return False
    if vid == reels.FIRST_ID and arrange.kit_pick(rec_kit, "reel")[0]:
        return False
    return True


def open_brought(kit):
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if not stamp or rec.get(BROUGHT_OPENED):
            return None
        marks = rec.get(BROUGHT_MARK)
        if not isinstance(marks, dict) or not marks or not reels.several(rec):
            return None
        cur = reels.current(rec, REEL_FIRST)
        if cur in marks:
            return None
        rec_kit = kit_mod.load_rec(kit)
        if not _holds_nothing(rec, cur, rec_kit):
            return None
        to = next((v["id"] for v in reels.listed(rec, REEL_FIRST)
                   if v["id"] != cur and isinstance(marks.get(v["id"]), dict) and not _holds_nothing(rec, v["id"], rec_kit)), None)
        if to is None:
            return None
        reels.switch(rec, to, REEL_LIVE, REEL_FIRST)
        rec[BROUGHT_OPENED] = {"from": cur, "to": to, "when": time.strftime("%Y-%m-%d %H:%M:%S")}
        rec["rev"] = int(rec.get("rev") or 0) + 1
        rec.pop("from", None)
        _stamp_names(rec, rows, stamp)
        save(kit, rec)
        return to


def _pts_for_page(kit):
    try:
        import kit_points
        pts = kit_points.status(kit) if is_pointing(kit) else None
        return {"pts": pts} if pts else {}
    except (Exception, SystemExit):
        return {}


def state(kit, reel=None):
    _settle_video(kit)
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
    if not stamp:
        return None
    open_reel = reels.current(rec, REEL_FIRST)
    whole = rec
    rec = as_reel(rec, reel)
    rec_kit = kit_mod.load_rec(kit)
    photos, made = arrange.page_photos(kit, rec_kit, rows)
    on_sheet = {x["n"] for x in rows}
    saved = rec.get("saved") if isinstance(rec.get("saved"), dict) else None
    kinds = kinds_of(rec)
    own = single_scope(kit, reel or open_reel, rec_kit)
    if own is not None:
        photos = [x for x in photos if x["n"] in own["photos"]]
    said = put_back_words(kit)
    return {
        **_pts_for_page(kit),
        "ok": True,
        "short": look.kit_shown(kit.name),
        "kit_page": kit_mod.rec_path(kit).is_file(),
        "stamp": stamp, "rev": int(rec.get("rev") or 0), "total": len(rows),
        "photos": photos, "previews": {"made": made, "of": len(rows)},
        "claude": assistant_pick(kit, rec, rec_kit, on_sheet),
        "claude_earlier": assistant_earlier(rec, rec_kit, on_sheet),
        "saved": _for_page(saved, on_sheet),
        "max": MAX_PICKS,
        "songs": songs_for_page(kit, rec_kit),
        "music": music_dir(kit).is_dir() and music_ok(kit),
        "job": job_for_page(kit),
        "moments": moments_for_page(kit, rec, on_sheet),
        "claude_bts": _bts_of(rec, on_sheet),
        "versions": [dict(v, kind=kinds.get(v["id"])) for v in _showing(kit, reels.listed(rec, REEL_FIRST), reels.current(rec, REEL_FIRST))],
        "current": reels.current(rec, REEL_FIRST), "on_page": open_reel,
        "kind": reel_kind(saved),
        "editing": reel_simple.editing(kit, reel or open_reel),
        "made": {k: bool(v) for k, v in made_projects(whole, rec_kit).items()},
        "queue": queue_for_page(kit, whole),
        **({"put_back": said} if said else {}),
    }


def single_scope(kit, reel=None, rec_kit=None):
    try:
        if not (rec_kit if rec_kit is not None else kit_mod.load_rec(kit)).get("singles") is True:
            return None
        import single_posts
        return single_posts.scope(kit, "reel", reel or reels.current(load(kit), REEL_FIRST))
    except (Exception, SystemExit):
        return None


def _for_page(saved, on_sheet):
    if not saved:
        return None
    out = {k: saved.get(k) for k in SAVE_FIELDS if k in saved}
    if "mix" in out:
        out["mix"] = settled(out)
        if out["mix"] is None:
            del out["mix"]
    for key in ("picks", "mine_picks"):
        if isinstance(out.get(key), list):
            out[key] = [x for x in out[key] if x.get("n") in on_sheet]
    return out


def _marked(order):
    return [(x.get("n"), x.get("h") or "") for x in order or []]


def _order_used(saved, claude, earlier=()):
    saved = saved or {}
    if saved.get("mine") or (not claude and saved.get("picks")):
        return list(saved.get("picks") or [])
    if isinstance(saved.get("picks"), list) and [x["n"] for x in saved["picks"]] == [x["n"] for x in claude]:
        if _marked(saved["picks"]) != _marked(claude) and any(_marked(saved["picks"]) == _marked(e) for e in earlier or ()):
            return list(claude)
        return list(saved["picks"])
    return list(claude)


def current_picks(kit, reel=None):
    st = state(kit, reel)
    if st is None:
        return ""
    return ",".join(f"{x['n']}{x.get('h') or ''}" for x in _order_used(st["saved"], st["claude"], st.get("claude_earlier")))


def order_for_kit_page(kit, rows=None, rec_kit=None, reel=None, rec=None):
    rows = arrange.sheet_rows(kit) if rows is None else rows
    if not rows:
        return []
    rec = load(kit) if rec is None else rec
    if reel is not None:
        if reel not in {v["id"] for v in reels.listed(rec, REEL_FIRST)}:
            return []
        rec = as_reel(rec, reel)
    saved = rec.get("saved") if isinstance(rec.get("saved"), dict) else None
    stamp = arrange.sheet_stamp(kit)
    if rec.get("stamp") and stamp and rec.get("stamp") != stamp:
        n_of = {}
        for x in rows:
            n_of.setdefault(arrange.photo_key(x), x["n"])
        if saved:
            saved = dict(saved)
            for key in ("picks", "mine_picks"):
                if isinstance(saved.get(key), list):
                    saved[key] = _refind(saved[key], rec.get("names") or {}, n_of)
        if isinstance(rec.get("claude"), list):
            rec = dict(rec, claude=_refind(rec["claude"], rec.get("names") or {}, n_of), claude_earlier=[])
    on_sheet = {x["n"] for x in rows}
    rec_kit = rec_kit if rec_kit is not None else kit_mod.load_rec(kit)
    return _order_used(_for_page(saved, on_sheet), assistant_pick(kit, rec, rec_kit, on_sheet), assistant_earlier(rec, rec_kit, on_sheet))


def _when_of(iso):
    try:
        return datetime.fromisoformat(str(iso)).timestamp()
    except (TypeError, ValueError):
        return 0.0


def made_projects(rec, rec_kit):
    rec_kit = rec_kit if isinstance(rec_kit, dict) else {}
    last, known = {}, set()
    for m in rec.get("made") or []:
        if not isinstance(m, dict):
            continue
        name = m.get("project") if isinstance(m.get("project"), str) and m.get("project") else None
        name = name or (m.get("video") if isinstance(m.get("video"), str) and m.get("video") else None)
        if name:
            last[made_for(m)] = m
            if m.get("project"):
                known.add(m["project"])
    chat = rec_kit.get("reel") if isinstance(rec_kit.get("reel"), dict) else {}
    chat_project = chat.get("project") if isinstance(chat.get("project"), str) and chat.get("project") else None
    out = {}
    for v in reels.listed(rec, REEL_FIRST):
        m = last.get(v["id"])
        project = (m.get("project") or m.get("video")) if m else None
        if v["id"] == reels.FIRST_ID and chat_project and chat_project not in known:
            try:
                page_when = float(m.get("when") or 0) if m else 0.0
            except (TypeError, ValueError):
                page_when = 0.0
            if not m or _when_of(chat.get("made")) > page_when + 1:
                project = chat_project
        out[v["id"]] = project
    return out


def queue_for_page(kit, rec):
    out = {"interval": True, "reels": {}, "url": "/calendar"}
    try:
        cal = kit_mod.kit_calendar(kit)
        for v in reels.listed(rec, REEL_FIRST):
            p = cal["reels"].get(v["id"])
            out["reels"][v["id"]] = ({"status": "posted" if p["stage"] == "posted" else "green", "date": p["date"]} if p
                                     else {"status": "", "date": ""})
    except Exception as e:
        arrange.log(f"reel page: the posting queue couldn't be read for the page: {e.__class__.__name__}: {str(e)[:160]}")
    return out


def newest_project(kit, rec_kit=None):
    got = _newest(kit, rec_kit, videos=False)
    return got["name"] if got else None


def newest_made(kit, rec_kit=None):
    return _newest(kit, rec_kit, videos=True)


def _newest(kit, rec_kit, videos):
    rec_kit = rec_kit if rec_kit is not None else kit_mod.load_rec(kit)
    rec_kit = rec_kit if isinstance(rec_kit, dict) else {}
    page = None
    for m in load(kit).get("made") or []:
        if not isinstance(m, dict):
            continue
        if isinstance(m.get("project"), str) and m["project"]:
            page = {"name": m["project"], "video": False, "when": m.get("when")}
        elif videos and isinstance(m.get("video"), str) and m["video"]:
            page = {"name": m["video"], "video": True, "when": m.get("when")}
    chat = rec_kit.get("reel") if isinstance(rec_kit.get("reel"), dict) else {}
    chat = {"name": chat["project"], "video": False} if isinstance(chat.get("project"), str) and chat["project"] else None
    if not chat:
        return {"name": page["name"], "video": page["video"]} if page else None
    if not page:
        return chat
    try:
        page_when = float(page.get("when") or 0)
    except (TypeError, ValueError):
        page_when = 0.0
    return chat if _when_of((rec_kit.get("reel") or {}).get("made")) > page_when + 1 else {"name": page["name"], "video": page["video"]}


def reels_for_kit(kit, rows=None, rec_kit=None):
    rows = arrange.sheet_rows(kit) if rows is None else rows
    rec = load(kit)
    try:
        rec_kit = rec_kit if rec_kit is not None else kit_mod.load_rec(kit)
    except (OSError, ValueError):
        rec_kit = {}
    if not isinstance(rec_kit, dict):
        rec_kit = {}
    projects = made_projects(rec, rec_kit)
    videos = made_videos(rec)
    kinds = kinds_of(rec)
    out = []
    for v in reels.listed(rec, REEL_FIRST):
        project = projects.get(v["id"])
        try:
            order = order_for_kit_page(kit, rows, rec_kit, reel=v["id"], rec=rec) if rows else []
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            order = []
        out.append({"id": v["id"], "name": v["name"], "made": bool(project), "project": project,
                    "kind": kinds.get(v["id"]),
                    "video": videos.get(v["id"]),
                    "order": [{"n": x["n"], "h": x.get("h") or ""} for x in order][:40]})
    return out


class Refused(Exception):
    pass


def _picks(v, on_sheet):
    if not isinstance(v, list):
        raise Refused("picks")
    out, seen = [], set()
    for x in v:
        if not isinstance(x, dict) or set(x) - {"n", "h"}:
            raise Refused("picks")
        n, h = x.get("n"), x.get("h", "")
        if type(n) is not int or n not in on_sheet or n in seen or h not in ("", "+", "-") or not isinstance(h, str):
            raise Refused("picks")
        seen.add(n)
        out.append({"n": n, "h": h})
    return out


def _text(v, cap):
    if not isinstance(v, str) or len(v) > cap or "\x00" in v:
        raise Refused("text")
    return re.sub("[\ud800-\udfff]", "", v)


def _song(v, kit):
    if v is None or v == "":
        return v
    if isinstance(v, str) and SONG_ID.fullmatch(v) and v in song_ids(kit):
        return v
    raise Refused("song")


def _reel_module(name):
    d = str(kit_mod.REEL_PY.parent)
    if d not in sys.path:
        sys.path.append(d)
    saved = list(sys.path)
    try:
        return __import__(name)
    finally:
        sys.path[:] = saved + [x for x in sys.path if x not in saved]


def default_vibe():
    try:
        v = _reel_module("timing").DEFAULT_PACE
        return v if v in VIBES else "beat"
    except Exception:
        return "beat"


def music_dir(kit):
    return kit / "Music"


def music_ok(kit):
    d = music_dir(kit)
    try:
        if not os.path.lexists(d):
            return True
        if d.is_symlink() or not d.is_dir():
            return False
        return Path(os.path.realpath(d)).parent == Path(os.path.realpath(kit))
    except OSError:
        return False


def _inside_content(path):
    try:
        import posts
        h = posts.home()
        if not h:
            return False
        content = Path(os.path.realpath(h / posts.CONTENT_NAME))
        return content in Path(os.path.realpath(path)).parents
    except Exception:
        return False


def song_id(where, name):
    return hashlib.sha1(("%s\0%s" % (where, arrange._nfc(name))).encode("utf-8")).hexdigest()[:12]


def _listing(folder):
    try:
        return [e for e in os.listdir(folder)]
    except OSError:
        return []


def list_songs(kit, rec=None):
    rec = rec if rec is not None else kit_mod.load_rec(kit)
    folders = [("Music", music_dir(kit) if music_ok(kit) else None), ("Photos", kit_mod.photos_dir(kit, rec))]
    folders = [(w, d) for w, d in folders if d is not None]
    if is_pointing(kit):
        folders = [x for x in folders if x[0] == "Music"]
    videos = {}
    for where, d in folders:
        videos[where] = {Path(f).stem.casefold() for f in _listing(d) if f.lower().endswith(VIDEO_EXTS) and not f.startswith(".")}
    outside = bool(folders) and not _inside_content(folders[-1][1])
    videos.setdefault("Music", set())
    out = []
    for where, d in folders:
        made_here = set(videos[where])
        if where == "Music" and outside and not SOUND_BESIDE_OUTSIDE:
            made_here |= videos.get("Photos", set())
        found = []
        for f in _listing(d):
            low = f.lower()
            if f.startswith(".") or not low.endswith(SONG_EXTS + VIDEO_EXTS):
                continue
            stem = Path(f).stem
            m = SOUND_NAME.fullmatch(stem)
            if low.endswith((".m4a", ".wav")) and m and m.group(1).casefold() in made_here:
                continue
            p = d / f
            try:
                if p.is_symlink() or not p.is_file():
                    continue
                when = p.stat().st_mtime
            except OSError:
                continue
            found.append((-when, f, {"id": song_id(where, f), "name": stem, "where": where,
                                     "kind": "video" if low.endswith(VIDEO_EXTS) else "audio", "path": p}))
        out += [x[2] for x in sorted(found, key=lambda x: (x[0], x[1]))]
    return out


TRIM_LEAST = 1.0
WAVE_BARS = 600


def trims_path(kit):
    return kit / ".kit" / "song-trims.json"


def _list_read(path, strict=False):
    try:
        d, _how = record_file.read(path, prev=True, prev_if_missing=False, wait=STRICT_WAIT)
    except record_file.Busy:
        if strict:
            raise
        return {}
    except record_file.Unreadable:
        return {}
    return d if isinstance(d, dict) else {}


def _list_save(path, d):
    record_file.write_whole(path, d, prev=True)


def load_trims(kit, strict=False):
    return _list_read(trims_path(kit), strict)


def _trim_facts(path):
    got = recording_print(path) if path is not None else None
    return {"size": got["size"], "time": got["time"], "head": got["head"]} if got else None


def _trim_is_of(t, path):
    if not isinstance(t, dict) or "size" not in t or not t.get("head") or path is None:
        return True
    now = recording_print(path, head=False)
    if now is None:
        return True
    if t.get("size") != now["size"]:
        return False
    if t.get("time") == now["time"]:
        return True
    full = recording_print(path)
    return full is None or full["head"] == t["head"]


def _trim_entry(kit, sid, s=None, trims=None):
    t = (trims if trims is not None else load_trims(kit)).get(sid)
    try:
        a, b = float(t["from"]), float(t["to"])
    except (TypeError, KeyError, ValueError):
        return None
    if not (0 <= a and b - a >= TRIM_LEAST):
        return None
    mark = ""
    if "size" in t and t.get("head"):
        s = s if s is not None else song_by_id(kit, sid)
        if s is not None and not _trim_is_of(t, s["path"]):
            return None
        mark = re.sub(r"[^0-9a-f]", "", str(t["head"]))[:8]
    return a, b, mark


def song_trim(kit, sid, s=None):
    e = _trim_entry(kit, sid, s)
    return (e[0], e[1]) if e else None


def save_trim(kit, sid, a=None, b=None):
    lock = kit / ".kit" / "song-trims.lock"
    facts = None
    if a is not None:
        s = song_by_id(kit, sid)
        facts = _trim_facts(s["path"]) if s is not None else None
    with arrange.locked(lock):
        d = load_trims(kit, strict=True)
        p = trims_path(kit)
        if a is None:
            d.pop(sid, None)
        else:
            d[sid] = {"from": round(float(a), 2), "to": round(float(b), 2), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            if facts:
                d[sid].update(facts)
        _list_save(p, d)


def _audio_of(kit, s, deadline=None):
    if s["kind"] == "video":
        return sound_for(kit, s, deadline)
    return s["path"], None


def trimmed_file(kit, sid, src, a, b, mark=""):
    import shutil
    import wave
    d = kit / ".kit" / "song-cuts"
    out = d / ("%s-%d-%d%s.m4a" % (sid, int(round(a * 100)), int(round(b * 100)), ("-" + mark) if mark else ""))
    try:
        if out.is_file() and out.stat().st_size > 2000:
            return out
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    tag = "%d-%d" % (os.getpid(), threading.get_ident())
    full, part, m4a = d / (".full-%s.wav" % tag), d / (".part-%s.wav" % tag), d / (".out-%s.m4a" % tag)
    try:
        if shutil.which("afconvert"):
            r = subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@44100", str(src), str(full)],
                               capture_output=True, timeout=120)
            if r.returncode != 0 or not full.is_file():
                raise OSError("the Mac couldn't read the song")
            with wave.open(str(full), "rb") as w:
                rate, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
                i0, i1 = max(0, int(a * rate)), min(n, int(b * rate))
                w.setpos(i0)
                frames = w.readframes(max(0, i1 - i0))
            with wave.open(str(part), "wb") as w:
                w.setnchannels(ch)
                w.setsampwidth(sw)
                w.setframerate(rate)
                w.writeframes(frames)
            r = subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", str(part), str(m4a)], capture_output=True, timeout=120)
            if r.returncode != 0:
                raise OSError("the Mac couldn't write the cut")
        else:
            exe = shutil.which("ffmpeg")
            if not exe:
                raise OSError("no way to cut a song on this computer")
            r = subprocess.run([exe, "-v", "error", "-n", "-ss", "%.3f" % a, "-to", "%.3f" % b, "-i", str(src), "-vn",
                                "-c:a", "aac", "-b:a", "192k", str(m4a)], capture_output=True, timeout=120)
            if r.returncode != 0:
                raise OSError("ffmpeg couldn't cut the song")
        if not m4a.is_file() or m4a.stat().st_size < 2000 or out.exists():
            raise OSError("the cut came out empty")
        os.replace(m4a, out)
        return out
    except (OSError, subprocess.SubprocessError, wave.Error, EOFError) as e:
        arrange.log(f"reel page: a trimmed song couldn't be made, so the whole song is used: {str(e)[:160]}")
        return None
    finally:
        for t in (full, part, m4a):
            try:
                if t.exists():
                    t.unlink()
            except OSError:
                pass


def song_for_reel(kit, sid, path):
    t = _trim_entry(kit, sid)
    if not t:
        return path
    return trimmed_file(kit, sid, path, t[0], t[1], t[2]) or path


BEATS_LEAST = 4


def song_beats_path(kit, sid):
    return kit / ".kit" / "song-beats" / (sid + ".json")


def _beats_files(kit, s):
    return [song_beats_path(kit, s["id"]), kit / ".kit" / "song-beats" / (Path(s["path"]).name + ".json")]


def song_beats(kit, s):
    for p in _beats_files(kit, s):
        d = _read_json(p)
        if not isinstance(d, dict) or not isinstance(d.get("time"), list) or not isinstance(d.get("value"), list) or len(d["time"]) != len(d["value"]):
            continue
        if isinstance(d.get("song"), dict) and not same_recording(d["song"], s["path"])[0]:
            continue
        return d
    return None


def keep_song_beats(kit, s, d=None):
    p = song_beats_path(kit, s["id"])
    with arrange.locked(kit / ".kit" / "song-beats.lock"):
        there = [x for x in _beats_files(kit, s) if x.is_file()]
        if d is None and not there:
            return False
        p.parent.mkdir(parents=True, exist_ok=True)
        if there:
            this_computer.replace(there[0], p.with_name(s["id"] + ".prev.json"))
            for x in there[1:]:
                this_computer.replace(x, x.with_name(x.name + ".prev"))
        if d is not None:
            arrange.write_whole(p, dict(d, song=recording_print(s["path"])))
    return True


def beats_from(d, start=0.0, end=None):
    start = float(start or 0)
    got = [(int(round(t - start * 1000)), v) for t, v in zip(d.get("time") or [], d.get("value") or [])
           if t >= start * 1000 - 1 and (end is None or t <= end * 1000)]
    return dict({k: d[k] for k in ("bpm", "meter") if k in d}, one=round(float(d.get("one") or 0) - start, 3),
                time=[max(0, t) for t, _ in got], value=[v for _, v in got])


def _cut_of(kit, sid, src, path):
    t = song_trim(kit, sid)
    return t if t and Path(path) != Path(src) else (0.0, None)


def song_wave(kit, sid):
    s = song_by_id(kit, sid)
    if s is None:
        return 404, {"ok": False, "words": WORDS["song_not_here"]}
    path, why = _audio_of(kit, s)
    if path is None:
        return 400, {"ok": False, "words": why or OUR_WORDS["trim_cant"]}
    snd = _reel_module("sound")
    rate = 4000
    samples, _how = snd.decode(path, rate=rate)
    if not samples:
        return 400, {"ok": False, "words": OUR_WORDS["trim_cant"]}
    n = len(samples)
    step = max(1, n // WAVE_BARS)
    peaks = []
    for i in range(0, n, step):
        blk = samples[i:i + step]
        peaks.append(max(abs(min(blk)), abs(max(blk))) / 32767.0 if len(blk) else 0.0)
    top = max(peaks) or 1.0
    peaks = [round((x / top) ** 0.7, 3) for x in peaks][:WAVE_BARS]
    t = song_trim(kit, sid)
    return 200, {"ok": True, "length": round(n / float(rate), 2), "peaks": peaks,
                 "trim": {"from": t[0], "to": t[1]} if t else None}


def trim_song(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "song", "from", "to", "whole"}:
        return _bad()
    sid = body.get("song")
    if not isinstance(sid, str) or not SONG_ID.fullmatch(sid) or song_by_id(kit, sid) is None:
        return _bad(WORDS["song_not_here"], 400)
    if body.get("whole") is True:
        save_trim(kit, sid)
        return 200, {"ok": True, "words": OUR_WORDS["trim_cleared"], "songs": songs_for_page(kit)}
    try:
        a, b = float(body.get("from")), float(body.get("to"))
    except (TypeError, ValueError):
        return _bad()
    if not (0 <= a and b - a >= TRIM_LEAST and b < 3600):
        return _bad(OUR_WORDS["trim_short"], 400)
    save_trim(kit, sid, a, b)
    s = song_by_id(kit, sid)
    path, _why = _audio_of(kit, s)
    if path is not None:
        e = _trim_entry(kit, sid, s)
        if e:
            trimmed_file(kit, sid, path, e[0], e[1], e[2])
    return 200, {"ok": True, "words": OUR_WORDS["trim_saved"].replace("{a}", _mmss(a)).replace("{b}", _mmss(b)),
                 "songs": songs_for_page(kit)}


def _mmss(t):
    t = max(0.0, float(t))
    m = int(t // 60)
    return "%d:%04.1f" % (m, t - 60 * m)


def song_list_path(kit):
    return kit / ".kit" / "song-list.json"


def load_song_list(kit, strict=False):
    d = _list_read(song_list_path(kit), strict)
    d["names"] = d.get("names") if isinstance(d.get("names"), dict) else {}
    d["off"] = d.get("off") if isinstance(d.get("off"), dict) else {}
    return d


def _print_of(path):
    try:
        st = Path(path).stat()
        return [st.st_size, int(st.st_mtime)]
    except OSError:
        return None


def change_song_list(kit, fn):
    with arrange.locked(kit / ".kit" / "song-list.lock"):
        d = load_song_list(kit, strict=True)
        fn(d)
        _list_save(song_list_path(kit), d)


def is_off(d, x):
    o = d["off"].get(x["id"])
    return isinstance(o, list) and o == _print_of(x["path"])


def shown_songs(kit, rec=None):
    d = load_song_list(kit)
    out = []
    for x in list_songs(kit, rec):
        if is_off(d, x):
            continue
        n = d["names"].get(x["id"])
        out.append(dict(x, name=n) if isinstance(n, str) and n.strip() else x)
    return out


def song_list_route(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "song", "name", "show"}:
        return _bad()
    sid = body.get("song")
    if not isinstance(sid, str) or not SONG_ID.fullmatch(sid):
        return _bad()
    if body.get("show") is True:
        change_song_list(kit, lambda d: d["off"].pop(sid, None))
        return 200, {"ok": True, "words": OUR_WORDS["song_back"], "songs": songs_for_page(kit)}
    if song_by_id(kit, sid) is None:
        return _bad(WORDS["song_not_here"], 400, songs=songs_for_page(kit))
    name = " ".join(str(body.get("name") or "").split())[:80]
    if any(c in name for c in "/\\") or any(ord(c) < 32 for c in name):
        return _bad(OUR_WORDS["song_name_bad"], 400)

    def put(d):
        if name:
            d["names"][sid] = name
        else:
            d["names"].pop(sid, None)
    change_song_list(kit, put)
    return 200, {"ok": True, "words": OUR_WORDS["song_renamed"].replace("{name}", name) if name else OUR_WORDS["song_name_back"],
                 "songs": songs_for_page(kit)}


def songs_for_page(kit, rec=None):
    trims = load_trims(kit)
    return [dict({k: s[k] for k in ("id", "name", "where", "kind")}, **({"trim": [trims[s["id"]]["from"], trims[s["id"]]["to"]]} if isinstance(trims.get(s["id"]), dict) and "from" in trims[s["id"]] and _trim_is_of(trims[s["id"]], s["path"]) else {}))
            for s in shown_songs(kit, rec)]


def other_songs(kit):
    import posts
    content = kit.parent
    here = {x["path"].stem.casefold() for x in list_songs(kit)}
    out, seen = [], set()
    try:
        dirs = sorted([d for d in content.iterdir() if d.is_dir() and not d.name.startswith(".") and (d / ".kit").is_dir()],
                      key=lambda d: d.name, reverse=True)
    except OSError:
        return []
    for d in dirs:
        if os.path.realpath(d) == os.path.realpath(kit) or not music_ok(d):
            continue
        try:
            rec = kit_mod.load_rec(d)
            name = posts.shown_name(rec, "") or rec.get("name") or d.name
        except (Exception, SystemExit):
            continue
        listed = load_song_list(d)
        for x in list_songs(d, rec):
            if x["where"] != "Music" or is_off(listed, x):
                continue
            if isinstance(listed["names"].get(x["id"]), str) and listed["names"][x["id"]].strip():
                x = dict(x, name=listed["names"][x["id"]])
            try:
                size = x["path"].stat().st_size
            except OSError:
                continue
            k = (x["path"].stem.casefold(), size)
            if k in seen or x["path"].stem.casefold() in here:
                continue
            seen.add(k)
            sid = "x" + hashlib.sha1(("%s\0%s" % (d.name, x["id"])).encode("utf-8")).hexdigest()[:12]
            out.append({"id": sid, "name": x["name"], "kind": x["kind"], "from": name, "path": x["path"], "src_kit": d, "s": x})
    return out


def other_songs_for_page(kit):
    return [{k: o[k] for k in ("id", "name", "kind", "from")} for o in other_songs(kit)]


BRING_LOCK = "bring-in.lock"
BRING_WORK = "bring-in"
BRING_PART = re.compile(r"[0-9a-f]{24}\.part")
BRING_ASIDE = "copies-set-aside"
_BRING_KINDS = "(?:" + "|".join(re.escape(e) for e in SONG_EXTS + VIDEO_EXTS) + ")"
OLD_PART = re.compile(r"\..+" + _BRING_KINDS + r"\.part", re.IGNORECASE)
OLD_PART_AGE = 86400.0
_BRINGING = set()
_BRINGING_LOCK = threading.Lock()


class BringingNow(OSError):
    pass


def _bring_hold(kit):
    key = os.path.normcase(str(kit))
    with _BRINGING_LOCK:
        if key in _BRINGING:
            raise BringingNow(kit.name)
        _BRINGING.add(key)
    f = None
    try:
        arrange.make_folder(kit / ".kit")
        f = open(kit / ".kit" / BRING_LOCK, "a", encoding="utf-8")
        got = this_computer.try_lock(f)
    except OSError:
        got = None
    if got is False:
        f.close()
        with _BRINGING_LOCK:
            _BRINGING.discard(key)
        raise BringingNow(kit.name)
    if got is None and f is not None:
        f.close()
        f = None
    return key, f


def _bring_release(held):
    key, f = held
    if f is not None:
        this_computer.unlock(f)
        f.close()
    with _BRINGING_LOCK:
        _BRINGING.discard(key)


def _clear_old_parts(folder):
    import stat
    now = time.time()
    for n in _listing(folder):
        if not OLD_PART.fullmatch(n):
            continue
        p = Path(folder) / n
        try:
            st = p.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or now - st.st_mtime < OLD_PART_AGE:
                continue
            this_computer.clear_lock_mark(p)
            p.unlink()
            arrange.log(f"reel page: a half-copy an older version left behind was taken away ({st.st_size} bytes)")
        except OSError:
            continue


def _clear_bring_work(work):
    import stat
    for n in _listing(work):
        if not BRING_PART.fullmatch(n):
            continue
        try:
            st = (work / n).lstat()
            if stat.S_ISREG(st.st_mode):
                (work / n).unlink()
        except OSError:
            continue


def _copy_over(src, dest, kit):
    import posts
    work = kit / ".kit" / BRING_WORK
    arrange.make_folder(work)
    if work.is_symlink():
        raise OSError("the bring-in folder is a link")
    part = work / (os.urandom(12).hex() + ".part")
    done = False
    try:
        before = src.stat()
        h = hashlib.sha256()
        with open(src, "rb") as f, open(part, "xb") as out:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
                out.write(chunk)
        after = src.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise OSError("the original changed while it was being copied")
        this_computer.copy_times(src, part)
        back = hashlib.sha256()
        with open(part, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                back.update(chunk)
        if back.digest() != h.digest():
            aside = kit / ".kit" / BRING_ASIDE
            arrange.make_folder(aside)
            for i in range(1, 100):
                if this_computer.rename_new(part, aside / (dest.name + posts.MISMATCH + ("" if i == 1 else f" {i}"))):
                    done = True
                    break
            raise OSError("the copy didn't match")
        try:
            if not this_computer.rename_new(part, dest):
                raise FileExistsError(dest.name)
        except FileExistsError:
            raise
        except OSError:
            if not (dest.exists() and part.exists() and os.path.samefile(part, dest)):
                raise
        done = True
    finally:
        if not done:
            try:
                part.unlink()
            except OSError:
                pass


def _link_or_copy(src, dest, kit):
    src, dest = Path(src), Path(dest)
    if os.path.lexists(dest):
        raise FileExistsError(dest.name)
    try:
        os.link(src, dest)
        return "link"
    except OSError:
        pass
    held = _bring_hold(kit)
    try:
        if held[1] is not None:
            _clear_bring_work(kit / ".kit" / BRING_WORK)
        _clear_old_parts(dest.parent)
        _copy_over(src, dest, kit)
    finally:
        try:
            os.rmdir(kit / ".kit" / BRING_WORK)
        except OSError:
            pass
        _bring_release(held)
    return "copy"


def bring_song(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "song"}:
        return _bad()
    sid = body.get("song")
    if not isinstance(sid, str) or not re.fullmatch(r"x[0-9a-f]{12}", sid):
        return _bad()
    o = next((x for x in other_songs(kit) if x["id"] == sid), None)
    if o is None:
        return _bad(OUR_WORDS["song_bring_gone"], 400, songs=songs_for_page(kit))
    if not music_ok(kit):
        return _bad(OUR_WORDS["song_bring_cant"], 400, songs=songs_for_page(kit))
    m = music_dir(kit)
    src = o["path"]
    sounds = sounds_of_recording(o["src_kit"], o["s"]) if o["kind"] == "video" else []
    sounds = [x for x in sounds if Path(x).parent == src.parent]
    stem, ext = src.stem, src.suffix
    for i in range(1, 50):
        new_stem = stem if i == 1 else "%s (%d)" % (stem, i)
        names = [new_stem + ext] + [Path(x).name.replace(stem, new_stem, 1) for x in sounds]
        if not any(_named(m, n) for n in names):
            break
    else:
        return _bad(OUR_WORDS["song_bring_cant"], 400, songs=songs_for_page(kit))
    try:
        m.mkdir(exist_ok=True)
        how = _link_or_copy(src, m / names[0], kit)
        for x, n in zip(sounds, names[1:]):
            _link_or_copy(Path(x), m / n, kit)
    except BringingNow:
        return _bad(OUR_WORDS["song_bring_busy"], 409, songs=songs_for_page(kit))
    except OSError as e:
        arrange.log(f"reel page: a song from another reel couldn't come in: {e.__class__.__name__}")
        return _bad(OUR_WORDS["song_bring_cant"], 400, songs=songs_for_page(kit))
    new_id = song_id("Music", names[0])
    t = song_trim(o["src_kit"], o["s"]["id"])
    bare = False
    try:
        if o["name"] != src.stem:
            change_song_list(kit, lambda d: d["names"].__setitem__(new_id, o["name"]))
    except (OSError, arrange.Busy):
        bare = True
    try:
        if t:
            save_trim(kit, new_id, t[0], t[1])
    except (OSError, arrange.Busy):
        bare = True
    if bare:
        arrange.log(f"reel page: {names[0]} came in, but its trim or its name on the list could not be saved")
    arrange.log(f"reel page: {names[0]} from {o['src_kit'].name} into {kit.name}'s Music ({how})")
    said = OUR_WORDS["song_brought" if how == "link" else "song_brought_copy"]
    if bare:
        said += " " + OUR_WORDS["song_brought_bare"]
    return 200, {"ok": True, "words": said.replace("{name}", o["name"]), "songs": songs_for_page(kit),
                 "others": other_songs_for_page(kit), "id": new_id}


def song_ids(kit):
    return {s["id"] for s in list_songs(kit)}


def song_by_id(kit, sid, rec=None):
    return next((s for s in list_songs(kit, rec) if s["id"] == sid), None)


def _named(folder, name):
    want = arrange._nfc(name).casefold()
    hit = [e for e in _listing(folder) if arrange._nfc(e).casefold() == want]
    return folder / hit[0] if hit else None


def _sound_ok(p):
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size < 2000:
            return False
        d = _reel_module("sound").duration(p)
        return bool(d) and d >= 0.5
    except Exception:
        return False


def short_song_start(song, seconds):
    if not seconds or seconds >= SHORT_SONG_FROM_TOP:
        return None
    try:
        t = float(_reel_module("sound").lead_in(song))
    except Exception:
        return 0.0
    return t if 0 < t <= 12 else 0.0


def sounds_path(kit):
    return kit / ".kit" / SOUNDS


def _sounds(kit):
    d = _read_json(sounds_path(kit))
    return d if isinstance(d, dict) and isinstance(d.get("sounds"), dict) else {"v": 1, "sounds": {}}


def _read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def recording_print(video, head=True):
    try:
        st = Path(video).stat()
        out = {"size": st.st_size, "time": st.st_mtime}
        if head:
            with open(video, "rb") as f:
                out["head"] = hashlib.sha256(f.read(SOUND_HEAD)).hexdigest()
        return out
    except OSError:
        return None


def same_recording(note, video):
    if not isinstance(note, dict):
        return False, None
    now = recording_print(video, head=False)
    if now is None or note.get("size") != now["size"]:
        return False, None
    if note.get("time") == now["time"]:
        return True, note
    full = recording_print(video)
    if full is None or not note.get("head") or note.get("head") != full["head"]:
        return False, None
    return True, dict(note, time=full["time"])


def _sound_key(kit, sound):
    try:
        where = "Music" if Path(os.path.realpath(sound.parent)) == Path(os.path.realpath(music_dir(kit))) else "Photos"
    except OSError:
        where = "Photos"
    return where + "/" + arrange._nfc(sound.name)


def _note_sound(kit, sound, video, how, note=None):
    try:
        note = note or recording_print(video)
        if note is None:
            return
        with arrange.locked(kit / ".kit" / SOUNDS_LOCK):
            d = _sounds(kit)
            key = _sound_key(kit, sound)
            want = dict(note, of=arrange._nfc(Path(video).name), how=how)
            have = d["sounds"].get(key)
            if isinstance(have, dict) and {k: have.get(k) for k in want} == want:
                return
            want["when"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            d["v"] = 1
            d["sounds"][key] = want
            p = sounds_path(kit)
            try:
                before = p.read_bytes()
            except OSError:
                before = None
            if before is not None:
                _write_bytes_whole(kit / ".kit" / SOUNDS_PREV, before)
            arrange.write_whole(p, d)
    except Exception as e:
        arrange.log(f"reel page: couldn't note which recording a sound came from: {e.__class__.__name__}: {str(e)[:200]}")


def _sound_is_of(kit, sound, video):
    key = _sound_key(kit, sound)
    note = _sounds(kit)["sounds"].get(key)
    if isinstance(note, dict):
        same, keep = same_recording(note, video)
        if same and keep is not note:
            _note_sound(kit, sound, video, note.get("how") or "made", {k: keep[k] for k in ("size", "time", "head")})
        return same
    try:
        mine = sound.stat().st_mtime >= Path(video).stat().st_mtime
    except OSError:
        return False
    if mine:
        _note_sound(kit, sound, video, "found")
    return mine


_SOUND_TURNS = {}
_SOUND_TURNS_LOCK = threading.Lock()


def _sound_turn(video):
    with _SOUND_TURNS_LOCK:
        return _SOUND_TURNS.setdefault(os.path.normcase(str(video)), threading.Lock())


def sound_for(kit, s, deadline=None):
    turn = _sound_turn(s["path"])
    left = (deadline - time.time()) if deadline else MAKE_LIMIT
    if not turn.acquire(timeout=max(0.0, left)):
        return None, WORDS["too_long"]
    try:
        return _sound_for(kit, s, deadline)
    finally:
        turn.release()


def _sound_for(kit, s, deadline=None):
    video = s["path"]
    if s["where"] == "Photos" and not SOUND_BESIDE_OUTSIDE and not _inside_content(video):
        if not music_ok(kit):
            return None, WORDS["no_sound"]
        folder = music_dir(kit)
        try:
            folder.mkdir(exist_ok=True)
        except OSError:
            return None, WORDS["no_sound"]
    else:
        folder = video.parent
        if s["where"] == "Music" and not music_ok(kit):
            return None, WORDS["no_sound"]
    out = None
    for extra in [""] + [f" {n}" for n in range(2, SOUND_SPARES + 2)]:
        names = [video.stem + SOUND + extra + ext for ext in (".m4a", ".wav")]
        have = [h for h in (_named(folder, n) for n in names) if h is not None]
        good = [h for h in have if _sound_ok(h)]
        mine = next((h for h in good if _sound_is_of(kit, h, video)), None)
        if mine is not None:
            return mine, None
        if have:
            if not good:
                arrange.log(f"reel page: a sound beside a recording couldn't be read, so it is left as it is: {have[0].name}")
            continue
        out = folder / names[0]
        break
    if out is None:
        return None, WORDS["no_sound"]
    if this_computer.WINDOWS and this_computer.path_too_long(out):
        return None, WORDS["no_sound"]
    left = (deadline - time.time()) if deadline else MAKE_LIMIT
    if left <= 1:
        return None, WORDS["too_long"]
    before = recording_print(video)
    try:
        snd = _reel_module("sound")
        with snd.exact_name():
            got, how = snd.extract_audio(video, out, timeout=left)
    except Exception as e:
        arrange.log(f"reel page: the sound of a recording couldn't be taken: {e.__class__.__name__}: {str(e)[:200]}")
        return None, WORDS["no_sound"]
    if not got:
        for h in (_named(folder, n) for n in names):
            if h is not None and _sound_ok(h) and _sound_is_of(kit, h, video):
                return h, None
        arrange.log(f"reel page: the sound of a recording couldn't be taken: {str(how)[:200]}")
        return None, WORDS["too_long"] if "took too long" in str(how) else WORDS["no_sound"]
    if before is not None:
        _note_sound(kit, Path(got), video, "made", before)
    return Path(got), None


def sounds_of_recording(kit, s):
    music = music_dir(kit)
    stem = arrange._nfc(s["path"].stem).casefold()
    of = arrange._nfc(s["path"].name)
    names = []
    for key, note in _sounds(kit)["sounds"].items():
        if isinstance(note, dict) and key.startswith("Music/") and arrange._nfc(str(note.get("of") or "")) == of:
            names.append(key[len("Music/"):])
    for f in _listing(music):
        m = SOUND_NAME.fullmatch(Path(f).stem)
        if f.lower().endswith((".m4a", ".wav")) and m and arrange._nfc(m.group(1)).casefold() == stem:
            names.append(f)
    out, seen = [], set()
    for n in names:
        p = _named(music, n)
        if p is None or p == s["path"]:
            continue
        try:
            if p.is_symlink() or not p.is_file():
                continue
        except OSError:
            continue
        k = arrange._nfc(p.name).casefold()
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def _drop_sound_notes(kit, sounds):
    keys = {"Music/" + arrange._nfc(p.name) for p in sounds}
    try:
        with arrange.locked(kit / ".kit" / SOUNDS_LOCK):
            d = _sounds(kit)
            if not any(k in d["sounds"] for k in keys):
                return
            d["v"] = 1
            d["sounds"] = {k: v for k, v in d["sounds"].items() if k not in keys}
            p = sounds_path(kit)
            try:
                before = p.read_bytes()
            except OSError:
                before = None
            if before is not None:
                _write_bytes_whole(kit / ".kit" / SOUNDS_PREV, before)
            arrange.write_whole(p, d)
    except Exception as e:
        arrange.log(f"reel page: a removed sound's note couldn't be dropped: {e.__class__.__name__}: {str(e)[:200]}")


def _clear_song(kit, sid):
    try:
        with arrange.locked(lock_path(kit)):
            rec, rows, stamp = sync(kit)
            saved = rec.get("saved") if isinstance(rec.get("saved"), dict) else None
            if not saved or saved.get("song") != sid:
                return False
            saved["song"] = None
            saved["updated"] = time.time()
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            if rows:
                _stamp_names(rec, rows, stamp)
            save(kit, rec)
            return True
    except Exception as e:
        arrange.log(f"reel page: a removed song couldn't be cleared from the record: {e.__class__.__name__}: {str(e)[:200]}")
        return False


def remove_song(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "song"}:
        return _bad()
    sid = body.get("song")
    if not isinstance(sid, str) or not SONG_ID.fullmatch(sid):
        return _bad()
    s = song_by_id(kit, sid)
    if s is None:
        return _bad(WORDS["song_not_here"], 400, why="song", songs=songs_for_page(kit))
    pr = _print_of(s["path"])
    change_song_list(kit, lambda d: d["off"].__setitem__(sid, pr))
    cleared = _clear_song(kit, sid)
    return 200, {"ok": True, "words": OUR_WORDS["song_off"], "songs": songs_for_page(kit), "cleared": cleared, "song": sid}


def _own_folder(kit, name):
    d = kit / name
    try:
        if not os.path.lexists(d):
            return True
        if d.is_symlink() or not d.is_dir():
            return False
        return Path(os.path.realpath(d)).parent == Path(os.path.realpath(kit))
    except OSError:
        return False


def footage_dir(kit):
    return kit / FOOTAGE


def footage_ok(kit):
    return _own_folder(kit, FOOTAGE)


def foot_work(kit):
    return kit / ".kit" / FOOT_WORK


def is_pointing(kit):
    try:
        import kit_points
        return bool(kit_points.is_pointing(kit))
    except (Exception, SystemExit):
        return False


def _reachable(v):
    try:
        return not v.get("away") and Path(v["path"]).is_file()
    except OSError:
        return False


def _out_of_reach(kit, v):
    return (bool(v.get("kp")) or is_pointing(kit)) and not _reachable(v)


def _prev_at(kit, v):
    home = v.get("home")
    if home is not None and not _prev_ready(kit, v["key"], _prev_rec(kit, v["key"]), v["facts"]) \
            and _prev_ready(home, v["hkey"], _prev_rec(home, v["hkey"]), v["facts"]):
        return home, v["hkey"]
    return kit, v["key"]


def _kept_copy(kit, v):
    for k, key in (_prev_at(kit, v), (v.get("home"), v.get("hkey"))):
        if k is not None:
            p = _prev_dir(k, key) / "preview.mp4"
            if p.is_file() and not p.is_symlink():
                return p
    return None


def _kit_videos(kit, coming, folder):
    import kit_points
    out = []
    for p in kit_points.videos(kit, "footage" if folder == FOOTAGE else "talking"):
        here = p["state"] == "here"
        fx = _facts(kit, p["path"], p["key"], folder) if here else None
        if here and fx.get("refused"):
            if not p["path"].is_file():
                here, p["words"] = False, kit_points.file_of(kit, kp=p["kp"])["words"]
            elif _just_changed(p["path"]):
                if coming is not None:
                    coming.append({"name": p["name"], "size": p["size"]})
                continue
        if not here:
            fx = _facts_kept(kit, p["key"], folder)
            if fx is None or fx.get("refused"):
                fx = {"length": 0, "w": 0, "h": 0}
        one = {"key": p["key"], "name": p["name"], "path": Path(p["path"]), "size": p["size"], "facts": fx, "kp": p["kp"]}
        if not here:
            one["away"] = p["words"]
        out.append(one)
    return out


def _member_videos(kit, home, member):
    import kit_points
    out = []
    try:
        theirs = kit_points.videos(home, "footage")
    except (Exception, SystemExit):
        return out
    for p in theirs:
        key = hashlib.sha1(f"{member}|{p['key']}".encode("utf-8")).hexdigest()[:12]
        here = p["state"] == "here"
        fx = (_read(foot_work(home) / "facts.json") or {}).get(p["key"])
        if not isinstance(fx, dict) or (fx.get("refused") and here):
            fx = _facts(kit, p["path"], key) if here else _facts_kept(kit, key)
        if not isinstance(fx, dict) or (fx.get("refused") and not here):
            fx = {"length": 0, "w": 0, "h": 0}
        one = {"key": key, "name": member + "/" + p["name"], "path": Path(p["path"]), "size": p["size"], "facts": fx,
               "member": member, "kp": p["kp"], "home": Path(home), "hkey": p["key"]}
        if not here:
            one["away"] = p["words"]
        out.append(one)
    return out


def points_gate(kit, numbers=(), vnames=(), strict=True):
    if not is_pointing(kit):
        return ""
    import kit_points
    got = kit_points.check(kit, numbers=sorted(set(numbers)), vnames=sorted(set(vnames)), strict=strict)
    return "" if got["ok"] else got["words"]


def _clip_names(page_rec, ask):
    if not ask.get("footage"):
        return []
    want = set(ask["clips"]) if isinstance(ask.get("clips"), list) else None
    return [re.sub(r"^Footage/", "", m["video"]) for m in moments_of(page_rec) if want is None or m["id"] in want]


def make_gate(kit, page_rec, ask):
    names = _clip_names(page_rec, ask)
    why = points_gate(kit, _pick_numbers(ask.get("picks")), names)
    if not why and names and is_vault_kit(kit):
        want = {arrange._nfc(n).casefold() for n in names}
        why = next((v["away"] for v in list_videos(kit) if v.get("kp") and v.get("away") and arrange._nfc(v["name"]).casefold() in want), "")
    return why


def _video():
    return _reel_module("video")


def _read(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


_FACTS = {}
_FACTS_LOCK = threading.Lock()


def _folder_work(kit, folder):
    return foot_work(kit) if folder == FOOTAGE else kit / ".kit" / folder.lower()


def _facts(kit, p, key, folder=FOOTAGE):
    work = _folder_work(kit, folder)
    key_mem = key if folder == FOOTAGE else (folder, key)
    with _FACTS_LOCK:
        if key_mem in _FACTS:
            return _FACTS[key_mem]
    f = work / "facts.json"
    kept = _read(f) or {}
    got = kept.get(key) if isinstance(kept.get(key), dict) else None
    if got is None:
        v = _video()
        try:
            got = v.facts(p)
        except v.NotAVideo as e:
            got = {"refused": str(e)}
        except OSError:
            return {"refused": WORDS["video_not_here"] if folder == FOOTAGE else NOT_IN_TALKING}
        if got.get("refused") and (_just_changed(p) or (is_pointing(kit) and not Path(p).is_file())):
            return got
        try:
            with arrange.locked(work / "facts.lock"):
                kept = _read(f) or {}
                kept[key] = got
                arrange.write_whole(f, kept)
        except (OSError, arrange.Busy):
            pass
    with _FACTS_LOCK:
        _FACTS[key_mem] = got
    return got


def _just_changed(p):
    try:
        return time.time() - Path(p).stat().st_mtime < COMING_RECENT
    except OSError:
        return False


def is_vault_kit(kit):
    try:
        return kit_mod.is_vault(kit_mod.load_rec(kit))
    except (OSError, ValueError):
        return False


def is_single_kit(kit):
    try:
        return kit_mod.is_single(kit_mod.load_rec(kit))
    except (OSError, ValueError):
        return False


def vault_members(kit):
    import vault
    try:
        return sorted((m["folder"], Path(m["path"])) for m in vault.members(kit))
    except (Exception, SystemExit):
        return []


def member_key(member, p):
    st = Path(p).stat()
    return hashlib.sha1(f"{member}/{Path(p).name}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8")).hexdigest()[:12]


def list_videos(kit, coming=None, folder=FOOTAGE, members=True):
    if is_pointing(kit):
        return _kit_videos(kit, coming, folder)
    out = _videos_in(kit, kit, coming, folder, "")
    if folder == FOOTAGE and is_vault_kit(kit):
        out = _pointed_videos(kit, out)
        if members:
            for name, home in vault_members(kit):
                out += _member_videos(kit, home, name) if is_pointing(home) else _videos_in(kit, home, coming, FOOTAGE, name)
    return out


def _pointed_videos(kit, own):
    try:
        import vault_points
        pts = vault_points.videos(kit)
        theirs = vault_points.copy_names(kit, "video")
    except (Exception, SystemExit):
        return own
    out = [v for v in own if arrange._nfc(v["name"]).casefold() not in theirs]
    for p in pts:
        usable = p["state"] in vault_points.USABLE
        fx = _facts(kit, p["path"], p["key"]) if usable else _facts_kept(kit, p["key"])
        if fx is None or (fx.get("refused") and not usable):
            continue
        one = {"key": p["key"], "name": p["name"], "path": Path(p["path"]), "size": p["size"], "facts": fx,
               "member": vault_points.POINTED_AS, "pt": p["pt"]}
        if not usable:
            one["away"] = p["words"]
        out.append(one)
    return out


def _facts_kept(kit, key, folder=FOOTAGE):
    key_mem = key if folder == FOOTAGE else (folder, key)
    with _FACTS_LOCK:
        if key_mem in _FACTS:
            return _FACTS[key_mem]
    kept = _read(_folder_work(kit, folder) / "facts.json") or {}
    return kept.get(key) if isinstance(kept.get(key), dict) else None


def _videos_in(kit, home, coming, folder, member):
    d = home / folder
    if not _own_folder(home, folder) or not d.is_dir():
        return []
    out = []
    vm = _video()
    for f in sorted(_listing(d)):
        if f.startswith(".") or not f.lower().endswith(VIDEO_EXTS):
            continue
        p = d / f
        try:
            if p.is_symlink() or not p.is_file():
                continue
            size = p.stat().st_size
            if vm.still_coming(p) and _just_changed(p):
                if coming is not None:
                    coming.append({"name": (member + "/" + f) if member else f, "size": size})
                continue
            key = member_key(member, p) if member else vm.key(p)
        except OSError:
            continue
        fx = _facts(kit, p, key, folder)
        if fx.get("refused") and _just_changed(p):
            if coming is not None:
                coming.append({"name": (member + "/" + f) if member else f, "size": size})
            continue
        if member:
            out.append({"key": key, "name": member + "/" + f, "path": p, "size": size, "facts": fx, "member": member})
        else:
            out.append({"key": key, "name": f, "path": p, "size": size, "facts": fx})
    return out


def video_by_key(kit, key):
    if not isinstance(key, str) or not KEY.fullmatch(key):
        return None
    return next((v for v in list_videos(kit) if v["key"] == key), None)


def video_by_name(kit, name, vids=None):
    name = re.sub(r"^Footage/", "", str(name or ""))
    want = arrange._nfc(name).casefold()
    return next((v for v in (vids if vids is not None else list_videos(kit)) if arrange._nfc(v["name"]).casefold() == want), None)


_PREV_Q = None
_PREV_LOCK = threading.Lock()
_PREV_TRIED = set()
DONE_STATES = ("ready", "failed", "lowspace", "pc", "hevc_pc")


def _prev_dir(kit, key):
    return foot_work(kit) / key


def _prev_rec(kit, key):
    return _read(_prev_dir(kit, key) / "preview.json") or {}


def _prev_write(kit, key, rec):
    arrange.write_whole(_prev_dir(kit, key) / "preview.json", rec)


def _prev_ready(kit, key, rec, f):
    if rec.get("state") != "ready":
        return False
    if rec.get("no_strip"):
        return not _video().can_look() and bool((f or {}).get("plays_as_is"))
    strip = _prev_dir(kit, key) / str(rec.get("strip") or "")
    if not rec.get("strip") or not strip.is_dir() or not rec.get("stills"):
        return False
    if not (f or {}).get("plays_as_is") and not (_prev_dir(kit, key) / "preview.mp4").is_file():
        return False
    return True


def _make_preview(kit, v):
    vm = _video()
    with vm.turn(PREVIEW_WAIT) as ok:
        if not ok:
            with _PREV_LOCK:
                _PREV_TRIED.discard((str(kit), v["key"]))
            return
        _make_preview_now(kit, v)


def _preview_later(kit, v):
    rec = _prev_rec(kit, v["key"])
    if rec.get("state") == "making":
        rec["state"] = "waiting"
        _prev_write(kit, v["key"], rec)
    with _PREV_LOCK:
        _PREV_TRIED.discard((str(kit), v["key"]))


def _make_preview_now(kit, v):
    if _out_of_reach(kit, v):
        return _preview_later(kit, v)
    vm = _video()
    key, f = v["key"], v["facts"]
    d = _prev_dir(kit, key)
    rec = _prev_rec(kit, key)
    if f.get("refused"):
        _prev_write(kit, key, {"state": "failed", "words": WORDS["vid_failed"]})
        return
    if _prev_ready(kit, key, rec, f):
        return
    if not vm.can_look() and f.get("plays_as_is"):
        _prev_write(kit, key, {"state": "ready", "strip": "", "stills": [], "no_strip": True, "t": time.time()})
        return
    rec.pop("no_strip", None)
    rec.update(state="making", t=time.time())
    _prev_write(kit, key, rec)
    if not (rec.get("strip") and (d / rec["strip"]).is_dir() and rec.get("stills")):
        if vm.can_look() and not vm.space_ok(d, 50e6):
            _prev_write(kit, key, {"state": "lowspace", "words": WORDS["vid_lowspace"]})
            return
        n = max(1, int(math.ceil(float(f.get("length") or 0) / STRIP_EVERY - 1e-6)))
        times = [round(i * STRIP_EVERY, 1) for i in range(n)]
        r = vm.stills(v["path"], times, d, name="strip", f=f, deadline=time.time() + 60 + max(2, vm.still_secs()) * n)
        if not r.get("ok"):
            if _out_of_reach(kit, v):
                return _preview_later(kit, v)
            st = r.get("state") if r.get("state") in ("pc", "hevc_pc") else "failed"
            _prev_write(kit, key, {"state": st, "words": r.get("words") if st != "failed" else WORDS["vid_failed"]})
            return
        rec["strip"] = Path(r["folder"]).name
        rec["stills"] = [{"n": i + 1, "t": times[i], "file": s["file"]} for i, s in enumerate(r["stills"])
                         if i < len(times) and s.get("file")]
    if not f.get("plays_as_is"):
        r = vm.preview_copy(v["path"], d / "preview.mp4", f=f)
        if not r.get("ok"):
            if _out_of_reach(kit, v):
                return _preview_later(kit, v)
            st = r.get("state") if r.get("state") in ("lowspace", "pc", "hevc_pc") else "failed"
            _prev_write(kit, key, {"state": st, "words": r.get("words") if st in ("pc", "hevc_pc") else
                                   WORDS["vid_lowspace" if st == "lowspace" else "vid_failed"]})
            return
        rec["copy"] = "preview.mp4"
    rec.update(state="ready", t=time.time())
    _prev_write(kit, key, rec)


def _queue(job):
    global _PREV_Q
    with _PREV_LOCK:
        if _PREV_Q is None:
            import queue
            _PREV_Q = queue.Queue()
            threading.Thread(target=_preview_worker, name="reel previews", daemon=True).start()
        _PREV_Q.put(job)


def _preview_worker():
    while True:
        job = _PREV_Q.get()
        if job[0] == "still":
            try:
                _moment_still(*job[1:], wait=PREVIEW_WAIT)
            except Exception as e:
                arrange.log(f"reel page: a moment's still couldn't be made: {e.__class__.__name__}: {str(e)[:200]}")
            continue
        kit, v = job[1], job[2]
        try:
            _make_preview(kit, v)
        except Exception as e:
            arrange.log(f"reel page: a preview couldn't be made: {e.__class__.__name__}: {str(e)[:200]}")
            try:
                if _out_of_reach(kit, v):
                    _preview_later(kit, v)
                else:
                    _prev_write(kit, v["key"], {"state": "failed", "words": WORDS["vid_failed"]})
            except OSError:
                pass


_PREV_COULD = [None]


def _look_changed():
    can = bool(_video().can_look())
    with _PREV_LOCK:
        if _PREV_COULD[0] is False and can:
            _PREV_TRIED.clear()
        _PREV_COULD[0] = can


def preview_state(kit, v):
    key = v["key"]
    rec = _prev_rec(kit, key)
    _look_changed()
    if _prev_ready(kit, key, rec, v["facts"]):
        return "ready", None
    if v.get("kp"):
        if _prev_at(kit, v)[0] != kit:
            return "ready", None
        if v.get("away"):
            return "pc", v["away"]
    tag = (str(kit), key)
    with _PREV_LOCK:
        if tag in _PREV_TRIED:
            st = rec.get("state")
            if st in DONE_STATES and st != "ready":
                return st, rec.get("words")
            return ("making" if st == "making" else "waiting"), None
        _PREV_TRIED.add(tag)
    _queue(("preview", kit, v))
    return "waiting", None


_PREV_WANT = set()


def vault_wanted(kit):
    out = set()
    try:
        rec = load(kit)
        for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
            if isinstance(d, dict):
                for m in moments_of(d):
                    out.add(arrange._nfc(re.sub(r"^Footage/", "", m["video"])).casefold())
    except (Exception, SystemExit):
        pass
    return out


def _asleep(kit, v, wanted):
    if not v.get("member") or (str(kit), v["key"]) in _PREV_WANT or arrange._nfc(v["name"]).casefold() in wanted:
        return False
    with _PREV_LOCK:
        if (str(kit), v["key"]) in _PREV_TRIED:
            return False
    return not _prev_dir(kit, v["key"]).is_dir()


def want_video(kit, key):
    v = video_by_key(kit, key)
    if v is not None and v.get("member"):
        _PREV_WANT.add((str(kit), v["key"]))
        preview_state(kit, v)


def strip_for_page(kit, key):
    rec = _prev_rec(kit, key)
    return [{"n": s["n"], "t": s["t"]} for s in rec.get("stills") or [] if isinstance(s, dict) and "n" in s and "t" in s]


def _away_plays(kit, v):
    at = _prev_at(kit, v)
    return _prev_rec(*at).get("state") == "ready" and _kept_copy(kit, v) is not None


def videos_for_page(kit, vids=None, coming=None):
    out = []
    if vids is None:
        coming = []
        vids = list_videos(kit, coming)
    for c in coming or []:
        out.append({"key": "", "name": c["name"], "length": 0, "w": 0, "h": 0, "mb": int(round(c["size"] / 1e6)),
                    "preview": "coming", "words": OUR_WORDS["coming"].replace("{name}", c["name"]), "strip": []})
    wanted = None
    for v in vids:
        f = v["facts"]
        if v.get("away") and v.get("kp") and _away_plays(kit, v):
            at = _prev_at(kit, v)
            out.append({"key": v["key"], "name": v["name"], "length": round(float(f.get("length") or 0), 1),
                        "w": int(f.get("w") or 0), "h": int(f.get("h") or 0), "mb": int(round(v["size"] / 1e6)),
                        "preview": "ready", "words": None, "strip": strip_for_page(*at)})
            continue
        if v.get("away"):
            out.append({"key": v["key"], "name": v["name"], "length": round(float(f.get("length") or 0), 1),
                        "w": int(f.get("w") or 0), "h": int(f.get("h") or 0), "mb": int(round(v["size"] / 1e6)),
                        "preview": "pc", "words": v["away"], "strip": strip_for_page(kit, v["key"]), "away": True})
            continue
        if v.get("member"):
            wanted = vault_wanted(kit) if wanted is None else wanted
            st, words = ("ask", None) if _asleep(kit, v, wanted) else preview_state(kit, v)
        else:
            st, words = preview_state(kit, v)
        out.append({"key": v["key"], "name": v["name"], "length": round(float(f.get("length") or 0), 1),
                    "w": int(f.get("w") or 0), "h": int(f.get("h") or 0), "mb": int(round(v["size"] / 1e6)),
                    "preview": st, "words": words, "strip": strip_for_page(*_prev_at(kit, v)) if st == "ready" else []})
    own = single_scope(kit)
    if own is not None:
        out = [x for x in out if x["name"] in own["videos"]]
    out.sort(key=lambda x: ("/" in x["name"], x["name"]))
    return out


def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x)) else None


def moments_of(rec):
    out, seen = [], set()
    for m in rec.get("moments") or []:
        if not isinstance(m, dict) or not isinstance(m.get("id"), str) or not MOMENT_ID.fullmatch(m["id"]) or m["id"] in seen:
            continue
        s, e = _num(m.get("start")), _num(m.get("end"))
        if s is None or e is None or e <= s or s < 0 or not isinstance(m.get("video"), str):
            continue
        seen.add(m["id"])
        out.append(m)
    return out


def moments_for_page(kit, rec, on_sheet, vids=None):
    vids = vids if vids is not None else list_videos(kit)
    out = []
    for m in moments_of(rec):
        v = video_by_name(kit, m["video"], vids)
        photo = m.get("photo") if type(m.get("photo")) is int and m.get("photo") in on_sheet else None
        out.append({"id": m["id"], "key": v["key"] if v else "", "name": re.sub(r"^Footage/", "", m["video"]),
                    "start": round(float(m["start"]), 2), "end": round(float(m["end"]), 2),
                    "label": str(m.get("label") or "")[:200], "photo": photo, "keep": m.get("keep") is not False,
                    "by": "you" if m.get("by") == "you" else "", "set": bool(m.get("set")), "named": m.get("named") is True})
        src = _from_of(m)
        if src:
            out[-1]["from"] = src
    return out


def _from_of(m):
    f = m.get("from")
    if isinstance(f, dict) and isinstance(f.get("kit"), str) and isinstance(f.get("id"), str) and MOMENT_ID.fullmatch(f["id"]):
        return {"kit": f["kit"], "id": f["id"]}
    return None


PICK_AT = WORDS["your_pick_at"].split("{t}")[0]


def unnamed_picks(ms):
    return [m for m in ms if m.get("by") == "you" and (not str(m.get("label") or "").strip() or str(m.get("label")).startswith(PICK_AT))]


def _bts_of(rec, on_sheet):
    out = []
    for x in rec.get("claude_bts") or []:
        if isinstance(x, dict) and type(x.get("n")) is int and x["n"] in on_sheet and x["n"] not in [y["n"] for y in out]:
            out.append({"n": x["n"], "h": x.get("h") if x.get("h") in ("+", "-") else ""})
    return out


def mmss(t):
    t = max(0.0, float(t))
    m, s = int(t // 60), t - int(t // 60) * 60
    return "%d:%04.1f" % (m, s) if round(s, 6) % 1 else "%d:%02d" % (m, round(s))


def _moment_still(kit, mid, v, at, wait=MOMENT_WAIT):
    try:
        vm = _video()
        if not vm.can_look():
            return
        d = foot_work(kit) / "moments" / mid
        if d.is_dir() and any(x.lower().endswith(".jpg") for x in _listing(d)):
            return
        path, f = v["path"], v["facts"]
        if v.get("kp") and not _reachable(v):
            path, f = _kept_copy(kit, v), None
            if path is None:
                return
        r = vm.stills(path, [at], foot_work(kit) / "moments", name=mid, f=f,
                      deadline=time.time() + 30 + wait, wait=wait)
        if r.get("state") == "busy" and wait < PREVIEW_WAIT:
            _queue(("still", kit, mid, v, at))
    except Exception as e:
        arrange.log(f"reel page: a moment's still couldn't be made: {e.__class__.__name__}: {str(e)[:200]}")


def moment_still_file(kit, mid):
    d = foot_work(kit) / "moments" / mid
    if d.is_dir():
        hit = sorted(f for f in _listing(d) if f.lower().endswith(".jpg") and not f.startswith("."))
        if hit:
            return d / hit[0]
    with arrange.locked(lock_path(kit)):
        rec = load(kit)
    m = next((x for x in moments_of(rec) if x["id"] == mid), None)
    v = video_by_name(kit, m["video"]) if m else None
    if not v:
        return None
    at = _prev_at(kit, v)
    pr = _prev_rec(*at)
    stills = [s for s in pr.get("stills") or [] if isinstance(s, dict) and s.get("file")]
    if not stills or not pr.get("strip"):
        return None
    mid_t = (float(m["start"]) + float(m["end"])) / 2
    s = min(stills, key=lambda s: abs(float(s["t"]) - mid_t))
    p = _prev_dir(*at) / pr["strip"] / s["file"]
    return p if p.is_file() else None


def change_moments(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    do = body.get("do")
    if do == "add-from":
        if set(body) - {"kit", "do", "reel", "from_kit", "from_id"}:
            return _bad()
        if "reel" in body and not (isinstance(body["reel"], str) and reels.ID.fullmatch(body["reel"])):
            return _bad()
        return add_from(kit, [(body.get("from_kit"), body.get("from_id"))], page_reel=body.get("reel"), page=True)
    allowed = {"add": {"video", "start", "seconds", "last"}, "update": {"id", "start", "end"}, "remove": {"id"}, "name": {"id", "label"},
               "restore": {"id", "at"}}.get(do)
    if allowed is None or set(body) - {"kit", "do", "reel"} - allowed:
        return _bad()
    if "reel" in body and not (isinstance(body["reel"], str) and reels.ID.fullmatch(body["reel"])):
        return _bad()
    if do != "add" and (not isinstance(body.get("id"), str) or not MOMENT_ID.fullmatch(body["id"])):
        return _bad()
    vids = list_videos(kit)
    still = None
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if not stamp:
            return _bad(kit_ready.words(kit), 404)
        if _other_reel(body, rec):
            return _bad(OUR_WORDS["newer"], 409, why="newer")
        on_sheet = {x["n"] for x in rows}
        ms = moments_of(rec)
        if do == "add":
            v = next((x for x in vids if x["key"] == body.get("video")), None) if isinstance(body.get("video"), str) else None
            start, secs = _num(body.get("start")), _num(body.get("seconds", USE_SECONDS))
            if v is None:
                return _bad(WORDS["video_not_here"])
            if start is None or secs is None:
                return _bad()
            length = float(v["facts"].get("length") or 0)
            start = max(0.0, min(start, max(0.0, length - 1)))
            end = min(length, start + max(ADD_MIN, min(ADD_MAX, secs)))
            if end - start < 0.5:
                return _bad(WORDS["video_not_here"])
            mine_n = sum(1 for m in ms if m.get("by") == "you") + 1
            mid = "u%d-%s" % (mine_n % 10000, hashlib.sha1(("%s|%s|%s" % (v["name"], start, time.time())).encode("utf-8")).hexdigest()[:6])
            while any(m["id"] == mid for m in ms):
                mid = "u%d-%s" % (mine_n % 10000, os.urandom(3).hex())
            m = {"id": mid, "video": v["name"], "start": round(start, 2), "end": round(end, 2),
                 "label": WORDS["your_pick_at"].replace("{t}", mmss(start)), "photo": None, "keep": True, "by": "you"}
            ms.insert(len(ms) if body.get("last") is True else sum(1 for x in ms if x.get("by") == "you"), m)
            still = (mid, v, (start + end) / 2)
        elif do == "name":
            m, label = next((x for x in ms if x["id"] == body["id"]), None), body.get("label")
            if m is None:
                return _bad(WORDS["moment_gone"])
            if not isinstance(label, str) or not label.strip() or "\x00" in label:
                return _bad()
            m.update(label=" ".join(label.split())[:80], named=True)
        elif do == "remove":
            at = next((i for i, x in enumerate(ms) if x["id"] == body["id"]), None)
            if at is None:
                return _bad(WORDS["moment_gone"])
            gone = ms.pop(at)
            rec.setdefault("removed", []).append({"moment": gone, "at": at, "when": time.time()})
        elif do == "restore":
            if any(x["id"] == body["id"] for x in ms):
                pass
            else:
                gone = [r for r in rec.get("removed") or [] if isinstance(r, dict) and isinstance(r.get("moment"), dict)
                        and r["moment"].get("id") == body["id"]]
                if not gone:
                    return _bad(WORDS["cant_put_back"])
                at = body.get("at", gone[-1].get("at", 0))
                at = int(at) if type(at) is int else int(gone[-1].get("at") or 0)
                ms.insert(max(0, min(at, len(ms))), gone[-1]["moment"])
                rec["removed"] = [r for r in rec["removed"] if r is not gone[-1]]
        else:
            m = next((x for x in ms if x["id"] == body["id"]), None)
            if m is None:
                return _bad(WORDS["moment_gone"])
            s_in, e_in = body.get("start"), body.get("end")
            if (s_in is not None and _num(s_in) is None) or (e_in is not None and _num(e_in) is None) or (s_in is None and e_in is None):
                return _bad()
            v = video_by_name(kit, m["video"], vids)
            length = float(v["facts"].get("length") or 0) if v else 0.0
            length = length or float(m["end"])
            start = _num(s_in) if s_in is not None else float(m["start"])
            end = _num(e_in) if e_in is not None else float(m["end"])
            if s_in is not None and e_in is not None:
                if start < 0 or not (MOMENT_MIN - 0.011 <= end - start <= MOMENT_MAX + 0.011):
                    return _bad(OUR_WORDS["trim_length"])
                if end > length:
                    start, end = max(0.0, start - (end - length)), length
            else:
                start = max(0.0, min(start, length - 0.5))
                if s_in is not None and e_in is None and end - start < MOMENT_MIN:
                    end = start + (float(m["end"]) - float(m["start"]))
                end = max(start + MOMENT_MIN, min(end, start + MOMENT_MAX, length))
                if end > length:
                    end = length
                    start = max(0.0, min(start, end - MOMENT_MIN))
            m.update(start=round(start, 2), end=round(end, 2), set=True)
            if m.get("by") == "you" and m.get("named") is not True and (not str(m.get("label") or "").strip() or str(m.get("label")).startswith(PICK_AT)):
                m["label"] = WORDS["your_pick_at"].replace("{t}", mmss(start))
        rec["moments"] = ms
        if shares(kit):
            cur, mid = reels.current(rec, REEL_FIRST), m["id"] if do == "add" else body["id"]
            one = next((x for x in ms if x["id"] == mid), None)
            if not rec.get("clips_shared") and do != "remove":
                share_clips(rec)
            elif do in ("add", "restore") and one:
                share_clips(rec, [one], cur)
            for vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
                if vid == cur or not isinstance(d.get("moments"), list):
                    continue
                if do == "name":
                    for x in d["moments"]:
                        if isinstance(x, dict) and x.get("id") == mid:
                            x.update(label=one["label"], named=True)
                elif do == "remove" and not _uses(d, mid):
                    d["moments"] = [x for x in d["moments"] if not (isinstance(x, dict) and x.get("id") == mid)]
        rec["moments_at"] = time.time()
        _stamp_names(rec, rows, stamp)
        save(kit, rec)
        out = moments_for_page(kit, rec, on_sheet, vids)
    if still:
        _moment_still(kit, *still)
    return 200, {"ok": True, "moments": out}


class NotThere(Exception):
    pass


def vault_member(kit, name):
    if not isinstance(name, str) or not name:
        return None
    return next((home for folder, home in vault_members(kit) if folder == name), None)


def source_clip(kit, from_kit, from_id):
    if not isinstance(from_kit, str) or not isinstance(from_id, str) or not MOMENT_ID.fullmatch(from_id):
        raise Refused("from")
    if from_kit == "":
        home, front = kit, ""
    else:
        home = vault_member(kit, from_kit)
        if home is None:
            raise NotThere(VAULT_OUR_WORDS["vault_not_in"])
        front = from_kit + "/"
    rec = load(home)
    for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
        if not isinstance(d, dict):
            continue
        for m in moments_of(d):
            if m["id"] == from_id and (from_kit or _from_of(m) is None):
                return m, front + re.sub(r"^Footage/", "", m["video"])
    raise NotThere(WORDS["moment_gone"])


def add_from(kit, pairs, reel=None, page_reel=None, page=False):
    if not is_vault_kit(kit):
        return _bad(VAULT_OUR_WORDS["vault_only"])
    vids = list_videos(kit)
    stills, added, already = [], [], []
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if not stamp:
            return _bad(kit_ready.words(kit), 404)
        if page_reel is not None and page_reel != reels.current(rec, REEL_FIRST):
            return _bad(OUR_WORDS["newer"], 409, why="newer")
        on_sheet = {x["n"] for x in rows}
        new = []
        try:
            sources = [(fk, fid) + source_clip(kit, fk, fid) for fk, fid in pairs]
        except Refused:
            return _bad()
        except NotThere as e:
            return _bad(str(e))
        try:
            turned = reels.turned(rec, reel or reels.current(rec, REEL_FIRST), REEL_LIVE, REEL_FIRST)
            turned.__enter__()
        except reels.Wrong as e:
            return _bad(str(e))
        try:
            ms = moments_of(rec)
            for fk, fid, src, vname in sources:
                if (fk == "" and any(m["id"] == fid for m in ms)) or \
                        any(_from_of(m) == {"kit": fk, "id": fid} for m in ms):
                    already.append((fk, fid))
                    continue
                v = video_by_name(kit, vname, vids)
                if v is None or v["facts"].get("refused"):
                    return _bad(VAULT_OUR_WORDS["vc_video_gone"])
                length = float(v["facts"].get("length") or 0)
                start, end = float(src["start"]), float(src["end"])
                if length:
                    end = min(end, length)
                if end - start < 0.5:
                    return _bad(VAULT_OUR_WORDS["vc_video_gone"])
                label = " ".join(str(src.get("label") or "").split())[:200]
                named = bool(label) and not label.startswith(PICK_AT)
                mine_n = sum(1 for m in ms if m.get("by") == "you") + 1
                mid = "u%d-%s" % (mine_n % 10000, hashlib.sha1(("%s|%s|%s|%s" % (fk, fid, v["name"], time.time())).encode("utf-8")).hexdigest()[:6])
                while any(m["id"] == mid for m in ms):
                    mid = "u%d-%s" % (mine_n % 10000, os.urandom(3).hex())
                m = {"id": mid, "video": "Footage/" + v["name"], "start": round(start, 2), "end": round(end, 2),
                     "label": label if named else WORDS["your_pick_at"].replace("{t}", mmss(start)), "photo": None,
                     "keep": True, "by": "you", "from": {"kit": fk, "id": fid}}
                if named:
                    m["named"] = True
                ms.insert(sum(1 for x in ms if x.get("by") == "you"), m)
                new.append(m)
                stills.append((mid, v, (start + end) / 2))
            if new:
                rec["moments"] = ms
                rec["moments_at"] = time.time()
        finally:
            turned.__exit__(None, None, None)
        if new:
            added = [m["id"] for m in new]
            _stamp_names(rec, rows, stamp)
            save(kit, rec)
        out = moments_for_page(kit, rec, on_sheet, vids) if page else None
    if page:
        for one in stills:
            _moment_still(kit, *one)
    res = {"ok": True, "added": added, "already": len(already)}
    if page:
        res["moments"] = out
    return 200, res


def vault_clips_for_page(kit):
    import vault
    if not is_vault_kit(kit):
        return None
    cat = vault.catalog(kit, photos=False)
    shoots = [{"kit": s["kit"], "name": s["name"], "clips": s["clips"], "thumb": s["thumb"], "own": s["group"] == "added"}
              for s in cat["shoots"] if s["clips"] and s["group"] != "added"]
    clips = [{"kit": c["kit"], "id": c["id"], "label": c["label"], "named": bool(c["named"]),
              "len": round(float(c["end"]) - float(c["start"]), 1), "text": vault.fold(c["text"])} for c in cat["clips"]]
    return {"ok": True, "shoots": shoots, "clips": clips, "everyday": sorted(vault.CLIP_EVERYDAY)}


_VP_KICKED = {}
VP_KICK_EVERY = 30.0


def vault_photos_for_page(kit):
    import vault
    import photo_words
    if not is_vault_kit(kit):
        return None
    cat = vault.catalog(kit, clips=False)
    shoots = [{"kit": s["kit"], "name": s["name"], "photos": s["photos"], "thumb": s["thumb"], "tagged": s.get("tagged", s["photos"])}
              for s in cat["shoots"] if s["photos"]]
    can = bool(photo_words.here())
    if can and any(s["tagged"] < s["photos"] for s in shoots):
        now = time.time()
        if now - _VP_KICKED.get(str(kit), 0) > VP_KICK_EVERY:
            _VP_KICKED[str(kit)] = now
            photo_words.opened(kit)
    return {"ok": True, "shoots": shoots, "can": can, "getting": photo_words.WORDS["getting"],
            "photos": [_vault_photo_for_page(vault, x) for x in cat["photos"]],
            "getting_cloud": _getting_cloud(kit),
            "everyday": sorted(vault.EVERYDAY)}


def _vault_photo_for_page(vault, x):
    one = {"n": x["n"], "kit": x["kit"], "text": vault.fold(x["text"])}
    if x.get("at"):
        one["at"] = x["at"]
    return one


def _getting_cloud(kit):
    try:
        import vault_points
        return vault_points.getting(kit)
    except (Exception, SystemExit):
        return ""


_VSTILL_ASKED = set()


def vault_still_file(kit, from_kit, from_id):
    try:
        src, vname = source_clip(kit, from_kit, from_id)
    except (Refused, NotThere):
        return None

    def first_jpg(d):
        try:
            hit = sorted(f for f in _listing(d) if f.lower().endswith(".jpg") and not f.startswith(".")) if d.is_dir() else []
        except OSError:
            hit = []
        return d / hit[0] if hit else None
    home = vault_member(kit, from_kit) if from_kit else kit
    if home is not None:
        got = first_jpg(foot_work(home) / "moments" / from_id)
        if got:
            return got
    name = "x-" + hashlib.sha1((from_kit + "|" + from_id).encode("utf-8")).hexdigest()[:12]
    got = first_jpg(foot_work(kit) / "moments" / name)
    if got:
        return got
    tag = (str(kit), name)
    if tag not in _VSTILL_ASKED:
        v = video_by_name(kit, vname)
        if v is not None and not v["facts"].get("refused") and _video().can_look():
            _VSTILL_ASKED.add(tag)
            _queue(("still", kit, name, v, (float(src["start"]) + float(src["end"])) / 2))
    return None


def open_footage(kit):
    if is_pointing(kit):
        return 200, {"ok": False, "words": KP_WORDS["add_footage"]}
    if not footage_ok(kit):
        arrange.log("reel page: the shoot's Footage folder is a link or not a folder, so it isn't opened")
        return 200, {"ok": False, "words": WORDS["cant_open"]}
    d = footage_dir(kit)
    try:
        d.mkdir(exist_ok=True)
    except OSError:
        return 200, {"ok": False, "words": WORDS["cant_open"]}
    ok, note = _open_folder(d)
    if not ok:
        arrange.log(f"reel page: the Footage folder couldn't be opened: {str(note)[:200]}")
        return 200, {"ok": False, "words": WORDS["cant_open"]}
    w = pc_words(WORDS["footage_open"])
    if note == "behind":
        first, rest = w.split(". ", 1)
        w = first + OUR_WORDS["behind"] + " " + rest
    return 200, {"ok": True, "words": w}


def footage_for_page(kit, read_only=False):
    coming = []
    vids = list_videos(kit, coming, members=not read_only)
    if read_only:
        try:
            clips = moments_for_page(kit, load(kit), set(), vids) if shares(kit) else []
        except (RecordUnreadable, OSError):
            clips = []
        return {"ok": True, "folder": footage_dir(kit).is_dir() and footage_ok(kit), "videos": videos_for_page(kit, vids, coming),
                "moments": clips, "claude_bts": []}
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
    on_sheet = {x["n"] for x in rows}
    return {"ok": True, "folder": footage_dir(kit).is_dir() and footage_ok(kit), "videos": videos_for_page(kit, vids, coming),
            "moments": moments_for_page(kit, rec, on_sheet, vids), "claude_bts": _bts_of(rec, on_sheet)}


def default_sel(style, ms):
    ok = [m for m in ms if m.get("keep") is not False]
    pool = ok or ms
    if style == "first":
        return [m["id"] for m in pool[:1]]
    if style == "bookends":
        return [m["id"] for m in ([pool[0], pool[-1]] if len(pool) > 1 else pool[:1])]
    if style == "reveal":
        return [m["id"] for m in ms if m.get("photo")][:2]
    if style == BROLL_STYLE:
        return [m["id"] for m in pool[:4]]
    return [m["id"] for m in pool[:2]]


def style_of(saved):
    st = (saved or {}).get("style")
    return st if st in STYLES or st == BROLL_STYLE else "first"


def chosen_clips(saved, ms):
    style = style_of(saved)
    sel = saved.get("sel") if isinstance(saved.get("sel"), dict) else {}
    ids = sel.get(style) if isinstance(sel.get(style), list) else default_sel(style, ms)
    if saved.get("inorder") is True:
        have = {m["id"] for m in ms}
        return [i for n, i in enumerate(ids) if i in have and i not in ids[:n]]
    return [m["id"] for m in ms if m["id"] in ids]


class NoFootage(Exception):
    pass


def layout_of(v, clips, nums):
    if not isinstance(v, list) or not v:
        return None
    want = set(["c:" + str(c) for c in clips] + ["p:%d" % n for n in nums])
    left = [x for x in v if isinstance(x, str) and x in want]
    if set(left) != want or any(left.count(x) > (2 if x[0] == "c" else 1) for x in want):
        return None
    return left


def _layout(v):
    if v is None:
        return None
    if not isinstance(v, list) or len(v) > MAX_PICKS + 2 * MAX_CLIPS or any(v.count(x) > (2 if str(x)[:2] == "c:" else 1) for x in v):
        raise Refused("layout")
    for x in v:
        if not isinstance(x, str) or not (re.fullmatch(r"p:[0-9]{1,5}", x) or (x.startswith("c:") and MOMENT_ID.fullmatch(x[2:]))):
            raise Refused("layout")
    return list(v)


OWN_MOST, OWN_LEAST = 3600.0, 0.2


def _lens(v):
    if v is None:
        return None
    if not isinstance(v, dict) or len(v) > MAX_PICKS + MAX_CLIPS + 40:
        raise Refused("lens")
    out = {}
    for k, x in v.items():
        clip = isinstance(k, str) and k.startswith("c:") and MOMENT_ID.fullmatch(k[2:])
        if not (clip or (isinstance(k, str) and re.fullmatch(r"p:[0-9]{1,5}", k))) or not isinstance(x, dict) or not x or set(x) - ({"d", "s", "b"} if clip else {"d"}):
            raise Refused("lens")
        for name, lo, hi in (("d", OWN_LEAST, OWN_MOST), ("b", OWN_LEAST, OWN_MOST), ("s", 0.0, 36000.0)):
            n = x.get(name)
            if name in x and (type(n) not in (int, float) or n != n or not lo - 1e-6 <= n <= hi):
                raise Refused("lens")
        out[k] = {n: round(float(x[n]), 3) for n in x}
    return out


def footage_order(kit, rec, style, clips, order, on_sheet, vids=None, kept=False, layout=None):
    small_ok = kept
    ms = moments_of(rec)
    if not ms:
        raise NoFootage(WORDS["no_moments"].replace("{_}", ""))
    if isinstance(clips, list):
        by_id = {m["id"]: m for m in ms}
        kept = [by_id[i] for n, i in enumerate(clips) if i in by_id and i not in clips[:n]]
    else:
        kept = [m for m in ms if m.get("keep", True) is not False] or ms
        if style in ("backforth", "reveal"):
            kept = kept[:2]
    if not kept:
        raise NoFootage(WORDS["select_clips"])
    if style not in STYLES and style != BROLL_STYLE:
        raise NoFootage(WORDS["pick_style"])
    vids = vids if vids is not None else list_videos(kit)
    entries, tokens = [], []

    def clip(m):
        v = video_by_name(kit, m["video"], vids)
        if v is None or v["facts"].get("refused"):
            raise NoFootage(WORDS["video_not_here"])
        if v.get("kp") and v.get("away") and not (small_ok and _kept_copy(kit, v) is not None):
            raise NoFootage(v["away"])
        f = v["facts"]
        dur = max(0.5, float(m["end"]) - float(m["start"]))
        entries.append({"path": str(v["path"]), "src": round(float(m["start"]), 2), "seconds": round(dur, 2),
                        "w": int(f.get("w") or 0), "h": int(f.get("h") or 0), "length": float(f.get("length") or 0),
                        "moment": m["id"], "key": v.get("key")})
        tokens.append("c%d" % len(entries))

    def photo(n, mark=""):
        if n not in on_sheet:
            raise NoFootage(WORDS["photo_not_here"].replace("{n}", str(n)))
        tokens.append("%d%s" % (n, mark))

    own = layout_of(layout, [m["id"] for m in kept], [n for n, _h in order])
    if own:
        by, mark = {m["id"]: m for m in kept}, dict(order)
        for x in own:
            if x.startswith("c:"):
                clip(by[x[2:]])
            else:
                photo(int(x[2:]), mark[int(x[2:])])
    elif style == "first":
        clip(kept[0])
        for n, h in order:
            photo(n, h)
    elif style == "reveal":
        pairs = [m for m in kept if m.get("photo")]
        if not pairs:
            raise NoFootage(WORDS["reveal_none"].replace("{_}", ""))
        used = set()
        for m in pairs:
            clip(m)
            photo(int(m["photo"]), "+")
            used.add(int(m["photo"]))
        for n, h in order:
            if n not in used:
                photo(n, h)
    elif style == BROLL_STYLE:
        for m in kept:
            clip(m)
    elif style == "backforth":
        rest = list(order)
        for m, many in zip(kept, between(len(kept), len(rest))):
            clip(m)
            for _ in range(many):
                photo(*rest.pop(0))
    else:
        clip(kept[0])
        for n, h in order:
            photo(n, h)
        clip(kept[-1] if len(kept) > 1 else kept[0])
    return ",".join(tokens), entries


def _sel(v):
    if not isinstance(v, dict):
        raise Refused("sel")
    out = {}
    for k, ids in v.items():
        if (k not in STYLES and k != BROLL_STYLE) or not isinstance(ids, list) or len(ids) > MAX_CLIPS:
            raise Refused("sel")
        if any(not isinstance(x, str) or not MOMENT_ID.fullmatch(x) for x in ids):
            raise Refused("sel")
        out[k] = list(ids)
    return out


def _onscreen(v):
    if not isinstance(v, dict) or set(v) - {"text", "font", "style", "pos", "x", "y", "size", "hold"}:
        raise Refused("onscreen")
    text = _text(v.get("text", ""), ONSCREEN_TEXT_MAX)
    font, style = v.get("font", OS_FONTS[0]), v.get("style", OS_STYLES[0])
    if font not in OS_FONTS or style not in OS_STYLES or v.get("pos", "custom") != "custom" or v.get("hold", "all") != "all":
        raise Refused("onscreen")

    def num(key, lo, hi, default):
        x = v.get(key, default)
        if type(x) not in (int, float) or x != x or not lo <= x <= hi:
            raise Refused("onscreen")
        return round(float(x), 3)
    return {"text": text, "font": font, "style": style, "pos": "custom", "x": num("x", OS_X[0], OS_X[1], 0.5),
            "y": num("y", OS_Y[0], OS_Y[1], 0.24), "size": num("size", OS_SIZE[0], OS_SIZE[1], 1.0), "hold": "all"}


TEXT_FONTS = ("clean", "bold", "type", "hand")
TEXT_LINES_MOST = 40


def between(clips, photos):
    if clips < 1:
        return []
    w = [8 if i % 2 == 0 else 13 for i in range(clips)]
    w[-1] = 15
    got, so_far, done = [], 0, 0
    for x in w:
        so_far += x
        to = (2 * photos * so_far + sum(w)) // (2 * sum(w))
        got.append(to - done)
        done = to
    while photos >= clips and 0 in got:
        got[got.index(0)] += 1
        got[got.index(max(got))] -= 1
    return got


TEXT_FACES = (("Serif", (("Cormorant Garamond", "CormorantGaramond-Regular"), ("Fraunces", "Fraunces-Regular"))),
              ("Sans", (("DM Sans", "DMSans-Regular"), ("Inter", "Inter-Regular"), ("Montserrat", "Montserrat-Regular"))))
TEXT_FILES = tuple(f for _, fs in TEXT_FACES for _n, f in fs)


def _named_font(v):
    return any(v == n for _, fs in TEXT_FACES for n, _f in fs)


def text_fonts():
    return {"groups": [{"name": g, "fonts": [{"name": n, "file": f} for n, f in fs if (FONT_DIR / f"{f}.ttf").is_file()]} for g, fs in TEXT_FACES]}


def _texts(v):
    if not isinstance(v, dict) or set(v) - {"lines", "x", "y", "size", "font"}:
        raise Refused("texts")
    lines = v.get("lines") or []
    if not isinstance(lines, list) or len(lines) > TEXT_LINES_MOST:
        raise Refused("texts")
    key = re.compile(r"(p:\d{1,5}|c:[A-Za-z0-9_-]{1,40})")
    out = []
    for x in lines:
        if not isinstance(x, dict) or set(x) - {"t", "from", "to", "r"}:
            raise Refused("texts")
        t = re.sub(r"\s+", " ", _text(x.get("t", ""), 120)).strip()
        a, b, r = x.get("from"), x.get("to", x.get("from")), x.get("r", 0)
        if not t or not isinstance(a, str) or not isinstance(b, str) or not key.fullmatch(a) or not key.fullmatch(b) \
                or type(r) is not int or not 0 <= r < TEXT_LINES_MOST:
            raise Refused("texts")
        out.append({"t": t[:80], "from": a, "to": b, "r": r})
    font = v.get("font", TEXT_FONTS[0])
    if not isinstance(font, str):
        raise Refused("texts")
    if font not in TEXT_FONTS and not _named_font(font):
        font = TEXT_FONTS[0]

    def num(k, lo, hi, d):
        n = v.get(k, d)
        if type(n) not in (int, float) or n != n or not lo <= n <= hi:
            raise Refused("texts")
        return round(float(n), 3)
    return {"lines": out, "x": num("x", 0.05, 0.95, 0.5), "y": num("y", 0.05, 0.95, 0.16), "size": num("size", 0.4, 3.0, 1.0), "font": font}


MIX_OF = re.compile(r"[0-9a-f]{12}\|(?:\d{1,6}(?:\.\d{1,6})?-\d{1,6}(?:\.\d{1,6})?)?")


def _settled(v):
    if not isinstance(v, dict) or set(v) - {"v", "start", "of"} or v.get("v") is None:
        raise Refused("mix")
    n, start, of = _mix(v["v"]), _song_start(v.get("start")), v.get("of", "")
    if start is None:
        return {"v": n, "start": None, "of": ""}
    if not isinstance(of, str) or not MIX_OF.fullmatch(of):
        raise Refused("mix")
    return {"v": n, "start": round(start, 3), "of": of}


def settled(saved):
    v = saved.get("mix") if isinstance(saved, dict) else None
    for x in (v, {"v": v.get("v")} if isinstance(v, dict) else None):
        try:
            return _settled(x)
        except Refused:
            pass
    return None


def settled_start(kit, saved):
    mix, sid = settled(saved), (saved or {}).get("song")
    if not mix or mix["start"] is None or not isinstance(sid, str) or not mix["of"].startswith(sid + "|"):
        return None
    cut = mix["of"].partition("|")[2]
    tr = song_trim(kit, sid)
    same = [round(float(x), 2) for x in cut.split("-")] == [round(x, 2) for x in tr] if cut and tr else not cut and not tr
    return mix["start"] if same else None


def _feel(v):
    v = re.sub(r"\s+", " ", _text(v, 200)).strip()
    if len(v) > 40:
        raise Refused("feel")
    return v


SAVE_FIELDS = {
    "picks": lambda v, kit, ons: _picks(v, ons),
    "mine": lambda v, kit, ons: v if type(v) is bool else _no("mine"),
    "mine_picks": lambda v, kit, ons: None if v is None else _picks(v, ons),
    "song": lambda v, kit, ons: _song(v, kit),
    "vibe": lambda v, kit, ons: v if v in VIBES else _no("vibe"),
    "footage": lambda v, kit, ons: v if v is None or type(v) is bool else _no("footage"),
    "style": lambda v, kit, ons: v if v in STYLES or v == BROLL_STYLE else _no("style"),
    "sel": lambda v, kit, ons: _sel(v),
    "ask": lambda v, kit, ons: _text(v, 600),
    "feel": lambda v, kit, ons: _feel(v),
    "vault_ask": lambda v, kit, ons: _text(v, VAULT_ASK_MAX),
    "photo_ask": lambda v, kit, ons: _text(v, PHOTO_ASK_MAX),
    "kind": lambda v, kit, ons: v if v in KINDS else _no("kind"),
    "layout": lambda v, kit, ons: _layout(v),
    "lens": lambda v, kit, ons: _lens(v),
    "inorder": lambda v, kit, ons: v if isinstance(v, bool) else _no("inorder"),
    "mix": lambda v, kit, ons: _settled(v),
    "direct": lambda v, kit, ons: _text(v, DIRECT_MAX),
    "timing_ask": lambda v, kit, ons: _text(v, FEEDBACK_MAX),
    "likes_ask": lambda v, kit, ons: _text(v, FEEDBACK_MAX),
    "onscreen": lambda v, kit, ons: _onscreen(v),
    "texts": lambda v, kit, ons: _texts(v),
}


def _no(what):
    raise Refused(what)


def _bad(words=NOT_UNDERSTOOD, code=400, **more):
    d = {"ok": False, "words": words}
    d.update(more)
    return code, d


def _other_reel(body, rec):
    got = body.get("reel")
    return got is not None and got != reels.current(rec, REEL_FIRST)


def save_from_page(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "stamp", "base", "page", "saved", "reel"}:
        return _bad()
    if "reel" in body and not (isinstance(body["reel"], str) and reels.ID.fullmatch(body["reel"])):
        return _bad()
    base, page, sent = body.get("base"), body.get("page"), body.get("saved")
    if type(base) is not int or base < 0 or not isinstance(page, str) or not PAGE_ID.fullmatch(page):
        return _bad()
    if not isinstance(sent, dict) or not sent or set(sent) - set(SAVE_FIELDS):
        return _bad()
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if not stamp:
            return _bad(kit_ready.words(kit), 404)
        if body.get("stamp") != stamp:
            return _bad(OUR_WORDS["photos_changed"], 409, why="photos")
        other = _other_reel(body, rec)
        on_sheet = {x["n"] for x in rows}
        stored = rec.get("saved") if isinstance(rec.get("saved"), dict) else {}
        try:
            clean = {}
            for k, v in sent.items():
                if k == "song" and isinstance(v, str) and v and v == stored.get("song"):
                    clean[k] = v
                else:
                    clean[k] = SAVE_FIELDS[k](v, kit, on_sheet)
        except Refused:
            return _bad()
        longest = len(assistant_pick(kit, rec, None, on_sheet))
        for key in ("picks", "mine_picks"):
            if isinstance(clean.get(key), list) and len(clean[key]) > max(MAX_PICKS, longest, len(stored.get(key) or [])):
                return _bad(OUR_WORDS["too_many"], 400, why="many")
        rev = int(rec.get("rev") or 0)
        if not other and all(stored.get(k) == v for k, v in clean.items()):
            return 200, {"ok": True, "rev": rev}
        src = rec.get("from") if isinstance(rec.get("from"), dict) else {}
        own = src.get("page") == page and src.get("base") == base
        if not other and not (REV_CHECK and base != rev and not own):
            new = dict(stored)
            new.update(clean)
            new["updated"] = time.time()
            rec["saved"] = new
            rec["rev"] = rev + 1
            rec["from"] = {"page": page, "base": base}
            _stamp_names(rec, rows, stamp)
            save(kit, rec)
            _put_back_seen(kit)
            return 200, {"ok": True, "rev": rev + 1}
    st = state(kit)
    return _bad(OUR_WORDS["newer"], 409, why="newer", state=st)


_JOB_ROUTE = threading.RLock()


def job_path(kit):
    return kit / ".kit" / JOB


def job_lock_path(kit):
    return kit / ".kit" / JOB_LOCK


def read_job(kit):
    try:
        j = json.loads(job_path(kit).read_text(encoding="utf-8"))
        return j if isinstance(j, dict) else None
    except (OSError, ValueError):
        return None


def write_job(kit, j):
    arrange.write_whole(job_path(kit), j)


def job_running(kit):
    try:
        arrange.make_folder(job_lock_path(kit).parent)
        with open(job_lock_path(kit), "a", encoding="utf-8") as f:
            got = this_computer.try_lock(f, shared=True)
            if got is False:
                return True
            if got:
                this_computer.unlock(f)
                return False
    except OSError:
        pass
    j = read_job(kit) or {}
    if j.get("state") not in ("queued", "running"):
        return False
    return time.time() - float(j.get("t0") or j.get("t") or 0) < MAKE_LIMIT + 60 and arrange._pid_alive(j.get("pid"))


def job_for_page(kit):
    _settle_video(kit)
    j, running = None, False
    for _ in range(4):
        j = read_job(kit)
        if not j or j.get("state") not in ("queued", "running"):
            break
        running = job_running(kit)
        if read_job(kit) == j:
            break
    if not j or not isinstance(j.get("id"), str) or j.get("state") not in ("queued", "running", "done", "problem"):
        return None
    state, problem = j["state"], j.get("problem")
    video = bool(j.get("video"))
    if state in ("queued", "running"):
        began = float(j.get("t0") or 0)
        if began and time.time() - began > (VIDEO_LIMIT if video else MAKE_LIMIT) + JOB_GRACE:
            state, problem = "problem", (OUR_WORDS["video_too_long"] if video else WORDS["too_long"])
        elif not running and (state == "running" or j.get("pid") or time.time() - float(j.get("t") or 0) > JOB_BOOT):
            state, problem = "problem", (OUR_WORDS["video_interrupted"] if video else OUR_WORDS["interrupted"])
        if state == "problem" and not video:
            made = _made_by(kit, j["id"])
            if made:
                problem = OUR_WORDS["interrupted_made"].replace("{project}", made)
    note = j.get("placing")
    if state == "problem" and video and isinstance(note, dict) and isinstance(note.get("name"), str):
        problem = OUR_WORDS["video_unsure"].replace("{file}", note["name"])
    words = [w for w in (j.get("words") or []) if isinstance(w, str)]
    out = {"id": j["id"], "state": state, "dry": bool(j.get("dry")), "project": j.get("project") if state == "done" else None,
           "words": words if state == "done" else [], "problem": problem if state == "problem" else None,
           "short_song": bool(j.get("short_song")) and state == "problem"}
    if video:
        out["kind"] = "video"
        if state == "done":
            out["video"] = j.get("video") if isinstance(j.get("video"), str) else None
            out["seconds"] = j.get("seconds")
    if state == "done" and not j.get("dry") and j.get("capcut_say"):
        out["capcut_say"] = j["capcut_say"]
    return out


def _made_by(kit, jid):
    try:
        st = json.loads((kit / ".kit" / JOB_STATUS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(st, dict) and st.get("for") == jid and st.get("ok") and not st.get("dry") and isinstance(st.get("project"), str):
        return st["project"]
    return None


def made_for(m):
    v = m.get("version") if isinstance(m, dict) else None
    return v if isinstance(v, str) and reels.ID.fullmatch(v) else reels.FIRST_ID


def mix_number(made, picks, vibe, style, which):
    return sum(1 for m in made or [] if isinstance(m, dict) and m.get("picks") == picks and m.get("vibe") == vibe
               and m.get("footage") == style and made_for(m) == which)


def capcut_say(st):
    if st.get("listed") or st.get("left_to_capcut") or ("listed" not in st and "waiting" not in st):
        return WORDS["open_capcut_say"]
    return _capcut_words("waiting" if st.get("waiting") else "not_listed")


def _picks_text(lst):
    return ",".join(f"{x['n']}{x['h']}" for x in lst)


def _mix(v):
    if v is None:
        return None
    if type(v) is not int or not 0 <= v <= MIX_MOST:
        raise Refused("variation")
    return v


def _song_start(v):
    if v is None:
        return None
    if type(v) not in (int, float) or v != v or not 0 <= v <= 36000:
        raise Refused("song_start")
    return float(v)


def _ask_from_page(body, kit, allowed):
    if set(body) - allowed:
        return _bad()
    if "reel" in body and not (isinstance(body["reel"], str) and reels.ID.fullmatch(body["reel"])):
        return _bad()
    rows = arrange.sheet_rows(kit)
    if not has_list(kit, rows):
        return _bad(kit_ready.words(kit), 404)
    if body.get("stamp") != arrange.sheet_stamp(kit):
        return _bad(OUR_WORDS["photos_changed"], 409, why="photos")
    on_sheet = {x["n"] for x in rows}
    footage, style, clips = body.get("footage", False), body.get("style", "first"), body.get("clips")
    if type(footage) is not bool or (style not in STYLES and style != BROLL_STYLE):
        return _bad()
    broll = footage and style == BROLL_STYLE
    try:
        picks = _picks(body.get("picks"), on_sheet)
        variation, start = _mix(body.get("variation")), _song_start(body.get("song_start"))
        layout, lens = _layout(body.get("layout")), _lens(body.get("lens"))
    except Refused:
        return _bad()
    if not picks and not broll:
        return _bad(WORDS["pick_photos"])
    if len(picks) > MAX_PICKS:
        return _bad(OUR_WORDS["too_many"], 400, why="many")
    vibe = body.get("vibe")
    if vibe not in VIBES:
        return _bad(WORDS["pick_vibe"])
    song = body.get("song")
    if song is not None and (not isinstance(song, str) or (song and not SONG_ID.fullmatch(song))):
        return _bad()
    if song and song not in song_ids(kit):
        return _bad(WORDS["song_gone"], 400, why="song")
    if clips is not None and (not isinstance(clips, list) or len(clips) > MAX_CLIPS
                              or any(not isinstance(x, str) or not MOMENT_ID.fullmatch(x) for x in clips)):
        return _bad()
    with arrange.locked(lock_path(kit)):
        page_rec = load_strict(kit)
    if _other_reel(body, page_rec):
        return _bad(OUR_WORDS["newer"], 409, why="newer", state=state(kit))
    if footage and not moments_of(page_rec):
        return _bad(WORDS["no_moments"].replace("{_}", ""), 400, why="footage")
    which = {"reel": reels.current(page_rec, REEL_FIRST)} if reels.several(page_rec) else {}
    ask = {"picks": _picks_text(picks), "song": song, "vibe": vibe, "stamp": body.get("stamp"),
           "footage": style if footage else None, "clips": list(clips) if footage and clips is not None else None, **which}
    if layout and footage and not broll:
        ask["layout"] = layout
    if lens:
        ask["lens"] = lens
    if variation is not None:
        ask["variation"] = variation
    if start is not None:
        ask["song_start"] = start
    return ask, page_rec


def _points_stop(kit, page_rec, ask):
    why = make_gate(kit, page_rec, ask)
    return _bad(why, 409, why="drive") if why else None


def start_make(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    got = _ask_from_page(body, kit, {"kit", "stamp", "picks", "song", "vibe", "test", "footage", "style", "clips", "reel",
                                     "variation", "song_start", "layout", "lens"})
    if not isinstance(got[0], dict):
        return got
    ask, page_rec = got
    if ask.get("song") is None:
        return _bad(re.sub(r"<[^>]+>", "", WORDS["need_song_html"]), 400, why="song")
    test = body.get("test", False)
    if type(test) is not bool:
        return _bad()
    ask["dry"] = test
    stop = None if test else _points_stop(kit, page_rec, ask)
    if stop:
        return stop
    with _JOB_ROUTE:
        j = read_job(kit) or {}
        if job_running(kit) or (j.get("state") == "queued" and not j.get("pid") and time.time() - float(j.get("t") or 0) < JOB_BOOT):
            words = OUR_WORDS["video_making"] if j.get("video") else OUR_WORDS["already_making"]
            return 409, {"ok": False, "words": words, "why": "making", "job": job_for_page(kit)}
        jid = os.urandom(6).hex()
        write_job(kit, {"id": jid, "state": "queued", "t": time.time(), "dry": test, "ask": ask})
        try:
            arrange.HOME.mkdir(parents=True, exist_ok=True)
            with open(arrange.LOG, "a", encoding="utf-8") as out:
                this_computer.popen_detached([sys.executable, str(HERE / "reel_page.py"), "job", str(kit), "--id", jid],
                                             stdout=out, stderr=subprocess.STDOUT, **arrange._child_env())
        except OSError as e:
            arrange.log(f"reel page: the reel's job could not be started: {e}")
            write_job(kit, {"id": jid, "state": "problem", "t": time.time(), "dry": test, "problem": WORDS["went_wrong_make"]})
        return 200, {"ok": True, "job": job_for_page(kit)}


def her_plan_line(p):
    w = WORDS
    fill = lambda text, **kw: re.sub(r"\{(\w+)\}", lambda m: str(kw.get(m.group(1), m.group(0))), text)
    clips, photos = int(p.get("clips") or 0), int(p.get("photos") or 0)
    what = (fill(w["plan_clip" if clips == 1 else "plan_clips"], n=clips) + w["plan_and"] if clips else "")
    what += fill(w["one_photo" if photos == 1 else "photos"], n=photos)
    line = w["plan_start"] + what + fill(w["plan_body_own" if p.get("own") else "plan_body"], secs=f"{float(p.get('length') or 0):.1f}")
    if p.get("song"):
        f = float(p.get("song_from") or 0)
        line += fill(w["plan_tempo"], bpm=round(float(p.get("tempo") or 0)))
        line += (w["plan_top"] if f < 1 else fill(w["plan_in"], s=f"{f:.0f}")) + "."
    else:
        line += w["plan_no_song"] + (w["plan_own_sound"] if clips else ".")
    return line


_PATHISH = re.compile(r"(/[^\s/]+){2,}|~/|[A-Za-z]:[\\/]|\\\\")


def _no_path(line, known):
    for k in sorted({str(x) for x in known if x}, key=len, reverse=True):
        if k and k in line:
            line = line.replace(k, Path(k).name)
    line = re.sub(r"\s*\([^()]*[/\\][^()]*\)", "", line)
    return None if _PATHISH.search(line) else line


def _her_lines(out, dry, plan, known):
    lines = [ln.strip() for ln in (out or "").splitlines() if ln.strip()]
    keep = [w for w in lines if (w.startswith(HER_KINDS) or " clip from " in w) and not w.startswith(NOT_SHOWN)]
    if dry:
        keep = [w for w in keep if not w.startswith(("Dry run", "Made"))]
    else:
        keep = [w for w in keep if w.startswith(SHOWN_MADE)]
    if PLAN_WORDS == "short" and plan:
        keep = [her_plan_line(plan) if w.startswith("Plan:") else w for w in keep]
    return [x for x in (_no_path(w, known) for w in keep) if x]


def _problem(out, known):
    lines = [w.strip() for w in (out or "").splitlines() if w.strip()]
    stop = next((w for w in lines if w.startswith("STOP")), None) or (lines[-1] if lines else "")
    stop = re.sub(r"^STOP:\s*", "", stop)
    return (_no_path(stop, known) if stop else None) or WORDS["went_wrong_make"]


def _hold_make_lock(deadline):
    try:
        arrange.HOME.mkdir(parents=True, exist_ok=True)
        f = open(MAKE_LOCK, "a", encoding="utf-8")
    except OSError:
        return "none"
    while True:
        got = this_computer.try_lock(f)
        if got:
            return f
        if got is None:
            f.close()
            return "none"
        if time.time() > deadline:
            f.close()
            return None
        time.sleep(0.25)


_CHILD = []


def _run_bounded(cmd, timeout, **kw):
    p = this_computer.popen_detached(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace", **kw)
    _CHILD.append(p)
    try:
        out, err = p.communicate(timeout=max(1.0, timeout))
    except subprocess.TimeoutExpired:
        this_computer.stop_tree(p.pid)
        try:
            p.communicate(timeout=10)
        except (subprocess.TimeoutExpired, OSError, ValueError):
            pass
        raise
    finally:
        if p in _CHILD:
            _CHILD.remove(p)
    return p.returncode, out, err


def _pick_numbers(picks):
    out = []
    for x in str(picks or "").split(","):
        x = x.strip().rstrip("+-")
        if x.isdigit():
            out.append(int(x))
    return out


def _pointed_clip_ids(kit, page_rec, ask):
    try:
        vids = {arrange._nfc(v["name"]).casefold(): v["pt"] for v in list_videos(kit, members=False) if v.get("pt")}
        if not vids:
            return []
        out = []
        for m in moments_of(page_rec):
            i = vids.get(arrange._nfc(re.sub(r"^Footage/", "", m["video"])).casefold())
            if i and i not in out:
                out.append(i)
        return out
    except (Exception, SystemExit):
        return []


def project_name(kit):
    try:
        vs, cur = reel_names(kit)
        name = next((v["name"] for v in vs if v["id"] == cur), "") or REEL_FIRST
    except (Exception, SystemExit):
        name = REEL_FIRST
    base = f"{look.kit_shown(kit.name)} \u00b7 {name}"
    try:
        taken = {str(p).casefold() for p in made_projects(load(kit), kit_mod.load_rec(kit)).values() if isinstance(p, str)}
    except (Exception, SystemExit):
        taken = set()
    try:
        store = _reel_module("capcut").default_store()
        if store.is_dir():
            taken |= {f.name.casefold() for f in store.iterdir()}
    except (Exception, SystemExit):
        pass
    cand, n = base, 2
    while cand.casefold() in taken and n < 100:
        cand = f"{base} ({n})"
        n += 1
    return cand


def _make(kit, ask, jid, t0, preview=False, work=None, limit=None):
    deadline = t0 + (limit if limit else (PREVIEW_LIMIT if preview else MAKE_LIMIT))
    rec_kit = kit_mod.load_rec(kit)
    photos = kit_mod.photos_dir(kit, rec_kit)
    short = short_name(kit.name)
    known = [kit, photos]
    song, song_name, beats = None, "", None
    if ask.get("capcut_song"):
        song_name = ask["capcut_song"]
    elif ask.get("song"):
        s = song_by_id(kit, ask["song"], rec_kit)
        if s is None:
            return {"state": "problem", "problem": WORDS["song_gone"]}
        song_name = s["path"].name
        if s["kind"] == "video":
            got, why = sound_for(kit, s, deadline)
            if not got:
                return {"state": "problem", "problem": why}
            song = got
        else:
            song = s["path"]
        src, song = song, song_for_reel(kit, ask["song"], song)
        known += [song]
        beats = ask["beats"] if isinstance(ask.get("beats"), dict) else song_beats(kit, s)
        if beats:
            beats = beats_from(beats, *_cut_of(kit, ask["song"], src, song))
            beats = beats if len(beats["time"]) >= BEATS_LEAST else None
    reel = _reel_module("reel")
    capcut = _reel_module("capcut")
    picks = ask["picks"]
    with arrange.locked(lock_path(kit)):
        page_rec = load_strict(kit)
    which = ask.get("reel") if isinstance(ask.get("reel"), str) else reels.current(page_rec, REEL_FIRST)
    try:
        page_rec = as_reel(page_rec, which)
    except reels.Wrong:
        return {"state": "problem", "problem": reels.GONE}
    if not preview and not ask.get("dry"):
        why = make_gate(kit, page_rec, ask)
        if why:
            return {"state": "problem", "problem": why}
    made = page_rec.get("made") or []
    style = ask.get("footage") if ask.get("footage") in STYLES or ask.get("footage") == BROLL_STYLE else None
    variation = ask["variation"] if isinstance(ask.get("variation"), int) else mix_number(made, picks, ask["vibe"], style, which)
    rows = arrange.sheet_rows(kit)
    if not has_list(kit, rows) or arrange.sheet_stamp(kit) != ask.get("stamp"):
        return {"state": "problem", "problem": OUR_WORDS["photos_changed"]}
    listing = [{"n": x["n"], "file": str(photos / arrange.photo_name(x)), "w": x.get("w") or 0, "h": x.get("h") or 0,
                "way": x.get("way") or ""} for x in rows]
    if kit_mod.is_vault(rec_kit):
        import vault
        if not preview and not ask.get("dry"):
            stuck = vault.use(kit, _pick_numbers(picks), _pointed_clip_ids(kit, page_rec, ask))
            if not stuck["ok"]:
                return {"state": "problem", "problem": stuck["words"]}
        for one, x in zip(listing, vault.with_files(kit, rows)):
            one["file"] = x["file"]
    elif is_pointing(kit):
        import kit_points
        for one, x in zip(listing, kit_points.with_files(kit, rows)):
            one["file"] = x["file"]
    work = (kit / ".kit" / (work or PREVIEW_WORK)) if preview else (reel.kit_workdir(kit) or reel.workdir(rec_kit.get("name") or short, str(photos)))
    work.mkdir(parents=True, exist_ok=True)
    arrange.write_whole(work / "photos.json", {"folder": str(photos), "photos": listing})
    tokens, clip_list = picks, None
    if style:
        order = [(int(x.rstrip("+-")), x[-1] if x[-1] in "+-" else "") for x in picks.split(",") if x]
        try:
            tokens, clip_list = footage_order(kit, page_rec, style, ask.get("clips"), order, {x["n"] for x in rows},
                                              kept=preview and work.name == PREVIEW_WORK, layout=ask.get("layout"))
        except NoFootage as e:
            return {"state": "problem", "problem": str(e)}
        arrange.write_whole(work / "clips.json", {"clips": clip_list})
        known += [footage_dir(kit)]
        if is_pointing(kit):
            known += [c["path"] for c in clip_list]
    status = (work if preview else kit / ".kit") / JOB_STATUS
    arrange.write_whole(status, {"for": jid, "pending": True})
    cmd = [sys.executable, str(kit_mod.REEL_PY), "make", "--folder", str(photos), "--shoot", rec_kit.get("name") or short,
           "--kit", str(kit), "--picks", tokens, "--vibe", ask["vibe"],
           *(["--clips", str(work / "clips.json")] if clip_list else []),
           *(["--capcut-song", ask["capcut_song"]] if ask.get("capcut_song") else ["--song", str(song) if song else "none"]),
           "--variation", str(variation), "--name", ask.get("name") or project_name(kit), "--status", str(status)]
    if preview:
        cmd += ["--work", str(work)]
    if isinstance(ask.get("lens"), dict) and ask["lens"]:
        lens = {k: x for k, x in ask["lens"].items() if k.startswith("p:")}
        for i, c in enumerate(clip_list or [], 1):
            if "c:" + str(c.get("moment")) in ask["lens"]:
                lens["c:%d" % i] = ask["lens"]["c:" + str(c.get("moment"))]
        arrange.write_whole(work / "lens.json", lens)
        cmd += ["--lens", str(work / "lens.json")]
    if beats:
        arrange.write_whole(work / "beats.json", beats)
        cmd += ["--beats", str(work / "beats.json")]
    try:
        nums = [int(t.rstrip("+-")) for t in tokens.split(",") if t and t[0].isdigit()]
        fr = photo_frames(kit, nums, rows)
        if fr:
            arrange.write_whole(work / "frames.json", {str(k): v for k, v in fr.items()})
            cmd += ["--frames", str(work / "frames.json")]
    except (Exception, SystemExit) as e:
        arrange.log(f"reel page: photo placement skipped: {e.__class__.__name__}")
    tx = (page_rec.get("saved") or {}).get("texts") if isinstance(page_rec.get("saved"), dict) else None
    if not preview and isinstance(tx, dict) and tx.get("lines"):
        place = {}
        for i, c in enumerate(clip_list or []):
            if c.get("moment"):
                place.setdefault(str(c["moment"]), i + 1)
        def k2(k):
            if isinstance(k, str) and k.startswith("c:"):
                return f"c:{place[k[2:]]}" if k[2:] in place else None
            return k
        lines = []
        for ln in tx["lines"] if isinstance(tx["lines"], list) else []:
            if not isinstance(ln, dict):
                continue
            a2, b2 = k2(ln.get("from")), k2(ln.get("to", ln.get("from")))
            if a2 and isinstance(a2, str):
                lines.append(dict(ln, **{"from": a2, "to": b2 if isinstance(b2, str) and b2 else a2}))
        if lines:
            arrange.write_whole(work / "texts.json", dict(tx, lines=lines))
            cmd += ["--texts", str(work / "texts.json")]
    if ask.get("hook"):
        cmd += ["--hook=" + ask["hook"]]
    elif style == BROLL_STYLE and not preview:
        ons = (page_rec.get("saved") or {}).get("onscreen") if isinstance(page_rec.get("saved"), dict) else None
        text = " ".join(str(ons.get("text") or "").split()) if isinstance(ons, dict) else ""
        if text:
            cmd += ["--hook=" + text, "--hook-whole", "--hook-look", json.dumps({k: ons[k] for k in ("font", "style", "x", "y", "size") if k in ons})]
    start = None
    if song:
        length = capcut.song_length(str(song))
        if ask.get("song_start") is not None:
            start = float(ask["song_start"])
            if length and start > max(0.0, length - PART_END):
                return {"state": "problem", "problem": OUR_WORDS["song_start_past"], "past": True}
            cmd += ["--song-start", "%.3f" % (math.floor(start * 1000) / 1000)]
        else:
            start = 0.0
            if start is not None:
                cmd += ["--song-start", "%.2f" % start]
    if ask.get("dry") or preview:
        cmd.append("--dry-run")
    left = deadline - time.time()
    if left <= 1:
        return {"state": "problem", "problem": WORDS["too_long"]}
    try:
        rc, r_out, r_err = _run_bounded(cmd, left, cwd=str(kit_mod.REEL_PY.parent))
    except subprocess.TimeoutExpired:
        return {"state": "problem", "problem": WORDS["too_long"]}
    try:
        st = json.loads(status.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if st.get("pending") or not isinstance(st, dict):
        st = {}
    out = (r_out or "") + "\n" + (r_err or "")
    if rc != 0 or not st.get("ok"):
        arrange.log(f"reel page: reel.py stopped ({rc}): {out.strip()[-400:]}")
        return {"state": "problem", "problem": _problem(r_out or out, known), "short_song": bool(st.get("short_song"))}
    dry = bool(ask.get("dry")) or preview
    words = _her_lines(r_out, dry, st.get("plan"), known)
    if preview:
        return {"state": "done", "words": words, "pieces": _preview_pieces(st.get("pieces"), clip_list),
                "length": (st.get("plan") or {}).get("length"), "variation": variation, "beats": (st.get("plan") or {}).get("beats") or [],
                "song": ({"id": ask.get("song") or "", "from": st["song"].get("from"), "length": st["song"].get("length")}
                         if isinstance(st.get("song"), dict) else None),
                "clip_list": clip_list, "song_file": song, "song_name": song_name}
    project = st.get("project")
    if not dry and project:
        try:
            with arrange.locked(lock_path(kit)):
                rec = load_strict(kit)
                entry = {"project": project, "picks": picks, "vibe": ask["vibe"], "footage": style,
                         "clips": [c["moment"] for c in clip_list] if clip_list else None,
                         "song": song_name, "song_id": ask.get("song") or "", "when": time.time(),
                         "variation": variation, "song_start": (st.get("song") or {}).get("from") if isinstance(st.get("song"), dict) else None}
                if reels.several(rec):
                    entry["version"] = which
                rec.setdefault("made", []).append(entry)
                save(kit, rec)
        except (RecordUnreadable, arrange.Busy, OSError) as e:
            arrange.log(f"reel page: a made reel could not be noted in the reel's record ({e.__class__.__name__})")
            words = list(words) + [OUR_WORDS["made_not_noted"].replace("{project}", project)]
        try:
            k = subprocess.run([sys.executable, str(HERE / "kit.py"), "reel-made", str(kit), "--project", project, "--picks", picks],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=60)
            if k.returncode != 0:
                arrange.log(f"reel page: kit.py reel-made said: {(k.stdout + k.stderr).strip()[-300:]}")
        except (OSError, subprocess.SubprocessError) as e:
            arrange.log(f"reel page: kit.py reel-made could not run: {e}")
    return {"state": "done", "words": words, "project": project, "capcut_say": None if dry else _capcut_line(kit, page_rec, ask, st)}


def _capcut_line(kit, page_rec, ask, st):
    line = capcut_say(st)
    if not is_pointing(kit):
        return line
    try:
        import kit_points
        more = kit_points.capcut_words(kit, _pick_numbers(ask.get("picks")), _clip_names(page_rec, ask))
    except (Exception, SystemExit):
        more = ""
    return f"{line} {more}" if more else line


def frames_path(kit):
    return kit / ".kit" / "photo-frames.json"


def load_frames(kit, strict=False):
    return _list_read(frames_path(kit), strict)


def _wide(row):
    w, h = float(row.get("w") or 0), float(row.get("h") or 0)
    return bool(w and h and w > h * 1.05)


def auto_frame(w, h, faces):
    boxes = [f for f in (faces or []) if isinstance(f, (list, tuple)) and len(f) == 4]
    if not boxes or not w or not h:
        return None
    a = min(b[0] for b in boxes)
    z = max(b[0] + b[2] for b in boxes)
    fx = (a + z) / 2
    wr = (w / h) * (16 / 9)
    if wr <= 1.001:
        return None
    x = (fx * wr - 0.5) / (wr - 1)
    return {"x": round(max(0.0, min(1.0, x)), 4), "y": 0.5, "zoom": 1.0, "by": "auto"}


def photo_frames(kit, numbers, rows=None):
    rows = rows if rows is not None else arrange.sheet_rows(kit)
    by_n = {r["n"]: r for r in rows}
    saved = load_frames(kit)
    out, look = {}, []
    for n in numbers:
        f = saved.get(str(n))
        if isinstance(f, dict):
            out[n] = dict(f, by="you")
        elif n in by_n and _wide(by_n[n]):
            look.append(n)
    if look:
        try:
            import faces as faces_mod
            found = faces_mod.for_kit(kit, look)
        except (Exception, SystemExit):
            found = {}
        for n in look:
            d = found.get(n) or {}
            f = auto_frame(d.get("w") or by_n[n].get("w"), d.get("h") or by_n[n].get("h"), d.get("faces"))
            if f:
                out[n] = f
    return out


def frame_route(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "n", "x", "y", "zoom", "auto"}:
        return _bad()
    n = body.get("n")
    if type(n) is not int or n < 1:
        return _bad()
    with arrange.locked(kit / ".kit" / "photo-frames.lock"):
        d = load_frames(kit, strict=True)
        if body.get("auto") is True:
            d.pop(str(n), None)
        else:
            try:
                x, y, z = float(body.get("x")), float(body.get("y", 0.5)), float(body.get("zoom", 1.0))
            except (TypeError, ValueError):
                return _bad()
            d[str(n)] = {"x": round(max(0.0, min(1.0, x)), 4), "y": round(max(0.0, min(1.0, y)), 4),
                         "zoom": round(max(1.0, min(4.0, z)), 3)}
        _list_save(frames_path(kit), d)
    f = photo_frames(kit, [n]).get(n) or {"x": 0.5, "y": 0.5, "zoom": 1.0, "by": "middle"}
    return 200, {"ok": True, "frame": f,
                 "words": (OUR_WORDS["frame_auto"] if f.get("by") == "auto" else OUR_WORDS["frame_middle"]) if body.get("auto") is True
                 else OUR_WORDS["frame_saved"]}


def _get_frame(handler, q):
    if _cross_site(handler):
        return handler.send_error(403)
    kit = arrange.kit_by_name(_one(q, "kit"))
    n = _one(q, "n")
    if kit is None or not re.fullmatch(r"[0-9]{1,6}", n or ""):
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    f = photo_frames(kit, [int(n)]).get(int(n)) or {"x": 0.5, "y": 0.5, "zoom": 1.0, "by": "middle"}
    return arrange._send_json(handler, {"ok": True, "frame": f})


def _preview_pieces(pieces, clip_list):
    out = []
    for p in pieces if isinstance(pieces, list) else []:
        one = {"kind": p.get("kind"), "start": p.get("start"), "dur": p.get("dur"), "fill": bool(p.get("fill", True))}
        if isinstance(p.get("frame"), dict):
            one["frame"] = {k: p["frame"].get(k) for k in ("x", "y", "zoom")}
        if p.get("kind") == "clip":
            c = (clip_list or [])[int(p.get("c") or 0) - 1] if clip_list and 1 <= int(p.get("c") or 0) <= len(clip_list) else {}
            one.update(key=c.get("key"), id=c.get("moment"), src=p.get("src"))
        else:
            one["n"] = p.get("n")
        out.append(one)
    return out


def reels_dir(kit):
    return kit / REELS


def reels_ok(kit):
    d = reels_dir(kit)
    return not d.is_symlink() and (d.is_dir() or not d.exists())


def video_stem(kit, rec):
    short = short_name(look.kit_shown(kit.name))
    if reels.several(rec):
        stem = VIDEO_WORDS["file_reel"].replace("{short}", short).replace("{reel}", reels.name_of(rec, reels.current(rec, REEL_FIRST), REEL_FIRST))
    else:
        stem = VIDEO_WORDS["file"].replace("{short}", short)
    return " ".join(re.sub(r'[/\\:*?"<>|]+', " ", stem).split())


def free_video_name(kit, stem, after=0):
    d = reels_dir(kit)
    try:
        there = {p.name.lower() for p in d.iterdir()} if d.is_dir() else set()
    except OSError:
        there = set()
    k = max(2, after + 1) if after else 1
    while k <= VIDEO_NAME_SPARES + 1:
        name = f"{stem}.mp4" if k == 1 else f"{stem} {k}.mp4"
        if name.lower() not in there and not (d / name).exists():
            return name, k
        k += 1
    return None, k


def made_videos(rec):
    out = {}
    for m in rec.get("made") or []:
        if isinstance(m, dict) and isinstance(m.get("video"), str) and m["video"]:
            out[made_for(m)] = m["video"]
    return out


def save_video_from_page(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    ons = body.get("onscreen")
    if ons is not None:
        try:
            ons = _onscreen(ons)
        except Refused:
            return _bad()
    body = {k: v for k, v in body.items() if k != "onscreen"}
    with arrange.locked(lock_path(kit)):
        rec0 = load_strict(kit)
    try:
        saved0 = as_reel(rec0, body.get("reel") if isinstance(body.get("reel"), str) else None).get("saved")
    except reels.Wrong:
        saved0 = None
    saved0 = saved0 if isinstance(saved0, dict) else {}
    if saved0 and reel_kind(saved0) != BROLL_STYLE:
        return _bad(OUR_WORDS["video_broll_only"], 400, why="kind")
    body.setdefault("picks", [])
    if "vibe" not in body:
        body["vibe"] = saved0.get("vibe") if saved0.get("vibe") in VIBES else default_vibe()
    got = _ask_from_page(dict(body, footage=True, style=BROLL_STYLE), kit,
                         {"kit", "stamp", "picks", "song", "vibe", "footage", "style", "clips", "reel", "variation", "song_start", "lens"})
    if not isinstance(got[0], dict):
        return got
    ask, page_rec = got
    saved = page_rec.get("saved") if isinstance(page_rec.get("saved"), dict) else {}
    if reel_kind(saved) != BROLL_STYLE or (body.get("style") not in (None, BROLL_STYLE)) or body.get("footage") is False:
        return _bad(OUR_WORDS["video_broll_only"], 400, why="kind")
    if not ask.get("clips"):
        return _bad(VIDEO_WORDS["no_clips"], 400, why="clips")
    if not _video().avfoundation_here():
        return 200, {"ok": False, "pc": True, "words": this_computer.NO_VIDEO_PC}
    if not reels_ok(kit):
        return _bad(OUR_WORDS["cant_open_reels"], 400, why="reels")
    if ask.get("song") is None:
        ask["song"] = ""
    ask["dry"] = True
    ask["video"] = True
    stop = _points_stop(kit, page_rec, ask)
    if stop:
        return stop
    if ons is not None:
        ask["onscreen"] = ons
    with _JOB_ROUTE:
        j = read_job(kit) or {}
        if job_running(kit) or (j.get("state") == "queued" and not j.get("pid") and time.time() - float(j.get("t") or 0) < JOB_BOOT):
            words = OUR_WORDS["video_making"] if j.get("video") else OUR_WORDS["already_making"]
            return 409, {"ok": False, "words": words, "why": "making", "job": job_for_page(kit)}
        said = _already_saved(kit, page_rec, ask)
        if said:
            return 200, {"ok": True, "job": job_for_page(kit), "already": said}
        jid = os.urandom(6).hex()
        write_job(kit, {"id": jid, "state": "queued", "t": time.time(), "dry": True, "video": True, "ask": ask})
        try:
            arrange.HOME.mkdir(parents=True, exist_ok=True)
            with open(arrange.LOG, "a", encoding="utf-8") as out:
                this_computer.popen_detached([sys.executable, str(HERE / "reel_page.py"), "job", str(kit), "--id", jid],
                                             stdout=out, stderr=subprocess.STDOUT, **arrange._child_env())
        except OSError as e:
            arrange.log(f"reel page: the video's job could not be started: {e}")
            write_job(kit, {"id": jid, "state": "problem", "t": time.time(), "dry": True, "video": True, "problem": WORDS["went_wrong_make"]})
        return 200, {"ok": True, "job": job_for_page(kit)}


def _video_there(kit, note):
    name = note.get("name") if isinstance(note, dict) else None
    if not isinstance(name, str) or not name or Path(name).name != name or name.startswith("."):
        return False
    return reels_ok(kit) and os.path.lexists(reels_dir(kit) / name)


def _video_landed(kit, note):
    if not _video_there(kit, note):
        return False
    p = reels_dir(kit) / note["name"]
    if p.is_symlink() or not p.is_file():
        return False
    now = recording_print(p)
    if now is None or not note.get("head") or (now["size"], now["head"]) != (note.get("size"), note["head"]):
        return False
    try:
        return abs(float(_video().facts(p)["length"]) - float(note.get("seconds") or 0)) < 0.1
    except Exception:
        return False


def _note_placing(kit, jid, placing, name, part, seconds):
    try:
        got = recording_print(part)
        if got is None:
            return
        with _JOB_WRITE:
            j = read_job(kit) or {}
            if j.get("id") == jid and j.get("state") == "running":
                j["placing"] = dict(placing, name=name, seconds=seconds, size=got["size"], head=got["head"], t=time.time())
                write_job(kit, j)
    except (OSError, TypeError, ValueError) as e:
        arrange.log(f"reel page: the video's name could not be noted before it was given ({e.__class__.__name__})")


def _note_made(kit, note, when):
    e = note["entry"]
    try:
        with arrange.locked(lock_path(kit)):
            rec = load_strict(kit)
            t = float(note.get("t") or when)
            if any(isinstance(m, dict) and m.get("video") == note["name"] and isinstance(m.get("when"), (int, float)) and m["when"] >= t
                   for m in rec.get("made") or []):
                return True
            entry = {"video": note["name"], "picks": e["picks"], "vibe": e["vibe"], "footage": e["footage"],
                     "clips": e["clips"], "song": e["song"], "song_id": e["song_id"],
                     "when": when, "variation": e["variation"], "song_start": e["song_start"], "seconds": note.get("seconds")}
            if reels.several(rec):
                entry["version"] = note.get("which") or reels.current(rec, REEL_FIRST)
            rec.setdefault("made", []).append(entry)
            save(kit, rec)
        return True
    except (RecordUnreadable, arrange.Busy, OSError, ValueError, TypeError, KeyError, AttributeError) as err:
        arrange.log(f"reel page: a saved video could not be noted in the reel's record ({err.__class__.__name__})")
        return False


def _settle_video(kit):
    j = read_job(kit)
    if not j or not j.get("video") or not isinstance(j.get("placing"), dict):
        return
    if not _JOB_ROUTE.acquire(timeout=0.5):
        return
    try:
        if j.get("state") in ("queued", "running") and job_running(kit):
            return
        j = read_job(kit) or {}
        note = j.get("placing")
        if not isinstance(note, dict) or not j.get("video") or not _video_landed(kit, note):
            return
        noted = _note_made(kit, note, float(note.get("t") or time.time()))
        if not noted and j.get("state") == "done":
            return
        words = j.get("words") if j.get("state") == "done" else note.get("words")
        j.update(state="done", video=note["name"], seconds=note.get("seconds"), words=list(words or []), late=True, cut=note.get("cut"), t=time.time())
        j.pop("problem", None)
        if noted:
            j.pop("placing", None)
        write_job(kit, j)
    except (OSError, ValueError, TypeError, KeyError) as e:
        arrange.log(f"reel page: a video saved by a job that stopped could not be settled ({e.__class__.__name__})")
    finally:
        _JOB_ROUTE.release()


def _video_cut(kit, page_rec, ask):
    want = set(ask.get("clips") or [])
    saved = page_rec.get("saved") if isinstance(page_rec.get("saved"), dict) else {}
    ons = ask.get("onscreen") if isinstance(ask.get("onscreen"), dict) else saved.get("onscreen")
    clips = sorted([m["id"], m.get("video"), m.get("start"), m.get("end")] for m in moments_of(page_rec) if m["id"] in want)
    try:
        trim = song_trim(kit, ask["song"]) if ask.get("song") else None
    except (OSError, ValueError, TypeError):
        trim = None
    return hashlib.sha256(json.dumps([ask, ons, clips, trim], sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _already_saved(kit, page_rec, ask):
    _settle_video(kit)
    j = read_job(kit) or {}
    if not (j.get("late") and j.get("state") == "done" and isinstance(j.get("video"), str) and j.get("cut")):
        return ""
    if j["cut"] != _video_cut(kit, page_rec, ask) or not _video_there(kit, {"name": j["video"]}):
        return ""
    return OUR_WORDS["video_already"].replace("{file}", j["video"])


def _make_video(kit, ask, jid, t0):
    deadline = t0 + VIDEO_LIMIT
    with arrange.locked(lock_path(kit)):
        rec0 = load_strict(kit)
    try:
        why = make_gate(kit, as_reel(rec0, ask.get("reel") if isinstance(ask.get("reel"), str) else None), ask)
    except reels.Wrong:
        why = ""
    if why:
        return {"state": "problem", "problem": why}
    plan_ask = {k: v for k, v in ask.items() if k not in ("video", "onscreen")}
    res = _make(kit, plan_ask, jid, t0, preview=True, work=VIDEO_WORK, limit=VIDEO_LIMIT)
    if res.get("state") != "done":
        return {"state": "problem", "problem": res.get("problem") or WATCH_WORDS["pv_cant"], "short_song": bool(res.get("short_song"))}
    clip_list = res.get("clip_list") or []
    pieces = [p for p in res.get("pieces") or [] if p.get("kind") == "clip"]
    if not clip_list or len(pieces) != len(clip_list):
        return {"state": "problem", "problem": VIDEO_WORDS["no_clips"]}
    clips = [{"path": c["path"], "src": p.get("src") if p.get("src") is not None else c.get("src", 0), "dur": p["dur"]}
             for c, p in zip(clip_list, pieces)]
    song_file, song_from = res.get("song_file"), (res.get("song") or {}).get("from") or 0
    with arrange.locked(lock_path(kit)):
        rec = load_strict(kit)
    try:
        page_rec = as_reel(rec, ask.get("reel") if isinstance(ask.get("reel"), str) else reels.current(rec, REEL_FIRST))
    except reels.Wrong:
        return {"state": "problem", "problem": reels.GONE}
    saved = page_rec.get("saved") if isinstance(page_rec.get("saved"), dict) else {}
    words = ask.get("onscreen") if isinstance(ask.get("onscreen"), dict) else (saved.get("onscreen") if isinstance(saved.get("onscreen"), dict) else None)
    d = reels_dir(kit)
    if not reels_ok(kit):
        return {"state": "problem", "problem": OUR_WORDS["cant_open_reels"]}
    try:
        d.mkdir(exist_ok=True)
    except OSError:
        return {"state": "problem", "problem": OUR_WORDS["cant_open_reels"]}
    stem = video_stem(kit, rec)
    name, k = free_video_name(kit, stem)
    if name is None:
        return {"state": "problem", "problem": OUR_WORDS["video_many"].replace("{n}", str(VIDEO_NAME_SPARES + 1))}
    which = ask.get("reel") if isinstance(ask.get("reel"), str) else None
    placing = {"cut": _video_cut(kit, page_rec, ask), "words": [w for w in res.get("words") or [] if isinstance(w, str)], "which": which,
               "entry": {"picks": "", "vibe": ask.get("vibe"), "footage": BROLL_STYLE,
                         "clips": [c["moment"] for c in clip_list], "song": res.get("song_name") or "", "song_id": ask.get("song") or "",
                         "variation": res.get("variation"), "song_start": song_from if song_file else None}}
    note = ""
    for _try in range(2):
        left = deadline - time.time()
        if left <= 1:
            return {"state": "problem", "problem": OUR_WORDS["video_too_long"]}
        r = _video().render_broll(clips, d / name, song_file, song_from, words, timeout=left, work=kit / ".kit" / VIDEO_WORK,
                                  naming=lambda part, secs, as_name=name: _note_placing(kit, jid, placing, as_name, part, secs))
        if not r.get("ok"):
            if r.get("state") == "exists":
                name, k = free_video_name(kit, stem, after=k)
                if name is None:
                    return {"state": "problem", "problem": OUR_WORDS["video_many"].replace("{n}", str(VIDEO_NAME_SPARES + 1))}
                continue
            arrange.log(f"reel page: the video could not be made: {r.get('state')} {str(r.get('detail') or '')[:300]}")
            return {"state": "problem", "problem": OUR_WORDS["video_too_long"] if r.get("state") == "busy" else r.get("words") or WORDS["went_wrong_make"]}
        if r.get("placed"):
            break
        note = OUR_WORDS["video_name_taken"]
        name, k = free_video_name(kit, stem, after=k)
        if name is None:
            return {"state": "problem", "problem": OUR_WORDS["video_many"].replace("{n}", str(VIDEO_NAME_SPARES + 1))}
    else:
        return {"state": "problem", "problem": WORDS["went_wrong_make"]}
    placing.update(name=name, seconds=r.get("seconds"))
    out = {"state": "done", "video": name, "seconds": r.get("seconds"), "words": list(res.get("words") or [])}
    if not _note_made(kit, placing, time.time()):
        kept = (read_job(kit) or {}).get("placing")
        if isinstance(kept, dict) and kept.get("name") == name:
            out.update(placing=kept, late=True, cut=kept.get("cut"))
    if note:
        out["words"].append(note)
    return out


_PREVIEWS = {}
_PREVIEWS_LOCK = threading.Lock()


def _preview_lock(kit):
    with _PREVIEWS_LOCK:
        return _PREVIEWS.setdefault(str(kit), threading.Lock())


def preview_from_page(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    got = _ask_from_page(body, kit, {"kit", "stamp", "picks", "song", "vibe", "footage", "style", "clips", "reel",
                                     "variation", "song_start", "layout", "lens"})
    if not isinstance(got[0], dict):
        return got
    ask, _page_rec = got
    if ask.get("song") is None:
        ask["song"] = ""
    t0 = time.time()
    lock = _preview_lock(kit)
    if not lock.acquire(timeout=PREVIEW_LIMIT):
        return 200, {"ok": False, "problem": WATCH_WORDS["pv_couldnt"]}
    try:
        res = _make(kit, ask, "preview", t0, preview=True)
    finally:
        lock.release()
    if res.get("state") != "done":
        return 200, {"ok": False, "problem": res.get("problem") or WATCH_WORDS["pv_cant"], "short_song": bool(res.get("short_song")),
                     **({"past": True} if res.get("past") else {})}
    return 200, {"ok": True, "pieces": res["pieces"], "length": res["length"], "song": res["song"], "words": res["words"],
                 "variation": res["variation"], "beats": res.get("beats") or []}


_JOB_WRITE = threading.Lock()


def _watchdog(kit, jid, deadline, finished):
    left = deadline + JOB_GRACE - time.time()
    if finished.wait(max(0.0, left)):
        return
    with _JOB_WRITE:
        if finished.is_set():
            return
        j = read_job(kit) or {}
        if j.get("id") == jid and j.get("state") in ("queued", "running"):
            j.update(state="problem", problem=(OUR_WORDS["video_too_long"] if j.get("video") else WORDS["too_long"]), t=time.time())
            made = None if j.get("video") else _made_by(kit, jid)
            if made:
                j["problem"] = OUR_WORDS["interrupted_made"].replace("{project}", made)
            try:
                write_job(kit, j)
            except OSError:
                pass
        arrange.log(f"reel page: a reel's job ran past {MAKE_LIMIT + JOB_GRACE} s and was stopped")
        for p in list(_CHILD):
            this_computer.stop_tree(p.pid)
        this_computer.stop_tree(os.getpid())
        os._exit(1)


def cmd_job(kit, jid):
    t0 = time.time()
    arrange._own_output()
    try:
        arrange.make_folder(job_lock_path(kit).parent)
        f = open(job_lock_path(kit), "a", encoding="utf-8")
    except OSError:
        f = None
    got = None
    if f is not None:
        end = time.time() + 3.0
        while True:
            got = this_computer.try_lock(f)
            if got is not False or time.time() > end:
                break
            time.sleep(0.05)
    if got is False:
        f.close()
        return 0
    try:
        j = read_job(kit) or {}
        if j.get("id") != jid or j.get("state") != "queued":
            return 0
        ask = j.get("ask") or {}
        j.update(pid=os.getpid(), t0=t0, t=time.time())
        write_job(kit, j)
        finished = threading.Event()
        limit = VIDEO_LIMIT if ask.get("video") else MAKE_LIMIT
        threading.Thread(target=_watchdog, args=(kit, jid, t0 + limit, finished), daemon=True).start()
        g = _hold_make_lock(t0 + limit)
        if g is None:
            j.update(state="problem", problem=WORDS["too_long"], t=time.time())
            write_job(kit, j)
            return 1
        try:
            j.update(state="running", t=time.time())
            write_job(kit, j)
            try:
                res = _make_video(kit, ask, jid, t0) if ask.get("video") else _make(kit, ask, jid, t0)
            except Exception as e:
                arrange.log(f"reel page: the reel's job failed: {e.__class__.__name__}: {str(e)[:300]}")
                res = {"state": "problem", "problem": WORDS["went_wrong_make"]}
                note = (read_job(kit) or {}).get("placing") if ask.get("video") else None
                if isinstance(note, dict):
                    res["placing"] = note
            with _JOB_WRITE:
                finished.set()
                j.update(res, t=time.time())
                write_job(kit, j)
        finally:
            if g != "none":
                this_computer.unlock(g)
                g.close()
        return 0 if j.get("state") == "done" else 1
    finally:
        if f is not None:
            if got:
                this_computer.unlock(f)
            f.close()


def _open_folder(path):
    t = os.environ.get(TEST_OPEN)
    if t:
        arrange.log(f"reel page (test): would open {Path(path).name}")
        return (t != "fail"), ("behind" if t == "behind" else "" if t != "fail" else "test")
    import finder
    return finder.open_folder(path)


def open_photos(kit):
    if is_pointing(kit):
        return 200, {"ok": False, "words": KP_WORDS["add_photos"]}
    try:
        folder = kit_mod.photos_dir(kit, kit_mod.load_rec(kit))
        ok_folder = folder.is_dir() and not folder.is_symlink()
    except (OSError, ValueError, TypeError, AttributeError):
        ok_folder = False
    if not ok_folder:
        return 200, {"ok": False, "words": pc_words(WORDS["cant_open_photos"])}
    ok, note = _open_folder(folder)
    if not ok:
        arrange.log(f"reel page: the Photos folder couldn't be opened: {str(note)[:200]}")
        return 200, {"ok": False, "words": pc_words(WORDS["cant_open_photos"])}
    w = pc_words(WORDS["photos_open"])
    if note == "behind":
        first, rest = w.split(". ", 1)
        w = first + OUR_WORDS["behind"] + " " + rest
    return 200, {"ok": True, "words": w}


def open_reels(kit):
    d = reels_dir(kit)
    if not (d.is_dir() and not d.is_symlink()):
        return 200, {"ok": False, "words": pc_words(OUR_WORDS["cant_open_reels"])}
    ok, note = _open_folder(d)
    if not ok:
        arrange.log(f"reel page: the Reels folder couldn't be opened: {str(note)[:200]}")
        return 200, {"ok": False, "words": pc_words(OUR_WORDS["cant_open_reels"])}
    w = pc_words(OUR_WORDS["reels_open"])
    if note == "behind":
        w = w.rstrip(".") + OUR_WORDS["behind"]
    return 200, {"ok": True, "words": w}


def open_music(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "what"} or body.get("what") not in ("music", "footage", "photos", "reels"):
        return _bad()
    if body["what"] == "footage":
        return open_footage(kit)
    if body["what"] == "photos":
        return open_photos(kit)
    if body["what"] == "reels":
        return open_reels(kit)
    d = music_dir(kit)
    if not music_ok(kit):
        arrange.log("reel page: the shoot's Music folder is a link or not a folder, so it isn't opened")
        return 200, {"ok": False, "words": WORDS["cant_open"]}
    try:
        d.mkdir(exist_ok=True)
    except OSError:
        return 200, {"ok": False, "words": WORDS["cant_open"]}
    ok, note = _open_folder(d)
    if not ok:
        arrange.log(f"reel page: the Music folder couldn't be opened: {str(note)[:200]}")
        return 200, {"ok": False, "words": WORDS["cant_open"]}
    w = pc_words(WORDS["music_open"])
    if note == "behind":
        first, rest = w.split(". ", 1)
        w = first + OUR_WORDS["behind"] + " " + rest
    return 200, {"ok": True, "words": w}


def open_capcut_for_page(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return _bad(CANT_FIND, 404)
    if set(body) - {"kit", "from"} or body.get("from", "reel") not in ("reel", "kit"):
        return _bad()
    button = KIT_OPEN_CAPCUT if body.get("from") == "kit" else WORDS["open_capcut"]
    with arrange.locked(lock_path(kit)):
        project = newest_project(kit)
    words = _reel_module("capcut").OPEN_WORDS
    if os.environ.get(TEST_CAPCUT):
        arrange.log("reel page (test): would open CapCut")
        return 200, {"ok": True, "words": words}
    import posting_queue
    ok, said = posting_queue.open_capcut({"reel": {"project": project}} if project else {}, ok_words=words,
                                         button=button)
    return 200, {"ok": bool(ok), "words": said}


def _one(q, key):
    v = q.get(key, [""])
    return v[0] if v else ""


def _get_page(handler, q):
    import arrange_page
    if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
    rows = arrange.sheet_rows(kit)
    if not has_list(kit, rows):
        instead = kit_ready.page_instead(kit, arrange_page.plain_page)
        rows = arrange.sheet_rows(kit)
        if not has_list(kit, rows):
            return arrange._send_page(handler, instead or arrange_page.plain_page(kit_ready.words(kit, start=False)))
    if OPEN_BROUGHT:
        try:
            open_brought(kit)
        except (Exception, SystemExit) as e:
            arrange.log(f"reel page: the brought reel couldn't be opened ({e.__class__.__name__}: {str(e)[:120]})")
    try:
        share_once(kit)
    except (Exception, SystemExit) as e:
        arrange.log(f"reel page: the shoot's clips couldn't be put in one list ({e.__class__.__name__}: {str(e)[:120]})")
    st = state(kit)
    if st is None:
        return arrange._send_page(handler, arrange_page.plain_page(kit_ready.words(kit, start=False)))
    if any(not x["have"] and not x["missing"] for x in st["photos"]):
        cant = arrange.cant_make(kit, rows)
        if cant:
            return arrange._send_page(handler, arrange_page.plain_page(cant[1] + " Tell the Assistant and it'll sort it out."))
        arrange.start_previews(kit)
    asked = _one(q, "kind")
    in_vault = is_vault_kit(kit)
    standing = _standing(kit.name)
    bare = (not rows) and is_single_kit(kit) and not standing
    if bare and (st.get("kind") or asked) in SINGLE_NEEDS_PHOTOS:
        asked = ""
    use = (_one(q, "use") or "") if in_vault else ""
    want = _one(q, "reel")
    if want and not standing:
        rec_w = load(kit)
        kinds_w = kinds_of(rec_w)
        if want in kinds_w:
            if want != reels.current(rec_w, REEL_FIRST):
                if not _may_write(handler):
                    return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
                code, out = version_from_page({"op": "switch", "id": want, "kit": kit.name})
                if code != 200:
                    return arrange._send_page(handler, arrange_page.plain_page(str((out or {}).get("words") or CANT_FIND)))
            return _see_other(handler, kind_address(kit.name, kinds_w[want] or (asked if asked in KINDS else "photos")))
    if asked not in KINDS:
        page = chooser_html(kit.name, st["short"], st["kit_page"], in_vault, single=bare, use=use)
        if _one(q, "new") == "1" and not in_vault and not standing:
            page = re.sub(r"(<a class='kind' id='\w+' href='[^']+)'", r"\1&amp;new=1'", page)
        return arrange._send_page(handler, _for_points(kit, page))
    open_kind = st.get("kind")
    if asked not in USE_KINDS:
        use = ""
    if standing:
        return _standing_page(handler, q, kit, st, asked, open_kind)
    if use:
        why = use_clip_words(kit, use)
        if why:
            return arrange._send_page(handler, arrange_page.plain_page(why))
    if _one(q, "new") == "1" and not in_vault and _may_write(handler):
        code, out = version_from_page({"op": "new", "kind": asked, "kit": kit.name})
        if code != 200:
            arrange.log(f"reel page: a new reel couldn't be started ({str((out or {}).get('words'))[:120]})")
        return _see_other(handler, kind_address(kit.name, asked))
    if use or (open_kind and open_kind != asked):
        if not _may_write(handler):
            return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
        ok = open_kind_reel(kit, asked, use)
        if not ok:
            return arrange._send_page(handler, arrange_page.plain_page(
                OUR_WORDS["cant_open_kind"].format(kind=KIND_WORDS["kind_%s_b" % asked])))
        return _see_other(handler, kind_address(kit.name, asked))
    arrange._send_page(handler, _for_points(kit, page_html(
        kit.name, st["short"], st["kit_page"], asked, in_vault,
        away=not in_vault and photos_away(kit), idea=_one(q, "idea") or None)))


def _see_other(handler, where):
    handler.send_response(303)
    handler.send_header("Location", where)
    handler.send_header("Content-Length", "0")
    handler.end_headers()


def _may_write(handler):
    site = (handler.headers.get("Sec-Fetch-Site") or "").strip().lower()
    return site in ("", "same-origin", "none")


def _post_reels(kit):
    try:
        import single_posts
        return {p["reel"]: p for p in single_posts.own_posts(single_posts.load_posts(kit)["posts"]) if p.get("reel")}
    except (Exception, SystemExit):
        return {}


def post_address(kit_name, kind, reel_id):
    return kind_address(kit_name, kind) + "&reel=" + quote(reel_id, safe="")


def _keep_library(q):
    return "&library=1" if _one(q, "library") == "1" else ""


def _standing_page(handler, q, kit, st, asked, open_kind):
    import arrange_page
    want = _one(q, "reel")
    posts = _post_reels(kit)
    rec = load(kit)
    kinds = kinds_of(rec)
    cur = reels.current(rec, REEL_FIRST)
    if want:
        if want not in posts or want not in kinds:
            try:
                import single_posts
                gone = single_posts.OUR_WORDS["gone"]
            except (Exception, SystemExit, KeyError):
                gone = CANT_FIND
            return arrange._send_page(handler, arrange_page.plain_page(gone))
        if want != cur:
            if not _may_write(handler):
                return arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
            code, out = version_from_page({"op": "switch", "id": want, "kit": kit.name})
            if code != 200:
                return arrange._send_page(handler, arrange_page.plain_page(str((out or {}).get("words") or CANT_FIND)))
        its = kinds.get(want) or asked
        if its != asked:
            return _see_other(handler, post_address(kit.name, its, want) + _keep_library(q))
        return arrange._send_page(handler, page_html(kit.name, st["short"], st["kit_page"], asked, False,
                                                     away=photos_away(kit)))
    if open_kind and open_kind != asked and _one(q, "card"):
        return arrange._send_page(handler, arrange_page.plain_page(
            OUR_WORDS["single_other_kind"].format(kind=KIND_WORDS["kind_%s_b" % asked])))
    if cur in posts:
        return _see_other(handler, post_address(kit.name, open_kind or asked, cur) + _keep_library(q))
    return arrange._send_page(handler, page_html(kit.name, st["short"], st["kit_page"], open_kind or asked, False,
                                                 away=photos_away(kit)))


def use_clip_words(kit, use):
    folder, sep, cid = str(use).rpartition(":")
    if not sep or not folder or not cid:
        return NOT_UNDERSTOOD
    try:
        members = {name for name, _home in vault_members(kit)}
    except (Exception, SystemExit):
        members = set()
    if members and folder not in members:
        return VAULT_OUR_WORDS["vault_not_in"]
    m, why = shoot_clip(folder, cid)
    return "" if m is not None else str(why)


def reel_of_kind(rec, kind):
    cur = reels.current(rec, REEL_FIRST)
    kinds = kinds_of(rec)
    if kinds.get(cur) == kind:
        return cur
    for v in reels.listed(rec, REEL_FIRST):
        if kinds.get(v["id"]) == kind:
            return v["id"]
    return None


_USE_DONE = {}
_USE_LOCK = threading.Lock()
USE_AGAIN_SECS = 10.0


def open_kind_reel(kit, kind, use=""):
    if kind not in KINDS:
        return False
    if not readable(kit):
        arrange.log(f"reel page: the reel record can't be read, so no {kind} reel was opened")
        return False
    if not use:
        return _open_kind_reel(kit, kind, "")[0]
    with _USE_LOCK:
        key = (str(kit), kind, use)
        seen = _USE_DONE.get(key)
        if seen and time.time() - seen[0] < USE_AGAIN_SECS and reels.current(load(kit), REEL_FIRST) == seen[1]:
            return True
        ok, rid = _open_kind_reel(kit, kind, use)
        if ok and rid:
            _USE_DONE[key] = (time.time(), rid)
        return ok


def _open_kind_reel(kit, kind, use):
    try:
        if not use:
            have = reel_of_kind(load(kit), kind)
            if have is not None:
                code, _ = version_from_page({"op": "switch", "id": have, "kit": kit.name})
                return code == 200, have
        code, out = version_from_page({"op": "new", "kind": kind, "kit": kit.name})
        if code != 200:
            return False, None
        rid = (out or {}).get("current")
        if use and kind in USE_KINDS:
            folder, sep, cid = use.rpartition(":")
            if sep and cid and folder:
                code, out = add_from(kit, [(folder, cid)])
                if code != 200:
                    arrange.log("use it in a reel: the clip wasn't added (%s)" % str((out or {}).get("words"))[:120])
        return True, rid
    except (Exception, SystemExit) as e:
        arrange.log(f"reel page: couldn't open a {kind} reel ({e.__class__.__name__}: {str(e)[:120]})")
        return False, None


_RELIST = {}
_RELIST_LOCK = threading.Lock()
RELIST_EVERY = 4.0
RELIST_SETTLE = 2.0


def relist_if_changed(kit):
    now = time.time()
    with _RELIST_LOCK:
        if now - _RELIST.get(str(kit), 0.0) < RELIST_EVERY:
            return False
        _RELIST[str(kit)] = now
    try:
        rec = kit_mod.load_rec(kit)
        if kit_mod.is_vault(rec):
            import vault
            ch = vault.changed(kit)
            if not ch["changed"] or not ch["settled"]:
                return False
            res = vault.relist(kit, quick=True)
            if res.get("same"):
                return False
            arrange.start_previews(kit)
            return True
        if is_pointing(kit):
            return False
        rows = arrange.sheet_rows(kit)
        if not rows and not (kit_mod.is_single(rec) and has_list(kit, rows)):
            return False
        folder = kit_mod.photos_dir(kit, rec)
        reel = _reel_module("reel")
        listed = {reel._photo_key(arrange.photo_name(x)) for x in rows}
        there, settled = set(), set()
        for f in folder.iterdir():
            if f.name.startswith(".") or f.suffix.lower() not in reel.PHOTOS or f.is_symlink() or not f.is_file():
                continue
            k = reel._photo_key(f.name)
            there.add(k)
            if now - f.stat().st_mtime >= RELIST_SETTLE:
                settled.add(k)
        new = there - listed
        if not new and not (listed - there):
            return False
        if new - settled:
            return False
        if kit_mod.sheet(kit, quick=True) != 0:
            return False
        arrange.start_previews(kit)
        return True
    except (OSError, ValueError, TypeError, AttributeError, ImportError, RuntimeError) as e:
        arrange.log(f"reel page: the Photos folder couldn't be compared with the list: {e.__class__.__name__}: {str(e)[:160]}")
        return False


def _get_state(handler, q):
    if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
        return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    relist_if_changed(kit)
    st = state(kit) if has_list(kit) else None
    if st is None:
        return arrange._send_json(handler, {"ok": False, "words": kit_ready.words(kit)}, 404)
    arrange._send_json(handler, st)


def _get_job_or_songs(handler, path, q):
    if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
        return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    if path == "/reel-songs":
        return arrange._send_json(handler, {"ok": True, "music": music_dir(kit).is_dir() and music_ok(kit), "songs": songs_for_page(kit),
                                            "others": other_songs_for_page(kit)})
    jid = _one(q, "id")
    if jid and not JOB_ID.fullmatch(jid):
        return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 400)
    job = job_for_page(kit)
    if job is None or (jid and job["id"] != jid):
        return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD, "job": job}, 404)
    arrange._send_json(handler, {"ok": True, "job": job})


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _get_footage(handler, path, q):
    if _cross_site(handler):
        return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    if path == "/reel-vault-clips":
        got = vault_clips_for_page(kit)
        return arrange._send_json(handler, got if got else {"ok": False, "words": VAULT_OUR_WORDS["vault_only"]}, 200 if got else 404)
    if path == "/reel-vault-photos":
        got = vault_photos_for_page(kit)
        return arrange._send_json(handler, got if got else {"ok": False, "words": VAULT_OUR_WORDS["vault_only"]}, 200 if got else 404)
    if path == "/reel-vault-still":
        f = vault_still_file(kit, _one(q, "from"), _one(q, "id")) if is_vault_kit(kit) else None
        return _send_small(handler, f, "image/jpeg") if f else handler.send_error(404)
    if path == "/reel-footage":
        if KEY.fullmatch(_one(q, "want")):
            want_video(kit, _one(q, "want"))
        if _one(q, "for") == "talking":
            return arrange._send_json(handler, footage_for_page(kit, read_only=True))
        if not has_list(kit):
            return arrange._send_json(handler, {"ok": False, "words": kit_ready.words(kit)}, 404)
        return arrange._send_json(handler, footage_for_page(kit))
    if path == "/reel-moment-still":
        mid = _one(q, "id")
        f = moment_still_file(kit, mid) if MOMENT_ID.fullmatch(mid) else None
        return _send_small(handler, f, "image/jpeg") if f else handler.send_error(404)
    v = video_by_key(kit, _one(q, "key"))
    if v is None:
        return handler.send_error(404)
    if path == "/reel-strip":
        n = _one(q, "n")
        at = _prev_at(kit, v)
        pr = _prev_rec(*at)
        s = next((x for x in pr.get("stills") or [] if isinstance(x, dict) and str(x.get("n")) == n and x.get("file")), None) \
            if re.fullmatch(r"[0-9]{1,5}", n) else None
        f = (_prev_dir(*at) / str(pr.get("strip") or "") / s["file"]) if s and pr.get("strip") else None
        if f is None or Path(s["file"]).name != s["file"] or not f.is_file():
            return handler.send_error(404)
        return _send_small(handler, f, "image/jpeg")
    if v["facts"].get("plays_as_is") and not (v.get("kp") and not _reachable(v)):
        return send_range(handler, v["path"], "video/mp4")
    copy = _prev_dir(kit, v["key"]) / "preview.mp4"
    if v.get("kp"):
        copy = _kept_copy(kit, v) or copy
    if copy.is_file():
        return send_range(handler, copy, "video/mp4")
    return handler.send_error(404)


def _send_small(handler, path, ctype):
    try:
        data = Path(path).read_bytes()
    except OSError:
        return handler.send_error(404)
    handler.send_response(200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "private, max-age=3600")
    handler.end_headers()
    handler.wfile.write(data)


RANGE = re.compile(r"bytes=([0-9]*)-([0-9]*)")


def send_range(handler, path, ctype):
    try:
        f = open(path, "rb")
    except OSError:
        return handler.send_error(404)
    with f:
        size = os.fstat(f.fileno()).st_size
        m = RANGE.fullmatch((handler.headers.get("Range") or "").strip())
        a, b = 0, size - 1
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                a = int(m.group(1))
                b = int(m.group(2)) if m.group(2) else size - 1
            else:
                a = max(0, size - int(m.group(2)))
            b = min(b, size - 1)
            if a >= size or a > b:
                handler.send_response(416)
                handler.send_header("Content-Range", "bytes */%d" % size)
                handler.send_header("Content-Length", "0")
                handler.end_headers()
                return
            handler.send_response(206)
            handler.send_header("Content-Range", "bytes %d-%d/%d" % (a, b, size))
        else:
            handler.send_response(200)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Accept-Ranges", "bytes")
        handler.send_header("Content-Length", str(b - a + 1))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        f.seek(a)
        left = b - a + 1
        try:
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                handler.wfile.write(chunk)
                left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass


SONG_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".aif": "audio/aiff", ".aiff": "audio/aiff", ".aac": "audio/aac"}


def _get_song(handler, q):
    if _cross_site(handler):
        return handler.send_error(403)
    kit = arrange.kit_by_name(_one(q, "kit"))
    sid = _one(q, "id")
    if kit is None or not SONG_ID.fullmatch(sid):
        return handler.send_error(404)
    s = song_by_id(kit, sid)
    if s is None:
        return handler.send_error(404)
    path = s["path"]
    if s["kind"] == "video":
        path, _why = sound_for(kit, s)
        if path is None:
            return handler.send_error(404)
    if _one(q, "whole") != "1":
        path = song_for_reel(kit, sid, path)
    return send_range(handler, path, SONG_TYPES.get(Path(path).suffix.lower(), "audio/mp4"))


def _get_font(handler, q):
    key = _one(q, "f")
    if key not in FACE_FILES and key not in TEXT_FILES:
        return handler.send_error(404)
    try:
        data = (FONT_DIR / f"{key}.ttf").read_bytes()
    except OSError:
        return handler.send_error(404)
    handler.send_response(200)
    handler.send_header("Content-Type", "font/ttf")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "private, max-age=604800")
    handler.end_headers()
    handler.wfile.write(data)


def handle_get(handler, path, query):
    try:
        if not arrange.our_host(handler):
            return handler.send_error(403)
        q = parse_qs(query or "", keep_blank_values=True)
        if path == "/reel.html":
            return _get_page(handler, q)
        if path == "/reel-state":
            return _get_state(handler, q)
        if path == "/reel-font":
            return _get_font(handler, q)
        if path in ("/reel-job", "/reel-songs"):
            return _get_job_or_songs(handler, path, q)
        if path in ("/reel-footage", "/reel-video", "/reel-strip", "/reel-moment-still", "/reel-vault-clips", "/reel-vault-photos", "/reel-vault-still"):
            return _get_footage(handler, path, q)
        if path == "/reel-song":
            return _get_song(handler, q)
        if path == "/reel-frame":
            return _get_frame(handler, q)
        if path == "/reel-song-wave":
            if _cross_site(handler):
                return handler.send_error(403)
            kit = arrange.kit_by_name(_one(q, "kit"))
            sid = _one(q, "id")
            if kit is None or not SONG_ID.fullmatch(sid or ""):
                return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
            code, out = song_wave(kit, sid)
            return arrange._send_json(handler, out, code)
        return handler.send_error(404)
    except (RecordUnreadable, kit_mod.RecordUnread) as e:
        arrange.log(f"GET {path}: the {'reel' if isinstance(e, RecordUnreadable) else 'post kit'} record can't be read ({'damaged, no earlier copy' if e.damaged else 'would not open'})")
        try:
            if path in ("/reel-font", "/reel-video", "/reel-strip", "/reel-moment-still", "/reel-song", "/reel-vault-still"):
                handler.send_error(404)
            elif path.endswith(".html"):
                import arrange_page
                arrange._send_page(handler, arrange_page.plain_page(e.words))
            else:
                arrange._send_json(handler, {"ok": False, "words": e.words, "why": "unreadable"}, 409)
        except (Exception, SystemExit):
            pass
    except (Exception, SystemExit) as e:
        arrange.log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            if path in ("/reel-font", "/reel-video", "/reel-strip", "/reel-moment-still", "/reel-song", "/reel-vault-still"):
                handler.send_error(404)
            elif path.endswith(".html"):
                import arrange_page
                arrange._send_page(handler, arrange_page.plain_page(CANT_FIND))
            else:
                arrange._send_json(handler, {"ok": False, "words": OUR_WORDS["cant_reach"]}, 500)
        except (Exception, SystemExit):
            pass


def _json_body(handler, path, cap=None):
    try:
        handler.connection.settimeout(arrange.BODY_WAIT)
    except (OSError, AttributeError):
        pass
    bad = arrange.guard(handler, "application/json", POST_CAP if cap is None else cap, path)
    if bad:
        arrange._drain(handler)
        arrange._send_json(handler, {"ok": False, "words": bad[1]}, bad[0])
        return None
    raw = handler.rfile.read(int(handler.headers.get("Content-Length").strip()))
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        body = None
    if not isinstance(body, dict):
        arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 400)
        return None
    return body


def handle_post(handler, path, query):
    try:
        body = _json_body(handler, path)
        if body is None:
            return
        if path in ("/reel-version", "/reel-song-remove", "/reel-song-bring", "/reel-song-trim", "/reel-song-list", "/reel-frame", "/reel-showing", "/reel-editing") and _cross_site(handler):
            return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
        route = {"/reel-save": save_from_page, "/reel-make": start_make, "/reel-open": open_music,
                 "/reel-capcut": open_capcut_for_page, "/reel-moment": change_moments,
                 "/reel-version": version_route, "/reel-song-remove": remove_song, "/reel-song-bring": bring_song, "/reel-song-trim": trim_song, "/reel-song-list": song_list_route, "/reel-frame": frame_route,
                 "/reel-preview": preview_from_page, "/reel-video": save_video_from_page,
                 "/reel-editing": reel_simple.from_page,
                 "/reel-showing": note_showing}.get(path)
        if route is None:
            return arrange._send_json(handler, {"ok": False, "words": NOT_YET}, 404)
        code, out = route(body)
        return arrange._send_json(handler, out, code)
    except record_file.Unreadable as e:
        arrange.log(f"POST {path}: {e.path.name} can't be read right now, so nothing was saved")
        try:
            arrange._send_json(handler, {"ok": False, "words": e.words, "why": "unreadable"}, 409)
        except (Exception, SystemExit):
            pass
    except RecordUnreadable as e:
        arrange.log(f"POST {path}: the reel record can't be read ({'damaged, no earlier copy' if e.damaged else 'would not open'})")
        try:
            arrange._send_json(handler, {"ok": False, "words": e.words, "why": "unreadable"}, 409)
        except (Exception, SystemExit):
            pass
    except (Exception, SystemExit) as e:
        arrange.log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            arrange._send_json(handler, {"ok": False, "words": OUR_WORDS["cant_reach"]}, 500)
        except (Exception, SystemExit):
            pass


STYLE = r"""
*{box-sizing:border-box}body{margin:0;background:var(--cream);color:var(--ink);font:400 16px/1.55 var(--sans);-webkit-font-smoothing:antialiased}
.wrap{max-width:1040px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 9rem}
.bar{display:flex;align-items:center;gap:1rem;min-height:64px;border-bottom:1px solid var(--line)}
.brand b{font:600 16px/1 var(--sans)}.brand small{display:block;margin-top:4px;font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.homelink{display:inline-flex;align-items:center;gap:.45em;font:600 13.5px/1 var(--sans);color:#fff;background:var(--ink);text-decoration:none;padding:10px 16px 10px 13px;border-radius:999px;white-space:nowrap;transition:background .2s}.homelink:hover{background:var(--coral-2)}
.head{padding:clamp(1.8rem,4vw,3rem) 0 .6rem;display:grid;gap:.5rem}
.eyebrow{font:600 11px/1.3 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
h1{margin:0;font:600 clamp(30px,4.4vw,50px)/1.03 var(--sans);letter-spacing:-.035em}
.lede{margin:0;color:var(--ink-2);font-size:clamp(15.5px,1.3vw,17.5px);max-width:42em}

.step{background:var(--paper);border-radius:22px;padding:1.3rem;margin-top:1.1rem;box-shadow:0 1px 0 var(--line)}
.step h2{display:flex;align-items:center;gap:.6rem;margin:0 0 .3rem;font:600 21px/1.2 var(--sans);letter-spacing:-.02em}
.num{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--ink);color:#fff;font:600 13px/1 var(--sans);flex:none}
.step.done .num{background:var(--long)}
.say{margin:.2rem 0 .9rem;color:var(--ink-2);font-size:15px;max-width:44em}
.say b{color:var(--ink);font-weight:600}

.choice{display:flex;gap:.6rem;flex-wrap:wrap;margin:.2rem 0 1rem}
.opt{border:1.5px solid var(--line);background:var(--paper);border-radius:14px;padding:.75rem 1rem;text-align:left;cursor:pointer;font:inherit;color:inherit;min-width:220px;flex:1 1 220px;max-width:340px;transition:border-color .2s,box-shadow .2s}
.opt b{display:block;font-weight:600;font-size:15px}
.opt span{display:block;color:var(--ink-2);font-size:13.5px;line-height:1.35;margin-top:.15rem}
.opt:hover{border-color:var(--coral)}
.opt{position:relative}
a.opt{text-decoration:none;display:block}
.opt.on{border-color:var(--coral-2);background:#FFF6F2;box-shadow:0 0 0 1px var(--coral-2) inset}
.opt.on::after{content:"✓";position:absolute;top:.6rem;right:.75rem;width:22px;height:22px;border-radius:50%;background:var(--coral-2);color:#fff;font:700 12px/22px var(--sans);text-align:center}
.opt.on b{padding-right:1.6rem}
.tools{display:flex;gap:.7rem;align-items:center;margin:0 0 .6rem;min-height:34px}
.btn.small{padding:.35rem .9rem;font-size:14px}
.btn:disabled{opacity:.4;cursor:default}
.tools-say{font-size:13.5px;color:var(--ink-2,#6b625a)}
.ask{margin-top:.8rem}.ask label{display:block;font-size:14px;margin-bottom:.5rem}
.ask .ex{display:block;color:var(--ink-2);margin-top:.25rem;padding-left:.8rem;border-left:2px solid var(--coral-l)}
.ask textarea{width:100%;box-sizing:border-box;font:15px/1.45 var(--sans);padding:.6rem .8rem;border:1px solid var(--line);border-radius:10px;background:#fff;resize:vertical;min-height:4.6em}
.feel{display:flex;flex-wrap:wrap;align-items:center;gap:.45rem;margin-top:.75rem;font-size:14px}
.feel > b{font-weight:600;margin-right:.2rem}
.feel button{font:500 14px/1 var(--sans);padding:.55em .95em;border-radius:999px;border:1.5px solid var(--line);background:#fff;color:var(--ink);cursor:pointer}
.feel button:hover{border-color:var(--coral)}
.feel button.on{background:var(--coral-2);border-color:var(--coral-2);color:#fff}
.feel small{color:var(--ink-2);flex-basis:100%}
.feel input{font:15px/1.2 var(--sans);padding:.5em .8em;border:1.5px solid var(--coral-2);border-radius:999px;min-width:0;width:15em;max-width:100%;background:#fff;color:var(--ink)}
.feel input:focus{outline:2px solid var(--coral);outline-offset:0}
.ask textarea:focus{outline:2px solid var(--coral);outline-offset:0;border-color:transparent}
.result .leftout{background:#FFF8EC;border:1px solid #F3E3C3;border-radius:10px;padding:.6rem .8rem}
#reel .pick{aspect-ratio:auto;min-height:120px}
.tip{display:flex;gap:.8rem;align-items:flex-start;background:var(--cream);border-radius:14px;padding:.8rem 1rem;margin:0 0 1rem;font-size:14.5px}
.tip p{margin:0}
.tip .legend{margin:.35rem 0 0}
.opt .rec{display:inline-block;font:600 10px/1 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--coral-2);background:var(--coral-l);border-radius:999px;padding:.3em .55em;margin-left:.35rem;vertical-align:2px}

#reel{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:10px;min-height:120px}
#reel:empty::before{content:"Your reel is empty. Tap photos below to add them.";color:var(--ink-2);grid-column:1/-1;align-self:center;text-align:center;font:400 16px/1.3 var(--sans)}
.tile{position:relative;border-radius:12px;overflow:hidden;background:var(--sand-l);cursor:grab;user-select:none;-webkit-user-select:none;box-shadow:0 0 0 1px var(--line)}
.tile .ph{aspect-ratio:9/16;position:relative}
.tile img{width:100%;height:100%;object-fit:cover;display:block;pointer-events:none}
.pos{position:absolute;top:6px;left:6px;background:rgba(20,22,30,.72);color:#fff;font:600 12px/1 var(--sans);border-radius:999px;padding:.35em .6em}
.x{position:absolute;top:5px;right:5px;width:26px;height:26px;border-radius:50%;border:0;background:rgba(20,22,30,.65);color:#fff;font-size:16px;line-height:26px;cursor:pointer;padding:0}
.tile.long{box-shadow:0 0 0 3px var(--long)}
.tile.quick{box-shadow:0 0 0 3px var(--quick)}
.hold{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:5px;background:var(--paper)}
.hold button{border:1px solid var(--line);background:var(--paper);color:var(--ink-2);border-radius:8px;font:600 11.5px/1 var(--sans);padding:.45rem 0;cursor:pointer}
.hold button.lng.on{background:var(--long);border-color:var(--long);color:#fff}
.hold button.qk.on{background:var(--quick);border-color:var(--quick);color:#fff}
.ghost{opacity:.35}.chosen{outline:3px solid var(--coral);outline-offset:-3px}
.count{font-size:13.5px;color:var(--ink-2);margin-top:.7rem}
.count.warn{color:var(--coral-2)}
.legend{display:flex;gap:1rem;flex-wrap:wrap;font-size:13px;color:var(--ink-2);margin:.2rem 0 .9rem}
.legend i{display:inline-block;width:12px;height:12px;border-radius:4px;margin-right:.35rem;vertical-align:-1px}

details.all{margin-top:1rem;border-top:1px solid var(--line);padding-top:.8rem}
details.all summary{cursor:pointer;font-weight:600;font-size:15px}
#all{display:grid;grid-template-columns:repeat(auto-fill,minmax(86px,1fr));gap:8px;margin-top:.8rem}
.pick{position:relative;border-radius:10px;overflow:hidden;background:var(--sand-l);aspect-ratio:2/3;cursor:pointer;border:0;padding:0}
.pick img{width:100%;height:100%;object-fit:cover;display:block;transition:opacity .15s}
.pick .badge{position:absolute;right:5px;bottom:5px;background:var(--coral-2);color:#fff;font:700 12px/24px var(--sans);border-radius:999px;min-width:24px;height:24px;text-align:center;padding:0 6px;display:none}
.pick.in .badge{display:block}.pick.in img{opacity:.45}
.zoom{position:absolute;top:4px;right:4px;width:24px;height:24px;border-radius:50%;border:0;background:rgba(20,22,30,.55);color:#fff;font-size:12px;cursor:pointer;padding:0}

.btn{display:inline-flex;align-items:center;gap:.45rem;border:1px solid var(--line);background:var(--paper);color:var(--ink);border-radius:999px;padding:.62rem 1.1rem;font:600 14px/1 var(--sans);cursor:pointer;transition:all .2s var(--ease)}
.btn:hover{border-color:var(--coral);color:var(--coral-2)}
.btn.main{background:var(--ink);color:#fff;border-color:var(--ink)}.btn.main:hover{background:var(--coral-2);border-color:var(--coral-2);color:#fff}
.btn:disabled{opacity:.45;cursor:default}
.songs{display:grid;gap:.5rem;margin-top:.9rem}
.song{display:flex;align-items:center;gap:.75rem;border:1.5px solid var(--line);border-radius:14px;padding:.7rem .9rem;cursor:pointer;background:var(--paper);text-align:left;font:inherit;color:inherit;width:100%}
.song:hover{border-color:var(--coral)}
.song.on{border-color:var(--coral-2);background:#FFF6F2;box-shadow:0 0 0 1px var(--coral-2) inset}
.song .ic{width:34px;height:34px;border-radius:10px;background:var(--coral-l);color:var(--coral-2);display:grid;place-items:center;font-size:16px;flex:none}
.song b{display:block;font-weight:600;font-size:15px}
.song small{color:var(--ink-2);font-size:13px}
.song.none .ic{background:var(--sand-l);color:var(--ink-2)}
.waiting{font-size:14px;color:var(--ink-2);margin:.7rem 0 0}
.note{font-size:13px;color:var(--ink-2);margin:.9rem 0 0;max-width:46em}
.vibes{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:.6rem}
.vibes .opt{max-width:none}

.make{position:fixed;left:0;right:0;bottom:0;background:rgba(255,255,255,.96);backdrop-filter:blur(8px);border-top:1px solid var(--line);padding:.8rem 16px;z-index:5}
.make .in{max-width:1040px;margin:0 auto;display:flex;align-items:center;gap:1rem;flex-wrap:wrap}
.make .sum{flex:1 1 260px;font-size:14px;color:var(--ink-2)}
.make .sum b{color:var(--ink)}
#makeBtn{padding:.8rem 1.4rem;font-size:15px}
.result{display:none;margin-top:1.1rem;border-radius:22px;padding:1.2rem 1.3rem;background:var(--long-l)}
.result.on{display:block}
.result.bad{background:var(--coral-l)}
.result h3{margin:0 0 .3rem;font:600 19px/1.25 var(--sans)}
.result p{margin:.2rem 0;font-size:14.5px}
.result .acts{margin-top:.7rem;display:flex;gap:.5rem;flex-wrap:wrap}
.spin{display:inline-block;width:14px;height:14px;border:2px solid rgba(255,255,255,.4);border-top-color:#fff;border-radius:50%;animation:sp .8s linear infinite}
@keyframes sp{to{transform:rotate(360deg)}}
.vlist{display:grid;gap:.4rem;margin:.8rem 0 0}
.vid{display:flex;align-items:center;gap:.7rem;border:1px solid var(--line);border-radius:12px;padding:.55rem .8rem;font-size:14.5px}
.vid .ic{width:30px;height:30px;border-radius:9px;background:var(--coral-l);color:var(--coral-2);display:grid;place-items:center;font-size:13px;flex:none}
.vid small{color:var(--ink-2);margin-left:auto;white-space:nowrap}
.insight{background:#FFF8EC;border:1px solid #F3E3C3;border-radius:14px;padding:.85rem 1rem;margin:1rem 0 0;font-size:14px}
.insight b{font-weight:600}.insight p{margin:.35rem 0 0}
.paste{margin:1rem 0 0;font-size:14.5px}.paste p{margin:0 0 .45rem}
.paste .line{display:flex;align-items:center;gap:.7rem;justify-content:space-between;border:1.5px dashed var(--coral);border-radius:14px;padding:.6rem .7rem .6rem 1rem;max-width:520px;background:var(--paper)}
.paste .line span{font:500 17px/1.35 var(--sans)}
.mh{font:600 16px/1.2 var(--sans);margin:1.3rem 0 .2rem}
.undo-note{display:flex;gap:.7rem;align-items:center;font-size:14px;background:var(--ink);color:#fff;border-radius:12px;padding:.55rem .9rem;margin:.6rem 0 0;width:max-content;max-width:100%}
.undo-note button{background:none;border:0;color:#FFB59B;font:600 14px var(--sans);text-decoration:underline;cursor:pointer;padding:0}
.lb{position:fixed;inset:0;background:rgba(20,22,30,.92);display:none;place-items:center;z-index:50;cursor:zoom-out;padding:16px}
.lb.on{display:grid}.lb img{max-width:92vw;max-height:92vh;border-radius:12px}
.lbsay{color:#fff;font-size:14px;margin-top:10px;text-align:center}.lbsay:empty{display:none}
@media(max-width:560px){#reel{grid-template-columns:repeat(auto-fill,minmax(88px,1fr))}.opt{min-width:0;max-width:none}}
"""

FONT_CSS = "".join(
    "@font-face{font-family:'%s';src:url('/reel-font?f=%s') format('truetype');font-weight:%d;font-style:%s;font-display:swap}"
    % (fam, key, wt, st) for fam, wt, st, key in FACES)

REELS_CSS = r"""
.reels{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem;margin-top:1.2rem;padding:.75rem .9rem;background:var(--paper);border:1px solid var(--line);border-radius:16px;max-width:42em}
.reels label{font:600 13px/1 var(--sans);color:var(--ink-2);letter-spacing:.02em}
.reels select,.reels input{font:600 14px/1.2 var(--sans);color:var(--ink);background:var(--cream);border:1px solid var(--line);border-radius:999px;padding:.55rem 2rem .55rem .9rem;min-width:11em;max-width:100%}
.reels select{appearance:none;-webkit-appearance:none;cursor:pointer;background-image:linear-gradient(45deg,transparent 50%,var(--ink-2) 50%),linear-gradient(135deg,var(--ink-2) 50%,transparent 50%);background-position:calc(100% - 16px) 52%,calc(100% - 11px) 52%;background-size:5px 5px;background-repeat:no-repeat}
.reels input{padding-right:.9rem}
.reels .btn{padding:.55rem .95rem;font-size:13.5px}
.reels .btn.new{background:var(--ink);color:#fff;border-color:var(--ink)}
.reels .msg{font-size:13px;color:var(--ink-2);flex-basis:100%}
.reels .msg:empty{display:none}
.reels [hidden]{display:none!important}
.reels #verRenBox{display:inline-flex;flex-wrap:wrap;align-items:center;gap:.6rem}
"""


def reels_bar(w, label="reels_label", which="reels_which", new="reels_new", hide=False):
    e = html.escape
    return ("<div class='reels' id='reels'" + (" style='display:none' aria-hidden='true' data-single='1'" if hide else "") + ">"
            "<label for='verSel'>" + e(w[label]) + "</label>"
            "<select id='verSel' aria-label='" + e(w[which], quote=True) + "'></select>"
            "<button class='btn new' id='verNew' type='button'>" + e(w[new]) + "</button>"
            "<button class='btn' id='verRen' type='button'>" + e(w["reels_rename"]) + "</button>"
            "<span id='verRenBox' hidden><input id='verName' maxlength='" + str(reels.NAME_MAX) + "' aria-label='"
            + e(w["reels_name"], quote=True) + "'> <button class='btn' id='verSave' type='button'>" + e(w["reels_save"])
            + "</button> <button class='btn' id='verCancel' type='button'>" + e(w["reels_cancel"]) + "</button></span>"
            "<span class='msg' id='verMsg' role='status'></span>"
            "</div>")


REELS_JS = r"""
(function(){
  'use strict';
  window.ReelsBar = function(host){
    var $ = function(id){ return document.getElementById(id); };
    var W = host.words, VERS = [], CUR = 'v1', busy = false;
    function msg(t){ $('verMsg').textContent = t || ''; }
    function show(){
      var sel = $('verSel');
      if (document.activeElement === sel && sel.options.length === VERS.length) return;
      sel.textContent = '';
      VERS.forEach(function(v){
        var o = document.createElement('option');
        o.value = v.id; o.textContent = v.name; o.selected = v.id === CUR;
        sel.appendChild(o);
      });
      sel.value = CUR;
    }
    function set(vers, cur){
      if (!Array.isArray(vers) || !vers.length) return;
      VERS = vers; CUR = cur || vers[0].id;
      if (!busy) show();
    }
    function op(body){
      if (busy) return Promise.resolve(null);
      busy = true;
      msg(body.op === 'new' ? W.reels_starting : body.op === 'switch' ? W.reels_opening : '');
      return Promise.resolve(host.flush()).then(function(saved){
        if (saved === false) throw new Error('not saved');
        return host.post(body);
      }).then(function(res){
        busy = false;
        var j = (res && res.j) || {};
        if (!res || res.code !== 200 || !j.ok) { msg(j.words || W.reels_failed); show(); return null; }
        return j;
      }).catch(function(){ busy = false; msg(W.reels_reach); show(); return null; });
    }
    function renDone(){ $('verRenBox').hidden = true; $('verRen').hidden = false; $('verSel').hidden = false; }
    $('verSel').onchange = function(){
      var to = $('verSel').value;
      if (to === CUR) return;
      op({op: 'switch', id: to}).then(function(j){ if (j) host.reload(j); });
    };
    $('verNew').onclick = function(){ op({op: 'new'}).then(function(j){ if (j) host.reload(j); }); };
    $('verRen').onclick = function(){
      var v = VERS.filter(function(x){ return x.id === CUR; })[0] || {};
      $('verName').value = v.name || '';
      $('verRenBox').hidden = false; $('verRen').hidden = true; $('verSel').hidden = true;
      msg('');
      $('verName').focus(); $('verName').select();
    };
    $('verCancel').onclick = function(){ renDone(); $('verRen').focus(); };
    $('verSave').onclick = function(){
      var name = $('verName').value.trim();
      if (!name) return;
      op({op: 'rename', id: CUR, name: name}).then(function(j){
        if (!j) return;
        set(j.versions, j.current); msg(''); renDone(); show();
        if (host.renamed) host.renamed(j);
        $('verRen').focus();
      });
    };
    $('verName').onkeydown = function(e){
      if (e.key === 'Enter') { e.preventDefault(); $('verSave').click(); }
      if (e.key === 'Escape') { e.preventDefault(); $('verCancel').click(); }
      e.stopPropagation();
    };
    return {set: set, current: function(){ return CUR; }, list: function(){ return VERS.slice(); },
            name: function(){ var v = VERS.filter(function(x){ return x.id === CUR; })[0]; return VERS.length > 1 && v ? v.name : ''; }};
  };
})();
"""

PICK_CSS = r"""
.photoask{margin:1rem 0 .4rem;padding:.9rem 1rem;border:1px solid var(--line);border-radius:14px;background:var(--cream)}
.photoask label{display:block;font-size:14.5px;margin-bottom:.5rem}.photoask .ex{display:block;color:var(--ink-2);font-size:13.5px;margin-top:.25rem}
.photoask p{margin:.7rem 0 .45rem}
.photoask textarea{min-height:3.4em}
.photoask .line span{overflow-wrap:anywhere;min-width:0}
.noteok{display:flex;justify-content:flex-end;margin:.5rem 0 0}.noteok[hidden]{display:none}
.notesaved{display:flex;align-items:flex-start;gap:9px;padding:11px 14px;border:1px solid #D8D3CA;border-radius:8px;background:#fff;color:var(--ink);font-size:14px;line-height:1.4;cursor:text}
.notesaved[hidden]{display:none}
.notesaved svg{flex:none;margin-top:2px}
.notesaved span{flex:1 1 auto;min-width:0;white-space:pre-wrap;overflow-wrap:anywhere}
.notesaved button{flex:none;border:0;background:none;padding:0;font:600 13px/1.5 var(--sans);color:var(--coral-2);text-decoration:underline;cursor:pointer}
.notesaved button:focus-visible{outline:2px solid var(--coral);outline-offset:2px}
.fb{margin:.35rem 0 0;font-size:14px}.fb+.fb{margin-top:.1rem}
.fb>summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:.45rem;padding:.3rem 0;color:var(--ink-2);font-weight:500}
.fb>summary::-webkit-details-marker{display:none}
.fb>summary:hover{color:var(--ink)}
.fb>summary::after{content:'';width:.38em;height:.38em;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:translateY(-.15em) rotate(45deg);transition:transform .15s}
.fb[open]>summary{color:var(--ink)}.fb[open]>summary::after{transform:translateY(.1em) rotate(-135deg)}
.fb .fbin{margin:.3rem 0 .4rem}
"""

SELECT_CSS = r"""
.tile.picked .ph{outline:3px solid var(--coral-2);outline-offset:2px;border-radius:12px}
.tile.picked .ph::after,.pick.picked::after{content:'\2713';position:absolute;bottom:6px;left:6px;width:20px;height:20px;border-radius:50%;background:var(--coral-2);color:#fff;display:grid;place-items:center;font:700 11px/1 var(--sans);z-index:2}
.pick.picked{outline:3px solid var(--coral-2);outline-offset:1px}
.tile.riding{opacity:.3}
[data-count]::before{content:attr(data-count) ' photos';position:absolute;z-index:5;top:-10px;right:-10px;background:var(--ink);color:#fff;font:600 11px/1 var(--sans);padding:5px 8px;border-radius:999px;white-space:nowrap}
.tile[data-count],.pick[data-count]{position:relative}
.selbar{margin:.2rem 0 .7rem;font-size:13.5px;color:var(--ink-2);display:flex;flex-wrap:wrap;align-items:center;gap:.35rem}
.selbar b{color:var(--ink)}
.selbar button{border:1px solid var(--line);background:var(--paper);border-radius:999px;padding:.35rem .7rem;font:600 12.5px/1 var(--sans);cursor:pointer;color:var(--ink)}
.selbar button:hover{border-color:var(--coral)}
"""

TRIM_CSS = r"""
.trim{position:fixed;inset:0;z-index:60;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(31,36,48,.45)}
.trim[hidden]{display:none}
.trim .box{background:var(--paper);border-radius:20px;width:min(720px,100%);max-height:calc(100vh - 32px);overflow:auto;padding:1.2rem 1.2rem 1rem;box-shadow:0 20px 60px rgba(31,36,48,.3)}
.trim h3{margin:0 0 .2rem;font:600 18px/1.25 var(--sans)}
.trim .hint{margin:0 0 .8rem;color:var(--ink-2);font-size:13.5px}
.trim .x{float:right;border:0;background:none;font-size:22px;line-height:1;color:var(--ink-2);cursor:pointer}
.trim .vwrap{display:flex;justify-content:center;background:#111;border-radius:12px;overflow:hidden}
.trim video{max-height:min(42vh,380px);max-width:100%;display:block}
.trim .novid{color:#ddd;font-size:13px;padding:2rem 1rem}
.trim .bar{position:relative;height:74px;margin:1.1rem 0 0;border-radius:10px;background:var(--sand-l);overflow:visible;touch-action:none;cursor:pointer;user-select:none}
.trim .film{position:absolute;inset:0;border-radius:10px;overflow:hidden}
.trim .film img{position:absolute;top:0;height:100%;object-fit:cover}
.trim .dim{position:absolute;top:0;bottom:0;background:rgba(31,36,48,.55);pointer-events:none}
.trim .dim.l{left:0;border-radius:10px 0 0 10px}.trim .dim.r{right:0;border-radius:0 10px 10px 0}
.trim .sel{position:absolute;top:-3px;bottom:-3px;border:3px solid var(--coral);border-radius:8px;box-sizing:border-box;cursor:grab}
.trim .h{position:absolute;top:-3px;bottom:-3px;width:18px;background:var(--coral);cursor:ew-resize;display:flex;align-items:center;justify-content:center}
.trim .h::after{content:'';width:3px;height:22px;border-radius:2px;background:#fff}
.trim .h.a{left:-12px;border-radius:8px 0 0 8px}.trim .h.b{right:-12px;border-radius:0 8px 8px 0}
.trim .head{position:absolute;top:-6px;bottom:-6px;width:2px;background:#fff;box-shadow:0 0 0 1px rgba(0,0,0,.4);pointer-events:none}
.trim .ticks{position:relative;height:18px;margin-top:.35rem;font-size:11px;color:var(--ink-2)}
.trim .ticks span{position:absolute;transform:translateX(-50%)}.trim .ticks span:first-child{transform:none}.trim .ticks span:last-child{transform:translateX(-100%)}
.trim .say{margin:.5rem 0 .2rem;font-size:14.5px;text-align:center}
.trim .nudges{display:flex;justify-content:space-between;gap:.6rem;flex-wrap:wrap;margin:.5rem 0 .2rem;font-size:13px;color:var(--ink-2)}
.trim .nudges > span{display:flex;align-items:center;gap:.3rem}
.trim .nudges button,.trim .acts button{border:1px solid var(--line);background:var(--paper);color:var(--ink);border-radius:999px;padding:.45rem .75rem;font:600 13px/1 var(--sans);cursor:pointer}
.trim .acts{display:flex;justify-content:flex-end;gap:.5rem;margin-top:.9rem}
.trim .acts .main{background:var(--ink);color:#fff;border-color:var(--ink)}
.trim .acts .main:hover{background:var(--coral-2);border-color:var(--coral-2)}
.trim .pcnote{margin:.5rem 0 0;font-size:13px;color:var(--ink-2);text-align:center}
"""

OUR_CSS = r"""
[hidden]{display:none!important}
.reelwrap{position:relative}
.ins{position:absolute;width:4px;border-radius:3px;background:var(--coral-2);pointer-events:none;display:none;box-shadow:0 0 0 2px rgba(212,100,63,.22);z-index:3}
.ins.on{display:block}
#reel .tile{touch-action:none}
#all .pick{touch-action:pan-y}
#reel img,#all img{pointer-events:none;-webkit-user-drag:none;user-select:none}
.tile.dragging,.pick.dragging{opacity:.35}
.tile .ph .wait,.pick .wait{position:absolute;inset:0;display:grid;place-items:center;text-align:center;padding:8px;font-size:12px;line-height:1.3;color:var(--ink-2)}
.notice{font-size:13.5px;color:var(--coral-2)}
.notice button{margin-left:.5rem}
.limit{display:none}.limit.on{display:block}
body.arr-dragging,body.arr-dragging *{cursor:grabbing!important;user-select:none!important;-webkit-user-select:none!important}
.arr-lift{position:fixed;left:0;top:0;z-index:9999;pointer-events:none;will-change:transform;transform-origin:0 0}
.arr-lift .pic{width:100%;height:100%;border-radius:12px;overflow:hidden;background:var(--sand-l);box-shadow:0 0 0 3px #fff,0 18px 36px -12px rgba(0,0,0,.5)}
.arr-lift .pic img{display:block;width:100%;height:100%;object-fit:cover}
.arr-lift .say{position:absolute;left:50%;top:100%;transform:translateX(-50%);margin-top:8px;white-space:nowrap;background:var(--ink);color:#fff;font:600 12.5px/1 var(--sans);padding:6px 10px;border-radius:8px;display:none}
.arr-lift .say.on{display:block}
"""

V27_CSS = r"""
.kinds{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-top:1rem}
.kind{display:grid;gap:.35rem;padding:1.1rem 1.2rem;border:1.5px solid var(--line);border-radius:16px;background:var(--paper);text-decoration:none;color:var(--ink);cursor:pointer;transition:border-color .2s,box-shadow .2s}
.kind:hover{border-color:var(--coral-2);box-shadow:0 0 0 1px var(--coral-2)}
.kind b{font:600 17px/1.2 var(--sans)}.kind span{color:var(--ink-2);font-size:14px}.kind span.pcnote{color:var(--coral-2);font-size:13px}
.watch .pcnote{color:var(--coral-2);margin-top:-.2rem}
.chooser h2{margin-bottom:.3rem}
.vdrop{border:1.5px solid var(--line);border-radius:14px;background:var(--paper);padding:0}
.vdrop summary{list-style:none;display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;align-items:center;padding:8px 12px 8px 8px;cursor:pointer}
.vdrop summary::-webkit-details-marker{display:none}
.vdrop .vthumbs{display:flex}.vdrop .vthumbs img{width:34px;height:46px;object-fit:cover;border-radius:6px;border:2px solid var(--paper);margin-left:-10px;background:#222}.vdrop .vthumbs img:first-child{margin-left:0}
.vdrop summary b{font:600 14px/1.2 var(--sans)}.vdrop summary small{display:block;color:var(--ink-2);font-size:12.5px;margin-top:2px}
.vdrop .car{color:var(--ink-2);transition:transform .2s}.vdrop[open] .car{transform:rotate(180deg)}
.vdrop .vcard{margin:0 8px 8px;border-radius:10px}
.vid.vcard{display:grid;grid-template-columns:44px minmax(0,1fr);gap:10px;padding:6px 10px 6px 6px;background:var(--paper)}.vid.vcard img{width:44px;height:58px;object-fit:cover;border-radius:7px;background:#222;display:block}.vid.vcard b{font:600 13.5px/1.25 var(--sans)}.vid.vcard small{display:block;color:var(--ink-2);font-size:12px;margin-top:2px}
.vid.vcard small{margin-left:0;white-space:normal}
.vdrop .spin{border-color:rgba(0,0,0,.15);border-top-color:var(--coral-2);vertical-align:-2px}
.reelstick{position:sticky;top:0;z-index:20;background:var(--paper);margin:0 -1.3rem;padding:.7rem 1.3rem .8rem;max-height:46vh;overflow-y:auto;border-radius:0 0 16px 16px}
.reelstick.stuck{box-shadow:0 12px 24px -10px rgba(31,36,48,.28);border-bottom:1px solid var(--line)}
.addph{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap;margin-top:1rem}
.step h2{margin:0 0 .55rem}
.say{max-width:64em;margin:.3rem 0 1rem;line-height:1.55}
.linkbtn{border:0;background:none;padding:.3rem .2rem;font:600 13px/1 var(--sans);color:var(--ink-2);text-decoration:underline;cursor:pointer}
.songpick{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap;margin:.6rem 0}
.ph .crop{position:absolute;bottom:6px;left:6px;width:26px;height:26px;border-radius:50%;border:0;padding:0;background:rgba(20,22,30,.55);color:#fff;display:grid;place-items:center;cursor:pointer}
.ph .crop:hover{background:rgba(20,22,30,.8)}.ph .crop svg{width:15px;height:15px;display:block}
.tile.picked .ph::after{left:auto;right:6px}
.frbg{position:fixed;inset:0;z-index:60;background:rgba(31,36,48,.55);display:flex;align-items:center;justify-content:center;padding:16px}
.frbg[hidden]{display:none}
.frbox{background:var(--paper);border-radius:20px;padding:18px;max-width:420px;width:100%;max-height:calc(100vh - 32px);overflow:auto}
.frbox h3{margin:0 0 .3rem;font:600 19px/1.2 var(--sans)}
.frphone{position:relative;width:240px;max-width:100%;aspect-ratio:9/16;margin:.6rem auto;border-radius:20px;overflow:hidden;background:#111;cursor:grab;touch-action:none}
.frphone:active{cursor:grabbing}
.frphone img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;user-select:none;-webkit-user-drag:none}
.frzoom{display:flex;gap:.6rem;align-items:center;font:600 13px/1 var(--sans);margin:.4rem 0}.frzoom input{flex:1}
.frsay{color:var(--ink-2);font-size:13px;min-height:1em;margin:.2rem 0 .6rem}
.fracts{display:flex;gap:.5rem;align-items:center}.fracts .grow{flex:1}
.pvleft{display:block;margin-top:.35rem;color:var(--coral-2,#c0583a);font-weight:600}
.trimbox{border:1.5px solid var(--line);border-radius:16px;background:var(--paper);padding:14px;margin:.4rem 0 .8rem}
.trimbox[hidden]{display:none}
.renrow{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;margin:.2rem 0 .8rem}.renrow[hidden]{display:none}
.renrow input{font:500 15px/1.2 var(--sans);padding:.6rem .8rem;border-radius:12px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink);min-width:min(320px,100%)}
.waiting .linkbtn{margin-left:.4rem}
.trimwave{position:relative;height:96px;margin:28px 0 6px;border-radius:10px;background:var(--sand-l,#f2ede4);touch-action:none;cursor:pointer}
.trimwave canvas{position:absolute;inset:0;width:100%;height:100%}
.trimout{position:absolute;top:0;bottom:0;background:rgba(31,36,48,.55);pointer-events:none}
.trimout.l{left:0;border-radius:10px 0 0 10px}.trimout.r{right:0;border-radius:0 10px 10px 0}
.th{position:absolute;top:-6px;bottom:-6px;width:14px;margin-left:-7px;border:0;border-radius:6px;background:var(--coral,#F07F5A);cursor:ew-resize;padding:0;box-shadow:0 1px 4px rgba(0,0,0,.25)}
.th span{position:absolute;bottom:100%;margin-bottom:6px;left:50%;transform:translateX(-50%);white-space:nowrap;font:600 11.5px/1 var(--sans);color:var(--ink)}
.tph{position:absolute;top:0;bottom:0;width:2px;background:#fff;pointer-events:none}
.tph[hidden]{display:none}
.trimtimes{font:600 13.5px/1.3 var(--sans);margin:.3rem 0 .6rem}
.trimacts{display:flex;gap:.5rem;flex-wrap:wrap;align-items:center}.trimacts .grow{flex:1}
.songpick select{font:500 15px/1.2 var(--sans);padding:.65rem .8rem;border-radius:12px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink);min-width:min(320px,100%);max-width:100%}
.linkbtn.sure{color:#fff;background:var(--coral-2);text-decoration:none;border-radius:999px;padding:.45rem .75rem}
.toq{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap;margin-top:.6rem}.toq #qAsk2{flex-basis:100%}
.toq .went,.result .went{font-size:14px;color:var(--ink-2);margin:0}
.toq[hidden],.linkbtn[hidden],.edwait[hidden]{display:none!important}
@media(max-width:620px){.reelstick{position:static;max-height:none;overflow:visible;margin:0;padding:0;border-radius:0}}
[data-kind-hidden]{display:none!important}
.bar .homelink+.homelink{margin-left:-.4rem}
.make{z-index:25}
@media(max-width:620px){.bar{flex-wrap:wrap;padding:.6rem 0}.bar .homelink{white-space:normal}.bar .homelink+.homelink{margin-left:0}}
"""

WATCH_CSS = r"""
.watch .wgrid{display:grid;grid-template-columns:auto minmax(0,1fr);gap:1.4rem;align-items:start;margin-top:.9rem}
@media (max-width:720px){.watch .wgrid{grid-template-columns:1fr}}
.pvphone{position:relative;width:270px;aspect-ratio:9/16;border-radius:22px;overflow:hidden;background:#111;box-shadow:0 10px 30px rgba(31,36,48,.18)}
.pvphone img,.pvphone video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.pvphone img.fit,.pvphone video.fit{object-fit:contain}.pvphone video.pvwait{opacity:0;pointer-events:none}
.pvphone video[hidden],.pvphone img[hidden],.pvempty[hidden]{display:none!important}
.pvempty{position:absolute;inset:0;display:grid;place-items:center;text-align:center;padding:1.4rem;color:#ddd;font-size:14px;line-height:1.4}
.pvplay{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:64px;height:64px;border-radius:50%;border:0;background:rgba(255,255,255,.88);color:#1F2430;font-size:24px;cursor:pointer;box-shadow:0 4px 18px rgba(0,0,0,.25)}
.pvplay.playing{opacity:0}.pvphone:hover .pvplay.playing{opacity:.85}
.pvbar{position:absolute;left:10px;right:10px;top:10px;height:3px;border-radius:2px;background:rgba(255,255,255,.35)}.pvbar i{display:block;height:100%;width:0;background:#fff;border-radius:2px}
.wctl{display:grid;gap:.55rem;align-content:start;min-width:0}
.wl{font:600 12px/1.2 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--ink-2);margin-top:.35rem}
.wrow{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap}
.wrow select{font:500 14px/1.2 var(--sans);padding:.55rem .7rem;border-radius:12px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink);max-width:100%}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chips button{border:1.5px solid var(--line);background:var(--paper);border-radius:999px;padding:.5rem .9rem;font:600 13px/1 var(--sans);cursor:pointer;color:var(--ink)}
.chips button.on{border-color:var(--coral-2);background:var(--coral-l);color:var(--coral-2)}
.say.sm{font-size:13px}
#pvSaved .spin{border-color:rgba(0,0,0,.15);border-top-color:var(--coral-2);vertical-align:-2px;margin-right:.3rem}
.pvphone{container-type:inline-size}
.pvtext{position:absolute;transform:translateY(-50%);text-align:center;font-weight:700;font-size:6.1cqw;line-height:1.25;z-index:4;cursor:move;touch-action:none;user-select:none;outline:1.5px dashed transparent;outline-offset:3px;border-radius:4px}
.pvphone:hover .pvtext{outline-color:rgba(255,255,255,.85)}
.pvknob{position:absolute;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;background:#fff;border:2.5px solid var(--coral-2);z-index:6;cursor:nwse-resize;touch-action:none;box-shadow:0 1px 4px rgba(0,0,0,.4)}
.pvknob[hidden]{display:none!important}
.oshint{margin:-.1rem 0 .1rem!important}
.pvtext[hidden],#osBox[hidden],#pvSaveVid[hidden]{display:none!important}
.pvtext span{box-decoration-break:clone;-webkit-box-decoration-break:clone;padding:.05em .3em}
#osBox{display:grid;gap:.45rem}
#osText{font:500 15px/1.4 var(--sans);padding:.6rem .75rem;border-radius:12px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink);resize:vertical;width:100%}
.wrow.os select{font:500 13.5px/1.2 var(--sans);padding:.5rem .6rem;border-radius:10px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink)}
#pvSaved:empty{display:none}
"""

EDITOR_CSS = r"""
.wl{font:600 12px/1.2 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--ink-2);margin-top:.35rem}
.ed{margin:.6rem 0 1.2rem;padding:1rem;border-radius:18px;background:var(--cream);border:1px solid var(--line)}
.say.sm{font-size:13px}
.edplayer{position:relative;background:#111;border-radius:14px;overflow:hidden;height:min(520px,70vh);aspect-ratio:9/16;max-width:100%;display:grid;place-items:center}
.edplayer video{width:100%;height:100%;object-fit:contain;display:block}
.edwait{position:absolute;inset:0;display:grid;place-items:center;padding:1rem;text-align:center;color:#ccc;font-size:14px}
.edwait[hidden],.edsel[hidden],.linkbtn[hidden],.songs[hidden]{display:none!important}
.edrow{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap}
.edtime{font:600 14px/1 var(--sans);font-variant-numeric:tabular-nums;color:var(--ink-2);margin-left:.3rem}
.edsel{background:var(--paper);border:1.5px solid var(--coral-2);border-radius:14px;padding:.75rem .9rem;display:grid;gap:.45rem}
.edsel b{font-size:15px}.edsel small{color:var(--ink-2);font-size:13px}
.edtlbar{display:flex;justify-content:space-between;align-items:center;margin:.9rem 0 .35rem}
.edtl{position:relative;height:74px;border-radius:10px;overflow:hidden;background:#222;cursor:ew-resize;touch-action:none;user-select:none;-webkit-user-select:none}
.edthumbs{position:absolute;inset:0}.edthumbs img{position:absolute;top:0;height:100%;object-fit:cover;opacity:.9;pointer-events:none}
.edmarks{position:absolute;inset:0}
.tm{position:absolute;top:0;bottom:0;background:rgba(255,255,255,.18);border:2px solid rgba(255,255,255,.75);border-radius:6px;cursor:pointer}
.tm.sel{background:rgba(240,127,90,.35);border-color:#F07F5A}
.tm.edit{border-color:#fff;box-shadow:0 0 0 2px #D4643F}
.tm i{position:absolute;left:4px;top:3px;font:700 10px/1 var(--sans);color:#fff;font-style:normal;text-shadow:0 1px 2px rgba(0,0,0,.6)}
.tm .hl,.tm .hr{position:absolute;top:-2px;bottom:-2px;width:12px;background:#fff;border-radius:4px;cursor:ew-resize}.tm .hl{left:-7px}.tm .hr{right:-7px}
.edph{position:absolute;top:0;bottom:0;width:2px;background:#F07F5A;box-shadow:0 0 0 1px rgba(0,0,0,.3);pointer-events:none}
.edruler{position:relative;height:20px;margin-bottom:3px;font:500 11.5px/1 var(--sans);color:var(--ink-2);font-variant-numeric:tabular-nums;border-bottom:1px solid var(--line)}
.edruler span{position:absolute;bottom:0;padding:0 0 5px 4px;border-left:1px solid var(--ink-2)}
.edruler i{position:absolute;bottom:0;height:5px;border-left:1px solid var(--line)}
.edgrid{display:grid;grid-template-columns:auto minmax(0,1fr);gap:1.2rem;align-items:stretch}
@media (max-width:820px){.edgrid{grid-template-columns:1fr}}
.edleft{display:grid;gap:.5rem;justify-items:center;align-content:start}
.edplayer{cursor:pointer}
.edbig{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:64px;height:64px;border-radius:50%;border:0;background:rgba(255,255,255,.88);color:#1F2430;font-size:24px;cursor:pointer;box-shadow:0 4px 18px rgba(0,0,0,.3);z-index:2}
.edbig[hidden],.moments[hidden],.vpmenu[hidden]{display:none!important}
.edunder{display:flex;align-items:center;gap:.4rem}
.edunder .ic{border:1.5px solid var(--line);background:var(--paper);border-radius:999px;height:36px;min-width:36px;padding:0 .7rem;font:600 13px/1 var(--sans);cursor:pointer;color:var(--ink)}
.edunder .ic.play{background:var(--ink);color:#fff;border-color:var(--ink);min-width:46px;font-size:15px}
.edright{display:flex;flex-direction:column;gap:.5rem;min-width:0;max-height:min(600px,calc(70vh + 50px))}
.vpick{position:relative}
.vpbtn{width:100%;display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:10px;align-items:center;text-align:left;border:1.5px solid var(--line);background:var(--paper);border-radius:12px;padding:6px 10px 6px 6px;cursor:pointer;font:inherit;color:var(--ink)}
.vpbtn img,.vpmenu img{width:44px;height:58px;object-fit:cover;border-radius:7px;background:#222;display:block}
.vpbtn b,.vpmenu b{font:600 13.5px/1.25 var(--sans);overflow-wrap:anywhere}.vpbtn small,.vpmenu small{display:block;color:var(--ink-2);font-size:12px;margin-top:2px}
.vpbtn .car{color:var(--ink-2);font-size:13px}
.vpmenu{position:absolute;z-index:30;left:0;right:0;top:calc(100% + 6px);background:var(--paper);border:1px solid var(--line);border-radius:14px;box-shadow:0 12px 32px rgba(31,36,48,.18);padding:6px;display:grid;gap:4px;max-height:340px;overflow:auto}
.vpmenu button{display:grid;grid-template-columns:44px minmax(0,1fr);gap:10px;align-items:center;text-align:left;border:0;background:none;border-radius:10px;padding:5px;cursor:pointer;font:inherit;color:var(--ink)}
.vpmenu button:hover,.vpmenu button.on{background:var(--coral-l)}
.cl-head{display:flex;align-items:baseline;gap:.6rem;flex-wrap:wrap;margin-top:.3rem}
.clist{display:grid;gap:6px;overflow:auto;min-height:120px;flex:1 1 auto;padding-right:2px}
.ci{display:grid;grid-template-columns:40px minmax(0,1fr) auto auto;gap:9px;align-items:center;border:1.5px solid var(--line);background:var(--paper);border-radius:12px;padding:5px 8px 5px 5px;cursor:pointer}
.ci img{width:40px;height:56px;object-fit:cover;border-radius:6px;background:#222;display:block}
.ci b{font:600 13px/1.25 var(--sans);display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ci small{color:var(--ink-2);font-size:11.5px;font-variant-numeric:tabular-nums}
.ci.edit{border-color:var(--coral-2);box-shadow:0 0 0 1px var(--coral-2)}
.ci .cin{border:1.5px solid var(--line);background:var(--paper);border-radius:999px;padding:.35rem .65rem;font:600 12px/1 var(--sans);cursor:pointer;color:var(--ink);white-space:nowrap}
.ci.sel .cin{background:var(--coral-2);border-color:var(--coral-2);color:#fff}
.ci .cx{border:0;background:none;color:var(--ink-2);font-size:18px;line-height:1;cursor:pointer;padding:2px 4px;border-radius:6px}.ci .cx:hover{background:#F8E1DC;color:#C2412D}
.ci .num{width:20px;height:20px;font-size:11px}
.edsel{flex:none}
.edtip{margin:.45rem 0 0}
.tm{cursor:grab}.tm.edit .hl,.tm.edit .hr{display:block}
.tcut{position:absolute;top:0;bottom:0;border:3px solid #F07F5A;background:rgba(240,127,90,.42);border-radius:6px;pointer-events:none;z-index:3;box-shadow:0 0 0 1px rgba(0,0,0,.25)}
.tcut.live{background:repeating-linear-gradient(135deg,rgba(240,127,90,.5) 0 10px,rgba(240,127,90,.32) 10px 20px)}
.tcut .cl,.tcut .cr{position:absolute;top:-3px;bottom:-3px;width:14px;background:#F07F5A;pointer-events:auto;cursor:ew-resize;display:grid;place-items:center}
.tcut .cl{left:-10px;border-radius:6px 0 0 6px}.tcut .cr{right:-10px;border-radius:0 6px 6px 0}
.tcut .cl::after,.tcut .cr::after{content:'';width:2px;height:22px;border-radius:2px;background:#fff}
.tcut.live .cr{display:none}
.tcut.set{pointer-events:auto;cursor:grab}.tcut.added{background:rgba(240,127,90,.22);border-style:dashed}.tcut.set:active{cursor:grabbing}
.tcut b{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);font:700 12px/1 var(--sans);color:#fff;background:#D4643F;padding:4px 7px;border-radius:999px;white-space:nowrap}
.tcut.tiny b{left:calc(100% + 14px);transform:translateY(-50%)}
#edIn.rec{background:#F07F5A;border-color:#F07F5A;color:#fff}
.edright{max-height:none}
.clist{overflow:visible;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));align-content:start}
.clist .ci{grid-template-columns:40px minmax(0,1fr) auto auto;gap:7px}.clist .ci small{display:block;white-space:normal;line-height:1.3}.clist .ci b{white-space:normal;line-height:1.25}.clist .ci .cin{padding:.32rem .55rem}
.ci .yours{display:inline-block;font:700 10px/1 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:#5A4FA8;background:#ECE8FB;padding:3px 7px;border-radius:999px;margin-bottom:3px}
.clist{align-items:start}.clist .ci.wide{grid-column:1/-1}
.descline{display:grid;gap:.35rem;background:var(--paper);border:1.5px dashed rgba(212,100,63,.45);border-radius:12px;padding:.6rem .75rem;font-size:13.5px;color:var(--ink-2)}
.descline[hidden]{display:none!important}
.descline .line{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}
.descline #descWords{font:500 15.5px/1.3 var(--sans);color:var(--ink)}
.edtip.pcnote{color:var(--coral-2)}
"""

def pc_footage():
    try:
        return not _video().can_look()
    except Exception:
        return this_computer.WINDOWS


def pc_footage_stopped():
    try:
        return bool(_video().stopped_by_windows())
    except Exception:
        return False


def no_saved_video():
    try:
        return not _video().avfoundation_here()
    except Exception:
        return this_computer.WINDOWS


def _hidden(kind, shown):
    return "" if kind in shown else " hidden data-kind-hidden='1'"


def _footage_section(w, num, kind="bts"):
    e = html.escape
    pc = pc_footage()
    feels = "".join("<button type='button' data-f='" + f + "'>" + e(w["feel_" + f]) + "</button>" for f in FEELS)
    return (
        "<section class='step' id='step0'" + _hidden(kind, ("bts", "broll")) + ">"
        "<h2><span class='num'>" + str(num) + "</span>" + e(w["foot_h2"]) + "</h2>"
        "<div id='btsBox' hidden>"
        "<p class='say'>" + w["foot_say2_html"] + "</p>"
        "<button class='btn main' id='addFootage' type='button'>" + e(w["add_footage"]) + "</button>"
        "<p class='waiting' id='footWaiting'></p>"
        "<div class='vlist' id='vlist'></div>"
        "<div class='insight'" + (" hidden" if pc else "") + "><b>" + e(w["insight_b"]) + "</b><p id='insightWords'>" + e(w["insight_words"]) + "</p>"
        "<p>" + w["quick_fix_html"] + "</p></div>"
        "<div class='paste' id='pasteBox'>"
        "<div class='ask'><label for='askIn'>" + w["ask_label_html"]
        + "<span class='ex'>" + e(w["ask_ex1"]) + "</span><span class='ex'>" + e(w["ask_ex2"]) + "</span></label>"
        "<textarea id='askIn' rows='3' maxlength='600' placeholder='" + e(w["ask_placeholder"], quote=True) + "'></textarea>"
        "<div class='feel' id='feelRow' hidden><b>" + e(w["feel_b"]) + "</b>" + feels
        + "<button type='button' data-f='own' id='feelOwnBtn'>" + e(w["feel_own"]) + "</button>"
        "<input id='feelOwn' maxlength='40' placeholder='" + e(w["feel_placeholder"], quote=True) + "' hidden>"
        "<small>" + w["feel_small_html"] + "</small></div></div>"
        "<p id='pasteSay'>" + e((this_computer.NO_LOOK_STOPPED_PC if pc_footage_stopped() else this_computer.NO_LOOK_PC) if pc else w["paste_say"]) + "</p>"
        "<div class='line'" + (" hidden" if pc else "") + "><span id='pasteWords'>" + e(w["paste_plain"]) + "</span>"
        "<button class='btn' id='copyLine' type='button'>" + e(w["copy"]) + "</button></div></div>"
        + editor_html(w, pc) +
        "<div id='undoNote'></div>"
        "</div></section>")


def editor_html(w, pc=False):
    e = html.escape
    return (
        "<h3 class='mh'>" + e(w["ed_h3"]) + "</h3>"
        "<p class='say' id='edSayTop'>" + (this_computer.WATCH_PC_HTML if pc else e(w["ed_say"])) + "</p>"
        "<div class='ed' id='ed'>"
        "<div class='edgrid'>"
        "<div class='edleft'>"
        "<div class='edplayer' id='edPlayer'><video id='edVid' playsinline preload='auto'></video>"
        "<button class='edbig' id='edBig' type='button' aria-label='" + e(w["ed_play"], quote=True) + "'>&#9654;</button>"
        "<div class='edwait' id='edWait'>" + e(w["ed_wait"]) + "</div></div>"
        "<div class='edunder'><button class='ic' id='edBack' type='button' title='" + e(w["ed_back"], quote=True) + "' aria-label='" + e(w["ed_back"], quote=True) + "'>" + e(w["ed_back_b"]) + "</button>"
        "<button class='ic play' id='edPlay' type='button' aria-label='" + e(w["ed_play"], quote=True) + "'>&#9654;</button>"
        "<button class='ic' id='edFwd' type='button' title='" + e(w["ed_fwd"], quote=True) + "' aria-label='" + e(w["ed_fwd"], quote=True) + "'>" + e(w["ed_fwd_b"]) + "</button>"
        "<span class='edtime' id='edTime'>0:00.0</span></div>"
        "</div>"
        "<div class='edright'>"
        "<span class='wl'>" + e(w["ed_footage"]) + "</span>"
        "<div class='vpick'><button class='vpbtn' id='vpBtn' type='button' aria-haspopup='listbox' aria-expanded='false'></button>"
        "<div class='vpmenu' id='edTabs' role='listbox' hidden></div></div>"
        "<span class='wl'>" + e(w["ed_make"]) + "</span>"
        "<div class='edrow'><button class='btn small' id='edIn' type='button'>" + e(w["ed_in"]) + "</button>"
        "<button class='btn small' id='edOut' type='button'>" + e(w["ed_out"]) + "</button>"
        "<button class='btn main small' id='edAdd' type='button' disabled>" + e(w["ed_add"]) + "</button>"
        "<button class='linkbtn' id='edClear' type='button' hidden>" + e(w["ed_clear"]) + "</button></div>"
        "<p class='say sm' id='edSay'>" + e(w["ed_find"]) + "</p>"
        "<div class='cl-head'><span class='wl'>" + e(w["clips_wl"]) + "</span><span class='say sm' id='momentsSay'></span></div>"
        "<div class='descline' id='descBox' hidden><span>" + e(w["desc_say"]) + "</span>"
        "<div class='line'><span id='descWords'></span><button class='btn small' id='descCopy' type='button'>" + e(w["copy"]) + "</button></div></div>"
        "<div class='clist' id='clist'></div>"
        "<div class='edsel' id='edSel' hidden></div>"
        "</div></div>"
        "<div class='edtlbar'><span class='say sm' id='edWin'></span><button class='linkbtn' id='edZoom' type='button'>" + e(w["ed_zoom"]) + "</button></div>"
        "<div class='edruler' id='edRuler'></div>"
        "<div class='edtl' id='edTl'><div class='edthumbs' id='edThumbs'></div><div class='edmarks' id='edMarks'></div><div class='edph' id='edPh'></div></div>"
        + ("<p class='say sm edtip pcnote'>" + e(OUR_WORDS["editor_no_stills_pc"]) + "</p>" if pc else "") +
        "<p class='say sm edtip'>" + e(w["ed_tip"]) + "</p>"
        "</div>")


def _style_section(w, num, kind="bts"):
    e = html.escape
    cards = "".join("<button class='opt' type='button' data-style='" + st + "'><b>" + e(w["style_%s_b" % st]) + "</b>"
                    "<span>" + e(w["style_%s_s" % st]) + "</span></button>" for st in STYLES)
    return (
        "<section class='step' id='stepStyle' hidden" + ("" if kind == "bts" else " data-kind-hidden='1'") + ">"
        "<h2><span class='num'>" + str(num) + "</span>" + e(w["style_h2"]) + "</h2>"
        "<p class='say'>" + e(w["style_say"]) + "</p>"
        "<div class='vibes' id='styles'>" + cards + "</div>"
        "</section>")


NOTE_CHECK = ("<svg viewBox='0 0 16 16' width='15' height='15' role='img' aria-label='Saved'>"
              "<path d='M3 8.5l3.2 3.2L13 4.8' fill='none' stroke='#2F7D4F' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/></svg>")


def _note_done(key):
    e = html.escape
    return ("<div class='noteok' id='" + key + "OkRow'><button class='btn small' id='" + key + "Ok' type='button'>" + e(OUR_WORDS["note_ok"]) + "</button></div>"
            "<div class='notesaved' id='" + key + "Saved' hidden>" + NOTE_CHECK + "<span id='" + key + "Text'></span>"
            "<button id='" + key + "Edit' type='button'>" + e(OUR_WORDS["note_edit"]) + "</button></div>")


def _order_section(w, num, kind="photos"):
    e = html.escape
    return (
        "<section class='step' id='step1'" + _hidden(kind, ("bts", "photos")) + ">"
        "<h2><span class='num'>" + str(num) + "</span>" + e(w["order_h2"]) + "</h2>"
        "<p class='say'>" + e(w["order_say"]) + "</p>"
        "<div class='choice'>"
        "<button class='opt' id='useClaude' type='button'><b>" + e(w["claude_b"])
        + "<span class='rec' id='claudeRec' hidden>" + e(w["claude_rec"]) + "</span></b>"
        "<span id='claudeWords'>" + e(w["claude_words"]) + "</span></button>"
        "<button class='opt' id='useMine' type='button'><b>" + e(w["mine_b"]) + "</b><span>" + e(w["mine_words"]) + "</span></button>"
        "</div>"
        "<div class='paste ask photoask' id='photoAskBox'>"
        "<label for='photoAskIn'><b>" + e(w["photo_ask_b"]) + "</b>" + e(w["photo_ask_opt"])
        + "<span class='ex'>" + e(w["photo_ask_ex"]) + "</span></label>"
        "<textarea id='photoAskIn' rows='2' maxlength='" + str(PHOTO_ASK_MAX) + "' placeholder='"
        + e(w["photo_ask_placeholder"], quote=True) + "'></textarea>" + _note_done("photoAsk") +
        "<p>" + e(w["photo_then"]) + "</p>"
        "<div class='line'><span id='photoPaste'>" + e(w["photo_plain"]) + "</span>"
        "<button class='btn' id='copyPhoto' type='button'>" + e(w["copy"]) + "</button></div>"
        "</div>"
        "<div class='tip'><div><p>" + w["tip_html"] + "</p>"
        "<div class='legend'><span><i style='background:var(--long)'></i>" + e(w["legend_long"]) + "</span>"
        "<span><i style='background:var(--quick)'></i>" + e(w["legend_quick"]) + "</span></div></div></div>"
        "<div class='tools'><button class='btn small' id='undoBtn' type='button' disabled>" + e(w["undo"]) + "</button>"
        "<span class='tools-say' id='undoSay'></span><span class='notice' id='notice'></span></div>"
        "<p class='selbar' id='reelSel' hidden></p>"
        "<div class='reelstick' id='reelStick'><div class='reelwrap' id='reelwrap'><div id='reel'></div></div>"
        "<div class='count' id='count'></div>"
        "<div class='count warn limit' id='limit'>" + e(OUR_WORDS["too_many"]) + "</div></div>"
        "<div class='addph'><button class='btn small' id='addPhotos' type='button'>" + e(w["add_photos"]) + "</button>"
        "<span class='tools-say' id='addPhotosSay'>" + e(w["add_photos_say"]) + "</span></div>"
        "<details class='all' id='allBox'><summary>" + e(w["all_summary"]) + "</summary>"
        "<p class='selbar' id='allSel' hidden></p><div id='all'></div></details>"
        "</section>")


def _song_section(w, num, kind="photos"):
    e = html.escape
    return (
        "<section class='step' id='step3'>"
        "<h2><span class='num'>" + str(num) + "</span>" + e(w["song_h2"]) + "</h2>"
        "<p class='say'>" + e(w["song_say1"]) + "</p>"
        "<p class='say'>" + w["song_say2_html"] + "</p>"
        "<button class='btn main' id='addMusic' type='button'>" + e(w["add_music"]) + "</button>"
        "<p class='waiting' id='waiting'></p>"
        "<div class='songpick' id='songPick'><select id='songSel' aria-label='" + e(w["song_aria"], quote=True) + "'></select>"
        "<button class='btn small' id='songPlay' type='button' hidden>" + e(w["listen"]) + "</button>"
        "<button class='btn small' id='songTrim' type='button' hidden>" + e(w["trim"]) + "</button>"
        "<button class='linkbtn' id='songRen' type='button' hidden>" + e(w["song_rename"]) + "</button>"
        "<button class='linkbtn' id='songRm' type='button' hidden title='" + e(w["song_off_list"], quote=True) + "'>" + e(w["song_remove"]) + "</button>"
        "<audio id='songAudio' preload='none'></audio></div>"
        "<div class='renrow' id='renRow' hidden><input id='renName' type='text' maxlength='80' aria-label='" + e(w["song_rename_aria"], quote=True) + "'>"
        "<button class='btn small main' id='renSave' type='button'>" + e(w["song_rename_save"]) + "</button>"
        "<button class='btn small' id='renCancel' type='button'>" + e(w["song_rename_cancel"]) + "</button></div>"
        "<div class='trimbox' id='trimBox' hidden><p class='say'>" + e(w["trim_say"]) + "</p>"
        "<div class='trimwave' id='trimWave'><canvas id='trimCanvas'></canvas><div class='trimout l' id='trimOutL'></div><div class='trimout r' id='trimOutR'></div>"
        "<button class='th' id='thA' type='button' aria-label='" + e(w["trim_start_lab"], quote=True) + "'><span>" + e(w["trim_start_lab"]) + "</span></button>"
        "<button class='th' id='thB' type='button' aria-label='" + e(w["trim_end_lab"], quote=True) + "'><span>" + e(w["trim_end_lab"]) + "</span></button>"
        "<div class='tph' id='trimHead' hidden></div></div>"
        "<p class='trimtimes' id='trimTimes'></p>"
        "<div class='trimacts'><button class='btn small' id='trimHearA' type='button'>" + e(w["trim_hear_a"]) + "</button>"
        "<button class='btn small' id='trimHearB' type='button'>" + e(w["trim_hear_b"]) + "</button>"
        "<span class='grow'></span><button class='linkbtn' id='trimWhole' type='button'>" + e(w["trim_whole"]) + "</button>"
        "<button class='btn small' id='trimCancel' type='button'>" + e(w["trim_cancel"]) + "</button>"
        "<button class='btn small main' id='trimSave' type='button'>" + e(w["trim_save"]) + "</button></div>"
        "<audio id='trimAudio' preload='auto'></audio></div>"
        "<p class='note'>" + w["licence_html"] + "</p>"
        "</section>")


def _vibe_section(w, num, kind="photos"):
    e = html.escape
    rec = default_vibe()
    cards = "".join(
        "<button class='opt' type='button' data-vibe='" + v + "'><b>" + e(w["vibe_%s_b" % v])
        + ("<span class='rec'>" + e(w["vibe_rec"]) + "</span>" if v == rec else "") + "</b>"
        "<span>" + e(w["vibe_%s_s" % v]) + "</span></button>" for v in VIBES)
    return (
        "<section class='step' id='step4'" + _hidden(kind, ("bts", "photos")) + ">"
        "<h2><span class='num'>" + str(num) + "</span>" + e(w["vibe_h2"]) + "</h2>"
        "<p class='say'>" + e(w["vibe_say"]) + "</p>"
        "<div class='vibes' id='vibes'>" + cards + "</div>"
        "</section>")


def _direct_section(w, num, kind="bts"):
    e = html.escape
    return (
        "<section class='step' id='stepDirect'" + _hidden(kind, ("bts", "photos")) + ">"
        "<h2><span class='num'>" + str(num) + "</span>" + e(w["direct_h2"]) + "</h2>"
        "<p class='say'>" + e(w["direct_say"]) + "</p>"
        "<div class='paste ask photoask'>"
        "<label for='directIn'><b>" + e(w["direct_b"]) + "</b><span class='ex'>" + e(w["direct_ex"]) + "</span></label>"
        "<textarea id='directIn' rows='3' maxlength='" + str(DIRECT_MAX) + "' placeholder='" + e(w["direct_placeholder"], quote=True) + "'></textarea>" + _note_done("direct") +
        "<p>" + e(w["direct_then"]) + "</p>"
        "<div class='line'><span id='directPaste'>" + e(w["direct_plain"]) + "</span>"
        "<button class='btn' id='copyDirect' type='button'>" + e(w["copy"]) + "</button></div>"
        "</div></section>")


def _watch_section(w, num, kind="photos"):
    e = html.escape
    broll = kind == BROLL_STYLE
    no_video = broll and no_saved_video()
    chips = lambda attr, keys, word: "".join("<button type='button' data-" + attr + "='" + k + "'>" + e(w[word % k]) + "</button>" for k in keys)
    pace = ("" if broll else
            "<span class='wl'>" + e(w["pv_pace"]) + "</span>"
            "<div class='chips' id='pvPace'>" + chips("pv-vibe", VIBES, "vibe_%s_b") + "</div>")
    styles = ("<div id='pvStyleBox'><span class='wl'>" + e(w["pv_style"]) + "</span>"
              "<div class='chips' id='pvStyle'>" + chips("pv-style", STYLES, "style_%s_b") + "</div></div>" if kind == "bts" else "")
    os_box = ""
    if broll:
        opts = lambda keys, word: "".join("<option value='" + k + "'>" + e(w[word % k]) + "</option>" for k in keys)
        os_box = ("<div id='osBox'><span class='wl'>" + e(w["os_wl"]) + "</span>"
                  "<textarea id='osText' rows='2' maxlength='" + str(ONSCREEN_TEXT_MAX) + "' placeholder='" + e(w["os_placeholder"], quote=True) + "'></textarea>"
                  "<p class='say sm oshint'>" + w["os_hint_html"] + "</p>"
                  "<div class='wrow os'><select id='osFont' aria-label='" + e(w["os_font"], quote=True) + "'>" + opts(OS_FONTS, "os_%s") + "</select>"
                  "<select id='osStyle' aria-label='" + e(w["os_style"], quote=True) + "'>" + opts(OS_STYLES, "os_%s") + "</select></div></div>")
    return (
        "<section class='step watch' id='watch'>"
        "<h2><span class='num'>" + str(num) + "</span>" + e(w["watch_h2"]) + "</h2>"
        "<p class='say' id='" + ("pvSayBroll" if broll else "pvSayReel") + "'>"
        + (OUR_WORDS["pv_say_broll_pc_html"] if no_video else w["pv_say_broll_html" if broll else "pv_say_reel_html"]) + "</p>"
        + ("<p class='say sm pcnote' id='pvPcNote'>" + e(this_computer.NO_VIDEO_PC) + "</p>" if no_video else "") +
        "<div class='wgrid'>"
        "<div class='pvphone' id='pvPhone'>"
        "<img id='pvImg' alt=''><video id='pvVid' playsinline muted preload='auto'></video>"
        "<div class='pvtext' id='pvText' hidden title='" + e(w["os_move"], quote=True) + "'></div>"
        "<i class='pvknob' id='pvKnob' hidden title='" + e(w["os_size"], quote=True) + "'></i>"
        "<div class='pvempty' id='pvEmpty'>" + e(w["pv_empty"]) + "</div>"
        "<button class='pvplay' id='pvPlay' type='button' aria-label='" + e(w["pv_play"], quote=True) + "'>&#9654;</button>"
        "<div class='pvbar'><i id='pvProg'></i></div>"
        "</div>"
        "<div class='wctl'>"
        "<label class='wl' for='pvSong'>" + e(w["pv_song"]) + "</label>"
        "<div class='wrow'><select id='pvSong' aria-label='" + e(w["pv_song"], quote=True) + "'></select>"
        "<button class='btn small' id='pvPart' type='button'>" + e(w["pv_part"]) + "</button></div>"
        + pace + styles +
        "<div class='wrow'><button class='btn small' id='pvMix' type='button'>" + e(w["pv_mix"]) + "</button>"
        "<button class='btn small' id='pvUndo' type='button' disabled title='" + e(w["pv_undo_title"], quote=True) + "'>" + e(w["pv_undo"]) + "</button>"
        "<button class='btn small' id='pvRedo' type='button' disabled>" + e(w["pv_redo"]) + "</button>"
        "<span class='say sm' id='pvMixSay'></span></div>"
        "<p class='say sm' id='pvWords'></p>"
        + os_box + ("" if broll else feedback_boxes(w)) +
        "<div class='wrow'>" + ("<button class='btn main' id='pvSaveVid' type='button'" + (" hidden" if no_video else "") + ">" + e(w["os_save"]) + "</button>" if broll else "")
        + "<button class='btn" + ("" if broll and not no_video else " main") + "' id='pvMake' type='button'>" + e(w["pv_make"]) + "</button></div>"
        "<p class='say sm' id='pvSaved' role='status'></p>"
        "</div></div>"
        "<audio id='pvAudio' preload='auto'></audio>"
        "</section>")


def feedback_boxes(w):
    e = html.escape

    def box(k):
        return ("<details class='fb' id='" + k + "Box'><summary>" + e(w[k + "_b"]) + "</summary>"
                "<div class='paste ask photoask fbin'>"
                "<label for='" + k + "In'><span class='ex'>" + e(w[k + "_say"]) + "</span></label>"
                "<textarea id='" + k + "In' rows='2' maxlength='" + str(FEEDBACK_MAX) + "' aria-label='" + e(w[k + "_b"], quote=True)
                + "' placeholder='" + e(w[k + "_placeholder"], quote=True) + "'></textarea>"
                "<div class='line'><span id='" + k + "Paste'>" + e(w[k + "_plain"]) + "</span>"
                "<button class='btn' id='" + k + "Copy' type='button'>" + e(w["copy"]) + "</button></div>"
                "<p class='say sm'>" + e(w[k + "_small"]) + "</p></div></details>")
    return box("timing") + box("likes")


def trim_panel(w):
    e = html.escape

    def nudge(which, word):
        return ("<span>" + e(word) + " <button type='button' data-n='" + which + ":-" + str(TRIM_NUDGE) + "' title='" + e(w["trim_earlier"], quote=True)
                + "' aria-label='" + e(word + ": " + w["trim_earlier"], quote=True) + "'>&#9664;</button>"
                "<button type='button' data-n='" + which + ":" + str(TRIM_NUDGE) + "' title='" + e(w["trim_later"], quote=True)
                + "' aria-label='" + e(word + ": " + w["trim_later"], quote=True) + "'>&#9654;</button></span>")
    return (
        "<div class='trim' id='trim' hidden role='dialog' aria-modal='true' aria-labelledby='trimName'><div class='box'>"
        "<button class='x' id='trimX' type='button' aria-label='" + e(w["trim_close"], quote=True) + "'>&times;</button>"
        "<h3 id='trimName'>" + e(w["trim_title"]) + "</h3>"
        "<p class='hint'>" + e(w["trim_hint"]) + "</p>"
        "<div class='vwrap'><video id='trimVid' playsinline></video><p class='novid' id='trimNoVid' hidden>" + e(w["trim_novid"]) + "</p></div>"
        "<div class='bar' id='trimBar'><div class='film' id='trimFilm'></div>"
        "<div class='dim l' id='trimDimL'></div><div class='dim r' id='trimDimR'></div>"
        "<div class='sel' id='trimSel'><span class='h a' data-h='a' title='" + e(w["trim_start_title"], quote=True) + "'></span>"
        "<span class='h b' data-h='b' title='" + e(w["trim_end_title"], quote=True) + "'></span></div>"
        "<div class='head' id='trimHead'></div></div>"
        "<div class='ticks' id='trimTicks'></div>"
        + ("<p class='pcnote' id='trimPcNote'>" + e(OUR_WORDS["trim_no_stills_pc"]) + "</p>" if pc_footage() else "") +
        "<p class='say' id='trimSay'></p>"
        "<div class='nudges'>" + nudge("a", w["trim_start"])
        + "<button type='button' id='trimPlay'>" + e(w["trim_play"]) + "</button>" + nudge("b", w["trim_end"]) + "</div>"
        "<div class='acts'><button type='button' id='trimCancel'>" + e(w["trim_cancel"]) + "</button>"
        "<button type='button' class='main' id='trimDone'>" + e(w["trim_done"]) + "</button></div>"
        "</div></div>")


def kind_address(kit_name, kind=None):
    return "/reel.html?kit=" + quote(kit_name) + ("&kind=" + kind if kind in KINDS else "")


SHOWING = arrange.HOME / "reel-showing.json"
SHOWING_FRESH = 12 * 3600.0
SHOWING_REFRESH = 60.0
SHOWING_FOLLOWED = ("bts", "photos")


def showing_kept(kit):
    return not _standing(kit.name)


def _open_reel(kit):
    try:
        return reels.current(load(kit), REEL_FIRST)
    except (Exception, SystemExit):
        return reels.FIRST_ID


def _showing_at(note):
    try:
        return float(note.get("at"))
    except (TypeError, ValueError, AttributeError):
        return float("-inf")


def note_showing(body):
    kit = arrange.kit_by_name(body.get("kit"))
    kind = body.get("kind")
    if kit is None or kind not in KINDS:
        return _bad(CANT_FIND, 404)
    if not showing_kept(kit):
        return 200, {"ok": True, "noted": False}
    now = time.time()
    mine = {"kind": kind, "reel": _open_reel(kit), "at": round(now, 1)}

    def change(d):
        kits = d.get("kits") if isinstance(d.get("kits"), dict) else {}
        was = kits.get(kit.name)
        if isinstance(was, dict) and was.get("kind") == kind and was.get("reel") == mine["reel"] and 0 <= now - _showing_at(was) < SHOWING_REFRESH:
            return record_file.SAME
        kept = {k: v for k, v in kits.items()
                if isinstance(v, dict) and v.get("kind") in KINDS and 0 <= now - _showing_at(v) < SHOWING_FRESH}
        kept[kit.name] = mine
        return {"kits": kept}

    try:
        arrange.HOME.mkdir(parents=True, exist_ok=True)
        try:
            record_file.update(SHOWING, change, wait=2.0, prev=False, sync=False)
        except record_file.Busy:
            raise
        except record_file.Unreadable:
            record_file.write_whole(SHOWING, {"kits": {kit.name: mine}}, prev=True, sync=False)
    except OSError as e:
        arrange.log(f"reel page: the note of which kind is showing wasn't saved ({e.__class__.__name__})")
        return 200, {"ok": True, "noted": False}
    return 200, {"ok": True, "noted": True}


def showing_kind(kit):
    try:
        if not showing_kept(kit):
            return None
        state, d = record_file.look(SHOWING, wait=0.3)
        kits = d.get("kits") if state == "ok" else None
        note = kits.get(kit.name) if isinstance(kits, dict) else None
        if not isinstance(note, dict) or note.get("kind") not in KINDS or note.get("reel") != _open_reel(kit):
            return None
        return note["kind"] if 0 <= time.time() - _showing_at(note) < SHOWING_FRESH else None
    except (Exception, SystemExit):
        return None


def talk_card(w, kit_name, use=""):
    e = html.escape
    href = "/talking.html?kit=" + quote(kit_name) + ("&use=" + quote(use, safe="") if use else "")
    return ("<a class='kind' id='kTalk' href='" + e(href, quote=True) + "'><b>"
            + e(w["kind_talk_b"]) + "</b><span>" + e(w["kind_talk_s"]) + "</span></a>")


SEVERAL_SENTENCE = "You can make several: each one keeps its own name under Your reels."
SINGLE_NEEDS_PHOTOS = ("bts", "photos")


USE_KINDS = ("bts", "broll")
CARD_ORDER = ("photos", "bts", "broll", "talk")


def chooser_section(w, kit_name, single=False, use=""):
    e = html.escape

    def card(kid, kind):
        pc = ("<span class='pcnote' id='kBrollPc'>" + e(OUR_WORDS["broll_card_pc"]) + "</span>"
              if kind == BROLL_STYLE and no_saved_video() else "")
        href = kind_address(kit_name, kind) + ("&use=" + quote(use, safe="") if use and kind in USE_KINDS else "")
        if _standing(kit_name):
            href += "&card=1"
        return ("<a class='kind' id='" + kid + "' href='" + e(href, quote=True) + "'><b>"
                + e(w["kind_%s_b" % kind]) + "</b><span>" + e(w["kind_%s_s" % kind]) + "</span>" + pc + "</a>")
    cards = {"photos": lambda: card("kPhotos", "photos"), "bts": lambda: card("kBts", "bts"),
             "broll": lambda: card("kBroll", "broll"), "talk": lambda: talk_card(w, kit_name, use)}
    if single:
        return ("<section class='step chooser' id='chooser'>"
                "<h2>" + e(w["chooser_h2"]) + "</h2>"
                "<p class='say' id='singleSay'>" + e(OUR_WORDS["single_chooser"]) + "</p>"
                "<div class='kinds'>" + "".join(cards[k]() for k in CARD_ORDER if k in ("broll", "talk")) + "</div>"
                "</section>")
    say = USE_WORDS["use_say"] if use else w["chooser_say"]
    return ("<section class='step chooser' id='chooser'>"
            "<h2>" + e(w["chooser_h2"]) + "</h2>"
            "<p class='say'" + (" id='useSay'" if use else "") + ">" + e(say) + "</p>"
            "<div class='kinds'>" + "".join(cards[k]() for k in CARD_ORDER) + "</div>"
            "</section>")


SECTIONS = [
    ("step0", _footage_section),
    ("step1", _order_section),
    ("step3", _song_section),
    ("stepDirect", _direct_section),
    ("stepStyle", _style_section),
    ("step4", _vibe_section),
    ("watch", _watch_section),
]


def _rhythms():
    try:
        import words_page
        return words_page.RHYTHMS
    except Exception:
        return ("Every day", "Every other day", "3 a week", "Twice a week", "Once a week")


def _json_for_script(obj):
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _head(w, title, lede_html, back_href, back_words, kit_name, css, all_reels=None, kind=None):
    e = html.escape
    links = ("<a class='homelink' id='allReels' hidden style='display:none!important' href='" + e(kind_address(kit_name), quote=True) + "'>"
             + e(all_reels) + "</a>" if all_reels else "")
    trail = single_trail(kit_name, kind)
    if trail is None:
        trail = look.kit_trail(kit_name) + ([(w["crumb_reels"], kind_address(kit_name)), (w["kind_" + kind + "_b"], None)] if kind
                                            else [(w["crumb_reels"], None)])
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>" + e(title) + "</title><style>" + css + "</style></head>"
        "<body data-kit='" + e(kit_name, quote=True) + "'>"
        "<div class='wrap'>"
        "<div class='bar'>" + links + "<a class='homelink' id='back' style='display:none' href='" + e(back_href, quote=True) + "'><span aria-hidden='true'>&larr;</span> "
        "<span id='backWords'>" + e(back_words) + "</span></a>" + look.crumbs(trail) + brand.bar() + "</div>"
        "<header class='head'><span class='eyebrow'>" + e(w["eyebrow"]) + "</span>"
        "<h1 id='title'>" + e(title) + "<em>.</em></h1>"
        "<p class='lede'>" + lede_html + "</p>")


def single_post_name(kit_name, what="reel"):
    try:
        if not _standing(kit_name):
            return None
        import single_posts
        kit = arrange.kit_by_name(kit_name)
        if kit is None:
            return None
        if what == "talk":
            import talking_rec as TR
            ref = TR.reel_info(kit)["current"]
        else:
            ref = reels.current(load(kit), REEL_FIRST)
        post = single_posts.own_post(single_posts.load_posts(kit)["posts"], what, ref)
        name = str(post.get("name") or "").strip() if post else ""
        return name or None
    except (Exception, SystemExit):
        return None


def single_trail(kit_name, kind=None, what="reel"):
    if not _standing(kit_name):
        return None
    try:
        import single_posts
        posts_word = single_posts.WORDS.get("h1_plain") or OUR_WORDS["crumb_single_posts"]
    except (Exception, SystemExit):
        posts_word = OUR_WORDS["crumb_single_posts"]
    first = (posts_word, "/single-posts")
    if not kind:
        return [first, (KIND_WORDS["crumb_reels"], None)]
    return [first, (single_post_name(kit_name, what) or OUR_WORDS["crumb_single_post"], None)]


def _back(kit_name, kit_page, w):
    back_href = ("/content/" + quote(kit_name) + "/Post%20kit.html") if kit_page else "/home"
    return back_href, (w["back_kit"] if kit_page else OUR_WORDS["back_home"])


def chooser_html(kit_name, short, kit_page=False, vault=False, single=False, use=""):
    e = html.escape
    w = dict(WORDS)
    w.update(KIND_WORDS)
    if vault:
        w.update(VAULT_KIND_WORDS)
    title = w["title_vault"] if vault else w["title_chooser"].replace("{short}", short)
    back_href, back_words = _back(kit_name, kit_page, w)
    return (_head(w, title, e(w["lede_vault"] if vault else w["chooser_lede"]), back_href, back_words, kit_name, look.head_css() + STYLE + V27_CSS)
            + "</header>" + chooser_section(w, kit_name, single=single, use=use) + "</div></body></html>")


def photos_away(kit):
    try:
        import new_kit_box
        return bool(new_kit_box.add_refusal(Path(kit)))
    except (Exception, SystemExit):
        return False


KP_JS = r"""
(function(){
  'use strict';
  var b = document.getElementById('addFootage'), say = document.getElementById('footWaiting'), R = window.Reel;
  if (!b || !R || !window.open_new_kit_box) return;
  b.onclick = function(){
    window.open_new_kit_box({mode: 'add', kit: R.kit, onDone: function(j){ if (say) say.textContent = (j && j.words) || ''; return false; }});
  };
})();
"""


def _for_points(kit, page):
    if not is_pointing(kit):
        return page
    try:
        import kit_points
        strip = kit_points.banner_tag(kit)
    except (Exception, SystemExit):
        strip = ""
    page = page.replace("<header class='head'>", strip + "<header class='head'>", 1)
    page = page.replace("<p class='say'>" + pc_words(trash_words(WORDS["foot_say2_html"])) + "</p>",
                        "<p class='say'>" + KP_WORDS["foot_say_html"] + "</p>", 1)
    if "id='addFootage'" in page:
        at = page.rfind("</body>")
        page = page[:at] + "<script>" + KP_JS + "</script>" + page[at:]
    return page


def page_html(kit_name, short, kit_page=False, kind="photos", vault=False, away=False, idea=None):
    e = html.escape
    kind = kind if kind in KINDS else "photos"
    w = {k: pc_words(trash_words(v)) for k, v in WORDS.items()}
    w.update({k: pc_words(v) for k, v in KIND_WORDS.items()})
    if this_computer.WINDOWS:
        w["quick_fix_html"] = w["quick_fix_html"].replace(
            "On a Mac, open it in QuickTime Player and choose Edit › Trim.", OUR_WORDS["trim_pc"])
    w.update(REELS_WORDS)
    w.update(PICK_WORDS)
    w.update(TRIM_WORDS)
    w.update(SELECT_WORDS)
    w.update(EDITOR_WORDS)
    w.update(DIRECT_WORDS)
    w.update(FEEDBACK_WORDS)
    w.update(WATCH_WORDS)
    w.update(ONSCREEN_WORDS)
    if pc_footage():
        w["clips_empty"] = this_computer.MOMENTS_PC
        w["not_looked_h3"] = w["clips_need_h3"]
        w["not_looked_html"] = this_computer.NOT_LOOKED_PC_HTML
    if vault:
        w.update(VAULT_KIND_WORDS)
        w.update(VAULT_CLIP_WORDS)
        w.update(VAULT_OUR_WORDS)
        w.update(VAULT_PICK_WORDS)
        w.update({k: pc_words(v) for k, v in VAULT_PICK_OUR_WORDS.items()})
        w.update(USE_WORDS)
    single = _standing(kit_name)
    post_name = (single_post_name(kit_name) or "") if single else ""
    if single:
        w["claude_words"] = OUR_WORDS["lib_claude_words"]
        w["claude_words_bts"] = OUR_WORDS["lib_claude_words"]
        w.update(LIB_WORDS)
        w["photo_ask_ex"] = LIB_WORDS["lib_photo_ask_ex"]
        for k in ("lede_bts", "lede_photos", "lede_broll"):
            w[k] = w[k].replace(" " + SEVERAL_SENTENCE, "")
    title = w["title_vault"] if vault else w["title_" + kind].replace("{short}", short)
    if post_name:
        title = post_name
    data = {"words": dict(w, **OUR_WORDS), "kind": kind, "max": MAX_PICKS, "dragOut": DRAG_OUT, "undoSteps": UNDO_STEPS,
            "single": bool(single), "postName": post_name,
            "saveAfter": SAVE_AFTER_MS, "followEvery": FOLLOW_MS, "defaultVibe": default_vibe(),
            "songEvery": SONG_EVERY_MS, "jobEvery": JOB_EVERY_MS, "footEvery": FOOT_EVERY_MS, "feels": list(FEELS),
            "styles": list(STYLES), "styleMax": STYLE_MAX, "useSeconds": USE_SECONDS, "step": MOMENT_STEP,
            "undoNote": UNDO_NOTE_MS, "stripEvery": STRIP_EVERY,
            "trimMin": MOMENT_MIN, "trimMax": MOMENT_MAX, "trimWindow": TRIM_WINDOW, "trimSpanMin": TRIM_SPAN_MIN,
            "trimNudge": TRIM_NUDGE, "trimGrid": TRIM_GRID, "trimPanel": TRIM_PANEL, "rhythms": list(_rhythms()),
            "addMax": ADD_MAX, "zoomOver": ZOOM_OVER, "zoomWindow": ZOOM_WINDOW, "tapPx": TAP_PX,
            "previewAfter": PREVIEW_AFTER_MS, "pvUndo": PV_UNDO, "mixMost": MIX_MOST, "partMin": PART_MIN, "partShare": PART_SHARE, "partEnd": PART_END,
            "osX": list(OS_X), "osY": list(OS_Y), "osSize": list(OS_SIZE), "vibes": list(VIBES),
            "photosAway": bool(away)}
    simple = reel_simple.on(kind, vault or single, pc_footage())
    if simple:
        w.update(reel_simple.WORDS)
        data["words"] = dict(w, **{k: v for k, v in OUR_WORDS.items() if k not in reel_simple.WORDS})
    steps = "".join(fn(w, i, kind) for i, fn in enumerate((fn for _, fn in SECTIONS if fn), 1))
    if not away and not vault:
        steps = _once(steps, "<span class='tools-say' id='addPhotosSay'>" + e(w["add_photos_say"]) + "</span>",
                      "<span class='tools-say' id='addPhotosSay'>" + e(OUR_WORDS["add_photos_box_say"]) + "</span>")
    foot_js = FOOTAGE_JS
    if vault:
        steps = _once(steps, "<div id='btsBox' hidden>", "<div id='btsBox' hidden>" + vault_panel(w))
        steps = _once(steps, "<span class='say sm' id='momentsSay'></span></div>",
                      "<span class='cnt' id='vcCnt'></span><span class='say sm' id='momentsSay'></span></div>")
        foot_js = vault_footage_js()
        steps = vault_photos_step(steps, w)
    if single:
        if kind in ("bts", "broll"):
            steps = _into_step(steps, "step0", _single_library(kit_name, "clips", kind))
        if kind in ("bts", "photos"):
            steps = _into_step(steps, "step1", _single_library(kit_name, "photos", kind))
    idea_banner, idea_css = "", ""
    if idea and not vault:
        try:
            import ideas_page
            got = ideas_page.reel_parts(kit_name, idea)
        except (Exception, SystemExit):
            got = None
        if got:
            idea_banner, idea_css, idea_vibe, idea_hint = got
            steps = steps.replace("<span class='rec'>" + e(w["vibe_rec"]) + "</span>", "", 1)
            lab = "data-vibe='" + idea_vibe + "'><b>" + e(w["vibe_%s_b" % idea_vibe])
            if steps.count(lab) == 1:
                steps = steps.replace(lab, lab + "<span class='ideam'>" + e(ideas_page.REEL_WORDS["matches"]) + "</span>", 1)
            say1 = "<p class='say'>" + e(w["song_say1"]) + "</p>"
            if steps.count(say1) == 1:
                steps = steps.replace(say1, idea_hint + say1, 1)
    back_href, back_words = _back(kit_name, kit_page, w)
    if simple:
        steps = reel_simple.wrap(steps, w, kind)
        idea_css += first_time.CSS
    css = look.head_css() + idea_css + STYLE + REELS_CSS + PICK_CSS + SELECT_CSS + (TRIM_CSS if TRIM_PANEL else "") + OUR_CSS + V27_CSS + EDITOR_CSS + WATCH_CSS + TEXT_CSS \
        + (VAULT_CSS + VAULT_PHOTOS_CSS + _away()[0] if vault else "") + (reel_simple.CSS + reel_simple.STAY_CSS if simple else "")
    head = _head(w, title, e(w["lede_vault"] if vault else w["lede_" + kind]), back_href, back_words, kit_name, css, w["all_reels"], kind)
    if TRIM_PANEL:
        head = head.replace("<div class='wrap'>", trim_panel(w) + "<div class='wrap'>", 1)
    toq = ("<div class='toq' id='toqBar' hidden><button class='btn' id='toQueue2' type='button'>" + e(w["toq_btn"]) + "</button>"
           "<span class='went' id='went2' role='status'></span><div id='qAsk2'></div></div>")
    return (
        head + reels_bar(w, hide=_standing(kit_name)) + toq + "</header>" + idea_banner
        + steps +
        "<div class='result' id='result'></div>"
        "</div>"
        "<div class='make'><div class='in'><div class='sum' id='sum'></div>"
        "<button class='btn main' id='makeBtn' type='button'>" + e(w["make"]) + "</button></div></div>"
        "<div class='lb' id='lb'><img id='lbimg' alt=''><span class='lbsay' id='lbsay' aria-live='polite'></span></div>"
        "<script type='application/json' id='reelData'>" + _json_for_script(data) + "</script>"
        + (("<script>" + reel_simple.LAYOUT_JS + "</script>" + first_time.script_tag()) if simple else "") +
        "<script src='/box.js'></script>"
        "<script>" + DRAG_JS + "</script><script>" + MODEL_JS + "</script><script>" + REELS_JS + "</script><script>" + CORE_JS + "</script>"
        "<script>" + (vault_order_js() if vault else ORDER_JS) + "</script><script>" + PHOTOS_JS + "</script><script>" + SONG_JS + "</script><script>" + VIBE_JS + "</script>"
        "<script>" + foot_js + "</script>" + ("<script>" + VAULT_JS + "</script><script>" + _away()[1] + "</script><script>" + VAULT_PHOTOS_JS + "</script>" if vault else "") + ("<script>" + TRIM_JS + "</script>" if TRIM_PANEL else "")
        + "<script>" + DIRECT_JS + "</script><script>" + MAKE_JS + "</script><script>" + WATCH_JS + "</script><script>window.REEL_FONTS = " + _json_for_script(text_fonts()) + ";" + TEXT_JS + "</script>" + ("<script>" + reel_simple.PAGE_JS + "</script><script>" + reel_simple.STAY_JS + "</script>" if simple else "") + "<script>" + FEEDBACK_JS + "</script><script>" + QUEUE_JS + "</script><script>" + START_JS + "</script>"
        + _putday()
        + "</body></html>")


def _into_step(steps, step_id, extra):
    if not extra:
        return steps
    at = steps.find("id='" + step_id + "'")
    if at < 0:
        return steps
    end = steps.find("</section>", at)
    if end < 0:
        return steps
    return steps[:end] + extra + steps[end:]


def _single_library(kit_name, piece, kind):
    try:
        import library_page
        out = library_page.section_html(kit_name, piece, kind)
        return out if isinstance(out, str) else ""
    except (Exception, SystemExit) as e:
        arrange.log(f"reel page: the library section couldn't be drawn ({e.__class__.__name__}: {str(e)[:120]})")
        return ""


def _once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("the vault's reel page: expected one %r, found %d" % (old[:60], text.count(old)))
    return text.replace(old, new)


def _away():
    import vault_points
    return vault_points.AWAY_CSS, vault_points.AWAY_JS


def vault_panel(w):
    e = html.escape
    return (
        "<div class='find' id='vcFind'>"
        "<div class='row2'>"
        "<div class='box'><label for='vcQ'><b>" + e(w["vc_search_b"]) + "</b></label><small>" + e(w["vc_search_s"]) + "</small>"
        "<input type='search' id='vcQ' autocomplete='off' placeholder='" + e(w["vc_search_ph"], quote=True) + "'></div>"
        "<div class='box'><label for='vcAsk'><b>" + e(w["vc_ask_b"]) + "</b></label><small>" + e(w["vc_ask_s"]) + "</small>"
        "<textarea id='vcAsk' rows='2' maxlength='" + str(VAULT_ASK_MAX) + "' placeholder='" + e(w["vc_ask_ph"], quote=True) + "'></textarea>"
        "<div class='line'><span id='vcLine'>" + e(w["vc_line"]) + "</span>"
        "<button class='btn small' id='vcCopy' type='button'>" + e(w["copy"]) + "</button></div></div>"
        "</div>"
        "<div class='vchips' id='vcShoots'></div>"
        "<div id='vcRes'><p class='say sm' id='vcWait'>" + e(w["vc_loading"]) + "</p></div>"
        "<p class='say sm' id='vcSay' role='status'></p>"
        "</div>")


def vault_photos_step(steps, w):
    e = html.escape
    steps = _once(steps, "<div class='reelstick' id='reelStick'>",
                  "<div class='cl-head vp-head'><span class='wl'>" + e(w["vp_for_reel"]) + "</span><span class='cnt' id='vpCnt'></span></div>"
                  "<p class='say sm' id='vpEmpty'>" + e(w["vp_for_say"]) + "</p>"
                  "<div class='reelstick' id='reelStick'>")
    steps = _once(steps, "<span class='tools-say' id='addPhotosSay'>" + e(w["add_photos_say"]) + "</span>",
                  "<span class='tools-say' id='addPhotosSay'></span>")
    steps = _once(steps, "<p class='selbar' id='allSel' hidden></p><div id='all'></div></details>",
                  "<div class='find' id='vpFind'>"
                  "<input type='search' id='vpQ' autocomplete='off' aria-label='" + e(w["vp_search_label"], quote=True) + "' placeholder='"
                  + e(w["vp_search_ph"], quote=True) + "'>"
                  "<div class='vchips' id='vpShoots'></div>"
                  "<p class='selbar' id='allSel' hidden></p>"
                  "<p class='say sm' id='vpWait'>" + e(w["vp_loading"]) + "</p>"
                  "<div id='all' class='vpwait'></div>"
                  "<p class='say' id='vpNone' hidden>" + e(w["vc_nothing"]) + "</p>"
                  "</div></details>")
    return steps


_VAULT_ORDER = []


def vault_order_js():
    if _VAULT_ORDER:
        return _VAULT_ORDER[0]
    js = ORDER_JS
    js = _once(js, "      allEl.appendChild(b);\n    });\n  }\n  function renderAll(){",
               "      allEl.appendChild(b);\n    });\n    if (R.vaultPhotos) R.vaultPhotos.layout();\n  }\n  function renderAll(){")
    js = _once(js, "    var order = photos.map(function(p){ return p.n; });\n    if (m.shift && ALLANCHOR !== null",
               "    var order = photos.filter(function(p){ return !R.vaultPhotos || R.vaultPhotos.shown(p.n); }).map(function(p){ return p.n; });\n"
               "    if (m.shift && ALLANCHOR !== null")
    _VAULT_ORDER.append(js)
    return js


VAULT_PHOTOS_CSS = r"""
#reel:empty::before{content:none}
#vpEmpty{margin:.2rem 0 .5rem;color:var(--ink-2)}
.addph #addPhotos{display:none}.addph{margin-top:.4rem;min-height:0}
#vpFind{margin-top:.8rem}
#all.vp{display:block;margin-top:0}
#all.vpwait{display:none}
.vpgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(86px,1fr));gap:8px;padding:0 .8rem .8rem}
.vpgrid .pick.off{display:none}
.vfold>summary .prog{font:500 12.5px/1.3 var(--sans);color:var(--coral-2)}
.vfold .addhere .tools-say{color:var(--ink-2)}
#vpNone{margin:.6rem 0 0}
#vpNone[hidden],#vpEmpty[hidden],#vpWait[hidden],.addhere .line1[hidden],.vfold .hit[hidden]{display:none}
"""

VAULT_PHOTOS_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc, fill = R.fill;
  var all = $('all'), q = $('vpQ');
  if (!all || !q) return;
  var CAT = null, home = {}, text = {}, only = null, open = {}, off = {}, byN = {}, loading = false, failed = false, laid = '', pollT = null, restTries = 0;
  var at = {}, away = window.vaultAway ? vaultAway({root: all, tile: '.pick', at: function(n){ return at[n] || null; }, load: function(){ load(); }}) : null;
  function words(v){
    var t = String(v || '').normalize('NFKD').toLowerCase().replace(/\p{M}+/gu, ''), out = [];
    t.split(/[^\p{L}\p{N}]+/u).forEach(function(w){ if (w && CAT.everyday.indexOf(w) < 0 && out.indexOf(w) < 0) out.push(w); });
    return out;
  }
  function nPhotos(n){ return n === 1 ? W.vp_from_one : fill(W.vp_from, {n: n}); }
  function picks(){ return Array.prototype.slice.call(all.querySelectorAll('.pick')); }
  function searching(){ return !!CAT && (words(q.value).length > 0 || only !== null); }
  function fold(key, cls){
    var d = document.createElement('details'); d.className = 'vfold' + (cls || ''); d.dataset.g = key;
    var s = document.createElement('summary'); d.appendChild(s);
    return d;
  }
  function layout(){
    var tiles = picks();
    if (!CAT) {
      all.classList.toggle('vpwait', !failed); all.classList.toggle('vp', false);
      $('vpWait').hidden = failed;
      return;
    }
    var frag = document.createDocumentFragment(), grids = {};
    var mine = fold('', ' mine'); mine.open = true;
    mine.querySelector('summary').innerHTML = esc(W.vp_added) + ' <small class="n"></small>';
    mine.querySelector('summary').onclick = function(e){ e.preventDefault(); };
    var here = document.createElement('div'); here.className = 'addhere';
    here.innerHTML = '<span class="line1">' + esc(W.vp_added_say) + '</span> <button class="btn small" id="vpAdd" type="button">' + esc(W.vp_add_photos) + '</button> <span class="tools-say" id="vpAddSay" role="status"></span>';
    mine.appendChild(here);
    grids[''] = document.createElement('div'); grids[''].className = 'vpgrid'; mine.appendChild(grids['']);
    frag.appendChild(mine);
    CAT.shoots.forEach(function(s, i){
      if (s.kit === '') return;
      var d = fold(s.kit, '');
      d.querySelector('summary').innerHTML = (s.thumb ? '<img src="/kit-photo?' + R.q + '&n=' + s.thumb + '&size=s" alt="">' : '') +
        '<span>' + esc(s.name) + '</span> <small class="n">' + esc(nPhotos(s.photos)) + '</small> <small class="prog"></small><span class="hit" hidden></span>';
      d.querySelector('summary').onclick = function(e){ if (d.classList.contains('nohit')) e.preventDefault(); };
      d.addEventListener('toggle', function(){ if (!searching()) open[s.kit] = d.open; });
      var img = d.querySelector('summary img'), tries = 0;
      if (img) img.onerror = function(){ if (++tries > 8) { img.style.visibility = 'hidden'; return; } var src = img.getAttribute('src').split('&t=')[0]; setTimeout(function(){ if (document.body.contains(img)) img.src = src + '&t=' + tries; }, 1500); };
      grids[s.kit] = document.createElement('div'); grids[s.kit].className = 'vpgrid'; d.appendChild(grids[s.kit]);
      frag.appendChild(d);
    });
    var rest = document.createElement('div'); rest.className = 'vpgrid rest';
    byN = {};
    tiles.forEach(function(t){ var k = home[+t.dataset.n]; byN[+t.dataset.n] = t; (k !== undefined && grids[k] ? grids[k] : rest).appendChild(t); });
    all.innerHTML = '';
    all.appendChild(frag);
    if (!grids[''].firstChild) {
      mine.classList.add('addlast'); all.appendChild(mine);
      mine.querySelector('summary').hidden = true;
      mine.querySelector('.line1').textContent = W.vp_empty_say;
    }
    if (rest.firstChild) { all.appendChild(rest); if (++restTries <= 5) setTimeout(load, 800); } else restTries = 0;
    all.classList.remove('vpwait'); all.classList.add('vp');
    $('vpWait').hidden = true;
    $('vpAdd').onclick = addPhotos;
    laid = JSON.stringify(CAT.shoots.map(function(s){ return [s.kit, s.name, s.photos, s.thumb]; }));
    filter();
  }
  function filter(){
    if (!CAT || !all.classList.contains('vp')) return;
    var qw = words(q.value), on = qw.length > 0 || only !== null, total = 0;
    off = {};
    var chips = '<button type="button" data-s="-1" class="' + (only === null ? 'on' : '') + '">' + esc(W.vc_every) + '</button>' +
      CAT.shoots.map(function(s, i){ return s.kit === '' ? '' : '<button type="button" data-s="' + i + '" class="' + (only === s.kit ? 'on' : '') + '">' + esc(s.name) + '</button>'; }).join('');
    if ($('vpShoots').dataset.was !== chips) {
      $('vpShoots').dataset.was = chips; $('vpShoots').innerHTML = chips;
      $('vpShoots').querySelectorAll('button').forEach(function(b){ b.onclick = function(){ var i = +b.dataset.s; only = i < 0 ? null : CAT.shoots[i].kit; filter(); }; });
    }
    all.querySelectorAll('details.vfold').forEach(function(d){
      var key = d.dataset.g, s = CAT.shoots.filter(function(x){ return x.kit === key; })[0], n = 0, count = 0;
      d.querySelectorAll('.pick').forEach(function(t){
        var num = +t.dataset.n, hit = !on || ((only === null || key === only) && qw.every(function(w){ return (text[num] || '').indexOf(w) >= 0; }));
        t.classList.toggle('off', !hit); if (!hit) off[num] = true; else n++;
        count++;
      });
      total += n;
      if (key === '') {
        d.querySelector('summary .n').textContent = count ? fill(count === 1 ? W.one_photo : W.photos, {n: count}) : '';
        d.querySelector('.addhere .line1').hidden = count > 0;
        return;
      }
      var none = on && !n, hitEl = d.querySelector('.hit'), prog = d.querySelector('.prog');
      d.classList.toggle('nohit', none);
      hitEl.hidden = !on || !n; hitEl.textContent = on && n ? fill(W.vc_found, {n: n}) : '';
      var want = on ? !none : !!open[key];
      if (d.open !== want) d.open = want;
      prog.textContent = (s && CAT.can && s.tagged < s.photos) ? fill(CAT.getting, {done: s.tagged, total: s.photos}) : '';
    });
    all.querySelectorAll('.vpgrid.rest .pick').forEach(function(t){ t.classList.toggle('off', on); if (on) off[+t.dataset.n] = true; });
    $('vpNone').hidden = !(on && !total);
    if (away) away.mark();
  }
  function behind(){ return !!CAT && CAT.can && CAT.shoots.some(function(s){ return s.tagged < s.photos; }); }
  function load(){
    if (loading || R.kind === 'broll') return;
    loading = true;
    fetch('/reel-vault-photos?' + R.q, {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      loading = false;
      if (!j || !j.ok) { failed = !CAT; layout(); return; }
      failed = false; CAT = j; home = {}; text = {}; at = {};
      j.photos.forEach(function(p){ home[p.n] = p.kit; text[p.n] = p.text; if (p.at) at[p.n] = p.at; });
      var now = JSON.stringify(j.shoots.map(function(s){ return [s.kit, s.name, s.photos, s.thumb]; }));
      if (now !== laid || !all.classList.contains('vp') || all.querySelector('.vpgrid.rest')) layout(); else filter();
      clearTimeout(pollT);
      if (behind()) pollT = setTimeout(load, 4000);
    }).catch(function(){ loading = false; failed = !CAT; layout(); });
  }
  function addPhotos(){
    var say = $('vpAddSay');
    if (window.open_new_kit_box) { window.open_new_kit_box({mode: 'add', kit: R.kit, onDone: function(){ R.flush().then(function(){ location.reload(); }); return false; }}); return; }
    say.textContent = W.vp_opening;
    R.post('/reel-open', {kit: R.kit, what: 'photos'}).then(function(res){
      say.textContent = (res.j && res.j.words) || W.vp_cant_open;
    }).catch(function(){ say.textContent = W.vp_cant_open; });
  }
  q.oninput = filter;
  var reelEl = $('reel');
  function head(){
    var n = reelEl.querySelectorAll('.tile').length;
    $('vpEmpty').hidden = n > 0;
    $('vpCnt').textContent = n ? fill(W.vc_n_added, {n: n}) : '';
  }
  new MutationObserver(head).observe(reelEl, {childList: true});
  head();
  R.vaultPhotos = {
    layout: function(){ layout(); if (CAT) load(); },
    shown: function(n){ var t = byN[n]; var d = t ? t.closest('details.vfold') : null; return !CAT || !t || (!off[n] && (!d || d.open)); },
    look: function(){ return {ready: !!CAT && all.classList.contains('vp'), only: only, photos: CAT ? CAT.photos.length : 0, shoots: CAT ? CAT.shoots.length : 0,
                              away: Object.keys(at).map(Number), said: away ? away.said() : ''}; }
  };
  R.part({adopt: function(st, first){ if (first) load(); }});
  setInterval(function(){ if (!document.hidden && R.state() && CAT && !behind()) load(); }, 20000);
})();
"""


VAULT_CSS = r"""
.find{display:grid;gap:.7rem;margin:.6rem 0 1rem;padding:1rem;border:1px solid var(--line);border-radius:18px;background:var(--cream)}
.find .row2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:.8rem}
@media(max-width:760px){.find .row2{grid-template-columns:1fr}}
.find .box{display:grid;gap:.35rem;align-content:start}
.find .box b{font:600 14.5px/1.3 var(--sans)}.find .box small{color:var(--ink-2);font-size:13px}
.find input[type=search],.find textarea{width:100%;box-sizing:border-box;border:1.5px solid var(--line);background:var(--paper);color:var(--ink)}
.find input[type=search]{font:500 15px/1.2 var(--sans);padding:12px 14px;border-radius:14px}
.find textarea{font:500 14px/1.4 var(--sans);padding:10px 12px;border-radius:12px;resize:vertical}
.find .line{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}.find .line span{font:500 16px/1.35 var(--sans)}
.vchips{display:flex;gap:6px;flex-wrap:wrap}
.vchips button{border:1.5px solid var(--line);background:var(--paper);border-radius:999px;padding:.45rem .8rem;font:600 12.5px/1 var(--sans);cursor:pointer;color:var(--ink-2)}
.vchips button.on{border-color:var(--coral-2);background:var(--coral-l);color:var(--coral-2)}
.vfold{border:1px solid var(--line);border-radius:14px;background:var(--paper);margin-top:8px}
.vfold>summary{display:flex;align-items:center;gap:.6rem;cursor:pointer;list-style:none;padding:.6rem .8rem;font:600 14px/1.2 var(--sans)}
.vfold>summary::-webkit-details-marker{display:none}
.vfold>summary::before{content:'\203A';font-size:20px;line-height:1;color:var(--ink-2);width:12px;transition:transform .2s}
.vfold[open]>summary::before{transform:rotate(90deg)}
.vfold>summary img{width:30px;height:30px;border-radius:8px;object-fit:cover;background:var(--sand-l)}
.vfold>summary small{font:500 12.5px/1.2 var(--sans);color:var(--ink-2)}
.vfold>summary .hit{margin-left:auto;font:600 12px/1 var(--sans);color:var(--coral-2);background:var(--coral-l);border-radius:999px;padding:.3rem .55rem}
.vfold.mine{border-color:var(--coral-l);background:#FFF9F6}
.vfold.nohit{opacity:.6}
.vfold .addhere{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;padding:0 .8rem .8rem;color:var(--ink-2);font-size:13.5px}
.addhere.addlast{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;margin:.8rem 0 0;color:var(--ink-2);font-size:13.5px}
.vfold.addlast{border:0!important;background:none!important;box-shadow:none!important}
.vfold.addlast .addhere{padding:.4rem 0 0}
.vres{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;padding:0 .8rem .8rem}
.vc{position:relative;border:0;padding:0;background:none;text-align:left;cursor:pointer;font:inherit;color:inherit}
.vc .im{display:block;position:relative;aspect-ratio:9/16;border-radius:12px;overflow:hidden;background:var(--sand-l)}
.vc img{width:100%;height:100%;object-fit:cover;display:block}
.vc .len{position:absolute;right:6px;bottom:6px;font:600 11px/1 var(--sans);color:#fff;background:rgba(20,22,30,.6);padding:4px 6px;border-radius:6px}
.vc .add{position:absolute;left:6px;top:6px;font:600 11.5px/1 var(--sans);background:rgba(255,255,255,.92);color:var(--ink);padding:5px 8px;border-radius:999px}
.vc.on .im{box-shadow:0 0 0 3px var(--coral-2)}.vc.on .add{background:var(--coral-2);color:#fff}
.vc b{display:block;margin-top:5px;font:500 12.5px/1.3 var(--sans)}.vc small{display:block;color:var(--ink-2);font-size:11.5px}
.cnt{font:600 12.5px/1 var(--sans);color:var(--ink-2)}
#vcSay{margin:0;color:var(--coral-2)}#vcSay:empty{display:none}
"""


_VAULT_FOOT = []


def vault_footage_js():
    if _VAULT_FOOT:
        return _VAULT_FOOT[0]
    js = FOOTAGE_JS
    js = _once(js, "var SETTLED = {ready: 1,", "var SETTLED = {ask: 1, ready: 1,")
    js = _once(js, "{n: n}) : '') : W.ed_getting_ready);", "{n: n}) : '') : v.preview === 'ask' ? '' : W.ed_getting_ready);")
    js = _once(js, "if (v.preview !== 'ready') { edWaiting(); edTabs(); return; }",
               "if (v.preview !== 'ready') { wantVideo(v); edWaiting(); edTabs(); return; }")
    js = _once(js, "ED.v = vids[0] || null; edWaiting();", "ED.v = vids[0] || null; wantVideo(ED.v); edWaiting();")
    a, b = js.index("  function renderVideos(){"), js.index("  var undoT = null;\n  function changeMoment(")
    body = js[a:b]
    if body.count("vids.") < 5 or "var box = $('vlist'), was = box.querySelector('details');" not in body:
        raise RuntimeError("the vault's reel page: renderVideos is not as expected")
    body = body.replace("vids.", "own.").replace("var box = $('vlist'), was = box.querySelector('details');",
                                                 "var own = vids.filter(function(v){ return v.name.indexOf('/') < 0; }), box = $('vlist'), was = box.querySelector('details');")
    js = js[:a] + body + js[b:]
    js = _once(js, "function renderMoments(){ edTabs(); }", "function renderMoments(){ edTabs(); if (R.vaultDraw) R.vaultDraw(moments); }")
    js = _once(js, "  R.editor = function(){", r"""  var asked = {};
  function wantVideo(v){
    if (!v || v.preview !== 'ask' || asked[v.key]) return;
    asked[v.key] = 1;
    fetch('/reel-footage?' + R.q + '&want=' + encodeURIComponent(v.key), {cache: 'no-store'}).then(function(){ loadFootage(); }).catch(function(){ delete asked[v.key]; });
  }
  R.vaultClips = {
    moments: function(){ return moments; },
    take: function(list, sent){ return takeMoments(list, sent); },
    remove: function(m){ removeMoment(m); },
    copy: copyOf,
    addFootage: function(){ $('addFootage').click(); },
    use: function(id){
      if (style === 'reveal') return true;
      var ids = chosen(), max = (STYLE_PICK[style] || STYLE_PICK.first).max;
      if (ids.indexOf(id) >= 0) return true;
      if (max === 1) sel[style] = [id];
      else if (ids.length >= max) return false;
      else sel[style] = ids.concat(id);
      renderMoments(); R.save(); summary();
      return true;
    }
  };
  R.editor = function(){""")
    _VAULT_FOOT.append(js)
    return js


VAULT_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc, fill = R.fill, A = R.vaultClips;
  var CAT = null, only = null, open = {}, ask = '', busy = {}, last = '', lastIds = '', loading = false;
  function words(v){
    var t = String(v || '').normalize('NFKD').toLowerCase().replace(/\p{M}+/gu, ''), out = [];
    t.split(/[^\p{L}\p{N}]+/u).forEach(function(w){ if (w && CAT.everyday.indexOf(w) < 0 && out.indexOf(w) < 0) out.push(w); });
    return out;
  }
  function moments(){ return A.moments() || []; }
  function fromMoment(c){ return moments().filter(function(m){ return m.from && m.from.kit === c.kit && m.from.id === c.id; })[0] || null; }
  function isAdded(c){ return !!fromMoment(c) || (c.kit === '' && moments().some(function(m){ return m.id === c.id; })); }
  function still(c){ return '/reel-vault-still?' + R.q + '&from=' + encodeURIComponent(c.kit) + '&id=' + encodeURIComponent(c.id); }
  function len(s){ s = Math.max(1, Math.round(s)); var m = Math.floor(s / 60); s -= m * 60; return m + ':' + (s < 10 ? '0' : '') + s; }
  function nClips(n, one, many){ return n === 1 ? one : fill(many, {n: n}); }
  function tiles(list, name){
    return '<div class="vres">' + list.map(function(c){
      var on = isAdded(c);
      return '<button type="button" class="vc' + (on ? ' on' : '') + '" data-k="' + esc(c.kit) + '" data-i="' + esc(c.id) + '"><span class="im"><img src="' + esc(still(c)) + '" alt="" loading="lazy">' +
        '<span class="add">' + esc(on ? W.vc_added_tile : W.vc_add) + '</span><span class="len">' + esc(len(c.len)) + '</span></span><b>' + esc(c.label) + '</b>' + (name ? '<small>' + esc(name) + '</small>' : '') + '</button>';
    }).join('') + '</div>';
  }
  function draw(){
    if (!CAT) return;
    var q = words($('vcQ').value), searching = q.length > 0 || only !== null;
    var hit = CAT.clips.filter(function(c){ return (only === null || c.kit === only) && q.every(function(w){ return c.text.indexOf(w) >= 0; }); });
    var own = hit.filter(function(c){ return c.kit === ''; });
    var chips = '<button type="button" data-s="-1" class="' + (only === null ? 'on' : '') + '">' + esc(W.vc_every) + '</button>' +
      CAT.shoots.map(function(s, i){ return '<button type="button" data-s="' + i + '" class="' + (only === s.kit ? 'on' : '') + '">' + esc(s.name) + '</button>'; }).join('');
    var h = own.length ? '<details class="vfold mine" open data-g=""><summary>' + esc(W.vc_added) + ' <small>' + esc(nClips(own.length, W.vc_one_clip, W.vc_n_clips)) + '</small></summary>' + tiles(own, '') + '</details>' : '';
    var addRow = own.length ? '' : '<div class="addhere addlast"><span>' + esc(W.vc_empty_say) + '</span> <button class="btn small" id="vcAddClips" type="button">' + esc(W.vc_add_clips) + '</button></div>';
    CAT.shoots.forEach(function(s, i){
      var inS = hit.filter(function(c){ return c.kit === s.kit; }), none = searching && !inS.length;
      var isOpen = !none && (searching || !!open[s.kit]);
      h += '<details class="vfold' + (none ? ' nohit' : '') + '"' + (isOpen ? ' open' : '') + ' data-g="' + i + '"><summary>' +
        (s.thumb ? '<img src="/kit-photo?' + R.q + '&n=' + s.thumb + '&size=s" alt="">' : '') + '<span>' + esc(s.name) + '</span> <small>' + esc(nClips(s.clips, W.vc_from_one, W.vc_from)) + '</small>' +
        (searching && inS.length ? '<span class="hit">' + esc(fill(W.vc_found, {n: inS.length})) + '</span>' : '') + '</summary>' + (isOpen ? tiles(inS, s.name) : '') + '</details>';
    });
    if (searching && !hit.length) h += '<p class="say">' + esc(W.vc_nothing) + '</p>';
    h += addRow;
    var n = moments().length;
    if ($('vcCnt')) $('vcCnt').textContent = n ? fill(W.vc_n_added, {n: n}) : '';
    if (chips + h === last) return;
    last = chips + h;
    $('vcShoots').innerHTML = chips; $('vcRes').innerHTML = h;
    $('vcShoots').querySelectorAll('button').forEach(function(b){ b.onclick = function(){ var i = +b.dataset.s; only = i < 0 ? null : CAT.shoots[i].kit; draw(); }; });
    $('vcRes').querySelectorAll('details.vfold').forEach(function(d){
      var g = d.dataset.g; if (g === '') { d.querySelector('summary').onclick = function(e){ e.preventDefault(); }; return; }
      var s = CAT.shoots[+g];
      if (d.classList.contains('nohit')) { d.querySelector('summary').onclick = function(e){ e.preventDefault(); }; return; }
      d.addEventListener('toggle', function(){ if (searching) return; if (d.open !== !!open[s.kit]) { open[s.kit] = d.open; draw(); } });
    });
    $('vcRes').querySelectorAll('.vc').forEach(function(b){
      var c = CAT.clips.filter(function(x){ return x.kit === b.dataset.k && x.id === b.dataset.i; })[0];
      b.onclick = function(){ if (c) press(c); };
      var img = b.querySelector('img'), tries = 0;
      img.onerror = function(){
        if (++tries > 8) { img.removeAttribute('src'); return; }
        setTimeout(function(){ if (document.body.contains(img)) img.src = still(c) + '&t=' + tries; }, 1500);
      };
    });
    $('vcRes').querySelectorAll('summary img').forEach(function(img){
      var src = img.getAttribute('src'), tries = 0;
      img.onerror = function(){ if (++tries > 8) { img.style.visibility = 'hidden'; return; } setTimeout(function(){ if (document.body.contains(img)) img.src = src + '&t=' + tries; }, 1500); };
    });
    if ($('vcAddClips')) $('vcAddClips').onclick = function(){ A.addFootage(); };
  }
  function say(t){ $('vcSay').textContent = t || ''; }
  function press(c){
    var key = c.kit + '|' + c.id;
    var m = fromMoment(c);
    if (m) { say(''); A.remove(m); return; }
    if (busy[key]) return;
    say('');
    if (isAdded(c)) return;
    busy[key] = 1;
    var sent = performance.now();
    R.post('/reel-moment', {kit: R.kit, do: 'add-from', from_kit: c.kit, from_id: c.id}).then(function(res){
      delete busy[key];
      var r = res.j || {};
      if (!r.ok) { say(r.words || W.vc_cant_load); return; }
      if (!A.take(r.moments, sent)) return;
      if (r.added && r.added[0] && !A.use(r.added[0])) say(W.vc_full);
    }).catch(function(){ delete busy[key]; say(W.no_server_short || W.vc_cant_load); });
  }
  function load(){
    if (loading || R.kind === 'photos') return;
    loading = true;
    fetch('/reel-vault-clips?' + R.q, {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      loading = false;
      if (!j || !j.ok) { if (!CAT) $('vcRes').innerHTML = '<p class="say sm">' + esc(W.vc_cant_load) + '</p>'; return; }
      CAT = j; draw();
    }).catch(function(){ loading = false; if (!CAT) $('vcRes').innerHTML = '<p class="say sm">' + esc(W.vc_cant_load) + '</p>'; });
  }
  $('vcQ').oninput = draw;
  $('vcAsk').oninput = function(){ ask = $('vcAsk').value.trim(); R.save(); };
  $('vcCopy').onclick = function(){ A.copy($('vcLine'), $('vcCopy')); };
  R.vaultDraw = function(list){
    var ids = (list || []).map(function(m){ return m.id + (m.label || ''); }).join('|');
    if (ids !== lastIds) { lastIds = ids; if (CAT) setTimeout(load, 300); }
    draw();
  };
  setInterval(function(){ if (!document.hidden && R.state()) load(); }, 8000);
  R.vaultPanel = function(){ return {ready: !!CAT, only: only, clips: CAT ? CAT.clips.length : 0, shoots: CAT ? CAT.shoots.length : 0}; };
  R.part({
    fields: function(){ return {vault_ask: ask}; },
    adopt: function(st, first){
      var sv = st.saved || {};
      ask = typeof sv.vault_ask === 'string' ? sv.vault_ask : '';
      if (first || document.activeElement !== $('vcAsk')) $('vcAsk').value = ask;
      if (first) load(); else draw();
    }
  });
})();
"""


def _drag_js():
    import arrange_page
    return arrange_page.DRAG_JS


DRAG_JS = _drag_js()

MODEL_JS = r"""
(function(root){
  'use strict';
  function at(list, n){ for (var i = 0; i < list.length; i++) { if (list[i].n === n) return i; } return -1; }
  function copy(list){ return (list || []).map(function(r){ return {n: r.n, h: r.h || ''}; }); }
  function clampPos(pos, len){ pos = Math.floor(Number(pos)); if (!(pos >= 0)) pos = 0; return pos > len ? len : pos; }
  function insertAt(list, n, pos, max){
    var from = at(list, n), out = list.slice();
    pos = clampPos(pos, list.length);
    if (from >= 0) {
      if (pos === from || pos === from + 1) return list;
      var it = out.splice(from, 1)[0];
      if (pos > from) pos -= 1;
      out.splice(pos, 0, it);
      return out;
    }
    if (list.length >= max) return null;
    out.splice(pos, 0, {n: n, h: ''});
    return out;
  }
  function takeOut(list, n){ var i = at(list, n); if (i < 0) return list; var out = list.slice(); out.splice(i, 1); return out; }
  function sameNums(a, b){ if (a.length !== b.length) return false; for (var i = 0; i < a.length; i++) { if (a[i].n !== b[i].n) return false; } return true; }
  function landing(rects, x, y){
    for (var i = 0; i < rects.length; i++) {
      var r = rects[i];
      if ((y < r.bottom && x < (r.left + r.right) / 2) || y < r.top) return i;
    }
    return rects.length;
  }
  function many(list, ns, pos, marks){
    var set = {}, by = {}, i;
    ns.forEach(function(n){ set[n] = true; });
    list.forEach(function(r){ by[r.n] = r; });
    pos = clampPos(pos, list.length);
    var keep = function(r){ return !set[r.n]; };
    var out = list.slice(0, pos).filter(keep).concat(
      ns.map(function(n){ return by[n] || {n: n, h: (marks && marks[n]) || ''}; }), list.slice(pos).filter(keep));
    if (out.length === list.length) { for (i = 0; i < out.length; i++) { if (out[i] !== list[i]) return out; } return list; }
    return out;
  }
  root.ReelModel = {at: at, copy: copy, insertAt: insertAt, takeOut: takeOut, sameNums: sameNums, landing: landing, many: many};
})(typeof window !== 'undefined' ? window : this);
"""

CORE_JS = r"""
(function(){
  'use strict';
  var DATA = JSON.parse(document.getElementById('reelData').textContent);
  var W = DATA.words, KIT = document.body.dataset.kit, Q = 'kit=' + encodeURIComponent(KIT), KIND = DATA.kind || '';
  var $ = function(id){ return document.getElementById(id); };
  var esc = function(t){ return String(t).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); };
  var fill = function(t, o){ return String(t).replace(/\{(\w+)\}/g, function(m, k){ return o && o[k] != null ? o[k] : m; }); };
  var PAGE = (Math.random().toString(36).slice(2, 12) + Date.now().toString(36)).replace(/[^a-z0-9]/g, '');
  var parts = [], S = null, rev = 0, stamp = '', blocked = false, REEL = null;
  var saving = false, dirty = false, timer = null, retryT = null, followT = null;

  function notice(text, reload){
    var n = $('notice'); if (!n) return;
    n.textContent = text || '';
    if (reload) { var b = document.createElement('button'); b.className = 'btn small'; b.type = 'button'; b.textContent = W.reload; b.onclick = function(){ location.reload(); }; n.appendChild(b); }
  }
  function photosChanged(){
    blocked = true; dirty = false; clearTimeout(timer); clearTimeout(retryT);
    notice(W.photos_changed, true);
  }
  function fields(){ var out = {}; parts.forEach(function(p){ if (p.fields) { var f = p.fields(); for (var k in f) out[k] = f[k]; } }); return out; }
  function goKind(k){ var u = new URL(location.href); u.searchParams.set('kind', k); location.href = u.toString(); }
  function adopt(st, first){
    if (!first && KIND && st.kind && st.kind !== KIND) { blocked = true; goKind(st.kind); return; }
    S = st; rev = st.rev; stamp = st.stamp;
    REEL = st.current || null;
    if (BAR) BAR.set(st.versions, st.current);
    parts.forEach(function(p){ if (p.adopt) p.adopt(st, first); });
    if (st.put_back) notice(st.put_back);
  }
  function withReel(o){ if (REEL) o.reel = REEL; return o; }
  function flush(){
    return new Promise(function(done){
      var t0 = Date.now();
      (function wait(){
        if (blocked || !S) return done(true);
        if (!dirty && !saving) return done(true);
        if (Date.now() - t0 > 6000) return done(false);
        if (dirty && !saving && !retryT) send();
        setTimeout(wait, 50);
      })();
    });
  }
  var BAR = !window.ReelsBar || !$('reels') ? null : window.ReelsBar({
    words: W, flush: flush,
    post: function(b){ b.kit = KIT; if (b.op === 'new' && KIND) b.kind = KIND; return R_post('/reel-version', b); },
    reload: function(j){
      var k = j && j.kind;
      if (k && k !== KIND) { goKind(k); return; }
      location.reload();
    },
    renamed: function(j){ if (typeof j.rev === 'number') rev = j.rev; if (S) { S.versions = j.versions; S.current = j.current; S.rev = rev; } if (R.photoLine) R.photoLine(); if (R.directLine) R.directLine(); if (R.fbLine) R.fbLine(); }
  });
  function R_post(url, obj){
    return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(obj)})
      .then(function(r){ if (r.status >= 500) throw new Error('no answer'); return r.json().then(function(j){ return {code: r.status, j: j}; }); });
  }
  function save(){
    var out = $('result'); if (out && out.classList.contains('bad')) out.className = 'result';
    if (blocked || !S) return;
    dirty = true;
    clearTimeout(timer);
    timer = setTimeout(send, DATA.saveAfter);
  }
  function body(){ return JSON.stringify(withReel({kit: KIT, stamp: stamp, base: rev, page: PAGE, saved: fields()})); }
  function send(){
    clearTimeout(timer); clearTimeout(retryT); retryT = null;
    if (saving || blocked || !dirty || !S) return;
    saving = true; dirty = false;
    var sent = performance.now();
    fetch('/reel-save', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: body()})
      .then(function(r){
        if (r.status >= 500) throw new Error('no answer');
        return r.json().then(function(j){ return {code: r.status, j: j}; });
      })
      .then(function(res){
        saving = false;
        var j = res.j || {};
        if (res.code === 200 && j.ok) {
          if (typeof j.rev === 'number') rev = j.rev;
          if ($('notice') && $('notice').textContent === W.retry) notice('');
          if (dirty) send(); else parts.forEach(function(p){ if (p.kept) p.kept(); });
          return;
        }
        if (res.code === 409 && j.why === 'photos') { photosChanged(); return; }
        if (res.code === 409 && j.why === 'newer' && j.state && j.state.ok) {
          dirty = false;
          R.stateAsked = sent;
          adopt(j.state, false);
          notice(j.state.put_back || W.newer);
          return;
        }
        if (res.code === 404) { dirty = true; notice(j.words || W.cant_reach); retryT = setTimeout(send, 2000); return; }
        notice(j.words || W.cant_reach, true);
      })
      .catch(function(){ saving = false; dirty = true; notice(W.retry); retryT = setTimeout(send, 2000); });
  }
  window.addEventListener('pagehide', function(){
    if (!dirty || blocked || !S) return;
    try { fetch('/reel-save', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: body(), keepalive: true}); } catch (e) {}
  });
  function getState(){ return fetch('/reel-state?' + Q, {cache: 'no-store'}).then(function(r){ return r.json(); }); }
  function idle(){ return !!S && !blocked && !saving && !dirty && !(R.busy && R.busy()); }
  function onlyGrew(st){
    if (!S || !Array.isArray(st.photos) || !Array.isArray(S.photos) || st.photos.length <= S.photos.length) return false;
    var have = {}; st.photos.forEach(function(p){ have[p.n] = true; });
    return S.photos.every(function(p){ return have[p.n]; });
  }
  function follow(){
    if (document.hidden || !idle()) return;
    var asked = rev, sent = performance.now();
    getState().then(function(st){
      if (!st || !st.ok || !idle() || rev !== asked) return;
      R.stateAsked = sent;
      if (st.stamp !== stamp) {
        if (!onlyGrew(st)) { photosChanged(); return; }
        var k = st.photos.length - S.photos.length;
        stamp = st.stamp;
        if (R.newPhotos) R.newPhotos(k);
      }
      if (st.rev !== rev) { adopt(st, false); return; }
      S = st;
      if (BAR) BAR.set(st.versions, st.current);
      parts.forEach(function(p){ if (p.follow) p.follow(st); });
    }).catch(function(){});
  }
  function start(){
    var sent = performance.now();
    getState().then(function(st){
      if (!st || !st.ok) throw new Error('not ready');
      R.stateAsked = sent;
      notice('');
      adopt(st, true);
      if (!followT) followT = setInterval(follow, DATA.followEvery);
    }).catch(function(){
      parts.forEach(function(p){ if (p.unreachable) p.unreachable(); });
      setTimeout(start, 2000);
    });
  }
  function noteBox(key, typed){
    var box = $(key + 'In'), row = $(key + 'OkRow'), saved = $(key + 'Saved'), text = $(key + 'Text'), editBtn = $(key + 'Edit');
    function seal(on){
      var v = box.value.trim();
      on = !!on && !!v;
      box.hidden = row.hidden = on; saved.hidden = !on;
      text.textContent = on ? v : '';
      return on;
    }
    function ok(){
      typed(box.value.trim());
      if (blocked) return;
      if (seal(true)) editBtn.focus(); else { box.value = ''; box.focus(); }
    }
    function edit(){ seal(false); box.focus(); box.setSelectionRange(box.value.length, box.value.length); }
    box.oninput = function(){ typed(box.value.trim()); };
    box.addEventListener('keydown', function(e){
      if (e.key !== 'Enter' || e.shiftKey || e.isComposing || e.keyCode === 229) return;
      e.preventDefault(); ok();
    });
    $(key + 'Ok').onclick = ok;
    editBtn.addEventListener('keydown', function(e){ if (e.repeat) e.preventDefault(); });
    saved.onclick = function(){ if (!String(window.getSelection())) edit(); };
    var known = '', mine = null;
    parts.push({kept: function(){ known = box.value.trim(); }});
    return {take: function(v, first){
      if (mine !== null && mine !== REEL) first = true;
      mine = REEL;
      var now = box.value.trim(), was = !saved.hidden, theirs = !first && now !== known;
      known = v;
      if (theirs) { if (now !== v) R.save(); return now; }
      if (first || now !== v) box.value = v;
      seal(first || was);
      return v;
    }};
  }
  var R = window.Reel = {noteBox: noteBox, data: DATA, words: W, kit: KIT, q: Q, $: $, esc: esc, fill: fill, part: function(p){ parts.push(p); },
    save: save, notice: notice, start: start, state: function(){ return S; }, busy: null, followNow: follow,
    withReel: withReel, reels: BAR, flush: flush,
    kind: KIND, kindHides: function(id){ var el = $(id); return !!(el && el.hasAttribute('data-kind-hidden')); },
    fresh: getState, newPhotos: null,
    post: function(url, obj){
      if (url === '/reel-moment' || url === '/reel-make') withReel(obj);
      return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(obj)})
        .then(function(r){ if (r.status >= 500) throw new Error('no answer'); return r.json().then(function(j){ return {code: r.status, j: j}; }); });
    },
    photoUrl: function(p, size){ return '/kit-photo?' + Q + '&n=' + p.n + '&size=' + size + '&v=' + encodeURIComponent(p.v || ''); },
    renumber: function(){ var k = 0; document.querySelectorAll('section.step').forEach(function(s){ if (s.hasAttribute('data-kind-hidden')) s.hidden = true; var n = s.querySelector('.num'); if (!s.hidden && n) n.textContent = ++k; }); }};
  if (KIND) R.part({fields: function(){ return {kind: KIND}; }});
  if (KIND) { try { R_post('/reel-showing', {kit: KIT, kind: KIND}).catch(function(){}); } catch (e) {} }
})();
"""

ORDER_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc, M = window.ReelModel, MAX = R.data.max;
  var photos = [], byN = {}, claude = [], claudeBts = [], reel = [], mine = false, mineOrder = null;
  var footage = null;
  var marks = {};
  var earlier = [];
  function marked(list){ return JSON.stringify((list || []).map(function(r){ return [r.n, r.h || '']; })); }
  function untouched(list){ var m = marked(list); return earlier.some(function(e){ return marked(e) === m; }); }
  var undoStack = [], lastSnap = null, undoT = null, pollT = null, stampSeen = null;
  var short = '';
  var reelEl = $('reel'), allEl = $('all'), wrapEl = $('reelwrap'), insEl = document.createElement('div');
  insEl.className = 'ins'; wrapEl.appendChild(insEl);

  var claudeOrder = function(){ return (footage && claudeBts.length) ? claudeBts : claude; };
  function notPicked(){ $('claudeWords').textContent = W.not_picked; }
  var photoAsk = '';
  function photoLine(){
    var nm = R.reels ? R.reels.name() : '';
    if (R.data.single) {
      $('photoPaste').textContent = photoAsk ? R.fill(W.lib_pick_for, {note: photoAsk}) : W.lib_pick_plain;
      return;
    }
    $('photoPaste').textContent = R.fill(W.photo_for, {short: short}) + (nm ? R.fill(W.photo_reel, {name: nm}) : '') + (photoAsk ? W.photo_note : '');
  }
  R.photoLine = photoLine;
  var askBox = R.noteBox('photoAsk', function(v){ if (v === photoAsk) return; photoAsk = v; photoLine(); R.save(); });
  $('copyPhoto').onclick = function(){
    var t = $('photoPaste').textContent, ok = false;
    try {
      var r = document.createRange(); r.selectNodeContents($('photoPaste'));
      var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
      ok = document.execCommand('copy');
      s.removeAllRanges();
    } catch (e) { ok = false; }
    if (!ok && navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).catch(function(){});
    $('copyPhoto').textContent = W.copied; setTimeout(function(){ $('copyPhoto').textContent = W.copy; }, 1600);
  };
  function setMode(m){
    mine = m;
    $('useClaude').classList.toggle('on', !mine);
    $('useMine').classList.toggle('on', mine);
  }
  function limit(on){ $('limit').classList.toggle('on', !!on); }

  var SEL = {}, ANCHOR = null, ALLSEL = {}, ALLANCHOR = null;
  var press = {shift: false, add: false, on: null, ph: null};
  function size(set){ return Object.keys(set).length; }
  function setOf(list){ var o = {}; list.forEach(function(n){ o[n] = true; }); return o; }
  function selNums(){ return reel.map(function(r){ return r.n; }).filter(function(n){ return SEL[n]; }); }
  function allBatch(){ return photos.map(function(p){ return p.n; }).filter(function(n){ return ALLSEL[n]; }); }
  function selectTile(n, m){
    var order = reel.map(function(r){ return r.n; });
    if (m.shift && ANCHOR !== null && order.indexOf(ANCHOR) >= 0) {
      var a = order.indexOf(ANCHOR), b = order.indexOf(n);
      var range = order.slice(Math.min(a, b), Math.max(a, b) + 1);
      SEL = setOf(m.add ? Object.keys(SEL).map(Number).concat(range) : range);
    } else if (m.add) {
      if (SEL[n]) delete SEL[n]; else SEL[n] = true;
      ANCHOR = n;
    } else {
      SEL = {}; ANCHOR = n;
    }
    paintSel();
  }
  function selectPick(n, m){
    var order = photos.map(function(p){ return p.n; });
    if (m.shift && ALLANCHOR !== null && order.indexOf(ALLANCHOR) >= 0) {
      var a = order.indexOf(ALLANCHOR), z = order.indexOf(n);
      ALLSEL = setOf(order.slice(Math.min(a, z), Math.max(a, z) + 1)); paintSel(); return true;
    }
    if (m.add) { if (ALLSEL[n]) delete ALLSEL[n]; else ALLSEL[n] = true; ALLANCHOR = n; paintSel(); return true; }
    ALLANCHOR = n;
    if (size(ALLSEL)) { ALLSEL = {}; paintSel(); }
    return false;
  }
  function selBar(el, n, say, buttons, attr){
    el.innerHTML = '';
    if (n < 2) { el.hidden = true; return; }
    el.hidden = false;
    var b = document.createElement('b'); b.textContent = R.fill(W.sel_n, {n: n});
    el.appendChild(b); el.appendChild(document.createTextNode(say));
    buttons.forEach(function(x){
      var k = document.createElement('button'); k.type = 'button'; k.setAttribute(attr, x[0]); k.textContent = x[1];
      k.onclick = function(e){ e.preventDefault(); x[2](); };
      el.appendChild(k);
    });
  }
  function markAll(h){
    reel = reel.map(function(r){ if (!SEL[r.n]) return r; marks[r.n] = h; return {n: r.n, h: h}; });
    refresh();
  }
  function paintSel(){
    var inReel = setOf(reel.map(function(r){ return r.n; }));
    Object.keys(SEL).forEach(function(n){ if (!inReel[n]) delete SEL[n]; });
    reelEl.querySelectorAll('.tile').forEach(function(t){ t.classList.toggle('picked', !!SEL[+t.dataset.n]); });
    allEl.querySelectorAll('.pick').forEach(function(t){ t.classList.toggle('picked', !!ALLSEL[+t.dataset.n]); });
    selBar($('reelSel'), size(SEL), W.sel_reel_say, [
      ['long', W.sel_longer, function(){ markAll('+'); }], ['quick', W.sel_quicker, function(){ markAll('-'); }],
      ['plain', W.sel_neither, function(){ markAll(''); }],
      ['out', W.sel_out, function(){ reel = reel.filter(function(r){ return !SEL[r.n]; }); SEL = {}; setMode(true); refresh(); }],
      ['clear', W.sel_clear, function(){ SEL = {}; paintSel(); }]], 'data-s');
    selBar($('allSel'), size(ALLSEL), W.sel_all_say, [
      ['add', W.sel_add, function(){ if (addBatch(allBatch(), reel.length)) { ALLSEL = {}; paintSel(); } }],
      ['clear', W.sel_clear, function(){ ALLSEL = {}; paintSel(); }]], 'data-a');
  }
  function addBatch(ns, at){
    var next = M.many(reel, ns, at, marks);
    if (next.length > MAX) { limit(true); return false; }
    reel = next; setMode(true); refresh();
    return true;
  }
  document.addEventListener('pointerdown', function(e){
    press.on = e.target; press.ph = e.target && e.target.closest ? e.target.closest('.ph') : null;
  }, true);
  document.addEventListener('pointerup', function(e){ press.shift = !!e.shiftKey; press.add = !!(e.metaKey || e.ctrlKey); }, true);
  document.addEventListener('keydown', function(e){
    if (e.target && e.target.closest && e.target.closest('input,textarea')) return;
    if (e.key === 'Escape' && (size(SEL) || size(ALLSEL))) { SEL = {}; ALLSEL = {}; paintSel(); }
  });

  function picture(holder, p, size){
    var wait = holder.querySelector('.wait');
    if (p && p.have) {
      var img = holder.querySelector('img');
      if (!img) {
        img = document.createElement('img'); img.alt = R.fill(W.photo_alt, {n: p.n}); img.decoding = 'async';
        if (holder.classList.contains('pick')) img.loading = 'lazy';
        holder.insertBefore(img, holder.firstChild);
      }
      var u = R.photoUrl(p, size);
      if (img.getAttribute('src') !== u) img.setAttribute('src', u);
      if (FRAMES[p.n]) framed(img, FRAMES[p.n]);
      if (wait) wait.remove();
    } else if (!wait) {
      wait = document.createElement('span'); wait.className = 'wait';
      holder.insertBefore(wait, holder.firstChild);
    }
    if (wait) wait.textContent = p && p.missing ? W.cant_read : W.getting_ready;
  }

  var FR = {n: null, x: 0.5, y: 0.5, zoom: 1, drag: null};
  function frBox(){
    var bg = $('frBg'); if (bg) return bg;
    bg = document.createElement('div'); bg.id = 'frBg'; bg.className = 'frbg'; bg.hidden = true;
    bg.innerHTML = '<div class="frbox" role="dialog" aria-modal="true" aria-labelledby="frT"><h3 id="frT">' + esc(W.frame_h3) + '</h3>' +
      '<p class="say sm">' + esc(W.frame_say) + '</p><div class="frphone" id="frPhone"><img id="frImg" alt="" draggable="false"></div>' +
      '<label class="frzoom">' + esc(W.frame_zoom) + ' <input type="range" id="frZoom" min="1" max="2.5" step="0.01" value="1"></label>' +
      '<p class="frsay" id="frSay"></p><div class="fracts"><button class="linkbtn" id="frAuto" type="button">' + esc(W.frame_auto_btn) + '</button>' +
      '<span class="grow"></span><button class="btn small" id="frCancel" type="button">' + esc(W.frame_cancel) + '</button>' +
      '<button class="btn small main" id="frDone" type="button">' + esc(W.frame_done) + '</button></div></div>';
    document.body.appendChild(bg);
    var ph = $('frPhone'), img = $('frImg');
    function paint(){ var pos = (FR.x * 100).toFixed(2) + '% ' + (FR.y * 100).toFixed(2) + '%'; img.style.objectPosition = pos; img.style.transformOrigin = pos; img.style.transform = 'scale(' + FR.zoom + ')'; }
    FR.paint = paint;
    ph.addEventListener('pointerdown', function(e){ e.preventDefault(); FR.drag = {x: e.clientX, y: e.clientY}; try { ph.setPointerCapture(e.pointerId); } catch (x) {} });
    ph.addEventListener('pointermove', function(e){
      if (!FR.drag || !img.naturalWidth) return;
      var fw = ph.clientWidth, fh = ph.clientHeight, cs = Math.max(fw / img.naturalWidth, fh / img.naturalHeight) * FR.zoom;
      var ex = img.naturalWidth * cs - fw, ey = img.naturalHeight * cs - fh;
      if (ex > 0.5) FR.x = Math.max(0, Math.min(1, FR.x - (e.clientX - FR.drag.x) / ex));
      if (ey > 0.5) FR.y = Math.max(0, Math.min(1, FR.y - (e.clientY - FR.drag.y) / ey));
      FR.drag = {x: e.clientX, y: e.clientY}; paint();
    });
    ph.addEventListener('pointerup', function(){ FR.drag = null; });
    $('frZoom').addEventListener('input', function(){ FR.zoom = +this.value; paint(); });
    function close(){ bg.hidden = true; }
    $('frCancel').onclick = close;
    bg.addEventListener('click', function(e){ if (e.target === bg) close(); });
    document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && !bg.hidden) close(); });
    function send(body){
      R.post('/reel-frame', body).then(function(res){
        var j = res.j || {};
        if (!j.ok) { $('frSay').textContent = j.words || W.didnt_work; return; }
        if (j.frame) R.framed(body.n, j.frame); close(); if (R.pvAgain) R.pvAgain();
      }).catch(function(){ $('frSay').textContent = W.no_server_short; });
    }
    $('frDone').onclick = function(){ send({kit: R.kit, n: FR.n, x: FR.x, y: FR.y, zoom: FR.zoom}); };
    $('frAuto').onclick = function(){ send({kit: R.kit, n: FR.n, auto: true}); };
    return bg;
  }
  function openFrame(n){
    var p = byN[n]; if (!p) return;
    var bg = frBox(); FR.n = n; FR.x = 0.5; FR.y = 0.5; FR.zoom = 1; $('frSay').textContent = '';
    $('frImg').src = R.photoUrl(p, 'l'); $('frZoom').value = 1; FR.paint(); bg.hidden = false;
    fetch('/reel-frame?' + R.q + '&n=' + n, {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (!j || !j.ok || FR.n !== n) return;
      FR.x = j.frame.x; FR.y = j.frame.y; FR.zoom = j.frame.zoom || 1; $('frZoom').value = FR.zoom; FR.paint();
      $('frSay').textContent = j.frame.by === 'auto' ? W.frame_on_faces : j.frame.by === 'you' ? W.frame_yours : '';
    }).catch(function(){});
  }
  var FRAMES = {};
  function framed(img, f){ var pos = f ? (f.x * 100).toFixed(2) + '% ' + (f.y * 100).toFixed(2) + '%' : ''; img.style.objectPosition = img.style.transformOrigin = pos; img.style.transform = f && f.zoom > 1 ? 'scale(' + f.zoom + ')' : ''; }
  R.framed = function(n, f){ if (f) FRAMES[n] = {x: f.x == null ? 0.5 : +f.x, y: f.y == null ? 0.5 : +f.y, zoom: +f.zoom || 1};
    document.querySelectorAll('.tile[data-n="' + n + '"] .ph img, .pick[data-n="' + n + '"] img').forEach(function(im){ framed(im, FRAMES[n]); }); };
  function renderReel(){
    reelEl.innerHTML = '';
    reel.forEach(function(r, i){
      var p = byN[r.n]; if (!p) return;
      var t = document.createElement('div');
      t.className = 'tile' + (r.h === '+' ? ' long' : r.h === '-' ? ' quick' : '');
      t.dataset.n = r.n;
      t.innerHTML = '<div class="ph"><span class="pos">' + (i + 1) + '</span>' +
        '<button class="x" type="button" title="' + esc(W.take_out) + '" aria-label="' + esc(R.fill(W.take_out_label, {n: i + 1})) + '">&times;</button></div>' +
        '<div class="hold"><button class="lng ' + (r.h === '+' ? 'on' : '') + '" type="button">' + esc(W.longer) + '</button>' +
        '<button class="qk ' + (r.h === '-' ? 'on' : '') + '" type="button">' + esc(W.quicker) + '</button></div>';
      picture(t.querySelector('.ph'), p, 's');
      var cb = document.createElement('button'); cb.type = 'button'; cb.className = 'crop'; cb.title = W.frame_move;
      cb.setAttribute('aria-label', W.frame_move + ' ' + (i + 1));
      cb.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 2v14a2 2 0 0 0 2 2h14"/><path d="M18 22V8a2 2 0 0 0-2-2H2"/></svg>';
      cb.onclick = function(e){ e.stopPropagation(); openFrame(r.n); };
      t.querySelector('.ph').appendChild(cb);
      reelEl.appendChild(t);
    });
    var n = reel.length, c = $('count');
    var longs = reel.filter(function(r){ return r.h === '+'; }).length, quicks = reel.filter(function(r){ return r.h === '-'; }).length;
    c.textContent = R.fill(n === 1 ? W.one_photo : W.photos, {n: n}) + (longs ? R.fill(W.n_longer, {k: longs}) : '') +
      (quicks ? R.fill(W.n_quicker, {k: quicks}) : '') + (n && n < 6 ? W.few : n > 20 ? W.lots : '');
    c.className = 'count' + ((n && n < 6) || n > 20 ? ' warn' : '');
    $('step1').classList.toggle('done', n >= 1);
    paintSel();
    if (R.changed) R.changed();
  }
  function buildAll(){
    allEl.innerHTML = '';
    photos.forEach(function(p){
      var b = document.createElement('div');
      b.className = 'pick'; b.dataset.n = p.n; b.setAttribute('role', 'button'); b.tabIndex = 0;
      b.innerHTML = '<button class="zoom" type="button" title="' + esc(W.zoom) + '" aria-label="' + esc(W.zoom) + '">&#10530;</button><span class="badge"></span>';
      picture(b, p, 's');
      b.onkeydown = function(e){ if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(p.n); } };
      b.onclick = function(e){
        if (e.detail !== 0 || (e.target.closest && e.target.closest('.zoom'))) return;
        if (!selectPick(p.n, {shift: !!e.shiftKey, add: !!(e.metaKey || e.ctrlKey)})) toggle(p.n);
      };
      b.querySelector('.zoom').onclick = function(e){ e.stopPropagation(); openBig(p.n); };
      allEl.appendChild(b);
    });
  }
  function renderAll(){
    var pos = {}; reel.forEach(function(r, i){ pos[r.n] = i + 1; });
    allEl.querySelectorAll('.pick').forEach(function(el){
      var p = pos[+el.dataset.n];
      el.classList.toggle('in', !!p);
      el.querySelector('.badge').textContent = p || '';
      el.classList.toggle('picked', !!ALLSEL[+el.dataset.n]);
    });
  }
  function refreshPictures(){
    reelEl.querySelectorAll('.tile').forEach(function(t){ picture(t.querySelector('.ph'), byN[+t.dataset.n], 's'); });
    allEl.querySelectorAll('.pick').forEach(function(b){ picture(b, byN[+b.dataset.n], 's'); });
  }
  function track(){
    var s = JSON.stringify({reel: reel, mine: mine});
    if (lastSnap !== null && s !== lastSnap) { undoStack.push(lastSnap); if (undoStack.length > R.data.undoSteps) undoStack.shift(); }
    lastSnap = s;
    $('undoBtn').disabled = !undoStack.length;
  }
  function refresh(){ limit(false); renderReel(); renderAll(); R.save(); track(); }

  function followClaude(asPicked){
    if (mine) return;
    var c = claudeOrder();
    if (!c.length) return;
    if (M.sameNums(c, reel)) {
      if (marked(c) !== marked(reel) && (asPicked || untouched(reel))) {
        reel = M.copy(c); renderReel(); renderAll(); track(); if (R.pvAgain) R.pvAgain();
      }
      return;
    }
    reel = c.map(function(r){ return {n: r.n, h: marks[r.n] !== undefined ? marks[r.n] : (r.h || '')}; });
    renderReel(); renderAll(); track(); if (R.pvAgain) R.pvAgain();
  }
  function setFootage(v){
    footage = v;
    $('claudeRec').hidden = v !== true;
    $('claudeWords').textContent = v === true ? W.claude_words_bts : W.claude_words;
    if (!claudeOrder().length) notPicked();
    R.renumber(); followClaude();
  }
  R.setFootage = setFootage;
  R.putOrder = function(list){ reel = M.copy(list); setMode(true); refresh(); };
  R.setClaudeBts = function(list){
    var b = known(list);
    if (JSON.stringify(b) === JSON.stringify(claudeBts)) return;
    claudeBts = b;
    $('claudeWords').textContent = footage === true ? W.claude_words_bts : W.claude_words;
    if (!claudeOrder().length) notPicked();
    followClaude();
  };
  R.order = function(){ return M.copy(reel); };
  $('useClaude').onclick = function(){
    var c = claudeOrder();
    if (!c.length) { notPicked(); return; }
    if (mine) mineOrder = M.copy(reel);
    reel = M.copy(c);
    setMode(false); refresh();
  };
  $('useMine').onclick = function(){
    if (!mine && mineOrder && mineOrder.length) reel = M.copy(mineOrder);
    setMode(true); $('allBox').open = true; refresh();
  };
  function toggle(n){
    var i = M.at(reel, n);
    if (i >= 0) reel.splice(i, 1);
    else { if (reel.length >= MAX) { limit(true); return; } reel.push({n: n, h: ''}); }
    setMode(true); refresh();
  }
  reelEl.addEventListener('click', function(e){
    if (drag.justDragged) return;
    var b = e.target.closest('button'); if (!b) return;
    var t = b.closest('.tile'); if (!t) return;
    var n = +t.dataset.n, i = M.at(reel, n); if (i < 0) return;
    e.stopPropagation();
    if (b.classList.contains('x')) { reel.splice(i, 1); setMode(true); refresh(); }
    else if (b.classList.contains('lng')) { reel[i] = {n: n, h: reel[i].h === '+' ? '' : '+'}; marks[n] = reel[i].h; refresh(); }
    else if (b.classList.contains('qk')) { reel[i] = {n: n, h: reel[i].h === '-' ? '' : '-'}; marks[n] = reel[i].h; refresh(); }
  });
  $('undoBtn').onclick = function(){
    if (!undoStack.length) return;
    var s = JSON.parse(undoStack.pop());
    reel = s.reel; setMode(s.mine);
    lastSnap = JSON.stringify({reel: reel, mine: mine});
    limit(false); renderReel(); renderAll(); R.save();
    $('undoBtn').disabled = !undoStack.length;
    $('undoSay').textContent = W.undone; clearTimeout(undoT); undoT = setTimeout(function(){ $('undoSay').textContent = ''; }, 1500);
  };

  var lb = $('lb'), lbimg = $('lbimg'), lbsay = $('lbsay'), lbWait = null;
  function openBig(n){
    var p = byN[n]; if (!p || !p.have) return;
    var big = R.photoUrl(p, 'l');
    clearTimeout(lbWait); lbsay.textContent = '';
    lbimg.onload = function(){ clearTimeout(lbWait); lbsay.textContent = ''; };
    lbimg.onerror = function(){ clearTimeout(lbWait); lbsay.textContent = ''; lbimg.onerror = null; lbimg.src = R.photoUrl(p, 's'); };
    lbimg.alt = R.fill(W.photo_alt, {n: n}); lbimg.src = big; lb.classList.add('on');
    lbWait = setTimeout(function(){ if (lb.classList.contains('on') && lbimg.getAttribute('src') === big && !lbimg.complete) lbsay.textContent = W.getting_ready; }, 400);
  }
  lb.onclick = function(){ lb.classList.remove('on'); };
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && lb.classList.contains('on')) lb.classList.remove('on'); });

  var target = null, riding = null;
  function ride(t){
    var n = +t.dataset.n, row = t.classList.contains('tile');
    riding = false;
    if (row && SEL[n] && size(SEL) > 1) riding = {from: 'row', ns: selNums()};
    else if (!row && ALLSEL[n] && size(ALLSEL) > 1) riding = {from: 'all', ns: allBatch()};
    if (!riding) return;
    if (row) reelEl.querySelectorAll('.tile.picked').forEach(function(k){ if (k !== t) k.classList.add('riding'); });
    var lift = document.querySelector('.arr-lift');
    if (lift) lift.dataset.count = riding.ns.length;
  }
  function rideOver(){
    reelEl.querySelectorAll('.riding').forEach(function(k){ k.classList.remove('riding'); });
    var r = riding; riding = null;
    return r;
  }
  function inside(r, x, y){ return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom; }
  function clearIns(){ insEl.classList.remove('on'); }
  function showIns(pos, tiles, y){
    var wr = wrapEl.getBoundingClientRect(), left, top, h;
    if (!tiles.length) { left = 6; top = 8; h = Math.max(60, reelEl.clientHeight - 16); }
    else {
      var a = pos < tiles.length ? tiles[pos] : null, before = pos > 0 ? tiles[pos - 1] : null, useBefore = !a, r;
      if (a && before) { var ar = a.getBoundingClientRect(), br = before.getBoundingClientRect(); if (ar.top > br.top + 4 && y < ar.top) useBefore = true; }
      if (useBefore) { r = before.getBoundingClientRect(); left = r.right - wr.left + 3; }
      else { r = a.getBoundingClientRect(); left = r.left - wr.left - 7; }
      top = r.top - wr.top; h = r.height;
    }
    insEl.style.left = left + 'px'; insEl.style.top = top + 'px'; insEl.style.height = h + 'px';
    insEl.classList.add('on');
  }
  function over(x, y, t){
    clearIns(); target = null;
    if (riding === null) ride(t);
    var n = +t.dataset.n, at = M.at(reel, n), fromRow = t.classList.contains('tile');
    if (inside(wrapEl.getBoundingClientRect(), x, y)) {
      var tiles = Array.prototype.slice.call(reelEl.querySelectorAll('.tile'));
      var pos = M.landing(tiles.map(function(k){ return k.getBoundingClientRect(); }), x, y);
      if (riding) {
        var next = M.many(reel, riding.ns, pos, marks);
        if (next === reel) return;
        if (next.length > MAX) { target = {kind: 'full'}; return; }
        target = {kind: 'many', pos: pos};
        showIns(pos, tiles, y);
        return;
      }
      if (at >= 0 && (pos === at || pos === at + 1)) return;
      if (at < 0 && reel.length >= MAX) { target = {kind: 'full'}; return; }
      target = {kind: 'in', pos: pos};
      showIns(pos, tiles, y);
      return;
    }
    if (R.data.dragOut && fromRow && inside(allEl.getBoundingClientRect(), x, y)) target = {kind: 'out'};
  }
  function drop(t){
    var n = +t.dataset.n, tg = target, went = rideOver();
    target = null; clearIns();
    if (!tg) return;
    if (tg.kind === 'full') { limit(true); return; }
    if (tg.kind === 'many') {
      if (!went) return;
      if (went.from === 'all') { if (addBatch(went.ns, tg.pos)) { ALLSEL = {}; paintSel(); } return; }
      var moved = M.many(reel, went.ns, tg.pos, marks);
      if (moved === reel) return;
      reel = moved; setMode(true); refresh();
      return;
    }
    if (tg.kind === 'out') { reel = M.takeOut(reel, n); setMode(true); refresh(); return; }
    var next = M.insertAt(reel, n, tg.pos, MAX);
    if (next == null) { limit(true); return; }
    if (next === reel) return;
    reel = next; setMode(true); refresh();
  }
  var drag = window.arrangeDrag({
    tileOf: function(el){
      var t = el && el.closest ? el.closest('.tile, .pick') : null;
      return t && (reelEl.contains(t) || allEl.contains(t)) ? t : null;
    },
    canDrag: function(t, e){ return !!R.state() && !(e.pointerType === 'touch' && t.classList.contains('pick')); },
    picture: function(t){ return t.classList.contains('tile') ? t.querySelector('.ph') : t; },
    over: over, drop: drop,
    cancel: function(){ target = null; clearIns(); rideOver(); },
    click: function(t){
      var n = +t.dataset.n;
      if (t.classList.contains('pick')) { if (!selectPick(n, press)) toggle(n); return; }
      if (press.ph && t.contains(press.ph)) selectTile(n, press);
    },
    scrollBox: null
  });
  R.busy = function(){ return drag.busy(); };

  function known(list){ return (list || []).filter(function(r){ return !!byN[r.n]; }).map(function(r){ return {n: r.n, h: r.h || ''}; }); }
  function stillMaking(){ return photos.some(function(p){ return !p.have && !p.missing; }); }
  function pollPictures(){
    if (pollT || !stillMaking()) return;
    pollT = setInterval(function(){
      fetch('/reel-state?' + R.q, {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(st){
        if (!st || !st.ok || st.stamp !== stampSeen) return;
        photos = st.photos; photos.forEach(function(p){ byN[p.n] = p; });
        refreshPictures();
        if (!stillMaking()) { clearInterval(pollT); pollT = null; }
      }).catch(function(){});
    }, 1500);
  }
  R.part({
    fields: function(){
      if (mine) mineOrder = M.copy(reel);
      return {picks: M.copy(reel), mine: mine, mine_picks: mineOrder ? M.copy(mineOrder) : null, photo_ask: photoAsk};
    },
    adopt: function(st, first){
      short = st.short;
      var back = $('back');
      if (st.kit_page) { back.href = '/content/' + encodeURIComponent(R.kit) + '/Post%20kit.html'; $('backWords').textContent = W.back_kit; }
      var rebuild = stampSeen !== st.stamp;
      stampSeen = st.stamp;
      photos = st.photos; byN = {}; photos.forEach(function(p){ byN[p.n] = p; });
      claude = known(st.claude);
      claudeBts = known(st.claude_bts);
      earlier = (st.claude_earlier || []).map(known);
      var saved = st.saved;
      photoAsk = askBox.take(saved && typeof saved.photo_ask === 'string' ? saved.photo_ask.trim() : '', first);
      photoLine();
      if (saved && Array.isArray(saved.picks)) {
        reel = known(saved.picks);
        mine = !!saved.mine;
        if (!mine && M.sameNums(claude, reel) && marked(claude) !== marked(reel) && untouched(reel)) reel = M.copy(claude);
        mineOrder = Array.isArray(saved.mine_picks) ? known(saved.mine_picks) : (mine ? M.copy(reel) : null);
        if (saved.footage === true || saved.footage === false) footage = saved.footage;
      } else {
        reel = M.copy(claude);
        mine = !claude.length;
      }
      if (rebuild) buildAll();
      setMode(mine); renderReel(); renderAll();
      if (first) {
        setFootage(footage);
        if (!reel.length) $('allBox').open = true;
      } else {
        $('claudeWords').textContent = footage === true ? W.claude_words_bts : W.claude_words;
        if (!claudeOrder().length) notPicked();
      }
      track();
      pollPictures();
    },
    follow: function(st){
      var c = known(st.claude);
      if (JSON.stringify(c) !== JSON.stringify(claude)) {
        var was = claude; claude = c;
        c.forEach(function(r){ if (r.h) delete marks[r.n]; });
        earlier = (st.claude_earlier || []).map(known);
        $('claudeWords').textContent = footage === true ? W.claude_words_bts : W.claude_words;
        if (!claudeOrder().length) notPicked();
        if (!(st.saved && Array.isArray(st.saved.picks)) && mine && !reel.length && claudeOrder().length) {
          reel = M.copy(claudeOrder()); setMode(false); renderReel(); renderAll(); track(); if (R.pvAgain) R.pvAgain();
        }
        followClaude(!(st.saved && Array.isArray(st.saved.picks)) && marked(was) === marked(reel));
      }
      R.setClaudeBts(st.claude_bts);
    },
    unreachable: function(){
      var r = $('reel');
      if (r && !$('reachLine')) { var p = document.createElement('p'); p.className = 'say'; p.id = 'reachLine'; p.textContent = W.reach; wrapEl.parentNode.insertBefore(p, wrapEl); }
    }
  });
  R.part({adopt: function(){ var l = $('reachLine'); if (l) l.remove(); }});
})();
"""

PHOTOS_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc;
  var say = $('addPhotosSay'), btn = $('addPhotos');
  if (!say || !btn) return;
  var k0 = 0;
  R.newPhotos = function(k){
    k0 += k;
    say.innerHTML = esc(R.fill(k0 === 1 ? W.new_photo : W.new_photos, {k: k0})) + ' <button class="btn small main" id="showNew" type="button">' + esc(W.show_new) + '</button>';
    $('showNew').onclick = function(){ $('showNew').disabled = true; R.flush().then(function(){ location.reload(); }); };
  };
  btn.onclick = function(){
    if (window.open_new_kit_box && !R.data.photosAway) { window.open_new_kit_box({mode: 'add', kit: R.kit, onDone: function(j){ say.textContent = (j && j.words) || ''; return false; }}); return; }
    say.textContent = W.opening_photos;
    R.post('/reel-open', {kit: R.kit, what: 'photos'}).then(function(res){
      say.textContent = (res.j && res.j.words) || W.cant_open_photos;
    }).catch(function(){ say.textContent = W.cant_open_photos; });
  };
  var stick = $('reelStick');
  function shadow(){ if (stick) stick.classList.toggle('stuck', stick.getBoundingClientRect().top <= 1 && $('allBox').open); }
  window.addEventListener('scroll', shadow, {passive: true}); window.addEventListener('resize', shadow);
})();
"""

SONG_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc;
  var songs = [], seen = null, song = null;
  var others = [];
  var sel = $('songSel'), play = $('songPlay'), rm = $('songRm'), audio = $('songAudio');
  R.song = function(){ return song; };
  var tbtn = $('songTrim'), tbox = $('trimBox'), cvs = $('trimCanvas'), wave = $('trimWave'), taud = $('trimAudio');
  var T = {len: 0, peaks: [], a: 0, b: 0, sid: null, drag: null, stopAt: null};
  function mmss(t){ t = Math.max(0, t); var m = Math.floor(t / 60), s = t - m * 60; return m + ':' + (s < 10 ? '0' : '') + s.toFixed(1); }
  function trimOf(id){ var x = songs.filter(function(s){ return s.id === id; })[0]; return x && x.trim ? x.trim : null; }
  R.trimOf = trimOf;
  function tdraw(){
    var r = wave.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    cvs.width = Math.max(1, Math.round(r.width * dpr)); cvs.height = Math.max(1, Math.round(r.height * dpr));
    var c = cvs.getContext('2d'), n = T.peaks.length, w = cvs.width / Math.max(1, n), h = cvs.height;
    c.clearRect(0, 0, cvs.width, h); c.fillStyle = '#1F2430';
    for (var i = 0; i < n; i++) { var bh = Math.max(1, T.peaks[i] * (h - 8)); c.fillRect(i * w, (h - bh) / 2, Math.max(1, w - (w > 2 ? 1 : 0)), bh); }
    tplace();
  }
  function pct(t){ return T.len ? (100 * t / T.len) : 0; }
  function tplace(){
    $('thA').style.left = pct(T.a) + '%'; $('thB').style.left = pct(T.b) + '%';
    $('trimOutL').style.width = pct(T.a) + '%'; $('trimOutR').style.width = (100 - pct(T.b)) + '%';
    $('trimTimes').textContent = R.fill(W.trim_times, {a: mmss(T.a), b: mmss(T.b), len: mmss(T.b - T.a)});
  }
  function tstop(){ try { taud.pause(); } catch (e) {} T.stopAt = null; $('trimHead').hidden = true; $('trimHearA').textContent = W.trim_hear_a; $('trimHearB').textContent = W.trim_hear_b; }
  function thear(from, btn, label){
    if (!taud.paused && T.stopAt !== null) { tstop(); return; }
    var u = '/reel-song?' + R.q + '&id=' + encodeURIComponent(T.sid) + '&whole=1';
    if (taud.getAttribute('src') !== u) taud.setAttribute('src', u);
    T.stopAt = T.b;
    var go = function(){ try { taud.currentTime = from; } catch (e) {} taud.play().then(function(){ btn.textContent = W.trim_stop; }).catch(function(){}); };
    if (taud.readyState >= 1) go(); else { taud.addEventListener('loadedmetadata', function f(){ taud.removeEventListener('loadedmetadata', f); go(); }); taud.load(); }
  }
  taud.addEventListener('timeupdate', function(){
    if (T.stopAt === null) return;
    $('trimHead').hidden = false; $('trimHead').style.left = pct(taud.currentTime) + '%';
    if (taud.currentTime >= T.stopAt) tstop();
  });
  taud.addEventListener('ended', tstop);
  $('trimHearA').onclick = function(){ thear(T.a, $('trimHearA')); };
  $('trimHearB').onclick = function(){ thear(Math.max(T.a, T.b - 4), $('trimHearB')); };
  function tAt(x){ var r = wave.getBoundingClientRect(); return Math.max(0, Math.min(T.len, (x - r.left) / Math.max(1, r.width) * T.len)); }
  function tset(which, t){
    if (which === 'a') T.a = Math.max(0, Math.min(t, T.b - 1)); else T.b = Math.min(T.len, Math.max(t, T.a + 1));
    T.a = Math.round(T.a * 10) / 10; T.b = Math.round(T.b * 10) / 10; tplace();
  }
  ['thA', 'thB'].forEach(function(id){
    var h = $(id), which = id === 'thA' ? 'a' : 'b';
    h.addEventListener('pointerdown', function(e){ e.preventDefault(); e.stopPropagation(); T.drag = which; tstop(); try { h.setPointerCapture(e.pointerId); } catch (x) {} });
    h.addEventListener('pointermove', function(e){ if (T.drag === which) tset(which, tAt(e.clientX)); });
    h.addEventListener('pointerup', function(){ T.drag = null; });
    h.addEventListener('keydown', function(e){
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); tset(which, (which === 'a' ? T.a : T.b) + (e.key === 'ArrowLeft' ? -0.1 : 0.1) * (e.shiftKey ? 10 : 1)); }
    });
  });
  wave.addEventListener('pointerdown', function(e){
    if (e.target.classList.contains('th') || !T.len) return;
    var t = tAt(e.clientX); tstop(); tset(Math.abs(t - T.a) <= Math.abs(t - T.b) ? 'a' : 'b', t);
  });
  window.addEventListener('resize', function(){ if (!tbox.hidden) tdraw(); });
  function topen(){
    if (!song) return;
    T.sid = song; tbox.hidden = false; $('trimTimes').textContent = W.trim_reading; T.peaks = []; T.len = 0; tdraw();
    fetch('/reel-song-wave?' + R.q + '&id=' + encodeURIComponent(song), {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (!j || !j.ok) { $('trimTimes').textContent = (j && j.words) || W.didnt_work; return; }
      T.len = j.length; T.peaks = j.peaks || [];
      T.a = j.trim ? j.trim.from : 0; T.b = j.trim ? j.trim.to : j.length;
      tdraw();
    }).catch(function(){ $('trimTimes').textContent = W.no_server_short; });
  }
  function tclose(){ tstop(); tbox.hidden = true; }
  tbtn.onclick = function(){ if (tbox.hidden) topen(); else tclose(); };
  $('trimCancel').onclick = tclose;
  function tsend(body){
    $('trimSave').disabled = true;
    R.post('/reel-song-trim', body).then(function(res){
      var j = res.j || {}; $('trimSave').disabled = false;
      $('waiting').textContent = j.words || W.didnt_work;
      if (Array.isArray(j.songs)) take(j.songs, true);
      if (j.ok) { tclose(); stopSong(); audio.removeAttribute('src'); if (R.changed) R.changed(); if (R.pvAgain) R.pvAgain(); }
    }).catch(function(){ $('trimSave').disabled = false; $('waiting').textContent = W.no_server_short; });
  }
  $('trimSave').onclick = function(){ tsend({kit: R.kit, song: T.sid, from: T.a, to: T.b}); };
  $('trimWhole').onclick = function(){ tsend({kit: R.kit, song: T.sid, whole: true}); };
  R.songName = function(){ var s = songs.filter(function(x){ return x.id === song; })[0]; return s ? s.name : ''; };
  R.songs = function(){ return songs.slice(); };
  R.setSong = function(id){ song = id; before(); stopSong(); renderSongs(); R.save(); if (R.changed) R.changed(); };
  function renderSongs(){
    var keep = sel.value;
    sel.innerHTML = (song === null ? '<option value="__" selected disabled>' + esc(W.song_choose) + '</option>' : '') +
      songs.map(function(s){ return '<option value="' + esc(s.id) + '">' + esc(s.name) + (s.kind === 'video' ? esc(W.song_rec_tag) : '') + (s.trim ? esc(W.trim_tag) : '') + '</option>'; }).join('') +
      '<option value="">' + esc(W.song_none) + '</option>' +
      (others.length ? '<optgroup label="' + esc(W.song_others) + '">' + others.map(function(o){ return '<option value="' + esc(o.id) + '">' + esc(o.name) + (o.kind === 'video' ? esc(W.song_rec_tag) : '') + ' · ' + esc(o.from) + '</option>'; }).join('') + '</optgroup>' : '');
    if (song !== null) sel.value = song; else if (keep === '__' || !keep) sel.value = '__';
    play.hidden = !song; rm.hidden = !song; tbtn.hidden = !song;
    $('songRen').hidden = !song; if (!song) $('renRow').hidden = true;
    if (!song || (T.sid && T.sid !== song)) tclose();
    if (!song) stopSong();
    $('step3').classList.toggle('done', song !== null);
  }
  function stopSong(){ try { audio.pause(); } catch (e) {} play.textContent = W.listen; }
  var early = null;
  function before(){ if (!R.state()) early = {v: song}; }
  sel.onchange = function(){
    if (sel.value === '__') return;
    if (/^x[0-9a-f]{12}$/.test(sel.value)) {
      var want = sel.value; sel.disabled = true; $('waiting').textContent = W.song_bringing;
      R.post('/reel-song-bring', {kit: R.kit, song: want}).then(function(res){
        var j = res.j || {}; sel.disabled = false; $('waiting').textContent = j.words || W.didnt_work;
        if (Array.isArray(j.others)) others = j.others;
        if (Array.isArray(j.songs)) take(j.songs, true);
        if (j.ok && j.id) { song = j.id; stopSong(); renderSongs(); R.save(); if (R.changed) R.changed(); } else renderSongs();
      }).catch(function(){ sel.disabled = false; $('waiting').textContent = W.no_server_short; renderSongs(); });
      return;
    }
    song = sel.value; before(); stopSong(); renderSongs(); R.save(); if (R.changed) R.changed();
  };
  play.onclick = function(){
    if (!song) return;
    if (!audio.paused) { stopSong(); return; }
    var tr = trimOf(song), u = '/reel-song?' + R.q + '&id=' + encodeURIComponent(song) + (tr ? '&cut=' + tr[0] + '-' + tr[1] : '');
    if (audio.getAttribute('src') !== u) audio.setAttribute('src', u);
    audio.play().then(function(){ play.textContent = W.stop; }).catch(function(){});
  };
  audio.addEventListener('ended', function(){ play.textContent = W.listen; });
  audio.addEventListener('pause', function(){ play.textContent = W.listen; });
  rm.onclick = function(){
    if (!song) return;
    var sid = song; rm.disabled = true; stopSong();
    R.post('/reel-song-remove', {kit: R.kit, song: sid}).then(function(res){
      var j = res.j || {}; rm.disabled = false;
      if (Array.isArray(j.songs)) take(j.songs, true);
      if (j.ok && song === sid) song = null;
      renderSongs(); if (R.changed) R.changed();
      if (!j.ok) { $('waiting').textContent = j.words || W.didnt_work; return; }
      $('waiting').innerHTML = esc(j.words) + ' <button class="linkbtn" id="songUndo" type="button">' + esc(W.song_undo) + '</button>';
      $('songUndo').onclick = function(){
        R.post('/reel-song-list', {kit: R.kit, song: sid, show: true}).then(function(r2){
          var k = r2.j || {}; $('waiting').textContent = k.words || W.didnt_work;
          if (Array.isArray(k.songs)) take(k.songs, true);
          if (k.ok) { song = sid; renderSongs(); R.save(); if (R.changed) R.changed(); }
        }).catch(function(){ $('waiting').textContent = W.no_server_short; });
      };
      if (j.ok) R.followNow();
    }).catch(function(){ rm.disabled = false; $('waiting').textContent = W.no_server_short; });
  };
  $('songRen').onclick = function(){
    if (!song) return;
    var x = songs.filter(function(s){ return s.id === song; })[0];
    $('renName').value = x ? x.name : ''; $('renRow').hidden = false; $('renName').focus(); $('renName').select();
  };
  $('renCancel').onclick = function(){ $('renRow').hidden = true; };
  function renSave(){
    var sid = song; if (!sid) return;
    R.post('/reel-song-list', {kit: R.kit, song: sid, name: $('renName').value}).then(function(res){
      var j = res.j || {}; $('waiting').textContent = j.words || W.didnt_work;
      if (Array.isArray(j.songs)) take(j.songs, true);
      if (j.ok) { $('renRow').hidden = true; renderSongs(); if (R.changed) R.changed(); }
    }).catch(function(){ $('waiting').textContent = W.no_server_short; });
  }
  $('renSave').onclick = renSave;
  $('renName').addEventListener('keydown', function(e){ if (e.key === 'Enter') { e.preventDefault(); renSave(); } else if (e.key === 'Escape') $('renRow').hidden = true; });
  function take(list, quiet){
    var fresh = seen && !quiet ? list.filter(function(s){ return !seen[s.id]; }) : [];
    songs = list; seen = {}; list.forEach(function(s){ seen[s.id] = true; });
    if (fresh.length) { song = fresh[0].id; R.save(); $('waiting').textContent = R.fill(W.got_it, {name: fresh[0].name}); }
    if (song && !songs.some(function(s){ return s.id === song; })) song = null;
    renderSongs(); if (R.changed) R.changed();
  }
  function loadSongs(){
    return fetch('/reel-songs?' + R.q, {cache: 'no-store'}).then(function(r){ return r.json(); })
      .then(function(j){ if (j && j.ok && Array.isArray(j.others)) others = j.others; if (j && j.ok && Array.isArray(j.songs)) take(j.songs); }).catch(function(){});
  }
  setTimeout(loadSongs, 300);
  $('addMusic').onclick = function(){
    $('waiting').textContent = W.opening_music;
    R.post('/reel-open', {kit: R.kit, what: 'music'}).then(function(res){
      $('waiting').textContent = (res.j && res.j.words) || W.cant_open;
      loadSongs();
    }).catch(function(){ $('waiting').textContent = W.cant_open; });
  };
  setInterval(function(){ if (!document.hidden && R.state()) loadSongs(); }, R.data.songEvery);
  R.part({
    fields: function(){ return {song: song}; },
    adopt: function(st, first){
      var sv = st.saved || {};
      song = (sv.song === undefined || sv.song === null) ? null : sv.song;
      if (first) seen = null;
      take(st.songs || []);
      if (first && early) {
        var v = early.v; early = null;
        if (v === '' || songs.some(function(x){ return x.id === v; })) { song = v; renderSongs(); R.save(); if (R.changed) R.changed(); }
      }
    }
  });
})();
"""

VIBE_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, $ = R.$, vibe = R.data.defaultVibe;
  var cards = document.querySelectorAll('#vibes .opt');
  R.vibe = function(){ return vibe; };
  function renderVibes(){
    cards.forEach(function(b){ b.classList.toggle('on', b.dataset.vibe === vibe); });
    $('step4').classList.add('done');
  }
  var early = null;
  cards.forEach(function(b){ b.onclick = function(){ vibe = b.dataset.vibe; if (!R.state()) early = vibe; renderVibes(); R.save(); if (R.changed) R.changed(); }; });
  R.setVibe = function(v){ if (R.data.vibes.indexOf(v) < 0) return; vibe = v; if (!R.state()) early = vibe; renderVibes(); R.save(); if (R.changed) R.changed(); };
  R.part({
    fields: function(){ return {vibe: vibe}; },
    adopt: function(st, first){ var sv = st.saved || {}; vibe = sv.vibe || R.data.defaultVibe;
      if (first && early) { vibe = early; early = null; renderVibes(); R.save(); if (R.changed) R.changed(); return; }
      renderVibes(); }
  });
  renderVibes();
})();
"""

FOOTAGE_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc, fill = R.fill, D = R.data;
  var inorder = false, footage = null, style = 'first', sel = {}, ask = '', feel = '', moments = [], vids = [], short = '', vsig = null;
  var STYLE_PICK = {first: {max: D.styleMax.first, say: W.pick_first}, reveal: {max: D.styleMax.reveal, say: W.pick_reveal},
    backforth: {max: D.styleMax.backforth, say: W.pick_backforth}, bookends: {max: D.styleMax.bookends, say: W.pick_bookends},
    broll: {max: D.styleMax.broll, say: W.pick_broll}};
  var STYLE_WORDS = {first: W.style_first_b, reveal: W.style_reveal_b, backforth: W.style_backforth_b, bookends: W.style_bookends_b, broll: W.kind_broll_b};
  var PICK_AT = /^Your pick at /;
  function mmss(t){ t = Math.max(0, t); var m = Math.floor(t / 60), s = t - m * 60; return m + ':' + (s < 10 ? '0' : '') + (s % 1 ? s.toFixed(1) : Math.round(s)); }
  function fmt2(t){ t = Math.max(0, t); var m = Math.floor(t / 60), s = t - m * 60; return m + ':' + (s < 10 ? '0' : '') + s.toFixed(1); }
  function tenth(t){ return Math.round(t * 10) / 10; }
  function videoUrl(key){ return '/reel-video?' + R.q + '&key=' + encodeURIComponent(key); }
  function stripUrl(key, n){ return '/reel-strip?' + R.q + '&key=' + encodeURIComponent(key) + '&n=' + n; }
  function stillUrl(id){ return '/reel-moment-still?' + R.q + '&id=' + encodeURIComponent(id); }
  function summary(){ if (R.changed) R.changed(); }
  R.footage = function(){ return footage; };

  function setFootage(v){
    footage = v;
    $('btsBox').hidden = v !== true;
    $('stepStyle').hidden = v !== true || R.kindHides('stepStyle');
    $('step0').classList.toggle('done', v === true && vids.length > 0);
    R.setFootage(v);
    renderStyles();
  }
  $('addFootage').onclick = function(){
    $('footWaiting').textContent = W.opening_footage;
    R.post('/reel-open', {kit: R.kit, what: 'footage'}).then(function(res){
      $('footWaiting').textContent = (res.j && res.j.words) || W.cant_open;
      loadFootage();
    }).catch(function(){ $('footWaiting').textContent = W.cant_open; });
  };

  function pasteLine(){
    if (W.sim_broll_line && R.kind === 'broll') {
      var rn = R.reels ? R.reels.name() : '';
      $('pasteWords').textContent = fill(W.sim_broll_line, {short: short}) + (rn ? fill(W.direct_reel, {name: rn}) : '') + (ask || feel ? W.sim_broll_note : ''); R.directLine = pasteLine;
      return;
    }
    var nm = (R.data.single && R.reels) ? R.reels.name() : '';
    $('pasteWords').textContent = fill(W.paste_for, {short: short}) + (nm ? fill(W.direct_reel, {name: nm}) : '') + (ask || feel ? W.paste_notes : '');
  }
  $('askIn').oninput = function(){ ask = $('askIn').value.trim(); pasteLine(); R.save(); };
  var feelOwnOpen = false;
  function showFeel(){
    var own = feelOwnOpen || (feel && D.feels.indexOf(feel) < 0);
    document.querySelectorAll('#feelRow button').forEach(function(b){ b.classList.toggle('on', b.dataset.f === 'own' ? !!own : b.dataset.f === feel); });
    $('feelOwn').hidden = !own;
    if (own && D.feels.indexOf(feel) < 0 && document.activeElement !== $('feelOwn')) $('feelOwn').value = feel;
  }
  document.querySelectorAll('#feelRow button').forEach(function(b){ b.onclick = function(){
    if (b.dataset.f === 'own') {
      feelOwnOpen = !(feelOwnOpen || (feel && D.feels.indexOf(feel) < 0));
      feel = feelOwnOpen ? $('feelOwn').value.trim() : '';
      showFeel(); if (feelOwnOpen) $('feelOwn').focus();
    } else { feelOwnOpen = false; feel = feel === b.dataset.f ? '' : b.dataset.f; showFeel(); }
    pasteLine(); R.save();
  }; });
  $('feelOwn').oninput = function(){ feel = $('feelOwn').value.trim(); pasteLine(); R.save(); };
  function copyOf(span, btn){
    var t = span.textContent, ok = false;
    try {
      var r = document.createRange(); r.selectNodeContents(span);
      var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
      ok = document.execCommand('copy');
      s.removeAllRanges();
    } catch (e) { ok = false; }
    if (!ok && navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).catch(function(){});
    btn.textContent = W.copied; setTimeout(function(){ btn.textContent = W.copy; }, 1600);
  }
  $('copyLine').onclick = function(){ copyOf($('pasteWords'), $('copyLine')); };
  $('descCopy').onclick = function(){ copyOf($('descWords'), $('descCopy')); };

  var SETTLED = {ready: 1, failed: 1, lowspace: 1, pc: 1, hevc_pc: 1};
  function pic(v){ var st = v.strip || []; return st.length ? '<img src="' + esc(stripUrl(v.key, st[Math.floor(st.length / 3)].n)) + '" alt="">' : '<img alt="">'; }
  function vidState(v){
    if (v.preview === 'coming') return esc(W.coming_small);
    if (v.preview === 'ready') return esc(W.vid_ready);
    if (SETTLED[v.preview]) return esc(W.vid_added);
    return '<span class="spin"></span> ' + esc(W.vid_getting_it);
  }
  function renderVideos(){
    var box = $('vlist'), was = box.querySelector('details');
    var busy = vids.filter(function(v){ return !SETTLED[v.preview]; }).length;
    var tot = vids.reduce(function(a, v){ return a + (v.length || 0); }, 0);
    box.innerHTML = !vids.length ? '' : '<details class="vdrop"' + (was && was.open ? ' open' : '') + '><summary><span class="vthumbs">' + vids.slice(0, 4).map(pic).join('') +
      '</span><span><b>' + esc(fill(vids.length === 1 ? W.vids_one : W.vids_n, {n: vids.length})) + '</b><small>' + esc(fill(W.vids_total, {total: mmss(tot)})) +
      (busy ? esc(fill(W.vids_getting, {n: busy})).replace(' · ', ' · <span class="spin"></span> ') : esc(W.vids_ready)) + '</small></span><span class="car">&#9662;</span></summary>' +
      vids.map(function(v){
        return '<div class="vid vcard">' + pic(v) + '<span><b>' + esc(v.name) + '</b><small>' + esc(mmss(v.length) + ' · ' + fill(W.mb, {n: v.mb})) + ' · ' + vidState(v) + '</small></span></div>';
      }).join('') + '</details>';
    $('step0').classList.toggle('done', footage === true && vids.length > 0);
    var total = vids.reduce(function(a, v){ return a + v.length; }, 0);
    var w = W.insight_words;
    if (total > 0) {
      var est = total <= 180 ? W.est_1 : total <= 600 ? W.est_2 : total <= 1500 ? W.est_3 : W.est_4;
      w = fill(W.insight_added, {total: mmss(total), est: est}) + (total > 900 ? W.insight_trim : '');
    }
    $('insightWords').textContent = w;
    edTabs();
  }

  var undoT = null;
  function changeMoment(m, change){
    var body = {kit: R.kit, do: 'update', id: m.id}, sent = performance.now();
    for (var k in change) body[k] = change[k];
    return R.post('/reel-moment', body).then(function(res){
      var r = res.j || {};
      if (!r.ok) { if (r.words) $('edSay').textContent = r.words; edRender(); return; }
      takeMoments(r.moments, sent);
    }).catch(function(){ edRender(); });
  }
  function removeMoment(m){
    var at = -1, sent = performance.now(); moments.forEach(function(x, i){ if (x.id === m.id) at = i; });
    R.post('/reel-moment', {kit: R.kit, do: 'remove', id: m.id}).then(function(res){
      var r = res.j || {};
      if (!r.ok) return;
      takeMoments(r.moments, sent);
      var box = $('undoNote');
      box.innerHTML = '<div class="undo-note">' + esc(fill(W.removed, {label: m.label || W.that_moment})) + '<button type="button">' + esc(W.undo_b) + '</button></div>';
      box.querySelector('button').onclick = function(){
        var sent2 = performance.now();
        R.post('/reel-moment', {kit: R.kit, do: 'restore', id: m.id, at: Math.max(0, at)}).then(function(r2){
          if (r2.j && r2.j.ok) takeMoments(r2.j.moments, sent2);
        }).catch(function(){});
        box.innerHTML = '';
      };
      clearTimeout(undoT); undoT = setTimeout(function(){ box.innerHTML = ''; }, D.undoNote);
    }).catch(function(){});
  }
  function merge(list){
    var keep = {}; moments.forEach(function(m){ keep[m.id] = m.keep; });
    return (list || []).map(function(m){ var c = {}; for (var k in m) c[k] = m[k]; if (keep[m.id] !== undefined) c.keep = keep[m.id]; return c; });
  }
  var changedAt = -1;
  function mine(){ changedAt = performance.now(); }
  function stale(asked){ return typeof asked === 'number' && asked < changedAt; }
  var takenSent = -1;
  function newest(sent){ if (typeof sent !== 'number') return true; if (sent < takenSent) return false; takenSent = sent; return true; }
  function takeMoments(list, sent){ if (!newest(sent)) return false; mine(); moments = merge(list); renderMoments(); summary(); R.save(); return true; }
  function sig(list){ return JSON.stringify((list || []).map(function(m){ return [m.id, m.key, m.start, m.end, m.label, m.photo, m.named]; })); }
  function fromServer(list, asked){
    if (stale(asked)) return;
    if (!Array.isArray(list) || sig(list) === sig(moments)) return;
    moments = merge(list); renderMoments(); summary();
  }

  function defaultSel(st){
    var ok = moments.filter(function(m){ return m.keep !== false; }), pool = ok.length ? ok : moments;
    if (st === 'first') return pool.slice(0, 1).map(function(m){ return m.id; });
    if (st === 'bookends') return (pool.length > 1 ? [pool[0], pool[pool.length - 1]] : pool.slice(0, 1)).map(function(m){ return m.id; });
    if (st === 'reveal') return moments.filter(function(m){ return m.photo; }).slice(0, 2).map(function(m){ return m.id; });
    if (st === 'broll') return pool.slice(0, 4).map(function(m){ return m.id; });
    return pool.slice(0, 2).map(function(m){ return m.id; });
  }
  function chosen(){
    var ids = Array.isArray(sel[style]) ? sel[style] : defaultSel(style);
    if (inorder) return ids.filter(function(x, i){ return ids.indexOf(x) === i && moments.some(function(m){ return m.id === x; }); });
    return moments.filter(function(m){ return ids.indexOf(m.id) >= 0; }).map(function(m){ return m.id; });
  }
  R.chosen = chosen;
  function toggleClip(m){
    var rule = STYLE_PICK[style] || STYLE_PICK.first, ids = chosen();
    if (ids.indexOf(m.id) >= 0) ids = ids.filter(function(x){ return x !== m.id; });
    else if (rule.max === 1) ids = [m.id];
    else if (ids.length >= rule.max) { $('momentsSay').textContent = fill(W.style_full, {max: rule.max}); return; }
    else ids = ids.concat(m.id);
    sel[style] = ids;
    renderMoments(); R.save(); summary();
  }
  function renderMoments(){ edTabs(); }

  var ED = {v: null, w0: 0, w1: 1, inT: null, outT: null, added: false, edit: null, drag: null, stopAt: null, zoom: false, srcKey: null};
  var MAXC = D.addMax, ZOOM_OVER = D.zoomOver, ZOOM_W = D.zoomWindow, TAP = D.tapPx;
  function edT(){ return $('edVid').currentTime || 0; }
  function vidLen(){ return ED.v ? (ED.v.length || 0) : 0; }
  function edPic(v){ return pic(v); }
  function clipsOf(v){ return moments.filter(function(m){ return v && m.key === v.key; }); }
  function edInfo(v){
    var n = clipsOf(v).length;
    return mmss(v.length) + (v.preview === 'ready' ? (n ? fill(n === 1 ? W.ed_clip : W.ed_clips, {n: n}) : '') : W.ed_getting_ready);
  }
  function edTabs(){
    var ready = vids.filter(function(v){ return v.preview === 'ready'; }), menu = $('edTabs');
    menu.innerHTML = vids.map(function(v){
      return '<button type="button" role="option" data-ek="' + esc(v.key) + '" class="' + (ED.v && ED.v.key === v.key ? 'on' : '') + '">' + edPic(v) +
        '<span><b>' + esc(v.name) + '</b><small>' + esc(edInfo(v)) + '</small></span></button>';
    }).join('');
    menu.querySelectorAll('[data-ek]').forEach(function(b){ b.onclick = function(){
      var v = vids.filter(function(x){ return x.key === b.dataset.ek; })[0];
      menu.hidden = true; $('vpBtn').setAttribute('aria-expanded', 'false');
      if (v) edLoad(v);
    }; });
    if (!ED.v || !vids.some(function(v){ return v.key === ED.v.key; })) {
      var mineV = vids.filter(function(v){ try { return clipsOf(v).length > 0 && ['ready', 'making', 'waiting', 'ask'].indexOf(v.preview) >= 0; } catch (e) { return false; } });
      if (mineV[0]) { if (mineV[0].preview === 'ready') { edLoad(mineV[0]); return; } ED.v = mineV[0]; edWaiting(); }
      else if (ready[0]) { edLoad(ready[0]); return; }
      else { ED.v = vids[0] || null; edWaiting(); }
    } else {
      var fresh = vids.filter(function(v){ return v.key === ED.v.key; })[0];
      if (fresh && fresh.preview === 'ready' && ED.v.preview !== 'ready') { edLoad(fresh); return; }
      ED.v = fresh;
    }
    var v = ED.v;
    $('vpBtn').innerHTML = v ? edPic(v) + '<span><b>' + esc(v.name) + '</b><small>' + esc(edInfo(v) + (vids.length > 1 ? fill(W.ed_videos, {n: vids.length}) : '')) + '</small></span><span class="car">' + (vids.length > 1 ? '&#9662;' : '') + '</span>'
      : vsig === null ? '<span></span><span></span><span></span>'
      : '<span></span><span><b>' + esc(W.ed_none_b) + '</b><small>' + esc(W.ed_none_s) + '</small></span><span></span>';
    edRender();
  }
  $('vpBtn').onclick = function(){ if (vids.length < 2) return; var m = $('edTabs'); m.hidden = !m.hidden; $('vpBtn').setAttribute('aria-expanded', String(!m.hidden)); };
  document.addEventListener('click', function(e){ if (!e.target.closest('.vpick')) { $('edTabs').hidden = true; $('vpBtn').setAttribute('aria-expanded', 'false'); } });
  function edWaiting(){
    var w = $('edWait'), v = ED.v || vids[0]; w.hidden = false;
    w.textContent = !v ? W.ed_wait : (v.words && (v.preview === 'pc' || v.preview === 'hevc_pc' || v.preview === 'coming')) ? v.words
      : v.preview === 'lowspace' ? W.vid_lowspace : v.preview === 'failed' ? W.vid_failed : fill(W.vid_getting, {name: v.name});
  }
  function newestOwn(v){
    var own = clipsOf(v).filter(function(m){ return m.by === 'you'; });
    return own.length ? own[own.length - 1] : null;
  }
  function edLoad(v){
    ED.v = v; ED.inT = ED.outT = null; ED.added = false; ED.zoom = false; ED.w0 = 0; ED.w1 = Math.max(1, v.length || 1); ED.stopAt = null;
    var vid = $('edVid');
    if (v.preview !== 'ready') { edWaiting(); edTabs(); return; }
    $('edWait').hidden = true;
    if (ED.srcKey !== v.key) { ED.srcKey = v.key; vid.src = videoUrl(v.key); }
    var last = newestOwn(v);
    if (last) { ED.inT = last.start; ED.outT = last.end; ED.added = last.id; }
    edTabs();
  }
  function edThumbs(){
    var box = $('edThumbs'), v = ED.v; if (!v || !v.strip || !v.strip.length) { box.innerHTML = ''; return; }
    var w = $('edTl').clientWidth || 800, n = Math.max(6, Math.floor(w / 46)), span = ED.w1 - ED.w0, h = '';
    for (var i = 0; i < n; i++) {
      var t = ED.w0 + (i + .5) * span / n, best = v.strip[0];
      v.strip.forEach(function(s){ if (Math.abs(s.t - t) < Math.abs(best.t - t)) best = s; });
      h += '<img src="' + esc(stripUrl(v.key, best.n)) + '" style="left:' + (i * 100 / n) + '%;width:' + (100 / n + .2) + '%" alt="">';
    }
    box.innerHTML = h;
  }
  function edX(t){ return (t - ED.w0) / (ED.w1 - ED.w0) * 100; }
  function edRender(){
    var v = ED.v; edThumbs();
    var marks = $('edMarks');
    if (!v) { marks.innerHTML = ''; $('edRuler').innerHTML = ''; $('edWin').textContent = ''; edCutUi(); edSelUi(); edClips(); return; }
    if (ED.added && ED.added !== true && !moments.some(function(m){ return m.id === ED.added; })) { ED.inT = ED.outT = null; ED.added = false; }
    var ids = chosen();
    marks.innerHTML = clipsOf(v).filter(function(m){ return m.end > ED.w0 && m.start < ED.w1; }).map(function(m){
      var k = ids.indexOf(m.id), edit = ED.edit === m.id;
      return '<div class="tm ' + (k >= 0 ? 'sel' : '') + ' ' + (edit ? 'edit' : '') + '" data-mid="' + esc(m.id) + '" style="left:' + edX(m.start) + '%;width:' + Math.max(.6, edX(m.end) - edX(m.start)) + '%">' +
        (k >= 0 ? '<i>' + (k + 1) + '</i>' : '') + (edit ? '<span class="hl"></span><span class="hr"></span>' : '') + '</div>';
    }).join('') + (ED.inT != null ? '<div class="tcut ' + (ED.outT != null ? 'set' : 'live') + '" id="edCut"><span class="cl"></span><span class="cr"></span><b></b></div>' : '');
    var span = ED.w1 - ED.w0, steps = [1, 2, 5, 10, 15, 30, 60, 120, 300], step = steps.filter(function(x){ return span / x <= 9; })[0] || 600, minor = step / 5, h = '';
    for (var t = Math.ceil(ED.w0 / minor) * minor; t <= ED.w1 + 1e-6; t = Math.round((t + minor) * 1000) / 1000) {
      var major = Math.abs(t / step - Math.round(t / step)) < 1e-6, x = edX(t);
      if (x > 97) continue;
      h += major ? '<span style="left:' + x + '%">' + esc(mmss(t)) + '</span>' : '<i style="left:' + x + '%"></i>';
    }
    $('edRuler').innerHTML = h;
    $('edWin').textContent = ED.zoom ? fill(W.ed_zoomed, {video: v.name, a: mmss(ED.w0), b: mmss(ED.w1)}) : fill(W.ed_win, {video: v.name, length: mmss(v.length)});
    $('edZoom').textContent = ED.zoom ? W.ed_whole : W.ed_zoom;
    edHead(); edCutUi(); edSelUi(); edClips();
  }
  function edHead(){
    $('edPh').style.left = Math.max(0, Math.min(100, edX(edT()))) + '%';
    $('edTime').textContent = fmt2(edT()) + (ED.v ? ' / ' + mmss(ED.v.length) : '');
    edCutDraw();
  }
  function edCutEnd(){ return ED.outT != null ? ED.outT : Math.max(ED.inT, Math.min(edT(), ED.inT + MAXC, vidLen() || 1e9)); }
  function edCutDraw(){
    var el = $('edCut'); if (!el || ED.inT == null) return;
    if (ED.outT == null && edT() >= ED.inT + MAXC) { ED.outT = ED.inT + MAXC; $('edVid').pause(); edRender(); $('edSay').textContent = W.ed_fifteen; return; }
    var a = ED.inT, b = edCutEnd();
    el.style.left = edX(a) + '%'; el.style.width = Math.max(0, edX(b) - edX(a)) + '%';
    el.querySelector('b').textContent = ED.added ? W.ed_added : (b - a).toFixed(1) + ' s'; el.classList.toggle('added', !!ED.added);
    el.classList.toggle('tiny', edX(b) - edX(a) < 4); $('edAdd').disabled = !!ED.added || b - a < 1;
    if (ED.outT == null) $('edSay').innerHTML = b - a < 0.05 ? W.ed_started_html : fill(W.ed_sofar_html, {secs: (b - a).toFixed(1)});
  }
  function edCutUi(){
    var can = !!ED.v && ED.v.preview === 'ready';
    $('edIn').disabled = $('edOut').disabled = !can;
    $('edAdd').disabled = ED.inT == null || (ED.outT == null && edCutEnd() - ED.inT < 1); $('edClear').hidden = ED.inT == null;
    $('edIn').classList.toggle('rec', ED.inT != null && ED.outT == null);
    $('edAdd').textContent = ED.added ? W.ed_added : W.ed_add;
    if (ED.added && ED.inT != null) { $('edAdd').disabled = true; $('edSay').innerHTML = W.ed_added_html; edCutDraw(); return; }
    if (ED.inT != null && ED.outT == null) { edCutDraw(); return; }
    if (ED.inT != null) { $('edSay').innerHTML = fill(W.ed_set_html, {a: fmt2(ED.inT), b: fmt2(ED.outT), secs: (ED.outT - ED.inT).toFixed(1)}); edCutDraw(); return; }
    $('edSay').textContent = W.ed_find;
  }
  function edSelUi(){
    var box = $('edSel'), m = moments.filter(function(x){ return x.id === ED.edit; })[0];
    if (!m) { box.hidden = true; return; }
    box.hidden = false;
    box.innerHTML = '<b>' + esc(m.label || W.a_moment) + '</b><small>' + esc(fill(W.edsel, {a: fmt2(m.start), b: fmt2(m.end), secs: (m.end - m.start).toFixed(1)})) + '</small>' +
      '<div class="edrow"><button class="btn small" id="edPlayClip" type="button">' + esc(W.play_clip) + '</button>' +
      (D.trimPanel && R.openTrim ? '<button class="btn small" id="edTrimClip" type="button" title="' + esc(W.trim_btn_title) + '">' + esc(W.trim_btn) + '</button>' : '') + '</div>';
    $('edPlayClip').onclick = function(){ var vid = $('edVid'); vid.currentTime = m.start; ED.stopAt = m.end; vid.play().catch(function(){}); };
    if ($('edTrimClip')) $('edTrimClip').onclick = function(){ R.openTrim(m); };
  }
  function edClips(){
    var box = $('clist'), ids = chosen(), rule = STYLE_PICK[style] || STYLE_PICK.first;
    $('momentsSay').textContent = moments.length ? rule.say : '';
    if (!moments.length) box.innerHTML = '<p class="say sm" style="margin:.2rem 0">' + esc(W.clips_empty) + '</p>';
    else box.innerHTML = moments.map(function(m){
      var k = ids.indexOf(m.id), on = k >= 0, off = style === 'reveal' && !m.photo;
      var name = PICK_AT.test(m.label || '') ? W.not_named : (m.label || W.a_moment);
      return '<div class="ci ' + (on ? 'sel' : '') + ' ' + (ED.edit === m.id ? 'edit' : '') + '" data-mid="' + esc(m.id) + '"><img src="' + esc(stillUrl(m.id)) + '" alt="">' +
        '<span>' + (m.by === 'you' ? '<span class="yours">' + esc(W.your_pick) + '</span>' : '') + '<b>' + (on ? '<span class="num" style="display:inline-grid;margin-right:5px;background:var(--coral-2)">' + (k + 1) + '</span>' : '') +
        esc(name) + '</b><small>' + esc(m.name + ' · ' + fmt2(m.start) + '–' + fmt2(m.end) + ' · ' + (m.end - m.start).toFixed(1) + ' s') + '</small></span>' +
        '<button class="cin" type="button"' + (off ? ' disabled' : '') + ' title="' + esc(on ? W.out_title : W.use_title) + '">' + esc(off ? W.no_photo : on ? W.in_reel : W.use) + '</button>' +
        '<button class="cx" type="button" title="' + esc(W.remove_clip) + '" aria-label="' + esc(W.remove_clip) + '">&times;</button></div>';
    }).join('');
    box.querySelectorAll('.ci').forEach(function(el){
      var m = moments.filter(function(x){ return x.id === el.dataset.mid; })[0];
      var img = el.querySelector('img'); img.onerror = function(){ img.removeAttribute('src'); };
      el.onclick = function(){ edGo(m); };
      el.querySelector('.cin').onclick = function(e){ e.stopPropagation(); toggleClip(m); };
      el.querySelector('.cx').onclick = function(e){
        e.stopPropagation();
        if (ED.edit === m.id) { ED.edit = null; ED.inT = ED.outT = null; ED.added = false; }
        if (ED.added === m.id) { ED.inT = ED.outT = null; ED.added = false; }
        removeMoment(m);
      };
    });
    var unnamed = moments.some(function(m){ return m.by === 'you' && (!m.label || PICK_AT.test(m.label)); });
    $('descBox').hidden = !unnamed; $('descWords').textContent = fill(W.desc_line, {short: short});
  }
  function edGo(m){
    var v = vids.filter(function(x){ return x.key === m.key; })[0]; if (!v) return;
    if (!ED.v || ED.v.key !== v.key) edLoad(v);
    ED.edit = m.id;
    if (vidLen() > ZOOM_OVER) { ED.zoom = true; ED.w0 = Math.max(0, m.start - ZOOM_W / 2); ED.w1 = Math.min(vidLen(), m.end + ZOOM_W / 2); }
    try { $('edVid').currentTime = m.start; } catch (e) {}
    edRender();
  }
  function edAt(ev){ var r = $('edTl').getBoundingClientRect(); return ED.w0 + Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width)) * (ED.w1 - ED.w0); }
  var tl = $('edTl');
  tl.addEventListener('pointerdown', function(ev){
    if (!ED.v || ED.v.preview !== 'ready') return;
    ev.preventDefault(); try { tl.setPointerCapture(ev.pointerId); } catch (e) {}
    var vid = $('edVid'), ce = ev.target.closest('#edCut .cl, #edCut .cr');
    if (ce) { vid.pause(); if (ED.outT == null) ED.outT = edCutEnd(); ED.drag = {mode: ce.classList.contains('cl') ? 'ia' : 'ib'}; return; }
    if (ev.target.closest('#edCut') && ED.outT != null) { vid.pause(); var t0 = edAt(ev); ED.drag = {mode: 'imove', off: t0 - ED.inT, len: ED.outT - ED.inT, a0: ED.inT}; return; }
    var h = ev.target.closest('.hl,.hr'), tm = ev.target.closest('.tm');
    if (h && tm) { var mh = moments.filter(function(x){ return x.id === tm.dataset.mid; })[0]; ED.drag = {mode: h.classList.contains('hl') ? 'a' : 'b', m: mh, a: mh.start, b: mh.end}; return; }
    if (tm) {
      var m = moments.filter(function(x){ return x.id === tm.dataset.mid; })[0];
      if (ED.edit === m.id) { var t1 = edAt(ev); ED.drag = {mode: 'move', m: m, a: m.start, b: m.end, off: t1 - m.start}; return; }
      ED.drag = {mode: 'scrub', tap: m, sx: ev.clientX}; vid.pause(); vid.currentTime = edAt(ev); edHead(); return;
    }
    ED.drag = {mode: 'scrub'}; vid.pause(); vid.currentTime = edAt(ev); edHead();
  });
  tl.addEventListener('pointermove', function(ev){
    var d = ED.drag; if (!d) return;
    var t = edAt(ev), vid = $('edVid'), len = vidLen();
    if (d.mode === 'scrub') { if (d.tap && Math.abs(ev.clientX - d.sx) > TAP) d.tap = null; vid.currentTime = t; edHead(); return; }
    if (d.mode === 'imove') {
      var a = tenth(Math.max(0, Math.min(len - d.len, t - d.off)));
      if (Math.abs(a - d.a0) >= 0.1) ED.added = false;
      ED.inT = a; ED.outT = tenth(a + d.len); vid.currentTime = ED.inT; edHead(); edCutUi(); return;
    }
    if (d.mode === 'ia' || d.mode === 'ib') {
      ED.added = false;
      if (d.mode === 'ia') ED.inT = tenth(Math.max(0, Math.max(ED.outT - MAXC, Math.min(t, ED.outT - 1))));
      else ED.outT = tenth(Math.min(len, Math.min(ED.inT + MAXC, Math.max(t, ED.inT + 1))));
      vid.currentTime = d.mode === 'ia' ? ED.inT : ED.outT; edHead(); edCutUi(); return;
    }
    if (d.mode === 'move') { var l = d.m.end - d.m.start; d.a = Math.max(0, Math.min(len - l, t - d.off)); d.b = d.a + l; }
    else if (d.mode === 'a') d.a = Math.max(0, Math.min(t, d.b - 1)); else d.b = Math.min(len, Math.max(t, d.a + 1));
    if (d.b - d.a > MAXC) { if (d.mode === 'a') d.a = d.b - MAXC; else d.b = d.a + MAXC; }
    var el = $('edMarks').querySelector('.tm[data-mid="' + CSS.escape(d.m.id) + '"]');
    if (el) { el.style.left = edX(d.a) + '%'; el.style.width = (edX(d.b) - edX(d.a)) + '%'; }
    vid.currentTime = d.mode === 'b' ? d.b : d.a; edHead();
    $('edSay').textContent = fill(W.ed_drag, {a: fmt2(d.a), b: fmt2(d.b), secs: (d.b - d.a).toFixed(1)});
  });
  function edUp(){
    var d = ED.drag; ED.drag = null;
    if (!d) return;
    if (d.mode === 'scrub' && d.tap) { ED.edit = d.tap.id; ED.inT = ED.outT = null; ED.added = false; $('edVid').currentTime = d.tap.start; edRender(); return; }
    if (d.mode === 'scrub' || d.mode === 'ia' || d.mode === 'ib' || d.mode === 'imove') return;
    if (d.mode === 'move' && Math.abs(d.a - d.m.start) < 0.05) { edRender(); return; }
    changeMoment(d.m, {start: tenth(d.a), end: tenth(d.b)});
  }
  tl.addEventListener('pointerup', edUp); tl.addEventListener('pointercancel', edUp);
  var vidEl = $('edVid');
  vidEl.addEventListener('timeupdate', function(){ if (ED.stopAt != null && edT() >= ED.stopAt) { vidEl.pause(); ED.stopAt = null; } edHead(); });
  vidEl.addEventListener('play', function(){ $('edPlay').innerHTML = '&#10074;&#10074;'; $('edBig').hidden = true; (function tick(){ if (vidEl.paused) return; edHead(); requestAnimationFrame(tick); })(); });
  vidEl.addEventListener('pause', function(){ $('edPlay').innerHTML = '&#9654;'; $('edBig').hidden = false; });
  function edToggle(){ if (!ED.v || ED.v.preview !== 'ready') return; ED.stopAt = null; if (vidEl.paused) vidEl.play().catch(function(){}); else vidEl.pause(); }
  $('edPlay').onclick = edToggle; $('edBig').onclick = function(e){ e.stopPropagation(); edToggle(); };
  $('edPlayer').addEventListener('click', edToggle);
  $('edBack').onclick = function(){ vidEl.currentTime = Math.max(0, edT() - 1); edHead(); };
  $('edFwd').onclick = function(){ vidEl.currentTime = Math.min(vidLen(), edT() + 1); edHead(); };
  $('edIn').onclick = function(){
    if (!ED.v || ED.v.preview !== 'ready') return;
    ED.inT = tenth(edT()); ED.outT = null; ED.edit = null; ED.stopAt = null; ED.added = false;
    if (vidLen() > ZOOM_OVER) { ED.zoom = true; ED.w0 = Math.max(0, ED.inT - 5); ED.w1 = Math.min(vidLen(), ED.w0 + ZOOM_W); }
    edRender(); vidEl.play().catch(function(){});
  };
  $('edOut').onclick = function(){
    if (!ED.v || ED.v.preview !== 'ready') return;
    var t = tenth(edT());
    if (ED.inT == null) ED.inT = Math.max(0, t - 4);
    if (t <= ED.inT + 0.9) { $('edSay').textContent = W.ed_end_after; return; }
    ED.outT = Math.min(t, ED.inT + MAXC); ED.added = false; ED.edit = null; vidEl.pause(); edRender();
  };
  $('edClear').onclick = function(){ ED.inT = ED.outT = null; ED.added = false; edRender(); };
  $('edZoom').onclick = function(){
    if (!ED.v) return;
    if (ED.zoom) { ED.zoom = false; ED.w0 = 0; ED.w1 = vidLen(); }
    else { ED.zoom = true; var c = edT(), half = Math.min(ZOOM_W / 2, vidLen() / 2); ED.w0 = Math.max(0, c - half); ED.w1 = Math.min(vidLen(), ED.w0 + 2 * half); }
    edRender();
  };
  $('edAdd').onclick = function(){
    if (!ED.v || ED.inT == null || ED.added) return;
    var end = edCutEnd(), a = ED.inT; vidEl.pause();
    if (end - a < 1) { $('edSay').textContent = W.ed_second; return; }
    $('edAdd').disabled = true; $('edSay').textContent = W.ed_adding;
    var before = {}; moments.forEach(function(m){ before[m.id] = true; });
    var sent = performance.now();
    R.post('/reel-moment', {kit: R.kit, do: 'add', video: ED.v.key, start: a, seconds: tenth(end - a)}).then(function(res){
      var r = res.j || {};
      if (!r.ok) { $('edSay').textContent = r.words || W.didnt_work; $('edAdd').disabled = false; return; }
      var fresh = newest(sent);
      if (fresh) { mine(); moments = merge(r.moments); }
      var added = fresh ? moments.filter(function(m){ return !before[m.id]; })[0] : null;
      if (added && W.sim_set) {
        if (chosen().length < D.styleMax.broll) { sel[style] = chosen().filter(function(x){ return x !== added.id; }).concat(added.id); inorder = true; }
      } else if (added && style !== 'reveal') {
        var ids = chosen(), max = (STYLE_PICK[style] || STYLE_PICK.first).max;
        sel[style] = max === 1 ? [added.id] : [added.id].concat(ids.filter(function(x){ return x !== added.id; })).slice(0, max);
      }
      ED.inT = a; ED.outT = end; ED.added = added ? added.id : true; ED.edit = null;
      renderMoments(); summary(); R.save();
    }).catch(function(){ $('edSay').textContent = W.no_server_short; $('edAdd').disabled = false; });
  };
  window.addEventListener('resize', edThumbs);
  R.clips = {video: function(key){ return vids.filter(function(x){ return x.key === key; })[0] || null; },
    videoUrl: videoUrl, stripUrl: stripUrl, mmss: mmss, stop: function(){ vidEl.pause(); },
    change: function(m, change){ changeMoment(m, change); },
    fresh: function(fn){ waiting.push(fn); loadFootage(); },
    most: D.styleMax.broll, least: 1, longest: MAXC,
    name: function(id, label){ var sent = performance.now(); return R.post('/reel-moment', {kit: R.kit, do: 'name', id: id, label: label}).then(function(res){ var r = res.j || {}; if (r.ok) takeMoments(r.moments, sent); return !!r.ok; }).catch(function(){ return false; }); },
    remove: function(id){ var sent = performance.now(), at = moments.map(function(x){ return x.id; }).indexOf(id); return R.post('/reel-moment', {kit: R.kit, do: 'remove', id: id}).then(function(res){ var r = res.j || {}; if (!r.ok) return null; takeMoments(r.moments, sent);
      return function(){ var s2 = performance.now(); return R.post('/reel-moment', {kit: R.kit, do: 'restore', id: id, at: Math.max(0, at)}).then(function(q){ if (q.j && q.j.ok) takeMoments(q.j.moments, s2); }).catch(function(){}); }; }).catch(function(){ return null; }); },
    add: function(key, start, secs){
      var before = {}, sent = performance.now(); moments.forEach(function(m){ before[m.id] = true; });
      return R.post('/reel-moment', {kit: R.kit, do: 'add', video: key, start: Math.round(start * 100) / 100, seconds: Math.round(secs * 100) / 100}).then(function(res){
        var r = res.j || {}; if (!r.ok) return {words: r.words || W.didnt_work};
        if (newest(sent)) { mine(); moments = merge(r.moments); }
        var a = moments.filter(function(m){ return !before[m.id]; })[0];
        if (!a) a = moments.filter(function(m){ return m.key === key && Math.abs(m.start - start) < 0.06 && Math.abs(m.end - m.start - secs) < 0.06; })[0];
        renderMoments(); summary(); return a ? {id: a.id} : {words: W.didnt_work};
      }).catch(function(){ return {words: W.no_server_short}; });
    }};
  R.editor = function(){ return {key: ED.v ? ED.v.key : null, w0: ED.w0, w1: ED.w1, inT: ED.inT, outT: ED.outT, added: ED.added, edit: ED.edit, zoom: ED.zoom, drag: ED.drag ? ED.drag.mode : null, t: edT()}; };

  var waiting = [];
  function loadFootage(){
    if (footage !== true) return;
    var asked = performance.now();
    fetch('/reel-footage?' + R.q, {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(f){
      if (!f || !f.ok) { waiting = []; return; }
      vids = f.videos || [];
      var s = JSON.stringify(vids.map(function(v){ return [v.key, v.name, v.preview, (v.strip || []).length, v.words]; }));
      if (s !== vsig) { vsig = s; renderVideos(); told.forEach(function(fn){ fn(); }); }
      R.setClaudeBts(f.claude_bts || []);
      fromServer(f.moments, asked);
      var w = waiting; waiting = []; w.forEach(function(fn){ fn(); });
    }).catch(function(){ waiting = []; });
  }
  setInterval(function(){ if (!document.hidden && R.state()) loadFootage(); }, D.footEvery);

  function renderStyles(){
    document.querySelectorAll('#styles .opt').forEach(function(b){ b.classList.toggle('on', b.dataset.style === style); });
    $('stepStyle').classList.toggle('done', !!style);
    renderMoments();
  }
  document.querySelectorAll('#styles .opt').forEach(function(b){ b.onclick = function(){ style = b.dataset.style; renderStyles(); R.save(); summary(); }; });
  var told = [];
  R.clipsNow = {chosen: function(){ return chosen().slice(); }, all: function(){ return moments.slice(); }, videos: function(){ return vids.slice(); },
    max: function(){ return (STYLE_PICK[style] || STYLE_PICK.first).max; }, go: edGoId, on: function(fn){ told.push(fn); },
    put: function(st, ids){ inorder = true; for (var k in sel) if (k !== st && !Array.isArray(sel[k])) delete sel[k]; style = st; sel[st] = ids.slice(); renderStyles(); R.save(); summary(); },
    style: function(st){ var was = chosen(); if (!Array.isArray(sel[st]) && was.length) sel[st] = was.slice(0, (STYLE_PICK[st] || STYLE_PICK.first).max); R.setStyle(st); },
    snap: function(){ return JSON.stringify({sel: sel, style: style, inorder: inorder}); },
    restore: function(t){ var o = JSON.parse(t); sel = o.sel; style = o.style; inorder = o.inorder; renderStyles(); R.save(); summary(); }};
  function edGoId(id){ var m = moments.filter(function(x){ return x.id === id; })[0]; if (m) edGo(m); }
  R.style = function(){ return style; };
  R.setStyle = function(st){ if (D.styles.indexOf(st) < 0) return; style = st; renderStyles(); R.save(); summary(); };

  R.sumExtra = function(){
    if (!footage) return '';
    var used = chosen().length;
    return esc(fill(W.sum_clip, {n: used, s: used === 1 ? '' : 's'})) + ' · ' + esc(STYLE_WORDS[style] || '');
  };
  R.beforeMake = function(){
    if (footage && !chosen().length) return moments.length ? {h3: W.clips_need_h3, html: W.clips_need_html} : {h3: W.not_looked_h3, html: W.not_looked_html};
    return null;
  };
  R.makeExtra = function(){ return {footage: footage === true, style: style, clips: chosen()}; };

  R.part({
    fields: function(){ var f = {footage: footage, style: style, sel: sel, ask: ask, feel: feel}; if (inorder) f.inorder = true; return f; },
    adopt: function(st, first){
      short = st.short;
      var sv = st.saved || {};
      footage = R.kind === 'photos' ? false : true;
      style = R.kind === 'broll' ? 'broll' : D.styles.indexOf(sv.style) >= 0 ? sv.style : 'first';
      sel = (sv.sel && typeof sv.sel === 'object' && !Array.isArray(sv.sel)) ? sv.sel : {};
      inorder = sv.inorder === true;
      ask = typeof sv.ask === 'string' ? sv.ask : ''; feel = typeof sv.feel === 'string' ? sv.feel : '';
      if (first || document.activeElement !== $('askIn')) $('askIn').value = ask;
      if (first || document.activeElement !== $('feelOwn')) feelOwnOpen = false;
      if (first || !stale(R.stateAsked)) moments = merge(st.moments);
      showFeel(); pasteLine();
      setFootage(footage);
      if (footage) loadFootage();
    },
    follow: function(st){ fromServer(st.moments, R.stateAsked); }
  });
})();
"""


TRIM_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, fill = R.fill, D = R.data, C = R.clips;
  var MIN = D.trimMin, MAX = D.trimMax, GRID = 1 / D.trimGrid;
  var TR = {m: null, v: null, a: 0, b: 0, w0: 0, w1: 0, len: 0, drag: null, grab: 0};
  function fmt2(t){ t = Math.max(0, t); var m = Math.floor(t / 60), s = t - m * 60; return m + ':' + (s < 10 ? '0' : '') + s.toFixed(1); }
  function cents(t){ return Math.round(t * 100) / 100; }
  function open(m, again){
    C.stop(); document.querySelectorAll('.viewer video').forEach(function(v){ v.pause(); });
    var src = C.video(m.key);
    if (!src) { if (again !== true) C.fresh(function(){ open(m, true); }); return; }
    var len = src.length || m.end + 10;
    TR.m = m; TR.a = m.start; TR.b = m.end; TR.len = len; TR.drag = null;
    var span = Math.max(D.trimSpanMin, (m.end - m.start) + D.trimWindow);
    TR.w0 = Math.max(0, (m.start + m.end) / 2 - span / 2); TR.w1 = Math.min(len, TR.w0 + span); TR.w0 = Math.max(0, TR.w1 - span);
    $('trimName').textContent = m.label || W.trim_title;
    var film = $('trimFilm'), wide = TR.w1 - TR.w0;
    film.innerHTML = '';
    (src.strip || []).filter(function(x){ return x.t >= TR.w0 - D.stripEvery && x.t <= TR.w1; }).forEach(function(x){
      var img = document.createElement('img'); img.alt = '';
      img.src = C.stripUrl(src.key, x.n);
      img.style.left = ((x.t - TR.w0) / wide * 100) + '%'; img.style.width = (D.stripEvery / wide * 100) + '%';
      film.appendChild(img);
    });
    var v = $('trimVid'), no = $('trimNoVid');
    if (src.preview === 'ready') { v.src = C.videoUrl(src.key); v.hidden = false; no.hidden = true; }
    else {
      v.removeAttribute('src'); v.hidden = true; no.hidden = false;
      no.textContent = (src.preview === 'failed' || src.preview === 'lowspace' || src.preview === 'pc' || src.preview === 'hevc_pc') ? W.trim_stuck : W.trim_novid;
    }
    TR.v = v;
    v.onloadedmetadata = function(){ v.currentTime = TR.a; v.play().catch(function(){}); };
    v.ontimeupdate = function(){ if (!TR.drag && (v.currentTime >= TR.b || v.currentTime < TR.a - 0.3)) v.currentTime = TR.a; head(); };
    $('trim').hidden = false; draw();
  }
  function close(){
    $('trim').hidden = true;
    if (TR.v) { TR.v.pause(); TR.v.onloadedmetadata = TR.v.ontimeupdate = null; }
    TR.m = null; TR.drag = null;
  }
  function draw(){
    var wide = TR.w1 - TR.w0, L = (TR.a - TR.w0) / wide * 100, Rt = (TR.b - TR.w0) / wide * 100;
    $('trimSel').style.left = L + '%'; $('trimSel').style.width = (Rt - L) + '%';
    $('trimDimL').style.width = L + '%'; $('trimDimR').style.left = Rt + '%';
    $('trimSay').innerHTML = fill(W.trim_say_html, {a: fmt2(TR.a), b: fmt2(TR.b), len: (TR.b - TR.a).toFixed(1)});
    var ticks = $('trimTicks'); ticks.innerHTML = '';
    [0, 0.25, 0.5, 0.75, 1].forEach(function(f){
      var sp = document.createElement('span'); sp.style.left = (f * 100) + '%';
      sp.textContent = C.mmss(Math.round((TR.w0 + f * wide) * 2) / 2); ticks.appendChild(sp);
    });
  }
  function head(){ if (!TR.v || !TR.m) return; $('trimHead').style.left = ((TR.v.currentTime - TR.w0) / (TR.w1 - TR.w0) * 100) + '%'; }
  function set(a, b, which){
    a = Math.round(a * GRID) / GRID; b = Math.round(b * GRID) / GRID;
    if (which === 'a') { a = Math.max(0, Math.min(a, b - MIN, TR.len - MIN)); a = Math.max(a, b - MAX); }
    else if (which === 'b') { b = Math.min(TR.len, Math.max(b, a + MIN)); b = Math.min(b, a + MAX); }
    else { var d = b - a; a = Math.max(0, Math.min(a, TR.len - d)); b = a + d; }
    TR.a = a; TR.b = b; draw();
    if (TR.v && TR.v.readyState) TR.v.currentTime = which === 'b' ? Math.max(a, b - 0.05) : a;
  }
  function at(ev){ var r = $('trimBar').getBoundingClientRect(); return TR.w0 + Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width)) * (TR.w1 - TR.w0); }
  var bar = $('trimBar');
  bar.addEventListener('pointerdown', function(ev){
    if (!TR.m) return;
    var t = at(ev), h = ev.target.closest ? ev.target.closest('[data-h]') : null;
    TR.drag = h ? h.dataset.h : (t > TR.a && t < TR.b ? 'move' : (Math.abs(t - TR.a) < Math.abs(t - TR.b) ? 'a' : 'b'));
    TR.grab = t - TR.a;
    if (!h && TR.drag !== 'move') set(TR.drag === 'a' ? t : TR.a, TR.drag === 'b' ? t : TR.b, TR.drag);
    if (TR.v) TR.v.pause();
    try { bar.setPointerCapture(ev.pointerId); } catch (e) {}
    ev.preventDefault();
  });
  bar.addEventListener('pointermove', function(ev){
    if (!TR.drag) return;
    var t = at(ev);
    if (TR.drag === 'a') set(t, TR.b, 'a');
    else if (TR.drag === 'b') set(TR.a, t, 'b');
    else set(t - TR.grab, t - TR.grab + (TR.b - TR.a), 'move');
  });
  function up(){ if (!TR.drag) return; TR.drag = null; if (TR.v && TR.v.readyState) { TR.v.currentTime = TR.a; TR.v.play().catch(function(){}); } }
  bar.addEventListener('pointerup', up); bar.addEventListener('pointercancel', up);
  document.querySelectorAll('#trim [data-n]').forEach(function(b){ b.onclick = function(){
    if (!TR.m) return;
    var p = b.dataset.n.split(':'), d = +p[1];
    if (p[0] === 'a') set(TR.a + d, TR.b, 'a'); else set(TR.a, TR.b + d, 'b');
    if (TR.v && TR.v.readyState && TR.v.paused) TR.v.play().catch(function(){});
  }; });
  $('trimPlay').onclick = function(){ if (!TR.v || TR.v.hidden) return; TR.v.currentTime = TR.a; TR.v.play().catch(function(){}); };
  $('trimCancel').onclick = close; $('trimX').onclick = close;
  $('trim').addEventListener('click', function(ev){ if (ev.target === $('trim')) close(); });
  document.addEventListener('keydown', function(ev){ if (ev.key === 'Escape' && !$('trim').hidden) close(); });
  $('trimDone').onclick = function(){
    var m = TR.m; if (!m) return;
    var a = cents(TR.a), b = cents(TR.b); close();
    C.change(m, {start: a, end: b});
  };
  R.openTrim = open;
  R.trim = function(){ return TR.m ? {id: TR.m.id, a: TR.a, b: TR.b, w0: TR.w0, w1: TR.w1, len: TR.len} : null; };
})();
"""


FEEDBACK_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$;
  if (!$('timingBox')) return;
  var timing = '', likes = '', short = '';
  function line(){
    var nm = R.reels ? R.reels.name() : '', tail = nm ? R.fill(W.photo_reel, {name: nm}) : '';
    $('timingPaste').textContent = R.fill(W.timing_for, {short: short}) + tail + (timing ? W.photo_note : '');
    $('likesPaste').textContent = R.fill(W.likes_for, {short: short}) + tail;
  }
  R.fbLine = line;
  function mineShown(mine){ $('likesBox').hidden = !!mine; }
  $('timingIn').oninput = function(){ timing = $('timingIn').value.trim(); line(); R.save(); };
  $('likesIn').oninput = function(){ likes = $('likesIn').value.trim(); line(); R.save(); };
  function copy(span, btn){
    var t = span.textContent, ok = false;
    try {
      var r = document.createRange(); r.selectNodeContents(span);
      var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
      ok = document.execCommand('copy');
      sel.removeAllRanges();
    } catch (e) { ok = false; }
    if (!ok && navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).catch(function(){});
    btn.textContent = W.copied; setTimeout(function(){ btn.textContent = W.copy; }, 1600);
  }
  $('timingCopy').onclick = function(){ copy($('timingPaste'), $('timingCopy')); };
  $('likesCopy').onclick = function(){ copy($('likesPaste'), $('likesCopy')); };
  if ($('useMine')) $('useMine').addEventListener('click', function(){ mineShown(true); });
  if ($('useClaude')) $('useClaude').addEventListener('click', function(){ mineShown(false); });
  R.part({
    fields: function(){ return {timing_ask: timing, likes_ask: likes}; },
    adopt: function(st, first){
      short = st.short;
      var sv = st.saved || {};
      timing = typeof sv.timing_ask === 'string' ? sv.timing_ask.trim() : '';
      likes = typeof sv.likes_ask === 'string' ? sv.likes_ask.trim() : '';
      if (first || document.activeElement !== $('timingIn')) $('timingIn').value = timing;
      if (first || document.activeElement !== $('likesIn')) $('likesIn').value = likes;
      if (first) { if (timing) $('timingBox').open = true; if (likes) $('likesBox').open = true; }
      mineShown(sv.mine === true);
      line();
    }
  });
})();
"""


DIRECT_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$;
  if (!$('stepDirect') || R.kindHides('stepDirect')) return;
  var direct = '', short = '';
  function line(){
    var nm = R.reels ? R.reels.name() : '';
    $('directPaste').textContent = R.fill(W.direct_for, {short: short}) + (nm ? R.fill(W.direct_reel, {name: nm}) : '') + (direct ? W.direct_note : '');
  }
  R.directLine = line;
  var box = R.noteBox('direct', function(v){ if (v === direct) return; direct = v; line(); R.save(); });
  $('copyDirect').onclick = function(){
    var t = $('directPaste').textContent, ok = false;
    try {
      var r = document.createRange(); r.selectNodeContents($('directPaste'));
      var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
      ok = document.execCommand('copy');
      sel.removeAllRanges();
    } catch (e) { ok = false; }
    if (!ok && navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).catch(function(){});
    $('copyDirect').textContent = W.copied; setTimeout(function(){ $('copyDirect').textContent = W.copy; }, 1600);
  };
  R.part({
    fields: function(){ return {direct: direct}; },
    adopt: function(st, first){
      short = st.short;
      var sv = st.saved || {};
      direct = box.take(typeof sv.direct === 'string' ? sv.direct.trim() : '', first);
      line();
    }
  });
})();
"""

WATCH_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc, fill = R.fill, D = R.data, KIND = R.kind, BROLL = KIND === 'broll';
  if (!$('watch')) return;
  var NAMES = {}; D.vibes.forEach(function(v){ NAMES[v] = W['vibe_' + v + '_b']; });
  var PV = {plan: null, variation: 0, songStart: null, startOf: '', seen: false, t: null, playing: false, raf: 0, cur: -1, clock: null, ask: 0, lastLen: null, lastVibe: null};
  var byN = {}, _save = R.save;
  function photoSrc(n){ var p = byN[n]; return p ? R.photoUrl(p, 'l') : ''; }
  function videoUrl(key){ return '/reel-video?' + R.q + '&key=' + encodeURIComponent(key); }
  function songUrl(id){ var tr = R.trimOf ? R.trimOf(id) : null;
    return '/reel-song?' + R.q + '&id=' + encodeURIComponent(id) + (tr ? '&cut=' + tr[0] + '-' + tr[1] : ''); }
  function songOptions(){
    var sel = $('pvSong'), songs = R.songs ? R.songs() : [], song = R.song();
    sel.innerHTML = songs.map(function(s){ return '<option value="' + esc(s.id) + '">' + esc(s.name) + (s.kind === 'video' ? esc(W.song_rec_tag) : '') + '</option>'; }).join('') +
      '<option value="">' + esc(W.song_none) + '</option>';
    sel.value = song || '';
  }
  function chips(){
    var vibe = R.vibe(), style = R.style ? R.style() : '';
    document.querySelectorAll('[data-pv-vibe]').forEach(function(b){ b.classList.toggle('on', b.dataset.pvVibe === vibe); });
    document.querySelectorAll('[data-pv-style]').forEach(function(b){ b.classList.toggle('on', b.dataset.pvStyle === style); });
  }
  function empty(text){ $('pvEmpty').hidden = false; $('pvEmpty').textContent = text; $('pvVid').hidden = true; $('pvImg').hidden = true; pvImg2().hidden = true; }
  function pvImg2(){
    var b = $('pvImg2'); if (b) return b;
    b = document.createElement('img'); b.id = 'pvImg2'; b.alt = ''; b.hidden = true;
    var a = $('pvImg'); a.parentNode.insertBefore(b, a.nextSibling); return b;
  }
  function songKey(){ var s = R.song(), tr = s && R.trimOf ? R.trimOf(s) : null; return (s || '') + '|' + (tr ? tr[0] + '-' + tr[1] : ''); }
  function startNow(){ if (R.song() === null) return null; if (PV.songStart != null && PV.startOf !== songKey()) PV.songStart = null; return PV.songStart; }
  function pvSoon(){ clearTimeout(PV.t); PV.t = setTimeout(pvLoad, D.previewAfter); }
  var HEARD = {};
  R.pvAgain = function(){ HEARD = {}; PV.ask++; pvSoon(); };
  R.save = function(){ _save.apply(this, arguments); if (R.state() && HEARD[askNow().k]) { clearTimeout(PV.t); PV.t = setTimeout(pvLoad, 0); } else pvSoon(); };
  R.saveOnly = function(){ _save(); };
  function cutOf(j){ return JSON.stringify([(j.pieces || []).map(function(p){ var f = p.frame; return [p.kind, p.n || p.id || '', Math.round(p.start * 1000), Math.round(p.dur * 1000), Math.round((p.src || 0) * 1000), p.fill !== false, f ? [Math.round(f.x * 1e3), Math.round(f.y * 1e3), Math.round((f.zoom || 1) * 1e3)] : 0]; }), j.song ? [j.song.id, Math.round((j.song.from || 0) * 1000)] : 0]); }
  function askNow(){
    var body = {kit: R.kit, picks: R.order ? R.order() : [], song: R.song(), vibe: R.vibe(), variation: PV.variation}, extra = R.makeExtra ? R.makeExtra() : {};
    for (var k in extra) body[k] = extra[k];
    if (startNow() != null) body.song_start = PV.songStart;
    var key = JSON.stringify(body) + songKey(); body.stamp = (R.state() || {}).stamp; return {body: body, k: key};
  }
  function mixNow(){ startNow(); var s = PV.songStart; return {v: PV.variation, start: s == null ? null : s, of: s == null ? '' : PV.startOf}; }
  function keep(){ var m = JSON.stringify(mixNow()); if (m === PV.mixWas) return; PV.mixWas = m; PV.had = true; _save(); }
  function fromWindow(){
    var key = 'pvkept:' + R.kit + ':' + KIND + ':' + ((R.state() || {}).current || ''), k = null;
    try { k = JSON.parse(sessionStorage.getItem(key)); sessionStorage.removeItem(key); } catch (e) {}
    if (!Array.isArray(k)) return null;
    var m = {v: k[0] > 0 && k[0] <= D.mixMost && k[0] % 1 === 0 ? k[0] : 0, start: typeof k[1] === 'number' && k[1] >= 0 && k[1] <= 36000 && k[2] === songKey() && R.song() ? k[1] : null, of: String(k[2])};
    return m.v || m.start != null ? m : null;
  }
  function takeMix(st, first){
    var cur = st.current || '', theirs = (st.saved || {}).mix || null, old = first ? fromWindow() : null, other = !first && PV.reel !== cur;
    var m = theirs || old || {v: 0, start: null, of: ''}, was = JSON.stringify(mixNow()), rec = JSON.stringify([m.v, m.start, m.of]);
    PV.reel = cur;
    if (!first && !other && rec === PV.rec && was !== PV.saved) { _save(); return; }
    PV.rec = rec; PV.had = !!theirs;
    PV.variation = m.v; PV.songStart = m.start; PV.startOf = m.of || ''; PV.saved = PV.mixWas = JSON.stringify(mixNow());
    if (other || !first && PV.mixWas !== was) { R.pvForget(); if (R.tmForget) R.tmForget(); }
    mixSay();
    if (old && !theirs) { PV.had = true; _save(); }
  }
  function pvLoad(){
    clearTimeout(PV.t); PV.t = null; if (PV.back) keep();
    chips(); songOptions();
    var st = R.state(); if (!st) return;
    var picks = R.order ? R.order() : [], clips = R.chosen ? R.chosen() : [];
    if (BROLL ? !clips.length : !picks.length) { pvStop(); PV.plan = null; empty(BROLL ? W.os_clips_first : W.pv_empty); $('pvWords').textContent = ''; return; }
    var ask = ++PV.ask, sk = songKey();
    $('pvWords').textContent = W.pv_working;
    var now_ = askNow(), had = HEARD[now_.k];
    if (had) { got(JSON.parse(had)); PV.t = setTimeout(hear, D.previewAfter); return; }
    hear();
    function hear(){ R.post('/reel-preview', R.withReel(now_.body)).then(function(res){
      if (ask !== PV.ask) return;
      var j = res.j || {}; if (j.ok) HEARD[now_.k] = JSON.stringify(j);
      if (had && j.ok && PV.plan && cutOf(j) === cutOf(PV.plan)) return;
      got(j);
    }).catch(function(){ if (ask === PV.ask && !had) $('pvWords').textContent = W.pv_couldnt; }); }
    function got(j){
      if (!j.ok && j.past && now_.body.song_start != null) { PV.songStart = null; pvLoad(); return; }
      if (!j.ok) { pvStop(); PV.plan = null; empty(j.problem || j.words || W.pv_cant); $('pvWords').textContent = ''; return; }
      var wasPlaying = PV.playing; pvStop();
      PV.plan = j; PV.planOf = sk; PV.seen = true; $('pvEmpty').hidden = true; R.framesOf(j);
      var at = R.txPlan ? (R.txPlan(j) || 0) : 0;
      words(j);
      j.pieces.forEach(function(p){ if (p.kind === 'photo' && byN[p.n]) { var im = new Image(); im.src = photoSrc(p.n); } });
      pvShow(wasPlaying ? 0 : at, true);
      if (wasPlaying) pvPlay();
    }
  }
  function words(j){
    var vibe = R.vibe(), len = (j.length || 0).toFixed(1), out = $('pvWords');
    if (BROLL) {
      var nc = j.pieces.length, t = fill(W.pv_broll_words, {secs: len, n: nc, s: nc === 1 ? '' : 's'}), i = t.indexOf(', ');
      out.innerHTML = '<b>' + esc(t.slice(0, i)) + '</b>' + esc(t.slice(i));
    } else {
      var ph = j.pieces.filter(function(p){ return p.kind === 'photo'; });
      var avg = ph.length ? ph.reduce(function(t2, p){ return t2 + p.dur; }, 0) / ph.length : 0;
      var was = PV.lastLen != null && PV.lastVibe !== vibe ? fill(W.pv_was, {pace: NAMES[PV.lastVibe] || PV.lastVibe, secs: PV.lastLen.toFixed(1)}) : '';
      var order = R.order(), quick = order.filter(function(r){ return r.h === '-'; }).length, long = order.filter(function(r){ return r.h === '+'; }).length;
      var marks = (quick + long) >= Math.max(3, order.length / 3)
        ? ' ' + (quick ? fill(W.pv_marks_quick, {k: quick, n: order.length}) : '') + (quick && long ? W.pv_marks_and : '') + (long ? fill(W.pv_marks_long, {j: long}) : '') + W.pv_marks_tail : '';
      out.innerHTML = '<b>' + esc(fill(W.pv_words_b, {pace: NAMES[vibe] || vibe, secs: len, was: was})) + '</b>' + esc(fill(W.pv_words_tail, {avg: avg.toFixed(1)}) + marks);
    }
    var lo = (j.words || []).filter(function(w){ return /^I left out/.test(w); })[0];
    if (lo) out.innerHTML += ' <span class="pvleft">' + esc(lo) + '</span>';
    PV.lastLen = j.length; PV.lastVibe = vibe;
  }
  var POOL = null, TURN = 0;
  function pool(){ if (!POOL) { POOL = [$('pvVid')]; for (var i = 0; i < 3; i++) { var v = document.createElement('video'); v.playsInline = true; v.muted = true; v.preload = 'auto'; v.className = 'pvwait'; $('pvVid').after(v); POOL.push(v); }
    POOL.forEach(function(v){ v.addEventListener('seeked', function(){ if (v === $('pvVid') && seekTo != null) { var s = seekTo; seekTo = null; try { v.currentTime = s; } catch (e) {} } }); }); } return POOL; }
  function setVid(v, key, t, run){
    var n = ++TURN; v.pvTurn = n; v.pvAt = t; v.pvOk = false;
    function ok(){ if (v.pvTurn !== n || v.pvOk) return; v.pvOk = true; if (v.pvRun) { var f = v.pvRun; v.pvRun = null; f(); } }
    v.pvRun = run || null;
    function go(){ if (v.pvTurn !== n) return; if (Math.abs(v.currentTime - t) < 0.02 && v.readyState >= 2 && !v.seeking) { ok(); return; } v.addEventListener('seeked', ok, {once: true}); try { v.currentTime = t; } catch (e) { ok(); } }
    if (v.dataset.key !== key || v.error) { v.dataset.key = key; v.src = videoUrl(key); }
    if (v.readyState >= 1) go(); else v.addEventListener('loadedmetadata', function(){ if (Math.abs(t) < 0.02) { if (v.readyState >= 2) ok(); else v.addEventListener('loadeddata', ok, {once: true}); } else go(); }, {once: true});
    v.addEventListener('error', ok, {once: true});
  }
  function aside(key, t, keep){
    var live = $('pvVid'), vs = pool(), hit = vs.filter(function(v){ return (v !== live || live.hidden || live.classList.contains('pvwait')) && v.dataset.key === key && Math.abs((v.pvAt || 0) - t) < 0.02 && !v.error && (v.pvOk === false || Math.abs(v.currentTime - t) < 0.05); })[0];
    if (hit) return [hit, true];
    var free = vs.filter(function(v){ return v !== live && (keep || []).indexOf(v) < 0; }); return [free.filter(function(v){ return v.dataset.key === key; })[0] || free.sort(function(a, b){ return (a.pvTurn || 0) - (b.pvTurn || 0); })[0], false];
  }
  function front(v){ var live = $('pvVid'); if (live !== v) { live.pause(); live.removeAttribute('id'); live.classList.add('pvwait'); v.id = 'pvVid'; } v.hidden = false; v.classList.remove('pvwait'); $('pvImg').hidden = true; pvImg2().hidden = true; }
  function ahead(i){ var ps = PV.plan && PV.plan.pieces, used = [], k, n = 0; if (!ps || !ps.length) return;
    for (k = 1; k <= ps.length && n < 2; k++) { var p = ps[(i + k) % ps.length]; if (p.kind !== 'clip' || !p.key) continue; n++; var a = aside(p.key, p.src || 0, used); if (!a[0]) continue; used.push(a[0]); if (!a[1]) { a[0].muted = true; a[0].classList.toggle('fit', p.fill === false); setVid(a[0], p.key, p.src || 0); } } }
  PV.show = 0;
  function pvPiece(t){ var ps = PV.plan.pieces; for (var i = ps.length - 1; i >= 0; i--) if (t >= ps[i].start - 0.001) return i; return 0; }
  function pvShow(i, force){
    var p = PV.plan.pieces[i]; if (!p) return;
    var img = $('pvImg'), v = $('pvVid');
    if (i === PV.cur && !force) return;
    PV.cur = i;
    if (R.txPiece && !PV.playing) R.txPiece(i);
    if (p.kind === 'clip' && p.key) {
      var at_ = (p.src || 0) + (PV.off || 0), none = img.hidden && pvImg2().hidden && (v.hidden || v.classList.contains('pvwait')), got_ = aside(p.key, at_), nv = got_[0]; PV.off = 0;
      if (force && !PV.playing && !v.hidden && !v.classList.contains('pvwait') && v.dataset.key === p.key && img.hidden && pvImg2().hidden) { nv = v; got_ = [v, Math.abs(v.currentTime - at_) < 0.02 && v.readyState >= 2]; }
      nv.muted = !!R.song(); nv.classList.toggle('fit', p.fill === false); nv.poster = p.id ? '/reel-moment-still?' + R.q + '&id=' + encodeURIComponent(p.id) : '';
      var turn_ = ++PV.show, come = function(){ if (PV.show !== turn_ || PV.cur !== i) return; front(nv); if (PV.playing) nv.play().catch(function(){}); ahead(i); };
      if (none) front(nv);
      if (got_[1] && nv.pvOk !== false) come(); else if (got_[1]) nv.pvRun = come; else setVid(nv, p.key, at_, come);
    } else {
      v.pause(); PV.show++;
      var a = img, b = pvImg2(), shown = !a.hidden ? a : !b.hidden ? b : null, nxt = shown === a ? b : a;
      var fr = p.frame && p.fill !== false ? p.frame : null, fpos = fr ? ((+fr.x * 100).toFixed(2) + '% ' + (+fr.y * 100).toFixed(2) + '%') : '';
      nxt.classList.toggle('fit', p.fill === false);
      nxt.style.objectPosition = fpos; nxt.style.transformOrigin = fpos; nxt.style.transform = fr && fr.zoom > 1 ? 'scale(' + fr.zoom + ')' : '';
      var want = i, u = photoSrc(p.n);
      function swap(){ if (PV.cur !== want) return; nxt.hidden = false; if (shown && shown !== nxt) shown.hidden = true; $('pvVid').classList.add('pvwait'); ahead(want); }
      if (nxt.getAttribute('src') === u && nxt.complete && nxt.naturalWidth) swap();
      else { nxt.onload = swap; nxt.onerror = swap; nxt.src = u; if (nxt.complete && nxt.naturalWidth) swap(); }
    }
  }
  function pvTick(){
    if (!PV.playing || !PV.plan) return;
    var t = PV.clock(), L = PV.plan.length || 0;
    if (t >= L) { pvStop(); if (R.txHome) R.txHome(); pvShow(0, true); $('pvProg').style.width = '0'; return; }
    pvShow(pvPiece(t));
    if (R.txTime) R.txTime(t);
    $('pvProg').style.width = Math.min(100, t / L * 100) + '%';
    PV.raf = requestAnimationFrame(pvTick);
  }
  function pvPlay(){
    if (!PV.plan) return;
    var a = $('pvAudio'), pl = PV.plan, song = R.song();
    PV.playing = true; PV.cur = -1; $('pvPlay').classList.add('playing'); $('pvPlay').innerHTML = '&#10074;&#10074;';
    $('pvKnob').hidden = true;
    var at = R.playAt ? R.playAt() : 0; if (!(at > 0 && at < (pl.length || 0) - 0.15)) at = 0;
    PV.off = at ? Math.max(0, at - pl.pieces[pvPiece(at)].start) : 0;
    var go = function(){
      a.currentTime = pl.song.from + at; a.volume = 1;
      a.play().catch(function(){});
      PV.clock = function(){ return a.currentTime - pl.song.from; };
      PV.raf = requestAnimationFrame(pvTick);
    };
    if (song && pl.song && pl.song.id) {
      var u = songUrl(pl.song.id);
      if (a.getAttribute('src') !== u) {
        a.setAttribute('src', u);
        var done = false, once = function(){ if (!done) { done = true; go(); } };
        a.addEventListener('loadedmetadata', once, {once: true}); setTimeout(once, 4000);
      } else go();
    } else {
      var t0 = performance.now() - at * 1000; PV.clock = function(){ return (performance.now() - t0) / 1000; };
      PV.raf = requestAnimationFrame(pvTick);
    }
  }
  function pvStop(){
    PV.playing = false; cancelAnimationFrame(PV.raf);
    try { $('pvAudio').pause(); } catch (e) {}
    (POOL || [$('pvVid')]).forEach(function(v){ v.pause(); });
    $('pvPlay').classList.remove('playing'); $('pvPlay').innerHTML = '&#9654;';
    try { osDraw(); } catch (e) {}
    if (R.txStop) R.txStop();
  }
  $('pvPlay').onclick = function(){ if (PV.playing) pvStop(); else pvPlay(); };
  var seekTo = null;
  function pvFrame(key, t){ var v = $('pvVid'); PV.show++; if (v.dataset.key !== key) { var g = aside(key, t); v = g[0]; if (!g[1]) { setVid(v, key, t, function(){ front(v); }); return; } } front(v); v.pvAt = t; v.pause(); if (v.seeking) { seekTo = t; return; } seekTo = null; try { v.currentTime = t; } catch (e) {} }
  R.pv = {playing: function(){ return PV.playing; }, play: pvPlay, stop: pvStop, plan: function(){ return PV.plan; },
          show: function(i){ if (PV.plan) pvShow(i, true); }, photoSrc: photoSrc, frame: pvFrame,
          showAt: function(t){ if (!PV.plan) return; var i = pvPiece(t); PV.off = Math.max(0, t - PV.plan.pieces[i].start); pvShow(i, true); PV.off = 0; }, put: function(j){ PV.plan = j; }};
  R.framesOf = function(j){ if (R.framed) (j && j.pieces || []).forEach(function(p){ if (p.kind === 'photo' && p.frame) R.framed(p.n, p.frame); }); };
  var PVH = {back: [], fwd: []};
  function now(){ return {variation: PV.variation, songStart: PV.songStart, startOf: PV.startOf, vibe: R.vibe(), style: R.style ? R.style() : null, song: R.song()}; }
  function record(){ PVH.back.push(now()); if (PVH.back.length > D.pvUndo) PVH.back.shift(); PVH.fwd = []; histUi(); if (R.step) R.step('pv'); }
  function histUi(){ $('pvUndo').disabled = !PVH.back.length; $('pvRedo').disabled = !PVH.fwd.length; }
  function mixSay(){ $('pvMixSay').textContent = PV.variation ? fill(W.pv_mix_n, {n: PV.variation + 1}) : ''; }
  function apply(st){
    PV.variation = st.variation; PV.songStart = st.songStart; PV.startOf = st.startOf; mixSay();
    if (st.vibe !== R.vibe() && R.setVibe) R.setVibe(st.vibe);
    if (R.style && st.style && st.style !== R.style() && R.setStyle) R.setStyle(st.style);
    if (st.song !== R.song() && R.setSong) R.setSong(st.song);
    pvLoad();
  }
  R.pvBack = function(){ if (!PVH.back.length) return false; $('pvUndo').onclick(); return true; }; R.pvFwd = function(){ if (!PVH.fwd.length) return false; $('pvRedo').onclick(); return true; };
  R.pvForget = function(){ PVH.back = []; PVH.fwd = []; histUi(); };
  R.timing = {now: function(){ return PV.variation; }, go: function(n){ if (n === PV.variation) return; record(); PV.variation = n; mixSay(); pvLoad(); }};
  $('pvUndo').onclick = function(){ if (!PVH.back.length) return; PVH.fwd.push(now()); apply(PVH.back.pop()); histUi(); };
  $('pvRedo').onclick = function(){ if (!PVH.fwd.length) return; PVH.back.push(now()); apply(PVH.fwd.pop()); histUi(); };
  $('pvSong').onchange = function(){ record(); PV.songStart = null; if (R.setSong) R.setSong($('pvSong').value); };
  document.querySelectorAll('[data-pv-vibe]').forEach(function(b){ b.onclick = function(){ record(); if (R.setVibe) R.setVibe(b.dataset.pvVibe); }; });
  document.querySelectorAll('[data-pv-style]').forEach(function(b){ b.onclick = function(){ record(); if (R.setStyle) R.setStyle(b.dataset.pvStyle); }; });
  $('pvPart').onclick = function(){
    var pl = PV.plan;
    if (!pl || !pl.song || !R.song()) { $('pvWords').textContent = W.pv_pick_song; return; }
    record();
    var len = pl.song.length || 0, step = Math.max(D.partMin, (pl.length || 10) * D.partShare);
    var next = pl.song.from + step;
    if (next + (pl.length || 0) > len - D.partEnd) next = 0;
    if (next === 0 && pl.song.from < 2) { $('pvWords').textContent = fill(W.pv_one_part, {len: Math.round(len), n: Math.round(pl.length || 0)}); return; }
    PV.songStart = Math.round(next * 100) / 100; PV.startOf = songKey(); pvLoad();
  };
  function nextMix(){ record(); PV.variation = PV.variation < D.mixMost ? PV.variation + 1 : 0; mixSay(); pvLoad(); }
  $('pvMix').onclick = function(){ if (PV.back) nextMix(); else PV.early = (PV.early || 0) + 1; };
  $('pvMake').onclick = function(){ pvStop(); $('makeBtn').click(); };
  R.watchExtra = function(){
    var o = {};
    if (PV.seen || PV.variation || PV.had) o.variation = PV.variation;
    if (PV.plan && PV.plan.song && typeof PV.plan.song.from === 'number' && R.song() && PV.plan.song.id === R.song() && PV.planOf === songKey()) o.song_start = PV.plan.song.from;
    else if (startNow() != null && R.song()) o.song_start = PV.songStart;
    return o;
  };

  var onscreen = {text: '', font: 'avenir', style: 'white', pos: 'custom', x: 0.5, y: 0.24, size: 1, hold: 'all'};
  var OS_FONT = {avenir: "'Avenir Next', Avenir, 'Helvetica Neue', sans-serif", helvetica: "'Helvetica Neue', Helvetica, Arial, sans-serif", georgia: "Georgia, 'Times New Roman', serif"};
  function osWrap(x){ return Math.max(0.3, Math.min(0.8, 2 * Math.min(x, 1 - x) - 0.04)); }
  function cl(v, a, b){ return Math.min(b, Math.max(a, v)); }
  function osDraw(){
    var el = $('pvText'), txt = (onscreen.text || '').trim();
    if (!BROLL || !txt) { el.hidden = true; $('pvKnob').hidden = true; return; }
    var st = onscreen.style || 'white', box = /box$/.test(st), dark = st === 'black' || st === 'blackbox';
    var x = +onscreen.x || 0.5, y = +onscreen.y || 0.24, w = osWrap(x);
    el.style.left = (x - w / 2) * 100 + '%'; el.style.width = w * 100 + '%'; el.style.top = y * 100 + '%'; el.style.fontSize = 6.1 * (+onscreen.size || 1) + 'cqw';
    el.style.fontFamily = OS_FONT[onscreen.font] || OS_FONT.avenir;
    el.style.color = dark ? '#141414' : '#fff';
    el.innerHTML = '<span style="' + (box ? 'background:' + (st === 'whitebox' ? '#000' : '#fff') : '') + '">' + esc(txt) + '</span>';
    el.hidden = false; osKnob();
  }
  function osKnob(){
    var el = $('pvText'), k = $('pvKnob'); if (el.hidden || PV.playing) { k.hidden = true; return; }
    var sp = el.querySelector('span'), ph = $('pvPhone').getBoundingClientRect(); if (!sp || !ph.width) { k.hidden = true; return; }
    var rs = Array.prototype.slice.call(sp.getClientRects()), r = rs[rs.length - 1] || sp.getBoundingClientRect();
    var right = Math.max.apply(null, rs.map(function(q){ return q.right; }));
    k.style.left = (right - ph.left) / ph.width * 100 + '%'; k.style.top = (r.bottom - ph.top) / ph.height * 100 + '%'; k.hidden = false;
  }
  function osSave(){ _save(); }
  if (BROLL && $('osBox')) {
    ['osText', 'osFont', 'osStyle'].forEach(function(id){ $(id).addEventListener(id === 'osText' ? 'input' : 'change', function(){
      onscreen.text = $('osText').value; onscreen.font = $('osFont').value; onscreen.style = $('osStyle').value;
      osDraw(); osSave();
    }); });
    var OSD = null;
    function osDown(e, kind){
      e.preventDefault(); e.stopPropagation(); pvStop();
      var ph = $('pvPhone').getBoundingClientRect();
      OSD = {kind: kind, sx: e.clientX, sy: e.clientY, w: ph.width, h: ph.height, x: +onscreen.x || 0.5, y: +onscreen.y || 0.24, size: +onscreen.size || 1, moved: false};
      try { e.currentTarget.setPointerCapture(e.pointerId); } catch (er) {}
    }
    function osMove(e){
      var d = OSD; if (!d) return;
      var dx = (e.clientX - d.sx) / d.w, dy = (e.clientY - d.sy) / d.h;
      if (Math.abs(e.clientX - d.sx) + Math.abs(e.clientY - d.sy) > 2) d.moved = true;
      if (d.kind === 'move') { onscreen.x = Math.round(cl(d.x + dx, D.osX[0], D.osX[1]) * 1000) / 1000; onscreen.y = Math.round(cl(d.y + dy, D.osY[0], D.osY[1]) * 1000) / 1000; }
      else onscreen.size = Math.round(cl(d.size * (1 + (dx + dy) * 2.2), D.osSize[0], D.osSize[1]) * 100) / 100;
      osDraw();
    }
    function osUp(){ var d = OSD; OSD = null; if (d && d.moved) osSave(); }
    $('pvText').addEventListener('pointerdown', function(e){ osDown(e, 'move'); });
    $('pvKnob').addEventListener('pointerdown', function(e){ osDown(e, 'size'); });
    ['pvText', 'pvKnob'].forEach(function(id){ $(id).addEventListener('pointermove', osMove); $(id).addEventListener('pointerup', osUp); $(id).addEventListener('click', function(e){ e.stopPropagation(); }); });
    window.addEventListener('resize', function(){ try { osKnob(); } catch (e) {} });
    var VID = {id: null, t: null, fails: 0};
    function vidSay(html){ $('pvSaved').innerHTML = html; }
    function vidDone(job, already){
      clearTimeout(VID.t); VID.t = null; VID.id = null; $('pvSaveVid').disabled = false;
      if (job.state === 'problem') { $('pvSaved').textContent = job.problem || W.went_wrong; return; }
      var secs = (typeof job.seconds === 'number' ? job.seconds : 0).toFixed(1);
      vidSay(esc(already || fill(W.os_saved, {file: job.video || '', secs: secs})) + ' <button class="btn small" id="openReels" type="button">' + esc(W.os_open_folder) + '</button><span class="say sm" id="reelsWent"></span>');
      $('openReels').onclick = function(){
        R.post('/reel-open', {kit: R.kit, what: 'reels'}).then(function(res){ $('reelsWent').textContent = (res.j && res.j.words) || ''; }).catch(function(){});
      };
      if (R.queue) R.queue.made();
      if (R.refresh) R.refresh();
    }
    function vidPoll(){
      VID.t = null;
      if (!VID.id) return;
      fetch('/reel-job?' + R.q + '&id=' + encodeURIComponent(VID.id), {cache: 'no-store'})
        .then(function(r){ return r.json(); })
        .then(function(j){
          VID.fails = 0;
          var job = j && j.job;
          if (!job || job.id !== VID.id) { vidDone({state: 'problem', problem: W.video_interrupted}); return; }
          if (job.state === 'done' || job.state === 'problem') { vidDone(job); return; }
          VID.t = setTimeout(vidPoll, D.jobEvery);
        })
        .catch(function(){
          if (++VID.fails > 40) { vidDone({state: 'problem', problem: W.no_server}); return; }
          VID.t = setTimeout(vidPoll, D.jobEvery * 2);
        });
    }
    function vidFollow(job){
      if (job.state === 'done' || job.state === 'problem') { vidDone(job); return; }
      VID.id = job.id; $('pvSaveVid').disabled = true;
      vidSay('<span class="spin"></span> ' + esc(W.os_saving));
      clearTimeout(VID.t); VID.t = setTimeout(vidPoll, D.jobEvery);
    }
    R.videoJob = function(job){ if (job && job.kind === 'video' && !VID.id) vidFollow(job); };
    if ($('pvSaveVid')) $('pvSaveVid').onclick = function(){
      if (VID.id) return;
      if (!(R.chosen && R.chosen().length)) { $('pvSaved').textContent = W.os_clips_first; return; }
      var st = R.state() || {};
      $('pvSaveVid').disabled = true; pvStop();
      vidSay('<span class="spin"></span> ' + esc(W.os_saving));
      var body = {kit: R.kit, stamp: st.stamp, song: R.song(), clips: R.chosen(), variation: PV.variation, onscreen: onscreen};
      if (startNow() != null) body.song_start = PV.songStart;
      var ln = R.makeExtra ? R.makeExtra().lens : null; if (ln) body.lens = ln;
      R.flush().then(function(){ return R.post('/reel-video', R.withReel(body)); }).then(function(res){
        var j = res.j || {};
        if (j.already && j.job && j.job.state === 'done') { vidDone(j.job, j.already); return; }
        if (j.job && j.job.kind === 'video') { vidFollow(j.job); return; }
        $('pvSaveVid').disabled = false;
        $('pvSaved').textContent = j.words || W.went_wrong;
      }).catch(function(){ $('pvSaveVid').disabled = false; $('pvSaved').textContent = W.no_server; });
    };
  }
  var spans0 = {}, chg0 = R.changed;
  if (R.clipsNow) R.changed = function(){
    if (chg0) chg0.apply(this, arguments);
    var ids = R.chosen ? R.chosen() : [], s = {}, other = false;
    R.clipsNow.all().forEach(function(m){ if (ids.indexOf(m.id) < 0) return; s[m.id] = m.start + '-' + m.end; if (spans0[m.id] && spans0[m.id] !== s[m.id]) other = true; });
    spans0 = s; if (other && R.state()) R.pvAgain();
  };
  R.part({
    fields: function(){ var o = BROLL ? {onscreen: onscreen} : {}, m = mixNow(); if (PV.had || m.v || m.start != null) { PV.had = true; o.mix = m; } return o; },
    adopt: function(st, first){
      byN = {}; (st.photos || []).forEach(function(p){ byN[p.n] = p; }); HEARD = {};
      if (BROLL && first && R.videoJob && st.job && st.job.kind === 'video' && (st.job.state === 'queued' || st.job.state === 'running')) R.videoJob(st.job);
      if (BROLL) {
        var o = (st.saved || {}).onscreen;
        if (o && typeof o === 'object') ['text', 'font', 'style', 'x', 'y', 'size'].forEach(function(k){ if (o[k] !== undefined && o[k] !== null) onscreen[k] = o[k]; });
        if ($('osBox')) {
          if (first || document.activeElement !== $('osText')) $('osText').value = onscreen.text || '';
          $('osFont').value = onscreen.font; $('osStyle').value = onscreen.style;
        }
        osDraw();
      }
      takeMix(st, first && !PV.back); PV.back = true;
      if (PV.early) setTimeout(function(){ for (var n = PV.early || 0; n > 0; n--) nextMix(); PV.early = 0; }, 0);
      chips(); songOptions();
      if (first) setTimeout(pvLoad, 300); else pvSoon();
    },
    kept: function(){ if (!PV.back) return; var m = mixNow(); PV.saved = JSON.stringify(m); if (PV.had) PV.rec = JSON.stringify([m.v, m.start, m.of]); },
    follow: function(st){ byN = {}; (st.photos || []).forEach(function(p){ byN[p.n] = p; }); }
  });
})();
"""

TEXT_CSS = r"""
.pvphone .txw{position:absolute;transform:translate(-50%,-50%);max-width:86%;width:max-content;text-align:center;z-index:6;cursor:move;padding:4px 8px;
  border:1.5px dashed transparent;border-radius:6px;touch-action:none;user-select:none;display:flex;flex-direction:column;gap:.15em;color:#fff}
.pvphone .txw:hover,.pvphone .txw.held{border-color:rgba(255,255,255,.85)}
.pvphone .txw:empty{display:none}
.pvphone .txw.typing{border-color:#fff;cursor:text}.pvphone .txw.typing .on{user-select:text;-webkit-user-select:text;cursor:text;outline:none;min-width:.5em;min-height:1.1em;caret-color:#F07F5A}.pvphone .txw .on::selection{background:rgba(240,127,90,.75)}.pvphone .txw .sel{outline:1.5px solid rgba(240,127,90,.95);outline-offset:3px;border-radius:4px}
.pvphone.txsel .txknob.has{display:block}.txdock .tb .tbx{display:none;position:absolute;right:11px;top:50%;transform:translateY(-50%);width:18px;height:18px;border:0;border-radius:50%;background:#fff;color:#1F2430;font:700 13px/17px Helvetica,Arial,sans-serif;padding:0;cursor:pointer;z-index:4}.txdock .tb.sel .tbx{display:block}.txdock .tb .tbx:hover{background:#D9603A;color:#fff}
.lk-named{font-weight:400;font-size:1em;line-height:1.2;text-shadow:0 1px 9px rgba(0,0,0,.5)}
.pvphone .txknob{position:absolute;width:16px;height:16px;border-radius:50%;background:#fff;border:2px solid #D4643F;z-index:7;cursor:nwse-resize;transform:translate(-50%,-50%);touch-action:none;display:none}
.pvphone:hover .txknob.has,.pvphone .txknob.held{display:block}
.pvphone .txguide{position:absolute;top:0;bottom:0;left:50%;width:0;border-left:1.5px dashed rgba(255,255,255,.9);z-index:5;display:none}.pvphone .txguide.on{display:block}
.lk-clean{font:700 1em/1.15 "Helvetica Neue",Helvetica,Arial,sans-serif;text-shadow:0 1px 10px rgba(0,0,0,.55)}
.lk-bold{font:900 1.08em/1.05 "Helvetica Neue",Helvetica,Arial,sans-serif;text-transform:uppercase;letter-spacing:-.01em;text-shadow:0 2px 0 rgba(0,0,0,.35)}
.lk-type{font:600 .9em/1.3 "American Typewriter","Courier New",Courier,monospace;text-shadow:0 1px 8px rgba(0,0,0,.55)}
.lk-hand{font:400 1.36em/1.1 "Snell Roundhand","Bradley Hand","Segoe Script",cursive;text-shadow:0 1px 8px rgba(0,0,0,.5)}
.txcol{display:flex;flex-direction:column;gap:6px;width:min-content}.txcol > p{width:100%;margin:0}
.txfont select{border:1.5px solid #E6E2DA;border-radius:12px;padding:8px 12px;font:500 14px inherit;background:#fff;min-width:200px}
.txdock{position:fixed;left:0;right:0;z-index:30;box-shadow:rgba(31,36,48,.25) 0 -6px 20px -12px;background:#F3F1EB;padding:8px 24px 8px;display:none}
.txdock.on{display:block}
.txdock .in{max-width:1060px;margin:0 auto}
.txdock .row{display:flex;align-items:center;gap:10px;min-height:40px;flex-wrap:wrap}
.txdock .play{width:40px;height:40px;border-radius:50%;border:0;background:#1F2430;color:#fff;font-size:14px;cursor:pointer;padding-left:2px}
.txdock .time{font:600 13.5px inherit;min-width:96px}
.txdock .sbtn{background:#fff;border:1px solid rgba(31,36,48,.12);border-radius:999px;padding:4px 12px;font:600 13px inherit;color:#1F2430;cursor:pointer}
.txdock .sbtn:disabled{opacity:.4;cursor:default}
.txdock .sep{width:1px;height:24px;background:rgba(31,36,48,.12)}
.txdock .tf{display:none;align-items:center;gap:6px}.txdock .tf.on{display:flex}
.txdock .tf input{border:1px solid rgba(31,36,48,.18);border-radius:999px;padding:5px 12px;font:500 13px inherit;width:230px}
.txdock .txzoom{margin-left:auto;display:flex;align-items:center;gap:6px}
.txdock .txzoom button{width:26px;height:26px;border-radius:50%;border:1px solid rgba(31,36,48,.12);background:#fff;font:600 15px inherit;cursor:pointer}
.txdock .txzoom input{width:110px;accent-color:#D4643F}
.txdock .track{position:relative;background:#fff;border-radius:12px;box-shadow:rgba(31,36,48,.12) 0 0 0 1px;margin-top:6px;overflow-x:auto;overflow-y:hidden}
.txdock .track::-webkit-scrollbar{height:8px}.txdock .track::-webkit-scrollbar-thumb{background:#C9C3B8;border-radius:4px}
.txdock .inner{position:relative;padding:0 10px}
.txdock .ruler{position:relative;height:18px;font:500 10px inherit;color:#646B78;cursor:pointer}
.txdock .ruler span{position:absolute;top:2px;border-left:1px solid rgba(31,36,48,.15);padding-left:3px;height:14px;line-height:12px}
.txdock .lane{position:relative;margin:2px 0 4px}
.txdock .lane.pcs{height:46px;margin-bottom:8px}
.txdock .lab{position:absolute;left:-2px;top:-12px;font:600 9.5px inherit;letter-spacing:.08em;color:#646B78}
.txdock #txRows{position:relative;min-height:30px}
.txdock .trow{position:relative;height:30px}
.txdock .tb{position:absolute;top:2px;height:26px;border-radius:7px;background:#1F2430;color:#fff;font:600 11.5px/26px inherit;padding:0 9px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:grab;touch-action:none;user-select:none}
.txdock .tb::before{content:"T  ";opacity:.6;font-weight:700}
.txdock .tb.sel{box-shadow:0 0 0 2px #D4643F}
.txdock .tb.drag{opacity:.85;z-index:7;cursor:grabbing;box-shadow:0 4px 12px rgba(0,0,0,.25)}
.txdock .tb .h{position:absolute;top:0;bottom:0;width:7px;cursor:ew-resize;background:rgba(255,255,255,.18)}.txdock .tb .h.l{left:0}.txdock .tb .h.r{right:0}
.txdock .ghost{position:absolute;height:26px;border:2px dashed #D4643F;border-radius:7px;background:rgba(212,100,63,.08);pointer-events:none;z-index:6}
.txdock .pc{position:absolute;top:2px;height:42px;border-radius:7px;overflow:hidden;display:flex;align-items:center;gap:6px;padding-left:4px;font:500 11.5px inherit;cursor:pointer;user-select:none}
.txdock .pc.ph{background:#ECEAF6;box-shadow:rgba(122,111,201,.3) 0 0 0 1px inset;color:#646B78}
.txdock .pc.cl{background:#FCE6DD;box-shadow:rgba(212,100,63,.35) 0 0 0 1px inset;color:#1F2430}
.txdock .pc img{height:34px;width:34px;object-fit:cover;border-radius:4px;flex:none}
.txdock .pc.pick{outline:2px solid #D4643F}
.txdock .pc .eh{position:absolute;top:0;bottom:0;width:10px;cursor:ew-resize;z-index:3;touch-action:none;text-decoration:none}.txdock .pc .eh.l{left:0}.txdock .pc .eh.r{right:0}
.txdock .pc .eh::after{content:"";position:absolute;top:22%;bottom:22%;left:3px;width:4px;border-radius:2px;background:#fff;box-shadow:0 0 0 1px rgba(31,36,48,.45);opacity:0;transition:opacity .12s}
.txdock .pc:hover .eh::after,.txdock .pc.pick .eh::after,.txdock .pc.sizing .eh::after{opacity:1}.txdock .pc.sizing{z-index:7}
.frpill{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);z-index:5;display:flex;align-items:center;gap:6px;background:rgba(20,22,30,.72);color:#fff;border-radius:999px;padding:5px 6px 5px 12px;font-size:12px;font-weight:600;white-space:nowrap;max-width:94%}.frpill[hidden]{display:none}.frpill span{pointer-events:none;overflow:hidden;text-overflow:ellipsis}
.frpill button{width:26px;height:26px;flex:none;border-radius:50%;border:0;background:rgba(255,255,255,.2);color:#fff;font:600 16px/1 inherit;font-family:inherit;cursor:pointer;padding:0 0 2px}.frpill button:hover{background:rgba(255,255,255,.38)}
.canmove #pvImg,.canmove #pvImg2{cursor:grab;touch-action:none}.moving,.moving *{cursor:grabbing!important}.moving .pvplay{opacity:0}.frpill.look{animation:frlook .5s 3}@keyframes frlook{50%{background:#D9603A}}
.txbub{position:fixed;z-index:210;transform:translate(-50%,-100%);background:#1F2430;color:#fff;font:600 13px/1 inherit;font-family:inherit;border-radius:8px;padding:7px 10px;pointer-events:none;white-space:nowrap}
.txdock .head{position:absolute;top:0;bottom:0;width:2px;background:#D4643F;z-index:8;pointer-events:none}
.txdock .head::before{content:"";position:absolute;top:0;left:-5px;width:12px;height:12px;border-radius:50%;background:#D4643F}
.txdock .hint{font-size:12px;color:#646B78;margin-top:5px}
"""

TEXT_JS = r"""
(function(){
  'use strict';
  var R = window.Reel; if (!R || !R.pv || !document.getElementById('pvPhone')) return;
  var W = R.words, $ = R.$, esc = R.esc;
  var TX = {lines: [], x: 0.5, y: 0.16, size: 1, font: 'clean'};
  var past = [], future = [], sel = -1, picked = -1, PX = 118, plan = null, keys = [], starts = [], tot = 0, cur = 0, showing = -1;
  var LEN = {}, hadLen = false, marks0 = null, moms0 = null;
  var FRS = {};
  var snap = function(){ return JSON.stringify(R.txMin ? TX : {tx: TX, ln: LEN, fr: FRS}); };
  function unsnap(s){ s = JSON.parse(s); if (s.tx) { TX = s.tx; putLens(s.ln); Object.keys(FRS).forEach(function(n){ var f = (s.fr || {})[n]; if (f && JSON.stringify(f) !== JSON.stringify(FRS[n])) setFrame(+n, f); }); } else TX = s; }
  function putLens(o){ LEN = JSON.parse(JSON.stringify(o || {})); if (Object.keys(LEN).length) hadLen = true; marks0 = moms0 = null; }
  function setLen(k, o){ var x = Object.assign({}, LEN[k], o); if (o.d) x.b = null; Object.keys(x).forEach(function(n){ if (x[n] == null) delete x[n]; else x[n] = Math.round(x[n] * 1000) / 1000; }); if (Object.keys(x).length) { LEN[k] = x; hadLen = true; } else delete LEN[k]; }
  function lensNow(){
    var m = {}, c = {}; (R.order ? R.order() : []).forEach(function(p){ m['p:' + p.n] = p.h || ''; }); (R.clipsNow ? R.clipsNow.all() : []).forEach(function(x){ c['c:' + x.id] = x.start + '-' + x.end; });
    [[m, marks0], [c, moms0]].forEach(function(w){ if (w[1]) for (var k in w[0]) if (k in w[1] && w[1][k] !== w[0][k]) delete LEN[k]; });
    marks0 = Object.assign({}, marks0, m); moms0 = Object.assign({}, moms0, c); return LEN;
  }
  function relen(){
    if (!plan || !plan.pieces.length) return; var t = 0, ps = plan.pieces.map(function(p, i){ var o = LEN[keys[i]] || {}, x = Object.assign({}, p, {start: t}); if (o.d) x.dur = o.d; if (o.s != null) x.src = o.s; t += x.dur; return x; });
    var j = Object.assign({}, plan, {pieces: ps, length: t}); R.pv.put(j); R.pv.show(R.txPlan(j) || 0);
  }
  var frPill = document.createElement('div'), frSent = Promise.resolve(); frPill.className = 'frpill'; frPill.hidden = true;
  frPill.innerHTML = '<span></span><button type="button" data-z="-1">−</button><button type="button" data-z="1">+</button>';
  frPill.children[1].title = W.fr_out; frPill.children[1].setAttribute('aria-label', W.fr_out); frPill.children[2].title = W.fr_in; frPill.children[2].setAttribute('aria-label', W.fr_in);
  function frPiece(){ var p = plan && plan.pieces[showing]; return p && p.kind === 'photo' && p.fill !== false && !R.pv.playing() ? p : null; }
  function frImg(){ var a = $('pvImg'), b = $('pvImg2'); return !a.hidden ? a : b && !b.hidden ? b : null; }
  function frOf(p){ var f = p.frame || {}; return {x: f.x == null ? 0.5 : +f.x, y: f.y == null ? 0.5 : +f.y, zoom: +f.zoom || 1}; }
  function frRoom(f){ var im = frImg(), w = phone.clientWidth, h = phone.clientHeight; if (!im || !im.naturalWidth) return [0, 0]; var c = Math.max(w / im.naturalWidth, h / im.naturalHeight) * f.zoom; return [im.naturalWidth * c - w, im.naturalHeight * c - h]; }
  function frPaint(f){ var im = frImg(); if (!im) return; var pos = (f.x * 100).toFixed(2) + '% ' + (f.y * 100).toFixed(2) + '%'; im.style.objectPosition = im.style.transformOrigin = pos; im.style.transform = f.zoom > 1 ? 'scale(' + f.zoom + ')' : ''; }
  function frShow(){ var p = frPiece(); frPill.hidden = !p; if (!p) return; var r = frRoom(frOf(p)); frPill.firstChild.textContent = r[0] < 1 && r[1] < 1 && frImg() && frImg().naturalWidth ? W.fr_fits : W.fr_say; phone.classList.toggle('canmove', r[0] >= 1 || r[1] >= 1); }
  function setFrame(n, f){
    f = {x: Math.round(f.x * 1e4) / 1e4, y: Math.round(f.y * 1e4) / 1e4, zoom: Math.round(f.zoom * 1e3) / 1e3}; FRS[n] = f; if (R.framed) R.framed(n, f);
    if (plan) { plan.pieces.forEach(function(p){ if (p.kind === 'photo' && p.n === n) p.frame = f; }); var p = plan.pieces[showing]; if (p && p.kind === 'photo' && p.n === n) frPaint(f); draw(); }
    frSent = frSent.then(function(){ return R.post('/reel-frame', {kit: R.kit, n: n, x: f.x, y: f.y, zoom: f.zoom}); }).then(function(){ if (FRS[n] === f && R.pvAgain) R.pvAgain(); }).catch(function(){ frPill.firstChild.textContent = W.no_server_short || ''; });
  }
  function frKeep(p, was, f){ if (JSON.stringify(was) === JSON.stringify(f)) return; FRS[p.n] = was; var before = snap(); setFrame(p.n, f); if (R.frDid) R.frDid(function(){ setFrame(p.n, was); }, function(){ setFrame(p.n, f); }); else changed(before); frShow(); }
  frPill.onclick = function(e){ var z = +(e.target.dataset || {}).z, p = frPiece(); if (!z || !p) return; var was = frOf(p), f = frOf(p); f.zoom = Math.max(1, Math.min(2.5, was.zoom + z * 0.15)); frKeep(p, was, f); };
  function frDown(ev){
    var p = frPiece(); if (!p || ev.button || ev.target.closest('.txw,.txknob,.frpill,#pvText,#pvKnob')) return;
    var x = ev.clientX, y = ev.clientY, x0 = x, y0 = y, was = frOf(p), f = frOf(p), on = false, done = false; if (ev.target.tagName === 'IMG') ev.preventDefault();
    function go(m){ if (m.buttons === 0) { up(m); return; } if (!on) { if (Math.abs(m.clientX - x0) + Math.abs(m.clientY - y0) < 4) return; on = true; phone.classList.add('moving'); }
      var r = frRoom(f); if (r[0] > 0.5) f.x = Math.max(0, Math.min(1, f.x - (m.clientX - x) / r[0])); if (r[1] > 0.5) f.y = Math.max(0, Math.min(1, f.y - (m.clientY - y) / r[1])); x = m.clientX; y = m.clientY; frPaint(f); }
    function up(e){ if (done) return; done = true; removeEventListener('pointermove', go); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); phone.classList.remove('moving'); if (!on) return;
      var eat = function(c){ c.stopPropagation(); c.preventDefault(); }; addEventListener('click', eat, true); setTimeout(function(){ removeEventListener('click', eat, true); }, 0);
      if (e.type === 'pointercancel') frPaint(was); else frKeep(p, was, f); }
    addEventListener('pointermove', go); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  }
  R.lens = {of: function(k){ return LEN[k] || {}; }, set: setLen, all: function(){ return JSON.parse(JSON.stringify(LEN)); }, put: putLens, draw: relen,
            only: function(ks){ Object.keys(LEN).forEach(function(k){ if (ks.indexOf(k) < 0) delete LEN[k]; }); }};
  var extra0 = R.makeExtra; R.makeExtra = function(){ var o = extra0 ? extra0() : {}, l = lensNow(); if (Object.keys(l).length) o.lens = JSON.parse(JSON.stringify(l)); return o; };
  function kept(){ return {lines: TX.lines.filter(function(l){ return /\S/.test(l.t || '') && typeof l.from === 'string' && !!l.from; }), x: TX.x, y: TX.y, size: TX.size, font: TX.font}; }
  function taken(t){ return {lines: (t.lines || []).map(function(l){ return {t: l.t, from: l.from, to: l.to || l.from, r: l.r || 0}; }), x: +t.x || 0.5, y: +t.y || 0.16, size: +t.size || 1, font: known(t.font)}; }
  function known(f){ return /^(clean|bold|type|hand)$/.test(f) || ((window.REEL_FONTS || {}).groups || []).some(function(g){ return g.fonts.some(function(x){ return x.name === f; }); }) ? f : 'clean'; }
  var MOST = 40;
  function changed(before){ if (before !== snap()) { past.push(before); future.length = 0; if (R.step) R.step('tx'); } after(); R.save(); }
  function after(){ $('txUndo').disabled = !past.length; $('txRedo').disabled = !future.length; if ($('txFont')) { if (![].some.call($('txFont').options, function(o){ return o.value === TX.font; })) $('txFont').add(new Option(TX.font, TX.font)); $('txFont').value = TX.font; } if (R.fontNow) R.fontNow(TX.font); draw(); showAt(cur); }
  function room(){ $('txAdd').disabled = TX.lines.length >= MOST; }
  var phone = $('pvPhone'); phone.appendChild(frPill); phone.addEventListener('pointerdown', frDown); phone.addEventListener('dragstart', function(e){ e.preventDefault(); }); phone.addEventListener('load', function(){ frShow(); }, true);
  R.frPoint = function(){ phone.scrollIntoView({behavior: 'smooth', block: 'center'}); frPill.classList.remove('look'); void frPill.offsetWidth; frPill.classList.add('look'); };
  var guide = document.createElement('div'); guide.className = 'txguide'; phone.appendChild(guide);
  var w = document.createElement('div'); w.className = 'txw lk-clean'; w.title = W.tx_move; phone.appendChild(w);
  var knob = document.createElement('i'); knob.className = 'txknob'; phone.appendChild(knob);
  var hint = document.createElement('p'); hint.className = 'say sm'; hint.innerHTML = esc(W.tx_move) + ' <a href="#" id="txBack" hidden>' + esc(W.tx_back) + '</a>';
  var col = document.createElement('div'); col.className = 'txcol'; phone.parentNode.insertBefore(col, phone); col.appendChild(phone); col.appendChild(hint);
  var mk = $('pvMake'), mkRow = mk ? mk.parentNode : null;
  if (mkRow) {
    var fb = document.createElement('div'); fb.className = 'txfont';
    fb.innerHTML = '<span class="wl">' + esc(W.tx_font) + '</span><div class="wrow"><select id="txFont" aria-label="' + esc(W.tx_font) + '">'
      + ['clean', 'bold', 'type', 'hand'].map(function(k){ return '<option value="' + k + '">' + esc(W['tx_' + k]) + '</option>'; }).join('') + '</select></div>';
    mkRow.parentNode.insertBefore(fb, mkRow);
    var note = document.createElement('p'); note.className = 'say sm'; note.textContent = W.tx_capcut; mkRow.after(note);
  }
  var dock = document.createElement('div'); dock.className = 'txdock';
  dock.innerHTML = '<div class="in"><div class="row"><button class="play" id="txPlay" type="button" aria-label="Play">&#9654;</button><span class="time" id="txTime">0:00.0</span>'
    + '<button class="sbtn" id="txAdd" type="button">' + esc(W.tx_add) + '</button>'
    + '<span class="tf" id="txTf"><input type="text" id="txIn" maxlength="80" aria-label="' + esc(W.tx_field) + '"><button class="sbtn" id="txDel" type="button">' + esc(W.tx_del) + '</button></span>'
    + '<span class="sep"></span><button class="sbtn" id="txUndo" type="button" disabled>' + esc(W.tx_undo) + '</button><button class="sbtn" id="txRedo" type="button" disabled>' + esc(W.tx_redo) + '</button>'
    + '<span class="txzoom"><button id="txZo" type="button" aria-label="Zoom out">−</button><input type="range" id="txZ" min="40" max="260" value="118" aria-label="Zoom"><button id="txZi" type="button" aria-label="Zoom in">+</button></span></div>'
    + '<div class="track" id="txTrack"><div class="inner" id="txInner"><div class="ruler" id="txRuler"></div>'
    + '<div class="lane"><span class="lab">' + esc(W.tx_lane) + '</span><div id="txRows"></div></div><div class="lane pcs"><div id="txPcs"></div></div><div class="head" id="txHead"></div></div></div>'
    + '<div class="hint">' + esc(W.tx_hint) + '</div></div>';
  document.body.appendChild(dock);
  function placeDock(){
    if (dock.classList.contains('siminline')) { if (!document.documentElement.classList.contains('stay')) document.body.style.paddingBottom = ''; return; }
    var b = 0; document.querySelectorAll('body > *').forEach(function(e){ if (e === dock) return; var cs = getComputedStyle(e); if (cs.position === 'fixed') { var r = e.getBoundingClientRect(); if (r.bottom >= innerHeight - 2 && r.height < 140 && r.width > innerWidth / 2) b = Math.max(b, r.height); } });
    dock.style.bottom = b + 'px';
    document.body.style.paddingBottom = dock.classList.contains('on') ? (dock.offsetHeight + b + 24) + 'px' : '';
  }
  var watch = $('watch');
  if (watch && 'IntersectionObserver' in window) new IntersectionObserver(function(es){ es.forEach(function(e){ dock.classList.toggle('on', e.isIntersecting && !!plan); placeDock(); }); }, {threshold: .15}).observe(watch);
  var fmt = function(t){ t = Math.round(t * 10) / 10; var m = Math.floor(t / 60), s2 = t - m * 60; return m + ':' + (s2 < 10 ? '0' : '') + s2.toFixed(1); };
  function keyOf(p){ return p.kind === 'photo' ? 'p:' + p.n : 'c:' + (p.id || ''); }
  function idx(k){ return keys.indexOf(k); }
  function span(l){ var a = idx(l.from), b = idx(l.to); if (a < 0) return null; if (b < 0) b = a; return a <= b ? [a, b] : [b, a]; }
  var xs = [], ws = [], wide = 0;
  function lay(){ var x = 0; xs = []; ws = []; if (R.txMin) plan.pieces.forEach(function(p){ var g = R.txMin + p.dur * PX; xs.push(x); ws.push(g); x += g; }); wide = R.txMin ? x : tot * PX; }
  function pieceAtT(t){ for (var i = starts.length - 1; i >= 0; i--) if (t >= starts[i]) return i; return 0; }
  function X(t){ if (!R.txMin || !xs.length) return 10 + t * PX; var i = pieceAtT(t); return 10 + xs[i] + Math.min(1, (t - starts[i]) / (plan.pieces[i].dur || 1)) * ws[i]; }
  function T(x){ if (!R.txMin || !xs.length) return (x - 10) / PX; x -= 10; for (var i = xs.length - 1; i > 0; i--) if (x >= xs[i]) break; return starts[i] + Math.max(0, Math.min(1, (x - xs[i]) / ws[i])) * plan.pieces[i].dur; }
  function L0(i){ return R.txMin ? 10 + xs[i] : 10 + starts[i] * PX; }
  function R0(i){ return R.txMin ? 10 + xs[i] + ws[i] : 10 + (starts[i] + plan.pieces[i].dur) * PX; }
  function pieceAtX(x){ var t = T(x); for (var i = starts.length - 1; i >= 0; i--) if (t >= starts[i]) return i; return 0; }
  function nearStart(x){ var k = 0, d = 1e9; starts.forEach(function(st, j){ var e = Math.abs(L0(j) - x); if (e < d) { d = e; k = j; } }); return k; }
  function nearEnd(x){ var k = 0, d = 1e9; starts.forEach(function(st, j){ var e = Math.abs(R0(j) - x); if (e < d) { d = e; k = j; } }); return k; }
  function fits(a, b, r, skip){ return TX.lines.every(function(l){ if (l === skip || l.r !== r) return true; var s2 = span(l); return !s2 || s2[1] < a || s2[0] > b; }); }
  function freeRow(a, b, skip){ var r = 0; while (!fits(a, b, r, skip)) r++; return r; }
  function closeRows(){ var used = []; TX.lines.forEach(function(l){ if (used.indexOf(l.r) < 0) used.push(l.r); }); used.sort(function(p, q){ return p - q; }); TX.lines.forEach(function(l){ l.r = used.indexOf(l.r); }); }
  var inHand = false, drawLater = false, press_ = false;
  function texts(){ if (R.txTexts) R.txTexts(TX.lines.map(function(l){ return l.t; }), sel); }
  R.txPickText = function(i, only){ if (only) { texts(); return; } var s2 = TX.lines[i] && span(TX.lines[i]); if (!s2) { if (TX.lines[i]) { sel = i; draw(); } return; } sel = i;
    R.pv.stop(); var t = starts[s2[0]] + 0.01; if (R.playAt) R.pv.showAt(t); else R.pv.show(s2[0]); seek(t); typeOn(i, true); };
  function draw(){
    if (!plan) return;
    if (inHand || press_) { drawLater = true; return; }
    lay(); var Wd = wide, lastX = -99;
    $('txInner').style.width = (Wd + 20) + 'px';
    var r = '', st = PX < 22 ? 5 : PX < 44 ? 2 : PX < 96 ? 1 : 0.5; for (var t = 0; t <= tot + 0.001; t += st) if (!R.txMin || (X(t) - lastX >= 52 && (lastX = X(t)))) r += '<span style="left:' + X(t) + 'px">' + fmt(t).replace(/\.0$/, '') + '</span>';
    $('txRuler').innerHTML = r;
    $('txPcs').innerHTML = plan.pieces.map(function(p, i){ var clip = p.kind !== 'photo';
      return '<div class="pc ' + (clip ? 'cl' : 'ph') + (picked === i ? ' pick' : '') + '" data-i="' + i + '" style="left:' + L0(i) + 'px;width:' + Math.max(8, R0(i) - L0(i) - 3) + 'px">'
        + (clip ? (R.clipLook && p.id ? '<img src="' + esc(R.clipLook(p.id).src) + '" alt="" draggable="false">' : '') : '<img src="' + esc(R.pv.photoSrc(p.n)) + '" alt="" draggable="false">') + '<span>' + esc(clip ? (R.clipLook && p.id ? R.clipLook(p.id).name : '▶ ' + W.tx_clip) : W.tx_photo + ' ' + (i + 1)) + '</span>' + (R0(i) - L0(i) >= 42 ? '<u class="eh l"></u>' : '') + (R0(i) - L0(i) >= 20 ? '<u class="eh r"></u>' : '') + '</div>'; }).join('');
    $('txPcs').querySelectorAll('.eh').forEach(function(h){ h.title = W.tx_edge; h.addEventListener('pointerdown', function(ev){ if (ev.button) return; edge(ev, +h.parentNode.dataset.i, h.classList.contains('l') ? 'l' : 'r'); }); });
    var rows = 1; TX.lines.forEach(function(l){ rows = Math.max(rows, l.r + 1); });
    var h = '';
    for (var rr = 0; rr < rows; rr++) {
      h += '<div class="trow">';
      TX.lines.forEach(function(l, i){ if (l.r !== rr) return; var s2 = span(l); if (!s2) return;
        h += '<div class="tb' + (i === sel ? ' sel' : '') + '" data-i="' + i + '" style="left:' + L0(s2[0]) + 'px;width:' + (R0(s2[1]) - L0(s2[0]) - 3) + 'px"><span class="h l"></span>' + esc(l.t) + '<span class="h r"></span><button type="button" class="tbx" title="' + esc(W.tx_del) + '" aria-label="' + esc(W.tx_del) + '">×</button></div>'; });
      h += '</div>';
    }
    $('txRows').innerHTML = h;
    $('txPcs').querySelectorAll('.pc').forEach(function(e){ e.addEventListener('click', function(ev){ ev.stopPropagation(); if (Date.now() - skipClick < 600) return; sel = -1; picked = +e.dataset.i; R.pv.stop();
      if (R.playAt) { var ct = starts[picked] + 0.01; if (ev.detail) ct = Math.max(ct, Math.min(starts[picked] + plan.pieces[picked].dur - 0.05, T(ev.clientX - $('txInner').getBoundingClientRect().left))); R.pv.showAt(ct); seek(ct); draw(); return; }
      R.pv.show(picked); seek(starts[picked] + 0.01); draw(); }); });
    $('txRows').querySelectorAll('.tbx').forEach(function(b){ b.onclick = function(ev){ ev.stopPropagation(); if (ED) typeDone(); sel = +b.parentNode.dataset.i; dropText(); }; });
    $('txRows').querySelectorAll('.tb').forEach(function(e){ e.addEventListener('pointerdown', function(ev){ grab(ev, +e.dataset.i, ev.target.classList.contains('l') ? 'l' : ev.target.classList.contains('r') ? 'r' : 'move'); }); });
    if (R.txDrawn) R.txDrawn(plan, PX, starts, picked);
    $('txTf').classList.toggle('on', sel >= 0 && !!TX.lines[sel]); texts();
    if (sel >= 0 && TX.lines[sel] && document.activeElement !== $('txIn')) $('txIn').value = TX.lines[sel].t;
    $('txHead').style.left = X(cur) + 'px';
    room();
  }
  function edge(ev, i, side){
    ev.preventDefault(); ev.stopPropagation();
    var p = plan.pieces[i], k = keys[i], clip = p.kind !== 'photo', d0 = p.dur, s0 = p.src || 0, x0 = ev.clientX, on = false, done = false, d = d0, s = s0;
    var el = $('txPcs').querySelector('.pc[data-i="' + i + '"]'), left0 = parseFloat(el.style.left), w0 = parseFloat(el.style.width), rest = [], bub = null;
    var vl = clip && R.clipsNow ? (R.clipsNow.videos().filter(function(v){ return v.key === p.key; })[0] || {}).length || 1e9 : 1e9;
    var most = (clip ? (side === 'r' ? vl - s0 : d0 + s0) : 15); if (plan.song && plan.song.length) most = Math.min(most, Math.max(d0, d0 + plan.song.length - plan.song.from - tot));
    function go(m){
      if (m.buttons === 0) { up(m); return; }
      var dx = m.clientX - x0;
      if (!on) { if (Math.abs(dx) < 3) return; on = true; inHand = true; drawLater = false; R.pv.stop(); R.pv.show(i); picked = i; rest = [].filter.call($('txPcs').children, function(e){ return e.dataset.i != null && +e.dataset.i > i || /plusend/.test(e.className); }); $('txPcs').querySelectorAll('.addln,.addtag').forEach(function(e){ e.style.display = 'none'; }); el.classList.add('sizing'); bub = document.createElement('div'); bub.className = 'txbub'; document.body.appendChild(bub); }
      d = Math.max(0.2, Math.min(most, d0 + (side === 'r' ? dx : -dx) / PX));
      var beat = (plan.beats || []).filter(function(b){ return Math.abs(b - p.start - d) < 0.06 && b - p.start >= 0.2 && b - p.start <= most; })[0]; if (beat != null) d = beat - p.start;
      s = side === 'l' ? Math.max(0, s0 + d0 - d) : s0;
      var w = Math.max(10, w0 + (d - d0) * PX); el.style.width = w + 'px'; if (side === 'l') el.style.left = (left0 + w0 - w) + 'px'; else rest.forEach(function(e){ e.style.transform = 'translateX(' + (w - w0) + 'px)'; });
      if (clip) R.pv.frame(p.key, side === 'l' ? s : Math.max(s, s + d - 0.05));
      var r = el.getBoundingClientRect(); bub.textContent = d.toFixed(1) + ' s' + (beat != null ? ' · ' + W.tx_onbeat : ''); bub.style.left = (side === 'l' ? r.left : r.right) + 'px'; bub.style.top = (r.top - 8) + 'px';
    }
    function up(e){
      if (done) return; done = true; removeEventListener('pointermove', go); removeEventListener('pointerup', up); removeEventListener('pointercancel', up);
      if (!on) return; inHand = false; drawLater = false; bub.remove();
      var eat = function(c){ c.stopPropagation(); c.preventDefault(); }; addEventListener('click', eat, true); setTimeout(function(){ removeEventListener('click', eat, true); }, 0);
      if (e.type === 'pointercancel' || Math.abs(d - d0) < 0.03) { draw(); return; }
      var before = snap(); if (R.txWill) R.txWill();
      setLen(k, side === 'l' && clip ? {d: d, s: s} : {d: d}); relen();
      if (R.txDid) R.txDid(k); else changed(before);
    }
    addEventListener('pointermove', go); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  }
  function grab(ev, i, how){
    ev.preventDefault(); ev.stopPropagation(); if (ev.target.closest && ev.target.closest('.tbx')) return;
    if (ED) { var l9 = TX.lines[i]; typeDone(); i = TX.lines.indexOf(l9); if (i < 0) return; } var a9 = document.activeElement; if (a9 && a9 !== document.body && a9.blur) a9.blur(); R.pv.stop();
    var x0 = ev.clientX, y0 = ev.clientY, before = snap(), L = TX.lines[i], s0 = span(L), len = s0[1] - s0[0], last = keys.length - 1;
    sel = i; if (R.txTextOn) R.txTextOn();
    $('txRows').querySelectorAll('.tb').forEach(function(b){ b.classList.toggle('sel', +b.dataset.i === i); });
    $('txTf').classList.add('on'); $('txIn').value = L.t; texts();
    var el = $('txRows').querySelector('.tb[data-i="' + i + '"]'); el.classList.add('drag');
    try { el.setPointerCapture(ev.pointerId); } catch (e) {}
    inHand = true; drawLater = false;
    var left0 = parseFloat(el.style.left), w0 = parseFloat(el.style.width);
    var ghost = document.createElement('div'); ghost.className = 'ghost'; $('txRows').appendChild(ghost);
    var moved = false, done = false, tgt = {a: s0[0], b: s0[1], r: L.r};
    function aim(m){
      if (m.buttons === 0) { up(); return; }
      var dx = m.clientX - x0, dy = m.clientY - y0;
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) moved = true;
      if (how === 'move') { el.style.left = (left0 + dx) + 'px'; el.style.transform = 'translateY(' + dy + 'px)';
        var a = Math.max(0, Math.min(last - len, nearStart(left0 + dx))); tgt = {a: a, b: a + len, r: freeRow(a, a + len, L)}; }
      else if (how === 'l') { var nl = Math.min(left0 + w0 - 20, left0 + dx); el.style.left = nl + 'px'; el.style.width = (w0 - (nl - left0)) + 'px';
        var a2 = Math.min(nearStart(nl), s0[1]); tgt = {a: a2, b: s0[1], r: freeRow(a2, s0[1], L)}; }
      else { el.style.width = Math.max(20, w0 + dx) + 'px'; var b2 = Math.max(nearEnd(left0 + w0 + dx), s0[0]); tgt = {a: s0[0], b: b2, r: freeRow(s0[0], b2, L)}; }
      ghost.style.left = L0(tgt.a) + 'px'; ghost.style.width = (R0(tgt.b) - L0(tgt.a) - 3) + 'px'; ghost.style.top = (tgt.r * 30 + 2) + 'px';
    }
    function up(){
      if (done) return; done = true;
      ['pointermove', 'pointerup', 'pointercancel', 'lostpointercapture'].forEach(function(n){ el.removeEventListener(n, n === 'pointermove' ? aim : up); });
      removeEventListener('pointermove', aim); removeEventListener('pointerup', up); ghost.remove();
      inHand = false; drawLater = false;
      if (!moved) { draw(); R.pv.stop(); R.pv.show(s0[0]); seek(starts[s0[0]] + 0.01); return; }
      if (typeof keys[tgt.a] !== 'string' || typeof keys[tgt.b] !== 'string') { draw(); return; }
      L.from = keys[tgt.a]; L.to = keys[tgt.b]; L.r = tgt.r; closeRows();
      TX.lines.sort(function(p, q){ return p.r - q.r || (idx(p.from) - idx(q.from)); }); sel = TX.lines.indexOf(L);
      changed(before);
    }
    el.addEventListener('pointermove', aim); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up); el.addEventListener('lostpointercapture', up);
    addEventListener('pointermove', aim); addEventListener('pointerup', up);
  }
  $('txTrack').addEventListener('dragstart', function(e){ e.preventDefault(); });
  $('txTrack').addEventListener('pointerdown', function(ev){
    if (ev.target.closest('.tb,.pc') || !plan) return;
    var box = $('txInner').getBoundingClientRect(), done = false;
    function go(m){ if (m.type === 'pointermove' && m.buttons === 0) { up(); return; } var t = Math.max(0, Math.min(tot - 0.01, T(m.clientX - box.left))); R.pv.stop(); if (R.playAt) { R.pv.showAt(t); seek(t); if (R.txSought) R.txSought(t); return; } R.pv.show(pieceAtT(t)); seek(t); }
    function up(){ if (done) return; done = true; removeEventListener('pointermove', go); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); }
    go(ev); sel = -1; draw();
    addEventListener('pointermove', go); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  });
  var lastDown = null, skipClick = 0;
  $('txTrack').addEventListener('pointerdown', function(ev){
    var tr = $('txTrack');
    if (!plan || ev.button > 0 || ev.target.closest('.xout,.addtag,.plusend,.eh') || (ev.target === tr && ev.offsetY >= tr.clientHeight)) return;
    var at = Date.now(), was = lastDown;
    if (was && at - was.at < 450 && Math.abs(ev.clientX - was.x) < 6 && Math.abs(ev.clientY - was.y) < 6) {
      lastDown = null; skipClick = at;
      ev.preventDefault(); ev.stopPropagation();
      if (was.playing) R.pv.stop(); else R.pv.play();
      return;
    }
    lastDown = {at: at, x: ev.clientX, y: ev.clientY, playing: R.pv.playing()};
  }, true);
  $('txTrack').addEventListener('dblclick', function(e){ e.preventDefault(); });
  function toggle(){ if (R.pv.playing()) R.pv.stop(); else R.pv.play(); }
  $('txPlay').onclick = toggle;
  document.addEventListener('keydown', function(e){
    if (e.code !== 'Space' || !dock.classList.contains('on')) return;
    var a = document.activeElement, tag = a && a.tagName; if (/INPUT|TEXTAREA|SELECT/.test(tag) || (a && a.isContentEditable)) return;
    e.preventDefault(); toggle();
  });
  var typing = false;
  $('txIn').addEventListener('focus', function(){ $('txIn').dataset.before = snap(); typing = false; });
  $('txIn').addEventListener('input', function(){ if (sel < 0 || !TX.lines[sel]) return; TX.lines[sel].t = $('txIn').value; typing = true; draw(); showAt(cur); });
  $('txIn').addEventListener('change', function(){ typing = false; if (sel >= 0 && TX.lines[sel] && !TX.lines[sel].t.trim()) { TX.lines.splice(sel, 1); sel = -1; closeRows(); } var b = $('txIn').dataset.before; if (b && b !== snap()) { past.push(b); future.length = 0; if (R.step) R.step('tx'); after(); R.save(); } $('txIn').dataset.before = snap(); });
  $('txDel').onclick = dropText;
  $('txAdd').onclick = function(){
    if (!plan || TX.lines.length >= MOST) return;
    var i = picked >= 0 && picked < keys.length ? picked : pieceAtT(cur), b = snap();
    if (typeof keys[i] !== 'string') return;
    var l = {t: W.tx_new, from: keys[i], to: keys[i], r: 0}; TX.lines.push(l); l.r = freeRow(i, i, l);
    TX.lines.sort(function(p, q){ return p.r - q.r || (idx(p.from) - idx(q.from)); }); sel = TX.lines.indexOf(l);
    changed(b); typeOn(TX.lines.indexOf(l), true); if (ED) ED.fresh = true;
  };
  R.txPast = function(){ return past.length; };
  R.txBack = function(){ if (ED) typeDone(); if (!past.length) return false; $('txUndo').onclick(); return true; }; R.txFwd = function(){ if (!future.length) return false; $('txRedo').onclick(); return true; };
  $('txUndo').onclick = function(){ if (!past.length) return; future.push(snap()); unsnap(past.pop()); sel = -1; after(); relen(); R.save(); };
  $('txRedo').onclick = function(){ if (!future.length) return; past.push(snap()); unsnap(future.pop()); sel = -1; after(); relen(); R.save(); };
  if ($('txFont')) $('txFont').onchange = function(e){ var b = snap(); TX.font = e.target.value; changed(b); };
  function zoomTo(v){ PX = Math.max(+$('txZ').min || 40, Math.min(260, v)); $('txZ').value = PX; draw(); }
  $('txZ').oninput = function(e){ zoomTo(+e.target.value); }; $('txZi').onclick = function(){ zoomTo(PX + 30); }; $('txZo').onclick = function(){ zoomTo(PX - 30); };
  function place(){
    var H = phone.clientHeight || 480;
    w.style.left = (TX.x * 100) + '%'; w.style.top = (TX.y * 100) + '%'; w.style.fontSize = (H * 0.046 * TX.size) + 'px';
    if (w.textContent && !R.pv.playing()) { var r = w.getBoundingClientRect(), p = phone.getBoundingClientRect(); knob.style.left = (r.right - p.left) + 'px'; knob.style.top = (r.bottom - p.top) + 'px'; knob.classList.add('has'); }
    else knob.classList.remove('has');
    $('txBack').hidden = TX.x === 0.5 && TX.y === 0.16 && TX.size === 1;
  }
  function hold(ev, kind){
    ev.preventDefault(); ev.stopPropagation(); R.pv.stop();
    var p = phone.getBoundingClientRect(), x0 = ev.clientX, y0 = ev.clientY, c0 = {x: TX.x, y: TX.y}, s0 = TX.size, before = snap(), done = false;
    var el = kind === 'move' ? w : knob; el.classList.add('held');
    function move(m){
      if (m.buttons === 0) { up(); return; }
      var dx = (m.clientX - x0) / p.width, dy = (m.clientY - y0) / p.height;
      if (kind === 'move') { var nx = Math.min(0.95, Math.max(0.05, c0.x + dx)), ny = Math.min(0.95, Math.max(0.05, c0.y + dy)); if (Math.abs(nx - 0.5) < 0.03) nx = 0.5; guide.classList.toggle('on', nx === 0.5); TX.x = Math.round(nx * 1000) / 1000; TX.y = Math.round(ny * 1000) / 1000; }
      else TX.size = Math.round(Math.min(3, Math.max(0.4, s0 * (1 + (dx + dy) * 3))) * 100) / 100;
      place();
    }
    function up(){ if (done) return; done = true; el.classList.remove('held'); guide.classList.remove('on'); removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); if (before !== snap()) changed(before); }
    addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  }
  w.addEventListener('pointerdown', function(ev){
    var d = ev.target.closest ? ev.target.closest('[data-i]') : null; if (ED && d === ED.d) { ev.stopPropagation(); return; } if (ED) typeDone();
    var n = d ? +d.dataset.i : w.children.length === 1 ? +w.firstChild.dataset.i : -1, x = ev.clientX, y = ev.clientY, two = Date.now() - (w.last || 0) < 400; w.last = Date.now(); hold(ev, 'move');
    addEventListener('pointerup', function(u){ if (n >= 0 && Math.abs(u.clientX - x) + Math.abs(u.clientY - y) < 4) setTimeout(function(){ typeOn(n, two, x, y); }, 0); }, {once: true}); });
  w.addEventListener('dblclick', function(ev){ ev.stopPropagation(); ev.preventDefault(); if (ED) pickAll(); }); w.addEventListener('click', function(ev){ ev.stopPropagation(); });
  knob.addEventListener('pointerdown', function(ev){ hold(ev, 'size'); }); knob.addEventListener('click', function(ev){ ev.stopPropagation(); });
  $('txBack').onclick = function(e){ e.preventDefault(); var b = snap(); TX.x = 0.5; TX.y = 0.16; TX.size = 1; changed(b); };
  function linesAt(i){ return TX.lines.filter(function(l){ var s2 = span(l); return s2 && i >= s2[0] && i <= s2[1]; }).sort(function(p, q){ return p.r - q.r; }); }
  var ED = null;
  function look(){ phone.classList.toggle('txsel', sel >= 0); var own = /^(clean|bold|type|hand)$/.test(TX.font); w.className = 'txw lk-' + (own ? TX.font : 'named') + (w.classList.contains('held') ? ' held' : '') + (ED ? ' typing' : ''); w.style.fontFamily = own ? '' : '"' + TX.font + '","Helvetica Neue",Helvetica,Arial,sans-serif'; if (!own && R.useFont) R.useFont(TX.font); }
  function typeOn(n, all, x, y){
    if (ED) { if (ED.n === n) { if (all) pickAll(); return; } typeDone(); }
    var l = TX.lines[n]; if (!l) return; var s2 = span(l); if (s2 && (showing < s2[0] || showing > s2[1])) { R.pv.showAt ? R.pv.showAt(starts[s2[0]] + 0.01) : 0; showAt(starts[s2[0]] + 0.01); }
    R.pv.stop(); sel = n; draw(); showPiece(showing); var d = w.querySelector('[data-i="' + n + '"]'); if (!d) return;
    ED = {n: n, d: d, before: snap(), l: l}; w.classList.add('typing'); d.className = 'on'; d.contentEditable = 'plaintext-only'; if (d.contentEditable !== 'plaintext-only') d.contentEditable = 'true'; d.spellcheck = false; d.focus();
    var r = null; if (!all && x != null && document.caretRangeFromPoint) r = document.caretRangeFromPoint(x, y); if (r && d.contains(r.startContainer)) { var s = getSelection(); s.removeAllRanges(); s.addRange(r); } else pickAll();
    function roomFor(){ var s = getSelection(), r = s.rangeCount ? s.getRangeAt(0) : null; return 80 - d.textContent.length + (r && d.contains(r.commonAncestorContainer) ? r.toString().length : 0); }
    function whole(t, n){ return t.slice(0, n).replace(/[\ud800-\udbff]$/, ''); }
    function putIn(t){ t = whole(t, Math.max(0, roomFor())); if (t) document.execCommand('insertText', false, t); }
    d.addEventListener('paste', function(e){ e.preventDefault(); e.stopPropagation(); putIn((e.clipboardData ? e.clipboardData.getData('text/plain') : '').replace(/\s+/g, ' ')); });
    d.addEventListener('beforeinput', function(e){
      if (e.isComposing || !/^insert/.test(e.inputType || '') || !e.cancelable) return;
      var t = e.data != null ? e.data : e.dataTransfer ? e.dataTransfer.getData('text/plain') : '', c = t.replace(/\s+/g, ' ');
      if (c === t && t.length <= roomFor()) return; e.preventDefault(); putIn(c); });
    function tidy(){ var v = (d.firstElementChild ? d.innerText : d.textContent).replace(/\s+/g, ' '); v = whole(v, 80); if (d.firstElementChild || d.textContent.length > 80) {
        var s = getSelection(), at = v.length; if (s.rangeCount && d.contains(s.getRangeAt(0).endContainer)) { var q = s.getRangeAt(0).cloneRange(); q.setStart(d, 0); at = Math.min(at, q.toString().length + (d.firstElementChild ? 1 : 0)); }
        d.textContent = v; if (d.firstChild) s.collapse(d.firstChild, Math.min(at, v.length)); } return v; }
    d.addEventListener('compositionend', function(){ if (ED && ED.d === d) d.oninput({}); });
    d.oninput = function(e){ if (!ED || ED.d !== d) return; var v = e && e.isComposing ? whole(d.textContent.replace(/\s+/g, ' '), 80) : tidy(), l = ED.l, n = ED.n; l.t = v; if (/\S/.test(v)) R.saveOnly(); $('txIn').value = v; var b = $('txRows').querySelector('.tb[data-i="' + n + '"]'); if (b) { if (b.childNodes[1] && b.childNodes[1].nodeType === 3) b.childNodes[1].nodeValue = v; else b.insertBefore(document.createTextNode(v), b.childNodes[1]); } texts(); place(); };
    d.onkeydown = function(e){ e.stopPropagation(); if (e.key === 'Enter' || e.key === 'Escape') { e.preventDefault(); d.blur(); } };
    d.onblur = typeDone; if (R.txTextOn) R.txTextOn();
  }
  function pickAll(){ var r = document.createRange(), s = getSelection(); r.selectNodeContents(ED.d); s.removeAllRanges(); s.addRange(r); }
  function typeDone(){ if (!ED) return; var e = ED; ED = null; e.d.onblur = null; var i = TX.lines.indexOf(e.l); if (i >= 0) { e.l.t = e.l.t.trim(); if (!e.l.t) { TX.lines.splice(i, 1); sel = -1; closeRows(); } }
    if (e.fresh && past.length) { if (past[past.length - 1] === snap()) { past.pop(); if (R.unstep) R.unstep('tx'); } after(); R.save(); return; }
    if (e.before !== snap()) changed(e.before); else { draw(); showPiece(showing); } }
  function dropText(){ if (sel < 0 || !TX.lines[sel]) return false; var b = snap(); TX.lines.splice(sel, 1); sel = -1; closeRows(); changed(b); return true; }
  document.addEventListener('keydown', function(e){ if ((e.key !== 'Delete' && e.key !== 'Backspace') || sel < 0 || ED) return; var a = document.activeElement || {}; if (/INPUT|TEXTAREA|SELECT/.test(a.tagName || '') && a.type !== 'range' || a.isContentEditable) return; if (dropText()) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  document.addEventListener('pointerdown', function(e){ press_ = !e.button && !!(e.target.closest && e.target.closest('#txPcs')); }, true);
  function letGo(e){ if (!press_ || e.type === 'pointermove' && e.buttons) return; setTimeout(function(){ if (!press_) return; press_ = false; if (drawLater && !inHand) { drawLater = false; draw(); } }, 0); }
  ['pointerup', 'pointercancel', 'pointermove'].forEach(function(k){ addEventListener(k, letGo, true); });
  document.addEventListener('pointerdown', function(e){ var near = e.target.closest && e.target.closest('.txw [data-i],.txknob,.tb,#simText,#txTf,.txfont,#fontPick'); 
    var inRow = !near && e.target.closest && e.target.closest('.txdock button,.txdock input,.txdock select');
    if (ED && !(near && ED.d.contains(e.target))) { var l0 = ED.l; if (!near || !near.matches('.tb,.txw [data-i]')) { typeDone(); sel = near || inRow ? TX.lines.indexOf(l0) : -1; draw(); showPiece(showing); } } if (sel < 0 || near) return; var a = document.activeElement; if (a && a.id === 'txIn') a.blur();
    if (inRow && sel >= 0) { var held = TX.lines[sel], over = false, done = function(){ if (over) return; over = true; setTimeout(function(){ if (ED || sel < 0 || TX.lines[sel] !== held) return; sel = -1; draw(); if (R.pv.playing()) { look(); w.querySelectorAll('.sel').forEach(function(x){ x.classList.remove('sel'); }); place(); } else showPiece(showing); }, 60); }; addEventListener('pointerup', done, {once: true}); addEventListener('pointercancel', done, {once: true}); return; }
    sel = -1; draw(); showPiece(showing); }, true);
  function showPiece(i){
    showing = i;
    look();
    if (!ED) w.innerHTML = linesAt(i).map(function(l){ var n = TX.lines.indexOf(l); return '<div data-i="' + n + '"' + (n === sel ? ' class="sel"' : '') + '>' + esc(l.t) + '</div>'; }).join('');
    place(); frShow(); setTimeout(frShow, 60);
  }
  function showAt(t){ cur = t; if (plan) showPiece(pieceAtT(t)); $('txHead').style.left = X(t) + 'px'; $('txTime').textContent = fmt(t) + ' / ' + fmt(tot); }
  function seek(t){ showAt(t); }
  R.txPlan = function(j){
    var pk = picked >= 0 ? keys[picked] : null;
    var shownKey = showing >= 0 ? keys[showing] : null;
    plan = j; keys = j.pieces.map(keyOf); starts = j.pieces.map(function(p){ return p.start; }); tot = j.length || 0;
    picked = typeof pk === 'string' ? keys.indexOf(pk) : -1;
    var at = typeof shownKey === 'string' ? keys.indexOf(shownKey) : -1; if (at < 0) at = R.playAt && cur > 0 ? pieceAtT(Math.min(cur, Math.max(0, tot - 0.05))) : 0;
    dock.classList.toggle('on', !!(watch && watch.getBoundingClientRect().top < innerHeight && watch.getBoundingClientRect().bottom > 0));
    placeDock(); cur = at > 0 ? starts[at] + 0.01 : 0; draw(); showAt(cur);
    return at;
  };
  R.txPick = function(i){ picked = i; draw(); };
  R.playAt = function(){ return cur; }; R.txHome = function(){ setTimeout(function(){ R.txSeek0(); }, 0); };
  R.txX = function(i){ return [L0(i), R0(i)]; }; R.txNow = function(){ return cur; }; R.txSeek0 = function(){ showAt(0); $('txTrack').scrollLeft = 0; };
  R.txTime = function(t){ cur = t; var i = pieceAtT(t); if (i !== showing) showPiece(i); $('txHead').style.left = X(t) + 'px'; $('txTime').textContent = fmt(t) + ' / ' + fmt(tot);
    frPill.hidden = true; $('txPlay').innerHTML = '&#10074;&#10074;'; var tr = $('txTrack'), hx = X(t); if (hx > tr.scrollLeft + tr.clientWidth - 40) tr.scrollLeft = hx - 60; };
  R.txPiece = function(i){ if (plan) { showPiece(i); } };
  R.txStop = function(){ $('txPlay').innerHTML = '&#9654;'; place(); frShow(); };
  addEventListener('resize', function(){ place(); placeDock(); });
  R.part({
    fields: function(){ var o = {texts: kept()}, l = lensNow(); if (hadLen) o.lens = l; return o; },
    adopt: function(st, first){
      putLens((st.saved || {}).lens);
      var t = (st.saved || {}).texts;
      var theirs = t && typeof t === 'object' ? taken(t) : null;
      var newer = !first && !!theirs && JSON.stringify(theirs) !== JSON.stringify(kept());
      var onVid = !first && ED ? ED.l : null;
      var mine = onVid ? (typeof onVid.from === 'string' ? onVid : null) : newer && typing && document.activeElement === $('txIn') && sel >= 0 && TX.lines[sel] && /\S/.test(TX.lines[sel].t || '') && typeof TX.lines[sel].from === 'string' ? TX.lines[sel] : null, keep = -1, added = false;
      if (mine) {
        for (var k = 0; k < theirs.lines.length && keep < 0; k++) { var tl = theirs.lines[k]; if (tl.from === mine.from && tl.to === (mine.to || mine.from) && tl.r === (mine.r || 0)) keep = k; }
        if (keep >= 0) { if (onVid && newer) { var w0 = TX; TX = theirs; ED.before = snap(); TX = w0; } theirs.lines[keep].t = mine.t; }
        else if (theirs.lines.length < MOST) { theirs.lines.push({t: mine.t, from: mine.from, to: mine.to || mine.from, r: 0}); keep = theirs.lines.length - 1; added = true; }
      }
      if (theirs && (first || !past.length || newer)) {
        TX = theirs;
        if (keep >= 0 && added) { var ml = TX.lines[keep], ms = span(ml); ml.r = ms ? freeRow(ms[0], ms[1], ml) : 0; }
        if (newer) { past.length = 0; future.length = 0; sel = keep; }
        if (onVid && ED) {
          if (keep < 0) { ED.d.onblur = null; ED = null; }
          else { if (added && newer) { var t9 = TX.lines.pop(); ED.before = snap(); TX.lines.push(t9); } if (newer) ED.fresh = false; ED.l = TX.lines[keep]; ED.n = sel = keep; ED.d.dataset.i = keep; if (newer) R.saveOnly(); }
        } else if (keep >= 0) { $('txIn').dataset.before = snap(); R.save(); }
        if ($('txFont')) $('txFont').value = TX.font;
        if (newer) { $('txUndo').disabled = true; $('txRedo').disabled = true; }
      }
      draw(); if (plan) showAt(cur);
    }
  });
})();
"""


MAKE_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc;
  var TEST = new URLSearchParams(location.search).get('test') === '1';
  var VIBE_WORDS = {beat: W.vibe_word_beat, mixed: W.vibe_word_mixed, calm: W.vibe_word_calm, build: W.vibe_word_build};
  var making = false, jobId = null, pollT = null, fails = 0;
  var btn = $('makeBtn'), out = $('result');
  if (TEST) btn.textContent = W.make_test;
  var BROLL = R.kind === 'broll';
  function enough(){ return BROLL ? !!(R.chosen && R.chosen().length) : !!(R.order && R.order().length); }
  function summary(){
    if (!R.order || !R.song || !R.vibe) return;
    var n = R.order().length, s = R.song(), name = R.songName();
    var songW = s === null ? W.sum_no_song_yet : s === '' ? W.sum_no_song : (name ? esc(name) : W.sum_no_song_yet);
    if (BROLL) {
      var used = R.chosen ? R.chosen().length : 0;
      $('sum').innerHTML = '<b>' + esc(R.fill(W.sum_broll, {n: used, s: used === 1 ? '' : 's'})) + '</b> · ' + songW;
    } else {
      var ft = R.sumExtra ? R.sumExtra() : '';
      $('sum').innerHTML = '<b>' + esc(R.fill(n === 1 ? W.one_photo : W.photos, {n: n})) + ft + '</b> · ' + songW + ' · ' + esc(VIBE_WORDS[R.vibe()] || '');
    }
    if (!making) btn.disabled = !enough();
  }
  R.changed = summary;
  function busy(on){
    making = on;
    if (on) { btn.disabled = true; btn.innerHTML = '<span class="spin"></span> ' + esc(W.making); }
    else { btn.textContent = TEST ? W.make_test : W.make; btn.disabled = !enough(); }
  }
  function into_view(){ out.scrollIntoView({behavior: 'smooth', block: 'center'}); }
  function bad(h3, html){ out.className = 'result on bad'; out.innerHTML = '<h3>' + esc(h3) + '</h3><p>' + html + '</p>'; into_view(); }
  function lines(words){
    return (words || []).map(function(w){ return '<p' + (/^(Your song is only|I left out)/.test(w) ? ' class="leftout"' : '') + '>' + esc(w) + '</p>'; }).join('');
  }
  function show(job){
    clearTimeout(pollT); pollT = null; jobId = null; busy(false);
    if (job.state === 'problem') {
      var p = job.problem || W.went_wrong;
      out.className = 'result on bad';
      out.innerHTML = job.short_song
        ? '<h3>' + esc(W.short_h3) + '</h3><p>' + esc(p) + '</p>' + (/longer song/.test(p) ? '' : '<p>' + W.short_more_html + '</p>')
        : '<h3>' + esc(W.didnt_work_h3) + '</h3><p>' + esc(p) + '</p>';
    } else if (job.dry) {
      out.className = 'result on';
      out.innerHTML = '<h3>' + esc(W.test_h3) + '</h3>' + lines(job.words);
    } else {
      var back = $('back');
      out.className = 'result on';
      out.innerHTML = '<h3>' + esc(R.fill(W.in_capcut_h3, {project: job.project || W.new_reel})) + '</h3>' + lines(job.words) +
        '<p>' + esc(job.capcut_say || W.open_capcut_say) + '</p><div class="acts"><button class="btn main" id="capcut" type="button">' + esc(W.open_capcut) +
        '</button><button class="btn" id="toQueue" type="button">' + esc(W.toq_result) + '</button>' +
        '<a class="btn" id="resultBack" href="' + esc(back.getAttribute('href')) + '">' + esc($('backWords').textContent) + '</a></div><p class="went" id="went"></p><div id="qAsk"></div>';
      $('capcut').onclick = function(){
        R.post('/reel-capcut', {kit: R.kit}).then(function(res){ $('went').textContent = (res.j && res.j.words) || ''; }).catch(function(){});
      };
      if (R.queue) { R.queue.made(); $('toQueue').onclick = function(){ R.queue.add($('toQueue'), $('went'), $('qAsk')); }; }
    }
    into_view();
  }
  function poll(){
    pollT = null;
    if (!jobId) return;
    fetch('/reel-job?' + R.q + '&id=' + encodeURIComponent(jobId), {cache: 'no-store'})
      .then(function(r){ return r.json(); })
      .then(function(j){
        fails = 0;
        var job = j && j.job;
        if (!job || job.id !== jobId) { show({state: 'problem', problem: W.interrupted}); return; }
        if (job.state === 'done' || job.state === 'problem') { show(job); return; }
        pollT = setTimeout(poll, R.data.jobEvery);
      })
      .catch(function(){
        if (++fails > 40) { show({state: 'problem', problem: W.no_server}); return; }
        pollT = setTimeout(poll, R.data.jobEvery * 2);
      });
  }
  function follow(job){
    if (job.state === 'done' || job.state === 'problem') { show(job); return; }
    jobId = job.id; busy(true);
    out.className = 'result on'; out.innerHTML = '<p>' + esc(W.finding_beat) + '</p>';
    clearTimeout(pollT); pollT = setTimeout(poll, R.data.jobEvery);
  }
  btn.onclick = function(){
    if (making) return;
    if (R.song() === null) { bad(W.need_song_h3, W.need_song_html); return; }
    var stop = R.beforeMake ? R.beforeMake() : null;
    if (stop) { bad(stop.h3, stop.html); return; }
    busy(true);
    out.className = 'result on'; out.innerHTML = '<p>' + esc(W.finding_beat) + '</p>';
    var st = R.state() || {}, extra = R.makeExtra ? R.makeExtra() : {}, watched = R.watchExtra ? R.watchExtra() : {};
    var body = {kit: R.kit, stamp: st.stamp, picks: R.order(), song: R.song(), vibe: R.vibe(), test: TEST};
    for (var k in extra) body[k] = extra[k];
    for (var k2 in watched) body[k2] = watched[k2];
    R.flush().then(function(){ return R.post('/reel-make', body); }).then(function(res){
      var j = res.j || {};
      if (j.job && j.job.kind !== 'video') { follow(j.job); return; }
      busy(false); bad(W.didnt_work_h3, esc(j.words || W.went_wrong));
    }).catch(function(){ busy(false); bad(W.didnt_work_h3, esc(W.no_server)); });
  };
  R.part({
    adopt: function(st, first){
      var job = st.job;
      if (first && job && job.kind !== 'video' && (job.state === 'queued' || job.state === 'running') && !making) follow(job);
      summary();
    }
  });
})();
"""

QUEUE_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc, D = R.data;
  var bar = $('toqBar'), adding = false;
  function niceDate(d){ try { return new Date(d + 'T12:00:00').toLocaleDateString('en-US', {weekday: 'long', month: 'short', day: 'numeric'}); } catch (e) { return d; } }
  function cur(){ return R.reels ? R.reels.current() : 'v1'; }
  function label(st){
    var vs = (st && st.versions) || [], me = vs.filter(function(v){ return v.id === cur(); })[0];
    return vs.length > 1 && me ? R.fill(W.q_label, {short: st.short, name: me.name}) : R.fill(W.q_label_one, {short: st ? st.short : ''});
  }
  function queued(q){ var m = q && q.reels && q.reels[cur()]; return m && (m.status === 'green' || m.status === 'posted') ? m : null; }
  function link(q){ return q && q.url ? ' <a href="' + esc(q.url) + '">' + esc(W.q_open) + '</a>' : ''; }
  function done(btn){ btn.textContent = W.q_done; btn.disabled = false; }
  function add(btn, went, ask){
    if (adding) return;
    adding = true; went.textContent = W.q_adding; ask.innerHTML = ''; btn.disabled = true;
    R.fresh().then(function(st){
      var q = (st && st.queue) || {};
      var mine = queued(q);
      if (mine) {
        adding = false;
        went.innerHTML = esc(R.fill(W.q_already, {set: mine.date ? R.fill(W.q_set, {day: niceDate(mine.date)}) : ''})) + link(q);
        done(btn); return;
      }
      if (!q.interval) {
        adding = false; went.textContent = '';
        ask.innerHTML = '<p class="say" style="margin:.4rem 0 .3rem"><b>' + esc(W.q_how) + '</b>' + esc(W.q_how_b) + '</p><div class="acts">' +
          D.rhythms.map(function(t){ return '<button class="btn small" type="button" data-iv="' + esc(t) + '">' + esc(t) + '</button>'; }).join('') + '</div>';
        ask.querySelectorAll('[data-iv]').forEach(function(b){ b.onclick = function(){
          ask.querySelectorAll('[data-iv]').forEach(function(x){ x.disabled = true; });
          R.post('/words-rhythm', {text: b.dataset.iv}).then(function(res){
            if (!res.j || !res.j.ok) { went.textContent = (res.j && res.j.words) || W.q_cant; ask.querySelectorAll('[data-iv]').forEach(function(x){ x.disabled = false; }); return; }
            ask.innerHTML = ''; add(btn, went, ask);
          }).catch(function(){ went.textContent = W.q_cant; ask.querySelectorAll('[data-iv]').forEach(function(x){ x.disabled = false; }); });
        }; });
        btn.disabled = false; return;
      }
      return R.flush().then(function(){
        adding = false; went.textContent = '';
        if (typeof window.putOnCalendar !== 'function') { went.textContent = W.q_cant; btn.disabled = false; return; }
        window.putOnCalendar({kit: R.kit, reel: cur(), onDone: function(res){
          btn.disabled = false;
          if (res && res.day) { went.innerHTML = esc(R.fill(W.q_in, {label: label(st), going: R.fill(W.q_going, {day: niceDate(res.day)})})) + link(q); done(btn); }
          else if (res && res.already) { went.innerHTML = esc(R.fill(W.q_already, {set: ''})) + link(q); done(btn); }
        }});
      });
    }).catch(function(){ adding = false; went.textContent = W.q_cant; btn.disabled = false; });
  }
  function show(st){
    if (!bar) return;
    var made = st && st.made && st.made[cur()];
    bar.hidden = !made;
    var q = st && st.queue, mine = queued(q);
    if (made && mine && !$('went2').textContent) $('toQueue2').textContent = W.q_done; else if (made && !mine && $('toQueue2').textContent === W.q_done) $('toQueue2').textContent = W.toq_btn;
  }
  if (bar) $('toQueue2').onclick = function(){ add($('toQueue2'), $('went2'), $('qAsk2')); };
  var asked = {};
  function askDay(){
    var v = cur(); if (asked[v] || typeof window.putOnCalendar !== 'function') return; asked[v] = true;
    try { window.putOnCalendar({kit: R.kit, reel: v, done: 'reel', onDone: function(res){ if (res && res.day && R.refresh) R.refresh(); }}); } catch (e) {}
  }
  R.queue = {add: add, made: function(){ if (bar) bar.hidden = false; askDay(); }};
  R.part({adopt: show, follow: show});
})();
"""

START_JS = r"""window.Reel.start();"""


def _putday():
    try:
        import ideas_page
        return ideas_page.putday_tag()
    except (Exception, SystemExit):
        return ""


def landing(kit, vid=None):
    rec = load(kit)
    cur = reels.current(rec, REEL_FIRST)
    vid = vid or cur
    kind, why = kinds_of(rec).get(vid), "saved"
    if kind is None and vid == cur and showing_kind(kit) in SHOWING_FOLLOWED:
        kind, why = showing_kind(kit), "seen"
    if kind is None and (state(kit, vid) or {}).get("claude"):
        kind, why = "photos", "pick"
    if kind is None and vid != cur:
        kind, why = "photos", "named"
    if _standing(kit.name):
        return (kind, why, post_address(kit.name, kind, vid)) if kind and vid in _post_reels(kit) else (None, "", kind_address(kit.name))
    if kind in SINGLE_NEEDS_PHOTOS and is_single_kit(kit) and not arrange.sheet_rows(kit):
        kind = None
    if kind is None:
        return None, "", kind_address(kit.name)
    return kind, why, kind_address(kit.name, kind) + ("&reel=" + quote(vid, safe="") if vid != cur else "")


def cmd_open(kit, reel=None):
    listed = arrange.kit_by_name(kit.name)
    if listed is None or listed.resolve() != kit.resolve():
        say(f"STOP: \"{kit.name}\" isn't in Your Content, so the page can't show it.")
        return 1
    vid = None
    if reel:
        vid = _reel_or_stop(kit, reel)
        if vid is None:
            return 1
    if (not arrange.sheet_rows(kit) and is_single_kit(kit) and has_list(kit)
            and not kit_mod.photo_files(kit_mod.photos_dir(kit))):
        pass
    elif not arrange.sheet_rows(kit):
        if kit_mod.sheet(kit) != 0 or not has_list(kit):
            if kit_mod.list_unread(kit):
                return 1
            why = points_gate(kit)
            say(f"STOP: {why}" if why else "STOP: couldn't number this shoot's photos. Are they where the kit says they are?")
            return 1
    got = arrange.make_previews(kit)
    if got.get("cant"):
        say(f"STOP: {got['cant']}")
        return 1
    if got["missing"] or got["failed"]:
        say(f"({got['missing'] + got['failed']} of {got['of']} photos couldn't be read right now; the page will say so.)")
    base = arrange.server_base()
    if not base:
        say("STOP: couldn't start the page server.")
        return 2
    if not got["of"] and is_vault_kit(kit):
        say("No photos in the vault yet. A B-roll reel works from its video clips alone; the other kinds need photos first.")
    elif not got["of"] and is_single_kit(kit):
        say("A single post: one video and no photos. A B-roll reel works from its video alone; the other kinds need photos first.")
    else:
        say(f"{got['of']} photos in the shoot.")
    kind, why, where = landing(kit, vid)
    vs, cur = reel_names(kit)
    name = reels.name_of({"versions": vs}, vid or cur, REEL_FIRST)
    if kind:
        its = KIND_WORDS["kind_%s_b" % kind]
        say({"saved": f"The page opens on {its}, the kind of reel being worked on (\"{name}\").",
             "seen": f"The page opens on {its}, the kind of reel page they had open for this shoot. No kind is saved with the reel yet.",
             "pick": f"The page opens on {its}, where your pick shows. No kind is saved with the reel yet.",
             "named": f"The page opens on {its}. No kind is saved with \"{name}\" yet."}[why])
        if vid and vid != cur:
            say(f"\"{name}\" isn't the reel open on the page right now: the address below opens it.")
    else:
        say("No kind of reel is chosen yet: the address below is the chooser of the four kinds.")
    say("Load the address below exactly as it is. If the page beside the chat is already at that address, don't load it again: "
        "it takes a new pick in by itself.")
    say(base + where)
    return 0


def _reel_or_stop(kit, words):
    vid, why = which_reel(kit, words)
    if vid is None:
        say(f"STOP: {why} Nothing was changed.")
    return vid


def reels_line(vs, cur, shown=None, kinds=None):
    kinds = kinds or {}
    return ", ".join(f"\"{v['name']}\"" + (f" ({KIND_NAMES[kinds[v['id']]]})" if kinds.get(v["id"]) in KIND_NAMES else "")
                     + (" (the one open on the page)" if v["id"] == cur else "")
                     + (" (this one)" if shown and v["id"] == shown and shown != cur else "") for v in vs)


KIND_NAMES = {"bts": "behind the scenes", "photos": "just photos", "broll": "B-roll"}


def cmd_reels(kit, a):
    ask = like = None
    if a.new:
        if getattr(a, "like", None):
            like = _reel_or_stop(kit, a.like)
            if like is None:
                return 1
        ask = {"op": "new", **({"name": a.name} if a.name else {}), **({"kind": a.kind} if getattr(a, "kind", None) else {})}
    elif a.open or a.rename:
        vid = _reel_or_stop(kit, a.open or a.rename)
        if vid is None:
            return 1
        if a.rename and not a.to:
            say("STOP: --rename needs --to \"<the new name>\". Nothing was changed.")
            return 1
        ask = {"op": "switch", "id": vid} if a.open else {"op": "rename", "id": vid, "name": a.to}
    if ask is not None:
        code, out = version_from_page(dict(ask, kit=kit.name))
        if code != 200:
            say(f"STOP: {out.get('words')} Nothing was changed.")
            return 1
    if like is not None:
        _start_like(kit, like, out["current"])
    vs, cur = reel_names(kit)
    kinds = kinds_of(load(kit))
    say(f"{short_name(kit.name)}: {len(vs)} reel{'s' if len(vs) != 1 else ''}: {reels_line(vs, cur, kinds=kinds)}.")
    if ask is not None and ask["op"] != "rename":
        say("The page shows it after a reload (or \"show my reel page\").")
    return 0


def _start_like(kit, like, new):
    with arrange.locked(lock_path(kit)):
        rec, _rows, stamp = sync(kit)
        old = as_reel(rec, like).get("saved")
        if not stamp or not isinstance(old, dict) or reels.current(rec, REEL_FIRST) != new or not isinstance(rec.get("saved"), dict):
            return
        rec["saved"].update({k: copy.deepcopy(old[k]) for k in ("song", "vibe", "direct", "ask", "feel", "photo_ask", "mix") if k in old})
        rec["rev"] = int(rec.get("rev") or 0) + 1
        rec.pop("from", None)
        save(kit, rec)


def photo_note(saved):
    v = (saved or {}).get("photo_ask")
    return v.strip() if isinstance(v, str) else ""


def direct_note(saved):
    v = (saved or {}).get("direct")
    return v.strip() if isinstance(v, str) else ""


def _mine_before(kit, vid):
    saved = as_reel(load(kit), vid).get("saved")
    on_sheet = {x["n"] for x in arrange.sheet_rows(kit)}
    kept = (saved or {}).get("mine_before") if isinstance(saved, dict) else None
    return [y for y in ([p for p in x if isinstance(p, dict) and p.get("n") in on_sheet] for x in kept or [] if isinstance(x, list)) if y]


def _old_direction(kit, kind):
    if kind != "photos" or not reel_simple.on(kind, is_vault_kit(kit) or is_single_kit(kit) or _standing(kit.name), pc_footage()):
        return ""
    return " (written before this page changed: they can't see or change it there now, so ask before you follow it)"


def no_photos_here(kit, vid):
    rec = load(kit)
    kinds = kinds_of(rec)
    if kinds.get(vid) != BROLL_STYLE:
        return None
    vs = reels.listed(rec, REEL_FIRST)
    why = f"\"{reels.name_of({'versions': vs}, vid, REEL_FIRST)}\" is a B-roll reel: clips only, so a photo pick would never show on its page."
    if _standing(kit.name):
        return why + " Make a new single post of photos for them (+ New single post on the Single posts page)."
    others = sorted((v["id"] for v in vs if kinds.get(v["id"]) in ("photos", "bts")), key=lambda i: kinds[i] != "photos")
    names = ", ".join(f"--for-reel \"{reels.name_of({'versions': vs}, i, REEL_FIRST)}\" ({KIND_WORDS['kind_%s_b' % kinds[i]]})" for i in others)
    return (why + (f" This shoot's reels with photos: {names}. Save the pick for the one they mean, or start a new one:" if others
                   else " Start a reel for the photos first:")
            + f" reel_page.py reels \"{kit.name}\" --new --kind photos, then save the pick again.")


def cmd_note(kit, reel=None):
    vid = None
    if reel:
        vid = _reel_or_stop(kit, reel)
        if vid is None:
            return 1
    st = state(kit, vid)
    if st is None:
        say("STOP: couldn't read this shoot's numbered list (kit.py sheet makes it). Nothing was changed.")
        return 1
    several = len(st["versions"]) > 1
    name = reels.name_of({"versions": st["versions"]}, st["current"], REEL_FIRST)
    say(f"{st['short']}  ({kit.name})")
    for_reel = ""
    why = no_photos_here(kit, st["current"])
    if why and (st.get("kind") == BROLL_STYLE or style_of(st["saved"] or {}) == BROLL_STYLE):
        ask = str((st["saved"] or {}).get("ask") or "").strip()
        say(f"  \"{name}\" is a B-roll reel: only clips, no photos to pick." + ("" if st["current"] == st["on_page"] else " It is not the reel open on the page."))
        say("  Their note for it, word for word:" if ask else "  No note for it: choose the best moments.")
        for ln in ask.splitlines():
            say("    " + ln)
        say(f"  \"Edit my B-roll\": when the clips are chosen, `reel_page.py direct \"{kit.name}\" --reel \"{name}\" --clips <ids, in play order>`.")
        return 0
    if why:
        say(f"STOP: {why} Nothing was changed.")
        return 1
    if not several:
        say("  This shoot has one reel. The pick is for it.")
    elif st["current"] == st["on_page"]:
        say(f"  The pick is for \"{name}\", the reel open on the page ({len(st['versions'])} reels: {reels_line(st['versions'], st['on_page'])}).")
    else:
        on = reels.name_of({"versions": st["versions"]}, st["on_page"], REEL_FIRST)
        say(f"  NOTE: the line names \"{name}\", but the reel open on the page is \"{on}\". The pick is for \"{name}\" only: "
            f"save it with --for-reel, then `reel_page.py open \"{kit.name}\" --reel \"{name}\"` prints the address that opens it. "
            f"Nothing of \"{on}\" changes.")
        for_reel = f' --for-reel "{name}"'
    if several and not reel:
        say("  (If the line they pasted names another reel, run this again with --reel \"<that name>\".)")
    note = photo_note(st["saved"])
    if note:
        say("  Their note for this reel's photos, word for word:")
        for ln in note.splitlines():
            say("    " + ln)
        say("  Pick only what the note allows. It is theirs: follow it exactly, never widen it. If no photo in the "
            "shoot fits it, or you can't tell which photos it means, say so and ask; don't fill in with photos it leaves out.")
    elif not is_vault_kit(kit):
        say("  No note for this reel's photos: choose from the whole shoot, the way curating.md says.")
    if is_vault_kit(kit):
        n = len(st["photos"])
        say(f"  This is the vault: {n:,} photo{'' if n == 1 else 's'} from every shoot, each under the vault's own number.")
        if note:
            say("  Narrow first. When the note names something that can be found (a person, a shoot, what is in the photo), run "
                "vault.py find \"<the note's own words>\" --photos, then draw only those: "
                "vault.py relist --sheets --only \"<the numbers find printed>\" (48 to a sheet). Look at those sheets and pick from them. "
                "If find comes back with nothing, or the note names nothing findable, say so and ask, or look at the whole vault's sheets.")
        else:
            say(f"  No note for this reel's photos: choose from the whole vault, the way curating.md says. Tell them first how many "
                f"photos you are about to look through ({n:,}), then vault.py relist --sheets draws them all, 48 to a sheet.")
    if direct_note(st["saved"]):
        say("  Their direction for how this reel should go (\"Edit my reel ... and follow my direction\" is reel_page.py direct):"
            + _old_direction(kit, st.get("kind")))
        for ln in direct_note(st["saved"]).splitlines():
            say("    " + ln)
    have = ",".join(str(x["n"]) + x["h"] for x in st["claude"])
    say(f"  Your pick for this reel so far: {have or '(none yet)'}")
    say(f"  Save the pick, for this reel only: kit.py picks \"{kit.name}\" --reel <numbers, in play order, no Longer or Quicker marks>{for_reel}")
    return 0


def cmd_show(kit, reel=None):
    vid = None
    if reel:
        vid = _reel_or_stop(kit, reel)
        if vid is None:
            return 1
    st = state(kit, vid)
    if st is None:
        say("STOP: couldn't read this shoot's numbered list. Nothing was changed.")
        return 1
    saved = st["saved"] or {}
    say(f"{st['short']}  ({kit.name})")
    kind = st.get("kind")
    opens = landing(kit, vid)[0]
    say(f"  Kind: {KIND_NAMES[kind] if kind else 'not chosen yet (the page opens on ' + (KIND_NAMES[opens] if opens else 'the chooser of the four kinds') + ')'}")
    if len(st["versions"]) > 1:
        say(f"  This shoot's reels: {reels_line(st['versions'], st['on_page'], st['current'], kinds={v['id']: v.get('kind') for v in st['versions']})}. "
            f"What follows is \"{reels.name_of({'versions': st['versions']}, st['current'], REEL_FIRST)}\"."
            + ("" if st["current"] != st["on_page"] else " Name another with --reel \"<its name>\"."))
    say(f"  Claude's order: {','.join(str(x['n']) + x['h'] for x in st['claude']) or '(none yet)'}")
    if saved:
        whose = "their own order" if saved.get("mine") else "the assistant's order"
        if saved.get("mine") and not saved.get("picks"):
            whose = "clips only, no photos" if kind == BROLL_STYLE else "nothing put in yet"
        say(f"  On the page: {whose}")
        for x in reversed([x for x in _mine_before(kit, vid) if _marked(x) != _marked(saved.get("picks"))]):
            say(f"  An order of their own from before, kept: {_order_text(x)}"
                " (if they want it back: kit.py picks with this line, exactly as printed)")
    else:
        say("  On the page: nothing saved yet")
    say(f"  The order Make my reel uses: {current_picks(kit, vid) or '(none yet)'}")
    sid = saved.get("song")
    songs = list_songs(kit)
    if songs:
        say("  Songs in the shoot: " + "; ".join(f"{x['name']} ({'a screen recording' if x['kind'] == 'video' else 'a song'}, {x['where']}, id {x['id']})"
                                                + (" <- picked" if x["id"] == sid else "") for x in songs))
    if sid is None:
        say("  Song: not picked on the page yet")
    elif sid == "":
        say("  Song: No song (they'll add music in Instagram)")
    else:
        s = song_by_id(kit, sid)
        say(f"  Song: {s['path'].name} ({'a screen recording, its sound' if s['kind'] == 'video' else 'a song'}, in the {s['where']} folder)"
            if s else "  Song: the one they picked is not there anymore")
    vibe = saved.get("vibe")
    say(f"  Vibe: {WORDS['vibe_' + vibe + '_b'] if vibe in VIBES else 'not picked on the page yet'}"
        + ("" if vibe in VIBES else f" (Make my reel would use {WORDS['vibe_' + default_vibe() + '_b']})"))
    mix = settled(saved)
    if mix:
        at = settled_start(kit, saved)
        say(f"  The timing and the part of the song saved with it (make uses them): timing {mix['v'] + 1} (--variation {mix['v']}), "
            + (f"the song from {at:.1f} s" if at is not None else "the song from its start"))
    rec = as_reel(load(kit), vid)
    ms = moments_of(rec)
    foot = saved.get("footage")
    if foot is True:
        style = style_of(saved)
        clips = chosen_clips(saved, ms)
        say(f"  Footage: yes, {KIND_WORDS['kind_broll_b'] + ' (clips only, no photos)' if style == BROLL_STYLE else WORDS['style_' + style + '_b']}, "
            f"{len(clips)} clip{'s' if len(clips) != 1 else ''} selected" + (f" ({', '.join(clips)})" if clips else ""))
    else:
        say("  Footage: " + ("Just photos" if foot is False else "not chosen on the page yet"))
    vids = list_videos(kit)
    if vids or ms:
        say(("  Its videos, where they are" if is_pointing(kit) else "  In the Footage folder") + f": {len(vids)} video{'s' if len(vids) != 1 else ''}"
            + (f" ({', '.join(v['name'] for v in vids)})" if vids else "") + f"; moments: {len(ms)}"
            + (f", {sum(1 for m in ms if m.get('by') == 'you')} of them theirs" if ms else ""))
    if (st.get("pts") or {}).get("words"):
        say(f"  Where its photos and videos are: {st['pts']['words']}")
    looks = foot_work(kit) / "looks"
    n_looks = sum(1 for x in _listing(looks) if re.fullmatch(r"look(?: \d+)?", x)) if looks.is_dir() else 0
    if n_looks:
        mine = sum(1 for m in ms if m.get("by") != "you")
        say(f"  Footage looks (footage.py scan): {n_looks}; Claude's moments on the page: {mine}")
    if photo_note(saved):
        say(f"  Their note for this reel's photos (reel_page.py note): {' / '.join(photo_note(saved).splitlines())}")
    if saved.get("ask") or saved.get("feel"):
        say(f"  Their notes for the footage look: {saved.get('ask') or '(none)'}; the feel: {saved.get('feel') or '(none)'}")
    if direct_note(saved):
        say(f"  Their direction for how this reel should go (reel_page.py direct sets it up): {' / '.join(direct_note(saved).splitlines())}"
            + _old_direction(kit, kind))
    for k, what in (("timing_ask", "Their timing note (timing_fix.py)"), ("likes_ask", "What they'd change about the photos (style_notes.py add keeps it)")):
        v = saved.get(k)
        if isinstance(v, str) and v.strip():
            say(f"  {what}: {' / '.join(v.strip().splitlines())}")
    ons = saved.get("onscreen") if isinstance(saved.get("onscreen"), dict) else None
    if ons and str(ons.get("text") or "").strip():
        say(f"  Words on screen (B-roll): \"{' '.join(str(ons['text']).split())}\", {ONSCREEN_WORDS.get('os_' + str(ons.get('font')), ons.get('font'))}, "
            f"{ONSCREEN_WORDS.get('os_' + str(ons.get('style')), ons.get('style'))}, at {ons.get('x')}, {ons.get('y')} of the screen, size {ons.get('size')}")
    made = [m for m in (rec.get("made") or []) if isinstance(m, dict)]
    if len(st["versions"]) > 1:
        made = [m for m in made if made_for(m) == st["current"]]
    projects = [m for m in made if m.get("project")]
    videos = [m for m in made if isinstance(m.get("video"), str) and m["video"]]
    if projects:
        last = projects[-1]
        mix = (f" (mix {int(last['variation']) + 1}" + (f", the song from {float(last['song_start']):.1f} s" if isinstance(last.get("song_start"), (int, float)) else "") + ")"
               if isinstance(last.get("variation"), int) else "")
        say(f"  Reels made from the page: {len(projects)}, the newest \"{last.get('project')}\"{mix}")
    if videos:
        say(f"  Videos saved from the page (Save my video, in this shoot's Reels folder): {len(videos)}, the newest \"{videos[-1]['video']}\""
            + (f" ({float(videos[-1]['seconds']):.1f} seconds)" if isinstance(videos[-1].get("seconds"), (int, float)) else ""))
    q = st.get("queue") or {}
    inq = [v["name"] for v in st["versions"] if (q.get("reels") or {}).get(v["id"], {}).get("status") in ("green", "posted")]
    if inq:
        say("  In the posting queue: " + ", ".join(f'"{n}"' for n in inq))
    say(f"  Saved {st['rev']} time{'s' if st['rev'] != 1 else ''}")
    return 0


def cmd_make(kit, a):
    vid = None
    if getattr(a, "reel", None):
        vid = _reel_or_stop(kit, a.reel)
        if vid is None:
            return 1
    st = state(kit, vid)
    if st is None:
        say("STOP: couldn't read this shoot's numbered list. Nothing was made.")
        return 1
    saved = st["saved"] or {}
    picks = current_picks(kit, vid)
    broll = saved.get("footage") is True and style_of(saved) == BROLL_STYLE
    if not picks and not broll:
        say("STOP: there's no order for this reel yet: pick the photos first (kit.py picks --reel), or they put them in order on the page.")
        return 1
    if len([x for x in picks.split(",") if x]) > MAX_PICKS:
        say("STOP: " + OUR_WORDS["too_many"])
        return 1
    if not a.dry_run:
        with arrange.locked(lock_path(kit)):
            one = as_reel(load(kit), vid)
        foot = saved.get("footage") is True
        why = make_gate(kit, one, {"picks": picks, "footage": foot, "clips": chosen_clips(saved, moments_of(one)) if foot else None})
        if why:
            say(f"STOP: {why} Nothing was made.")
            return 1
    vibe = saved.get("vibe") if saved.get("vibe") in VIBES else default_vibe()
    ask = {"picks": picks, "vibe": vibe, "dry": bool(a.dry_run), "stamp": st["stamp"]}
    if len(st["versions"]) > 1:
        ask["reel"] = st["current"]
        say(f"(Making \"{reels.name_of({'versions': st['versions']}, st['current'], REEL_FIRST)}\", one of this shoot's {len(st['versions'])} reels.)")
    if saved.get("footage") is True:
        style = style_of(saved)
        with arrange.locked(lock_path(kit)):
            ms = moments_of(as_reel(load(kit), vid))
        clips = chosen_clips(saved, ms)
        if not clips:
            say("STOP: footage is on for this reel, but no clips are selected on the page (Use, under Your clips in step 1). "
                "They select them there, or choose Just photos.")
            return 1
        ask.update(footage=style, clips=clips)
        if saved.get("layout") and not broll:
            ask["layout"] = saved["layout"]
    if isinstance(saved.get("lens"), dict) and saved["lens"]:
        ask["lens"] = saved["lens"]
    mix, own_start = settled(saved), False
    if mix:
        ask["variation"] = mix["v"]
    if getattr(a, "variation", None) is not None:
        if a.variation < 0 or a.variation > MIX_MOST:
            say(f"STOP: --variation is a mix number from 0 to {MIX_MOST}. Nothing was made.")
            return 1
        ask["variation"] = int(a.variation)
    if getattr(a, "song_start", None) is not None:
        if not 0 <= a.song_start <= 36000:
            say("STOP: --song-start is where the song starts, in seconds. Nothing was made.")
            return 1
        ask["song_start"] = float(a.song_start)
    if a.capcut_song:
        ask["capcut_song"] = a.capcut_song
    elif a.no_song or saved.get("song") == "":
        ask["song"] = ""
    elif saved.get("song"):
        if song_by_id(kit, saved["song"]) is None:
            say("STOP: " + WORDS["song_gone"])
            return 1
        ask["song"] = saved["song"]
    else:
        say("STOP: no song is picked on the page yet. The song is theirs to pick there (Add my music, or No song); pass --no-song only when they have said no song.")
        return 1
    if ask.get("song") and "song_start" not in ask and settled_start(kit, saved) is not None:
        ask["song_start"], own_start = settled_start(kit, saved), True
    if a.hook:
        ask["hook"] = a.hook
    if a.name:
        ask["name"] = a.name
    t0 = time.time()
    g = _hold_make_lock(t0 + MAKE_LIMIT)
    if g is None:
        say("STOP: another reel is still being made on this computer. Try again in a moment.")
        return 2
    try:
        res = _make(kit, ask, "chat" + os.urandom(4).hex(), t0)
        if own_start and res.get("past"):
            say("(The part of the song saved with this reel is past the song's end now, so the song plays from its start.)")
            del ask["song_start"]
            res = _make(kit, ask, "chat" + os.urandom(4).hex(), t0)
    finally:
        if g != "none":
            this_computer.unlock(g)
            g.close()
    if res.get("state") != "done":
        say("STOP: " + str(res.get("problem") or WORDS["went_wrong_make"]))
        return 1
    for w in res.get("words") or []:
        say(w)
    if not a.dry_run and res.get("project"):
        say(f"Made: {res['project']}")
        if res.get("capcut_say") and res["capcut_say"] != WORDS["open_capcut_say"]:
            say(res["capcut_say"])
    return 0


def cmd_direct(kit, a):
    vid = None
    if getattr(a, "reel", None):
        vid = _reel_or_stop(kit, a.reel)
        if vid is None:
            return 1
    if a.style is None and a.clips is None and a.order is None and not getattr(a, "plays", None):
        say("STOP: say what to set up: --plays, or --style, --clips and/or --order. Nothing was changed.")
        return 1
    st = state(kit, vid)
    if st is None:
        say("STOP: couldn't read this shoot's numbered list. Nothing was changed.")
        return 1
    which = vid or st["current"]
    saved = st["saved"] or {}
    kind = st.get("kind") or (showing_kind(kit) if which == st["on_page"] else None)
    broll = style_of(saved) == BROLL_STYLE or kind == BROLL_STYLE
    if broll and (a.style is not None or a.order is not None or a.clips is None):
        say("STOP: this is a B-roll reel: only clips, no photos and no style. Give it --clips alone. Nothing was changed.")
        return 1
    if a.style is not None and a.style not in STYLES:
        say(f"STOP: no style called \"{a.style}\". Pick one of: {', '.join(STYLES)}. Nothing was changed.")
        return 1
    if kind == "photos" and (a.style is not None or a.clips is not None or getattr(a, "plays", None)):
        say("STOP: this is a Just photos reel, which has no clips and no style. Set the photos' order alone (--order). Nothing was changed.")
        return 1
    with_clips = kind == "bts" or a.style is not None or a.clips is not None
    style = BROLL_STYLE if broll else a.style if a.style is not None else style_of(saved)
    with arrange.locked(lock_path(kit)):
        rec_now = as_reel(load(kit), vid)
    ms = moments_of(rec_now)
    ids = {m["id"] for m in ms}
    clips = None
    if a.clips is not None:
        clips = [str(x).strip() for x in a.clips if str(x).strip()]
        bad = [c for c in clips if c not in ids]
        if bad:
            say(f"STOP: no clip \"{bad[0]}\" in this reel (its clips: {', '.join(sorted(ids)) or 'none yet'}). Nothing was changed.")
            return 1
        if len(set(clips)) != len(clips):
            say("STOP: a clip is named twice. Each clip plays once. Nothing was changed.")
            return 1
        most = STYLE_MAX.get(style, MAX_CLIPS)
        if len(clips) > most:
            say(f"STOP: {KIND_WORDS['kind_broll_b'] if broll else WORDS['style_' + style + '_b']} uses at most {most} clip{'s' if most != 1 else ''}, and {len(clips)} were named. Nothing was changed.")
            return 1
        if not clips:
            say("STOP: --clips names no clip. Nothing was changed.")
            return 1
    plays = None
    if getattr(a, "plays", None):
        if broll or a.clips is not None or a.order is not None:
            say("STOP: --plays is the whole reel by itself, for a behind the scenes reel: leave out --clips and --order. Nothing was changed.")
            return 1
        toks = [t for x in a.plays for t in x.replace(",", " ").split()]
        clips = [t for t in toks if MOMENT_ID.fullmatch(t)]
        photo_toks = [t for t in toks if not MOMENT_ID.fullmatch(t)]
        bad = [c for c in clips if c not in ids]
        if bad or len(set(clips)) != len(clips) or not clips or len(clips) > MAX_CLIPS or not photo_toks or any(not re.fullmatch(r"[0-9]+[+-]?", t) for t in photo_toks):
            say(f"STOP: --plays is clip ids and photo numbers in play order, each once, up to {MAX_CLIPS} clips" + (f" (no clip \"{bad[0]}\" in this reel)" if bad else "") + ". Nothing was changed.")
            return 1
        a.order = ",".join(photo_toks)
        plays = ["c:" + t if MOMENT_ID.fullmatch(t) else "p:%d" % int(t.rstrip("+-")) for t in toks]
        style, with_clips = "backforth", True
    order_text = None
    if a.order is not None:
        nums, marks = kit_mod.parse_reel(a.order)
        if not nums:
            say("STOP: --order is the photo numbers in play order, like 7,2,11,4. Nothing was changed.")
            return 1
        on_sheet = {p["n"] for p in st["photos"]}
        bad = [n for n in nums if n not in on_sheet]
        if bad:
            say(f"STOP: no photo numbered {bad[0]} on the sheet. Nothing was changed.")
            return 1
        if len(set(nums)) != len(nums):
            say("STOP: a photo is in that order twice. Nothing was changed.")
            return 1
        if len(nums) > MAX_PICKS:
            say("STOP: " + OUR_WORDS["too_many"] + " Nothing was changed.")
            return 1
        order_text = ",".join(f"{n}{marks.get(str(n), '')}" for n in nums)
    have = ",".join(str(x["n"]) + x["h"] for x in st["claude"])
    sv_now = copy.deepcopy(rec_now.get("saved"))
    pick = order_text is not None and (order_text != have or (isinstance(sv_now, dict) and to_assistant_pick(
        sv_now, [{"n": n, "h": marks.get(str(n), "")} for n in nums], assistants_orders(kit, which, rec_now)))
        or bool(marks) and bool(assistants_orders(kit, which, rec_now)))
    if pick:
        cmd = [sys.executable, str(HERE / "kit.py"), "picks", kit.name, "--reel", order_text, "--for-reel", which]
        r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        if r.returncode != 0:
            say("STOP: the order could not be saved: " + (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else "STOP: the order could not be saved.")
            return 1
    with arrange.locked(lock_path(kit)):
        rec, rows, stamp = sync(kit)
        if not rows:
            say("STOP: couldn't read this shoot's numbered list. The style and clips were not changed.")
            return 1
        with reels.turned(rec, which, REEL_LIVE, REEL_FIRST):
            sv = dict(rec.get("saved") if isinstance(rec.get("saved"), dict) else {})
            new = dict(sv)
            if with_clips:
                new["style"] = style
                new["footage"] = True
            elif kind == "photos":
                new["kind"] = kind
            if clips is not None:
                sel = dict(sv.get("sel") if isinstance(sv.get("sel"), dict) else {})
                sel[style] = list(clips)
                new["sel"] = sel
                new["inorder"] = True
            if a.style is not None or clips is not None or order_text is not None:
                new.pop("layout", None)
                new.pop("lens", None)
            if plays:
                new["layout"] = plays
            if order_text is not None:
                new["mine"] = False
            changed = new != sv
            if changed:
                new["updated"] = time.time()
                rec["saved"] = new
        if changed:
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            _stamp_names(rec, rows, stamp)
            save(kit, rec)
    name = reels.name_of({"versions": st["versions"]}, which, REEL_FIRST)
    used = clips if clips is not None else chosen_clips(dict(saved, style=style), ms)
    what = (f"{KIND_WORDS['kind_broll_b'] if broll else WORDS['style_' + style + '_b']}, {len(used)} clip{'s' if len(used) != 1 else ''}"
            + (f" ({', '.join(used)})" if used else "")) if with_clips else KIND_WORDS["kind_photos_b"]
    say(f"Set up \"{name}\": {what}" + (f", the photos {order_text}" if order_text is not None else "")
        + ("" if changed or pick else " (as it was already; nothing written)")
        + ". The page shows it by itself.")
    loved = reel_simple.finished(kit, which, getattr(a, "why", None))
    if loved and with_clips and not broll:
        nums = {int(x.rstrip("+-")) for x in (order_text or have).split(",") if x}
        left = [n for n in loved if n not in nums]
        say(f"  While they waited they tapped photos they love: {', '.join(map(str, loved))}."
            + (f" Not in the reel yet: {', '.join(map(str, left))}. Look at those, and put in the ones that fit (run this again)." if left else " All of them are in."))
    return 0


def hard_link(src, dst):
    try:
        src, dst = Path(src), Path(dst)
        if not src.is_file() or src.is_symlink() or dst.exists() or dst.is_symlink():
            return None
        if src.stat().st_dev != dst.parent.stat().st_dev:
            return None
        os.link(str(src), str(dst))
        return dst.name
    except OSError:
        return None


def shoot_clip(folder, cid):
    if not isinstance(folder, str) or not folder or not isinstance(cid, str) or not MOMENT_ID.fullmatch(cid):
        return None, NOT_UNDERSTOOD
    shoot = arrange.kit_by_name(folder)
    if shoot is None:
        return None, VAULT_OUR_WORDS["vault_not_in"]
    rec = load(shoot)
    for _vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
        if not isinstance(d, dict):
            continue
        for m in moments_of(d):
            if m["id"] == cid and _from_of(m) is None:
                name = Path(re.sub(r"^Footage/", "", str(m.get("video") or ""))).name
                if is_pointing(shoot):
                    import kit_points
                    got = kit_points.file_of(shoot, vname=name)
                    if got["path"] is None:
                        return None, (got["words"] if got["state"] != "none" else VAULT_OUR_WORDS["vc_video_gone"])
                    return m, got["path"]
                vp = shoot / FOOTAGE / name
                if not name or not vp.is_file():
                    return None, VAULT_OUR_WORDS["vc_video_gone"]
                return m, vp
    return None, WORDS["moment_gone"]


def library_clip_moments(rec, clips):
    ms = rec.get("moments") if isinstance(rec.get("moments"), list) else []
    rec["moments"] = ms
    have = {m.get("id") for m in ms if isinstance(m, dict)}
    out = []
    for c in clips or ():
        video = "Footage/" + str(c["dst"])
        start, end = round(float(c["start"]), 2), round(float(c["end"]), 2)
        if any(isinstance(m, dict) and m.get("video") == video and m.get("start") == start and m.get("end") == end for m in ms):
            continue
        mid = ""
        while not mid or mid in have:
            mid = "u1-" + os.urandom(3).hex()
        have.add(mid)
        label = " ".join(str(c.get("label") or "").split())[:200]
        named = bool(c.get("named")) and bool(label)
        m = {"id": mid, "video": video, "start": start, "end": end, "photo": None,
             "label": label if named else WORDS["your_pick_at"].replace("{t}", mmss(start)), "keep": True, "by": "you", "set": True}
        if named:
            m["named"] = True
        ms.insert(sum(1 for x in ms if x.get("by") == "you"), m)
        out.append(mid)
    return out


def cmd_from_library(kit, a):
    if not _standing(kit.name):
        say("STOP: " + OUR_WORDS["lib_not_single"])
        return 1
    which, post, why = library_post(kit, a)
    if a.which:
        if post is None:
            say("NONE" + (": " + why if why else ""))
            return 0
        if post.get("design"):
            say("POST %s | %s | %s | design %s" % (post["id"], post.get("name") or "", post.get("kind") or "", post["design"]))
            return 0
        say("POST %s | %s | %s | reel %s" % (post["id"], post.get("name") or "", post.get("kind") or "",
                                             reels.name_of(load(kit), which, REEL_FIRST)))
        return 0
    if post is None:
        say("STOP: " + why)
        return 1
    ids = [x for x in (a.ids or []) if isinstance(x, str) and x.strip()]
    why = None if post.get("design") or all(x.startswith("c:") for x in ids) else no_photos_here(kit, which)
    if why:
        say(f"STOP: {why} Clips from the library can go in this one. Nothing was changed.")
        return 1
    lays = None
    if getattr(a, "layouts", None):
        import design as _design
        try:
            lays = _design._read_layouts(a.layouts)
            if not isinstance(lays, list) or not lays or not all(isinstance(p_, dict) and isinstance(p_.get("photos"), list) for p_ in lays):
                raise ValueError("the layouts are a list of {\"layout\": ..., \"photos\": [\"p12\", ...]}")
            lays = [{"layout": p_.get("layout"), "photos": [("p%d" % i) if type(i) is int else str(i).strip() for i in p_["photos"]]} for p_ in lays]
        except ValueError as e:
            say(f"STOP: {e}. Nothing was changed.")
            return 1
        flat = [i for p_ in lays for i in p_["photos"]]
        if ids and [i for i in ids if not i.startswith("c:")] != flat:
            say("STOP: --ids and the layouts' photos differ: give the photos in the layouts only. Nothing was changed.")
            return 1
        ids = flat
    a.lib_layouts = lays
    if not ids:
        say("STOP: --ids names at least one library item (p12, or c:<shoot's folder>:<clip id>). Nothing was changed.")
        return 1
    import library_page
    link_into0 = library_page.link_into

    def link_into(kit_name, some, sub):
        try:
            got = link_into0(kit_name, some, sub) or []
        except (Exception, SystemExit) as e:
            raise _LibraryTrouble(str(e) or e.__class__.__name__)
        return [g for g in got if isinstance(g, dict) and plain_file_name(g.get("name"))]
    try:
        if post.get("design"):
            return _from_library_design(kit, a, post, ids, link_into)
        return _from_library(kit, a, which, post, ids, link_into)
    except _LibraryTrouble as t:
        say("STOP: " + (str(t) or OUR_WORDS["lib_nothing"]) + " Nothing more was changed.")
        return 1


class _LibraryTrouble(Exception):
    pass


def plain_file_name(name):
    return (isinstance(name, str) and name.strip() == name and name not in ("", ".", "..")
            and "/" not in name and "\\" not in name and "\x00" not in name)


def _norm_words(t):
    return " ".join(str(t or "").split()).casefold()


def library_post(kit, a):
    try:
        import single_posts
        mine = single_posts.own_posts(single_posts.load_posts(kit)["posts"])
    except (Exception, SystemExit):
        return None, None, OUR_WORDS["lib_not_single"]
    rec = load(kit)
    live = {vid for vid, _d in reels.each(rec, REEL_LIVE, REEL_FIRST)}
    posts = [p for p in mine if p.get("reel") and p["reel"] in live]
    dnotes = _design_notes(kit)
    posts += [p for p in mine if p.get("design") and p.get("kind") in ("carousel", "stories") and p["design"] in dnotes]

    def listing(ps):
        return " ".join("%s (%s, id %s)" % (p.get("name") or "?", p.get("kind") or "?", p["id"]) for p in ps)
    if getattr(a, "post_id", None):
        got = [p for p in posts if p["id"] == a.post_id]
        if not got:
            return None, None, "No single post has the id %s. The single posts: %s" % (a.post_id, listing(posts) or "none")
        return got[0].get("reel"), got[0], ""
    if getattr(a, "post", None):
        got = [p for p in posts if _norm_words(p.get("name")) == _norm_words(a.post)]
        if len(got) == 1:
            return got[0].get("reel"), got[0], ""
        if not got:
            return None, None, "No single post is called %s. The single posts: %s" % (a.post, listing(posts) or "none")
        return None, None, ("More than one single post is called %s: %s. Name it by its id with --post-id."
                            % (a.post, listing(got)))
    cur = reels.current(rec, REEL_FIRST)
    words = _norm_words(getattr(a, "for_words", ""))
    if words:
        notes = {}
        for vid, d in reels.each(rec, REEL_LIVE, REEL_FIRST):
            sv = d.get("saved") if isinstance(d, dict) and isinstance(d.get("saved"), dict) else {}
            notes[vid] = _norm_words(sv.get("photo_ask"))
        got = [p for p in posts if (notes.get(p["reel"]) if p.get("reel") else _norm_words(dnotes.get(p["design"]))) == words]
        if len(got) > 1:
            got = [p for p in got if p.get("reel") == cur] or got
        if len(got) == 1:
            return got[0].get("reel"), got[0], ""
        if not got:
            return None, None, "No single post saved those words under Let the Assistant choose."
        return None, None, ("More than one single post saved those words: %s. Name it by its id with --post-id."
                            % listing(got))
    got = [p for p in posts if p.get("reel") == cur]
    if got:
        return cur, got[0], ""
    return None, None, OUR_WORDS["lib_not_single"]


def _design_notes(kit):
    out = {}
    try:
        import design
        for k in (design.CAROUSEL, design.STORIES):
            for d in design.list_designs(kit, k):
                out[d["id"]] = str(d.get("ask") or "")
    except (Exception, SystemExit):
        pass
    return out


def _from_library_design(kit, a, post, ids, link_into):
    import design
    import single_posts
    kind = design.STORIES if post.get("kind") == "stories" else design.CAROUSEL
    did = post["design"]
    photo_ids = [x for x in ids if not x.startswith("c:")]
    if not photo_ids:
        say("STOP: " + OUR_WORDS["lib_design_photos"])
        return 1
    moves, placed, name_of = [], [], {}
    for got in link_into(kit.name, photo_ids, "Photos") or []:
        if isinstance(got, dict) and got.get("name"):
            lib = list(got.get("from_ids") or [got.get("from_id") or ""])
            moves.append({"done": True, "into": "Photos", "dst": got["name"], "from": "library", "lib": lib})
            placed.append(got["name"])
            for i in lib:
                name_of[str(i)] = got["name"]
    if not moves:
        say("STOP: " + OUR_WORDS["lib_nothing"])
        return 1
    listed = {Path(x["file"]).name for x in arrange.sheet_rows(kit)}
    if any(n not in listed for n in placed):
        kit_mod.sheet(kit, quick=True)
    try:
        single_posts.added(kit, {"id": post["id"], "ask": {"piece": "design:" + did}, "moves": moves}, join_reel=False)
    except (Exception, SystemExit) as e:
        say(f"STOP: the files are in the Single posts kit but couldn't join the post ({e.__class__.__name__}). Running the same command again is safe; if it stops again, tell them in one plain line.")
        return 1
    by_name = {Path(x["file"]).name: x["n"] for x in arrange.sheet_rows(kit)}
    nums = [by_name[n] for n in placed if n in by_name]
    if not nums:
        say("STOP: the photos are in the post but couldn't be numbered. Nothing was laid out.")
        return 1
    layouts = None
    if getattr(a, "lib_layouts", None):
        layouts = []
        for p_ in a.lib_layouts:
            ph = [by_name.get(name_of.get(i, "")) for i in p_["photos"]]
            if None in ph:
                say("STOP: the photos are in the post, but one of the layouts' photos couldn't be found in it. Nothing was laid out.")
                return 1
            layouts.append({"layout": p_["layout"], "photos": ph})
        nums = [n for p_ in layouts for n in p_["photos"]]
    state, words, _d = design.fill(kit, nums, did, bool(getattr(a, "replace", False)), kind, layouts)
    if state == "problem":
        say("STOP: the photos are in the post, but " + words)
        return 1
    say("Added to the single post %s: %d photo%s (numbered %s), for \"%s\". %s" % (
        post.get("name") or did, len(nums), "" if len(nums) == 1 else "s", ", ".join(str(n) for n in nums),
        a.for_words or "", words))
    say("The page shows them in a moment, in the post's own " + ("stories." if kind == design.STORIES else "slides."))
    return 0


def _clip_keys(kit, which):
    try:
        for vid, d in reels.each(load(kit), REEL_LIVE, REEL_FIRST):
            if vid == which:
                return {(m.get("video"), m.get("start"), m.get("end")) for m in (d.get("moments") or [])
                        if isinstance(m, dict)}
    except (Exception, SystemExit):
        pass
    return set()


def _from_library(kit, a, which, post, ids, link_into):
    import single_posts
    kind = post.get("kind")
    photo_ids = [x for x in ids if not x.startswith("c:")] if kind != "broll" else []
    clip_ids = [x for x in ids if x.startswith("c:")] if kind != "photos" else []
    moves, clips = [], []
    placed_photos = []
    if photo_ids:
        for got in link_into(kit.name, photo_ids, "Photos") or []:
            if isinstance(got, dict) and got.get("name"):
                moves.append({"done": True, "into": "Photos", "dst": got["name"], "from": "library", "lib": [got.get("from_id") or ""]})
                placed_photos.append(got["name"])
    if clip_ids:
        for got in link_into(kit.name, clip_ids, "Footage") or []:
            if not isinstance(got, dict) or not got.get("name"):
                continue
            fids = [str(x) for x in (got.get("from_ids") or []) if isinstance(x, str) and x.startswith("c:")]
            fids = fids or [str(got.get("from_id") or "")]
            clip = []
            for fid in fids:
                _c, _sep, rest = fid.partition(":")
                folder, _sep2, cid = rest.rpartition(":")
                m, _why = shoot_clip(folder, cid)
                if m:
                    clip.append({"dst": got["name"], "start": m["start"], "end": m["end"], "label": m.get("label") or "",
                                 "named": bool(m.get("named")) or (bool(m.get("label")) and not str(m.get("label")).startswith(PICK_AT))})
            moves.append({"done": True, "into": "Footage", "dst": got["name"], "from": "library", "lib": fids, "clips": clip})
            clips += clip
    if not moves:
        say("STOP: " + OUR_WORDS["lib_nothing"])
        return 1
    listed = {Path(x["file"]).name for x in arrange.sheet_rows(kit)}
    if any(n not in listed for n in placed_photos):
        kit_mod.sheet(kit, quick=True)
    before = _clip_keys(kit, which)
    try:
        single_posts.added(kit, {"id": post["id"], "ask": {"piece": "reel:" + which}, "moves": moves})
    except (Exception, SystemExit) as e:
        say(f"STOP: the files are in the Single posts kit but couldn't join the post ({e.__class__.__name__}). Running the same command again is safe; if it stops again, tell them in one plain line.")
        return 1
    added = []
    if clips:
        with arrange.locked(lock_path(kit)):
            rec, rows, stamp = sync(kit)
            if not stamp:
                say("STOP: couldn't read this kit's numbered list. The clips were not added to the reel.")
                return 1
            with reels.turned(rec, which, REEL_LIVE, REEL_FIRST):
                added = library_clip_moments(rec, clips)
                if added:
                    rec["moments_at"] = time.time()
            if added:
                rec["rev"] = int(rec.get("rev") or 0) + 1
                _stamp_names(rec, rows, stamp)
                save(kit, rec)
    want = {("Footage/" + str(c["dst"]), round(float(c["start"]), 2), round(float(c["end"]), 2)) for c in clips}
    added = sorted(k for k in (_clip_keys(kit, which) - before) if k in want)
    nums = []
    if placed_photos:
        by_name = {Path(x["file"]).name: x["n"] for x in arrange.sheet_rows(kit)}
        nums = [by_name[n] for n in placed_photos if n in by_name]
        if nums:
            st = state(kit, which)
            have = ",".join(str(x["n"]) + x["h"] for x in (st or {}).get("claude") or [])
            want = ",".join(str(n) for n in nums)
            if want != have:
                cmd = [sys.executable, str(HERE / "kit.py"), "picks", kit.name, "--reel", want, "--for-reel", which]
                r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=120)
                if r.returncode != 0:
                    say("STOP: the photos are in the post but the order could not be saved: " + ((r.stdout + r.stderr).strip().splitlines() or ["?"])[-1])
                    return 1
    say("Added to the single post %s: %d photo%s (numbered %s) and %d clip%s, for \"%s\"." % (
        post.get("name") or which, len(nums), "" if len(nums) == 1 else "s", ", ".join(str(n) for n in nums) or "none",
        len(added), "" if len(added) == 1 else "s", a.for_words or ""))
    say("The page shows them in a moment: the photos as the Assistant's pick, the clips under Your clips for this reel.")
    return 0


def cmd_set_aside(kit):
    with arrange.locked(lock_path(kit)):
        rec, how = None, None
        try:
            rec, how = _strict(kit)
        except RecordUnreadable as e:
            if not e.damaged:
                say("STOP: " + e.words)
                return 2
        if how == "prev":
            _put_back(kit, rec)
            say("This shoot's reels were put back from the last good save. The damaged file is kept beside it. Nothing else was changed.")
            return 0
        if how is not None:
            say("This shoot's reel record reads fine. Nothing to set aside, nothing changed.")
            return 0
        save(kit, {"v": 1})
    say("Done. The damaged record is kept in this shoot's hidden folder (its name starts reel-page.damaged-), and the "
        "reel page opens afresh: the reels chosen on it have to be chosen again. Reels already made are still in "
        "CapCut and in the Reels folder. No photo, video or song was touched.")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    op = sub.add_parser("open", help="get the page ready and print its address, on the last line")
    op.add_argument("words")
    op.add_argument("--reel", help="another of the shoot's reels, by name (without it: the one being worked on)")
    sh = sub.add_parser("show")
    sh.add_argument("words")
    sh.add_argument("--reel", help="another of the shoot's reels, by name (without it: the one being worked on)")
    rl = sub.add_parser("reels", help="the shoot's reels; start a new one, open another, or rename one")
    rl.add_argument("words")
    rl.add_argument("--new", action="store_true", help="start a new reel (the one being worked on is kept as it is)")
    rl.add_argument("--name", help="with --new: its name (without it: Reel 2, Reel 3...)")
    rl.add_argument("--kind", choices=KINDS, help="with --new: which kind of reel it is (bts: behind the scenes, photos, broll); without it, the page's chooser asks")
    rl.add_argument("--like", help="with --new: a reel whose song, pace and note the new one starts with (its name)")
    rl.add_argument("--open", help="work on this reel (its name)")
    rl.add_argument("--rename", help="rename this reel (its name now)")
    rl.add_argument("--to", help="with --rename: the new name")
    nt = sub.add_parser("note", help="before picking a reel's photos: which reel the pick is for, and their note for it")
    nt.add_argument("words")
    nt.add_argument("--reel", help="the reel the line they pasted names (without it: the one being worked on)")
    m = sub.add_parser("make", help="Claude's own Make my reel: the page's order, song and vibe")
    m.add_argument("words")
    m.add_argument("--reel", help="another of the shoot's reels, by name (without it: the one being worked on)")
    m.add_argument("--capcut-song", help="a song from CapCut's music (only when they asked for it, after the licence note)")
    m.add_argument("--hook", help="words on the first photo, when they asked for them")
    m.add_argument("--name", help="another name for the CapCut project (a second take)")
    m.add_argument("--no-song", action="store_true", help="no song, whatever the page has")
    m.add_argument("--dry-run", action="store_true")
    m.add_argument("--variation", type=int, help="which mix (0 is the first; the watch step's \"Mix 2\" is 1); without it, the one saved with the reel, or the next one when none is")
    m.add_argument("--song-start", type=float, help="where the song starts, in seconds (the watch step's Another part of this song); without it, the part saved with the reel")
    dr = sub.add_parser("direct", help="Edit my reel ... and follow my direction: the style, the clips and the order for a reel, in one go")
    dr.add_argument("words")
    dr.add_argument("--reel", help="the reel the line they pasted names (without it: the one being worked on)")
    dr.add_argument("--style", help="first (Moment first), reveal (The reveal), backforth (Back and forth) or bookends")
    dr.add_argument("--clips", nargs="*", help="the clips' ids, in the order they play (reel_page.py show lists them)")
    dr.add_argument("--order", help="the photos in play order, like 7,2,11,4 (plain numbers; a + or - after one is taken, and is only ever the photographer's own Longer or Quicker)")
    dr.add_argument("--plays", nargs="*", help="the whole reel in play order, clips and photos together, like m8-dc4548 m7-c81b1a 68 m1-b70573 1 7 (in place of --style, --clips and --order)")
    dr.add_argument("--why", help="one or two plain sentences on how it was put together; the page shows them")
    ed = sub.add_parser("editing", help="tell the page where the whole edit is, while they wait")
    ed.add_argument("words")
    ed.add_argument("--reel")
    ed.add_argument("--step", required=True, choices=["watch", "photos", "build", "done"])
    fl = sub.add_parser("from-library", help="Pick from my library: library items into a single post's reel, as the Assistant's pick")
    fl.add_argument("words")
    fl.add_argument("--post", help="the single post's name (refused when two posts share it: use --post-id)")
    fl.add_argument("--post-id", dest="post_id", help="the single post's own id (single_posts.py list, or --which)")
    fl.add_argument("--which", action="store_true", help="only say which single post saved these words (--for): POST ... or NONE; changes nothing")
    fl.add_argument("--for", dest="for_words", default="", help="their words, as the line they pasted has them")
    fl.add_argument("--ids", nargs="+", default=[], help="library ids in play order: p12, s:<Single posts kit>:<n>, c:<shoot's folder>:<clip id>")
    fl.add_argument("--layouts", help="a carousel or stories post: your layouts with library ids, as JSON or a file: [{\"layout\": \"cs-4\", \"photos\": [\"p12\", \"p30\", \"p41\", \"p7\"]}, ...]")
    fl.add_argument("--replace", action="store_true", help="with --layouts: lay out a post whose slides already have photos (a plain one) anew; its words stay")
    sa = sub.add_parser("set-aside", help="(only on their yes) a reel record that is damaged, with no earlier save to put back: keep it aside and start the shoot's reel page afresh")
    sa.add_argument("words")
    j = sub.add_parser("job", help="(the page server's own) make the reel a page asked for")
    j.add_argument("kit")
    j.add_argument("--id", required=True)
    a = ap.parse_args()
    if a.cmd == "job":
        kit = Path(a.kit)
        if not (kit / ".kit" / "kit.json").is_file() or not JOB_ID.fullmatch(a.id):
            return 2
        return cmd_job(kit, a.id)
    import fresh
    fresh.announce()
    if a.cmd == "from-library" and a.which:
        try:
            import single_posts
            none_yet = not single_posts.standing_kits()
        except (Exception, SystemExit):
            none_yet = True
        if none_yet:
            say("NONE: no single post yet (there is no Single posts kit). The words are the library page's own line.")
            return 0
    kit = kit_mod.find_kit(a.words)
    try:
        if a.cmd == "set-aside":
            return cmd_set_aside(kit)
        with arrange.locked(lock_path(kit)):
            rec0, how0 = _strict(kit)
            if how0 == "prev":
                _put_back(kit, rec0)
        if kit.name in _PUT_BACK_NOW:
            say("NOTE: the newest save of this shoot's reels couldn't be read, so it was put back from the last good "
                "save (the damaged file is kept beside it). Tell them, and ask them to look that the reel is how they left it.")
        if a.cmd == "open":
            return cmd_open(kit, a.reel)
        if a.cmd == "make":
            return cmd_make(kit, a)
        if a.cmd == "reels":
            return cmd_reels(kit, a)
        if a.cmd == "note":
            return cmd_note(kit, a.reel)
        if a.cmd == "editing":
            return reel_simple.cmd_editing(kit, a)
        if a.cmd == "direct":
            return cmd_direct(kit, a)
        if a.cmd == "from-library":
            return cmd_from_library(kit, a)
        return cmd_show(kit, a.reel)
    except arrange.Busy:
        say("STOP: this shoot's reel page is being written by something else right now. Nothing was changed. Try again in a moment.")
        return 2
    except RecordUnreadable as e:
        say("STOP: " + e.words)
        if e.damaged:
            say("  The file is damaged and there is no earlier save beside it. With their yes, "
                f"`reel_page.py set-aside \"{kit.name}\"` keeps the damaged file aside and starts this shoot's reel page afresh.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
