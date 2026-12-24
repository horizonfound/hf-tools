#!/usr/bin/env python3
"""+ New post kit: adding photos is like Lightroom, everywhere (Nicole's v35, sections 2 and 3; screenshots 02, 03).

Nicole: "you should be able to add 1 photo, you should be able to add 10 photos... just like you would in
Lightroom... You don't have to do a full folder." ONE box, on any page that includes /box.js and calls

    open_new_kit_box({mode: 'kit' | 'single' | 'add' | 'vault', kit: '<a post kit's folder name>', make: 'reel' |
                      'carousel' | 'stories', kind: '<a single post's kind>', piece: 'reel' | 'talk' | 'design:<id>',
                      onDone: fn})
    (`piece`, with mode 'add' on the standing Single posts kit only: whose page asked, so what comes in joins THAT
    single post: single_posts.piece_now)

    kit      a new post kit: drag photos and videos in, Choose photos (any number, from anywhere), Choose a folder
             (everything in it ticked; untick what you don't want); the name fills in from the folder and can be
             changed; Make my post kit. `make`: the page it opens on (the home page's Create a reel box), else the
             post kit itself
    add      the same box adds photos and videos to a post kit that is there (`kit`)
    vault    the same box adds to My vault. Since her v35 section 4 the vault POINTS at files where they are
             (VAULT_POINTS; vault.point, vault_points.py): what was chosen with Choose photos / Choose a folder is
             pointed at and nothing is copied until it is used. A file that was DRAGGED in has no place of its own
             the Assistant can point at (a page is only ever given its bytes), so that one is copied into the
             vault's own Photos / Footage, checked, as before.
    single   Single posts (her section 3; single_posts.py): no folder button, no name; "What do you want to make?"

HOW THE FILES REACH THE ASSISTANT WITHOUT A PATH ON THE PAGE. Two ways in, one tray:
  (a) Choose photos / Choose a folder open the computer's OWN window (this_computer.pick_files / pick_folder). The
      paths stay on this computer's side, in the tray's record; the page is given an id, a file name and a small
      preview for each (GET /box-thumb). Nothing is copied until Make: the originals are read where they are, once.
  (b) A drag gives a web page the file's BYTES and never its path (a browser's own rule). So a dragged file is sent
      to this computer's own page server (127.0.0.1) in pieces of CHUNK bytes: each piece carries its place in the
      file and its own SHA-256 (the page works it out; the server checks it before a byte is kept, and takes a
      piece only at exactly the place the file has reached, so a piece sent twice or out of order changes
      nothing), written straight to a hidden staging folder on the computer's own disk (~/.studio/box/<tray>/
      staged), never held whole in memory. Room is checked first. A dragged file over DROP_MOST is refused with a
      line that says to use Choose photos for it (a big video would be written twice: staging, then the post kit).
      From there a staged file is one more original: it is placed by the same checked copy, and our own staged
      scratch copy is cleared once its copy is in and checked.

THE COPY (Make my post kit / Add / Start my ...), the backup's way, as new_shoot.py and one_video.py:
    COPIED, never moved: what they chose is only read (a link is followed first, so what is checked is what is
    copied); finished photos (JPEG, HEIC, PNG, WebP) go to the kit's Photos, videos (.mov, .mp4, .m4v) to its
    Footage (a single post's talking video to Talking); anything else is named and left where it is;
    checked: posts.copy_checked (a hash while writing to a partial name, put in place, read back and compared); a
    copy that does not match is set aside (.kit/copies-set-aside) and named, never left as the photo;
    never over a file, and nothing twice: the same bytes already in the folder under ANY name are "already in"
    (found by size first, so a file is read only when one of exactly its size is there); a name taken by different
    bytes is left alone and the new one comes in under a free name ("name (2).jpg"); My vault never takes a photo it
    already has from a shoot's post kit (vault.py's rule);
    the log first: <the Assistant folder>/.studio/box-adds.json (the version before beside it) says what will be
    copied where before the first byte is written AND before a new kit's folder is made, and each copy's hash as it goes;
    what can't be reached is SAID and waited for: a chosen file that is not where it was when its copy comes (a
    drive unplugged) is never passed over: the box says how many are in and which are not, the run stays in the log
    as "waiting", and the button again, the next box of any kind, or `finish` brings it in once it is back, when it is
    still the file that was chosen (v26 drive safety, N22: its size and first megabyte are in the log). Another file
    at its place is never taken for it, and that is said;
    room first: the drive must hold it all with ROOM_SPARE left over, or nothing is written;
    safe to run twice: a tray made again goes back to the run it made (what is in is left as it is);
    a run cut off part way is finished by the next run of any tray (finish_unfinished: it still knows where every
    file was; one whose originals are out of reach just then is kept, not given up, until WAIT_KEEP), and a kit
    that was being made is never left marked as "making";
    a new kit is made (once its run is in the log) under a hidden name with its own mark and then given its name in
    one step, and its record is written at once (with "making"), so the kit appears first, with a bar, while the
    photos come in;
    a name that is taken asks for another, in the box, before anything is copied;
    one copy at a time on this computer (a lock).

Routes (the posting server hands them over; every POST behind arrange.guard, every GET refuses another website
and any other Host; never a path in an answer):
    GET  /box.js                       the box itself: its look, its markup and open_new_kit_box (new_kit_box_js.py)
    POST /box-open  {mode, kit?, piece?}   a new tray: {ok, tray, mode, title, talking_ok, ...}
    POST /box-choose {tray, what}      "photos" | "folder": the computer's own window, then the tray as the page draws it
    POST /box-drop-start {tray, name, size}   a dragged file is coming: {ok, id} (room and the cap checked first)
    POST /box-drop?tray=&id=&at=&sha=  the next piece of it (application/octet-stream)
    GET  /box-thumb?tray=&id=          a small JPEG of a chosen photo
    POST /box-make  {tray, ticked, name?, make?, kind?}   start the copy (detached): {ok, state}
    GET  /box-status[?tray=]           what the page follows: {state, words, done, of, name, kit, go}; with no
                                       tray, every kit being made right now: {making: [{kit, name, done, of}]}
    and single_posts.py's own (GET /single-posts, /single-posts-data, /single-cover; POST /single-rename, /single-open)

Commands (the page server runs `job`; the others are for a person or the chat):
    new_kit_box.py job <tray>                    the detached copy of one tray
    new_kit_box.py new "<name>" <files or folders...> [--for reel|carousel|stories]    the chat's way: a new post kit
    new_kit_box.py add "<post kit>" <files or folders...>     the chat's way: add photos and videos to a post kit
    new_kit_box.py single <kind> <files...>      the chat's way: a single post (photos | bts | talking | broll | carousel | stories)
    new_kit_box.py finish                        finish any run that was cut off
    new_kit_box.py mend                          the box's own log is damaged and it said so: carry on (mend_log)
"""
import argparse
import contextlib
import errno
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import new_shoot  # noqa: E402
import posts  # noqa: E402
import addons  # noqa: E402
import record_file  # noqa: E402  (v26 drive safety: the log is saved whole with it)
import studio_file  # noqa: E402
import this_computer  # noqa: E402

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
BOX = HOME / "box"                      # the trays: <tray>/tray.json, job.json, staged/, thumbs/ (the computer's own disk)
LOCK = HOME / "box.lock"                # one copy at a time
LOG_NAME = "box-adds.json"              # in the Assistant folder's hidden .studio, beside new-shoots.json
LOG_PREV = "box-adds.prev.json"
RUN_MARK = "box-run"                    # <kit>/.kit/box-run: the id of the run that MADE this kit (a new kit only)
MODES = ("kit", "single", "add", "vault")
MAKES = ("reel", "carousel", "stories")
PHOTO_EXTS = tuple(sorted(posts.PHOTO))
VAULT_POINTS = True                     # My vault through the box: chosen files are pointed at (vault.point), never copied
COPIES_FOR_TESTS = "STUDIO_BOX_COPIES_FOR_TESTS"    # ours (kit points): only a test sets it, to make an OLDER kit (one that holds copies)
KIT_POINTS = True                       # ours (kit points): a NEW post kit points at what was chosen where it is (kit_points.py); nothing is copied
ADD_TO_OLDER_KIT = "copy"               # ours (kit points), theirs to decide: + Add photos on a kit that already holds copies still copies.
                                        # A note, not a switch: the other way (one kit with both copies and pointers) is not built.
VIDEO_EXTS = (".mov", ".mp4", ".m4v")   # the videos the reel pages play (reel_page.VIDEO_EXTS; a test holds them equal)
TRAY_ID = re.compile(r"[0-9a-f]{16}")
ITEM_ID = re.compile(r"[0-9a-f]{10}")
SHA = re.compile(r"[0-9a-f]{64}")
CHUNK = 4 << 20                         # a dragged file comes in pieces of this many bytes
CHUNK_CAP = CHUNK + 1024                # the most one piece's body may be
DROP_MOST = 2 << 30                     # ours: a dragged file over 2 GB is refused, with the line that says to use Choose photos
TRAY_MOST = 2000                        # the most files one box holds
NAME_MOST = new_shoot.NAME_MOST
FILE_NAME_MOST = 150
ROOM_SPARE = 1 << 30                    # 1 GB left free on a drive after what is written to it
THUMB = 320                             # the long edge of a tile's small picture
JOB_LOCK = "job.lock"                   # T51 (v26 drive safety): <tray>/job.lock, held for as long as that tray's job runs
HEAD_SECONDS = 2.0                      # N22 (v26 drive safety), ours: the most a choice of files waits while their first megabytes are read
TRAY_KEEP = 2 * 86400                   # a tray nobody has touched for this long is cleared (our own scratch only)
SAVE_EVERY = 10
KIT_NEEDS_PHOTO = True                  # theirs to confirm: a new post kit needs at least one photo (a video alone is a single post)
WAIT_KEEP = 30 * 86400                  # ours: a run still waiting for its originals after this long is given up (what is in is in)
STOP_FOR_TESTS = "STUDIO_BOX_STOP_FOR_TESTS"    # only a test sets it: the job ends, hard, after this many copies
POST_CAP = 60000                        # /box-make's body: up to TRAY_MOST ids
_PICKING = threading.Lock()             # one of the computer's windows at a time from this server

# Hers (UPDATE-v35 sections 2 and 3, mock-ups/post-kits.html), whole.
WORDS = {
    "kit_title": "New <em>post kit</em>",
    "kit_lede": ("Add the finished photos and videos from your shoot. One, ten or all of them. Add your behind the scenes clips and "
                 "any videos from this shoot too. They become behind the scenes reels, B-roll and stories. Your files are never moved or "
                 "changed."),   # v38 section 4 (Nicole, Dec 2): "add all of your behind the scenes footage here, add any videos"
    "lab": "Your photos and videos",
    "drop": "Choose your photos and videos",                           # v37: no dragging in (Nicole, Dec 2)
    "drop_choose": "Use Add photos and videos, so the Assistant can find your photos where they are. It's opening now.",
    "choose_photos": "Add photos and videos",   # v41 (Nicole, Dec 14): it adds videos too; was "Choose photos"
    "choose_folder": "Choose a folder",
    "kit_tip": "A folder adds everything in it, and you can untick any you don't want.",
    "selected": "{on} of {of} selected",
    "select_all": "Select all",
    "select_none": "Select none",
    "add_more": "Add more",
    "name_lab": "Name",
    "name_empty": "Add photos first",
    "name_new": "New shoot",
    "name_tiny": "You can change it any time.",
    "kit_go": "Make my post kit",
    "to_single_ask": "Just one thing, not a whole shoot?",
    "to_single": "Make a single post instead",
    "single_title": "Single <em>post</em>",
    "single_lede": "Add a video you just took or a few photos, from anywhere on your computer. No shoot or folder needed.",
    "single_tip": "A video you just took, a few clips, a handful of photos.",
    "make_lab": "What do you want to make?",
    "make_reel": "A reel",
    "make_or": "Or",
    "m_photos": "Just photos", "m_photos_small": "Your photos, cut on the beat.",
    "m_bts": "Behind the scenes", "m_bts_small": "Video clips mixed with your photos.",
    "m_talking": "Talking to camera", "m_talking_small": "You talk, and it cuts the video for you.",
    "m_broll": "B-roll", "m_broll_small": "Only video clips, cut on the beat.",
    "m_carousel": "Carousel", "m_carousel_small": "Photos to swipe through.",
    "m_stories": "Stories", "m_stories_small": "Made for your stories.",
    "start": "Start",
    "start_my": "Start my {what}",
    "what_photos": "photo reel", "what_bts": "behind the scenes reel", "what_talking": "talking reel",
    "what_broll": "B-roll reel", "what_carousel": "carousel", "what_stories": "stories",
    "to_kit_ask": "Photos from a whole shoot?",
    "to_kit": "Make a post kit instead",
    "bringing": "Bringing your photos in. You can keep working.",
    "bringing_v": "Bringing your videos in. You can keep working.",                # v41 (Nicole, Dec 14): what is coming in
    "bringing_pv": "Bringing your photos and videos in. You can keep working.",
    "video_tag": "VIDEO",
    "close": "Close",
}

