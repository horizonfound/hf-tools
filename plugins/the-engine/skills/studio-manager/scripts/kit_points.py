#!/usr/bin/env python3
"""A post kit POINTS at its photos and videos where they are; it does not copy them.   # ours (kit points)

Every post kit the + New post kit box makes keeps ONE record of the files it was given, and nothing else of
theirs: no Photos folder, no Footage folder, no copy. The files are only ever READ where they are.

THREE KINDS OF POST KIT, told apart by <kit>/.kit/kit.json alone, never converted one into another:
    copied     no flag: its photos are copies in its own Photos folder (every kit made before this). Untouched.
    folder     "photos_dir": its photos are one folder somewhere else (a backed-up shoot's exports). Untouched.
    pointing   "points": true: this file. Every new branch anywhere sits behind is_pointing(kit).

THE ONE IDEA: THE RECORD OWNS THE PHOTO NUMBERS. A number is written once, when a photo is added, in the record.
The kit's numbered list (.kit/sheet.json) is only ever re-made FROM THE RECORD (relist), never from a look at a
disk. So no state of a drive can retire a number, pull an unticked file in, drop a pick or make a kit look
empty. Whether a file can be reached is asked only where a full-size file is needed (where, check).

RECORDS, all in <kit>/.kit/ (nothing is ever written anywhere else but the Assistant's own home):
    kit-points.json        {"v": 1, "next": the next photo number (it only rises),
                            "points": {"<id>": {"what": "photo" | "video", "name": the file's name as it was listed,
                              "place": where it is (this computer's side only; never sent to a page),
                              "drive": {"name", "shown", "id", "rel"} | null (null: the computer's own disk, or a
                                        place no drive lists), "size", "mtime", "head": a hash of its first megabyte
                                        (null while only an iCloud placeholder was seen: then "cloud": true),
                              "added", "run": the box run that added it, "was": the last 12 earlier places,
                              photo:  "n" (its number, for life), "w", "h", "way",
                              video:  "role": "footage" | "talking", "vname": its name in the kit (unique),
                                      "vkey": its key on the pages (made at add and kept, so
                                      .kit/footage/<vkey>/ outlives a relink or a time shift; only Use the new
                                      versions gives a new one, since that is another film),
                              "also": a second role, when the same video was added on the other page too}}}
    kit-points.prev.json   the version before, kept at every write (the very first write keeps a second copy of itself)
    kit-points.damaged-<date>-<pid>.json   a damaged record, kept aside (the version before carries on)
    kit-points-finds.json  {"runs": [...]}: every Find my photos and every rename followed, written BEFORE the
                           record changes (last 20)
    kit-points-warm.json   {"state", "done", "of", "videos_done", "videos_of", "waiting": [ids]}: the small copies
    kit-points-fell-back.json   (v26 drive safety, N24; only ever there after a record was read from its version
                           before and that version lacked a video the last save had) {"when", "videos": [{"id",
                           "name"}], "page_first", "chat", "done"}: what to say once, and whether it was said
    sheet.json             for a pointing kit written ONLY by relist(): {"points": true, "folder", "photos":
                           [{"n", "file": "<kit>/Photos/<name>" (a place that is never there, so a reader that has
                           not been taught finds no file and stops), "w", "h", "way", "kp": "<id>"}], ...}
    locks: kit-points.lock (every writer of the record and of the list), kit-points-warm.lock (one warm job a kit).
    kit-points.lock is never held together with kit.lock.

"Can't read it" is never "it is empty": a record that is there and can't be read stops every writer (Trouble),
a damaged one falls back to the version before, and a reader gets {} with why_unreadable() saying why; the
numbered list stays as it is, so every page keeps the photos it has. A version before that no longer holds a photo
the list names is never written from as it is: every writer stops, and why_unreadable() says so, until the same
photos are added again (point() gives each the number the list has for it).

WHAT A READER (a page, a maker) ASKS. `kit` is the post kit's folder (a Path) everywhere.

    is_pointing(kit, rec=None) -> bool
    status(kit) -> None for a kit that does not point, else
        {"points": True, "state": "ok" | "away" | "cloud" | "changed" | "gone" | "mixed" | "unreadable",
         "drive": the drive's name ("" unless away), "words": the plain line ("" when ok), "find": bool (show Find
         my photos big: some are gone, or another file sits where one was), "find_small": bool (show it as a small link: a drive is away), "accept": bool (show Use
         the new versions), "warm": {"state", "done", "of", "videos_done", "videos_of", "words"} | None,
         "photos": n, "videos": n}
        and, only in the faulty case (N24, v26 drive safety), "note": the line fell_back_line() gives, which the
        strip shows after the words
        Kept for STATUS_FOR seconds. No path and no file name. This is the "pts" every page's state answer carries.
    banner_tag(kit) -> the strip for under a page's top bar ("" for a kit that does not point): one self-contained
        piece of markup (its own style and script) that shows status()'s line with its button beside it and asks
        GET /box-status?points=<kit folder> every few seconds. Also gives the page window.kit_points_find(slot):
        the press of Find my photos, its answer written into `slot` (an element beside the page's own button), or
        into the strip when none is given.
    check(kit, numbers=None, vnames=None, sizes=None) -> THE GATE before anything that needs full-size files
        {"ok": bool, "state": "ok" | "away" | "cloud" | "changed" | "gone" | "mixed" | "unreadable", "drive",
         "stuck": [{"n" | "vname", "what", "state", "drive"}], "words", "find": bool, "accept": bool}
        numbers: the photo numbers that are needed (None: every photo; []: none). vnames: the videos needed, by
        their name in the kit, with or without "Footage/" in front (None: every video; []: none). sizes: {n: 2400
        | 4320} or one number for all (the designers): a photo that can't be reached but whose copy of that size
        is already kept is not stuck. It only checks; it copies nothing. A kit that does not point: always ok.
    file_of(kit, n=None, vname=None, vkey=None, kp=None) -> {"state", "path": Path | None, "drive", "words"}
        the real file for photo n / a video, or a plain state ("here" is the only usable one; "none": no such item)
    where(kit, pt) -> {"state": "here" | "away" | "changed" | "gone" | "cloud", "path", "drive"}
    row_file(kit, row) -> Path | None      the real file for a row of the list that carries "kp"
    with_files(kit, rows) -> the rows with "file" as the real file, or <kit>/.kit/not-usable/<name> (never there)
    count(kit) -> (photos, videos) from the record;  photo_names(kit) -> the photos' names in number order
    videos(kit, role="footage") -> [{"kp", "name": vname, "key": vkey, "path", "size", "state", "words", "drive",
                                     "role", "added"}] in name order (path may not be there: go by state). One added as
        footage and as a talking video is listed for both. `key` names the kept facts, stills and small copy
    video_by_vname(kit, vname, role=None) -> one of those, or None
    capcut_words(kit, numbers=None, vnames=None) -> the line to say beside "made in CapCut": it names the drive to
        keep plugged in ("" for a kit that does not point)
    kept_video(kit, vkey) -> the small 540p copy the kit keeps of a footage video, or None
    load(kit) -> {id: point};  why_unreadable(kit) -> words | None;  class Trouble(Exception)

WHAT A WRITER CALLS (the box, the kit page, the renamers):
    point(kit, paths, role="footage", run="", progress=None) -> {"ok", "added", "there", "photos", "videos",
        "cloud", "left", "unread": [names], "ids", "numbers", "by_path": {path: id}, "words"}
    relist(kit) -> {"same", "added": [n], "rows"}            the list, from the record
    warm(kit, ids=None, progress=None, background=False) -> {"photos", "videos", "waiting": [ids]}
    start_warm(kit) -> bool                                  the background job (strips, 540p copies), detached
    find(kit, folder) -> {"ok", "found", "already", "not_found", "names_missing": [up to 5], "words"}
    accept_changed(kit) -> {"ok", "n", "words"}              Use the new versions
    follow(moves, by="rename") -> {"kits": {kit folder: n}, "unread": [kit folders], "n": total}
        moves: [(old place, new place)] of files or of whole folders; a point moves only when its place is the
        old one exactly and the file at the new one has the recorded size and the recorded first megabyte
    pointing_into(folder) -> [{"kit", "shown", "photos", "videos"}]   the post kits that point into a folder

Routes (they ride new_kit_box's paths; the same guard): GET /box-status?points=<kit folder> -> status;
POST /box-open {"what": "find" | "accept", "kit": <kit folder>} -> {"ok", "words", "pts"}.

    python3 kit_points.py status "<kit>"        how the kit stands, in words
    python3 kit_points.py check "<kit>"         the gate, for every photo and video
    python3 kit_points.py where "<kit>" <n>     where photo n is right now (the chat's side: it names the place)
    python3 kit_points.py find "<kit>" "<folder>"    Find my photos, from the chat
    python3 kit_points.py accept "<kit>"        Use the new versions
    python3 kit_points.py back "<kit>"          (v26 drive safety, T11) put back the last press of Find my photos or Use the
                                                new versions, when the files it took are different photos
    python3 kit_points.py repair "<kit>"        (v26 drive safety, T43) a record that can't be read any more: put back
                                                from its earlier copy, or rebuilt from the numbered list, by proof only
    python3 kit_points.py warm "<kit>" [--background]    the small copies that are still to make

Python 3.9, standard library only. Nothing here is Mac-only.
"""
import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import posts  # noqa: E402
import record_file  # noqa: E402  (v26 drive safety: the box's log and the kit's own notes are read with it)
import this_computer  # noqa: E402
import vault_points  # noqa: E402  (read only: head_hash, new_id, what_of, place_now, _free_vname, forget_drives)

head_hash = vault_points.head_hash
new_id = vault_points.new_id
what_of = vault_points.what_of
place_now = vault_points.place_now
forget_drives = vault_points.forget_drives
_free_vname = vault_points._free_vname
_fold = vault_points._fold

POINTS = "kit-points.json"
PREV = "kit-points.prev.json"
COPIES_ASIDE = "previews-set-aside"  # T11 (v26 drive safety): small copies of files a press took and `back` gave up again
LOCK = "kit-points.lock"
FINDS = "kit-points-finds.json"
FELL = "kit-points-fell-back.json"  # N24 (v26 drive safety): the note of what an earlier copy did not hold
FELL_SHOWN = 600.0                  # N24, ours, theirs to change: seconds a page keeps saying that note, from the first time it did
HEAD_FOR = 5.0                      # N23: seconds a "still the file that was added" read of a first megabyte is kept (one read a make)
BOX_LOG = ("box-adds.json", "box-adds.prev.json")   # new_kit_box's own log and its version before (a test holds the names equal)
BOX_RUN_MARK = "box-run"            # new_kit_box.RUN_MARK: <kit>/.kit/box-run names the run that made the kit
WARM = "kit-points-warm.json"
WARM_LOCK = "kit-points-warm.lock"
UNUSABLE = "not-usable"             # in the kit's hidden folder, never made: where a row that can't be used points
STATES = ("here", "away", "cloud", "changed", "gone")
ROLES = ("footage", "talking")
WAS_KEEP = 12
FACTS = ("size", "mtime", "head", "w", "h", "way", "vkey", "cloud")    # T11: what Use the new versions changes of a point
FINDS_KEEP = 20
STATUS_FOR = 3.0                    # seconds status() is kept
CLOUD_AGAIN = 120.0                 # seconds before the computer is asked a second time to fetch a cloud-only file
ASK_DRIVES_EVERY = 0.5              # seconds between two looks at the drives made for a file that isn't where it was
WARM_AGAIN = 60.0                   # seconds before a page's look starts the small copies again
POLL_MS = 4000                      # how often the strip asks
SHOWN_MS = 15000                    # how long what a press did stays once nothing is the matter
KEEP_A_COPY = False                 # theirs to decide: a "Keep a copy" choice on a kit, as the library has (not built)
FOLLOW_RESAVED = False              # theirs to decide: True, and a photo saved again under the same name is simply used
NO_JOB_FOR_TESTS = "STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS"   # only a test sets it: no background job is started by a look
ALWAYS_540 = True                   # a 540p copy of EVERY pointed footage video, so it plays with its drive unplugged

# Ours, every one a draft for Dustin and Nicole. Never a path; a drive is named.
WORDS = {
    "away": "{what} for {shoot} {are} on {drive}. Plug it in to keep going.",
    "away_noname": "{what} for {shoot} {are} on a drive that isn't plugged in. Plug it in to keep going.",
    "away_many": "{what} for {shoot} {are} on drives that aren't plugged in ({drives}). Plug them in to keep going.",
    "gone": ("The Assistant can't find {what} for {shoot} where {they} {were}. If {theyre} on a drive, plug it in. "
             "If you moved or renamed the folder, press Find my photos."),
    "changed": ("{n} in {shoot} {were} saved again since you added {them}, or another file has that name now. If you saved {them} again, "
                "press Use the new versions. If you moved or renamed the folder, press Find my photos."),
    "cloud": "{what} for {shoot} {are} in iCloud. The Assistant has asked for {them}; try again in a moment.",
    "cloud_offline": "{what} for {shoot} {are} in iCloud. Connect to the internet to use {them}.",
    "cloud_pc": "{what} for {shoot} {are} in the cloud, not on this PC yet. Open {them} once in File Explorer so {they} download.",
    "record": "The Assistant can't read this post kit's record right now. Try again in a moment.",
    "record_damaged": ("This post kit's record of its photos is damaged, and there is no earlier copy of it to fall back "
                       "on. Nothing was changed. Tell the Assistant."),
    "record_missing": ("This post kit's record of its photos isn't where it should be, so nothing was changed. "
                       "Tell the Assistant."),
    "lost": ("This post kit's record lost track of {n}. Press + Add photos and videos and pick the same {photos} "
             "again: {they} back under {its} own {numbers}."),
    "busy": "This post kit is being changed right now. Try again in a moment.",
    "fewer": ("This post kit's record holds fewer photos than its list, so the list was left as it is. Nothing was "
              "changed. Tell the Assistant."),
    "find": "Find my photos",
    "find_small": "Moved them? Find my photos",
    "accept": "Use the new versions",
    "find_wait": "Pick the folder in the window that opens. Looking through it can take a moment.",
    "find_prompt": "Pick the folder your photos and videos are in now. The Assistant only reads them: nothing is copied or moved.",
    "find_busy": "A window is already open for picking. Finish there first.",
    "find_no_window": "The window didn't open. Press Find my photos again.",
    "find_inside": "That folder is inside your Assistant folder. Pick the folder your own photos are in.",
    "find_no_folder": "The Assistant can't see that folder. Nothing was changed.",
    "found": "Found {found} in {folder}.",
    "found_rest": " {rest} there, so {they} as {they2}.",
    # v26 drive safety (T11), ours and drafts: a file taken by its name alone is never called found
    "found_by_name": ("{n} in {folder} {has} the same name as {what} in this post kit but {isnt} you added. The Assistant has taken {them} "
                      "as saved again: press Use the new versions to use {them}. If {theyre}, tell the Assistant and it will put this back."),
    # D1 (v26 drive safety), ours and a draft: said only when something was not found
    "find_shut": (" {n} in there couldn't be opened, so the Assistant couldn't look inside: {names}. Check that {it} can be opened, "
                  "then press Find my photos again."),
    "back_find": "Put back the last Find my photos: {n} {are} looked for where {they} {were} before it.",
    "back_accept": "Put back the last Use the new versions: {n} {are} held as saved again, until you say which is right.",
    "back_none": "There is no press to put back in this post kit. Nothing was changed.",
    "found_none": "None of them are in that folder. Nothing was changed.",
    "found_all_already": "Everything is already found. Nothing was changed.",
    "found_cloud": "{n} {are} in the cloud, not on this computer yet, so there is nothing to find. Nothing was changed.",
    "accepted": "Using the new {versions} of {n}.",
    "accepted_none": "No photo here was saved again since you added it. Nothing was changed.",
    "warm_photos": "Getting your photos ready: {n} of {of}",
    "warm_videos": "Getting your videos ready to play: {n} of {of}",
    "warm_cut": "The small pictures for {n} weren't finished before {drive} was unplugged. They finish by themselves once it's plugged in.",
    "warm_cut_noname": "The small pictures for {n} weren't finished before the drive was unplugged. They finish by themselves once it's plugged in.",
    "added": "Added {what}. {they} where {are}: nothing was copied or moved.",
    "already_some": " {n} {were} already in.",
    "already_all": "{those} already in this post kit. Nothing was changed.",
    "unread": " {n} could not be read and {were} left out ({names}).",
    "none": "No finished photos or videos there. Nothing was added.",
    "capcut": "CapCut uses your photos and videos where they are. Keep {drive} plugged in while you work in CapCut.",
    "capcut_here": "CapCut uses your photos and videos where they are, so leave them there while you work in CapCut.",
    "no_item": "That isn't in this post kit.",
    "not_pointing": "This post kit keeps its own copies of its photos, so there is nothing to find.",
    "didnt": "That didn't work. Try again in a moment.",
    "open_kit": " The reels, carousels and stories you make are kept here. Your photos and videos stay where they are.",
    "open_photos": "This post kit uses your photos where they are, so it has no Photos folder of its own.",
    # v26 drive safety, every one ours and a draft
    "fell_back": "This post kit's list was repaired from an earlier copy. {n} you added last {isnt} in it: add {it} again.",   # N24
    "repair_fine": "This post kit's record reads as it should. Nothing was changed.",                                       # T43
    "repair_no_list": ("This post kit's numbered list can't be read either, so its record can't be put back from it. "
                       "Nothing was changed."),
    "repair_prev": "Put this post kit's record back from its earlier copy.",
    "repair_list": "Rebuilt this post kit's record from its numbered list.",
    "repair_back": " {n} {are} back, used where {they} {are}: nothing was copied or moved.",
    "repair_rest": (" {n} could not be put back: {they} {arent} where {they} {were} when you added {them}, or {their} drive isn't "
                    "plugged in. Press + Add photos and videos and pick {them} again: {they} {go} back under {their} own {numbers}."),
    "repair_videos": " {n} {isnt} in it: add {it} again.",
}


