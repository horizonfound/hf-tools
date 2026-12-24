#!/usr/bin/env python3
"""The home for social media content, and the drop box that feeds it.

The Studio makes one folder for them (asked once at setup, remembered in the Studio File):

    The Studio/
      Drop a shoot here/      empty, waiting. Drag any folder of finished photos in.
      Your Content/           one folder per shoot, dated and named, each a post kit

A drop can be anything: one tidy shoot, three shoots in one folder, a year of chaos.
`look` reads the photos' capture times (nothing is opened by Claude), splits them into
groups by day and by the gaps between photos, pulls a few previews per group and draws one
contact sheet, and prints what it sees in plain words with the one question to ask.
`sort` then copies the photos into Your Content under proper names: each group its own shoot,
or everything as one, or just one of them. Copied and checked (a hash of every file, like the
backup), never moved, never deleted: what they dropped stays in the drop box exactly as dropped, so a
folder moved in by accident (Finder moves within one drive) can be dragged straight back. Log first; safe to run twice; a cut-off sort is finished
by the next run. Anything that is not a finished photo (RAW files, videos, catalogs,
undated screenshots) is left in the drop box and named in the summary, unless told where
it goes.

    python3 posts.py places                         where the home could go, to pick from
    python3 posts.py setup --where "/Volumes/Big Kahuna"      makes The Studio there and remembers it
    python3 posts.py setup --home "/Users/me/Pictures/The Studio"   an exact spot instead
    python3 posts.py show                           where things are, what's waiting, what's in Content
    python3 posts.py look [--gap 120]               read the drop box; the summary, the question, the sheet
    python3 posts.py sort --separate [g01=Beach g02+g03=Wedding]    one shoot per group (merge with +);
                                                     groups not named get a date name
    python3 posts.py sort --one "Spring favorites"  everything as one shoot
    python3 posts.py sort --only g01=Beach           just that one; the rest stay in the drop box
         --undated g01 | own "<name>" | leave        where photos with no date go (default: leave)
         --dry-run                                   the plan only
    python3 posts.py list                           the shoots in Content, newest first

Records: <home>/.studio/drop/ (look.json, previews, sheet.png) and <home>/.studio/drop-log.json;
each shoot folder carries .kit/kit.json. Exit: 0 done, 1 problem, 2 nothing to do or no home,
6 a name clash (nothing copied).
"""
import argparse
import errno
import json
import os
import re
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import exif_read  # noqa: E402
import groups as groups_mod  # noqa: E402
import sheet  # noqa: E402
import brand  # noqa: E402
import studio_file  # noqa: E402
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import pictures  # noqa: E402  (every small picture, on a Mac or a PC)
import record_file  # noqa: E402  (a record saved whole, its version before kept; "can't read it" is never "nothing there")
this_computer.utf8_output()

DROP_NAME = "Drop a shoot here"
CONTENT_NAME = "Your Content"   # capital C (Dustin, Nov 5)
# Earlier names; a folder still carrying one is renamed once, in place, the first time the Assistant looks
# ("Content" until Oct 30, "Your content" until Nov 5). Nothing is copied or deleted.
OLD_CONTENT_NAMES = ("Your content", "Content")
HOME_NAME = "The Assistant"  # Nov 5. A folder already made as "The Studio" stays as it is (its path is in the Studio File).
# Only finished photos are ever copied: JPEGs, and HEIC/PNG/WebP for phone photos and screenshots.
# Everything heavy or unfinished (RAW, TIFF, Photoshop, video) stays in the drop box and is named, never copied (Dustin, Oct 30).
PHOTO = {".jpg", ".jpeg", ".heic", ".png", ".webp"}
WORKING = {".tif": "TIFF", ".tiff": "TIFF", ".psd": "Photoshop file", ".psb": "Photoshop file", ".ai": "Illustrator file",
           ".lrcat": "Lightroom catalog", ".lrdata": "Lightroom catalog", ".xmp": "edit sidecar"}
RAW = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw"}
VIDEO = {".mp4", ".mov", ".m4v", ".avi"}
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
LIBRARY_SUFFIX = {".lrcat", ".lrdata", ".lrcat-data", ".photoslibrary", ".cocatalog", ".cocatalogdb"}


# Ours, every one a draft for Dustin and Nicole (the drive-safety fixes, Dec 23): said only when something is wrong.
OUR_WORDS = {
    "log_unread": ("STOP: the Assistant's list of what it has copied out of the drop box can't be read right now, so "
                   "nothing was copied and nothing was changed. Try again in a moment. (The list is {file}.)"),
    "log_prev": ("(The list of what was copied out of the drop box could not be read, so the copy of it kept from "
                 "just before was used.)"),
    # a sort that was cut off, finished later with the photos no longer in the drop box: its copies have nothing to
    # be checked against. {n} of {of}; {names} is the copies by post kit; never "Every copy was checked".
    "unchecked": ("{n} of the {of} copies from the sort that was cut off could not be checked. The photos they were "
                  "copied from are not in the drop box any more, so there is nothing to check them against, and the "
                  "sort stopped before it had noted them as checked. They may not be whole: {names}. Open each one and "
                  "look before you rely on it, or put those photos back in the drop box, look again, and sort them "
                  "under another name."),
    "unchecked_also": "Also: {problem}",
    # the list of folders whose copying into the drop box stopped part way (only so the next try carries on there)
    "brings_unread": ("(The list of copies that stopped part way can't be read, so this folder starts afresh in the drop "
                      "box. If part of it was copied in before, that part is there too, in another folder.)"),
    "sources_gone": " The photos it was copied from are not all in the drop box any more.",
    # "clear it out whenever you like" is said only when everything in the drop box has a checked copy. When
    # something there has none, the line ends with what that is instead, and never says clear it.
    # a folder that will not open (no permission, a drive in trouble): what is in it is not known, so it was not copied
    "shut": ("folder that couldn't be opened", "folders that couldn't be opened"),
    "shut_look": ("{n} in there couldn't be opened, so nothing in {it} was looked at and nothing in {it} will be copied: {names}. "
                  "Check that {it} can be opened in {app}, then look again."),
    # one sort at a time: another one is copying out of the drop box at this moment
    "sorting": "STOP: photos are being copied out of the drop box right now. Nothing was changed. Try again in a moment.",
    # D4: the drive looks like a memory card (studio_file.card_line says which, and why); the chat's way on
    "card_ask": (" Nothing was made. Ask them. Only if they say it is their own drive: studio_file.py set --mine "
                 "\"{drive}\", then run this again."),
    "only_here": " Still only in the drop box: {things}. Keep {those}.",
    "still_here_keep": (" What you dropped is still in the drop box, exactly as you dropped it: put it back where it "
                        "came from if you moved it in by accident."),
    "look_sorted_all": "Every photo in the drop box that can be sorted has already been copied into {content}{kits}. Nothing new to sort.",
    "photo_never": ("photo that hasn't been copied", "photos that haven't been copied"),
    "photo_changed": ("photo whose copy is gone or has changed since it was made", "photos whose copies are gone or have changed since they were made"),
    # Your Content is gone from inside the Assistant folder, and the Assistant's own records name post kits that were in it
    "content_gone": ("Your post kits folder, {content}, isn't where it was inside {home}. If you renamed or moved it, put "
                     "it back, or tell the Assistant where it is."),
    # a sort that was cut off is finished, and the post kit it was making has a record that can't be read right now
    "kit_unread": ("(The record of the post kit \"{kit}\" can't be read right now, so it was left exactly as it is. Its "
                   "photos are in.)"),
    # D13: a hidden ".IMG_1.jpg.icloud" stand-in (an older Mac's iCloud) is a photo whose picture is not here
    "icloud_photo": ("photo that is only in iCloud", "photos that are only in iCloud"),
    "icloud_left": "iCloud-only photo",          # what a bring left where it was: "2 iCloud-only photos"
    "icloud_file": ("file that is only in iCloud", "files that are only in iCloud"),
    "icloud_look": ("{n} {are} only in iCloud, not on this computer, so {they} can't be copied yet. Download {them} in "
                    "{app} first, then look again."),
    # why a copy could not be made (could_not): the file could not be fetched, or a file in the way is locked
    "why_icloud": "it is only in iCloud, and it couldn't be fetched to this computer just now",
    "why_locked": "a file with that name there is locked, so it can't be changed",
    # T16: an Assistant folder from before is on a plugged-in drive and none is on file: the chat's question
    "found_ask": ("There is already {found}. Nothing was made. Ask them: use that one, or make a new one? Use it: "
                  "studio_file.py adopt --home \"{home}\", then run this again. A new one, only if they say so: "
                  "posts.py setup --where \"<drive or folder>\" --another"),
    # the folder on file isn't there, and one is on a drive that is plugged in (the review of Dec 24)
    "home_elsewhere": (" There is {found}. If that is the same drive under another name, ask them, and on their yes: "
                       "posts.py setup --home \"{home}\" (nothing is moved or copied)."),
    # a folder is at the path on file, on another drive than the one they picked it on, and that one is not plugged in.
    # {found} is the name of the drive that has the place now; the second line is the chat's way on
    "home_other": ("Your Assistant folder isn't there right now. It is on a drive called {drive} that isn't plugged in. "
                   "The folder I can see in its place is on another drive ({found}), so nothing was changed. "
                   "Plug in the drive your post kits are on, then try again. If you want to use the folder on this drive "
                   "from now on instead, tell the Assistant."),
    "home_other_ask": " On their yes to the folder on this drive: posts.py setup --home \"{home}\" (nothing is moved or copied).",
    "library": {".photoslibrary": ("Photos library", "Photos libraries"), ".lrcat": ("Lightroom catalog", "Lightroom catalogs"),
                ".lrdata": ("Lightroom catalog", "Lightroom catalogs"), ".lrcat-data": ("Lightroom catalog", "Lightroom catalogs"),
                ".cocatalog": ("Capture One catalog", "Capture One catalogs"), ".cocatalogdb": ("Capture One catalog", "Capture One catalogs")},
}


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        # A PC only (as kit.py's say): Windows reports a reader that has gone away as "invalid argument" (EINVAL),
        # not as a broken pipe, and the work goes on, as it does on a Mac. A Mac raises anything else, as before.
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):   # unproven on a real PC
            raise


# ---------- the home ----------