# Ours, every one a draft for Dustin and Nicole. The page shows them as they are; never a path.
OUR_WORDS = {
    # v41 (Nicole, Dec 14: "I kept trying to add the photos and I didn't know if they were added"): said after each
    # Choose photos / Choose a folder, and the strip scrolls to the new ones
    "added_n": "Added {n} more. You have {of} in now.",
    "added_one": "Added 1 more. You have {of} in now.",
    "added_none": "Those were already in. You have {of} in now.",
    "scroll_more": "Scroll to see all {of}",
    "add_title": "Add to <em>{name}</em>",
    "add_lede": "Add more finished photos and videos to this post kit. One, ten or a whole folder. Your files are never moved or changed.",
    "add_go": "Add to my post kit",
    "post_add_title": "Add to <em>this post</em>",                      # + Add on a single post's own page: it is one post, not a post kit (v36 section 13)
    "post_add_lede": "Choose your own photos and videos, or choose from your library. Your files are never moved or changed.",
    "post_add_go": "Add to my post",
    "vault_title": "Add to <em>your library</em>",                      # v36 section 13: My vault is Your library
    "vault_lede": "Add photos and videos to your library. One, ten or a whole folder. Your files are never moved or changed. A video shows in Clips once a clip is made from it on a reel page.",
    "vault_go": "Add to my library",
    "linking": "Adding {n} of {of}…",                                   # the bar while library files are linked, not copied (hers said "Copying 0 of 1")
    "picking_photos": "Pick your photos and videos in the window that opened. Hold Command to pick more than one.",
    "picking_photos_pc": "Pick your photos and videos in the window that opened. Hold Ctrl to pick more than one.",
    "picking_folder": "Pick the folder in the window that opened.",
    "no_window": "The window didn't open. Press Add photos and videos again, or tell the Assistant where your photos are.",
    "picking_busy": "A window is already open for picking. Finish there first.",
    "none_in_folder": "No finished photos (JPEGs) or videos in that folder. Nothing was added.",
    "none_usable": "None of those are finished photos (JPEGs) or videos, so nothing was added.",
    "left": "{n} left out: not a finished photo or a video ({names}).",
    "left_inside": "{n} left out: already in your Assistant folder.",
    "too_many": "That's more than one box holds ({most}). The first {most} are in; add the rest afterwards with Add photos.",
    "drop_big": "{name} is big for dragging in ({size}). Use Add photos and videos for it: it's quicker, and nothing is copied twice.",
    "drop_room": "There isn't room on this computer to bring {name} in by dragging. Use Add photos and videos for it.",
    "drop_not": "{name} isn't a finished photo (JPEG) or a video, so it was left out.",
    "drop_failed": "{name} didn't come in whole, so it was left out. Drag it in again, or use Add photos and videos.",
    "drop_cant": "Dragging in isn't working in this window. Use Add photos and videos instead.",
    "uploading": "Bringing in {n} of {of}…",
    "wait_uploads": "Still bringing in what you dragged. One moment…",
    "need_photo": "A post kit needs at least one photo. Got just a video?",
    "need_photos": "{what} needs at least one photo. Add a photo, or pick another.",
    "need_video": "{what} needs a video. Add a video, or pick another.",
    "need_any": "Tick at least one photo or video first.",
    "name_first": "Type a name for this post kit first.",
    "taken": "You already have a shoot called \"{name}\". Type a new name for this one. Nothing is copied until you do.",
    "starting": "Getting ready…",
    "working": "Copying {n} of {of}…",
    "pointing": "Adding to your library…",   # v36 section 13: the library's words (was "your vault")
    "numbering": "Getting your post kit ready…",
    "opening": "Done. Opening it now…",
    "added": "Done. {n} added.",
    "added_there": "Done. {n} added; {m} already there.",
    "all_there": "All of those were already there. Nothing was copied twice.",
    "busy": "Something is being copied in right now. One moment, then press it again.",
    "gone": "That box isn't open any more: it was closed, or it sat open a long while and was cleared. Open it again and add your photos.",
    # the box asked to add to a post kit it can't add to (the reason shows alone, under this title)
    "add_plain_title": "Add photos",
    "open_there": "Open that folder",
    "opening_there": "Opening it…",
    "opened_there": "That folder is open.",
    "cant_there": "Could not open the folder. Is the photo drive plugged in?",
    "no_kit": "I can't find that post kit right now. Check that its drive is plugged in, then try again.",
    "kit_elsewhere": "This shoot's photos live in the folder you exported them to, not in the post kit. Export the new photos into that same folder and they'll show up here.",
    "src_gone": "{name} isn't where it was anymore, so nothing was copied. If it's on a drive that isn't plugged in, plug it in, then press the button again.",
    "waiting_one": "{n} of {of} are in, each one checked. 1 wasn't where it was when I went to copy it ({names}). If it's on a drive that isn't plugged in, plug it in, then press the button again to finish. Your originals weren't moved.",
    "waiting_many": "{n} of {of} are in, each one checked. {k} weren't where they were when I went to copy them ({names}). If they're on a drive that isn't plugged in, plug it in, then press the button again to finish. Your originals weren't moved.",
    "left_folder": "{n} left where {they}: not a finished photo or a video ({names}).",
    "room": "There isn't room for these on the drive your Assistant folder is on: they need about {need}, and {free} is free. Nothing was copied.",
    "held": "Something stopped the copy part way: {why}. {n} of {of} are in, each one checked. Nothing is lost and your originals weren't moved; press the button again to finish.",
    "mismatch": "{n} did not match the original after copying, so {they} not in. Your originals weren't moved. Add {them} again, or tell the Assistant.",
    "unnumbered": "Your photos are in, but I couldn't get the post kit ready. Tell the Assistant.",
    "stopped": "The copy stopped before it finished. Nothing is lost; press the button again to finish.",
    "log_unread": "I can't read my own notes about what was added right now, so nothing was copied. Try again in a moment.",
    "too_deep": "That post kit's folder would sit too deep in folders for this PC. Tell the Assistant.",
    "didnt": "That didn't work. Try again in a moment.",
    "making_card": "Making {name}",
    "talking_pc": this_computer.NO_TALKING_PC,
    # ours (kit points): the pointing road's own words (a new post kit, and + Add photos on a kit that points). Drafts.
    "kp_folder": "Pick the folder with your finished photos and videos. The Assistant uses them where they are. Nothing is copied or moved.",
    "kp_keep": "The Assistant uses them right where they are, so keep them there.",
    "kp_done_cut": "Your post kit is made, but the pictures of {n} are still to come: {drive} was unplugged. Plug it in and they finish by themselves.",
    "kp_added_cut": " The pictures of {n} are still to come: {drive} was unplugged. Plug it in and they finish by themselves.",
    "kp_note": "Getting your post kit ready. Your photos stay where they are, and you can keep working.",
    "kp_working": "Adding {n} of {of}…",
    "kp_warming": "Getting your photos ready: {n} of {of}",
    "kp_done": "Your post kit is ready. Your photos stay where they are: nothing was copied or moved.",
    "kp_none_new": "All of those were already in this post kit. Nothing was changed.",
    "kp_src_gone": "{name} isn't where it was anymore, so nothing was added. If it's on a drive that isn't plugged in, plug it in, then press the button again.",
    "kp_waiting_one": "{n} of {of} are in. 1 couldn't be read where it was when the Assistant went to add it ({names}). If it's on a drive that isn't plugged in, plug it in, then press the button again to finish. Nothing of yours was moved.",
    "kp_waiting_many": "{n} of {of} are in. {k} couldn't be read where they were when the Assistant went to add them ({names}). If they're on a drive that isn't plugged in, plug it in, then press the button again to finish. Nothing of yours was moved.",
    "kp_no_drag": "Dragging in isn't how photos reach a post kit any more. Use Add photos and videos, so the Assistant can use them where they are.",
    # v26 drive safety (N22), ours and drafts: a file that was waited for, and another file is in its place now
    "changed_one": "{names} isn't the file you chose any more: another file is in its place now, so it was left out. To use the file that is there now, add it again.",
    "changed_many": "{k} aren't the files you chose any more: other files are in their places now, so they were left out ({names}). To use the files that are there now, add them again.",
    "changed_in": "In {name}: {line}",          # the same, said in another post kit's box or in the chat
    # v26 drive safety (T19), ours and drafts: the log of what was added is damaged, and the version before it does not
    # agree with what is on the drive
    "log_damaged": "The Assistant's own notes about what was added are damaged, so nothing was added. Your photos and post kits are as they were. Tell the Assistant.",
    "mend_fine": "The notes about what was added read as they should. Nothing was changed.",
    "mend_done": "The notes about what was added are mended. The damaged ones were kept.",
    "mend_kits": "Something was being added to these when the notes were damaged: {names}. If anything is missing from one, add it again: what is in already isn't added twice.",
    # v26 drive safety (D1, D13), ours and drafts: what a chosen folder holds that did not come in and is no "not a photo"
    "shut_one": "A folder in there couldn't be opened, so nothing in it was added: {names}. Check that it opens, then choose the folder again.",
    "shut_many": "{n} folders in there couldn't be opened, so nothing in them was added: {names}. Check that they open, then choose the folder again.",
    "not_here_one": "1 is only in iCloud, not on this computer, so it wasn't added: {names}. Download it first, then choose the folder again.",
    "not_here_many": "{n} are only in iCloud, not on this computer, so they weren't added: {names}. Download them first, then choose the folder again.",
    "one_of": "1 file",
    "many_of": "{n} files",
}


class Trouble(Exception):
    """A stop in plain words (the page shows them as they are)."""


class Waiting(Trouble):
    """Some of what was chosen could not be reached when its copy came (a drive unplugged, a file moved). What is in
    is in and checked; the run stays in the log as "waiting" and the next run, or the button again, finishes it."""


class NeedsName(Trouble):
    """The name is taken (or came to nothing): nothing was copied, and the box asks for another."""


def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError, ValueError):
        pass


def _log(msg):
    say("box: " + msg)


_json = new_shoot._json
_write_whole = new_shoot._write_whole
_fold = new_shoot._fold
_listing = new_shoot._listing
_listed = new_shoot._listed
_size = new_shoot._size


def _now():
    return datetime.now().isoformat(timespec="seconds")


def kind_of(name):
    """"photo", "video" or None, by the file's ending (never by what a page says it is)."""
    ext = Path(name).suffix.lower()
    if ext in posts.PHOTO:
        return "photo"
    if ext in VIDEO_EXTS:
        return "video"
    return None


def clean_file_name(name):
    """A file name a page sent (a dragged file's), made a plain name for any drive: no folder in it, no leading
    dot, its ending kept. "" when nothing usable is left."""
    if not isinstance(name, str):
        return ""
    name = name.replace("\\", "/").rsplit("/", 1)[-1].strip().replace("\x00", "")
    stem, ext = os.path.splitext(name)
    ext = ext.lower() if kind_of(name) else ""
    if not ext:
        return ""
    stem = this_computer.safe_name(stem, limit=FILE_NAME_MOST, fallback="photo").lstrip(".") or "photo"
    return stem + ext


# ---------------------------------------------------------------- the tray

def tray_dir(tid):
    return BOX / tid


def tray_ok(tid):
    return isinstance(tid, str) and bool(TRAY_ID.fullmatch(tid))


_TRAY = threading.RLock()               # this server's own threads; a job reads the tray once and never writes it


def tray_load(tid):
    """The tray's record, or None when it is not there (cleared, or never was)."""
    if not tray_ok(tid):
        return None
    d = _json(tray_dir(tid) / "tray.json")
    if d.get("id") != tid or d.get("mode") not in MODES or not isinstance(d.get("items"), list):
        return None
    d["items"] = [it for it in d["items"] if isinstance(it, dict) and isinstance(it.get("id"), str)]
    return d


def tray_save(tray):
    tray["touched"] = time.time()
    _write_whole(tray_dir(tray["id"]) / "tray.json", tray)


def sweep():
    """Clear trays nobody has touched for TRAY_KEEP (our own scratch: the tray's record, its small pictures and any
    staged copy of a dragged file). Never one whose job is running, never one whose run is still to be finished
    (its staged files are that run's originals)."""
    try:
        names = os.listdir(BOX)
    except OSError:
        return
    unfinished = None
    for n in names:
        d = BOX / n
        if not TRAY_ID.fullmatch(n) or d.is_symlink() or not d.is_dir():
            continue
        t = _json(d / "tray.json")
        try:
            touched = float(t.get("touched") or d.stat().st_mtime)
        except (OSError, TypeError, ValueError):
            continue
        if time.time() - touched < TRAY_KEEP:
            continue
        j = _json(d / "job.json")
        if j.get("state") == "working" and _job_alive(n, j) is not False:
            continue
        if unfinished is None:
            unfinished = _unfinished_ids()
        if unfinished is False or n in unfinished:
            continue                    # its run is still to be finished, or that can't be told right now
        _clear_tray(d)


def _clear_tray(d):
    """Remove one tray's folder: only our own scratch files, two folders deep, never a link followed."""
    try:
        for sub in ("staged", "thumbs"):
            s = d / sub
            if s.is_dir() and not s.is_symlink():
                for f in os.listdir(s):
                    try:
                        (s / f).unlink()
                    except OSError:
                        pass
                s.rmdir()
        for f in os.listdir(d):
            try:
                (d / f).unlink()
            except OSError:
                pass
        d.rmdir()
    except OSError:
        pass


def tray_new(mode, kit=None):
    """A new, empty tray. `kit` (add): the post kit's folder name, checked by the caller. (T22, v26 drive safety: whether
    the computer's own disk is full is asked by whoever opens a box, before this: /box-open, /box-make, the chat's ways.
    Never here: Your library makes trays too, and has no line of its own for a stop.)"""
    BOX.mkdir(parents=True, exist_ok=True)
    try:
        sweep()
    except Exception:  # noqa: BLE001  (clearing old scratch never stops a new box)
        pass
    tid = secrets.token_hex(8)
    tray = {"id": tid, "mode": mode, "kit": kit, "items": [], "suggest": "", "made": _now()}
    (tray_dir(tid) / "staged").mkdir(parents=True, exist_ok=True)
    tray_save(tray)
    return tray


def _new_item_id(tray):
    have = {it["id"] for it in tray["items"]}
    while True:
        i = secrets.token_hex(5)
        if i not in have:
            return i


def tray_for_page(tray, note=""):
    """The tray as the page draws it: ids, names and kinds. Never a path. A file from Your library (v36 section 13)
    says so ("lib"), and a library clip carries its still's address, so the box shows a picture."""
    vname = None
    if any(it.get("from") == "library" for it in tray["items"]):
        try:
            import vault
            v = vault.find()
            vname = v.name if v is not None else None
        except (Exception, SystemExit):  # noqa: BLE001
            vname = None
    out = []
    for it in tray["items"]:
        one = {"id": it["id"], "name": it["name"], "kind": it["kind"], "ready": bool(it.get("ready")),
               "dropped": it.get("from") == "dropped", "size": it.get("size") or 0}
        if it.get("from") == "library":
            one["lib"] = True
            cid = next((x for x in it.get("lib") or [] if isinstance(x, str) and x.startswith("c:")), None)
            if cid and vname:
                member, _, mid = cid[2:].rpartition(":")
                one["still"] = "/reel-vault-still?kit=" + quote(vname, safe="") + "&from=" + quote(member, safe="") + "&id=" + quote(mid, safe="")
        out.append(one)
    return {"ok": True, "tray": tray["id"], "mode": tray["mode"], "suggest": tray.get("suggest") or "", "note": note,
            "library": library_ok(tray), "items": out}


def library_ok(tray):
    """Can this box take files from Your library? A new single post, or + Add on a single post's own page (the
    standing Single posts kit). Post kits never draw from the library (Nicole, Dec 1)."""
    if tray.get("mode") == "single":
        return True
    if tray.get("mode") == "add" and tray.get("kit"):
        try:
            import kit as kit_mod
            k = _existing_kit(tray["kit"])
            return k is not None and kit_mod.load_rec(k).get("singles") is True
        except (Exception, SystemExit):  # noqa: BLE001
            return False
    return False


def _assistant_home():
    """The Assistant folder when there is one and it can be seen, else None."""
    try:
        h = posts.home()
        return h if h is not None and h.is_dir() else None
    except OSError:
        return None


def _in_assistant(path, h):
    """Is this file one of the Assistant's own (in Your Content or its records)? It already has a home there."""
    if h is None:
        return False
    return new_shoot._inside(Path(path).parent, h / posts.CONTENT_NAME) or new_shoot._inside(Path(path).parent, h / ".studio")


def add_paths(tray, paths, base=None):
    """Put chosen files in the tray (the computer's own window named them; a page never does). Each is followed
    first (a link is resolved), must be a plain file that is there, a finished photo or a video by its ending, and
    not one of the Assistant's own. The same file twice is in once; chosen again after it changed, the tray knows it as
    it is now (N22, v26 drive safety: "add it again" must work in the box that said so). Returns the note for the page ("" when every
    one came in). `base`: the folder they chose, for the names two files of one name take later."""
    h = _assistant_home()
    have = {it.get("src"): it for it in tray["items"] if it.get("from") == "picked"}
    left, inside, over, now_in = [], 0, False, set()
    until = time.monotonic() + HEAD_SECONDS
    for p in paths:
        try:
            src = Path(p).expanduser().resolve()
            if not src.is_file() or src.name.startswith("."):
                continue
            st = src.stat()
        except (OSError, RuntimeError):
            continue
        kind = kind_of(src.name)
        if kind is None:
            left.append(src.name)
            continue
        if st.st_size <= 0:
            left.append(src.name)
            continue
        if _in_assistant(src, h):
            inside += 1
            continue
        if str(src) in have:
            if str(src) not in now_in:
                _chosen_again(tray, have[str(src)], src, st, until)
            continue
        if len(tray["items"]) >= TRAY_MOST:
            over = True
            break
        now_in.add(str(src))
        rel = ""
        if base is not None:
            try:
                rel = src.relative_to(base).as_posix()
            except ValueError:
                rel = ""
        tray["items"].append({"id": _new_item_id(tray), "name": src.name, "kind": kind, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                              "src": str(src), "from": "picked", "rel": rel, "ready": True, "head": _head_now(src, until)})
        have[str(src)] = tray["items"][-1]
    notes = []
    if left:
        shown = ", ".join(left[:3]) + ("…" if len(left) > 3 else "")
        notes.append(OUR_WORDS["left"].format(n=len(left), names=shown))
    if inside:
        notes.append(OUR_WORDS["left_inside"].format(n=inside))
    if over:
        notes.append(OUR_WORDS["too_many"].format(most=TRAY_MOST))
    return " ".join(notes)