class Trouble(Exception):
    """A stop in plain words."""


def _kit():
    import kit as kit_mod
    return kit_mod


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _s(n):
    return "" if n == 1 else "s"


# ---------------------------------------------------------------- which kits point

def is_pointing(kit, rec=None):
    """Does this post kit point at its photos (its record says "points": true)? A kit record that can't be read
    right now is never taken for a copied kit while a points record sits beside it."""
    if rec is None:
        try:
            rec = json.loads((Path(kit) / ".kit" / "kit.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            rec = posts.kit_rec(kit)[0]             # gone: the version before, as kit.load_rec reads it; {} when there is none
        except (OSError, ValueError):
            rec = None
            try:
                return (Path(kit) / ".kit" / POINTS).exists()
            except OSError:
                return False
    return isinstance(rec, dict) and rec.get("points") is True


def shoot_name(kit):
    try:
        rec = _kit().load_rec(Path(kit))
        return posts.shown_name(rec, rec.get("name") or Path(kit).name)
    except (Exception, SystemExit):  # noqa: BLE001
        return Path(kit).name


# ---------------------------------------------------------------- the record

_CACHE = {}                         # the record's file -> ((time, size), {"next", "points"})


def _clean(d):
    """{"next", "points"} from what a record file holds; anything that is not a point is left out."""
    out = {}
    pts = d.get("points") if isinstance(d, dict) else None
    for k, p in (pts.items() if isinstance(pts, dict) else ()):
        if not (isinstance(k, str) and isinstance(p, dict) and p.get("what") in ("photo", "video") and isinstance(p.get("name"), str)
                and p["name"] and isinstance(p.get("place"), str) and p["place"] and type(p.get("size")) is int):
            continue
        if p["what"] == "photo" and not (type(p.get("n")) is int and p["n"] >= 1):
            continue
        out[k] = dict(p, id=k)
    top = max([p["n"] for p in out.values() if p["what"] == "photo"] or [0])
    nxt = d.get("next") if isinstance(d, dict) and type(d.get("next")) is int else 1
    return {"next": max(nxt, top + 1), "points": out}


def _record(raw):
    """What a record file holds, or None when it is damaged: it doesn't read as a record, or one of its points
    doesn't (a point is never dropped in silence: its number would be free to give to another photo), or two photos
    have one number."""
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, AttributeError):
        return None
    if not (isinstance(d, dict) and isinstance(d.get("points"), dict)):
        return None
    got = _clean(d)["points"]
    ns = [p["n"] for p in got.values() if p["what"] == "photo"]
    return d if len(got) == len(d["points"]) and len(set(ns)) == len(ns) else None      # guard: every point, or it is damaged


def _state(kit):
    """The record for a READER: {"next", "points"}. Can't be read: empty (why_unreadable says why; the numbered
    list is never re-made from this). Damaged: the version before."""
    f = Path(kit) / ".kit" / POINTS
    try:
        st = f.stat()
    except FileNotFoundError:
        return _from_before(f)          # T43 (v26 drive safety): not there: a good version before carries on
    except OSError:
        return {"next": 1, "points": {}}
    key = (st.st_mtime_ns, st.st_size)
    hit = _CACHE.get(str(f))
    if hit and hit[0] == key:
        return hit[1]
    try:
        d = _record(f.read_bytes())
    except FileNotFoundError:
        return _from_before(f)          # T43
    except OSError:
        return {"next": 1, "points": {}}
    if d is None:
        return _from_before(f)
    got = _clean(d)
    if len(_CACHE) > 50:
        _CACHE.clear()
    _CACHE[str(f)] = (key, got)
    return got


def _from_before(f):
    """The version before, for a READER whose record is damaged or (T43, v26 drive safety) not there: {"next",
    "points", "fell_back": True}, or empty when that can't be read either. Never kept in memory: the next look
    reads the drive again."""
    try:
        d = _record(f.with_name(PREV).read_bytes())
    except OSError:
        d = None
    return dict(_clean(d), fell_back=True) if d is not None else {"next": 1, "points": {}}


def load(kit):
    """Every pointed item, for a READER: {id: point}. See why_unreadable."""
    return _state(kit)["points"]


def _lost(listed, pts):
    """{id: number} of the photos the numbered list names that these points do not hold."""
    return {k: n for k, n in listed.items() if k not in pts}


def _lost_words(lost):
    one = len(lost) == 1
    return WORDS["lost"].format(n=f"{len(lost):,} photo{_s(len(lost))}", photos="photo" if one else "photos", they="it goes" if one else "they go",
                                its="its" if one else "their", numbers="number" if one else "numbers")


def _should_be_there(kit):
    """No record file: was there one (the list names pointed photos, or can't be read; a version before is kept)?"""
    if _listed_ids(kit) or _sheet(kit)[1] == "bad":
        return True
    try:
        return (Path(kit) / ".kit" / PREV).exists()
    except OSError:
        return True


def why_unreadable(kit):
    """The plain words when the record is there and can't be relied on right now (it can't be read, it is damaged
    with no version before, or what is left of it no longer holds a photo the list names), else None. No record at
    all on a kit that points and has a list: the words too (a list is never re-made from "nothing")."""
    hid = Path(kit) / ".kit"
    listed = _listed_ids(kit)           # the list first: a photo being added right now is in the record before it is on the list
    try:
        raw = (hid / POINTS).read_bytes()
    except FileNotFoundError:
        raw = None                      # T43 (v26 drive safety): not there: a good version before carries on, as for a damaged one
    except OSError:
        return WORDS["record"]
    d = _record(raw) if raw is not None else None
    if d is not None:
        lost = _lost(listed, d["points"])
        return _lost_words(lost) if lost else None
    try:
        before = (hid / PREV).read_bytes()
    except FileNotFoundError:
        if raw is None:
            return WORDS["record_missing"] if _should_be_there(kit) else None
        return WORDS["record_damaged"]
    except OSError:
        return WORDS["record"]
    d = _record(before)
    how = _sheet(kit)[1]
    if d is None or how == "bad" or (raw is None and how != "ok"):      # (T43: not there AND no list to hold it to: as before)
        return WORDS["record_missing"] if raw is None else WORDS["record_damaged"]
    lost = _lost(listed, d["points"])
    return _lost_words(lost) if lost else None


def _sheet(kit):
    """The numbered list as it is on the drive: (the dict, "ok") | (None, "none") | (None, "bad")."""
    p = Path(kit) / ".kit" / "sheet.json"
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return None, "none"
    except OSError:
        return None, "bad"
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, "bad"
    return (d, "ok") if isinstance(d, dict) and isinstance(d.get("photos"), list) else (None, "bad")


def _listed_ids(kit):
    """{id: number} for every row of the list that carries "kp" ({} when there is no list, or it can't be read)."""
    d, _how = _sheet(kit)
    out = {}
    for x in (d or {}).get("photos", []):
        if isinstance(x, dict) and isinstance(x.get("kp"), str) and type(x.get("n")) is int:
            out[x["kp"]] = x["n"]
    return out


def _aside(hid, raw):
    """A damaged record kept beside the good one under a dated name (once: the same bytes are not kept twice)."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
    try:
        for n in os.listdir(hid):
            if n.startswith("kit-points.damaged-") and n.endswith(".json") and (hid / n).read_bytes() == raw:
                return
        tmp = hid / f".kit-points.damaged-{stamp}.tmp"
        tmp.write_bytes(raw)
        for i in range(1, 100):                         # never over one already kept
            if this_computer.rename_new(tmp, hid / f"kit-points.damaged-{stamp}{'' if i == 1 else f'-{i}'}.json"):
                break
        else:
            tmp.unlink()                                # our own scratch copy
    except OSError:
        pass


def _kept_aside(hid, raw):
    """T43 (v26 drive safety): are these very bytes kept under a kit-points.damaged-... name?"""
    try:
        return any(n.startswith("kit-points.damaged-") and n.endswith(".json") and (hid / n).read_bytes() == raw for n in os.listdir(hid))
    except OSError:
        return False


def _for_write(kit, heal=False):
    """The record for whoever is about to WRITE it, under the lock. There and not readable this moment: Trouble,
    nothing is written. Damaged: the version before is used, and the damaged file is kept beside it under a
    dated name. Damaged with no version before, or gone while the kit's list still names pointed photos: Trouble
    (never "empty": every number would be given again). And a photo the list names that this record does not hold
    (the version before didn't have it yet): Trouble, before anything is saved, for its number would be given to
    another photo. `heal` (point(), the one writer that can put it back): no stop for that; "lost" says which, and
    the next number is above every number on the list.
    v26 drive safety. T43: a record that is NOT THERE while a good version before is, is written from the version
    before, as a damaged one is (only while the numbered list reads: it is what says which photos the version before
    lacks, so no number is ever given twice; with the list gone too, writers stop, as before). T44: "disk" is what
    the record's file held when it was read (_mark), so _save can see that it still holds that just before it
    writes; and a kit whose hidden folder is not there at this moment (its drive dropped out) is never "a new kit
    with no record yet". N24: what the version before does not hold of the last save is noted (_fell_note)."""
    hid = Path(kit) / ".kit"
    f = hid / POINTS
    try:
        raw = f.read_bytes()
    except FileNotFoundError:
        raw = None
    except OSError:
        raise Trouble(WORDS["record"])                      # guard: can't read it is never "it is empty"
    d = _record(raw) if raw is not None else None
    if d is None:
        try:
            before_raw = (hid / PREV).read_bytes()
        except FileNotFoundError:
            if raw is not None:
                raise Trouble(WORDS["record_damaged"])
            if _should_be_there(kit):                       # guard: a missing record is never an empty one
                raise Trouble(WORDS["record_missing"])
            try:
                there = hid.is_dir()
            except OSError:
                there = False
            if not there:                                   # guard (T44): the kit itself can't be seen right now: never "empty"
                raise Trouble(WORDS["record"])
            return {"next": 1, "points": {}, "lost": {}, "disk": "none", "new": True}
        except OSError:
            raise Trouble(WORDS["record"])
        d = _record(before_raw)
        how = _sheet(kit)[1]
        if d is None or how == "bad":                       # (and with the list unreadable too, nobody can say what the version before lacks)
            raise Trouble(WORDS["record_missing"] if raw is None else WORDS["record_damaged"])
        if raw is None and how != "ok":                     # guard (T43): the record gone and the list gone too: writers stop, as before
            raise Trouble(WORDS["record_missing"])
        if raw is not None:
            _aside(hid, raw)
        try:
            _fell_note(kit, _clean(d)["points"])            # N24: said once, on the kit's pages and in the chat
        except (Exception, SystemExit):  # noqa: BLE001  (a courtesy note never stops a writer)
            pass
    got = _clean(d)
    listed = _listed_ids(kit)
    lost = _lost(listed, got["points"])
    if lost and not heal:
        raise Trouble(_lost_words(lost))                    # guard: never written from a record that lost a listed photo
    return {"next": max([got["next"]] + [n + 1 for n in listed.values()]), "lost": lost,
            "points": {k: dict(v) for k, v in got["points"].items()}, "disk": _mark(raw)}


def _mark(raw):
    """T44 (v26 drive safety): what a record's file holds, to compare two reads of it: "none" when it is not there."""
    return "none" if raw is None else hashlib.sha1(raw).hexdigest()


def _mark_now(f):
    try:
        return _mark(f.read_bytes())
    except FileNotFoundError:
        return "none"
    except OSError:
        return "cant"


def _write_whole(path, obj):
    """Whole or not at all, UTF-8 with plain line ends on both computers: a scratch name of this process's own,
    then put in place."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_bytes((json.dumps(obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()            # our own scratch copy, never the real file
        except OSError:
            pass
        raise


def _read_json(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep_prev(f, prev):
    """The version before, kept beside the file (only one that reads as a record)."""
    try:
        was = f.read_bytes()
        if isinstance(json.loads(was.decode("utf-8")), dict):
            tmp = f.with_name(f".{prev}.{os.getpid()}.{threading.get_ident()}.tmp")
            tmp.write_bytes(was)
            this_computer.replace(tmp, f.with_name(prev))
    except (OSError, ValueError, UnicodeDecodeError):
        pass


def _save(kit, st):
    """Save the record (the caller holds the kit's points lock).
    T44 (v26 drive safety): the record is read again just before it is written. It must still hold what this writer
    read when it started ("disk", from _for_write): a kit whose drive dropped out for an instant as the writer began
    read as "no record yet", and a save over the record that is back would start its numbers again at 1. Then
    nothing is written, and the plain line says so. A kit that had no record at the start ("new") must still have
    none, and must not be one that should have (the list names pointed photos, a version before is kept)."""
    f = Path(kit) / ".kit" / POINTS
    d = {"v": 1, "next": st["next"], "points": {k: {a: b for a, b in p.items() if a != "id"} for k, p in sorted(st["points"].items())}}
    now_raw, cant = None, True
    for i in range(8):                                      # (a PC may refuse a file for an instant while its virus checker has it)
        try:
            now_raw, cant = f.read_bytes(), False
        except FileNotFoundError:
            now_raw, cant = None, False
        except OSError:
            time.sleep(0.05 * (i + 1))
            continue
        break
    was = st.get("disk")
    if was is not None:                                     # (a state that did not come from _for_write: as before)
        if cant or _mark(now_raw) != was:
            raise Trouble(WORDS["record"])                  # guard (T44): not the record this writer read: nothing is written
        if st.get("new") and _should_be_there(kit):
            raise Trouble(WORDS["record_missing"])          # guard (T44): a missing record is never an empty one
        ns = [p.get("n") for p in st["points"].values() if p.get("what") == "photo"]
        if len(set(ns)) != len(ns):
            raise Trouble(WORDS["record"])                  # guard (T44): two photos never share a number
    good = now_raw is not None and _record(now_raw) is not None
    if good:                                                # a damaged record never takes the place of the version before
        _keep_prev(f, PREV)
    _write_whole(f, d)
    try:
        if not (f.with_name(PREV)).exists():                # the first write: a second copy, so a kit made in one go has one to fall back on
            _write_whole(f.with_name(PREV), d)
    except OSError:
        pass
    if was is not None:
        st["disk"] = _mark_now(f)                           # (a writer that saves twice in one hold: _finish_logged, then its own)
        st.pop("new", None)
    _CACHE.pop(str(f), None)
    _STATUS.pop(str(Path(kit)), None)


class _Held:
    """The kit's points lock, with plain words when another run keeps it."""

    def __init__(self, kit, wait=30.0):
        self.cm = _kit()._held(Path(kit) / ".kit" / LOCK, wait)

    def __enter__(self):
        if self.cm.__enter__() is False:
            self.cm.__exit__(None, None, None)
            raise Trouble(WORDS["busy"])
        return self

    def __exit__(self, *a):
        return self.cm.__exit__(*a)


# ---------------------------------------------------------------- where a pointed file is right now

_SAME = {}                          # (place, size, time in ns) -> is its first megabyte the recorded one


def _same_head(p, st, pt):
    """A file of the recorded size whose time is not the recorded one: is it still the file that was added (its
    first megabyte is the recorded one)? A drive that keeps times its own way (exFAT, a time zone) shifts every
    time and changes no byte: that is not a re-export."""
    if not isinstance(pt.get("head"), str) or not pt["head"]:
        return False
    key = (str(p), st.st_size, st.st_mtime_ns, pt["head"])
    if key not in _SAME:
        if len(_SAME) > 5000:
            _SAME.clear()
        try:
            _SAME[key] = head_hash(p) == pt["head"]
        except OSError:
            return False
    return _SAME[key]


_HEAD_AT = {}                       # N23: (place, size, time in ns, head) -> when its first megabyte was last READ and was the recorded one
_HEAD_OFF = {}                      # N23: the same key -> True: a strict look found ANOTHER file there under the recorded size and time


def _head_still(p, pt, key):
    """N23 (v26 drive safety): the look made at the moment a full-size file is about to be used. Is the file's first
    megabyte still the recorded one? Read from the drive, never from what _same_head remembers for the life of the
    process; at most once every HEAD_FOR seconds for one file, so one make reads each file once. True, False, or
    None when the file can't be read at this moment (its drive just went)."""
    at = _HEAD_AT.get(key)
    if at is not None and 0 <= time.monotonic() - at < HEAD_FOR:
        return True
    try:
        same = head_hash(p) == pt["head"]
    except OSError:
        return None
    if len(_HEAD_AT) > 5000:
        _HEAD_AT.clear()
    if len(_HEAD_OFF) > 5000:
        _HEAD_OFF.clear()
    if same:
        _HEAD_AT[key] = time.monotonic()
        _HEAD_OFF.pop(key, None)
    else:
        _HEAD_AT.pop(key, None)
        _HEAD_OFF[key] = True
    return same


def _where_now(pt, strict=False):
    p, away = place_now(pt)
    if p is None:
        return {"state": "away", "path": None, "drive": away}
    try:
        if this_computer.cloud_only(p):                     # asked before any read: a placeholder is never opened
            return {"state": "cloud", "path": None, "drive": "", "at": p}
        st = p.stat()
        if p.is_symlink() or not p.is_file():
            return {"state": "gone", "path": None, "drive": ""}
    except OSError:
        return {"state": "gone", "path": None, "drive": ""}
    if st.st_size != pt["size"]:
        return {"state": "changed", "path": None, "drive": ""}
    if pt.get("cloud") is True and not pt.get("head"):
        # only an iCloud placeholder was seen when it was added, and coming down to this computer may give it another
        # time: nothing says it was saved again. warm() writes down its first megabyte and its time now
        return {"state": "here", "path": p, "drive": ""}
    if int(st.st_mtime) != pt.get("mtime") and not _same_head(p, st, pt):
        return {"state": "changed", "path": None, "drive": ""}     # guard: a re-export is never used silently
    if isinstance(pt.get("head"), str) and pt["head"]:
        # N23 (v26 drive safety): the size and the whole-second time can both be the recorded ones over other bytes (a
        # tool that saves in place and keeps the time; another drive of the same name with no number of its own). A
        # look only looks (no read here, as before); the look before a full-size file is USED reads the first megabyte
        key = (str(p), st.st_size, st.st_mtime_ns, pt["head"])
        if strict:
            same = _head_still(p, pt, key)
            if same is None:
                return {"state": "gone", "path": None, "drive": ""}
            if not same:
                return {"state": "changed", "path": None, "drive": ""}     # guard (N23): never used silently
        elif key in _HEAD_OFF:
            return {"state": "changed", "path": None, "drive": ""}         # (what a strict look in this process found: no read)
    return {"state": "here", "path": p, "drive": ""}


_ASKED = {}                         # a drive's (id, name) -> when where() last asked again whether it is plugged in


def where(kit, pt, strict=False):
    """{"state": one of STATES, "path": the file to read or None, "drive": the drive's name when it is away}.
    Reads the file's first megabyte only when its time moved and its size did not; or, with `strict` (N23, v26 drive
    safety: the look check() and file_of() make before a full-size file is used), every time."""
    w = _where_now(pt, strict)
    if w["state"] == "gone" and isinstance(pt.get("drive"), dict):
        # "which drives are plugged in" is remembered for a moment: a drive pulled a second ago is asked about
        # again before its file is called gone
        # (once a moment for each drive: seventy photos that were moved are not seventy looks at the drives)
        key = (pt["drive"].get("id"), pt["drive"].get("name"))
        hit = vault_points._ROOTS.get(key)
        if not hit or not 0 <= time.monotonic() - _ASKED.get(key, -9.0) < ASK_DRIVES_EVERY:
            vault_points._ROOTS.pop(key, None)
            w = _where_now(pt, strict)
            _ASKED[key] = time.monotonic()
    return w


def _by_number(kit):
    return {p["n"]: p for p in load(kit).values() if p["what"] == "photo"}


def row_file(kit, row):
    """The real file for a row of the list that carries "kp", when it can be used as it is right now; else None."""
    try:
        pt = load(kit).get(row.get("kp"))
        return where(kit, pt)["path"] if pt is not None and pt["what"] == "photo" else None
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return None


def with_files(kit, rows):
    """The rows with `file` as where each photo really is; a pointed row that can't be used right now gets a place
    under the kit's hidden folder that is never there, so every reader finds no file and stops."""
    out = []
    for x in rows:
        if isinstance(x, dict) and isinstance(x.get("kp"), str):
            p = row_file(kit, x)
            if p is None:
                p = Path(kit) / ".kit" / UNUSABLE / (Path(str(x.get("file") or "")).name or "photo")
            out.append(dict(x, file=str(p)))
        else:
            out.append(x)
    return out


def count(kit):
    """(photos, videos) from the record: the same with every drive unplugged."""
    pts = load(kit).values()
    return sum(1 for p in pts if p["what"] == "photo"), sum(1 for p in pts if p["what"] == "video")


def photo_names(kit):
    return [p["name"] for p in sorted((p for p in load(kit).values() if p["what"] == "photo"), key=lambda p: p["n"])]


def files_here(kit):
    """The photos that can be read right now, in number order: [Path]."""
    out = []
    for p in sorted((p for p in load(kit).values() if p["what"] == "photo"), key=lambda p: p["n"]):
        w = where(kit, p)
        if w["path"] is not None:
            out.append(w["path"])
    return out


def _what(photos, videos, all_photos=False, all_videos=False, owner="your "):
    """"Your photos", "3 of your photos", "your photos and videos", "1 of your videos"... (starts a sentence)."""
    one_p, one_v = f"photo{_s(photos)}", f"video{_s(videos)}"          # (just one was asked for, and it is out: "your photo ... is")
    parts = []
    if photos:
        parts.append(f"{owner}{one_p}" if all_photos else f"{photos:,} of {owner}photos")
    if videos:
        parts.append(f"{owner}{one_v}" if all_videos else f"{videos:,} of {owner}videos")
    if photos and videos and all_photos and all_videos:
        parts = [f"{owner}{one_p} and {one_v}"]
    return " and ".join(parts)


def _cap(s):
    return s[:1].upper() + s[1:]


def _cloud_notes(kit):
    d = _read_json(Path(kit) / ".kit" / "kit-points-cloud.json")
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, (int, float))}


def _ask_cloud(kit, items):
    """Ask the computer to fetch cloud-only files (each at most every CLOUD_AGAIN seconds). Never reads one."""
    notes, now, wrote = _cloud_notes(kit), time.time(), False
    for pt, at in items:
        if now - notes.get(pt["id"], 0) < CLOUD_AGAIN or at is None:
            continue
        if this_computer.cloud_fetch(at):
            notes[pt["id"]] = now
            wrote = True
    if wrote:
        try:
            _write_whole(Path(kit) / ".kit" / "kit-points-cloud.json", {k: v for k, v in notes.items() if now - v < 86400})
        except OSError:
            pass


def _words(kit, stuck, n_photos, n_videos, ask_cloud=False, cloud_items=()):
    """The plain line for what can't be used (stuck: [{"what", "state", "drive"}]); n_photos and n_videos: how many
    of each were asked for, so "your photos" is said only when it is every one of them."""
    if not stuck:
        return ""
    shoot = shoot_name(kit)
    out = []

    def group(state):
        g = [x for x in stuck if x["state"] == state]
        p, v = sum(1 for x in g if x["what"] == "photo"), sum(1 for x in g if x["what"] == "video")
        return g, p, v

    g, p, v = group("away")
    if g:
        drives = sorted({x["drive"] for x in g if x.get("drive")})
        what = _cap(_what(p, v, p == n_photos, v == n_videos))
        are = "is" if p + v == 1 else "are"
        if len(drives) == 1 and all(x.get("drive") for x in g):
            out.append(WORDS["away"].format(what=what, shoot=shoot, are=are, drive=drives[0]))
        elif len(drives) > 1:
            out.append(WORDS["away_many"].format(what=what, shoot=shoot, are=are, drives=", ".join(drives)))
        else:
            out.append(WORDS["away_noname"].format(what=what, shoot=shoot, are=are))
    g, p, v = group("gone")
    if g:
        one = p + v == 1
        out.append(WORDS["gone"].format(what=_what(p, v, p == n_photos, v == n_videos), shoot=shoot,
                                        they="it" if one else "they", were="was" if one else "were",
                                        theyre="it's" if one else "they're"))
    g, p, v = group("changed")
    if g:
        one = p + v == 1
        n = " and ".join(x for x in (f"{p:,} photo{_s(p)}" if p else "", f"{v:,} video{_s(v)}" if v else "") if x)
        out.append(WORDS["changed"].format(n=n, shoot=shoot, were="was" if one else "were", them="it" if one else "them",
                                           they="it" if one else "they", are="is" if one else "are"))
    g, p, v = group("cloud")
    if g:
        one = p + v == 1
        key = "cloud_pc" if this_computer.WINDOWS else "cloud_offline" if this_computer.online() is False else "cloud"
        if key == "cloud" and ask_cloud:
            _ask_cloud(kit, cloud_items)
        out.append(WORDS[key].format(what=_cap(_what(p, v, p == n_photos, v == n_videos)), shoot=shoot, are="is" if one else "are",
                                     them="it" if one else "them", they="it" if one else "they"))
    return " ".join(out)


def _strip_footage(name):
    s = str(name or "")
    for pre in ("Footage/", "Talking/"):
        if s.startswith(pre):
            return s[len(pre):]
    return s


def _kept_big(kit, pt, size):
    """Is a copy of this size (the designers' 2400 or 4320, or the copy below it that already holds all of a
    smaller photo) kept for this photo? arrange.big_copy's own rule."""
    try:
        import arrange
        own = max(pt.get("w") or 0, pt.get("h") or 0)
        size = int(size)
        while size > arrange.SIZES["l"]:
            below = max(v for v in arrange.SIZES.values() if v < size)
            if not 0 < own <= below:
                break
            size = below
        return arrange.earlier_copy(Path(kit), _row(kit, pt), size) is not None
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def check(kit, numbers=None, vnames=None, sizes=None, ask_cloud=True, strict=True):
    """THE GATE before anything that needs full-size files (see the top). Only checks; copies nothing.
    N23 (v26 drive safety): `strict` (the default: this is the moment before a full-size file is used) also reads
    each wanted file's first megabyte and compares it with the recorded one; a file that is another file under the
    recorded size and time is "changed", as any photo saved again is. status(), which only looks, passes False."""
    kit = Path(kit)
    ok = {"ok": True, "state": "ok", "drive": "", "stuck": [], "words": "", "find": False, "accept": False}
    if not is_pointing(kit):
        return ok
    why = why_unreadable(kit)
    if why:
        return dict(ok, ok=False, state="unreadable", words=why)
    forget_drives()
    if FOLLOW_RESAVED:
        try:
            accept_changed(kit)
        except Trouble:
            pass
    pts = load(kit)
    photos = {p["n"]: p for p in pts.values() if p["what"] == "photo"}
    vids = {_fold(p.get("vname") or p["name"]): p for p in pts.values() if p["what"] == "video"}
    want_p = sorted(photos) if numbers is None else [n for n in numbers if type(n) is int]
    want_v = sorted(vids) if vnames is None else [_fold(_strip_footage(v)) for v in vnames]
    stuck, cloud_items = [], []
    for n in want_p:
        pt = photos.get(n)
        if pt is None:
            stuck.append({"n": n, "what": "photo", "state": "gone", "drive": ""})
            continue
        w = where(kit, pt, strict)
        if w["state"] == "here":
            continue
        size = sizes.get(n) if isinstance(sizes, dict) else sizes
        if size and w["state"] in ("away", "cloud", "gone") and _kept_big(kit, pt, size):
            continue                                        # the copy the slide is drawn from is already kept
        if w["state"] == "cloud":
            cloud_items.append((pt, w.get("at")))
        stuck.append({"n": n, "what": "photo", "state": w["state"], "drive": w["drive"]})
    for key in want_v:
        pt = vids.get(key)
        if pt is None:
            stuck.append({"vname": key, "what": "video", "state": "gone", "drive": ""})
            continue
        w = where(kit, pt, strict)
        if w["state"] == "here":
            continue
        if w["state"] == "cloud":
            cloud_items.append((pt, w.get("at")))
        stuck.append({"vname": pt.get("vname") or pt["name"], "what": "video", "state": w["state"], "drive": w["drive"]})
    if not stuck:
        return ok
    if strict and any(x["state"] == "changed" for x in stuck):
        _STATUS.pop(str(kit), None)                         # N23: the strip's next look says it too, with Use the new versions
    states = {x["state"] for x in stuck}
    drives = sorted({x["drive"] for x in stuck if x["state"] == "away" and x["drive"]})
    return {"ok": False, "state": states.pop() if len(states) == 1 else "mixed", "drive": drives[0] if len(drives) == 1 else "",
            "stuck": stuck, "words": _words(kit, stuck, len(want_p), len(want_v), ask_cloud, cloud_items),
            "find": any(x["state"] in ("gone", "changed") for x in stuck), "accept": any(x["state"] == "changed" for x in stuck)}


def file_of(kit, n=None, vname=None, vkey=None, kp=None, strict=True):
    """The real file for one item, or a plain state: {"state", "path", "drive", "words"}. "here" is the only
    state with a path. "none": no such item in this kit. `strict` (N23): as check()."""
    pts = load(kit)
    pt = None
    if kp is not None:
        pt = pts.get(kp)
    elif n is not None:
        pt = next((p for p in pts.values() if p["what"] == "photo" and p["n"] == n), None)
    elif vkey is not None:
        pt = next((p for p in pts.values() if p["what"] == "video" and p.get("vkey") == vkey), None)
    elif vname is not None:
        want = _fold(_strip_footage(vname))
        pt = next((p for p in pts.values() if p["what"] == "video" and _fold(p.get("vname") or p["name"]) == want), None)
    if pt is None:
        return {"state": "none", "path": None, "drive": "", "words": why_unreadable(kit) or WORDS["no_item"]}
    w = where(kit, pt, strict)
    words = "" if w["state"] == "here" else _words(kit, [{"what": pt["what"], "state": w["state"], "drive": w["drive"]}], 0, 0,
                                                    True, [(pt, w.get("at"))])
    return {"state": w["state"], "path": w["path"], "drive": w["drive"], "words": words}


def videos(kit, role="footage"):
    """The pointed videos of one role (None: every role), in name order. See the top."""
    out = []
    for p in sorted((p for p in load(kit).values() if p["what"] == "video" and (role is None or role in _roles(p))),
                    key=lambda p: _fold(p.get("vname") or p["name"])):
        w = where(kit, p)
        words = "" if w["state"] == "here" else _words(kit, [{"what": "video", "state": w["state"], "drive": w["drive"]}], 0, 0)
        out.append({"kp": p["id"], "name": p.get("vname") or p["name"], "key": p.get("vkey") or "", "role": role or _roles(p)[0],
                    "path": w["path"] if w["path"] is not None else Path(p["place"]), "size": p["size"], "state": w["state"],
                    "words": words, "drive": w["drive"], "added": str(p.get("added") or "")})
    return out


def capcut_words(kit, numbers=None, vnames=None):
    """The line to say beside "made in CapCut" (a CapCut project uses the files where they are): it names the drive
    or drives the reel's own photos and videos are on. "" for a kit that does not point."""
    if not is_pointing(kit):
        return ""
    want_v = None if vnames is None else {_fold(_strip_footage(v)) for v in vnames}
    drives = set()
    for p in load(kit).values():
        wanted = (numbers is None or p.get("n") in set(numbers)) if p["what"] == "photo" else (
            want_v is None or _fold(p.get("vname") or p["name"]) in want_v)
        if wanted and isinstance(p.get("drive"), dict):
            drives.add(str(p["drive"].get("shown") or p["drive"].get("name") or ""))
    names = sorted(d for d in drives if d)
    return WORDS["capcut"].format(drive=" and ".join(names)) if names else WORDS["capcut_here"]


def video_by_vname(kit, vname, role=None):
    want = _fold(_strip_footage(vname))
    return next((v for v in videos(kit, role) if _fold(v["name"]) == want), None)


def kept_video(kit, vkey):
    """The small 540p copy the kit keeps of a footage video (made by warm, in .kit/footage/<vkey>/), or None."""
    if not isinstance(vkey, str) or not vkey or "/" in vkey or "\\" in vkey or vkey.startswith("."):
        return None
    p = Path(kit) / ".kit" / "footage" / vkey / "preview.mp4"
    try:
        return p if p.is_file() and not p.is_symlink() else None
    except OSError:
        return None


# ---------------------------------------------------------------- pointing

def _assistant_places():
    """The Assistant's own folders a file is never pointed at in (Your Content, its records)."""
    try:
        h = posts.home()
    except (Exception, SystemExit):  # noqa: BLE001
        h = None
    out = [h / posts.CONTENT_NAME, h / ".studio"] if h is not None else []
    for p in list(out):                                     # ... and spelled without links, as a picked folder is
        try:
            if p.resolve() not in out:
                out.append(p.resolve())
        except (OSError, RuntimeError):
            pass
    return out


def _inside(child, parent):
    try:
        c, p = os.path.abspath(str(child)), os.path.abspath(str(parent))
        if this_computer.WINDOWS:
            c, p = c.lower(), p.lower()
        return c == p or c.startswith(p.rstrip("/\\") + os.sep)
    except (OSError, ValueError):
        return False


def _measure(p):
    """(w, h, way) of a photo, by the numbered list's own measure (reel.py sheet's)."""
    w = h = 0
    try:
        import reel_page
        w, h = reel_page._reel_module("capcut").photo_size(p)
    except (Exception, SystemExit):  # noqa: BLE001
        try:
            got = _kit().size_of(p)
            w, h = got if got else (0, 0)
        except (Exception, SystemExit):  # noqa: BLE001
            w = h = 0
    w, h = int(w or 0), int(h or 0)
    way = "tall" if h > w * 1.05 else "wide" if w > h * 1.05 else "square"
    return w, h, way


def _vkey(vname, size, mtime):
    """video.key's recipe, from what the record holds, made ONCE (at add)."""
    return hashlib.sha1(f"{vname}|{int(size)}|{int(mtime)}".encode("utf-8")).hexdigest()[:12]


def _roles(pt):
    """The pages a pointed video is for: its role, and the other one when it was added there too."""
    r = [pt.get("role") if pt.get("role") in ROLES else "footage"]
    return r + [x for x in (pt.get("also") if isinstance(pt.get("also"), list) else []) if x in ROLES and x not in r]


def _take_role(pt, role):
    """The same video added on the other page too (a talking video that is also footage): one line, both roles.
    True when the line changed."""
    if pt["what"] != "video" or role in _roles(pt):
        return False
    pt["also"] = _roles(pt)[1:] + [role]
    return True


def _was(pt, press=None):
    """The point's earlier places with the one it has now added. `press` (T11, v26 drive safety: Find my photos or Use
    the new versions, never a move of the Assistant's own): the line is marked with it, and so can be put back (back)."""
    was = [x for x in (pt.get("was") or []) if isinstance(x, dict)]
    one = {"place": pt["place"], "drive": pt.get("drive"), "mtime": pt.get("mtime"), "until": now_iso()}
    if press:
        one["press"] = dict(press)
        if pt.get("cloud") is True:
            one["cloud"] = True
    return was + [one]


def _moved_to(pt, p, st, press=None):
    """The record's line follows the file to where it is now; where it was goes onto "was"."""
    was = _was(pt, press)
    pt.update(place=str(p), drive=this_computer.drive_of(p), mtime=int(st.st_mtime), was=was[-WAS_KEEP:])
    pt.pop("cloud", None)


def point(kit, paths, role="footage", run="", progress=None):
    """Add files to a post kit by POINTING at them where they are: nothing is copied, nothing is moved, the files
    are only read (their first megabyte, to know them again; a photo's size). Only the kit's own record is
    written, whole, once. Safe to run twice (the second adds nothing and writes nothing). New photos take the
    next numbers, in name order; a number is never given twice. A file already in, offered from another place while
    the one it was added from is gone, unplugged or not that file any more, is followed there (same id, same number).
    When the record had lost photos the list still names, only those go back in first (each under its own number), and
    Trouble says so while any is still missing.

    Left out, and counted in "left": a link, anything that is not a finished photo or a video, a file inside the
    Assistant's own folders. Named in "unread": a file that can't be read right now (nothing is numbered for it).
    Raises Trouble (plain words) when the kit's record can't be read right now."""
    kit = Path(kit)
    if role not in ROLES:
        role = "footage"
    res = {"ok": False, "added": 0, "there": 0, "photos": 0, "videos": 0, "cloud": 0, "left": 0, "unread": [], "ids": [],
           "numbers": [], "by_path": {}}
    own = _assistant_places()
    paths = [Path(str(p)).expanduser() for p in paths]
    forget_drives()
    with _Held(kit):
        st = _for_write(kit, heal=True)
        lost = st["lost"]
        if not lost:
            _finish_logged(kit, st)
        pts = st["points"]
        by_place = {}                           # by where each file is RIGHT NOW: the same words on another drive are another place
        for p in pts.values():
            now, away = place_now(p)
            if now is not None:                 # guard: a file whose drive is out is nowhere, whatever sits at its old place
                by_place.setdefault(str(now), p)
        as_now = {new_id(p["name"], p["size"], p.get("head"), p.get("mtime") or 0): p for p in pts.values()}   # (a file taken as a new version since)
        vnames = {_fold(p.get("vname") or p["name"]) for p in pts.values() if p["what"] == "video"}
        fresh, changed = [], False
        if progress:
            progress(0, len(paths))
        for i, p in enumerate(paths, 1):
            what = what_of(p.name)
            try:
                if p.name.startswith(".") or what is None or p.is_symlink():
                    res["left"] += 1
                    continue
                p = Path(os.path.abspath(str(p)))
                if any(_inside(p, o) for o in own) or _inside(p, kit):
                    res["left"] += 1
                    continue
                cloud = this_computer.cloud_only(p)
                fs = p.stat()
                if not cloud and not p.is_file():
                    raise OSError("not a file")
                size, mtime = fs.st_size, int(fs.st_mtime)
                old = by_place.get(str(p))
                if old is None and this_computer.WINDOWS:   # a PC: the same place may be spelled with other capitals or slashes
                    old = next((x for k, x in by_place.items() if this_computer.same_place(k, str(p))), None)
                if old is not None and old["what"] == what:
                    # the same place: the same file, or one saved again since (it stays "changed" until Use the new versions)
                    changed = _take_role(old, role) or changed
                    res["there"] += 1
                    res["ids"].append(old["id"])
                    res["by_path"][str(p)] = old["id"]
                    continue
                head = None if cloud else head_hash(p)
                pid = new_id(p.name, size, head, mtime)
                if pid not in lost and new_id(p.name, size, None, mtime) in lost:
                    pid = new_id(p.name, size, None, mtime)     # a lost photo that was only an iCloud placeholder when it was added
                had, first, i = as_now.get(pid), pid, 1
                while had is None:
                    x = pts.get(pid) or next((x for x in fresh if x["id"] == pid), None)
                    if x is None:
                        break                                   # nobody's id: a new photo
                    if x["size"] == size and (x.get("head") == head or not x.get("head") or not head):
                        had = x
                        break
                    i += 1                                      # guard: that item is another version of this file now, not this one
                    pid = new_id(f"{first}#{i}", size, head, mtime)
                if had is not None:
                    changed = _take_role(had, role) or changed
                    if had["id"] in pts and not cloud and where(kit, had)["state"] in ("gone", "away", "changed"):
                        was = next((k for k, x in by_place.items() if x is had), None)
                        _moved_to(had, p, fs)           # the very same file, found again somewhere else: the line follows it
                        if was is not None:
                            del by_place[was]           # (another file may sit where it was, and it is not this one)
                        by_place[str(p)] = had
                        changed = True
                    res["there"] += 1
                    res["ids"].append(had["id"])
                    res["by_path"][str(p)] = had["id"]
                    continue
                pt = {"id": pid, "what": what, "name": p.name, "place": str(p), "drive": this_computer.drive_of(p), "size": size,
                      "mtime": mtime, "head": head, "added": now_iso(), "run": str(run or ""), "was": []}
                if cloud:
                    pt["cloud"] = True
                if what == "photo":
                    pt["w"], pt["h"], pt["way"] = (0, 0, "tall") if cloud else _measure(p)
                else:
                    vname = _free_vname(pt["name"], vnames)
                    if vname is None:
                        res["unread"].append(p.name)
                        continue
                    vnames.add(_fold(vname))
                    pt.update(role=role, vname=vname, vkey=_vkey(vname, size, mtime))
                fresh.append(pt)
                by_place[str(p)] = pt
                res["by_path"][str(p)] = pid
                res["cloud"] += 1 if cloud else 0
            except OSError:
                res["unread"].append(p.name)            # one file that can't be read is named and left; the rest go on
            finally:
                if progress and (i % 10 == 0 or i == len(paths)):
                    progress(i, len(paths))
        back = {x["id"] for x in fresh} & set(lost)
        short = _lost(lost, back)
        if short:                                       # photos the list names are still missing: only they can come back first
            fresh = [x for x in fresh if x["id"] in back]
        # numbers: once, here, in name order; `next` only ever rises
        used = {x["n"] for x in pts.values() if x["what"] == "photo"} | set(lost.values())
        for pt in sorted((x for x in fresh if x["what"] == "photo"), key=lambda x: (_fold(x["name"]), x["place"])):
            if pt["id"] in back:
                pt["n"] = lost[pt["id"]]                # guard: a photo the record had lost gets the number the list has for it
                res["numbers"].append(pt["n"])
                continue
            while st["next"] in used:                   # guard (T44, v26 drive safety): never a number the list or the record already used
                st["next"] += 1
            pt["n"] = st["next"]
            st["next"] += 1
            res["numbers"].append(pt["n"])
        for pt in fresh:
            pts[pt["id"]] = pt
            res["added"] += 1
            res[pt["what"] + "s"] += 1
            res["ids"].append(pt["id"])
        if fresh or changed:
            _save(kit, st)                              # one save
            _warm_note(kit, add_ids=[pt["id"] for pt in fresh])
        if short:
            raise Trouble(_lost_words(short))
    res["ok"] = not res["unread"]
    res["words"] = point_words(res)
    return res


def point_words(res):
    ph, vi = res["photos"], res["videos"]
    tail = ""
    if res["unread"]:
        n = len(res["unread"])
        shown = ", ".join(res["unread"][:3]) + ("…" if n > 3 else "")
        tail = WORDS["unread"].format(n=n, were="was" if n == 1 else "were", names=shown)
    if not res["added"]:
        if res["there"]:
            return WORDS["already_all"].format(those="That one is" if res["there"] == 1 else "Those are") + tail
        return WORDS["none"] + tail
    parts = [x for x in (f"{ph:,} photo{_s(ph)}" if ph else "", f"{vi:,} video{_s(vi)}" if vi else "") if x]
    one = res["added"] == 1
    out = WORDS["added"].format(what=" and ".join(parts), they="It stays" if one else "They stay", are="it is" if one else "they are")
    if res["there"]:
        out += WORDS["already_some"].format(n=res["there"], were="was" if res["there"] == 1 else "were")
    return out + tail


# ---------------------------------------------------------------- the numbered list, from the record

def _row(kit, pt):
    return {"n": pt["n"], "file": str(Path(kit) / "Photos" / pt["name"]), "w": int(pt.get("w") or 0), "h": int(pt.get("h") or 0),
            "way": pt.get("way") or "tall", "kp": pt["id"]}


def relist(kit):
    """The kit's numbered list (.kit/sheet.json), written from the record and from nothing else: one row a pointed
    photo, in number order. A pure function of the record: no drive is looked at, so an unplugged one changes
    nothing. Never writes a list that lost a photo the list before had, or moved its number (Trouble). The same
    list again writes nothing. Returns {"same", "added": [numbers new to the list], "rows"}."""
    kit = Path(kit)
    with _Held(kit):
        st = _for_write(kit)
        rows = [_row(kit, p) for p in sorted((p for p in st["points"].values() if p["what"] == "photo"), key=lambda p: p["n"])]
        before = _listed_ids(kit)
        now = {r["kp"]: r["n"] for r in rows}
        if any(now.get(k) != n for k, n in before.items()):
            raise Trouble(WORDS["fewer"])                   # guard: the list never loses a photo or moves a number
        old, how = _sheet(kit)
        added = sorted(n for k, n in now.items() if k not in before) if how == "ok" else []
        new = {"points": True, "folder": str(kit / "Photos"), "photos": rows, "retired": [], "added": added, "gone": [], "back": []}
        f = kit / ".kit" / "sheet.json"
        same = how == "ok" and old.get("photos") == rows and old.get("points") is True
        if not same:
            if how == "ok":
                _keep_prev(f, "sheet.prev.json")
            elif how == "bad":
                try:                                        # a list that can't be read is kept aside, then re-made from the record
                    raw = f.read_bytes()
                    tmp = f.with_name(f".sheet.damaged.{os.getpid()}.tmp")
                    tmp.write_bytes(raw)
                    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
                    if not this_computer.rename_new(tmp, f.with_name(f"sheet.damaged-{stamp}.json")):
                        tmp.unlink()
                except OSError:
                    pass
            _write_whole(f, new)
    # the count in the kit's own record, under ITS lock (never both locks at once)
    try:
        K = _kit()
        if K.load_rec(kit).get("numbered") != len(rows):
            def note(r):
                r["numbered"] = len(rows)
            K.update_rec(kit, note)
    except (OSError, ValueError):
        pass
    _STATUS.pop(str(kit), None)
    return {"same": same, "added": added, "rows": len(rows)}


# ---------------------------------------------------------------- the small copies

def _warm_read(kit):
    d = _read_json(Path(kit) / ".kit" / WARM)
    d["waiting"] = [x for x in d.get("waiting") or [] if isinstance(x, str)]
    return d


def _warm_note(kit, add_ids=(), done_ids=(), **facts):
    """The kit's note of its small copies: which items still wait for theirs. Best effort (a courtesy record)."""
    try:
        with _kit()._held(Path(kit) / ".kit" / "kit-points-warm-note.lock", 5.0):
            d = _warm_read(kit)
            waiting = [x for x in d["waiting"] if x not in set(done_ids)]
            waiting += [x for x in add_ids if x not in waiting]
            d.update(facts)
            d["waiting"] = waiting
            d["when"] = now_iso()
            _write_whole(Path(kit) / ".kit" / WARM, d)
    except OSError:
        pass
    _STATUS.pop(str(Path(kit)), None)


def _photo_copies(kit, pt, path):
    """The 520 and 1600 copies of one photo (arrange.make_one: named for the photo as it is now, never over one).
    True when both are there."""
    import arrange
    row = _row(kit, pt)
    a = arrange.make_one(kit, row, arrange.SIZES["l"], src=path)
    b = arrange.make_one(kit, row, arrange.SIZES["s"], src=path) if a in ("made", "there") else None
    return a in ("made", "there") and b in ("made", "there")


def _video_facts(kit, pt, path):
    import reel_page
    fx = None
    for role in reversed(_roles(pt)):                       # each page keeps its facts in a place of its own
        got = reel_page._facts(kit, path, pt["vkey"], reel_page.FOOTAGE if role == "footage" else "Talking")
        fx = got if isinstance(got, dict) else fx
    return fx


def _video_copies(kit, pt, path):
    """A footage video's strip of stills and its small 540p copy (reel_page's own makers; in this computer's one
    video turn), kept under .kit/footage/<vkey>/. True when there is nothing more to make for it here."""
    import reel_page
    fx = _video_facts(kit, pt, path)
    if fx is None or fx.get("refused"):
        return True                                         # not a video this computer reads: nothing to make
    if "footage" not in _roles(pt):
        return True                                         # a talking video's copies are the talking page's own
    v = {"key": pt["vkey"], "name": pt.get("vname") or pt["name"], "path": Path(path), "size": pt["size"], "facts": fx}
    reel_page._make_preview(kit, v)
    rec = reel_page._prev_rec(kit, pt["vkey"])
    if rec.get("state") != "ready":
        return rec.get("state") in reel_page.DONE_STATES    # failed, no room, a PC without its add-on: said by the page
    out = reel_page._prev_dir(kit, pt["vkey"]) / "preview.mp4"
    if ALWAYS_540 and not out.is_file() and not rec.get("no_strip"):
        vm = reel_page._video()
        with vm.turn(reel_page.PREVIEW_WAIT) as ok:
            if not ok:
                return False
            if not out.is_file():
                r = vm.preview_copy(Path(path), out, f=fx)
                if r.get("ok"):
                    rec = reel_page._prev_rec(kit, pt["vkey"])
                    rec["copy"] = "preview.mp4"
                    reel_page._prev_write(kit, pt["vkey"], rec)
                elif r.get("state") not in ("pc", "hevc_pc", "lowspace"):
                    return True                             # it plays as it is here; its copy could not be made, once
    return True


def warm(kit, ids=None, progress=None, background=False):
    """The kit's own small copies, made while the files can be reached, so every page looks the same with the drive
    unplugged: a 520 and a 1600 of every photo, each video's facts; with `background` also every footage video's
    strip of stills and its 540p copy (slow: the box runs that part detached, start_warm). Only the kit's hidden
    folder is written. Safe to run twice. Returns {"photos", "videos", "waiting": [ids that still wait]}."""
    kit = Path(kit)
    pts = load(kit)
    todo = [pts[i] for i in (ids if ids is not None else sorted(pts)) if i in pts]
    photos = sorted((p for p in todo if p["what"] == "photo"), key=lambda p: p["n"])
    vids = [p for p in todo if p["what"] == "video"]
    out = {"photos": 0, "videos": 0, "waiting": []}
    done_ids = []
    try:
        import arrange
        arrange.make_folder(arrange.previews_dir(kit))
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    heads = {}
    for i, pt in enumerate(photos, 1):
        w = where(kit, pt)
        ok = False
        if w["state"] == "here":
            try:
                if not pt.get("head") or not pt.get("w"):
                    heads[pt["id"]] = w["path"]             # it was only a cloud placeholder when added: known now
                ok = _photo_copies(kit, pt, w["path"])
            except (Exception, SystemExit):  # noqa: BLE001
                ok = False
        if ok:
            out["photos"] += 1
            done_ids.append(pt["id"])
        else:
            out["waiting"].append(pt["id"])
        if progress:
            progress("photos", i, len(photos))
    for i, pt in enumerate(vids, 1):
        w = where(kit, pt)
        ok = False
        if w["state"] == "here":
            try:
                if not pt.get("head"):
                    heads[pt["id"]] = w["path"]             # only a cloud placeholder when added: known now, so Find my photos can know it again
                ok = _video_copies(kit, pt, w["path"]) if background else _video_facts(kit, pt, w["path"]) is not None
            except (Exception, SystemExit):  # noqa: BLE001
                ok = False
        if ok:
            out["videos"] += 1
            if background:
                done_ids.append(pt["id"])
        if not ok or not background:
            out["waiting"].append(pt["id"])
        if progress:
            progress("videos", i, len(vids))
    if heads:
        _landed(kit, heads)
    _warm_note(kit, add_ids=[i for i in out["waiting"] if i in pts], done_ids=done_ids)
    return out


def _landed(kit, heads):
    """A file that was only an iCloud placeholder when it was added is on this computer now: its first megabyte
    and its size as a picture are written down (same id, same number)."""
    try:
        with _Held(kit, 5.0):
            st = _for_write(kit)
            n = 0
            for pid, path in heads.items():
                pt = st["points"].get(pid)
                if pt is None:
                    continue
                try:
                    fs = Path(path).stat()
                    if fs.st_size != pt["size"] or this_computer.cloud_only(path):
                        continue
                    if not pt.get("head"):
                        pt["head"], pt["mtime"] = head_hash(path), int(fs.st_mtime)
                    if pt["what"] == "photo" and not pt.get("w"):
                        pt["w"], pt["h"], pt["way"] = _measure(path)
                    pt.pop("cloud", None)
                    n += 1
                except OSError:
                    continue
            if n:
                _save(kit, st)
    except Trouble:
        return
    try:
        relist(kit)
    except Trouble:
        pass


def start_warm(kit):
    """The slow small copies (every footage video's stills and 540p copy, and any photo still waiting) in a process
    of their own, so nothing waits on them. One a kit (its own lock decides; a second start ends at once)."""
    try:
        home = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
        logs = home / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        with open(logs / "kit-points.log", "ab") as out:
            this_computer.popen_detached([sys.executable, str(HERE / "kit_points.py"), "warm", str(kit), "--background"],
                                         stdin=subprocess.DEVNULL, stdout=out, stderr=out)
        return True
    except OSError:
        return False


def _warm_job(kit):
    """`kit_points.py warm <kit> --background`: one at a time per kit; its progress is the kit's warm note."""
    kit = Path(kit)
    with _kit()._held(kit / ".kit" / WARM_LOCK, 0.0) as got:
        if got is False:
            return 3
        waiting = _warm_read(kit)["waiting"]
        pts = load(kit)
        ids = [i for i in waiting if i in pts] or None
        _warm_note(kit, state="working", pid=os.getpid(), tried=time.time(), done=0, of=0, videos_done=0, videos_of=0)

        def progress(what, i, of):
            if what == "videos":
                _warm_note(kit, state="working", videos_done=i - 1, videos_of=of)
            elif i % 10 == 0 or i == of:
                _warm_note(kit, state="working", done=i, of=of)
        try:
            out = warm(kit, ids=ids, progress=progress, background=True)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            _warm_note(kit, state="stopped", tried=time.time())
            print(f"warm: {kit.name}: {e.__class__.__name__}: {str(e)[:200]}", flush=True)
            return 1
        _warm_note(kit, state="waiting" if out["waiting"] else "done", tried=time.time())
        return 0


def _warm_for_status(kit, state, drive):
    """What the strip says about the small copies, and (a page's look) the job started again when something still
    waits and its file can be reached."""
    d = _warm_read(kit)
    if not d.get("state") and not d["waiting"]:
        return None
    pts = load(kit)
    waiting = [pts[i] for i in d["waiting"] if i in pts]
    out = {"state": str(d.get("state") or ("waiting" if waiting else "done")), "done": int(d.get("done") or 0), "of": int(d.get("of") or 0),
           "videos_done": int(d.get("videos_done") or 0), "videos_of": int(d.get("videos_of") or 0), "words": ""}
    if not waiting:
        out["state"] = "done"
        return out
    alive = out["state"] == "working" and this_computer.still_running(d.get("pid")) is not False
    if alive:
        if out["videos_of"]:
            out["words"] = WORDS["warm_videos"].format(n=min(out["videos_done"] + 1, out["videos_of"]), of=out["videos_of"])
        elif out["of"]:
            out["words"] = WORDS["warm_photos"].format(n=out["done"], of=out["of"])
        return out
    out["state"] = "waiting"
    reach = [p for p in waiting if where(kit, p)["state"] == "here"]
    if reach:
        if time.time() - float(d.get("tried") or 0) > WARM_AGAIN and not os.environ.get(NO_JOB_FOR_TESTS):
            _warm_note(kit, tried=time.time())
            start_warm(kit)
        return out
    p, v = sum(1 for x in waiting if x["what"] == "photo"), sum(1 for x in waiting if x["what"] == "video")
    n = " and ".join(x for x in (f"{p:,} photo{_s(p)}" if p else "", f"{v:,} video{_s(v)}" if v else "") if x)
    if state in ("away", "mixed"):
        out["words"] = WORDS["warm_cut"].format(n=n, drive=drive) if drive else WORDS["warm_cut_noname"].format(n=n)
    return out


# ---------------------------------------------------------------- how the kit stands (the strip, "pts")

_STATUS = {}                        # kit -> (when, the answer)


def status(kit):
    """How a pointing kit stands, for a page (see the top). None for a kit that does not point."""
    kit = Path(kit)
    if not is_pointing(kit):
        return None
    hit = _STATUS.get(str(kit))
    if hit and time.time() - hit[0] < STATUS_FOR:
        return hit[1]
    why = why_unreadable(kit)
    if why:
        out = {"points": True, "state": "unreadable", "drive": "", "words": why, "find": False, "find_small": False, "accept": False,
               "warm": None, "photos": len(_listed_ids(kit)), "videos": 0}
    else:
        c = check(kit, ask_cloud=False, strict=False)       # (N23: a page that only looks reads no first megabyte)
        ph, vi = count(kit)
        out = {"points": True, "state": c["state"], "drive": c["drive"], "words": c["words"], "find": c["find"],
               "find_small": (not c["find"]) and any(x["state"] == "away" for x in c["stuck"]), "accept": c["accept"],
               "warm": None, "photos": ph, "videos": vi}
        try:
            out["warm"] = _warm_for_status(kit, c["state"], c["drive"])
        except (Exception, SystemExit):  # noqa: BLE001
            out["warm"] = None
    try:
        note = fell_back_line(kit, "page")                  # N24 (v26 drive safety): only ever there in the faulty case
    except (Exception, SystemExit):  # noqa: BLE001
        note = ""
    if note:
        out["note"] = note
    if len(_STATUS) > 200:
        _STATUS.clear()
    _STATUS[str(kit)] = (time.time(), out)
    return out


# ---------------------------------------------------------------- v26 drive safety: what the box's log says was added (read only)

def _logged(kit):
    """T43, N24. What new_kit_box's own log says was pointed at for this post kit, oldest first: [{"id", "src",
    "run"}]. READ ONLY; [] when there is no log or it can't be read right now. Only the runs of this kit's folder, and
    only from the run that made the kit on (its own mark), so another kit that once had the folder's name is never
    mixed in."""
    kit = Path(kit)
    runs = None
    for name in BOX_LOG:
        state, d = record_file.look(kit.parent.parent / ".studio" / name, wait=0.3)
        if state == "ok" and isinstance(d.get("runs"), list):
            runs = d["runs"]
            break
    mine = [r for r in runs or [] if isinstance(r, dict) and r.get("kit") == kit.name and isinstance(r.get("points"), list)]
    try:
        made_by = (kit / ".kit" / BOX_RUN_MARK).read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        made_by = ""
    ids = [r.get("id") for r in mine]
    if made_by and made_by in ids:
        mine = mine[ids.index(made_by):]
    out = []
    for r in mine:
        for x in r["points"]:
            if isinstance(x, dict) and x.get("done") and isinstance(x.get("id"), str) and x["id"] and isinstance(x.get("src"), str) and x["src"]:
                out.append({"id": x["id"], "src": x["src"], "run": str(r.get("id") or "")})
    return out


def _logged_videos_not_in(kit, pts):
    """{id: [the places the log has for it, the newest first]} for every video the box's log says was added to this
    kit that these points do not hold."""
    out = {}
    for x in _logged(kit):
        if x["id"] not in pts and what_of(Path(x["src"]).name) == "video":
            out.setdefault(x["id"], []).insert(0, x["src"])
    return out


# ---------------------------------------------------------------- N24: a record put back from its earlier copy says what it lacks, once

def _fell_read(kit):
    d = _read_json(Path(kit) / ".kit" / FELL)
    if not d:
        return {}
    d["videos"] = [v for v in d.get("videos") or [] if isinstance(v, dict) and isinstance(v.get("id"), str) and isinstance(v.get("name"), str)]
    return d


def _fell_write(kit, note):
    try:
        _write_whole(Path(kit) / ".kit" / FELL, note)       # a courtesy note of the Assistant's own, best effort
    except OSError:
        pass


_FELL_SEEN = {}                     # kit -> (what the record's files and the log looked like, the note): one look at the log per state


def _fell_note(kit, pts):
    """N24 (v26 drive safety). The kit's record was just read from its version before (the record itself is damaged
    or not there). What the last save held that the version before does not is written down ONCE, in the kit's own
    hidden folder (kit-points-fell-back.json): the videos the box's log says were added that these points do not
    hold. (A photo that is missing is said louder already, by why_unreadable's "lost track" line, and stops every
    writer.) A note that is still open is left as it is. Nothing missing: no note. Returns the note, or {}."""
    kit = Path(kit)
    note = _fell_read(kit)
    if note and not note.get("done"):
        return note
    key = []
    for p in [kit / ".kit" / POINTS, kit / ".kit" / PREV] + [kit.parent.parent / ".studio" / n for n in BOX_LOG]:
        try:
            fs = p.stat()
            key.append((fs.st_mtime_ns, fs.st_size))
        except OSError:
            key.append(None)
    hit = _FELL_SEEN.get(str(kit))
    if hit and hit[0] == key:
        return hit[1]
    vids = _logged_videos_not_in(kit, pts)
    note = {}
    if vids:
        note = {"v": 1, "when": now_iso(), "videos": [{"id": k, "name": Path(v[0]).name} for k, v in sorted(vids.items())],
                "page_first": None, "chat": None, "done": False}
        _fell_write(kit, note)
    if len(_FELL_SEEN) > 200:
        _FELL_SEEN.clear()
    _FELL_SEEN[str(kit)] = (key, note)
    return note


def fell_back_line(kit, by="page"):
    """N24 (v26 drive safety). The line to say when this post kit's record was put back from its earlier copy and a
    video added in the last save is not in it; "" when there is nothing to say (every ordinary day: one look for a
    note that is not there). Said ONCE: in the chat (by="chat") the first time a command sees it; on the kit's pages
    (by="page") from the first look that shows it, for FELL_SHOWN seconds. It stops by itself once the videos are in
    the kit again. Never a path."""
    kit = Path(kit)
    st = _state(kit)
    note = _fell_note(kit, st["points"]) if st.get("fell_back") else _fell_read(kit)
    if not note or note.get("done"):
        return ""
    still = [v for v in note["videos"] if v["id"] not in st["points"]]
    now, say_it, upd = time.time(), bool(still), {}
    if not still:
        upd["done"] = True                                  # they are back in: nothing more to say
    elif by == "chat":
        if note.get("chat"):
            say_it = False
        else:
            upd["chat"] = now_iso()
    else:
        first = note.get("page_first")
        if not isinstance(first, (int, float)) or isinstance(first, bool):
            upd["page_first"] = now
        elif not 0 <= now - first <= FELL_SHOWN:
            say_it = False
    if upd:
        note = dict(note, **upd)
        _fell_write(kit, note)
        _FELL_SEEN.pop(str(kit), None)
    if not say_it:
        return ""
    n = len(still)
    return WORDS["fell_back"].format(n=f"{n:,} video{_s(n)}", isnt="isn't" if n == 1 else "aren't", it="it" if n == 1 else "them")


# ---------------------------------------------------------------- T43: a record that can't be read any more is rebuilt, by proof only

def _proved(kit, place, name, kp, own=()):
    """T43. (the file, its stat, its first megabyte's hash) when the file at `place` is PROVABLY the item `kp`: an
    item's id is made from its name as it was listed, its size and its first megabyte (its time, when it was only an
    iCloud placeholder), so a file that gives the same id again is the file that was added. Else None. Never a link,
    never a file in the Assistant's own folders; a cloud placeholder is never opened."""
    try:
        p = Path(os.path.abspath(str(place)))
        if p.is_symlink() or not p.is_file() or this_computer.cloud_only(p):
            return None
        if any(_inside(p, o) for o in own) or _inside(p, kit):
            return None
        fs = p.stat()
        head = head_hash(p)
    except OSError:
        return None
    if kp not in (new_id(name, fs.st_size, head, int(fs.st_mtime)), new_id(name, fs.st_size, None, int(fs.st_mtime))):
        return None                                         # guard: only the very file, never one that merely has its name
    return p, fs, head


def _talking_kept(hid):
    """T43. What the kit still knows of its talking videos, only read: (the keys of the videos whose facts the talking page
    kept, {name in the kit, folded: name} of the videos its talking reels are made from). The box's log never says which
    page a video was for, and a video chosen on the talking reel page is not in that log at all."""
    _how, facts = record_file.look(hid / "talking" / "facts.json", wait=0.3)
    _how, rec = record_file.look(hid / "talking.json", wait=0.3)
    rec = rec if isinstance(rec, dict) else {}
    reels = [rec] + [v.get("data") for v in (rec.get("versions") if isinstance(rec.get("versions"), list) else []) if isinstance(v, dict)]
    names = [x["video"] for x in reels if isinstance(x, dict) and isinstance(x.get("video"), str) and x["video"]]
    return set(facts) if isinstance(facts, dict) else set(), {_fold(n): n for n in names}


def repair(kit):
    """T43 (v26 drive safety). `kit_points.py repair "<kit>"`: the way out when a pointing kit's record can't be used.

    - The record reads and holds every photo the list names: nothing to do, nothing is written.
    - The record is damaged or not there and its earlier copy reads: the record is written again from the earlier copy.
    - BOTH are damaged or gone: the record is REBUILT FROM THE KIT'S NUMBERED LIST (.kit/sheet.json), which has every
      photo's number, name, size as a picture and id. Every number is kept; `next` starts above the highest.
    A pointing kit's list does not say where a photo is, so each place comes from what was written down when it was
    added or followed (new_kit_box's log, and the kit's own log of finds), and is taken ONLY when the file there
    gives the item's own id again (its name as listed, its size, its first megabyte: _proved). Nothing is guessed:
    a photo that can't be proven where the logs say it was (moved since, saved again since, its drive unplugged) is
    left out and NAMED; the page then says to pick it again with + Add photos and videos, and it goes back under its
    own number (point()'s own road), or `repair` again once its drive is in. A video is put back the same way, when
    the kit's own kept facts hold its key too (those say which page it was for as well: Footage, the talking reel, or
    both); one that can't be is named, to add again.
    The files that could not be read are KEPT under kit-points.damaged-<date>-<pid>.json, never deleted. Only the
    kit's own record is written, once. Safe to run twice. Their photos and videos are only read.

    Returns {"ok" (everything is back), "state": "fine" | "prev" | "rebuilt", "photos", "videos" (put back),
             "unplaced": [{"n", "name"}], "videos_again": [names], "talking_again": [those of them that are for the
             talking reel page], "words"}. Raises Trouble in plain words when the
    record can't be read at this moment (that is never "damaged"), or the list can't be read either."""
    kit = Path(kit)
    none = {"ok": False, "state": "fine", "photos": 0, "videos": 0, "unplaced": [], "videos_again": [], "talking_again": []}
    if not is_pointing(kit):
        return dict(none, words=WORDS["not_pointing"])
    hid = kit / ".kit"
    own = _assistant_places()
    forget_drives()
    with _Held(kit):
        raws = {}
        for name in (POINTS, PREV):
            try:
                raws[name] = (hid / name).read_bytes()
            except FileNotFoundError:
                raws[name] = None
            except OSError:
                raise Trouble(WORDS["record"])              # guard: can't read it right now is never "damaged"
        main_ok = raws[POINTS] is not None and _record(raws[POINTS]) is not None
        prev_ok = raws[PREV] is not None and _record(raws[PREV]) is not None
        sheet, how = _sheet(kit)
        if not main_ok and (how == "bad" or (how == "none" and (raws[POINTS] is not None or raws[PREV] is not None))):
            raise Trouble(WORDS["repair_no_list"])          # guard: with no list to hold it to, nothing is rebuilt and nothing is guessed
        if main_ok or prev_ok:
            st = _for_write(kit, heal=True)
            state = "fine" if main_ok else "prev"
        else:
            listed = _listed_ids(kit)
            if how != "ok":
                if _logged(kit):                                                # it did have photos: never called fine
                    raise Trouble(WORDS["repair_no_list"])
                return dict(none, ok=True, words=WORDS["repair_fine"])          # a kit with no record yet and no list: nothing to rebuild
            for name in (POINTS, PREV):
                if raws[name] is not None:
                    _aside(hid, raws[name])                 # kept, never deleted
                    if not _kept_aside(hid, raws[name]):    # guard: could not be kept: nothing is written over it
                        raise Trouble(WORDS["didnt"])
            st = {"next": max([1] + [n + 1 for n in listed.values()]), "points": {}, "lost": dict(listed), "disk": _mark(raws[POINTS])}
            state = "rebuilt"
        rows = {x["kp"]: x for x in (sheet or {}).get("photos", [])
                if isinstance(x, dict) and isinstance(x.get("kp"), str) and type(x.get("n")) is int}
        places = {}                                         # id -> the places written down for it, the newest first
        for x in _logged(kit):
            places.setdefault(x["id"], []).insert(0, (x["src"], x["run"]))
        try:
            for run in reversed(_finds(kit)["runs"]):
                for step in run["plan"]:
                    if isinstance(step, dict) and isinstance(step.get("id"), str) and isinstance(step.get("to"), str):
                        places.setdefault(step["id"], []).insert(0, (step["to"], ""))
        except OSError:
            pass
        when = now_iso()
        back, unplaced = [], []
        held = {p["n"] for p in st["points"].values() if p["what"] == "photo"}
        for kp, n in sorted(st["lost"].items(), key=lambda kv: kv[1]):
            row = rows.get(kp) or {}
            name = Path(str(row.get("file") or "")).name
            hit = None
            for place, run in (places.get(kp, []) if name and n not in held else []):
                got = _proved(kit, place, name, kp, own)
                if got is not None:
                    hit = (run, got)
                    break
            if hit is None:
                unplaced.append({"n": n, "name": name or f"photo {n}"})     # named, never guessed
                continue
            run, (p, fs, head) = hit
            st["points"][kp] = {"id": kp, "what": "photo", "name": name, "place": str(p), "drive": this_computer.drive_of(p),
                                "size": fs.st_size, "mtime": int(fs.st_mtime), "head": head, "added": when, "run": run, "was": [],
                                "n": n, "w": int(row.get("w") or 0), "h": int(row.get("h") or 0), "way": row.get("way") or "tall",
                                "repaired": when}
            held.add(n)
            back.append(kp)
        v_back, v_again, t_again = [], [], []
        if state != "fine" or _fell_read(kit).get("videos"):
            _how, facts = record_file.look(hid / "footage" / "facts.json", wait=0.3)
            facts = facts if isinstance(facts, dict) else {}
            talk_keys, talk_names = _talking_kept(hid)
            vnames = {_fold(p.get("vname") or p["name"]) for p in st["points"].values() if p["what"] == "video"}
            for vid, srcs in sorted(_logged_videos_not_in(kit, st["points"]).items()):
                hit = None
                for src in srcs:
                    got = _proved(kit, src, Path(src).name, vid, own)
                    vname = _free_vname(Path(src).name, vnames) if got is not None else None
                    vkey = _vkey(vname, got[1].st_size, int(got[1].st_mtime)) if vname is not None else ""
                    roles = [role for role, keys in (("footage", facts), ("talking", talk_keys)) if vkey in keys]
                    if roles:
                        hit = (vname, got, roles)           # guard: its own key is in the kit's kept facts: this kit had this very video
                        break
                if hit is None:
                    v_again.append(Path(srcs[0]).name)
                    if _fold(Path(srcs[0]).name) in talk_names:
                        t_again.append(Path(srcs[0]).name)
                    continue
                vname, (p, fs, head), roles = hit
                vnames.add(_fold(vname))
                st["points"][vid] = {"id": vid, "what": "video", "name": p.name, "place": str(p), "drive": this_computer.drive_of(p),
                                     "size": fs.st_size, "mtime": int(fs.st_mtime), "head": head, "added": when, "run": "", "was": [],
                                     "role": roles[0], "vname": vname, "vkey": _vkey(vname, fs.st_size, int(fs.st_mtime)),
                                     "repaired": when}
                if roles[1:]:
                    st["points"][vid]["also"] = roles[1:]
                v_back.append(vid)
            for key, name in sorted(talk_names.items()):    # a talking reel's video that nothing above put back or named
                if key not in vnames and name not in v_again:
                    v_again.append(name)
                    t_again.append(name)
        res = dict(none, state=state, photos=len(back), videos=len(v_back), unplaced=unplaced, videos_again=sorted(set(v_again)),
                   talking_again=sorted(set(t_again)))
        res["ok"] = not unplaced and not res["videos_again"]
        if state == "fine" and not back and not v_back:
            words = WORDS["repair_fine"]                    # nothing is written
        else:
            _save(kit, st)                                  # one save
            try:
                before = (hid / PREV).read_bytes()
                if _record(before) is None:                 # the version before could not be read either: the record just
                    _aside(hid, before)                     # written is kept as it (its damaged bytes are kept aside)
                    _keep_prev(hid / POINTS, PREV)
            except OSError:
                pass
            words = WORDS["repair_list"] if state == "rebuilt" else WORDS["repair_prev"] if state == "prev" else ""
            if back or v_back:
                one = len(back) + len(v_back) == 1
                words += WORDS["repair_back"].format(n=_cap(_counted(len(back), len(v_back))), are="is" if one else "are",
                                                     they="it" if one else "they")
        if unplaced:
            one = len(unplaced) == 1
            words += WORDS["repair_rest"].format(n=f"{len(unplaced):,} photo{_s(len(unplaced))}", they="it" if one else "they",
                                                 arent="isn't" if one else "aren't", were="was" if one else "were",
                                                 them="it" if one else "them", their="its" if one else "their",
                                                 go="goes" if one else "go", numbers="number" if one else "numbers")
        if res["videos_again"]:
            k = len(res["videos_again"])
            words += WORDS["repair_videos"].format(n=f"{k:,} video{_s(k)}", isnt="isn't" if k == 1 else "aren't", it="it" if k == 1 else "them")
        res["words"] = words.strip()
    if back or v_back:
        _warm_note(kit, add_ids=back + v_back)              # their small copies are looked at again by the next look
    return res


# ---------------------------------------------------------------- Find my photos, and a rename followed

def _finds(kit):
    d = _read_json(Path(kit) / ".kit" / FINDS)
    d["runs"] = [r for r in d.get("runs") or [] if isinstance(r, dict) and isinstance(r.get("plan"), list)]
    return d


def _log_find(kit, log):
    log["runs"] = log["runs"][-FINDS_KEEP:]
    _write_whole(Path(kit) / ".kit" / FINDS, log)


def _fits(pt, to, need_head):
    """Is the file at `to` the one this point was added as: the recorded size and the recorded first megabyte? A
    point that has no first megabyte written down (it was only in iCloud) fits only a rename the Assistant made
    (need_head False), and only with its own time, which a rename never changes. A cloud placeholder is never
    opened; a link is never taken."""
    try:
        p = Path(to)
        if p.is_symlink() or not p.is_file() or this_computer.cloud_only(p):
            return None
        fs = p.stat()
        if fs.st_size != pt["size"]:
            return None                                     # guard: never a file of another size
        if isinstance(pt.get("head"), str) and pt["head"]:
            if head_hash(p) != pt["head"]:
                return None                                 # guard: never a file whose first megabyte differs
        elif need_head or int(fs.st_mtime) != pt.get("mtime"):
            return None
        return fs
    except OSError:
        return None


def _press_of(run):
    """T11: the mark a press leaves on every line it changes, from its own logged run (a run cut off and finished later
    leaves the same one). None for a rename, and for a run logged by an older version."""
    return {"id": str(run.get("id")), "by": "find", "at": run["at"]} if run.get("by") == "find" and isinstance(run.get("at"), (int, float)) else None


def _apply(st, plan, need_head, press=None):
    """Move each planned point to its new place, when it is still at the old one and the file at the new one fits.
    ours (kit points): a point whose file was saved again before it moved (changed) moves too, still marked as saved
    again, so Use the new versions takes it there: by the Assistant's own rename (need_head False) when nothing is
    left where it was, and by Find my photos only for a step it planned as such ("changed")."""
    n = 0
    for step in plan:
        pt = st["points"].get(step.get("id"))
        if pt is None or not this_computer.same_place(pt["place"], str(step.get("from"))):
            continue
        fs = _fits(pt, step.get("to"), need_head)
        if fs is None:
            if (step.get("changed") or not need_head) and _moved_keeping(pt, step, press):
                n += 1
            continue
        _moved_to(pt, Path(str(step["to"])), fs, press)
        n += 1
    return n


def _moved_keeping(pt, step, press=None):
    """ours (kit points): the point follows its file to `to` but keeps the size, time and first megabyte it was added
    with, so it reads as saved again there (where(): "changed") and is never used silently; Use the new versions takes
    it. Only when nothing is at `from` any more (the file went to `to`), `to` has the point's own name, and it is a real
    file of this computer (never a link, never a cloud placeholder). True when it moved."""
    try:
        to, frm = Path(str(step["to"])), Path(str(step["from"]))
        if to.is_symlink() or not to.is_file() or this_computer.cloud_only(to):
            return False
        if frm.is_symlink() or frm.exists():                # guard: something is still where it was
            return False
        if _fold(to.name) not in {_fold(pt["name"]), _fold(frm.name)}:
            return False                                    # guard: only a file of its own name, never another photo
    except OSError:
        return False
    was = _was(pt, press)
    pt.update(place=str(to), drive=this_computer.drive_of(to), was=was[-WAS_KEEP:])
    pt.pop("cloud", None)
    return True


def _still_to_see(st, step):
    """Is this step of a plan still to take, and the folder it goes to not there to look in right now (its drive
    unplugged)? A plan is never called finished on a file that could not be looked at."""
    pt = st["points"].get(step.get("id"))
    if pt is None or not this_computer.same_place(pt["place"], str(step.get("from"))):
        return False
    try:
        return not Path(str(step.get("to"))).parent.is_dir()
    except OSError:
        return True


def _finish_logged(kit, st):
    """A find or a follow that was written down and cut off before the record was saved is finished now (under the
    lock; the same checks). The caller saves."""
    try:
        log = _finds(kit)
    except OSError:
        return 0
    n = 0
    for run in log["runs"]:
        if run.get("done"):
            continue
        n += _apply(st, run["plan"], run.get("by") == "find", _press_of(run))
        if any(_still_to_see(st, step) for step in run["plan"]):
            continue                    # its drive isn't plugged in right now: the plan stays written down for the next writer
        run["done"] = True
        run["finished_by_a_later_run"] = now_iso()
    if n:
        _save(kit, st)
    if any("finished_by_a_later_run" in r for r in log["runs"]):
        try:
            _log_find(kit, log)
        except OSError:
            pass
    return n


def _counted(p, v):
    return " and ".join(x for x in (f"{p:,} photo{_s(p)}" if p else "", f"{v:,} video{_s(v)}" if v else "") if x)


def find(kit, folder):
    """Find my photos: the folder was moved or renamed. Every finished photo and video under the folder they picked
    is listed (never opened unless its name and size are a missing item's); an item that is not where it was is
    pointed at the file there that has its NAME, its SIZE and its FIRST MEGABYTE, and at nothing else. An item
    that is where it was is not touched; one whose place holds another file now (changed: saved again, or another
    shoot's photo of that name) is pointed at the one that was added when it is there, else left as it is. Nothing
    inside the Assistant's own folders is ever taken (another post kit's copies). The plan is written down first, then
    the record is saved once. Twice changes nothing."""
    kit = Path(kit)
    if not is_pointing(kit):
        return {"ok": False, "found": 0, "already": 0, "not_found": 0, "names_missing": [], "words": WORDS["not_pointing"]}
    try:
        src = Path(folder).expanduser()
        src = src.resolve()
        ok = src.is_dir()
    except (OSError, RuntimeError):
        ok = False
    none = {"ok": False, "found": 0, "already": 0, "not_found": 0, "names_missing": []}
    if not ok:
        return dict(none, words=WORDS["find_no_folder"])
    own = _assistant_places()
    if any(_inside(src, o) for o in own):
        return dict(none, words=WORDS["find_inside"])
    forget_drives()
    index, byname = {}, {}
    shut = []                                                   # D1 (v26 drive safety): folders in there that couldn't be opened
    for rel in posts.walk(src, shut):
        if what_of(rel) is None:
            continue
        p = src / rel
        try:
            if p.is_symlink() or any(_inside(p, o) for o in own):      # guard: never a copy in another post kit
                continue
            index.setdefault((_fold(p.name), p.stat().st_size), []).append(p)
            byname.setdefault(_fold(p.name), []).append(p)      # ours (kit points): a photo saved again, then moved
        except OSError:
            continue
    with _Held(kit):
        st = _for_write(kit)
        _finish_logged(kit, st)
        plan, already, missing, taken, clouds, others = [], 0, [], set(), 0, 0
        found_p = found_v = lost_p = lost_v = resaved = named_p = named_v = 0
        for pt in sorted(st["points"].values(), key=lambda p: (p["what"], p.get("n") or 0, p["name"])):
            w = where(kit, pt)
            if w["state"] == "here":
                already += 1
                continue
            if w["state"] == "cloud":
                clouds += 1                                 # in the cloud where it is: not Find's to move
                continue
            names = {_fold(pt["name"]), _fold(Path(pt["place"]).name)}      # its name when it was added, and the one it has had since a rename was followed
            cands = sorted((c for nm in names for c in index.get((nm, pt["size"]), [])),
                           key=lambda p: (str(p) in taken, -_tail_alike(p, pt["place"]), str(p)))
            hit = next((c for c in cands if _fits(pt, c, True) is not None), None)
            if hit is None and w["state"] == "changed":
                others += 1                                 # it stays as it is: Use the new versions is theirs to press
                continue
            if hit is None and w["state"] == "gone":
                # ours (kit points): saved again and then moved (by hand, or a rename before this was followed). The one
                # file of its name in the folder they picked is pointed at, still marked as saved again: Use the new
                # versions then takes it. Two or more of that name: none is guessed.
                same = [c for nm in names for c in byname.get(nm, []) if str(c) not in taken and not this_computer.cloud_only(c)]
                same = list({str(c): c for c in same}.values())
                if len(same) == 1:
                    taken.add(str(same[0]))
                    plan.append({"id": pt["id"], "from": pt["place"], "to": str(same[0]), "changed": True})
                    named_p += pt["what"] == "photo"        # T11 (v26 drive safety): taken by its name alone: never counted as found
                    named_v += pt["what"] == "video"
                    resaved += 1
                    continue
            if hit is None:
                missing.append(pt)
                lost_p += pt["what"] == "photo"
                lost_v += pt["what"] == "video"
                continue
            taken.add(str(hit))
            plan.append({"id": pt["id"], "from": pt["place"], "to": str(hit)})
            found_p += pt["what"] == "photo"
            found_v += pt["what"] == "video"
        res = {"ok": True, "found": len(plan), "already": already, "not_found": len(missing),
               "names_missing": [p["name"] for p in missing[:5]], "resaved": resaved}  # ours (kit points): resaved
        if not plan:
            res["ok"] = not (missing or others or clouds)
            res["words"] = (WORDS["found_none"] if missing or others else WORDS["found_cloud"].format(
                n=f"{clouds:,} of them", are="is" if clouds == 1 else "are") if clouds else WORDS["found_all_already"])
            res["words"] += _shut_words(shut, src) if missing else ""
            return res
        log = _finds(kit)
        run = {"id": hashlib.sha1(f"{time.time()}|{os.getpid()}".encode()).hexdigest()[:10], "when": now_iso(), "by": "find",
               "folder_name": src.name, "plan": plan, "done": False, "found": len(plan), "not_found": len(missing), "at": time.time()}
        log["runs"].append(run)
        _log_find(kit, log)                                 # the plan first, before the record changes
        _stop_for_tests("find")
        _apply(st, plan, True, _press_of(run))
        _save(kit, st)                                      # one save
        run["done"] = True
        _log_find(kit, log)
        words = WORDS["found"].format(found=_found_words(found_p, found_p + named_p + lost_p, found_v, found_v + named_v + lost_v),
                                      folder=src.name) if found_p or found_v else ""
        if resaved:                                         # T11 (v26 drive safety): the true words
            one = resaved == 1
            what = ("a photo or video" if one else "photos and videos") if named_p and named_v else \
                   ("a photo" if one else "photos") if named_p else ("a video" if one else "videos")
            words = (words + " " + WORDS["found_by_name"].format(
                n=f"{resaved:,} file{_s(resaved)}", folder="it" if words else src.name, has="has" if one else "have", what=what,
                isnt="isn't the file" if one else "aren't the files", them="it" if one else "them",
                theyre=f"it's a different {'photo' if named_p else 'video'}" if one else
                f"they're different {what if not (named_p and named_v) else 'files'}")).strip()
        if missing:
            one = len(missing) == 1
            words += WORDS["found_rest"].format(rest=_counted(lost_p, lost_v) + (" wasn't" if one else " weren't"),
                                                they="it stays" if one else "they stay", they2="it was" if one else "they were")
            words += _shut_words(shut, src)
        res["words"] = words
    try:
        warm(kit, ids=[s["id"] for s in plan])
        if not os.environ.get(NO_JOB_FOR_TESTS):
            start_warm(kit)
    except (Exception, SystemExit):  # noqa: BLE001  (the small copies are made by the next look)
        pass
    return res


def _shut_words(shut, src):
    """D1 (v26 drive safety): the folders under the one they picked that couldn't be opened, so "wasn't there" is never said
    of a place nobody could look in. "" on every ordinary day. Names only, never a path."""
    if not shut:
        return ""
    one, names = len(shut) == 1, [Path(r).name or src.name for r in shut]
    return WORDS["find_shut"].format(n="A folder" if one else f"{len(shut)} folders", it="it" if one else "they",
                                     names=", ".join(names[:3]) + ("…" if len(names) > 3 else ""))


def _found_words(fp, of_p, fv, of_v):
    """"74 of your 76 photos and all 3 videos" (of the ones that were missing)."""
    parts = []
    for n, of, word in ((fp, of_p, "photo"), (fv, of_v, "video")):
        if not of or not n:
            continue
        if n == of:
            parts.append(f"your {word}" if of == 1 else (f"both {word}s" if of == 2 else f"all {of:,} {word}s"))
        else:
            parts.append(f"{n:,} of your {of:,} {word}s")
    return " and ".join(parts)


def _tail_alike(p, old):
    """How many folder names two places share, counted from the file's end (the folder most like the old one)."""
    a, b = list(Path(p).parts[:-1])[::-1], list(Path(str(old)).parts[:-1])[::-1]
    n = 0
    for x, y in zip(a, b):
        if _fold(x) != _fold(y):
            break
        n += 1
    return n


def _stop_for_tests(where_):
    """Only a test sets it: a hard stop right after the plan is written down, as if the computer went off."""
    if os.environ.get("STUDIO_KIT_POINTS_STOP_FOR_TESTS") == where_:
        os._exit(9)


def accept_changed(kit, strict=False):
    """Use the new versions: every item that was saved again under its name where it was (changed) is recorded as
    it is now (its size, time and first megabyte; a photo's size as a picture). Same id, same number, same name in
    the kit; a video gets a new key (its length and stills are another film's). New small copies are made; the
    earlier ones stay where they are.
    `strict` (N23, v26 drive safety; the chat's `accept`, a process of its own): each file's first megabyte is read,
    so one that is another file under the recorded size and time is taken too. A page's press reads them only when the
    look finds nothing saved again: the look that refused the make is usually this same page server's, which remembers
    what it found (_HEAD_OFF), but a server that has started over since does not, and the button must never do nothing."""
    kit = Path(kit)
    if not is_pointing(kit):
        return {"ok": False, "n": 0, "words": WORDS["not_pointing"]}
    forget_drives()
    ids, p_n, v_n = [], 0, 0
    at = time.time()                                        # T11 (v26 drive safety): this press's own mark
    press = {"id": hashlib.sha1(f"{at}|{os.getpid()}|accept".encode()).hexdigest()[:10], "by": "accept", "at": at}
    with _Held(kit):
        st = _for_write(kit)
        _finish_logged(kit, st)
        if not strict and not any(where(kit, pt)["state"] == "changed" for pt in st["points"].values()):
            strict = True                                   # N23: the gate held a file this look can't tell from the one added
        for pt in st["points"].values():
            w = where(kit, pt, strict)
            if w["state"] != "changed":
                continue
            p, _away = place_now(pt)
            try:
                if p is None or this_computer.cloud_only(p) or p.is_symlink() or not p.is_file():
                    continue
                fs = p.stat()
                head = head_hash(p)
            except OSError:
                continue
            vers = [x for x in (pt.get("versions") or []) if isinstance(x, dict)]
            vers.append({"size": pt["size"], "mtime": pt.get("mtime"), "head": pt.get("head"), "until": now_iso()})
            was = _was(pt, press)                           # T11: the whole of what it replaces, so the press can be put back
            was[-1].update({k: pt.get(k) for k in FACTS if k in pt})
            pt["was"] = was[-WAS_KEEP:]
            pt.update(size=fs.st_size, mtime=int(fs.st_mtime), head=head, versions=vers[-WAS_KEEP:])
            if pt["what"] == "photo":
                pt["w"], pt["h"], pt["way"] = _measure(p)
            else:
                # another film under the same name: a key of its own, so its length, stills and small copy are the new
                # one's (the earlier ones stay under the earlier key). Clips name their video, so they keep it.
                vers[-1]["vkey"] = pt.get("vkey")
                pt["vkey"] = _vkey(pt.get("vname") or pt["name"], fs.st_size, int(fs.st_mtime))
            ids.append(pt["id"])
            p_n += pt["what"] == "photo"
            v_n += pt["what"] == "video"
        if ids:
            _save(kit, st)
    if not ids:
        return {"ok": True, "n": 0, "words": WORDS["accepted_none"]}
    _warm_note(kit, add_ids=ids)
    try:
        relist(kit)                                         # a photo's size as a picture may have changed; no number moves
        warm(kit, ids=ids)
    except (Trouble, Exception, SystemExit):  # noqa: BLE001
        pass
    return {"ok": True, "n": len(ids), "words": WORDS["accepted"].format(versions="version" if len(ids) == 1 else "versions", n=_counted(p_n, v_n))}


def _copies_aside(kit, pt, then):
    """T11 (v26 drive safety). `back` is about to make this photo what it was (`then`) before Use the new versions. The
    small copies made of the file that press took are set aside in the kit's hidden folder (never deleted): when the
    photos can't be reached the pages show the NEWEST copy there is, so they would go on showing the other file's.
    A copy's name carries its photo's size and time, and only copies of what is being given up are moved. Best effort."""
    import arrange
    mine = re.compile(r"%04d-([0-9]+)-[0-9a-f]{6}-([0-9]+)-([0-9]+)\.jpg" % pt["n"])
    of = lambda facts: (facts.get("size"), int(facts.get("mtime") or 0))
    d = arrange.previews_dir(kit)
    try:
        have = [(n, m.group(1), (int(m.group(2)), int(m.group(3)) // 10 ** 9), m.group(3)) for n in os.listdir(d) for m in [mine.fullmatch(n)] if m]
    except OSError:
        return
    drop = [n for n, _edge, what, _ns in have if what == of(pt)]
    if of(pt) == of(then):
        # another file under the very same size and second (N23): told apart by the finer time of the one that is there
        # now, and only where a copy with another time (the earlier photo's) stays
        try:
            p, _away = place_now(pt)
            ns = str(p.stat().st_mtime_ns) if p is not None else ""
        except OSError:
            ns = ""
        drop = [n for n, edge, what, t in have if what == of(pt) and t == ns and any(e == edge and w == what and x != ns for _n, e, w, x in have)]
    for n in drop:
        try:
            aside = d.with_name(COPIES_ASIDE)
            aside.mkdir(exist_ok=True)
            to, i = aside / n, 1
            while not this_computer.rename_new(d / n, to):
                i += 1
                to = aside / f"{n[:-4]} ({i}).jpg"
        except OSError:
            pass


def back(kit):
    """T11 (v26 drive safety), `kit_points.py back "<kit>"`: put back the last press of Find my photos or Use the new
    versions, for when the files it took are not theirs to use here. Only the kit's record is written (the version
    before kept): each line that press changed is what it was before it, from what the press left in "was". No file is
    opened, moved or changed; no number moves. The small copies made of the files that press took are set aside in the
    kit's hidden folder, so no page shows them for this kit's photos (_copies_aside). Run again, the press before that one is put back; with none left,
    nothing is written. (A press of an older version left no mark, and is never guessed at.)"""
    kit = Path(kit)
    none = {"ok": True, "n": 0, "by": "", "words": WORDS["back_none"]}
    if not is_pointing(kit):
        return dict(none, ok=False, words=WORDS["not_pointing"])
    forget_drives()
    with _Held(kit):
        st = _for_write(kit)
        _finish_logged(kit, st)

        def marks(pt):
            return [x["press"] for x in pt.get("was") or [] if isinstance(x, dict) and isinstance(x.get("press"), dict)
                    and isinstance(x["press"].get("at"), (int, float)) and x["press"].get("by") in ("find", "accept")]
        every = [m for pt in st["points"].values() for m in marks(pt)]
        if not every:
            return none
        last = max(every, key=lambda m: m["at"])
        ids, p_n, v_n = [], 0, 0
        for pt in st["points"].values():
            i = next((i for i, x in enumerate(pt.get("was") or []) if isinstance(x, dict) and isinstance(x.get("press"), dict)
                      and x["press"].get("id") == last.get("id")), None)
            if i is None:
                continue
            w = pt["was"][i]
            if last["by"] == "find":
                pt.update(place=w["place"], drive=w.get("drive"), mtime=w.get("mtime"))
                if w.get("cloud") is True:
                    pt["cloud"] = True
            else:                                           # where it is stays (it may have been followed since): what it is goes back
                if pt["what"] == "photo":
                    _copies_aside(kit, pt, w)               # before the save: a stop in between only means they are made again
                for k in FACTS:
                    if k in w:
                        pt[k] = w[k]
                    elif k != "mtime":
                        pt.pop(k, None)
                pt["versions"] = [x for x in pt.get("versions") or [] if isinstance(x, dict)][:-1]
                if not pt["versions"]:
                    pt.pop("versions")
            pt["was"] = pt["was"][:i] + pt["was"][i + 1:]
            ids.append(pt["id"])
            p_n += pt["what"] == "photo"
            v_n += pt["what"] == "video"
        _save(kit, st)                                      # one save
    one = len(ids) == 1
    try:
        relist(kit)                                         # a photo's size as a picture may be the earlier one's again; no number moves
    except (Trouble, Exception, SystemExit):  # noqa: BLE001
        pass
    return {"ok": True, "n": len(ids), "by": last["by"],
            "words": WORDS["back_" + last["by"]].format(n=_counted(p_n, v_n), are="is" if one else "are", they="it" if one else "they",
                                                        were="was" if one else "were")}


def _pointing_kits():
    """Every post kit in Your Content that points: [Path]."""
    try:
        h = posts.home()
        content = h / posts.CONTENT_NAME if h is not None else None
        names = sorted(os.listdir(content)) if content is not None else []
    except (OSError, Exception, SystemExit):  # noqa: BLE001
        return []
    out = []
    for n in names:
        d = content / n
        try:
            if n.startswith(".") or d.is_symlink() or not d.is_dir():
                continue
        except OSError:
            continue
        if is_pointing(d):
            out.append(d)
    return out


def _under(place, folder):
    """The part of a place after a folder (forward slashes), "" when they are the same place, None when outside.
    N25 (v26 drive safety): an accented name can be spelled two ways (one letter, or letter + accent), and the kit's record
    and the backup's may not spell a folder the same way: the folders are compared in one spelling. The part after is
    handed back as the place spells it."""
    got = this_computer._under(place, folder)
    if got is not None:
        return got
    key = this_computer.name_key
    p, f = os.path.abspath(str(place)), os.path.abspath(str(folder)).rstrip("/\\")
    if key(p) == p and key(f) == f:
        return None                                         # both in the one spelling already: outside
    if this_computer.WINDOWS:
        p = p.replace("\\", "/")
        f = f.replace("\\", "/")
    pp, fp = p.split("/"), f.split("/")
    a, b = [key(x) for x in pp[:len(fp)]], [key(x) for x in fp]
    if this_computer.WINDOWS:                               # (a PC ignores capitals, as this_computer._under does there)
        a, b = [x.lower() for x in a], [x.lower() for x in b]
    return "/".join(pp[len(fp):]) if a == b else None


def follow(moves, by="rename"):
    """Files (or whole folders) were renamed or moved by the Assistant itself: every post kit that points at one of
    them follows it. moves: [(old place, new place)]. A point moves only when its place is the old one exactly
    (or sits under an old folder) and the file at the new one has the recorded size and first megabyte. Written down first in each
    kit's own log, then that kit's record is saved once; safe twice; a run cut off is finished by the next writer
    of that kit. A kit whose record can't be read right now is NAMED in "unread" and nothing of it is guessed.
    Returns {"kits": {kit folder: how many followed}, "unread": [kit folders], "n": total}."""
    pairs = []
    for m in moves or []:
        a, b = (m.get("from"), m.get("to")) if isinstance(m, dict) else (m[0], m[1])
        if a and b:
            pairs.append((str(a), str(b)))
    out = {"kits": {}, "unread": [], "n": 0}
    if not pairs:
        return out
    forget_drives()
    for kit in _pointing_kits():
        if why_unreadable(kit):
            out["unread"].append(kit.name)
            continue
        try:
            with _Held(kit):
                st = _for_write(kit)
                _finish_logged(kit, st)
                plan = []
                for pt in st["points"].values():
                    now, _away = place_now(pt)          # its drive may be plugged in under another letter or name than when it was added
                    for a, b in pairs:
                        rel = _under(pt["place"], a)
                        if rel is None and now is not None:
                            rel = _under(now, a)
                        if rel is None:
                            continue
                        to = b if rel == "" else str(Path(b).joinpath(*rel.split("/")))
                        if not this_computer.same_place(to, pt["place"]):
                            plan.append({"id": pt["id"], "from": pt["place"], "to": to})
                        break
                if not plan:
                    continue
                log = _finds(kit)
                run = {"id": hashlib.sha1(f"{time.time()}|{os.getpid()}|{kit.name}".encode()).hexdigest()[:10], "when": now_iso(),
                       "by": "follow" if by == "rename" else str(by), "folder_name": "", "plan": plan, "done": False}
                log["runs"].append(run)
                _log_find(kit, log)                         # written down first
                _stop_for_tests("follow")
                n = _apply(st, plan, False)
                if n:
                    _save(kit, st)
                run["done"], run["found"], run["not_found"] = True, n, len(plan) - n
                _log_find(kit, log)
                if n:
                    out["kits"][kit.name] = n
                    out["n"] += n
        except Trouble:
            out["unread"].append(kit.name)
    return out


def pointing_into(folder):
    """The post kits that point at a file under this folder: [{"kit": folder name, "shown", "photos", "videos"}].
    A kit whose record can't be read right now is listed with "unread": True (it may point there: never "no")."""
    out = []
    for kit in _pointing_kits():
        if why_unreadable(kit):
            out.append({"kit": kit.name, "shown": shoot_name(kit), "photos": 0, "videos": 0, "unread": True})
            continue
        p = v = 0
        for pt in load(kit).values():
            now, _away = place_now(pt)
            if _under(pt["place"], folder) is not None or (now is not None and _under(now, folder) is not None):
                p += pt["what"] == "photo"
                v += pt["what"] == "video"
        if p or v:
            out.append({"kit": kit.name, "shown": shoot_name(kit), "photos": p, "videos": v})
    return out


# ---------------------------------------------------------------- the strip a page shows

BANNER_CSS = """
.kp-strip{display:flex;gap:.7rem;align-items:center;flex-wrap:wrap;margin:10px 0;padding:10px 14px;border:1.5px solid #D9603A;
 background:#FBEEE9;color:#16161A;font:500 14px/1.4 "Helvetica Neue",Helvetica,Arial,sans-serif;border-radius:4px}
.kp-strip[hidden]{display:none}
.kp-strip.quiet{border-color:#d8d3cb;background:#F5F3EF;color:#6E6A64}
.kp-strip .kp-say{flex:1 1 16em;min-width:0}
.kp-strip button{font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;padding:9px 12px;border:1px solid #111;background:#fff;color:#111;cursor:pointer;border-radius:0}
.kp-strip button:hover:not(:disabled){background:#111;color:#fff}
.kp-strip button:disabled{opacity:.5;cursor:default}
.kp-strip button.kp-link{border:0;background:none;padding:0;text-decoration:underline;text-underline-offset:3px;font-weight:500}
.kp-strip button.kp-link:hover:not(:disabled){background:none;color:#111}
.kp-strip button[hidden]{display:none}
.kp-strip .kp-went{flex-basis:100%;margin:0;font-size:13px}
.kp-strip .kp-went:empty{display:none}
"""

BANNER_JS = r"""
(function(){
  var el = document.getElementById('kpStrip'); if (!el) return;
  var kit = el.dataset.kit, W = JSON.parse(el.dataset.words), EVERY = __EVERY__;
  var say = el.querySelector('.kp-say'), find = el.querySelector('.kp-find'), small = el.querySelector('.kp-small'),
      acc = el.querySelector('.kp-accept'), went = el.querySelector('.kp-went'), busy = false, last = '', out = null, gone = 0, now = null;
  // what a press did stays in sight until the kit stands differently, or (all is well) for a while
  function clear(){ clearTimeout(gone); if (out) out.textContent = ''; out = null; }
  function draw(s, pressed){
    if (!s || !s.points) { el.hidden = true; return; }
    now = s;
    if (!pressed && last && last !== (s.state || '') + '|' + (s.drive || '')) clear();
    var words = s.words || '', quiet = false;
    if (s.note) words = words ? words + ' ' + s.note : s.note;
    if (s.warm && s.warm.words) {
      if (!words) { words = s.warm.words; quiet = true; }
      else if (s.warm.state === 'waiting') words += ' ' + s.warm.words;
    }
    el.classList.toggle('quiet', quiet || !words);
    say.textContent = words;
    find.hidden = !s.find; small.hidden = !s.find_small; acc.hidden = !s.accept;
    el.hidden = !words && !went.textContent;   // (what a press did stays in sight)
    var mark = (s.state || '') + '|' + (s.drive || '');
    if (last && last !== mark) { try { document.dispatchEvent(new CustomEvent('kit-points', {detail: s})); } catch (e) {} }
    last = mark; window.kit_points_now = s;
  }
  async function ask(){
    if (busy) return;
    try { var r = await fetch('/box-status?points=' + encodeURIComponent(kit), {cache: 'no-store'}); draw((await r.json()).pts); } catch (e) {}
  }
  async function press(what, slot){
    if (busy) return; busy = true; clear(); out = slot || went;
    [find, small, acc].forEach(function(x){ x.disabled = true; }); out.textContent = what === 'find' ? W.find_wait : '';
    var j = null;
    try { j = await (await fetch('/box-open', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({what: what, kit: kit})})).json(); } catch (e) {}
    busy = false; [find, small, acc].forEach(function(x){ x.disabled = false; });
    if (out) out.textContent = (j && j.cancelled) ? '' : ((j && j.words) || W.didnt);
    if (j && j.pts) draw(j.pts, true); else ask();
    gone = setTimeout(function(){ if (now && !now.words) { clear(); draw(now); } }, __SHOWN__);
    try { document.dispatchEvent(new CustomEvent('kit-points-found', {detail: j})); } catch (e) {}
    return j;
  }
  find.onclick = small.onclick = function(){ press('find'); }; acc.onclick = function(){ press('accept'); };
  window.kit_points_find = function(slot){ if (!slot) el.hidden = false; return press('find', slot); };
  try { draw(JSON.parse(el.dataset.now)); } catch (e) {}
  setInterval(ask, EVERY);
})();
"""


def banner_tag(kit):
    """The strip for under a page's top bar: status()'s line with its button beside it, and what a press did in the
    slot beside the button pressed. Self-contained (its own style and script; ids and classes start with "kp").
    "" for a kit that does not point. Never a path."""
    kit = Path(kit)
    try:
        s = status(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        s = None
    if s is None:
        return ""
    words = {k: WORDS[k] for k in ("find", "find_small", "accept", "didnt", "find_wait")}
    def attr(o):
        return html.escape(json.dumps(o, ensure_ascii=True), quote=True)
    return ("<style>" + BANNER_CSS + "</style>"
            f"<div class='kp-strip' id='kpStrip' role='status' data-kit='{html.escape(kit.name, quote=True)}' data-words='{attr(words)}' "
            f"data-now='{attr(s)}' hidden><span class='kp-say'></span>"
            f"<button type='button' class='kp-find' hidden>{html.escape(WORDS['find'])}</button>"
            f"<button type='button' class='kp-accept' hidden>{html.escape(WORDS['accept'])}</button>"
            f"<button type='button' class='kp-link kp-small' hidden>{html.escape(WORDS['find_small'])}</button>"
            "<p class='kp-went'></p></div>"
            "<script>" + BANNER_JS.replace("__EVERY__", str(POLL_MS)).replace("__SHOWN__", str(SHOWN_MS)) + "</script>")


# ---------------------------------------------------------------- the routes (they ride new_kit_box's paths)

def status_for_route(kit_name):
    """GET /box-status?points=<kit folder>: {"ok", "pts": status or None}."""
    import arrange
    kit = arrange.kit_by_name(kit_name)
    if kit is None:
        return 404, {"ok": False}
    return 200, {"ok": True, "pts": status(kit)}


def press_from_page(body, picking):
    """POST /box-open {"what": "find" | "accept", "kit": <kit folder>}. `picking`: the server's one lock for the
    computer's own windows. (code, answer); never a path in the answer."""
    import arrange
    if set(body) != {"what", "kit"} or body.get("what") not in ("find", "accept"):
        return 400, {"ok": False, "words": arrange.NOT_UNDERSTOOD}
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return 200, {"ok": False, "words": arrange.CANT_FIND}
    if not is_pointing(kit):
        return 200, {"ok": False, "words": WORDS["not_pointing"]}
    try:
        if body["what"] == "accept":
            res = accept_changed(kit)
        else:
            if not picking.acquire(blocking=False):
                return 200, {"ok": False, "words": WORDS["find_busy"]}
            try:
                got, why = this_computer.pick_folder(WORDS["find_prompt"])
            finally:
                picking.release()
            if not got:
                if why == "cancelled":
                    return 200, {"ok": False, "cancelled": True, "words": ""}
                return 200, {"ok": False, "words": WORDS["find_no_window"]}
            res = find(kit, got)
    except Trouble as t:
        return 200, {"ok": False, "words": str(t)}
    _STATUS.pop(str(kit), None)
    return 200, {"ok": bool(res.get("ok")), "words": res.get("words") or "", "pts": status(kit),
                 "found": res.get("found", 0), "not_found": res.get("not_found", 0)}


# ---------------------------------------------------------------- the chat's side

def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError, ValueError):
        pass


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, hlp in (("status", "how the kit stands"), ("check", "can every photo and video be used right now"),
                      ("accept", "use the new versions of photos saved again")):
        sp = sub.add_parser(name, help=hlp)
        sp.add_argument("kit")
    wh = sub.add_parser("where", help="where photo N is right now")
    wh.add_argument("kit")
    wh.add_argument("n", type=int)
    fd = sub.add_parser("find", help="Find my photos: point at the files in this folder that match by name, size and first megabyte")
    fd.add_argument("kit")
    fd.add_argument("folder")
    sub.add_parser("repair", help="put back a record that can't be read: from its earlier copy, or rebuilt from the numbered list"
                   ).add_argument("kit")
    sub.add_parser("back", help="put back the last press of Find my photos or Use the new versions (only the kit's record; no file is touched)"
                   ).add_argument("kit")
    wm = sub.add_parser("warm", help="make the small copies that are still to make")
    wm.add_argument("kit")
    wm.add_argument("--background", action="store_true")
    a = ap.parse_args()
    K = _kit()
    kit = Path(a.kit) if (Path(a.kit) / ".kit").is_dir() else K.find_kit(a.kit)
    if not is_pointing(kit):
        say("This post kit keeps its photos itself (copies, or one folder of its own); it does not point.")
        return 0
    try:
        if a.cmd == "warm":
            if a.background:
                return _warm_job(kit)
            out = warm(kit)
            say(f"Small copies: {out['photos']} photos and {out['videos']} videos ready" + (f"; {len(out['waiting'])} still waiting." if out["waiting"] else "."))
            return 0
        if a.cmd == "find":
            res = find(kit, a.folder)
            say(res["words"])
            if res.get("names_missing"):
                say("Not there: " + ", ".join(res["names_missing"]) + ("…" if res["not_found"] > 5 else ""))
            return 0 if res["ok"] else 1
        if a.cmd == "accept":
            res = accept_changed(kit, strict=True)
            say(res["words"])
            return 0
        if a.cmd == "back":                                 # T11 (v26 drive safety)
            res = back(kit)
            say(res["words"])
            return 0 if res["ok"] else 1
        if a.cmd == "repair":                               # T43 (v26 drive safety)
            res = repair(kit)
            say(res["words"])
            if res["unplaced"]:
                say("Not put back: " + ", ".join(f"photo {x['n']} ({x['name']})" for x in res["unplaced"][:10])
                    + ("…" if len(res["unplaced"]) > 10 else ""))
            if res["videos_again"]:
                say("Videos to add again: " + ", ".join(res["videos_again"][:10]) + ("…" if len(res["videos_again"]) > 10 else ""))
            if res["talking_again"]:
                say("Choose on the talking reel page, not in the box: " + ", ".join(res["talking_again"][:10]))
            return 0 if res["ok"] else 1
        if a.cmd == "where":
            pt = _by_number(kit).get(a.n)
            if pt is None:
                say(f"STOP: no photo {a.n} in this post kit.")
                return 2
            w = where(kit, pt)
            say(f"Photo {a.n} ({pt['name']}): {w['state']}" + (f", on {w['drive']}" if w["drive"] else "")
                + (f". File: {w['path']}" if w["path"] is not None else f". Recorded place: {pt['place']}"))
            return 0
        ph, vi = count(kit)
        why = why_unreadable(kit)
        try:
            note = fell_back_line(kit, "chat")              # N24 (v26 drive safety): said once
        except (Exception, SystemExit):  # noqa: BLE001
            note = ""
        if why:
            say("STOP: " + why)
            if note:
                say(note)
            return 1
        c = check(kit, strict=a.cmd == "check")             # (N23: `status` only looks; `check` is the gate, and reads)
        say(f"{shoot_name(kit)}: {ph} photo{_s(ph)} and {vi} video{_s(vi)}, used where they are (nothing is copied).")
        say("Every one can be used right now." if c["ok"] else c["words"])
        if note:
            say(note)
        return 0 if c["ok"] or a.cmd == "status" else 1
    except Trouble as t:
        say("STOP: " + str(t))
        return 1


if __name__ == "__main__":
    sys.exit(main())