def rename_exact(h, old, new):
    """Rename h/old to h/new when the two may differ only in capital letters. Most drives ignore case, so
    "is it there" means the exact name is in the folder's listing, never exists() (which says yes to either
    spelling; the same trap the shoot renamer fell into on Oct 28). A plain rename changes the case on a Mac's
    drives; if the listing still shows the old spelling, go through a spare name."""
    def names():
        return set(os.listdir(h))
    if new in names() or old not in names():
        return new in names()
    try:
        (h / old).rename(h / new)
    except OSError:
        pass
    if new not in names() and old in names():
        spare = h / (new + ".renaming")
        if spare.name not in names():
            (h / old).rename(spare)
            try:
                spare.rename(h / new)
            except OSError:
                spare.rename(h / old)       # never left under the spare name (a PC refuses while a window has it open)
                raise
    return new in names()


_LOOK_ONLY = False


def look_only():
    """From here on this program only looks (`bring_older.py look`, `bring_older_designs.py look`): the Studio File is
    read with no side effect (studio_file.peek: an older one is never brought up to date by a look), and home() never
    renames a content folder still called by an earlier name; CONTENT_NAME is then the name that folder has today, so
    everything else in this program finds it there."""
    global _LOOK_ONLY
    _LOOK_ONLY = True
    studio_file.load = studio_file.peek


def home(look=False):
    """The Assistant's folder, from the Studio File. None if never set up. A content folder still carrying an
    earlier name ("Content", "Your content") is renamed to "Your Content" here, once: a rename on the same
    drive, nothing copied or deleted. A drive that came back under another name is followed (studio_file.home_today);
    the new path is saved only by a step that writes (need_home). look=True (or look_only() before): only a look, nothing is renamed or saved."""
    global CONTENT_NAME
    look = look or _LOOK_ONLY
    sf = studio_file.peek() if look else studio_file.load()
    if not sf.get("posts", {}).get("home"):
        return None
    h = studio_file.home_today(sf)              # the path on file; or, its drive plugged in under another name today, there
    if look:
        if _LOOK_ONLY:
            try:
                there = os.listdir(h)
                CONTENT_NAME = next((n for n in (CONTENT_NAME, *OLD_CONTENT_NAMES) if n in there and (h / n).is_dir()), CONTENT_NAME)
            except OSError:
                pass
        return h
    try:
        if h.is_dir() and CONTENT_NAME not in os.listdir(h):
            for old in OLD_CONTENT_NAMES:
                if old in os.listdir(h) and (h / old).is_dir():
                    rename_exact(h, old, CONTENT_NAME)
                    break
    except OSError:
        pass
    return h


def current_dst(dst):
    """A place written in an older log ("Your content/Beach/Photos/a.jpg"), under today's folder name."""
    for old in OLD_CONTENT_NAMES:
        if dst.startswith(old + "/"):
            return CONTENT_NAME + dst[len(old):]
    return dst


def places():
    """Where the home could go: the session drive first, then other drives, then Pictures."""
    sf = studio_file.load()
    out, seen = [], set()
    sess = sf.get("drives", {}).get("session")
    if sess and Path(sess).is_dir():
        out.append({"path": sess, "name": Path(sess).name or drive_shown(sess), "why": "the drive your photos are on",
                    "recommended": True})
        seen.add(sess)
    for d in studio_file.drives():
        if d["path"] not in seen:
            out.append({"path": d["path"], "name": d["name"], "why": f"{d['free_gb']} GB free", "recommended": False})
            seen.add(d["path"])
    pics = this_computer.known_folder("Pictures")
    if pics.is_dir():
        out.append({"path": str(pics), "name": "Pictures", "why": f"on this {this_computer.COMPUTER}", "recommended": not out})
    if out and not any(o["recommended"] for o in out):
        out[0]["recommended"] = True
    return out


def drive_shown(path):
    """How to name the top of a drive, which has no folder name of its own: on a PC "E:\\" is "Big Kahuna (E:)",
    as `studio_file.py drives` says it. (A Mac's drives always have a name in their path, so this is not asked
    there.) The path itself when no drive matches."""
    for v in this_computer.volumes():
        if this_computer.same_place(v["path"], path):
            return v["shown"]
    return str(path)


def hide(p):
    this_computer.hide(p)


def named_place(where):
    """A drive or place given by its NAME ("G PAPA", "Pictures") is the same as its path. `posts.py places`
    lists them by name, so a name has to work here too (Nicole's first run, Nov 5: --where "G PAPA" was
    refused because only /Volumes/G PAPA is a folder). A blank name is never a place: it stops, rather than
    making the folder wherever Claude happens to be working (an empty path is "here" to Python)."""
    if not str(where or "").strip():
        raise SystemExit(f"STOP: say which drive or folder \"{HOME_NAME}\" should go on. Nothing made.")
    p = this_computer.drive_root(where).expanduser()   # a bare "E:" means the top of drive E
    if p.is_dir():
        return p
    want = str(where).strip().strip("/\\" if this_computer.WINDOWS else "/").lower()
    for o in places():
        if o["name"].lower() == want:
            return Path(o["path"])
    if not this_computer.WINDOWS:
        # A Mac, exactly as before: a drive's name, or its name and then a folder on it ("Big Kahuna/Social").
        vol = Path("/Volumes") / str(where).strip().strip("/")  # pc-ok: never reached on a PC (the branch above)
        return vol if vol.is_dir() else p
    # Unproven on a real PC. A drive's name ("Big Kahuna", "E:", "Big Kahuna (E:)"), or its name and then a
    # folder on it ("Big Kahuna\Social", "Big Kahuna/Social"). Anything else is handed back as it was given,
    # and setup stops on it in plain words.
    vol = this_computer.volume_by_name(where)
    if vol:
        return Path(vol["path"])
    first, _, rest = str(where).strip().replace("/", "\\").partition("\\")
    vol = this_computer.volume_by_name(first) if rest.strip("\\") else None
    if vol:
        inside = Path(vol["path"]) / rest.strip("\\")
        if inside.is_dir():
            return inside
    return p


def settings_unread():
    """T20: is the Studio File there and not to be read right now? Then "no Assistant folder on file" means nothing,
    and nothing may be made in its place."""
    studio_file.peek()
    return studio_file.cant_read()


def found_before(h):
    """T16: with no Assistant folder on file, one from before that is on a plugged-in drive, when `h` (where one is
    about to be made) is not that very folder: its row from studio_file.find_existing, else None. A look."""
    if (studio_file.peek().get("posts") or {}).get("home"):
        return None
    if os.environ.get("STUDIO_HOME") and not os.environ.get("STUDIO_DRIVES_FOR_TESTS"):
        return None                              # a test that did not say which drives there are: the real ones are never asked
    try:
        rows = [f for f in studio_file.find_existing() if f.get("home")]
    except Exception:  # noqa: BLE001  (a drive that will not answer is no reason to stop a first-timer)
        return None
    for f in rows:
        try:
            if this_computer.same_place(f["home"], h) or os.path.samefile(f["home"], h):
                return None                      # the folder on file from now on is that one: no second one is made
        except OSError:
            continue
    return rows[0] if rows else None


def found_ask(row):
    return OUR_WORDS["found_ask"].format(found=row["words"], home=row["home"])


def setup(where=None, home_path=None, another=False):
    if settings_unread():
        raise SystemExit("STOP: " + studio_file.CANT_READ)
    h = Path(home_path) if home_path else named_place(where) / HOME_NAME
    if not h.parent.is_dir():
        raise SystemExit(f"STOP: {h.parent} isn't a folder I can see. Nothing made.")
    card = studio_file.is_card(h)                # D4: the top of that drive is a memory card's (a camera folder near by is not)
    if card is not None:                         # it may be their own drive with a card's folder dragged onto it (T5): say why, and the way on
        raise SystemExit("STOP: " + studio_file.card_line(card) + OUR_WORDS["card_ask"].format(drive=card))
    row = None if another else found_before(h)
    if row:
        raise SystemExit("STOP: " + found_ask(row))
    for sub in (h, h / DROP_NAME, h / CONTENT_NAME, h / ".studio"):
        sub.mkdir(parents=True, exist_ok=True)
    hide(h / ".studio")
    sf = studio_file.load()
    sf["posts"] = {"home": str(h), "made": datetime.now().isoformat(timespec="seconds")}
    studio_file.keep_home_facts(sf, chosen=True)  # which drive that is, so it is found again under another name
    studio_file.save(sf)
    return h


def _home_word():
    """(v36 fix round) "Assistant" for "The Assistant", so a line reads "the Assistant folder", never "the The"."""
    return HOME_NAME[4:] if HOME_NAME.startswith("The ") else HOME_NAME


def content_gone(h):
    """Is Your Content missing from an Assistant folder that had post kits in it? The plain line to say, else None.
    Someone who renames or moves that folder by hand still has every post kit, and a new empty one made in its place
    (as before Dec 23) made them all look gone, and the same shoot picked again made a second post kit.
    Only ever said on the Assistant's own word that post kits were in THIS folder: the logs kept inside it (the
    drop box's, + A new shoot's, the box's), or a piece in the posting queue whose post kit was in it. With no such
    record the folder is made, as it always was for a first-timer."""
    try:
        there = os.listdir(h)
    except OSError:
        return None                              # it can't be looked at: nothing to say (what follows says so itself)
    if any(this_computer.name_key(n) in (CONTENT_NAME, *OLD_CONTENT_NAMES) for n in there) or (h / CONTENT_NAME).is_dir():
        return None                              # (the second half: the same name in other capitals, on a drive that takes them for one)
    if not kits_on_record(h):
        return None
    return OUR_WORDS["content_gone"].format(content=CONTENT_NAME, home=h.name)


def kits_on_record(h):
    """Do the Assistant's own records name a post kit that was inside this very Assistant folder? Reads only; a
    record that can't be read says nothing."""
    def rows(p, key):
        try:
            d, _ = record_file.read(p, missing={})
        except record_file.Unreadable:
            return []
        got = d.get(key)
        return [x for x in got if isinstance(x, dict)] if isinstance(got, list) else []

    for name in (log_path(h).name, "new-shoots.json", "box-adds.json"):
        for run in rows(h / ".studio" / name, "runs"):
            if run.get("status") in (None, "copying"):
                continue                         # stopped before it was finished: no proof that a post kit was made
            if isinstance(run.get("kit"), str) and run["kit"]:
                return True
            if any(isinstance(s, dict) and s.get("folder") for s in run.get("shoots") or []):
                return True
    for x in rows(studio_file.HOME / "posting.json", "pieces"):
        if not isinstance(x.get("kit"), str) or not x["kit"]:
            continue
        inside = Path(x["kit"]).parent
        if this_computer.name_key(inside.name) not in (CONTENT_NAME, *OLD_CONTENT_NAMES):
            continue
        try:
            if os.path.samefile(inside.parent, h):
                return True
        except OSError:
            continue                             # a post kit in another Assistant folder, not there now
    return False