def _head_now(src, until):
    """N22 (v26 drive safety): the first megabyte's hash of a file as it is chosen, so a file that has to be waited for
    (its drive unplugged before Make) is known again. None when it can't be read, when it is only in iCloud (it is
    never fetched for this), or when this choice has taken its HEAD_SECONDS already: then its size and time are what
    it is known by."""
    try:
        if time.monotonic() > until or this_computer.cloud_only(src):
            return None
        import vault_points
        return vault_points.head_hash(src)
    except OSError:
        return None


def _still_chosen(x):
    """N22 (v26 drive safety): is the file at a waiting line's place still the one that was chosen? By its size, and by
    its first megabyte as it was when it was chosen (a drive that keeps times its own way changes no byte); with none
    noted, by its time to the second. A line written by an older version ("head" not in it) has nothing noted, and
    neither has a dragged file: True, as before. A library file carries its mark too (library_page.into_tray). Raises OSError when it can't be read right now."""
    if "head" not in x or type(x.get("size")) is not int:
        return True
    src = Path(x["src"])
    st = src.stat()
    if st.st_size != x["size"]:
        return False
    if this_computer.cloud_only(src):
        return True                     # only in iCloud: never opened just to look
    if isinstance(x["head"], str):
        import vault_points
        return vault_points.head_hash(src) == x["head"]
    return type(x.get("mtime_ns")) is not int or st.st_mtime_ns // 10 ** 9 == x["mtime_ns"] // 10 ** 9


def _chosen_again(tray, it, src, st, until):
    """N22: a file the tray holds already was chosen again. When another file is there now (saved again since), the item is
    that file from now on: they just said so. The same file: nothing changes."""
    head = _head_now(src, until)
    if st.st_size == it.get("size") and st.st_mtime_ns == it.get("mtime_ns") and (head is None or head == it.get("head")):
        return
    it.update(size=st.st_size, mtime_ns=st.st_mtime_ns, head=head)
    try:
        (tray_dir(tray["id"]) / "thumbs" / (it["id"] + ".jpg")).unlink()      # our own small picture of the file that was there
    except OSError:
        pass


def _as_chosen_now(run, tray):
    """N22: the button again in a box where a waited-for file was chosen AGAIN: its line in the log, still to do, is that
    file now, and is no longer one that was left out."""
    items = {it["id"]: it for it in tray["items"] if it.get("from") in ("picked", "library") and "head" in it}
    for x in _lines(run):
        it = items.get(x.get("item"))
        if it is None or x.get("done") or all(x.get(k) == it.get(k) for k in ("size", "mtime_ns", "head")):
            continue
        x.update({k: it.get(k) for k in ("size", "mtime_ns", "head")})
        for k in ("changed", "told", "gone"):
            x.pop(k, None)


def _lines(run):
    return [x for x in list(run["moves"]) + list(run.get("points") or []) if isinstance(x, dict)]


def _leave_changed(x, patient=False):
    """N22: a line whose file was WAITED FOR ("gone": it could not be reached when its turn came) and whose place holds
    another file now: marked, never brought in. True when it was. A line that was never waited for (a run cut off part
    way, by the computer going off say) is not asked: it comes in as it is, as it always has. `patient` (another post
    kit's box is finishing this run): the line goes on waiting for its own file; else it is passed over for good."""
    if not x.get("gone"):
        return False
    try:
        if _still_chosen(x):
            x.pop("changed", None)
            return False
    except OSError:
        x.pop("changed", None)
        return False                    # it can't be read right now: it is waited for, as any file out of reach
    x["changed"], x["done"] = True, False
    if not patient:
        x["skip"] = True
        x.pop("told", None)             # it was said, if at all, while it still waited: now it is left out
    return True


def _left_line(names):
    shown = ", ".join(names[:3]) + ("…" if len(names) > 3 else "")
    return OUR_WORDS["changed_one" if len(names) == 1 else "changed_many"].format(names=shown, k=len(names)) if names else ""


def _left_out_of(run):
    """N22: the line for what this run left out, or ""."""
    return _left_line([Path(x["src"]).name for x in _lines(run) if x.get("changed") and x.get("skip")])


def _tell_left(h, log, want, here=None):
    """N22: the line for every file with another one at its place that has not been said yet, of the runs `want` picks;
    from now on said. `here`: the run whose box is speaking: another post kit is named, and a file that run has just
    brought in as it is now (they added it again) is not spoken of."""
    came = {x.get("src") for x in _lines(here) if x.get("done")} if here is not None else set()
    out, wrote = [], False
    for r in log["runs"]:
        if not want(r):
            continue
        mine = here is not None and r["kit"] == here["kit"]
        names = []
        for x in _lines(r):
            if x.get("changed") and not x.get("done") and not x.get("told"):
                x["told"] = wrote = True
                if not (mine and x.get("src") in came):
                    names.append(Path(x["src"]).name)
        if names:
            line = _left_line(names)
            out.append(line if mine else OUR_WORDS["changed_in"].format(name=str(r.get("name") or r["kit"]), line=line))
    if wrote:
        write_log(h, log)
    return " ".join(out)


def _already_in(tray, paths):
    """ours (v41 fix): how many of these chosen files the tray holds already. v41's line "Those were already in." was
    said whenever a choice brought nothing new, also when nothing of it was in the box at all (a file left out as not
    a finished photo, or one of the Assistant's own). The page says that line only when this is more than 0. A
    number, never a path."""
    have = {it.get("src") for it in tray["items"] if it.get("from") == "picked"}
    n = 0
    for p in paths:
        try:
            if str(Path(p).expanduser().resolve()) in have:
                n += 1
        except (OSError, RuntimeError):
            pass
    return n


def folder_files(folder, shut=None):
    """Every finished photo and video under a folder they chose (posts.walk: hidden files, catalogs and libraries
    skipped), and the names of what is left where it is. `shut`: a list that is given every folder in there that
    couldn't be opened (D1, v26 drive safety: folder_notes says them)."""
    folder = Path(folder)
    use, left = [], []
    for rel in posts.walk(folder, shut):
        (use if kind_of(rel) else left).append(rel)
    return use, left


def folder_notes(folder, shut):
    """D1, D13 (v26 drive safety). What a chosen folder holds that never reached the box, said, never passed over: the
    folders in it that couldn't be opened (`shut`, from folder_files), and the photos and videos an older Mac keeps
    only in iCloud (a hidden stand-in in place of the file: posts.only_in_icloud). "" on every ordinary day. Names
    only, never a path."""
    def line(key, rels):
        names = [Path(r).name or Path(folder).name for r in rels]
        shown = ", ".join(names[:3]) + ("…" if len(names) > 3 else "")
        return OUR_WORDS[key + ("_one" if len(names) == 1 else "_many")].format(n=len(names), names=shown) if names else ""
    away = [r for r in posts.only_in_icloud(folder) if kind_of(r)]
    return " ".join(t for t in (line("shut", shut), line("not_here", away)) if t)


def suggest_name(folder_name):
    """The name the box fills in from a chosen folder: the folder's own name with a date and export words left off
    (posts.date_name, as + A new shoot named it; and the date their own folder pattern puts after a name)."""
    try:
        own = re.sub(r"_\d{2}-\d{2}-\d{2}$", "", folder_name)     # hers: "Fashion shoot_11-21-26" is "Fashion shoot"
        return posts.clean_name(posts.date_name([{"folders": [own]}])) or new_shoot.typed_name(own) or ""
    except Exception:  # noqa: BLE001
        return ""


# ---------------------------------------------------------------- a dragged file, in pieces

def drop_start(tray, name, size):
    """A dragged file is coming. (item id, "") or (None, the line that says why not). Nothing is written yet but
    the tray's own note of it."""
    clean = clean_file_name(name)
    shown = str(name)[:80] if isinstance(name, str) else "That file"
    if not clean:
        return None, OUR_WORDS["drop_not"].format(name=shown)
    if type(size) is not int or size <= 0:
        return None, OUR_WORDS["drop_failed"].format(name=shown)
    if size > DROP_MOST:
        return None, OUR_WORDS["drop_big"].format(name=shown, size=_size(size))
    if len(tray["items"]) >= TRAY_MOST:
        return None, OUR_WORDS["too_many"].format(most=TRAY_MOST)
    waiting = sum((it.get("size") or 0) - (it.get("got") or 0) for it in tray["items"] if it.get("from") == "dropped" and not it.get("ready"))
    free = _free(BOX)
    if free is not None and size + waiting + ROOM_SPARE > free:
        return None, OUR_WORDS["drop_room"].format(name=shown)
    iid = _new_item_id(tray)
    tray["items"].append({"id": iid, "name": clean, "kind": kind_of(clean), "size": size, "from": "dropped", "got": 0, "ready": False})
    tray_save(tray)
    return iid, ""


def staged_path(tid, iid):
    return tray_dir(tid) / "staged" / iid


def drop_piece(tid, iid, at, sha, stream, length):
    """The next piece of a dragged file, read from `stream` (never more than CHUNK_CAP at once in memory). Kept
    only when the tray and the file are known, the piece starts exactly where the file has reached, does not run
    past the size that was said, and its SHA-256 is the one the page sent. (status, answer)."""
    with _TRAY:
        tray = tray_load(tid)
        it = next((x for x in (tray or {}).get("items", []) if x["id"] == iid and x.get("from") == "dropped"), None) if tray else None
        if it is None:
            _drain(stream, length)
            return 404, {"ok": False, "words": OUR_WORDS["gone"]}
        p = staged_path(tid, iid)
        try:
            have = p.stat().st_size if p.exists() else 0
        except OSError:
            have = 0
        if it.get("ready") or at != have or at + length > it["size"]:
            # sent twice, out of order, or past the end: nothing is written; the page is told where the file stands
            _drain(stream, length)
            return 409, {"ok": False, "at": have, "ready": bool(it.get("ready"))}
        data = stream.read(length)
        if len(data) != length or hashlib.sha256(data).hexdigest() != sha:
            return 400, {"ok": False, "at": have, "words": OUR_WORDS["drop_failed"].format(name=it["name"])}
        try:
            with open(p, "ab") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            return 507, {"ok": False, "at": have, "words": OUR_WORDS["drop_room"].format(name=it["name"])}
        have += length
        it["got"] = have
        if have == it["size"]:
            it["ready"] = True
            it["src"] = str(p)
        tray_save(tray)
        return 200, {"ok": True, "at": have, "ready": bool(it.get("ready"))}


def _drain(stream, length):
    left = length
    try:
        while left > 0:
            got = stream.read(min(65536, left))
            if not got:
                break
            left -= len(got)
    except OSError:
        pass


# ---------------------------------------------------------------- the log

def log_path(h):
    return h / ".studio" / LOG_NAME


def _log_file(p):
    """("ok", the log) | ("none", None) | ("damaged", None). Raises OSError when it is there and can't be READ right
    now: that is never "empty" (the vault's lesson, and one_video.py's)."""
    try:
        raw = Path(p).read_bytes()
    except FileNotFoundError:
        return "none", None
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        return "damaged", None
    if not isinstance(d, dict) or not isinstance(d.get("runs"), list):
        return "damaged", None
    return "ok", d


def _not_in(h, log):
    """T19 (v26 drive safety): the post kits on the drive that show a run this log knows nothing of: {folder: the id of
    the run that made it, or None when it was only added to}. A kit the box made carries its run's id; a box whose job
    reached a kit says so in its own record. Only read. Raises OSError when the post kits can't be looked at."""
    content = h / posts.CONTENT_NAME
    known = {r.get("id") for r in log["runs"] if isinstance(r, dict)}
    out = {}
    try:
        names = os.listdir(content)
    except FileNotFoundError:
        gone = posts.content_gone(h)    # T48: renamed or moved by hand: its post kits can't be asked, which is never "none"
        if gone:
            raise Trouble(gone)
        names = []
    for n in names:
        try:
            made_by = (content / n / ".kit" / RUN_MARK).read_text(encoding="utf-8").strip()
        except (FileNotFoundError, NotADirectoryError, ValueError):
            continue                    # not a post kit the box made
        if made_by and made_by not in known:
            out[n] = made_by
    try:
        trays = os.listdir(BOX)
    except OSError:
        trays = []
    for t in trays:
        if TRAY_ID.fullmatch(t) and t not in known:
            k = _json(job_path(t)).get("kit")
            if isinstance(k, str) and k in names:
                out.setdefault(k, None)
    return out


def _before(p):
    """The log's version before, or an empty log; and whether there was anything of it at all."""
    state, d = _log_file(p.with_name(LOG_PREV))
    return (d if state == "ok" else {"runs": []}), state != "none"


def read_log(h):
    """The log of every run. Not there, and no version before: no runs. There and unreadable right now: the run stops
    and nothing is written. Damaged (T19, v26 drive safety): this log is written BEFORE files are copied or pointed at,
    so its version before may lack the very plan that was in hand. It carries on from that version only when no post
    kit on the drive shows a run it lacks (_not_in), and says so; the damaged one is kept under a dated name. Else it
    stops in plain words, and `new_kit_box.py mend` is the way on."""
    p = log_path(h)
    try:
        state, d = _log_file(p)
        if state != "ok":
            d, was_there = _before(p)
            if state == "damaged" or was_there:
                if _not_in(h, d):
                    raise Trouble(OUR_WORDS["log_damaged"])
            if state == "damaged":
                record_file.write_whole(p, d, prev=True, ensure_ascii=False)
                say("(The notes about what was added were damaged. The version before them agrees with the post kits on the drive, so it carries on from there.)")
    except OSError:
        raise Trouble(OUR_WORDS["log_unread"])
    d["runs"] = [r for r in d["runs"] if isinstance(r, dict) and isinstance(r.get("id"), str) and isinstance(r.get("kit"), str)
                 and isinstance(r.get("moves"), list)]
    return d


def write_log(h, log):
    p = log_path(h)
    try:
        state, was = _log_file(p)
    except OSError:
        raise Trouble(OUR_WORDS["log_unread"])
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        record_file.write_whole(p, log, prev=state == "damaged" or (state == "ok" and was != log), ensure_ascii=False)     # T19
    except record_file.Busy:
        raise Trouble(OUR_WORDS["log_unread"])
    try:
        posts.hide(h / ".studio")
    except Exception:  # noqa: BLE001
        pass