def elsewhere_words():
    """The Assistant folder on file isn't there: is one on a drive that is plugged in (their drive under another name,
    with no note of which drive it was)? The line that says so and the way back, or "". A look."""
    if os.environ.get("STUDIO_HOME") and not os.environ.get("STUDIO_DRIVES_FOR_TESTS"):
        return ""                                # a test that did not say which drives there are
    try:
        row = next((f for f in studio_file.find_existing() if f.get("home")), None)
    except Exception:  # noqa: BLE001
        return ""
    return OUR_WORDS["home_elsewhere"].format(found=row["words"], home=row["home"]) if row else ""


def home_other():
    """Is the folder at the Assistant folder's path another drive's, with the drive they picked it on not plugged in
    (studio_file.home_on_other_drive)? The plain line for a step that would write there, else None. A look."""
    sf = studio_file.peek()
    note = studio_file.home_on_other_drive(sf)
    if not note:
        return None
    row, _ = this_computer._volume_at(sf["posts"]["home"])
    return OUR_WORDS["home_other"].format(drive=note.get("shown") or note.get("name"), found=(row or {}).get("shown") or "another one")


def need_home():
    h = home()
    if not h and studio_file.cant_read():
        say("STOP: " + studio_file.CANT_READ)
        sys.exit(2)
    if not h:
        say(f"STOP: the {_home_word()} folder isn't set up yet. Run setup first (needs setup).")
        sys.exit(2)
    if not h.is_dir():
        say(f"STOP: the {_home_word()} folder should be at {h} but it isn't there. Is the drive plugged in?" + elsewhere_words())
        sys.exit(2)
    other = home_other()
    if other:
        say("STOP: " + other + OUR_WORDS["home_other_ask"].format(home=h))
        sys.exit(2)
    studio_file.learn_home_facts()               # its drive's note, once; and its path, when the drive has another name today
    gone = content_gone(h)
    if gone:
        say("STOP: " + gone)
        sys.exit(2)
    for sub in (h / DROP_NAME, h / CONTENT_NAME, h / ".studio"):
        sub.mkdir(parents=True, exist_ok=True)
    return h


# ---------- the look ----------

def _shut_into(top, shut):
    """What os.walk is to do about a folder it can't open: its place under `top` ("" for `top` itself) goes in `shut`.
    None when nobody asked (a folder that can't be opened is then passed over, as os.walk does by itself)."""
    if shut is None:
        return None

    def note(ex):
        rel = rel_or_none(getattr(ex, "filename", None), top)
        if rel is not None and rel not in shut:
            shut.append(rel)
    return note


def rel_or_none(path, top):
    try:
        rel = Path(path).relative_to(top).as_posix()
    except (TypeError, ValueError):
        return None
    return "" if rel == "." else rel


def walk(top, shut=None):
    """Every file under the drop box, with its path relative to it. Hidden files and libraries skipped.
    `shut`: a list that is given every folder that couldn't be opened, so nobody says "everything" over it."""
    out = []
    for root, dirs, files in os.walk(top, onerror=_shut_into(top, shut)):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and Path(d).suffix.lower() not in LIBRARY_SUFFIX)
        for f in sorted(files):
            if f.startswith(".") or f in SKIP_NAMES or f.endswith(".studio-partial"):   # a copy of ours, not yet finished
                continue
            p = Path(root) / f
            out.append(p.relative_to(top).as_posix())
    return out


def only_in_icloud(top):
    """The files under a folder that are only in iCloud, as an older Mac leaves them: a hidden ".IMG_1.jpg.icloud"
    stand-in and no IMG_1.jpg (D13). Their real names, relative to the folder. A file the Mac of today only marks as
    kept in iCloud is not one of these: it is there, and reading it fetches it."""
    out = []
    for root, dirs, files in os.walk(top):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and Path(d).suffix.lower() not in LIBRARY_SUFFIX)
        here = set(files)
        for f in sorted(files):
            if f.startswith(".") and f.endswith(".icloud") and len(f) > 8 and f[1:-7] not in here:
                out.append((Path(root) / f[1:-7]).relative_to(top).as_posix())
    return out


def icloud_words(n):
    """ "3 photos are only in iCloud, ..." for a look; "" for none."""
    one = n == 1
    return OUR_WORDS["icloud_look"].format(n=plural(n, "photo"), are="is" if one else "are", they="it" if one else "they",
                                           them="it" if one else "them", app=this_computer.FILES_APP) if n else ""


def shut_words(shut):
    """The folders of a look that couldn't be opened, in plain words; "" for none."""
    if not shut:
        return ""
    names = [f'"{s.split("/")[-1]}"' if s else f'"{DROP_NAME}"' for s in shut]
    return OUR_WORDS["shut_look"].format(n="A folder" if len(shut) == 1 else f"{len(shut)} folders", it="it" if len(shut) == 1 else "them",
                                         names=", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else ""),
                                         app=this_computer.FILES_APP)


def kind(rel):
    ext = Path(rel).suffix.lower()
    if ext in PHOTO:
        return "photo"
    if ext in RAW:
        return "raw"
    if ext in VIDEO:
        return "video"
    if ext in WORKING:
        return "working"
    return "other"


def preview(src, dst, size=700):
    """A small JPEG of a dropped photo: the Mac's own sips, or on a PC Pillow (pictures.py)."""
    return groups_mod.make_preview(src, dst, size)


def thumb_rows(src, size, tmp):
    """(w, h, rows) for the contact sheet: sips to BMP on a Mac, Pillow on a PC (both through sheet.thumb)."""
    return sheet.thumb(src, size, tmp)


def save_text(path, text):
    """Written whole under a scratch name, then given its name: a page reading it never sees half of it, and a
    PC that has it open for a moment is waited for (this_computer.replace)."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    this_computer.replace(tmp, path)


def draw_sheet(studio, groups, per_row=4, size=220):
    """One contact sheet: a row per group, its id at the left, previews across."""
    tmp = studio / ".tmp.bmp"
    pad, label_w, row_h = 8, 70, size
    W = label_w + per_row * (size + pad) + pad
    H = len(groups) * (row_h + pad) + pad
    cv = sheet.Canvas(W, H)
    for i, g in enumerate(groups):
        y = pad + i * (row_h + pad)
        cv.rect(pad, y, label_w - pad, row_h, (40, 40, 40))
        cv.text(pad + 6, y + 8, g["id"][1:].lstrip("0") or "0", scale=3, color=(240, 127, 90))
        for j, pv in enumerate(g.get("previews", [])[:per_row]):
            t = thumb_rows(studio / "previews" / pv, size, tmp)
            if not t:
                continue
            w, h, rws = t
            if h > row_h:
                rws = rws[(h - row_h) // 2:(h - row_h) // 2 + row_h]
                h = row_h
            x = label_w + j * (size + pad)
            cv.paste(x + max(0, (size - w) // 2), y + max(0, (row_h - h) // 2), w, h, rws)
    out = studio / "sheet.png"
    sheet.write_png(out, W, H, cv.rows)
    if tmp.exists():
        tmp.unlink()
    return out


def size_is(p, size):
    """Is there a file here, of exactly this many bytes?"""
    try:
        return p.is_file() and p.stat().st_size == size
    except OSError:
        return False


def day_words(iso):
    d = datetime.fromisoformat(iso)
    return this_computer.strftime(d, "%B %-d, %Y")


def look(h, gap_minutes=120, previews_per=4):
    drop = h / DROP_NAME
    studio = h / ".studio" / "drop"
    studio.mkdir(parents=True, exist_ok=True)
    shut = []
    files = walk(drop, shut)
    not_here = [f for f in only_in_icloud(drop) if kind(f) == "photo"]
    if not files and (not_here or shut):
        for words in (icloud_words(len(not_here)), shut_words(shut)):
            if words:
                say(words)
        return None
    if not files:
        say("The drop box is empty. Drag a folder of finished photos into \"Drop a shoot here\" and say the word.")
        return None
    # Photos already copied into Your Content by an earlier sort (same drop path, same size, same file time)
    # are left out of the look, so a drop box nobody has cleared is not offered twice.
    already = {}
    for run in read_log(h).get("runs", []):
        if run.get("status") == "done":
            for m in run.get("moves", []):
                if m.get("done") and m.get("size") is not None:
                    already[m["src"]] = (m["size"], m.get("mtime"), m["dst"])
        elif run.get("status") == "problems":
            # A sort in which one photo did not match: the copies that WERE checked (a fingerprint in the log, still
            # there at their size) are used as they are, so only what has no copy is offered again. Before Dec 23 the
            # whole shoot was offered, and sorting it under another name copied every photo a second time.
            for m in run.get("moves", []):
                if m.get("done") and m.get("sha256") and m.get("size") is not None and size_is(h / m["dst"], m["size"]):
                    already[m["src"]] = (m["size"], m.get("mtime"), m["dst"])
    done_before = []
    fresh = []
    for rel in files:
        a = already.get(rel)
        if a:
            try:
                st = (drop / rel).stat()
                if st.st_size == a[0] and int(st.st_mtime) == a[1] and (h / a[2]).exists():
                    done_before.append(rel)
                    continue
            except OSError:
                pass
        fresh.append(rel)
    files = fresh
    if not files:
        kits_named = sorted({already[r][2].split("/")[1] for r in done_before if "/" in already[r][2]})
        things, how_many = only_in_drop(h)
        if things:
            # a library the look never opens, or a photo whose copy is no longer what was copied: never "clear it"
            say(OUR_WORDS["look_sorted_all"].format(content=CONTENT_NAME, kits=f" ({', '.join(kits_named)})" if kits_named else "")
                + only_here_words(things, how_many))
            return None
        say(f"Everything in the drop box has already been copied into {CONTENT_NAME}" + (f" ({', '.join(kits_named)})" if kits_named else "") +
            ". Nothing new to sort. You can clear the drop box whenever you like.")
        return None
    top = sorted({rel.split("/")[0] for rel in files if "/" in rel})
    photos, raws, videos, working, others = [], [], [], [], []
    for rel in files:
        k = kind(rel)
        if k == "photo":
            ex = exif_read.read(drop / rel) or {}
            photos.append({"file": rel, "taken": ex.get("taken"), "camera": ex.get("camera"), "serial": ex.get("serial"), "lens": ex.get("lens")})
        elif k == "raw":
            raws.append(rel)
        elif k == "video":
            videos.append(rel)
        elif k == "working":
            working.append(rel)
        else:
            others.append(rel)
    groups, undated = groups_mod.find_groups(photos, gap_minutes)
    if groups:
        ok, words = pictures.ready()
        if not ok:
            say(f"STOP: {words} Nothing was copied or changed; once it is in, look again.")
            sys.exit(1)
    pv_dir = studio / "previews"
    if pv_dir.exists():
        try:
            shutil.rmtree(pv_dir)                    # our own previews from the last look, never a photo
        except OSError:                              # a PC with one of them open right now: clear what it can
            shutil.rmtree(pv_dir, ignore_errors=True)
    pv_dir.mkdir(exist_ok=True)
    unshown = {}
    for g in groups:
        g["previews"] = []
        g["folders"] = sorted({f.split("/")[0] for f in g["files"] if "/" in f})
        for f in groups_mod.spread(g["files"], previews_per):
            dst = pv_dir / f"{g['id']}_{Path(f).stem}.jpg"
            if preview(drop / f, dst):
                g["previews"].append(dst.name)
            else:
                why = pictures.why_not(drop / f)    # only ever words on a PC (an iPhone photo with no add-on)
                if why:
                    unshown[why] = unshown.get(why, 0) + 1
    sheet_path = draw_sheet(studio, groups) if groups else None
    result = {"drop": str(drop), "looked": datetime.now().isoformat(timespec="seconds"), "gap_minutes": gap_minutes,
              "top_folders": top, "photos": len(photos), "groups": groups, "undated": undated,
              "raws": raws, "videos": videos, "working": working, "others": others, "sheet": str(sheet_path) if sheet_path else None,
              "already_copied": len(done_before)}
    if unshown:
        result["not_shown"] = unshown
    if not_here:
        result["not_here"] = not_here
    if shut:
        result["shut"] = shut
    save_text(studio / "look.json", json.dumps(result, indent=1, ensure_ascii=False))
    return result


def summary(r):
    """The look in plain words, with the question. Claude reads the sheet before asking, so it can say
    'a beach session' instead of 'group 1'."""
    lines = []
    n = r["photos"]
    what = f"{n:,} photo{'s' if n != 1 else ''}"
    if r["top_folders"]:
        what += " in " + (f"\"{r['top_folders'][0]}\"" if len(r["top_folders"]) == 1 else f"{len(r['top_folders'])} folders")
    lines.append(f"I looked through the {what} you dropped in." + (f" ({r['already_copied']} others in the drop box were copied into {CONTENT_NAME} earlier and are left out.)" if r.get("already_copied") else ""))
    gs = r["groups"]
    days = sorted({g["start"][:10] for g in gs})
    if len(gs) == 1:
        g = gs[0]
        lines.append(f"They're all from one day, {day_words(g['start'])}, {g['count']} photos over {g['minutes']} minutes. Looks like one shoot.")
    elif gs:
        lines.append(f"They're from {len(days)} different day{'s' if len(days) != 1 else ''}, in {len(gs)} groups:")
        for g in gs:
            gap = f", {g['gap_before_min']} min after the one before" if g.get("gap_before_min") else ""
            fold = f"  (from \"{g['folders'][0]}\")" if len(g.get("folders", [])) == 1 and len(r["top_folders"]) > 1 else ""
            lines.append(f"  {g['id']}  {day_words(g['start'])}  {groups_mod.clock(g['start'])} to {groups_mod.clock(g['end'])}  {g['count']:>4} photos{gap}{fold}")
    if r["undated"]:
        lines.append(f"{len(r['undated'])} photo{'s have' if len(r['undated']) != 1 else ' has'} no date on {'them' if len(r['undated']) != 1 else 'it'} (screenshots, or saved from somewhere): they can't be placed by time.")
    side = []
    if r["raws"]:
        side.append(plural(len(r["raws"]), "RAW file"))
    by_kind = {}
    for f in r.get("working", []):
        by_kind[WORKING.get(Path(f).suffix.lower(), "working file")] = by_kind.get(WORKING.get(Path(f).suffix.lower(), "working file"), 0) + 1
    for name, n in sorted(by_kind.items()):
        side.append(plural(n, name))
    if r["videos"]:
        side.append(plural(len(r["videos"]), "video"))
    if r["others"]:
        side.append(plural(len(r["others"]), "other file"))
    if side:
        lines.append("Left where they are, not copied: " + ", ".join(side) + f". {brand.name()} only copies finished photos (JPEGs, and phone photos), so nothing big or unfinished comes along.")
    for why, n in sorted((r.get("not_shown") or {}).items()):
        lines.append(f"{plural(n, 'photo')} could not be shown on the contact sheet: {why}")
    if r.get("not_here"):
        lines.append(icloud_words(len(r["not_here"])))
    if r.get("shut"):
        lines.append(shut_words(r["shut"]))
    if r["sheet"]:
        lines.append(f"Contact sheet, one row per group: {r['sheet']}")
    lines.append("")
    if len(gs) > 1:
        lines.append("The question to ask, with what each group is after reading the sheet:")
        lines.append("  What did you have in mind?  [Separate them into N shoots]  [One compilation from all of it]  [Just one of them]")
    elif gs:
        lines.append("One shoot: ask only what to call it (offer the folder name or the date), then sort.")
    else:
        lines.append("Nothing with a date in there. Ask what they'd like done with these, or leave them.")
    return "\n".join(lines)


# ---------- the sort ----------

def load_look(h):
    p = h / ".studio" / "drop" / "look.json"
    if not p.exists():
        say("STOP: look first (posts.py look), then sort.")
        sys.exit(2)
    return json.loads(p.read_text(encoding="utf-8"))


def parse_specs(specs):
    """['g01=Beach', 'g02+g03=Wedding'] -> [(['g01'], 'Beach'), (['g02','g03'], 'Wedding')]."""
    out = []
    for s in specs or []:
        if "=" in s:
            ids, name = s.split("=", 1)
        else:
            ids, name = s, ""
        out.append(([i.strip() for i in ids.split("+") if i.strip()], name.strip()))
    return out


def folder_name(name, when):
    naming = studio_file.load().get("naming", {})
    if not naming.get("folder_pattern"):
        naming = dict(studio_file.OFFERED[0])
    return studio_file.render(naming, name, when)


def date_name(g_list):
    """A plain name for a shoot nobody named: the folder it was dropped in as, if it had one of its own,
    else just "Shoot" (the folder pattern adds the date)."""
    folders = sorted({f for g in g_list for f in g.get("folders", [])})
    if len(folders) == 1:
        n = clean_name(re.sub(r"\b(final|export|exports|edited|edits|jpegs?|jpgs?|copy|new|v\d+|\d+)\b", " ", folders[0], flags=re.I))
        if n and not re.fullmatch(r"[\W\d_]*", n):
            return n[:1].upper() + n[1:]
    return "Shoot"


def plural(n, word):
    if n != 1 and word == OUR_WORDS["shut"][0]:
        return f"{n} {OUR_WORDS['shut'][1]}"
    return f"{n} {word}{'s' if n != 1 else ''}"


def clean_name(s):
    s = re.sub(r"[\\/:*?\"<>|]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s


def plan(h, r, mode, specs, one_name, undated_to):
    gs = {g["id"]: g for g in r["groups"]}
    shoots = []
    if mode == "one":
        if not r["groups"] and not (r["undated"] and undated_to == "own"):
            say("STOP: nothing with a date to sort.")
            sys.exit(2)
        if r["groups"]:
            shoots.append({"name": clean_name(one_name) or date_name(r["groups"]), "groups": [g["id"] for g in r["groups"]]})
    else:
        named = parse_specs(specs)
        used = set()
        for ids, name in named:
            bad = [i for i in ids if i not in gs]
            if bad:
                say(f"STOP: no group called {', '.join(bad)} in the last look.")
                sys.exit(1)
            shoots.append({"name": clean_name(name) or date_name([gs[i] for i in ids]), "groups": ids})
            used.update(ids)
        if mode == "separate":
            for g in r["groups"]:
                if g["id"] not in used:
                    shoots.append({"name": date_name([g]), "groups": [g["id"]]})
        elif not named:
            say("STOP: say which group (posts.py sort --only g01=Beach).")
            sys.exit(1)
    moves = []
    for s in shoots:
        files = [f for gid in s["groups"] for f in gs[gid]["files"]]
        first = min(gs[gid]["start"] for gid in s["groups"])
        s["date"] = first[:10]
        s["folder"] = folder_name(s["name"], first)
        s["photos"] = len(files)
        s["source_folders"] = sorted({f.split("/")[0] for f in files if "/" in f})
        for f in files:
            moves.append({"src": f, "dst": f"{CONTENT_NAME}/{s['folder']}/Photos/{Path(f).name}", "shoot": s["folder"]})
    if r["undated"] and undated_to and undated_to != "leave":
        if undated_to == "own":
            name = clean_name(one_name or "Undated photos")
            s = {"name": name, "groups": [], "date": datetime.now().strftime("%Y-%m-%d"), "folder": folder_name(name, datetime.now()),
                 "photos": len(r["undated"]), "source_folders": []}
            shoots.append(s)
            target = s["folder"]
        else:
            target = next((s["folder"] for s in shoots if undated_to in s["groups"]), None)
            if not target:
                say(f"STOP: --undated names {undated_to}, which isn't in this sort.")
                sys.exit(1)
        for f in r["undated"]:
            moves.append({"src": f, "dst": f"{CONTENT_NAME}/{target}/Photos/{Path(f).name}", "shoot": target})
    # two files with the same name landing in one Photos folder: keep the subfolder name in front
    seen = Counter(m["dst"] for m in moves)
    for m in moves:
        if seen[m["dst"]] > 1 and "/" in m["src"]:
            sub = m["src"].rsplit("/", 1)[0].replace("/", "_")
            m["dst"] = m["dst"].rsplit("/", 1)[0] + f"/{sub}_{Path(m['src']).name}"
    # ...and two names the drive takes for one (IMG_0001.jpg and img_0001.JPG: most drives ignore capitals and how an
    # accent is spelled): the later photo gets "-2" before its ending. Before Dec 23 the second one was compared with
    # the first, "did not match", and could never be brought in.
    def as_drive(dst):
        return this_computer.name_key(dst).casefold()
    wanted, given = {as_drive(m["dst"]) for m in moves}, set()
    for m in moves:
        if as_drive(m["dst"]) in given:
            top, name = m["dst"].rsplit("/", 1)
            stem, ext = os.path.splitext(name)
            n = 2
            while as_drive(f"{top}/{stem}-{n}{ext}") in wanted | given:
                n += 1
            m["dst"] = f"{top}/{stem}-{n}{ext}"
        given.add(as_drive(m["dst"]))
    return shoots, moves


def identity(p):
    st = p.stat()
    return [st.st_ino, st.st_size, int(st.st_mtime)]


def into_place(part, dst):
    """Give a finished copy its real name, never over a file that is already there (one could appear between
    the check and the rename). True when it has the name; False when something else already had it (the copy
    is left under its partial name for the caller). On a PC a rename refuses an existing name by itself; on a
    Mac a link does (a plain rename would replace), and a drive with no links (exFAT, some network drives)
    is checked first. (The two ways live in this_computer.rename_new.)"""
    return this_computer.rename_new(part, dst)


def could_not(ex):
    """Why a copy could not be made right now, in plain words."""
    src = getattr(ex, "copying", None)           # copy_checked: the original it was reading when this came up
    if src is not None and this_computer.cloud_only(src):
        return OUR_WORDS["why_icloud"]
    for p in (getattr(ex, "filename", None), getattr(ex, "filename2", None)):
        if p and isinstance(ex, PermissionError) and this_computer.locked_mark(p):
            return OUR_WORDS["why_locked"]
    if isinstance(ex, PermissionError):
        if this_computer.WINDOWS:
            # Unproven on a real PC: a file another program holds open, or a folder that can't be written to.
            return ("another program has it open, or that folder can't be written to (close Lightroom or any "
                    f"{this_computer.FILES_APP} window showing it)")
        # A Mac never refuses because a program or a Finder window has a file open. Its usual reasons are its
        # privacy settings for the Claude app, or a locked or read-only file or drive; the Mac's own reason is kept.
        return (f"the {this_computer.COMPUTER} wouldn't let me read or write there ({ex.strerror or 'permission denied'}). "
                "If it's on the Desktop, in Documents or Downloads, or on an external drive, the Claude app may need "
                "permission in System Settings, Privacy & Security, Files & Folders")
    if getattr(ex, "errno", None) == errno.ENOSPC:
        return "the drive is full"
    return ex.strerror or str(ex)


class CopyHeld(Exception):
    """A copy that could not be made right now (a file held open, a folder that can't be written to, a full
    drive), as opposed to one that did not match. The sort stays "copying" in its log, so the next look or
    sort finishes it, as a cut-off sort always has been."""
    def __init__(self, what, ex):
        self.what, self.ex = what, ex
        super().__init__(f"{what} could not be copied: {could_not(ex)}")

    def words(self):
        return (f"STOP: {self.what} could not be copied: {could_not(self.ex)}. Nothing is lost: what's copied so far "
                "is checked, and once that's sorted, running it again finishes the job.")


def copy_move(m, src, dst, problems):
    """One copy of a sort, recorded on its move. A copy that did not match is a problem for the report; one
    that could not be made right now raises CopyHeld and the move stays not done."""
    try:
        got = copy_checked(src, dst)
    except OSError as ex:
        raise CopyHeld(m["dst"], ex)
    m["done"] = got is not None
    if m["done"]:
        m["sha256"] = got
    else:
        problems.append(f"{m['dst']} did not match the original after copying")


MISMATCH = ".studio-mismatch"       # the ending a copy gets when it did not read back as its original


def set_bad_copy_aside(dst, aside=None):
    """A copy that landed under its real name and did not read back as its original is not left there to be
    taken for the photo: it is renamed (never deleted) to "<name>.studio-mismatch", in `aside` when one is given
    (a hidden folder on the same drive) and beside itself otherwise. A name already taken gets a number. True
    when it was moved."""
    where = Path(aside) if aside else dst.parent
    try:
        where.mkdir(parents=True, exist_ok=True)
        for i in range(1, 100):
            cand = where / fits(dst.name, MISMATCH + ("" if i == 1 else f" {i}"))
            if this_computer.rename_new(dst, cand):
                return True
    except OSError:
        pass
    return False


def drop_part(part):
    """Take away our own half-made copy (its partial name); one that is gone already is fine. A copy an earlier version
    made of a photo locked in the camera is locked too and can't be removed as it is (T2): the lock comes off first,
    and only when the partial name is that file's only name (with another name it may be a photo of theirs, whose lock is theirs)."""
    try:
        os.unlink(part)
    except FileNotFoundError:
        return
    except PermissionError:
        if os.path.islink(part) or os.lstat(part).st_nlink != 1 or not this_computer.clear_lock_mark(part):
            raise
        os.unlink(part)