def mend_log(h):
    """T19 (v26 drive safety): the way on when read_log stopped at a damaged log. The version before (or an empty log)
    carries on, and every post kit made by a run it lacks gets a line of its own, so the button pressed again in that
    box carries on with that kit. Nothing of theirs is touched; the damaged log is kept under a dated name. Returns the
    words. Safe twice. The caller holds LOCK."""
    import kit as kit_mod
    p = log_path(h)
    try:
        state, _d = _log_file(p)
        d, was_there = _before(p)
        lost = {} if state == "ok" or (state == "none" and not was_there) else _not_in(h, d)
        if state == "ok" or (state == "none" and not lost):
            return OUR_WORDS["mend_fine"]
        for folder, made_by in sorted(lost.items()):
            if made_by is None:
                continue
            kit = h / posts.CONTENT_NAME / folder
            rec = kit_mod.load_rec(kit)
            run = {"id": made_by, "mode": "kit", "started": str(rec.get("made") or _now()), "status": "problems", "moves": [],
                   "ask": {"make": None, "kind": None, "piece": None}, "kit": folder, "name": str(rec.get("name") or folder),
                   "date": str(rec.get("date") or _now()[:10]), "made_kit": True, "mended": _now()}
            if rec.get("points") is True:
                run["road"] = "points"
            d["runs"].append(run)
        p.parent.mkdir(parents=True, exist_ok=True)
        record_file.write_whole(p, d, prev=True, ensure_ascii=False)
        for folder, made_by in lost.items():
            kit = h / posts.CONTENT_NAME / folder
            if made_by is not None and kit_mod.load_rec(kit).get("making"):
                kit_mod.update_rec(kit, lambda rec: rec.pop("making", None))       # its card no longer says it is being made
    except (OSError, ValueError):
        raise Trouble(OUR_WORDS["log_unread"])
    return OUR_WORDS["mend_done"] + (" " + OUR_WORDS["mend_kits"].format(names=", ".join(sorted(lost))) if lost else "")


def _unfinished_ids():
    h = _assistant_home()
    if h is None:
        return set()
    try:
        return {r["id"] for r in read_log(h)["runs"] if r.get("status") in UNFINISHED}
    except Trouble:
        return False                    # can't tell right now: nothing is cleared


UNFINISHED = ("copying", "waiting")     # "copying": cut off; "waiting": some originals could not be reached. Both are finished by a later run


def still_waiting():
    """The names of the post kits whose run is still to be finished (for the chat's `finish`)."""
    h = _assistant_home()
    if h is None:
        return []
    try:
        return [str(r.get("name") or r["kit"]) for r in read_log(h)["runs"] if r.get("status") in UNFINISHED]
    except Trouble:
        return []


# ---------------------------------------------------------------- the job record the page follows

def job_path(tid):
    return tray_dir(tid) / "job.json"


_JOB_HELD = set()                       # T51: the trays whose job.lock this process holds


@contextlib.contextmanager
def _job_lock(tid):
    """T51 (v26 drive safety): this tray's own lock, held for as long as its job runs. The computer lets go of it
    when the job dies, however it dies, so "is it still running?" never rests on a process number, which another
    program may have after a restart. The tray's lock is kept beside its record, on the computer's own disk."""
    import kit as kit_mod
    with kit_mod._held(tray_dir(tid) / JOB_LOCK, 2.0) as got:
        if got == "held":
            _JOB_HELD.add(tid)
        try:
            yield
        finally:
            _JOB_HELD.discard(tid)


def _job_alive(tid, d):
    """Is the job of a record that says "working" still running? True, False, or None when that can't be told.
    A record with the lock's mark ("lock") is asked by its lock. One without it was written by an older version, or
    by the page server the moment before the job began: by its process number, as before."""
    if d.get("lock") is not True:
        return new_shoot._alive(d.get("pid"))
    if tid in _JOB_HELD:
        return True
    try:
        with open(tray_dir(tid) / JOB_LOCK, "rb") as f:
            for i in range(5):
                got = this_computer.try_lock(f, shared=True)
                if got:
                    this_computer.unlock(f)
                    new_shoot._alive(d.get("pid"))      # (one of ours that has ended is waited for, as before)
                    return False
                if got is None:
                    break                               # no locks here after all
                time.sleep(0.02)                        # (a PC: another look at the same instant holds it too)
            else:
                return True
    except OSError:
        pass
    return new_shoot._alive(d.get("pid"))


def job_write(tid, **facts):
    if tid in _JOB_HELD and facts.get("state") == "working":
        facts["lock"] = True            # T51
    try:
        _write_whole(job_path(tid), dict(facts, pid=os.getpid(), when=_now()))
    except OSError:
        pass                            # the page's progress line is a courtesy; the copy never waits on it


def job(tid):
    """What the page follows for one tray: {state: none | working | done | stopped | taken, words, done, of, name,
    kit, go}. A job whose process is gone while its record says working is "stopped" (pressing the button again
    finishes it). Never a path."""
    d = _json(job_path(tid)) if tray_ok(tid) else {}
    dead = d.get("state") == "working" and _job_alive(tid, d) is False
    if dead:
        d = _json(job_path(tid)) or d       # T51: it may have ended between the two looks: its own last line is what counts
    state = d.get("state") if d.get("state") in ("working", "done", "stopped", "taken") else "none"
    out = {"state": state, "words": str(d.get("words") or ""), "done": d.get("done") or 0, "of": d.get("of") or 0,
           "name": str(d.get("name") or "")}
    if state == "working" and dead:
        out.update(state="stopped", words=OUR_WORDS["stopped"])
    if isinstance(d.get("kit"), str):
        out["kit"] = d["kit"]
    if state == "done" and isinstance(d.get("go"), str):
        out["go"] = d["go"]
    if d.get("stay") is True:
        out["stay"] = True              # N22: its line says something was left out: the box keeps it in sight a while
    if d.get("points") is True:
        out["points"] = True            # ours (kit points): nothing was copied (the page says the pointing road's own line)
    return out


def making():
    """Every post kit being made right now, for a page that lists kits (the post kits page draws a bar on its
    card): [{kit, name, done, of}]. Names only."""
    out = []
    try:
        names = os.listdir(BOX)
    except OSError:
        return out
    for n in names:
        if not TRAY_ID.fullmatch(n):
            continue
        j = job(n)
        if j["state"] == "working" and j.get("kit"):
            out.append({"kit": j["kit"], "name": j["name"], "done": j["done"], "of": j["of"]})
    return out


# ---------------------------------------------------------------- where the files go

def kit_page(folder):
    return "/content/" + quote(folder, safe="") + "/Post%20kit.html"


def photo_date(paths):
    """The first photo's date (what the camera wrote), else the oldest file time, as ISO text."""
    import exif_read
    taken, times = [], []
    for p in paths[:new_shoot.DATE_READS]:
        try:
            t = (exif_read.read(Path(p)) or {}).get("taken") if kind_of(p) == "photo" else None
        except Exception:  # noqa: BLE001  (one odd photo never stops the kit)
            t = None
        if t:
            taken.append(t)
        try:
            times.append(Path(p).stat().st_mtime)
        except OSError:
            pass
    if taken:
        return min(taken)
    return datetime.fromtimestamp(min(times) if times else time.time()).isoformat(timespec="seconds")


def kit_folder_for(name, when, content):
    """(name, folder name) for a new post kit, in their folder pattern. NeedsName when the name came to nothing or
    a folder of that name is there (any capitals, any accent spelling)."""
    given = new_shoot.typed_name(name)
    if not given:
        raise NeedsName(OUR_WORDS["name_first"])
    folder = posts.folder_name(given, when)
    if not folder or folder.startswith("."):
        raise NeedsName(OUR_WORDS["name_first"])
    if _fold(folder) in {_fold(n) for n in _listing(content)}:
        raise NeedsName(OUR_WORDS["taken"].format(name=given))
    return given, folder


def _folder_run(kit):
    try:
        return (Path(kit) / ".kit" / RUN_MARK).read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return ""


def _make_kit_folder(content, folder, run_id):
    """A new kit's folder: under a hidden name of the run's own first, with its mark inside, then given its name in
    one step (one_video.py's way). The name was read free from the exact listing under the lock; a rename onto a
    folder with anything in it is refused by the computer itself."""
    kit = content / folder
    making = content / f".new-kit-{run_id}"
    try:
        (making / ".kit").mkdir(parents=True, exist_ok=True)
        (making / ".kit" / RUN_MARK).write_text(run_id, encoding="utf-8")
        if _listed(_listing(content), folder) is not None:
            raise FileExistsError(folder)
        os.rename(making, kit)
    except OSError as ex:
        raise Trouble(OUR_WORDS["held"].format(why=posts.could_not(ex), n=0, of=0))
    try:
        posts.hide(kit / ".kit")
    except Exception:  # noqa: BLE001
        pass
    return kit


def target_dirs(kit, mode, kind=None):
    """Where a photo and a video go in this kit: its Photos and its Footage (a single post's talking video: Talking)."""
    return {"photo": "Photos", "video": "Talking" if (mode == "single" and kind == "talking") else "Footage"}


def _existing_kit(folder):
    import arrange
    return arrange.kit_by_name(folder)


def add_refusal(kit):
    """Why photos can't be added to this post kit from the box, as words, or None."""
    import kit as kit_mod
    try:
        rec = kit_mod.load_rec(kit)
    except (OSError, ValueError):
        return OUR_WORDS["no_kit"]
    if rec.get("photos_dir"):
        try:
            if not new_shoot._inside(Path(rec["photos_dir"]), kit):
                return OUR_WORDS["kit_elsewhere"]
        except OSError:
            return OUR_WORDS["kit_elsewhere"]
    return None


# ---------------------------------------------------------------- the copy

def _plan_moves(run, items, kit, dirs):
    """Give every chosen file its place: {item, src, from, into, dst, size, mtime_ns}. A file planned by an earlier
    try of this run keeps its line. Two of one name keep apart (the second takes its folder's name in front when
    it came from a subfolder, else " (2)")."""
    by_item = {m.get("item"): m for m in run["moves"] if isinstance(m, dict)}
    taken = {}
    for m in run["moves"]:
        taken.setdefault(m["into"], set()).add(_fold(m["dst"]))
    for it in items:
        if it["id"] in by_item:
            continue
        into = dirs[it["kind"]]
        seen = taken.setdefault(into, set())
        name = it["name"]
        if _fold(name) in seen and "/" in (it.get("rel") or ""):
            name = it["rel"].rsplit("/", 1)[0].replace("/", "_") + "_" + name
        stem, ext = os.path.splitext(name)
        cand, i = name, 2
        while _fold(cand) in seen:
            cand, i = f"{stem} ({i}){ext}", i + 1
        seen.add(_fold(cand))
        m = {"item": it["id"], "src": it["src"], "from": it["from"], "into": into, "dst": cand, "kind": it["kind"],
             "size": it.get("size"), "mtime_ns": it.get("mtime_ns")}
        if "head" in it:
            m["head"] = it["head"]      # N22 (v26 drive safety)
        if it.get("from") == "library":
            m["lib"] = list(it.get("lib") or [])
            if it.get("clips"):
                m["clips"] = [dict(c) for c in it["clips"]]
        run["moves"].append(m)
        by_item[it["id"]] = m


def _stop_for_tests(copied):
    v = os.environ.get(STOP_FOR_TESTS)
    if v and v.isdigit() and copied >= int(v):
        os._exit(9)                     # a test's own hard stop, as if the computer went off mid-copy


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class _Have:
    """What a folder of the kit holds already, by SIZE (one listing, one stat each; a file is read only when a file
    coming in has exactly its size), so the same bytes are never copied in twice under two names: a photo added
    again after its name was taken by another, the same file chosen and also dragged in, a file dragged in twice."""

    def __init__(self):
        self.by = {}                    # folder -> {size: [names]}
        self.sha = {}                   # path -> hash (None: can't be read)

    def _index(self, folder):
        key = str(folder)
        if key not in self.by:
            idx = {}
            for n in _listing(folder):
                if n.startswith(".") or n.endswith(".studio-partial") or n.endswith(".studio-mismatch"):
                    continue
                f = folder / n
                try:
                    if f.is_symlink() or not f.is_file():
                        continue
                    idx.setdefault(f.stat().st_size, []).append(n)
                except OSError:
                    continue
            self.by[key] = idx
        return self.by[key]

    def landed(self, folder, name, size):
        names = self._index(folder).setdefault(size, [])
        if name not in names:
            names.append(name)

    def same(self, folder, src):
        """The name of a file in `folder` that is byte for byte `src`, or None."""
        try:
            size = src.stat().st_size
        except OSError:
            return None
        cands = self._index(folder).get(size) or []
        if not cands:
            return None
        try:
            want = _sha_file(src)
        except OSError:
            return None
        for n in cands:
            key = str(folder / n)
            if key not in self.sha:
                try:
                    self.sha[key] = _sha_file(folder / n)
                except OSError:
                    self.sha[key] = None
            if self.sha[key] == want:
                return n
        return None


def _vault_has(kit, state, src, name):
    """Adding to My vault: the folder name of a shoot's post kit that already holds this very photo (same name, same
    size, same bytes), or None. Such a photo is in the vault already, from its shoot, and is not copied a second
    time (the vault's own rule since Nov 19: vault.py add). `state` keeps the index and the hashes for one run."""
    try:
        import vault
        if "idx" not in state:
            state["idx"], state["seen"] = vault._shoot_index(kit), {}
        size = src.stat().st_size
        if not state["idx"].get((vault._nfc(name).casefold(), size)):
            return None
        return vault._in_a_shoot(state["idx"], name, size, _sha_file(src), state["seen"])
    except (Exception, SystemExit):  # noqa: BLE001  (a look that can't be had never stops the copy)
        return None


def _todo(m):
    """Is this line of the plan still to copy? (Not one already in, and not one they unticked before pressing again.)"""
    return not m.get("done") and not m.get("skip")


LINKED = "linked"                       # what a move's "sha256" says when the file is a hard link to the library's own
NO_LINK_FOR_TESTS = "STUDIO_NO_LINK_FOR_TESTS"   # only a test sets it: a drive with no hard links (ExFAT, say), so every library file is copied


def _may_link(src, where):
    """Would a library file at src be hard-linked into a folder on the drive of `where` (the same st_dev, links not
    switched off by a test)? Used only to leave its size out of the room check; _link itself decides for real."""
    if not src or os.environ.get(NO_LINK_FOR_TESTS):
        return False
    try:
        return os.stat(src).st_dev == os.stat(where).st_dev
    except OSError:
        return False


def _link(src, dst):
    """Your library (v36 section 13): a library file goes into a single post as a HARD LINK, the same file on the
    drive under a second name: nothing is copied and no space is taken, and taking it out of the post (or the post
    away) never touches the shoot's own file. Only on the same drive (the two folders' st_dev must agree first:
    os.link across drives fails, and a drive that has no links, ExFAT say, refuses), and only when the link is in
    place and IS the very same file (same st_ino and st_dev); otherwise our own new name is taken off again and None
    says the caller makes the usual checked copy. Never over a file that is there. A hard link is never written in
    place by anything of ours: every writer that changes a photo or video makes a new file beside it (see the
    lane's report)."""
    try:
        if os.path.lexists(dst):
            return None
        if os.stat(src).st_dev != os.stat(Path(dst).parent).st_dev:
            return None
        if os.environ.get(NO_LINK_FOR_TESTS):
            raise OSError(errno.EPERM, "no hard links on this drive (a test)")
        os.link(src, dst)
        a, b = os.stat(src), os.stat(dst)
        if (a.st_ino, a.st_dev) == (b.st_ino, b.st_dev):
            return LINKED
        os.unlink(dst)                                      # not the same file after all: our own new name only
    except (OSError, NotImplementedError, AttributeError):
        pass
    return None


def _drop_locked_part(part):
    """T2 (v26 drive safety): our own half-made copy that carries the camera's Protect mark is unlocked and removed.
    Only under the partial name, only a plain file with no second name. True when it is gone."""
    try:
        if part.is_symlink() or not part.is_file() or part.stat().st_nlink > 1 or not this_computer.clear_lock_mark(part):
            return False
        part.unlink()
        return True
    except OSError:
        return False