def part_name(dst):
    """The name a copy has while it is being made: the photo's own and ".studio-partial", as always. Only when that is
    longer than a drive takes (N5: a name of 241 letters or more, which the drive itself takes), the backup's own short
    one (backup.short_scratch: it ends the same way, so everything that passes over a half-made copy passes over it)."""
    if fits(dst.name, ".studio-partial") == dst.name + ".studio-partial":
        return dst.with_name(dst.name + ".studio-partial")
    import backup
    return backup.short_scratch(dst)


def fits(name, ending):
    """name + ending; the name cut short (backup.aside_name) only when the two together are longer than a drive takes."""
    if len((name + ending).encode("utf-16-le", "surrogatepass")) // 2 <= 255:
        return name + ending
    import backup
    return backup.aside_name(name, ending)


def copy_checked(src, dst, aside=None):
    """Copy src to dst the way the backup does: hash while writing to a partial file, rename into place,
    read the copy back and compare. Returns the hash, or None if the copy did not match (the partial is removed;
    a copy that had its name already and then read back wrong is set aside by set_bad_copy_aside, so the name is
    free and nothing takes the bad copy for the photo).
    dst already there: compared, never replaced; returns its hash if it matches src, else None."""
    import hashlib
    def sha(p):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    try:
        want = sha(src)
    except OSError as ex:
        ex.copying = str(src)                    # could_not says so when it is only in iCloud and can't be fetched
        raise
    part = part_name(dst)
    if dst.exists():
        # A copy that was cut off between getting its real name and losing its partial one (rename_new) is one
        # file under both names. The partial name goes; the file stays, under its real name. Only ever when the
        # two names are that one file (this_computer.drop_old_name checks, and unlinks nothing else).
        try:
            this_computer.drop_old_name(part, dst)
        except OSError:
            pass                                 # it can wait for the next run; the copy itself is as it was
        return want if sha(dst) == want else None
    dst.parent.mkdir(parents=True, exist_ok=True)
    # A leftover of exactly the partial name is taken away BEFORE anything is written, so the new copy is always
    # a new file. Writing into the leftover (as before Dec 23) wrote into whatever file that name still pointed
    # at: after a cut-off rename that can be the photo itself, which they may since have moved or renamed, and it
    # was rewritten under their own name. Only the name is removed here: a file with another name keeps every
    # byte under that other name; with no other name it is our own half-made copy of an earlier run.
    if os.path.lexists(part):
        drop_part(part)
    h = hashlib.sha256()
    try:
        with open(src, "rb") as f, open(part, "wb") as out:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
                out.write(chunk)
    except OSError as ex:
        try:
            drop_part(part)                      # our own half-made copy (a full drive); the original is untouched
        except OSError:
            pass
        ex.copying = str(src)
        raise
    if h.hexdigest() != want:
        drop_part(part)
        return None
    # Only the times (T2, T28): never the camera's Protect mark, which made a copy that could not be moved or
    # removed, and never a mark the drive refuses to set, which stopped a good copy.
    this_computer.copy_times(src, part)
    try:
        placed = into_place(part, dst)
    except OSError:
        try:
            drop_part(part)                      # our own copy under its partial name; the next run makes it again
        except OSError:
            pass
        raise
    if not placed:                               # something took the name meanwhile: compared, never replaced
        drop_part(part)
        return want if sha(dst) == want else None
    if sha(dst) != want:
        set_bad_copy_aside(dst, aside)           # our own copy, made a moment ago, that did not read back right
        return None
    return want


def log_path(h):
    return h / ".studio" / "drop-log.json"


class CantReadLog(Exception):
    """The drop log is there and can't be read, and there is no version before to use in its place. Nothing is
    read as "nothing copied yet" (before Dec 23 it was, and the next sort copied a shoot a second time and saved
    a new log over the old one), and nothing is saved over it. main() says it in plain words and stops."""
    def __init__(self, path):
        self.path = Path(path)
        super().__init__(OUR_WORDS["log_unread"].format(file=self.path))


_SAID_PREV = set()


def read_log(h):
    """The drop log. No log yet: an empty one, as ever. There and unreadable (cut short, not ours to open, held
    by another program at that moment): the version before (drop-log.prev.json, kept at every save) when that
    reads, said once in a quiet line; with none, CantReadLog."""
    p = log_path(h)
    try:
        log, how = record_file.read(p, missing=None)
    except record_file.Unreadable:
        raise CantReadLog(p) from None
    if log is None:
        return {"runs": []}
    if how == "prev" and str(p) not in _SAID_PREV:
        _SAID_PREV.add(str(p))
        say(OUR_WORDS["log_prev"])
    for run in log.get("runs", []):          # older logs name the content folder as it was called then
        for m in run.get("moves", []):
            if isinstance(m.get("dst"), str):
                m["dst"] = current_dst(m["dst"])
    return log


def write_log(h, log):
    """Saved whole (the same bytes as ever), with the log as it was kept beside it as drop-log.prev.json."""
    record_file.write_whole(log_path(h), log, prev=True, indent=1, ensure_ascii=False)


def file_sha(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_proved_alone(m, dst):
    """With its original gone from the drop box, is the copy still the one that was checked? Only when the log holds
    the fingerprint written when it was first copied and read back, and the copy still has it. A copy that merely
    has its name proves nothing: a sort cut off by a power cut can leave the name with half the photo behind it."""
    want = m.get("sha256")
    if not (isinstance(want, str) and want):
        return False
    try:
        return file_sha(dst) == want
    except OSError:
        return False


def finish_unfinished(h):
    """A sort cut off mid-way: do the copies that still can be done, then close the run. Returns the runs
    it finished (empty when there were none). A copy that still can't be made right now raises CopyHeld,
    with what did get done saved and the run still "copying" for the next time.

    A copy is marked done only with a fingerprint behind it: its original is read and compared (copy_move), or,
    with the original gone, the copy still has the fingerprint the log wrote when it was made. A copy with
    neither stays NOT done and is named in the run's "unchecked" list (before Dec 23 it was marked done on its
    name alone, and the closing words said every copy was checked); the run then ends as one with problems."""
    log = read_log(h)
    finished = []
    for run in log["runs"]:
        if run.get("status") != "copying":
            continue
        problems, unchecked = [], []
        try:
            for m in run["moves"]:
                if m.get("done"):
                    continue
                src, dst = h / DROP_NAME / m["src"], h / m["dst"]
                if not src.exists():
                    if dst.exists():
                        if copy_proved_alone(m, dst):
                            m["done"] = True     # copied and checked just before the cut; the drop box has been tidied since
                        else:
                            unchecked.append(m["dst"])
                    else:
                        problems.append(f"{m['src']} is gone from the drop box and was never copied")
                    continue
                copy_move(m, src, dst, problems)
        except CopyHeld:
            this_computer.flush_drive(h)         # the log says "done" of what is in, so that is on the drive first
            write_log(h, log)
            raise
        this_computer.flush_drive(h)             # as do_sort (N28)
        run["problems"] = problems
        if unchecked:
            run["unchecked"] = unchecked
        run["status"] = "problems" if problems or unchecked else "done"
        write_kits(h, run)
        finished.append(run)
    if finished:
        write_log(h, log)
    return finished


def only_in_drop(h, run=None):
    """What is in the drop box and has no checked copy anywhere, as plain counted things ("3 photos that haven't
    been copied", "1 Photoshop file", "a Photos library"); an empty list when everything there has one. A file
    has a checked copy when a sort copied it, read the copy back and wrote its fingerprint in the log, the file is
    still the one that was copied (its size and time), and the copy is still there at that size. A package (a
    Photos library, a catalog) counts as one thing and is never opened. Hidden files are passed over, as the look
    passes over them. `run`: a run just made, counted with the log's."""
    drop = h / DROP_NAME
    try:
        runs = [r for r in read_log(h).get("runs", []) if isinstance(r, dict)]
    except CantReadLog:
        runs = []                                # then nothing counts as copied, and nothing is called clear
    if run is not None and not any(r is run for r in runs):
        runs.append(run)
    copied = {}
    for r in runs:
        for m in r.get("moves") or []:
            if (isinstance(m, dict) and m.get("done") and isinstance(m.get("sha256"), str) and m["sha256"]
                    and type(m.get("size")) is int and isinstance(m.get("src"), str) and isinstance(m.get("dst"), str)):
                copied.setdefault(m["src"], []).append((m["size"], m.get("mtime"), m["dst"]))

    def has_copy(rel):
        """"yes": a checked copy of this very file is still there at its size. "copy": this very file was copied,
        and its copy is gone or is another size now. "no": this file (as it is now) was never copied."""
        try:
            st = (drop / rel).stat()
        except OSError:
            return "no"
        state = "no"
        for size, mtime, dst in copied.get(rel, []):
            if st.st_size != size or int(st.st_mtime) != mtime:
                continue                         # a file saved again since: this one has no copy
            try:
                if (h / dst).is_file() and (h / dst).stat().st_size == size:
                    return "yes"
            except OSError:
                pass
            state = "copy"
        return state

    counts, libraries, shut = {}, {}, []
    for root, dirs, files in os.walk(drop, onerror=_shut_into(drop, shut)):
        keep = []
        for d in sorted(dirs):
            if d.startswith("."):
                continue
            if Path(d).suffix.lower() in LIBRARY_SUFFIX:         # a package: one thing, never opened
                words = OUR_WORDS["library"].get(Path(d).suffix.lower()) or ("library", "libraries")
                libraries[words] = libraries.get(words, 0) + 1
                continue
            keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            if f.startswith(".") or f in SKIP_NAMES or f.endswith(".studio-partial"):
                continue
            rel = (Path(root) / f).relative_to(drop).as_posix()
            state = has_copy(rel)
            if state == "yes":
                continue
            k = kind(rel)
            if k == "photo":
                key = ("1b", OUR_WORDS["photo_changed"]) if state == "copy" else ("1a", OUR_WORDS["photo_never"])
            elif k == "working":
                label = WORKING[Path(rel).suffix.lower()]
                key = ("2", (label, label + "s"))
            elif k == "raw":
                key = ("3", ("RAW file", "RAW files"))
            elif k == "video":
                key = ("4", ("video", "videos"))
            else:
                key = ("5", ("other file", "other files"))
            counts[key] = counts.get(key, 0) + 1
    for rel in only_in_icloud(drop):             # none of these has been copied: never "clear it" over them (D13)
        key = ("6", OUR_WORDS["icloud_photo" if kind(rel) == "photo" else "icloud_file"])
        counts[key] = counts.get(key, 0) + 1
    if shut:                                     # nobody knows what is in it: never "clear it" over that either
        counts[("7", OUR_WORDS["shut"])] = len(shut)
    things = [f"{n} {one if n == 1 else many}" for (_, (one, many)), n in sorted(counts.items(), key=lambda kv: kv[0][0])]   # sorted() keeps the order they were met in within a kind
    things += [(("an " if one[:1] in "AEIOU" else "a ") + one) if n == 1 else f"{n} {many}" for (one, many), n in libraries.items()]
    return things, sum(counts.values()) + sum(libraries.values())


def only_here_words(things, how_many):
    return OUR_WORDS["only_here"].format(things=", ".join(things), those="those" if how_many != 1 else "it") if things else ""


def unchecked_words(run):
    """The copies of a finished cut-off sort that nothing could be checked against, in plain words; "" when none."""
    unchecked = [u for u in run.get("unchecked") or [] if isinstance(u, str)]
    if not unchecked:
        return ""
    by_kit = {}
    for u in unchecked:
        parts = u.split("/")
        by_kit.setdefault(parts[1] if len(parts) > 2 else "", []).append(parts[-1])
    shown, bits = 0, []
    for kit_name, names in by_kit.items():
        take = names[:max(0, 6 - shown)]
        shown += len(take)
        if take:
            bits.append((f"in \"{kit_name}\", " if kit_name else "") + ", ".join(take))
    names = "; ".join(bits) + (f" (and {len(unchecked) - shown} more)" if len(unchecked) > shown else "")
    return OUR_WORDS["unchecked"].format(n=len(unchecked), of=len(run.get("moves") or unchecked), names=names)


def say_unchecked(finished, but=None):
    """Said by whatever finished a cut-off sort, when some of its copies could not be checked."""
    for run in finished:
        if run is not but and run.get("unchecked"):
            say(unchecked_words(run))


def brings_path(h):
    return h / ".studio" / "drop" / "bring-stopped.json"


def stopped_brings(h):
    """The brings that have not ended: "copying" (written down before the first copy, so one whose program was
    killed is known; taken off again when it ends well) and "stopped" (a copy that couldn't be made right then).
    A list that is damaged with no good version before is an empty one here, and said; one that something else has
    open right now raises record_file.Busy."""
    try:
        d, _ = record_file.read(brings_path(h), missing={}, prev_if_missing=False)
    except record_file.Busy:
        raise
    except record_file.Unreadable:
        say(OUR_WORDS["brings_unread"])
        return []
    got = d.get("brings")
    return [b for b in got if isinstance(b, dict)] if isinstance(got, list) else []


def note_bring(h, entry, keep=True):
    """Write one bring down in the list (or take it off, keep=False), whatever else has been written there meanwhile.
    A list that can't be saved now never stops the copying: that is only how a killed bring is found again."""
    def change(d):
        got = d.get("brings")
        d["brings"] = [b for b in (got if isinstance(got, list) else [])
                       if not (isinstance(b, dict) and b.get("from") == entry["from"] and b.get("into") == entry["into"])]
        if keep:
            d["brings"].append(entry)
    p = brings_path(h)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            record_file.update(p, change, prev_if_missing=False, indent=1, ensure_ascii=False)
        except record_file.Busy:
            raise
        except record_file.Unreadable:           # damaged, and none before: its bytes are kept beside it, never lost
            d = {}
            change(d)
            record_file.write_whole(p, d, prev=True, indent=1, ensure_ascii=False)
    except OSError:
        pass


def bring(h, folder):
    """Copy the finished photos (and only those) from a folder they chose into the drop box, under the
    folder's own name, checked file by file. The originals are never moved. Returns (copied, skipped_by_kind, dest).
    A bring of the same folder that stopped part way (a file held open, a full drive, the program killed, the
    computer shut down) carries on into the same folder in the drop box: what's already there is compared with its
    original, never replaced, so nothing is copied twice."""
    src = Path(folder).expanduser()
    if not src.is_dir():
        say(f"STOP: {src} isn't a folder I can see.")
        return None
    try:
        (h / ".studio" / "drop").mkdir(parents=True, exist_ok=True)
    except OSError:
        pass                                     # the copy below says what is wrong with the drive
    # One lock for as long as a bring takes. Whoever holds it is the only one that writes "copying" down, so a
    # "copying" found by the next holder belongs to a bring that is gone. A second bring at the same moment (the
    # page and the chat) does not wait: it copies into a folder of its own, as it always has.
    with record_file.held(h / ".studio" / "drop" / "bring.lock", 0) as mine:
        return _bring(h, src, mine)


def _bring(h, src, mine):
    drop = h / DROP_NAME
    name = src.name or "Photos"
    where_from = str(src.resolve())
    try:
        stopped = stopped_brings(h)
    except record_file.Busy as ex:
        say("STOP: " + ex.words)
        return None

    def cut_off(b):
        """A bring that was killed: written down as copying, and nothing is copying now."""
        if b.get("status") != "copying":
            return False
        return mine == "held" or (mine == "none" and type(b.get("pid")) is int and this_computer.still_running(b["pid"]) is False)

    def still_that_shoot(b):
        """Is every photo that got in still in the folder they chose, under the same name and size? When it is not, the
        folder has been used again since (the one export folder, now holding the next client's photos), and those
        never go in with the ones from before: this bring gets a folder of its own, as it always did."""
        try:
            return all(size_is(src / rel, (drop / b["into"] / rel).stat().st_size)
                       for rel in walk(drop / b["into"]) if kind(rel) == "photo")
        except OSError:
            return False
    again = next((b for b in stopped if (b.get("status") == "stopped" or cut_off(b)) and b.get("into")
                  and this_computer.same_place(b.get("from", ""), where_from) and (drop / b["into"]).is_dir()
                  and still_that_shoot(b)), None)
    if again:
        dest = drop / again["into"]
    else:
        dest = drop / name
        n = 2
        # a folder another bring is copying into at this moment is that bring's, also before its first photo is there
        taken = {b.get("into") for b in stopped if b.get("status") == "copying"} if mine is False else set()
        while dest.name in taken or (dest.exists() and any(dest.iterdir())):
            dest = drop / f"{name} {n}"
            n += 1
    entry = again or {"from": where_from, "into": dest.name}
    had_stopped = entry.get("status") == "stopped" or bool(entry.get("copied"))

    full = studio_file.own_disk_full()           # T22: said before the first copy, instead of dying part way
    if full:
        say("STOP: " + full)
        return None
    shut = []
    files = walk(src, shut)
    total = sum(1 for rel in files if kind(rel) == "photo")
    if total and mine:
        entry.update({"status": "copying", "when": datetime.now().isoformat(timespec="seconds"), "of": total, "pid": os.getpid()})
        note_bring(h, entry)
    copied, skipped = 0, {}
    for rel in files:
        k = kind(rel)
        if k != "photo":
            label = {"raw": "RAW file", "video": "video", "working": WORKING.get(Path(rel).suffix.lower(), "working file")}.get(k, "other file")
            skipped[label] = skipped.get(label, 0) + 1
            continue
        try:
            got = copy_checked(src / rel, dest / rel)
        except OSError as ex:
            entry.pop("pid", None)
            entry.update({"status": "stopped", "when": datetime.now().isoformat(timespec="seconds"),
                          "copied": copied, "of": total})
            note_bring(h, entry)
            say(f"STOP: {rel} could not be copied: {could_not(ex)}. {copied} of {total} photos copied so far, each one "
                "checked; once that's sorted, running it again copies the rest into the same folder (nothing is copied "
                "twice). Your originals weren't moved.")
            return None
        if got is None:
            entry.pop("pid", None)
            entry["status"] = "did not match"    # this folder can't be finished as it is: the next bring starts a fresh one
            if again or mine:
                note_bring(h, entry, keep=bool(again))
            say(f"STOP: {rel} did not match the original after copying. Nothing else was changed.")
            return None
        copied += 1
    away = sum(1 for rel in only_in_icloud(src) if kind(rel) == "photo")
    if away:
        skipped[OUR_WORDS["icloud_left"]] = away
    if shut:
        skipped[OUR_WORDS["shut"][0]] = len(shut)
    if copied:
        this_computer.flush_drive(h)             # the drive has written down what it was handed, before "copied" is said (N28)
    entry.pop("pid", None)
    entry.update({"status": "finished", "finished": datetime.now().isoformat(timespec="seconds"), "copied": copied})
    if again or (total and mine):
        note_bring(h, entry, keep=had_stopped)   # one that never stopped leaves no line behind
    return copied, skipped, dest


def write_kits(h, run):
    for s in run["shoots"]:
        kit = h / CONTENT_NAME / s["folder"]
        if not kit.exists():
            continue
        rec = kit / ".kit"
        rec.mkdir(exist_ok=True)
        hide(rec)
        photos = sorted(p.name for p in (kit / "Photos").iterdir() if p.is_file() and not p.name.startswith(".")
                        and not p.name.endswith(".studio-partial")) if (kit / "Photos").is_dir() else []
        first = {"name": s["name"], "date": s["date"], "folder": s["folder"], "source": "drop",
                 "dropped_as": s.get("source_folders", []), "photos": photos, "made": run["started"]}
        if os.path.lexists(rec / "kit.json"):
            # A sort that was cut off shows its post kit straight away, so by the time it is finished they may have
            # picked photos, renamed it, made a reel: that record is only brought up to date, never written afresh
            # (before Dec 23 it was, and the picks and the name were gone).
            bring_kit_up_to_date(kit, first)
        else:
            save_text(rec / "kit.json", json.dumps(first, indent=1, ensure_ascii=False))


def bring_kit_up_to_date(kit, first):
    """A post kit that already has a record: its photo list and where they came from are set, what it was made as
    (its name, day, folder) is filled in only where the record has none, and everything else stays. One step under
    the kit's own lock (kit.update_rec). A record that can't be read is left exactly as it is, and said."""
    import kit as kit_mod                        # here, not at the top: kit.py itself starts from this file

    def note(rec):
        for key in ("source", "dropped_as", "photos"):
            rec[key] = first[key]
        for key in ("name", "date", "folder", "made"):
            rec.setdefault(key, first[key])
    if record_file.look(kit / ".kit" / "kit.json")[0] == "ok":
        try:
            kit_mod.update_rec(kit, note)
            return
        except (OSError, ValueError):
            pass
    say(OUR_WORDS["kit_unread"].format(kit=kit.name))


def tidy_drop(h):
    """Empty folders left behind go; Finder's own files are set aside, not deleted."""
    drop = h / DROP_NAME
    aside = h / ".studio" / "drop" / "set-aside"
    for root, dirs, files in os.walk(drop, topdown=False):
        rp = Path(root)
        for f in files:
            if f in SKIP_NAMES or f.startswith("._"):
                aside.mkdir(parents=True, exist_ok=True)
                name = f"{rp.relative_to(drop).as_posix().replace('/', '_')}_{f}".lstrip("._")
                dst, n = aside / name, 2
                while os.path.lexists(dst):              # one set aside earlier under that name: keep both
                    dst, n = aside / f"{n}_{name}", n + 1
                try:
                    into_place(rp / f, dst)
                except OSError:
                    pass
        if rp != drop:
            try:
                rp.rmdir()
            except OSError:
                pass


def put_look_away(h, run):
    """The look a finished sort came from is kept beside it under the sort's time, as every sort does."""
    this_computer.replace(h / ".studio" / "drop" / "look.json", h / ".studio" / "drop" / f"look-{run['started'].replace(':', '-')}.json")


def sorted_words(run, h=None):
    """The end of a sort in plain words, and its exit: 0 done, 1 a copy that did not match or could not be checked.
    "Every copy was checked" is said only when every copy was; "still in the drop box" only when what was copied
    is (h, the Assistant folder, is how that is looked at; with none the line is as it always was)."""
    problems, shoots = run.get("problems") or [], run["shoots"]
    if run.get("unchecked"):
        say("STOP: " + unchecked_words(run))
        if problems:
            say(OUR_WORDS["unchecked_also"].format(problem=problems[0] + (f" (and {len(problems) - 1} more)" if len(problems) > 1 else "")))
        return 1
    if problems:
        say("STOP: " + problems[0] + (f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""))
        return 1
    n = sum(s["photos"] for s in shoots)
    done = (f"Done. Copied {n} photos into {CONTENT_NAME}: " + "; ".join(f"\"{s['folder']}\" ({s['photos']})" for s in shoots)
            + ". Every copy was checked against the original.")
    still_there = h is None or all((h / DROP_NAME / m["src"]).exists() for m in run.get("moves") or [] if isinstance(m.get("src"), str))
    things, how_many = only_in_drop(h, run) if h is not None else ([], 0)
    if not still_there:
        say(done + OUR_WORDS["sources_gone"] + only_here_words(things, how_many))
        return 0
    if things:
        # something in the drop box was never copied (another shoot's photos, working files, a library): the line
        # ends by naming it, and never says clear it (before Dec 23 it always said "clear it out whenever you like")
        say(done + OUR_WORDS["still_here_keep"] + only_here_words(things, how_many))
        return 0
    say(done + " What you dropped is still in the drop box, exactly as you dropped it:"
        " put it back where it came from if you moved it in by accident, or clear it out whenever you like.")
    return 0


def do_sort(h, mode, specs, one_name, undated_to, dry_run):
    full = None if dry_run else studio_file.own_disk_full()      # T22: said before the first copy
    if full:
        say("STOP: " + full)
        return 1
    try:
        finished = finish_unfinished(h)
    except CopyHeld as held:
        say(held.words())
        return 1
    if finished:
        say("Finished a sort that was cut off earlier.")
    drop = h / DROP_NAME
    try:
        r = load_look(h)
        shoots, moves = plan(h, r, mode, specs, one_name, undated_to)
    except SystemExit:
        say_unchecked(finished)                  # whatever stopped this sort, those copies are never passed over in silence
        raise
    # The very sort that was just finished (it stopped part way, and they ran it again): it is done now, so
    # say how it went rather than stopping on its own folders as a name clash.
    want = [(m["src"], m["dst"]) for m in moves]
    same = next((run for run in finished if [(m.get("src"), m.get("dst")) for m in run.get("moves", [])] == want), None)
    say_unchecked(finished, but=same if not dry_run else None)
    if same is not None and not dry_run:
        put_look_away(h, same)
        return sorted_words(same, h)
    # everything still there, nothing in the way
    gone = [m["src"] for m in moves if not (drop / m["src"]).exists()]
    if gone:
        say(f"STOP: {len(gone)} of the photos from the last look aren't in the drop box any more (first: {gone[0]}). Look again.")
        return 1
    clashes = sorted({m["shoot"] for m in moves if (h / CONTENT_NAME / m["shoot"]).exists()})
    if clashes:
        say(f"STOP: there's already a folder in {CONTENT_NAME} called " + " and ".join(f"\"{c}\"" for c in clashes) + ". Give this one another name; nothing was copied.")
        return 6
    say("The plan:")
    for s in shoots:
        say(f"  {s['folder']}   {s['photos']} photos")
    left = len(r["undated"]) if undated_to in (None, "leave") else 0
    stay = left + len(r["raws"]) + len(r["videos"]) + len(r.get("working", [])) + len(r["others"])
    if stay:
        say(f"  Left in the drop box: " + ", ".join(x for x in [
            plural(left, "undated photo") if left else "", plural(len(r["raws"]), "RAW file") if r["raws"] else "",
            plural(len(r.get("working", [])), "working file (TIFF, Photoshop, catalogs)") if r.get("working") else "",
            plural(len(r["videos"]), "video") if r["videos"] else "", plural(len(r["others"]), "other file") if r["others"] else ""] if x))
    if dry_run:
        say("Dry run: nothing copied.")
        return 0
    for m in moves:
        try:
            st = (drop / m["src"]).stat()
            m["size"], m["mtime"] = st.st_size, int(st.st_mtime)
        except OSError:
            pass
    log = read_log(h)
    run = {"started": datetime.now().isoformat(timespec="seconds"), "mode": mode, "status": "copying", "shoots": shoots, "moves": moves}
    log["runs"].append(run)
    write_log(h, log)
    problems = []
    try:
        for m in moves:
            copy_move(m, drop / m["src"], h / m["dst"], problems)
    except CopyHeld as held:
        this_computer.flush_drive(h)             # the log says "done" of what is in, so that is on the drive first
        write_log(h, log)        # still "copying", with what's done marked: the next look or sort finishes the rest
        say(held.words())
        return 1
    # Before "Done" is written down or said, the drive is asked to put everything it was handed onto the disk itself
    # (N28; the flush the backup makes). A moment on an ordinary drive; a drive that can't is never an error.
    this_computer.flush_drive(h)
    run["problems"] = problems
    run["status"] = "problems" if problems else "done"
    # The post kits' records first, the log's "done" last (as finish_unfinished): a sort stopped between the two is
    # still "copying" in the log, so the next look finishes it. The other way round, a post kit was left with no
    # record and nothing ever made one.
    write_kits(h, run)
    write_log(h, log)
    put_look_away(h, run)
    return sorted_words(run, h)


# ---------- what's there ----------

# The name the Assistant SHOWS for a post kit (Nicole's v35, section 1: "I have a typo, I should be able to edit the
# name"). Renaming a post kit changes only this: a "shown_name" in the kit's own record. The kit's folder, the
# record's own "name" (what it was made as) and their photo folder are never renamed. Every page that shows a kit's
# name reads it through shown_name() here (kit.shown_name(kit) is the same thing from a kit folder).
SHOWN_NAME_MAX = 60                     # her box: maxlength 60
# Invisible characters a shown name never keeps: the ones that turn the reading direction round (so a name could
# show as other than it was typed), and the zero-width space, word joiner, byte-order mark and soft hyphen.
SHOWN_NAME_UNSEEN = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200b\u2060\ufeff\u00ad")


def clean_shown_name(text):
    """A typed name as it is kept: one line of plain text, spaces tidied. None when it is not text. Never cut here:
    a name over SHOWN_NAME_MAX is refused by the one writer (kit.set_shown_name), in plain words."""
    if not isinstance(text, str):
        return None
    import unicodedata
    text = unicodedata.normalize("NFC", text)
    # Control characters and line breaks become spaces, and so do the few invisible characters that could make a
    # name read as something it is not (SHOWN_NAME_UNSEEN). Every OTHER invisible "format" character stays: the
    # joiner inside a family emoji or a flag, and the non-joiner Persian and other languages spell words with
    # (review, Dec 1: turning every one into a space broke a family emoji into three faces, without a word).
    text = "".join(" " if (unicodedata.category(c) in ("Cc", "Zl", "Zp") or c in SHOWN_NAME_UNSEEN) else c for c in text)
    text = re.sub(r"\s+", " ", text).strip()
    if not any(unicodedata.category(c) not in ("Cf", "Mn", "Me", "Zs") for c in text):
        return ""                       # nothing anyone could see (only joiners or marks) is an empty name
    return text


def shown_name(rec, fallback=""):
    """THE one place a post kit's name is read for showing: what they renamed it to, else the name it was made
    under, else `fallback` (its folder's name). A shown_name changed by hand into something that is not a line of
    text is passed over; one longer than the cap is shown cut, never trusted whole."""
    rec = rec if isinstance(rec, dict) else {}
    s = clean_shown_name(rec.get("shown_name"))
    if s:
        return s[:SHOWN_NAME_MAX]
    n = rec.get("name")
    return str(n) if isinstance(n, str) and n else str(fallback or "")


def kit_rec(d):
    """A post kit's record for a LIST of them: ({} when it can't be had, how): "ok", "none" (there is no record),
    "prev" (damaged or missing beside a good version before, which is handed back), "unread" (there, and it can't be
    read right now, with no version before to use)."""
    p = Path(d) / ".kit" / "kit.json"
    try:
        info = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(info, dict):
            return info, "ok"
        how = "unread"
    except (FileNotFoundError, NotADirectoryError):
        how = "none"
    except ValueError:
        how = "unread"
    except OSError:
        return {}, "unread"                     # it would not open: never the one save older
    state, was = record_file.look(record_file.prev_path(p), dict, 0.0)
    return (was, "prev") if state == "ok" else ({}, how)


def kits(h, vault=False, single=False):
    """Every shoot folder in Your Content, newest first. The vault (v29: the one post kit that draws from every
    shoot; its record says "vault": true) is not a shoot, so it is left out of every list of shoots unless asked
    for (vault=True; it then carries "vault": True). The same for a single post (v33, one_video.py: one video
    with a home the Assistant made for it; its record says "single": true): left out unless asked for
    (single=True; it then carries "single": True)."""
    out = []
    if h is None:
        return out                              # no Assistant folder yet: no post kits (v26 drive safety; it was a TypeError)
    c = h / CONTENT_NAME
    if not c.is_dir():
        return out
    for d in sorted(c.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        rec = d / ".kit" / "kit.json"
        info = {}
        if not rec.exists() and (d / ".kit" / "single-post").exists():
            continue                            # a single post still being made (one_video.py's own mark): not a shoot
        info, how = kit_rec(d)                  # a record that can't be read: one odd kit never hides the others
        is_vault = info.get("vault") is True
        is_single = info.get("single") is True
        if how in ("unread", "none") and not is_vault:
            # its record says nothing right now, so what sits beside it does: the library and the Single posts kit are
            # never listed as an ordinary post kit because of it (Dec 24)
            try:
                import vault as vault_mod
                is_vault = vault_mod._vault_unread(d)
                is_single = is_single or (how == "unread" and (d / ".kit" / "single-post").exists())
            except (Exception, SystemExit):  # noqa: BLE001
                pass
        if is_vault and not vault:
            continue
        if is_single and not single:
            continue
        photos = len([p for p in (d / "Photos").iterdir() if p.is_file() and not p.name.startswith(".")]) if (d / "Photos").is_dir() else 0
        if info.get("points") is True or (not info and (d / ".kit" / "kit-points.json").exists()):
            # ours (kit points): a post kit that points at its photos has no Photos folder. Its count is its own
            # record's (the same with every drive unplugged); a record that can't be read right now leaves the count
            # its numbered list holds, never 0 ("can't read it" is never "it is empty").
            try:
                import kit_points
                photos = kit_points.count(d)[0] or len(kit_points._listed_ids(d))
            except (Exception, SystemExit):  # noqa: BLE001
                pass
        day = info.get("date")
        if not day and isinstance(info.get("made"), str):
            day = info["made"][:10]             # a kit whose record has no day (made before v12 from a backed-up shoot): the day it was made
        out.append({"folder": d.name, "path": str(d), "name": shown_name(info, d.name), "date": day, "photos": photos,
                    "made": info["made"] if isinstance(info.get("made"), str) else "",
                    "kit": (d / ".kit" / "Post kit.html").exists() or (d / "Post kit.html").exists()})
        if is_vault:
            out[-1]["vault"] = True
        if is_single:
            out[-1]["single"] = True
    # newest first: by the day of the shoot, and of two shoots of one day the kit made last (review of v12: a kit
    # just made sat under an older one of the same day, by the spelling of its folder)
    out.sort(key=lambda k: (k["date"] if isinstance(k["date"], str) else "", k["made"], k["folder"]), reverse=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("places")
    st = sub.add_parser("setup"); st.add_argument("--where"); st.add_argument("--home")
    st.add_argument("--another", action="store_true", help="only when they said so: a new Assistant folder although one from before was found")
    sub.add_parser("show"); sub.add_parser("list")
    lk = sub.add_parser("look"); lk.add_argument("--gap", type=float, default=120); lk.add_argument("--previews", type=int, default=4)
    br = sub.add_parser("bring", help="copy the finished photos from a folder into the drop box (originals untouched)")
    br.add_argument("folder")
    so = sub.add_parser("sort")
    so.add_argument("--separate", action="store_true"); so.add_argument("--one"); so.add_argument("--only", action="store_true")
    so.add_argument("specs", nargs="*"); so.add_argument("--undated", default="leave"); so.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    try:
        return run_command(a)
    except CantReadLog as e:
        say(str(e))
        return 1


def run_command(a):
    if a.cmd == "bring":
        h = need_home()
        got = bring(h, a.folder)
        if not got:
            return 1
        copied, skipped, dest = got
        left = ", ".join(plural(n, k) for k, n in sorted(skipped.items()))
        label = Path(a.folder).name or str(a.folder)
        if not copied:                          # never "copied 0 ... every one checked" (Dustin's first try, Nov 7)
            say(f"No finished photos (JPEGs) in \"{label}\", so nothing was copied."
                + (f" It only has {left}." if left else " The folder is empty."))
        else:
            say(f"Copied {copied} finished photo{'s' if copied != 1 else ''} from \"{label}\" into the drop box, every one checked. Your originals weren't moved."
                + (f" Left behind, not copied: {left}." if left else ""))
        say(json.dumps({"copied": copied, "skipped": skipped, "dest": str(dest)}))   # through say() like every line: a closed output can't end a finished copy in an error
        return 0 if copied else 3
    if a.cmd == "places":
        for p in places():
            say(f"{'* ' if p['recommended'] else '  '}{p['name']}: {p['path']}  ({p['why']})")
        return 0
    if a.cmd == "setup":
        if not (a.where or a.home):
            say("STOP: say where (--where <a drive or folder>, or --home <the exact folder>).")
            return 1
        try:
            h = setup(a.where, a.home, another=a.another)
        except OSError as e:
            say("STOP: " + (getattr(e, "words", None) or could_not(e)))
            return 1
        say(f"Made \"{HOME_NAME}\" at {h}, with \"{DROP_NAME}\" and \"{CONTENT_NAME}\" inside. Remembered.")
        return 0
    if a.cmd == "show":
        h = home()
        if not h and studio_file.cant_read():
            say("STOP: " + studio_file.CANT_READ)
            return 2
        if not h:
            say(f"No {HOME_NAME} folder yet (needs setup).")
            return 2
        say(f"{HOME_NAME} folder: {h}" + ("" if h.is_dir() else "  (not there right now; drive unplugged?)"))
        if h.is_dir():
            waiting = walk(h / DROP_NAME) if (h / DROP_NAME).is_dir() else []
            say(f"Drop a shoot here: {len(waiting)} file{'s' if len(waiting) != 1 else ''} waiting" if waiting else "Drop a shoot here: empty")
            ks = kits(h)
            say(f"{CONTENT_NAME}: {len(ks)} shoot{'s' if len(ks) != 1 else ''}")
        return 0
    if a.cmd == "list":
        h = home(look=True) if home_other() else need_home()     # a list only looks: another drive's folder is shown, as ever
        ks = kits(h)
        if not ks:
            say("Nothing in Content yet.")
            return 2
        for k in ks:
            say(f"  {k['folder']}   {k['photos']} photos" + ("   post kit made" if k["kit"] else ""))
        return 0
    if a.cmd in ("look", "sort"):
        # One at a time: a look finishes a sort that was cut off, and one that is still running is not cut off.
        h = need_home()
        try:
            (h / ".studio" / "drop").mkdir(parents=True, exist_ok=True)
        except OSError:
            pass                                 # what follows says what is wrong with the drive
        with record_file.held(h / ".studio" / "drop" / "sort.lock", 0) as mine:
            if mine is False:
                say(OUR_WORDS["sorting"])
                return 1
            return look_or_sort(h, a)


def look_or_sort(h, a):
    if a.cmd == "look":
        try:
            finished = finish_unfinished(h)
            if finished:
                say("Finished a sort that was cut off earlier.")
            say_unchecked(finished)              # copies nothing could be checked against are never passed over in silence
        except CopyHeld as held:
            say(held.words())
            return 1
        r = look(h, a.gap, a.previews)
        if r is None:
            return 2
        say(summary(r))
        return 0
    if a.cmd == "sort":
        mode = "one" if a.one is not None else "only" if a.only else "separate" if a.separate else None
        if not mode:
            say("STOP: say how: --separate, --one \"<name>\", or --only g01=<name>.")
            return 1
        return do_sort(h, mode, a.specs, a.one, a.undated, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