def _copy_in(src, dst, aside):
    """posts.copy_checked, and a locked original (Protect in the camera, Locked in Finder) never leaves a locked
    half-copy behind that no later try can get past (T2, v26 drive safety). Where the lock came along onto the copy, it
    is taken off the COPY, which then gets its name only when it is the original byte for byte, and is read back. The
    original stays locked and untouched."""
    part = dst.with_name(dst.name + ".studio-partial")
    if this_computer.locked_mark(part):
        _drop_locked_part(part)                             # left by an earlier try
    try:
        return posts.copy_checked(src, dst, aside=aside)
    except OSError:
        if not this_computer.locked_mark(part):
            raise
        try:
            want = _sha_file(src)
            if part.is_symlink() or part.stat().st_nlink > 1 or _sha_file(part) != want or not this_computer.clear_lock_mark(part) or not posts.into_place(part, dst):
                raise
            if _sha_file(dst) != want:
                posts.set_bad_copy_aside(dst, aside)
                return None
            return want
        except OSError:
            if this_computer.locked_mark(part):
                _drop_locked_part(part)
            else:
                try:
                    part.unlink()                           # our own copy under its partial name
                except OSError:
                    pass
            raise


def copy_run(h, log, run, progress, patient=False):
    """Do every copy of a run that is still to do. Each by posts.copy_checked; the same bytes already in the folder
    under ANY name are "already there" (nothing copied twice); a name taken by a different file is left alone and
    the new one comes in under a free name; a copy that does not match is set aside and named.
    A file that was waited for must be the one that was chosen (N22, v26 drive safety: _leave_changed, which says what
    `patient` is).
    Returns (copied now, already there, [names that went wrong], [names whose original could not be reached])."""
    content = h / posts.CONTENT_NAME
    kit = content / run["kit"]
    aside = kit / ".kit" / "copies-set-aside"
    moves = run["moves"]
    copied = there = 0
    bad, gone = [], []
    have, vault_state = _Have(), {}
    progress(done=sum(1 for m in moves if m.get("done")), of=len(moves))
    if os.environ.get(STOP_FOR_TESTS) == "0":
        os._exit(9)                     # a test's own hard stop before the first byte: the plan must already be in the log
    for i, m in enumerate(moves, 1):
        into = kit / m["into"]
        if m.get("skip"):
            continue
        if m.get("done") and (m.get("in_shoot") or _listed(_listing(into), m["dst"]) is not None):
            continue
        src = Path(m["src"])
        try:
            ok = src.is_file()
        except OSError:
            ok = False
        if not ok:
            gone.append(Path(m["src"]).name if m.get("from") == "picked" else Path(m["dst"]).name)
            m["gone"] = True
            m["done"] = False
            m.pop("changed", None)
            continue
        if _leave_changed(m, patient):  # guard (N22): never a file that was not chosen
            if patient:
                gone.append(Path(m["src"]).name)
            continue
        m.pop("gone", None)
        try:
            into.mkdir(parents=True, exist_ok=True)
            got = None
            member = _vault_has(kit, vault_state, src, m["dst"]) if (run.get("mode") == "vault" and m["into"] == "Photos") else None
            same = None if member else have.same(into, src)
            if member:
                m["in_shoot"], m["there"] = member, True    # the vault has it from that shoot's post kit: not copied again
                got = _sha_file(src)
            elif same is not None:
                m["dst"], m["there"] = same, True           # the same bytes are in already, under this name: nothing copied twice
                got = have.sha.get(str(into / same)) or _sha_file(src)
            else:
                spelled = _listed(_listing(into), m["dst"])
                if spelled is not None:                     # the name is taken by a different file: left alone; a free name
                    m["dst"] = new_shoot._free_name(m["dst"], _listing(into))
                    write_log(h, log)
                got = _link(src, into / m["dst"]) if m.get("from") == "library" else None
                if got is not None:
                    m["linked"] = True                      # Your library: the same file, a second name, no second copy
                else:
                    got = _copy_in(src, into / m["dst"], aside)
                if got is not None:
                    have.landed(into, m["dst"], src.stat().st_size)
        except new_shoot.Trouble as t:
            raise Trouble(str(t))
        except OSError as ex:
            write_log(h, log)                   # still "copying", with what is done marked: the next run finishes it
            n = sum(1 for x in moves if x.get("done"))
            raise Trouble(OUR_WORDS["held"].format(why=posts.could_not(ex), n=n, of=len(moves)))
        m["done"] = got is not None
        if got:
            m["sha256"] = got
            if m.get("there"):
                there += 1
            else:
                copied += 1
        else:
            bad.append(Path(m["dst"]).name)
        if i % SAVE_EVERY == 0 or os.environ.get(STOP_FOR_TESTS):
            write_log(h, log)
        progress(done=sum(1 for x in moves if x.get("done")), of=len(moves))
        _stop_for_tests(copied)
    write_log(h, log)
    return copied, there, bad, gone


def _number(kit, mode):
    """The kit's numbered list after photos came in: reel.py's (the one writer; numbers already given never move),
    the vault's own way for the vault. A kit of the single-posts kind with no photo yet keeps a real, empty list
    (one_video.py's), so its pages open on its videos alone."""
    import kit as kit_mod
    if mode == "vault":
        import vault
        try:
            vault.relist(kit, quick=True)
            return True
        except vault.Trouble:
            return True                         # another look is listing it right now: it will show
    photos = kit / "Photos"
    has = False
    try:
        has = any(p.is_file() and not p.name.startswith(".") and p.suffix.lower() in posts.PHOTO for p in photos.iterdir())
    except OSError:
        has = False
    if not has:
        hid = kit / ".kit"
        if not (hid / "sheet.json").exists() and kit_mod.is_single(kit_mod.load_rec(kit)):
            _write_whole(hid / "sheet.json", {"single": True, "folder": str(photos), "photos": [], "retired": []})
        return True
    try:
        return kit_mod.sheet(kit, quick=True) == 0
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def _ensure_kit(content, run):
    """A NEW post kit's folder and its record, made only once the run is in the log (the log first: a stop at any
    moment leaves either nothing at all, or a line in the log the next run finishes from). Made again it changes
    nothing; a folder of that name that this run did not make is never written into."""
    import kit as kit_mod
    kit = content / run["kit"]
    if _listed(_listing(content), run["kit"]) is None:
        kit = _make_kit_folder(content, run["kit"], run["id"])
    elif _folder_run(kit) != run["id"]:
        raise Trouble(OUR_WORDS["no_kit"])      # a folder of that name, and not the one this run made: never written into
    pointing = run.get("road") == "points"      # ours (kit points): a kit that points has no Photos or Footage folder: nothing is copied
    try:
        for sub in ("Photos", "Footage"):
            if not pointing:
                (kit / sub).mkdir(exist_ok=True)
        if not (kit / ".kit" / "kit.json").exists():
            # the record at once, so the kit appears first (with a bar) while its photos come in
            rec = {"name": run.get("name") or run["kit"], "date": run.get("date") or _now()[:10], "folder": run["kit"],
                   "source": "box", "box_run": run["id"], "photos": [], "making": True, "made": _now()}
            if pointing:
                rec["points"] = True
            kit_mod.save_rec(kit, rec)
    except OSError as ex:
        raise Trouble(OUR_WORDS["held"].format(why=posts.could_not(ex), n=0, of=len(run["moves"])))
    return kit


def finish_run(h, log, run, progress=None, patient=False):
    """Copy what is still to copy, then make the kit ready: its record (no longer "making"), its numbered list,
    and, for a single post, the page it was started for. Returns {"go", "copied", "there", "words", "left"}.
    What could not be reached (a drive unplugged, a file moved) is never passed over in silence: what is in is made
    ready, the run stays in the log as "waiting", and Waiting is raised with the line that says how many are in and
    which are not. A file that was waited for must be the one that was chosen, by what the log noted of it (N22, v26
    drive safety); another file is not taken, and that is said ("left"). `patient`: _leave_changed."""
    import kit as kit_mod
    progress = progress or (lambda **k: None)
    content = h / posts.CONTENT_NAME
    kit = content / run["kit"]
    mode = run.get("mode")
    if run.get("made_kit"):
        kit = _ensure_kit(content, run)
    try:
        ok = kit.is_dir() and not kit.is_symlink()
    except OSError:
        ok = False
    if not ok:
        raise Trouble(OUR_WORDS["no_kit"])
    if run.get("road") == "points":
        return _finish_points(h, log, run, progress, kit, patient)       # ours (kit points): nothing is copied
    pointed = None
    if mode == "vault" and run.get("points"):
        # My vault POINTS (lane V's door, vault.point): nothing copied, nothing moved; safe twice, so a run pressed
        # again or finished after a cut-off points at nothing a second time
        import vault
        progress(state="working", words=OUR_WORDS["pointing"])
        try:
            pointed = vault.point([x["src"] for x in run["points"] if not x.get("skip")], vault_kit=kit)
        except vault.Trouble as t:
            raise Trouble(str(t))
        run["pointed"] = {"added": pointed.get("added", 0), "there": pointed.get("there", 0), "when": _now()}
        write_log(h, log)
    saying = OUR_WORDS["linking"] if all(m.get("from") == "library" for m in run["moves"] if not m.get("skip")) and run["moves"] else OUR_WORDS["working"]
    copied, there, bad, gone = copy_run(h, log, run, lambda **k: progress(state="working", words=saying.format(n=k["done"], of=k["of"]), **k), patient)
    left_line = _left_out_of(run)
    moves = [m for m in run["moves"] if not m.get("skip")]
    n_in = sum(1 for m in moves if m.get("done"))
    progress(state="working", words=OUR_WORDS["numbering"], done=n_in, of=len(moves))
    if run.get("made_kit") or mode == "add":
        try:
            in_kit = sorted(p.name for p in (kit / "Photos").iterdir() if p.is_file() and not p.name.startswith(".")
                            and not p.name.endswith(".studio-partial") and p.suffix.lower() in posts.PHOTO)
        except OSError:
            in_kit = None

        def note(rec):
            if in_kit is not None and not rec.get("photos_dir"):
                rec["photos"] = in_kit
            rec.pop("making", None)
        kit_mod.update_rec(kit, note)
    if mode == "add" and n_in and kit_mod.load_rec(kit).get("singles") is True:
        # added from a single post's own page (the standing Single posts kit): the files join THAT single post.
        # Noted before the list is made again, so a page that sees the new list already sees whose they are.
        import single_posts
        try:
            single_posts.added(kit, run, join_reel=False)
        except single_posts.Trouble as t:       # its record can't be read right now: said, and the run stays to be finished
            raise Trouble(str(t))
    numbered = _number(kit, mode)
    if mode == "add" and n_in and kit_mod.load_rec(kit).get("singles") is True:
        # and only now, with the list made again, the reel's order: a photo new to the kit has its number at last
        import single_posts
        single_posts.join_reel_of(kit, run)
    if mode in ("vault", "single") or (mode == "add" and kit_mod.load_rec(kit).get("singles") is True):
        # the library's own reading for search starts as things come in (v36 section 8): the vault's photos, and a
        # single post's own, which the library lists too. Never waits on it.
        try:
            import photo_words
            import vault
            photo_words.opened(kit)
            v = vault.find()
            if v is not None and mode != "vault":
                photo_words.opened(v)
        except (Exception, SystemExit):  # noqa: BLE001
            pass
    go = ""
    if mode == "single":
        if n_in:
            import single_posts
            try:
                go = single_posts.finish(kit, run)
            except single_posts.Trouble as t:
                if not gone:                    # (with something still to come, the line below says what is missing)
                    raise Trouble(str(t))
    elif mode == "kit":
        make = (run.get("ask") or {}).get("make")
        go = new_shoot.go(kit.name)[make] if make in MAKES else kit_page(kit.name)
        try:      # Dec 3, round 2: a kit started from "Add a post on <day>" on the calendar remembers that day
            import ideas
            ideas.claim_kit(kit)
        except (Exception, SystemExit):  # noqa: BLE001
            pass
    elif mode == "vault":
        go = new_shoot.vault_go(kit.name)["reel"] if (run.get("ask") or {}).get("make") == "reel" else kit_page(kit.name)
    else:
        go = kit_page(kit.name)
    run["status"] = "problems" if bad else ("waiting" if gone else ("done" if numbered else "unnumbered"))
    if bad:
        run["problems"] = bad[:50]
    run["finished"] = _now()
    write_log(h, log)
    _clear_staged(run)
    if bad:
        n = len(bad)
        raise Trouble(OUR_WORDS["mismatch"].format(n=n, they="it's" if n == 1 else "they're", them="it" if n == 1 else "them"))
    if left_line and not n_in and not gone and not (pointed or {}).get("added") and not (pointed or {}).get("there"):
        raise Trouble(left_line)        # N22: nothing at all is in, and why
    if gone:
        if left_line:
            left_line = " " + left_line
        if not n_in:
            raise Waiting(OUR_WORDS["src_gone"].format(name=gone[0]) + left_line)
        shown = ", ".join(gone[:3]) + ("…" if len(gone) > 3 else "")
        raise Waiting(OUR_WORDS["waiting_one" if len(gone) == 1 else "waiting_many"].format(n=n_in, of=len(moves), k=len(gone), names=shown) + left_line)
    if not numbered:
        raise Trouble(OUR_WORDS["unnumbered"])
    words = (OUR_WORDS["all_there"] if not copied and there else
             OUR_WORDS["added_there"].format(n=copied, m=there) if there else OUR_WORDS["added"].format(n=copied))
    if pointed is not None:     # the vault's own words for what it now points at; what was dragged in said after
        words = str(pointed.get("words") or "") if not moves else (str(pointed.get("words") or "") + " " + words).strip()
        copied, there = copied + int(pointed.get("added") or 0), there + int(pointed.get("there") or 0)
    return {"go": go, "copied": copied, "there": there, "words": words, "kit": kit.name, "left": left_line}


def _points_todo(run):
    return [x for x in run.get("points") or [] if isinstance(x, dict) and not x.get("skip")]


def _finish_points(h, log, run, progress, kit, patient=False):
    """ours (kit points): the pointing road of finish_run. A new post kit, or + Add photos on a kit that points:
    what was chosen is POINTED AT where it is (kit_points.point: only the kit's own record is written; the files
    are read, never copied, moved or changed), the kit's numbered list is written from that record, and its small
    copies (a 520 and a 1600 of every photo; each video's facts) are made now, while the files can be reached, so
    the kit looks the same with the drive unplugged. The videos' stills and small 540p copies follow in a job of
    their own (kit_points.start_warm). Safe twice; a run cut off is finished by the next from the log. A file that
    can't be read at that moment is never numbered and never passed over in silence: the run stays "waiting"."""
    import kit as kit_mod
    import kit_points
    mode = run.get("mode")
    for x in _points_todo(run):
        if not x.get("done"):
            _leave_changed(x, patient)  # guard (N22, v26 drive safety): never a file that was not chosen
    left_line = _left_out_of(run)
    todo = _points_todo(run)
    of = len(todo)
    progress(state="working", words=OUR_WORDS["kp_working"].format(n=sum(1 for x in todo if x.get("done")), of=of), done=0, of=2 * of)
    if os.environ.get(STOP_FOR_TESTS) == "0":
        os._exit(9)                     # a test's own hard stop before anything is pointed at: the plan must already be in the log
    try:
        res = kit_points.point(kit, [x["src"] for x in todo if not x.get("changed")], run=run["id"],
                               progress=lambda i, n: progress(state="working", words=OUR_WORDS["kp_working"].format(n=i, of=n), done=i, of=2 * n))
    except kit_points.Trouble as t:
        raise Trouble(str(t))
    gone = []
    for x in todo:
        pid = None if x.get("changed") else res["by_path"].get(x["src"]) or res["by_path"].get(os.path.abspath(x["src"]))
        if pid:
            x["done"], x["id"] = True, pid
            x.pop("gone", None)
        else:
            x["done"], x["gone"] = False, True
            gone.append(Path(x["src"]).name)
    run["pointed"] = {"added": res["added"], "there": res["there"], "when": _now()}
    write_log(h, log)
    if (os.environ.get(STOP_FOR_TESTS) or "").isdigit() and int(os.environ[STOP_FOR_TESTS]) >= 1:
        os._exit(9)                     # a test's own hard stop after the record is written, before the list is made
    n_in = sum(1 for x in todo if x.get("done"))
    progress(state="working", words=OUR_WORDS["numbering"], done=of, of=2 * of)
    try:
        kit_points.relist(kit)
        numbered = True
    except kit_points.Trouble as t:
        raise Trouble(str(t))
    try:
        warmed = kit_points.warm(kit, ids=res["ids"], progress=lambda what, i, n: progress(
            state="working", words=OUR_WORDS["kp_warming"].format(n=i, of=n) if what == "photos" else OUR_WORDS["numbering"],
            done=of + (i * of // max(1, n) if what == "photos" else of), of=2 * of))
    except (Exception, SystemExit) as e:  # noqa: BLE001  (a small copy is never why a kit isn't made: the next look makes it)
        say(f"(the small copies of {kit.name!r} are still to make: {e.__class__.__name__})")
        warmed = {"waiting": res["ids"]}
    try:
        names = kit_points.photo_names(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        names = None

    def note(rec):
        if names is not None:
            rec["photos"] = names
        rec.pop("making", None)
    kit_mod.update_rec(kit, note)
    kit_mod._photo_words_started(kit)
    if mode == "kit":
        make = (run.get("ask") or {}).get("make")
        go = new_shoot.go(kit.name)[make] if make in MAKES else kit_page(kit.name)
        try:
            import ideas
            ideas.claim_kit(kit)
        except (Exception, SystemExit):  # noqa: BLE001
            pass
    else:
        go = kit_page(kit.name)
    run["status"] = "waiting" if gone else ("done" if numbered else "unnumbered")
    run["finished"] = _now()
    write_log(h, log)
    if not os.environ.get(kit_points.NO_JOB_FOR_TESTS):
        kit_points.start_warm(kit)      # the videos' stills and small copies, in a job of their own
    if left_line and not n_in and not gone:
        raise Trouble(left_line)        # N22: nothing at all is in, and why
    if gone:
        if left_line:
            left_line = " " + left_line
        if not n_in:
            raise Waiting(OUR_WORDS["kp_src_gone"].format(name=gone[0]) + left_line)
        shown = ", ".join(gone[:3]) + ("…" if len(gone) > 3 else "")
        raise Waiting(OUR_WORDS["kp_waiting_one" if len(gone) == 1 else "kp_waiting_many"].format(n=n_in, of=of, k=len(gone), names=shown) + left_line)
    words = OUR_WORDS["kp_done"] if mode == "kit" else (OUR_WORDS["kp_none_new"] if not res["added"] else res["words"])
    cut = _cut_short(kit, warmed["waiting"])
    if cut:                             # the drive went before the pictures were made: never called simply ready
        words = OUR_WORDS["kp_done_cut"].format(**cut) if mode == "kit" else words + OUR_WORDS["kp_added_cut"].format(**cut)
    return {"go": go, "copied": res["added"], "there": res["there"], "words": words, "kit": kit.name, "points": True, "left": left_line}


def _cut_short(kit, waiting):
    """ours (kit points): {"n": "6 photos", "drive"} when photos just added have no small pictures yet because their
    drive was unplugged meanwhile; else None (a video's always finish afterwards, in a job of their own)."""
    import kit_points
    try:
        kit_points.forget_drives()
        pts = kit_points.load(kit)
        out = [kit_points.where(kit, pts[i]) for i in waiting if i in pts and pts[i]["what"] == "photo"]
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    away = [x for x in out if x["state"] == "away"]
    if not away:
        return None
    names = sorted({x["drive"] for x in away if x["drive"]})
    return {"n": f"{len(away):,} photo{'' if len(away) == 1 else 's'}", "drive": names[0] if len(names) == 1 else "the drive"}


def _clear_staged(run):
    """Our own staged copy of a dragged file, once its copy is in the kit and checked: scratch, never an original.
    Only a file inside this run's own tray's staged folder."""
    d = tray_dir(run["id"]) / "staged"
    for m in run["moves"]:
        if m.get("from") != "dropped" or not m.get("done"):
            continue
        p = Path(m["src"])
        try:
            if p.parent == d and ITEM_ID.fullmatch(p.name) and p.is_file() and not p.is_symlink():
                p.unlink()
        except OSError:
            pass


def _free(where):
    """Room on the drive `where` is on, or None when the drive can't say. STUDIO_BOX_FREE_FOR_TESTS (only a test
    sets it) is a pretend number of bytes, so "no room" can be tried without filling a drive."""
    v = os.environ.get("STUDIO_BOX_FREE_FOR_TESTS")
    if v and v.isdigit():
        return int(v)
    return this_computer.free_bytes(where)


def _room(where, need):
    free = _free(where)
    if free is not None and need + ROOM_SPARE > free:
        raise Trouble(OUR_WORDS["room"].format(need=_size(need), free=_size(free)))


def start_run(tray, ask):
    """From a tray and what was asked, the run: found again (a tray made twice), or planned and logged before a
    byte is copied. Returns (the Assistant folder, the log, the run). Raises NeedsName before anything is made
    when a new kit's name is taken; Trouble for every other stop."""
    import kit as kit_mod
    mode = tray["mode"]
    ticked = set(ask.get("ticked") or [])
    items = [it for it in tray["items"] if it["id"] in ticked and it.get("ready") and isinstance(it.get("src"), str)]
    if not items:
        raise Trouble(OUR_WORDS["need_any"])
    if mode == "kit" and KIT_NEEDS_PHOTO and not any(it["kind"] == "photo" for it in items):
        raise Trouble(OUR_WORDS["need_photo"])
    if studio_file.cant_read():         # T16: settings that can't be read right now are never "no Assistant folder yet"
        raise Trouble(studio_file.CANT_READ)
    h, there = new_shoot.where_home()
    if there:
        log = read_log(h)
        run = next((r for r in log["runs"] if r["id"] == tray["id"]), None)
    else:
        log, run = {"runs": []}, None   # (T16: where_home has already stopped when an Assistant folder from before is on a drive)
    # ours (kit points): a NEW post kit, and + Add photos on a kit that points, POINT at what was chosen where it is
    # (kit_points.py): nothing is copied, so nothing is planned to copy and no room is asked for. A run found again
    # keeps the road it started on; + Add photos on a kit that holds copies still copies (ADD_TO_OLDER_KIT).
    road = _road(mode, run, tray)
    chosen = items                      # every ticked item, for the date a new kit is named by
    # My vault points at what was chosen where it is (her v35, section 4): only what was dragged in is copied
    points = [it for it in items if it.get("from") == "picked"] if ((mode == "vault" and VAULT_POINTS) or road == "points") else []
    if points:
        items = [it for it in items if it.get("from") != "picked"]
    if road == "points":
        if not points or items:
            raise Trouble(OUR_WORDS["kp_no_drag"])      # a dragged file: a page can't say where it is, so it can't be pointed at. Said, never left out in silence
        items = []                      # nothing is ever copied into a kit that points
    done_before = {m.get("item") for m in (run or {}).get("moves", []) if m.get("done")}
    room_at = h if there else h.parent
    # a library file costs no room only when it will be LINKED: on the same drive as the Assistant folder, with links
    # on; one the library points at on another drive (or on a drive with no links) is copied in full, so it counts
    need = sum(it.get("size") or 0 for it in items if it["id"] not in done_before and not (it.get("from") == "library" and _may_link(it.get("src"), room_at)))
    if road != "points":                # ours (kit points): nothing is copied on the pointing road, so no room is asked for
        _room(room_at, need)
    if run is None and mode == "kit":
        # the name is settled before anything at all is made: an Assistant folder, a kit, a line in the log
        content = h / posts.CONTENT_NAME
        when = photo_date([it["src"] for it in chosen if it["kind"] == "photo"] or [it["src"] for it in chosen])
        name, folder = kit_folder_for(ask.get("name"), when, content)
        if this_computer.WINDOWS and kit_mod._kit_too_long(content / folder):
            raise Trouble(OUR_WORDS["too_deep"])
    h, made_home = new_shoot.ensure_home()
    if made_home:
        say(f"Made \"{posts.HOME_NAME}\" at {h} for their posts.")
        log = read_log(h)
    content = h / posts.CONTENT_NAME
    content.mkdir(parents=True, exist_ok=True)
    kind = ask.get("kind")
    if run is None:
        run = {"id": tray["id"], "mode": mode, "started": _now(), "status": "copying", "moves": [],
               "ask": {"make": ask.get("make"), "kind": kind, "piece": tray.get("piece")}}
        if road == "points":
            run["road"] = "points"      # ours (kit points)
        if isinstance(ask.get("plan"), dict):
            run["ask"]["plan"] = ask["plan"]     # round 9: a single post idea's order, layouts and marks (single_posts._plan_for)
        if mode == "kit":
            # only the name is settled here: the folder and its record are made by finish_run (_ensure_kit), AFTER
            # the run is in the log, so a stop in between never leaves a half-made kit the log knows nothing of
            kit = content / folder
            run.update(kit=folder, name=name, date=when[:10], made_kit=True)
        elif mode == "add":
            kit = _existing_kit(tray.get("kit"))
            if kit is None or kit_mod.is_vault(kit_mod.load_rec(kit)):
                raise Trouble(OUR_WORDS["no_kit"])
            no = add_refusal(kit)
            if no:
                raise Trouble(no)
            run.update(kit=kit.name, name=str(kit_mod.load_rec(kit).get("name") or kit.name))
        elif mode == "vault":
            import vault
            try:
                kit, _made = vault.ensure()
            except vault.Trouble as t:
                raise Trouble(str(t))
            run.update(kit=kit.name, name=str(kit_mod.load_rec(kit).get("name") or kit.name))
        else:
            import single_posts
            try:
                kit = single_posts.standing_kit(kind)
            except single_posts.Trouble as t:   # N26 (v26 drive safety): its own plain line, never the box's general one
                raise Trouble(str(t))
            run.update(kit=kit.name, name=single_posts.WORDS["h1_plain"])
        log["runs"].append(run)
    else:
        run["status"] = "copying"
        run["again"] = _now()
        kit = content / run["kit"]
        for m in run["moves"]:
            # pressed again: a line still to copy that they have since unticked is passed over (so a photo that is
            # really gone can be let go of); ticked again, it is tried again
            if not m.get("done"):
                if m.get("item") in ticked:
                    m.pop("skip", None)
                else:
                    m["skip"] = True
        if road == "points":
            for x in run.get("points") or []:       # ours (kit points): the same for what is still to point at
                if not x.get("done"):
                    if x.get("item") in ticked:
                        x.pop("skip", None)
                    else:
                        x["skip"] = True
        _as_chosen_now(run, tray)       # N22 (v26 drive safety)
    if points:      # in the log with the plan, before anything is written: what the vault will point at (never copied)
        have = {x.get("item") for x in run.get("points") or []}
        run["points"] = list(run.get("points") or []) + [
            dict({"item": it["id"], "src": it["src"], "kind": it["kind"], "size": it.get("size"), "mtime_ns": it.get("mtime_ns")},
                 **({"head": it["head"]} if "head" in it else {}))      # N22 (v26 drive safety): what each was when it was chosen
            for it in points if it["id"] not in have]
    dirs = target_dirs(kit, mode, (run.get("ask") or {}).get("kind"))
    _plan_moves(run, items, kit, dirs)
    write_log(h, log)                           # the plan first, before a byte is copied
    return h, log, run


def _road(mode, run, tray):
    """ours (kit points): "points" when this run points at what was chosen instead of copying it: a new post kit
    (KIT_POINTS), and + Add photos on a kit that points. A run found again keeps the road it was started on (a run
    cut off before this version carries no road: it copies, as it began). Everything else: None."""
    if run is not None:
        return "points" if run.get("road") == "points" else None
    if not KIT_POINTS:
        return None
    if mode == "kit" and os.environ.get(COPIES_FOR_TESTS):
        return None                     # only a test sets it: a kit made the way every kit was made before (copies)
    if mode == "kit":
        return "points"
    if mode == "add":
        try:
            import kit_points
            k = _existing_kit(tray.get("kit"))
            return "points" if k is not None and kit_points.is_pointing(k) else None
        except (Exception, SystemExit):  # noqa: BLE001
            return None
    return None


def _reachable_now(run, patient=False):
    """Has anything this run is waiting for come back (its drive plugged in again, the file put back)? `patient` (N22):
    another file that sits at its place, and was seen there before, is not it coming back."""
    lines = _points_todo(run) if run.get("road") == "points" else []             # ours (kit points)
    for x in [x for x in lines if not x.get("done")] + [m for m in run["moves"] if _todo(m)]:
        try:
            if Path(x["src"]).is_file() and not (patient and x.get("changed") and not _still_chosen(x)):
                return True
        except OSError:
            pass
    return False


def _too_old(run):
    try:
        return time.time() - datetime.fromisoformat(str(run.get("started"))).timestamp() > WAIT_KEEP
    except (TypeError, ValueError):
        return False


def _same_kit(run, tray):
    """N22: do this run and the box being made now belong to the same post kit?"""
    if tray.get("mode") in ("vault", "single"):
        return run.get("mode") == tray["mode"]
    return tray.get("mode") == "add" and run.get("kit") == tray.get("kit")


def finish_unfinished(but=None, tray=None):
    """A run that was cut off (the computer went off, the job was killed) is finished by the next: every copy that
    still can be made is made, its kit is made ready and no longer marked as being made. A run whose originals
    can't be reached right now (their drive is unplugged) is NOT given up: what is in is made ready, the run stays
    "waiting", and every later run looks again; only after WAIT_KEEP is it let go ("problems": what is in is in).
    `tray` (N22, v26 drive safety): the box whose job is asking. Any box finishes a run whose files are the ones that were
    chosen, as before. Where another file is at a waited-for place, a box of another post kit leaves that line waiting
    for its own file (and says so, once); a box of the same post kit, or the `finish` command, leaves it out and says so.
    A run whose job is still alive is left to it. Returns how many runs were finished. Never raises for one run's
    trouble."""
    import kit as kit_mod
    h = _assistant_home()
    if h is None or posts.content_gone(h) or posts.home_other():
        # T48 (v26 drive safety): Your Content was renamed or moved by hand. Finishing a run now would make a new, empty one
        # and a second post kit in it, and nothing would ever say so again: the runs wait, and what follows says it
        return 0
    try:
        log = read_log(h)
    except Trouble:
        return 0
    n = 0
    for run in log["runs"]:
        if run.get("status") not in UNFINISHED or run["id"] == but:
            continue
        j = _json(job_path(run["id"])) if tray_ok(run["id"]) else {}
        if j.get("state") == "working" and _job_alive(run["id"], j) is not False and j.get("pid") != os.getpid():
            continue
        patient = tray is not None and not _same_kit(run, tray)
        if run["status"] == "waiting" and not _reachable_now(run, patient):
            if _too_old(run):
                run["status"] = "problems"      # let go of after WAIT_KEEP; what is in is in
                try:
                    write_log(h, log)
                except Trouble:
                    pass
            continue
        try:
            out = finish_run(h, log, run, patient=patient)
            if tray_ok(run["id"]) and tray_dir(run["id"]).is_dir():
                job_write(run["id"], state="done", words=" ".join(t for t in (out["words"], out["left"]) if t), kit=out["kit"], go=out["go"],
                          name=run.get("name") or "", done=len(run["moves"]), of=len(run["moves"]), **({"stay": True} if out["left"] else {}))
            n += 1
        except Trouble as t:
            say(f"A run that was cut off ({run['kit']}) could not be finished yet: {t}")
            # It stays in the log as it is ("copying" or "waiting") and is tried again by the next run; the kit it
            # was making is not left marked as being made (what is in is in, each one checked).
            try:
                if run.get("status") in UNFINISHED and _too_old(run):
                    run["status"] = "problems"
                    run["finished"] = _now()
                    write_log(h, log)
                if run.get("made_kit") and (h / posts.CONTENT_NAME / run["kit"] / ".kit" / "kit.json").exists() \
                        and _folder_run(h / posts.CONTENT_NAME / run["kit"]) == run["id"]:
                    kit_mod.update_rec(h / posts.CONTENT_NAME / run["kit"], lambda rec: rec.pop("making", None))
            except (Trouble, OSError, ValueError):
                pass
        except (Exception, SystemExit) as e:  # noqa: BLE001
            say(f"A run that was cut off ({run['kit']}) could not be finished: {e.__class__.__name__}")
    return n


def run_job(tid):
    """`job <tray>`: the page server's detached run. One at a time (a lock); every line the page sees is in the
    tray's job record. A name that is taken leaves the job "taken" with nothing made (exit 4)."""
    import kit as kit_mod
    HOME.mkdir(parents=True, exist_ok=True)
    tray = tray_load(tid)
    if tray is None or not isinstance(tray.get("ask"), dict):
        say("STOP: no such tray.")
        return 2
    name = str((tray.get("ask") or {}).get("name") or "")
    with kit_mod._held(LOCK, 600.0) as got, _job_lock(tid):
        if got is False:
            job_write(tid, state="stopped", words=OUR_WORDS["busy"], name=name)
            say("Something else is being copied in right now.")
            return 3
        job_write(tid, state="working", words=OUR_WORDS["starting"], done=0, of=0, name=name)
        try:
            finish_unfinished(but=tid, tray=tray)
        except (Exception, SystemExit) as e:  # noqa: BLE001  (an older run's trouble never stops this one)
            say(f"(could not look for runs that were cut off: {e.__class__.__name__})")
        kit_name = [None]
        run = None

        def progress(**k):
            job_write(tid, name=name, kit=kit_name[0], **k)

        def counts():
            moves = [m for m in (run or {}).get("moves", []) if not m.get("skip")]
            if (run or {}).get("road") == "points":         # ours (kit points): what was pointed at is what was done
                moves = _points_todo(run)
            return {"done": sum(1 for m in moves if m.get("done")), "of": len(moves)}
        try:
            h, log, run = start_run(tray, tray["ask"])
            kit_name[0] = run["kit"]
            name = run.get("name") or name
            if run.get("road") == "points":
                progress(state="working", words=OUR_WORDS["kp_working"].format(n=0, of=len(_points_todo(run))), done=0, of=2 * len(_points_todo(run)))
            else:
                progress(state="working", words=OUR_WORDS["working"].format(n=0, of=len(run["moves"])), done=0, of=len(run["moves"]))
            out = finish_run(h, log, run, progress)
            left_line = _tell_left(h, log, lambda r: True, here=run)        # N22: said once, by the next box that ends well
        except NeedsName as t:
            job_write(tid, state="taken", words=str(t), name=name)
            say("NAME TAKEN: " + str(t))
            return 4
        except (Trouble, new_shoot.Trouble) as t:
            job_write(tid, state="stopped", words=str(t), name=name, kit=kit_name[0], **counts())
            if run is not None and _left_out_of(run) and _left_out_of(run) in str(t):
                try:
                    _tell_left(h, log, lambda r: r is run)      # N22: the line just shown says it
                except (Trouble, OSError):
                    pass
            say("STOP: " + getattr(t, "chat", str(t)))      # (T16: the chat's own line has the two ways on; a page never sees it)
            return 1
        except (Exception, SystemExit) as e:  # noqa: BLE001
            job_write(tid, state="stopped", words=OUR_WORDS["stopped"], name=name, kit=kit_name[0], **counts())
            say(f"STOP: {e.__class__.__name__}: {str(e)[:200]}")
            return 1
        words = OUR_WORDS["opening"] if tray["mode"] in ("kit", "single") else out["words"]
        if left_line:                   # N22: what is in is in, and what was left out is said, in sight for a while
            job_write(tid, state="done", words=out["words"] + " " + left_line, kit=out["kit"], go=out["go"], name=name, stay=True,
                      **dict(counts(), **({"points": True} if out.get("points") else {})))
        elif out.get("points"):
            # ours (kit points): the pointing road's own line (nothing was copied, so "each one checked" is never said)
            job_write(tid, state="done", words=out["words"], kit=out["kit"], go=out["go"], name=name, points=True, **counts())
        else:
            job_write(tid, state="done", words=words, kit=out["kit"], go=out["go"], name=name, **counts())
        if tray["mode"] == "kit":
            # round 13: the box stays open now (the ideas question), so the post kit page isn't what starts the photos'
            # small copies: they start here, for the photos the ideas and the pages show
            try:
                import arrange
                k = arrange.kit_by_name(out["kit"])
                if k is not None:
                    arrange.start_previews(k)
            except (Exception, SystemExit):  # noqa: BLE001
                pass
        say(f"Done: {out['kit']} ({out['copied']} {'added' if tray['mode'] == 'vault' else 'pointed at, nothing copied' if out.get('points') else 'copied'}, {out['there']} already there)")
        return 0


# ---------------------------------------------------------------- what the box says for each mode

def box_facts(tray):
    """The words that depend on the mode and the kit, for the page: the title (markup of ours: an <em> round the
    accent word, the kit's name escaped), the lede, the button."""
    import html
    mode = tray["mode"]
    out = {"talking_ok": addons.talking_possible(), "pc": bool(this_computer.WINDOWS), "library": library_ok(tray),
           "points": _road(mode, None, tray) == "points"}       # ours (kit points): this box points, it does not copy
    if mode == "add":
        import kit as kit_mod
        kit = _existing_kit(tray.get("kit"))
        name = str(kit_mod.load_rec(kit).get("name") or kit.name) if kit is not None else ""
        out.update(title=OUR_WORDS["add_title"].format(name=html.escape(name)), lede=OUR_WORDS["add_lede"], go=OUR_WORDS["add_go"])
        if out["library"]:
            # + Add on a single post's own page (v36 section 13): it is one post, not a post kit
            out.update(title=OUR_WORDS["post_add_title"], lede=OUR_WORDS["post_add_lede"], go=OUR_WORDS["post_add_go"])
    elif mode == "vault":
        out.update(title=OUR_WORDS["vault_title"], lede=OUR_WORDS["vault_lede"], go=OUR_WORDS["vault_go"])
    elif mode == "single":
        out.update(title=WORDS["single_title"], lede=WORDS["single_lede"], go=WORDS["start"])
    else:
        out.update(title=WORDS["kit_title"], lede=WORDS["kit_lede"], go=WORDS["kit_go"])
    return out


# What each kind of single post needs ticked (ours, theirs to confirm): a reel of just photos, a carousel and
# stories are made of photos; a talking reel and B-roll of a video; behind the scenes of either.
NEEDS = {"photos": "photo", "bts": "any", "talking": "video", "broll": "video", "carousel": "photo", "stories": "photo"}
SINGLE_KINDS = tuple(NEEDS)


def needs_line(kind, items):
    """The line that says what a single post of this kind still needs, or "" when it has it."""
    want = NEEDS.get(kind)
    kinds = {it["kind"] for it in items}
    what = WORDS["m_" + kind]
    if want == "photo" and "photo" not in kinds:
        return OUR_WORDS["need_photos"].format(what=what)
    if want == "video" and "video" not in kinds:
        return OUR_WORDS["need_video"].format(what=what)
    return ""


# ---------------------------------------------------------------- the routes

GET_ROUTES = ("/box.js", "/box-thumb", "/box-status", "/single-posts", "/single-posts-data", "/single-cover", "/talk-cover")   # round 30: /talk-cover
POST_ROUTES = ("/box-open", "/box-choose", "/box-drop-start", "/box-drop", "/box-make", "/single-rename", "/single-open", "/single-archive", "/box-library")   # round 35: /single-archive


def _send(handler, obj, code=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    _send_bytes(handler, body, "application/json; charset=utf-8", code)


def _send_bytes(handler, body, ctype, code=200, cache="no-store"):
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", cache)
        handler.send_header("X-Content-Type-Options", "nosniff")
        handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _one(q, key):
    v = q.get(key, [""])
    return v[0] if v else ""


def thumb_bytes(tid, iid):
    """A small JPEG of one chosen photo (made once, in the tray's own thumbs folder), or None. Photos only."""
    if not tray_ok(tid) or not isinstance(iid, str) or not ITEM_ID.fullmatch(iid):
        return None
    tray = tray_load(tid)
    it = next((x for x in (tray or {}).get("items", []) if x["id"] == iid), None) if tray else None
    if it is None or it["kind"] != "photo" or not it.get("ready") or not isinstance(it.get("src"), str):
        return None
    out = tray_dir(tid) / "thumbs" / (iid + ".jpg")
    try:
        if not out.is_file():
            import pictures
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_name(f".{iid}.{os.getpid()}.{threading.get_ident()}.jpg")
            if not pictures.make_jpeg(Path(it["src"]), tmp, THUMB):
                try:
                    tmp.unlink()            # our own scratch picture
                except OSError:
                    pass
                return None
            this_computer.replace(tmp, out)
        data = out.read_bytes()
    except (OSError, Exception):  # noqa: BLE001  (a picture is a nicety, never a stop)
        return None
    return data if data[:2] == b"\xff\xd8" else None


def handle_get(handler, path, query):
    import arrange
    try:
        if not arrange.our_host(handler) or _cross_site(handler):
            return _send(handler, {"ok": False}, 403)
        q = parse_qs(query or "", keep_blank_values=True)
        if path == "/box.js":
            import new_kit_box_js
            return _send_bytes(handler, new_kit_box_js.script().encode("utf-8"), "text/javascript; charset=utf-8")
        if path == "/box-thumb":
            data = thumb_bytes(_one(q, "tray"), _one(q, "id"))
            if data is None:
                return _send(handler, {"ok": False}, 404)
            return _send_bytes(handler, data, "image/jpeg", cache="private, max-age=3600")
        if path == "/box-status":
            if _one(q, "points"):
                # ours (kit points): how a kit that points stands, for the strip on its pages. Rides this path; no tray.
                import kit_points
                code, out = kit_points.status_for_route(_one(q, "points"))
                return _send(handler, out, code)
            tid = _one(q, "tray")
            if not tid:
                return _send(handler, {"ok": True, "making": making()})
            if not tray_ok(tid):
                return _send(handler, {"ok": False}, 404)
            return _send(handler, dict(job(tid), ok=True))
        if path in ("/single-posts", "/single-posts-data", "/single-cover", "/talk-cover"):   # round 30: /talk-cover
            import single_posts
            return single_posts.handle_get(handler, path, q)
        return _send(handler, {"ok": False}, 404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        return _send(handler, {"ok": False, "words": OUR_WORDS["didnt"]}, 500)


def _start_job(tid):
    """`new_kit_box.py job <tray>`, detached so it outlives this request (and the page server)."""
    logs = HOME / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    with open(logs / "box.log", "ab") as out:
        p = this_computer.popen_detached([sys.executable, str(HERE / "new_kit_box.py"), "job", tid],
                                         stdin=subprocess.DEVNULL, stdout=out, stderr=out)
    d = _json(job_path(tid))
    if d.get("state") == "working" and not d.get("of"):
        try:
            _write_whole(job_path(tid), dict(d, pid=p.pid))     # so a job that died before its first line reads as stopped
        except OSError:
            pass
    return p


def _post_drop(handler, query):
    import arrange
    refused = arrange.guard(handler, "application/octet-stream", CHUNK_CAP, "/box-drop")
    if refused is None and _cross_site(handler):
        refused = (403, arrange.NOT_UNDERSTOOD)
    if refused:
        arrange._drain(handler)
        return _send(handler, {"ok": False, "words": refused[1]}, refused[0])
    q = parse_qs(query or "", keep_blank_values=True)
    tid, iid, at, sha = _one(q, "tray"), _one(q, "id"), _one(q, "at"), _one(q, "sha")
    n = int(handler.headers.get("Content-Length"))
    if not tray_ok(tid) or not ITEM_ID.fullmatch(iid) or not re.fullmatch(r"[0-9]{1,12}", at) or not SHA.fullmatch(sha):
        arrange._drain(handler)
        return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
    code, out = drop_piece(tid, iid, int(at), sha, handler.rfile, n)
    return _send(handler, out, code)


def handle_post(handler, path, query):
    import arrange
    try:
        if path == "/box-drop":
            return _post_drop(handler, query)
        if path in ("/single-rename", "/single-open", "/single-archive"):   # round 35: /single-archive
            import single_posts
            return single_posts.handle_post(handler, path, query)
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and _cross_site(handler):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _send(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if not isinstance(body, dict):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)

        if path == "/box-open" and "what" in body:
            # ours (kit points): Find my photos and Use the new versions, from the strip on a pointing kit's pages.
            # They ride this path (behind the same guard, above), before any tray is thought of.
            import kit_points
            code, out = kit_points.press_from_page(body, _PICKING)
            return _send(handler, out, code)
        if path == "/box-open":
            mode = body.get("mode")
            if mode not in MODES or set(body) - {"mode", "kit", "tray", "piece"} or ("piece" in body and mode != "add"):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            if "tray" in body:
                # the two "switch" links (her section 3): the same tray, with what is in it, as the other kind of box.
                # Only between a new post kit and a single post, and never once its copy has started.
                both = ("kit", "single")
                with _TRAY:
                    tray = tray_load(body["tray"])
                    if tray is None:
                        return _send(handler, {"ok": False, "gone": True, "words": OUR_WORDS["gone"]})
                    if mode not in both or tray["mode"] not in both or "kit" in body or isinstance(tray.get("ask"), dict):
                        return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
                    tray["mode"] = mode
                    tray_save(tray)
                return _send(handler, dict(tray_for_page(tray), **box_facts(tray)))
            kit_name = piece = None
            if mode == "add":
                kit = _existing_kit(body.get("kit"))
                if kit is None:
                    return _send(handler, {"ok": False, "words": OUR_WORDS["no_kit"]})
                import kit as kit_mod
                if kit_mod.is_vault(kit_mod.load_rec(kit)):
                    mode = "vault"              # the vault's own page asked: the same box, in the vault's words
                else:
                    no = add_refusal(kit)
                    if no:
                        return _send(handler, {"ok": False, "words": no, "elsewhere": no == OUR_WORDS["kit_elsewhere"]})
                    kit_name = kit.name
                    if kit_mod.load_rec(kit).get("singles") is True:
                        # the standing Single posts kit: whose page asked, settled NOW (the single post that is open
                        # on that page), so what comes in joins that single post and no other
                        import single_posts
                        piece = single_posts.piece_now(kit, body.get("piece"))
                        if piece is None:
                            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            elif "kit" in body:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            full = studio_file.own_disk_full()          # T22 (v26 drive safety): said before a tray is made
            if full:
                return _send(handler, {"ok": False, "words": full})
            with _TRAY:
                tray = tray_new(mode, kit_name)
                if piece:
                    tray["piece"] = piece
                    tray_save(tray)
            return _send(handler, dict(tray_for_page(tray), **box_facts(tray)))

        tid = body.get("tray")
        with _TRAY:
            tray = tray_load(tid)
        if tray is None:
            return _send(handler, {"ok": False, "gone": True, "words": OUR_WORDS["gone"]})

        if path == "/box-choose":
            what = body.get("what")
            if what not in ("photos", "folder") or set(body) != {"tray", "what"} or (what == "folder" and tray["mode"] == "single"):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            if not _PICKING.acquire(blocking=False):
                return _send(handler, {"ok": False, "words": OUR_WORDS["picking_busy"]})
            try:
                if what == "photos":
                    got, why = this_computer.pick_files(OUR_WORDS["picking_photos_pc" if this_computer.WINDOWS else "picking_photos"],
                                                        tuple(e.lstrip(".") for e in PHOTO_EXTS + VIDEO_EXTS))
                else:
                    got, why = this_computer.pick_folder(OUR_WORDS["kp_folder"] if _road(tray["mode"], None, tray) == "points" else
                                                         "Pick the folder with your finished photos and videos. The Assistant copies them; nothing is moved.")
            finally:
                _PICKING.release()
            if not got:
                if why == "cancelled":
                    return _send(handler, {"ok": False, "cancelled": True, "words": ""})
                return _send(handler, {"ok": False, "words": OUR_WORDS["no_window"]})
            with _TRAY:
                tray = tray_load(tid)           # the tray as it is now (a drop may have landed while the window was open)
                if tray is None:
                    return _send(handler, {"ok": False, "gone": True, "words": OUR_WORDS["gone"]})
                before = len(tray["items"])
                already = None
                if what == "photos":
                    already = _already_in(tray, got)        # ours (v41 fix): see _already_in
                    note = add_paths(tray, got)
                    if len(tray["items"]) == before and not note:
                        note = ""
                    if not tray.get("suggest") and len(got) == 1 and len(tray["items"]) - before == 1:
                        tray["suggest"] = new_shoot.typed_name(Path(got[0]).stem)   # hers: one file names the kit
                else:
                    folder = Path(got).expanduser()
                    try:
                        folder = folder.resolve()
                        ok = folder.is_dir()
                    except (OSError, RuntimeError):
                        ok = False
                    h = _assistant_home()
                    if not ok:
                        return _send(handler, {"ok": False, "words": new_shoot.WORDS["no_folder"]})
                    if h is not None and (new_shoot._inside(folder, h / posts.CONTENT_NAME) or new_shoot._inside(folder, h / ".studio")):
                        return _send(handler, {"ok": False, "words": new_shoot.WORDS["inside"]})
                    if h is not None and new_shoot._inside(h, folder):
                        return _send(handler, {"ok": False, "words": new_shoot.WORDS["holds"]})
                    shut = []
                    use, left = folder_files(folder, shut)
                    missed = folder_notes(folder, shut)         # D1, D13 (v26 drive safety)
                    if not use:
                        return _send(handler, {"ok": False, "words": missed or OUR_WORDS["none_in_folder"]})
                    already = _already_in(tray, [folder / r for r in use])      # ours (v41 fix)
                    note = add_paths(tray, [folder / r for r in use], base=folder)
                    if left:
                        # what the folder holds that is not a finished photo or a video is NAMED, and left where it is
                        names = [Path(r).name for r in left]
                        shown = ", ".join(names[:3]) + ("…" if len(names) > 3 else "")
                        note = (OUR_WORDS["left_folder"].format(n=len(names), they="it is" if len(names) == 1 else "they are", names=shown)
                                + (" " + note if note else ""))
                    note = " ".join(t for t in (missed, note) if t)
                    tray["suggest"] = suggest_name(folder.name) or tray.get("suggest") or ""
                tray_save(tray)
                return _send(handler, dict(tray_for_page(tray, note), already=already))

        if path == "/box-library":
            # Choose from your library (v36 section 13): ids only; the files are found by library_page, never a path
            ids = body.get("ids")
            if set(body) != {"tray", "ids"} or not isinstance(ids, list) or not 0 < len(ids) <= TRAY_MOST \
                    or not all(isinstance(i, str) and 1 <= len(i) <= 400 for i in ids):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            import library_page
            code, out = library_page.box_library(tid, ids)
            return _send(handler, out, code)

        if path == "/box-drop-start":
            if set(body) != {"tray", "name", "size"}:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            with _TRAY:
                tray = tray_load(tid)
                if tray is None:
                    return _send(handler, {"ok": False, "gone": True, "words": OUR_WORDS["gone"]})
                iid, why = drop_start(tray, body.get("name"), body.get("size"))
            if iid is None:
                return _send(handler, {"ok": False, "words": why})
            return _send(handler, {"ok": True, "id": iid, "chunk": CHUNK, "kind": kind_of(clean_file_name(body.get("name")))})

        if path == "/box-make":
            if set(body) - {"tray", "ticked", "name", "make", "kind", "library"}:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            if "library" in body and body["library"] is not True:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            ticked = body.get("ticked")
            if (not isinstance(ticked, list) or len(ticked) > TRAY_MOST
                    or not all(isinstance(t, str) and ITEM_ID.fullmatch(t) for t in ticked)):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            name, make, kind = body.get("name"), body.get("make"), body.get("kind")
            mode = tray["mode"]
            if (name is not None and (not isinstance(name, str) or len(name) > 200)) or (make is not None and make not in MAKES):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            if (mode == "single") != (kind is not None) or (kind is not None and kind not in SINGLE_KINDS):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            now = job(tid)
            if now["state"] == "working":
                return _send(handler, {"ok": True, "state": "working", "words": now["words"]})
            if any(it.get("from") == "dropped" and not it.get("ready") and it["id"] in set(ticked) for it in tray["items"]):
                return _send(handler, {"ok": False, "words": OUR_WORDS["wait_uploads"]})
            items = [it for it in tray["items"] if it["id"] in set(ticked) and it.get("ready")]
            if not items:
                return _send(handler, {"ok": False, "words": OUR_WORDS["need_any"]})
            if mode == "kit":
                if KIT_NEEDS_PHOTO and not any(it["kind"] == "photo" for it in items):
                    return _send(handler, {"ok": False, "why": "single", "words": OUR_WORDS["need_photo"]})
                if not new_shoot.typed_name(name or ""):
                    return _send(handler, {"ok": False, "state": "taken", "words": OUR_WORDS["name_first"]})
            if mode == "single":
                if kind == "talking" and not addons.talking_possible():
                    return _send(handler, {"ok": False, "words": this_computer.NO_TALKING_PC})
                # files from Your library that can't go in this kind wait in the library (her lines): left out here
                lib = [it for it in items if it.get("from") == "library"]
                if lib:
                    import library_page
                    kept, _line = library_page.fit(kind, [dict(it, src=it["src"]) for it in lib])
                    keep_ids = {it["id"] for it in kept}
                    items = [it for it in items if it.get("from") != "library" or it["id"] in keep_ids]
                    ticked = [t for t in ticked if t in {it["id"] for it in items}]
                    if not items:
                        return _send(handler, {"ok": False, "words": OUR_WORDS["need_any"]})
                # v36, second round: "Choose from your library" makes the post now and opens its page, where the
                # library is beside it, so what this kind still needs comes from there
                line = "" if body.get("library") is True else needs_line(kind, items)
                if line:
                    return _send(handler, {"ok": False, "words": line})
            full = studio_file.own_disk_full()          # T22: the disk may have filled while the box was open
            if full:
                return _send(handler, {"ok": False, "words": full})
            with _TRAY:
                tray = tray_load(tid)
                if tray is None:
                    return _send(handler, {"ok": False, "gone": True, "words": OUR_WORDS["gone"]})
                tray["ask"] = {"ticked": ticked, "name": name, "make": make, "kind": kind}
                tray_save(tray)
                job_write(tid, state="working", words=OUR_WORDS["starting"], done=0, of=0, name=str(name or ""))
                try:
                    _start_job(tid)
                except OSError as e:
                    _log(f"couldn't start the copy ({e.__class__.__name__})")
                    job_write(tid, state="stopped", words=OUR_WORDS["didnt"])
                    return _send(handler, {"ok": False, "words": OUR_WORDS["didnt"]})
            return _send(handler, {"ok": True, "state": "working", "words": OUR_WORDS["starting"]})

        return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        full = studio_file.own_disk_full() if isinstance(e, OSError) else None       # T22
        return _send(handler, {"ok": False, "words": full or OUR_WORDS["didnt"]}, 500)


def script_tag():
    """What a page puts in its markup to have the box: then it calls open_new_kit_box({...})."""
    return "<script src='/box.js'></script>"


# ---------------------------------------------------------------- the chat's way

def _tray_from_paths(mode, kit_name, paths):
    """A tray filled from files and folders named in the chat. (tray, or None when nothing usable was named)."""
    full = studio_file.own_disk_full()          # T22 (v26 drive safety): said before a tray is made
    if full:
        say("STOP: " + full)
        return None
    tray = tray_new(mode, kit_name)
    files, left = [], 0
    for p in paths:
        p = Path(p).expanduser()
        if p.is_dir():
            shut = []
            use, lf = folder_files(p.resolve(), shut)
            missed = folder_notes(p.resolve(), shut)            # D1, D13 (v26 drive safety)
            if missed:
                say(missed)
            files += [p.resolve() / r for r in use]
            left += len(lf)
        else:
            files.append(p)
    note = add_paths(tray, files)
    if note:
        say(note)
    if left:
        say(f"{left} left where they are (not finished photos or videos).")
    if not tray["items"]:
        say("STOP: " + OUR_WORDS["none_usable"])
        _clear_tray(tray_dir(tray["id"]))
        return None
    return tray


def _run_tray(tray, **ask):
    tray["ask"] = dict({"ticked": [it["id"] for it in tray["items"]], "name": None, "make": None, "kind": None}, **ask)
    tray_save(tray)
    code = run_job(tray["id"])
    j = job(tray["id"])
    return code, j


def cmd_add(kit_words, paths):
    """new_kit_box.py add "<post kit>" <files or folders...>: the same checked copy, from the chat."""
    import kit as kit_mod
    try:
        kit = kit_mod.find_kit(kit_words)
    except SystemExit:
        return 1
    rec = kit_mod.load_rec(kit)
    mode = "vault" if kit_mod.is_vault(rec) else "add"
    if mode == "add":
        no = add_refusal(kit)
        if no:
            say("STOP: " + no)
            return 1
    tray = _tray_from_paths(mode, kit.name if mode == "add" else None, paths)
    if tray is None:
        return 1
    code, j = _run_tray(tray)
    if code == 0:
        say(j["words"])
    return code


def cmd_new(name, paths, make=None):
    """new_kit_box.py new "<name>" <files or folders...> [--for reel|carousel|stories]: a new post kit, from the chat."""
    tray = _tray_from_paths("kit", None, paths)
    if tray is None:
        return 1
    code, j = _run_tray(tray, name=name, make=make)
    if code == 0:
        say(f"Post kit: {j.get('kit')}. Its page: {j.get('go')}")
    return code


def cmd_single(kind, paths):
    """new_kit_box.py single <kind> <files...>: a single post, from the chat (Single posts, her v35 section 3)."""
    if kind == "talking" and not addons.talking_possible():
        say("STOP: " + this_computer.NO_TALKING_PC)
        return 1
    tray = _tray_from_paths("single", None, paths)
    if tray is None:
        return 1
    line = needs_line(kind, tray["items"])
    if line:
        say("STOP: " + line)
        _clear_tray(tray_dir(tray["id"]))
        return 1
    code, j = _run_tray(tray, kind=kind)
    if code == 0:
        say(f"Single post: in \"{j.get('kit')}\". Its page: {j.get('go')}")
    return code


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    jb = sub.add_parser("job", help="the page server's detached copy of one tray")
    jb.add_argument("tray")
    ad = sub.add_parser("add", help="add photos and videos to a post kit (never moved: pointed at where they are; copied and checked into a kit that already holds copies)")
    ad.add_argument("kit")
    ad.add_argument("paths", nargs="+")
    nw = sub.add_parser("new", help="a new post kit from photos, videos or folders (pointed at where they are: nothing is copied or moved)")
    nw.add_argument("name")
    nw.add_argument("paths", nargs="+")
    nw.add_argument("--for", dest="make", choices=MAKES, help="the page to name at the end (else the post kit's own)")
    sg = sub.add_parser("single", help="a single post from a video or a few photos, with no shoot (Single posts)")
    sg.add_argument("kind", choices=SINGLE_KINDS, help="photos: a reel of just photos; bts: behind the scenes; talking: talking to camera; broll; carousel; stories")
    sg.add_argument("paths", nargs="+")
    sub.add_parser("finish", help="finish any run that was cut off")
    sub.add_parser("mend", help="the notes about what was added (box-adds.json) are damaged: carry on from the version before")
    a = ap.parse_args()
    if a.cmd == "job":
        if not tray_ok(a.tray):
            say("STOP: no such tray.")
            return 2
        return run_job(a.tray)
    if a.cmd == "add":
        return cmd_add(a.kit, a.paths)
    if a.cmd == "new":
        return cmd_new(a.name, a.paths, a.make)
    if a.cmd == "single":
        return cmd_single(a.kind, a.paths)
    import kit as kit_mod
    HOME.mkdir(parents=True, exist_ok=True)
    with kit_mod._held(LOCK, 5.0) as got:
        if got is False:
            say("STOP: " + OUR_WORDS["busy"])
            return 3
        if a.cmd == "mend":
            h = _assistant_home()
            try:
                say(mend_log(h) if h is not None else "STOP: " + OUR_WORDS["no_kit"])
            except Trouble as t:
                say("STOP: " + str(t))
                return 1
            return 0 if h is not None else 1
        n = finish_unfinished()
    try:
        h = _assistant_home()
        gone = (posts.home_other() or posts.content_gone(h)) if h is not None else None
        if h is None and not n:         # the drive is out, or the settings can't be read: its log can't be looked at (Dec 24)
            import vault
            gone = vault._away_words()
        if gone:                        # T48: nothing could be finished, and why
            raise Trouble(gone)
        if h is not None:
            read_log(h)
    except Trouble as t:                # T19: never "Nothing was cut off." when the log can't tell
        say("STOP: " + str(t))
        return 1
    left = still_waiting()
    if n:
        say(f"Finished {n} run{'s' if n != 1 else ''} that had been cut off.")
    try:
        h = _assistant_home()
        with kit_mod._held(LOCK, 5.0) as got:
            line = _tell_left(h, read_log(h), lambda r: True) if h is not None and got is not False else ""     # N22
        if line:
            say(line)
    except Trouble:
        pass
    if left:
        say(f"Still waiting, not given up: {len(left)} ({', '.join(left[:5])}). What they chose can't be reached right now; "
            "when its drive is plugged in, run this again or press the button again.")
    if not n and not left:
        say("Nothing was cut off.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
