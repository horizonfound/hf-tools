#!/usr/bin/env python3
"""A second copy of a finished backup, made afterwards, on another drive (Dustin, Nov 19: nothing is asked
before the copy; "they can choose whether they want to do a second backup or not", from the report).

    python3 second_copy.py "<the backup: its folder, or its records>" --to "<a drive, or a folder on one>"
                           [--check] [--json]
    python3 second_copy.py follow "<the backup>" [--json]     bring its second copy in line after a rename or a join
    python3 second_copy.py follow --all                       every second copy that was waiting for its drive

One layout for every new second copy: the photo drive's own (Nicole, Nov 23: "it should look just like the main
drive"). The same shoot folders, the same Photos and Videos folders inside them, the same photo names:

    <to>/<each shoot's folder>/<each photo, named as on the photo drive>
    <to>/.studio-second/<the backup's name>/manifest.json        (hidden: this copy's own records)
    <to>/.studio-second/<the backup's name>/from-the-card/...     (hidden: what the sort set aside, as on the photo drive)

  - Made only once the backup is sorted (night.py makes it after the settle). A backup still in its day folder
    is mirrored with that day folder; when it settles, follow() moves the mirror's shoots up the same way.
  - Each file is read from the card when the card is still in and the card ledger says it is the card of this
    very backup; otherwise from the checked copy on their drive. A video clip the backup turned upright is always
    read from their drive, since the card still has it sideways: the mirror holds what the photo drive holds.
  - The hash that proves every file of a mirror is the backup's `sha256` for it: the hash of the file as it is on
    the photo drive (for a turned clip that is the turned file's; `card_sha256` is never used for a mirror).
  - Only the files the backup itself copied are mirrored. Anything they add to a shoot's folder afterwards (edits,
    exports) is not copied.

A second copy made before Nov 23 is in the card's own layout (<to>/<the backup's name>/DCIM/..., records in a
hidden _studio inside it). It is left exactly as it is, never converted, and a copy of that kind that stopped
part way is finished in that same layout. second-copy.json says which: "layout": "main", or nothing (the card's).

The same promises as backup.py, whose own functions do the work here (imported, never copied):
  - nothing is deleted and nothing is written over: a file already at the destination is compared, never
    replaced; only this copy's own failed attempt may be written again. A folder on the second drive with a
    shoot's name that this copy did not make is refused in plain words before a byte is written
  - "checked" means a hash matched: what was read, what was read back from the new copy, and what the backup
    recorded for that file must all three agree. A source that no longer matches the backup's record is a
    problem, is not counted, and is not left under the photo's name on the second drive
  - log first: second-copy.json in the backup's records, written whole before the first byte and after every file
    (each file with where it is on the second drive, each folder this copy made); and before each file's first
    byte, a small note of which file and the name it is going under (second-copy.going.json), so a copy killed
    before the record heard of a file that had landed finds it again
  - the backup's own manifest.json is changed ONCE, at the very end, only when every file is copied and checked
    (the manifest before is kept once as manifest.before-second-copy.json). Until then it says there is no
    second copy, so a copy that is running or has stopped can never switch off "Card safe to format". When a copy
    that was made is found lost or not whole and is made again, the line is taken out first (forget_made), then the same
  - safe to run twice, safe to cut off: a file recorded as checked and still there at its size is skipped

follow(): after a shoot is renamed or two are joined on the photo drive, the mirror takes the same folders and
names. Renames on the second drive only (never a copy, never a delete), each written to second-follow-log.json
before it happens, each file proved the same file afterwards by its identity on the drive (its hash when identity
cannot prove it), names checked against the folder's own listing, nothing ever taken over. Run twice it does
nothing; a run cut off is finished by the next. With the second drive not plugged in it notes "waiting" in
second-copy.json; the report says so, and the next command that sees the drive (the report's own status check, a
backup, or follow --all) does it. The same goes for a rename that came while this computer's one second-copy lock
was held by something else (noted in second-follow-later.json, a file of its own: the record is only ever written
by whoever holds the lock), for a follow that was cut off (found by its own identity, never by "something has
that name"; no two files are ever on record at one place), and for one stopped by something in the way.

--check   only the questions asked before a byte is written; nothing is made or changed
--json    the last line printed is one JSON object {"ok", "state", "words"} (for the report's server)
--replace-lost   the drive the second copy is on is lost or dead: make a new one here (only after their plain yes).
          A copy whose drive IS plugged in needs no such word: what is missing from it is copied again, and when none
          of it is left a new one is made, there or on another drive (D2)
--asked   the drive is in a card reader and they have said it is theirs and never formatted (D5: the panel's press, or
          a plain yes in the chat): remembered for that drive when it has an ID of its own, and taken for this copy
--always  only with REMEMBER_SECOND on: save this place as the second copy for every backup. Off since Nov 23
          (Nicole: the second drive is asked each time), so the option is taken and nothing is saved

Exit codes: 0 done (or nothing to do) · 1 problems · 2 refused before anything was written · 3 stopped part
way (run it again).
"""
import argparse
import errno
import json
import os
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backup  # noqa: E402  (copy_with_hash, sha256_of, identity, ours_to_redo, onto_itself, DIFFERS: used, never copied)
import clips  # noqa: E402  (spelled_on_list: the one way a name is looked up in the backup's list of files)
import cards  # noqa: E402  (the ledger: is the card that is in the card of this very backup?)
import record_file  # noqa: E402  (one way to save a record whole and keep the version before; one way to read it back)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
from where import drive_note, locate, same_place, today  # noqa: E402
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LOCK = HOME / "second-copy.lock"            # one second copy at a time on this computer
RUNNING = HOME / "second-copy.running.json"  # who holds the lock: {pid, studio, card, to_name}; read by the report and by eject
RECORD = "second-copy.json"                 # in the backup's records: how far this copy has got
#                                             (second-copy.prev.json beside it: the version before, kept by every
#                                             save, and the same as the record whenever the copy is at rest)
BEFORE = "manifest.before-second-copy.json"  # the backup's manifest as it was, kept once
MISSED = "second-missed.json"               # written by night.py: the saved second drive was not plugged in
MARGIN = 2 * 1024 ** 3                      # room kept free beyond the files themselves (as the backup keeps)

LAYOUT_MAIN = "main"        # the second copy looks like the photo drive: shoot folders and photo names (Nicole, Nov 23)
LAYOUT_CARD = "card"        # a second copy made before Nov 23: the card's own folders and names, left as it is
MIRROR_RECORDS = ".studio-second"   # the hidden folder on the second drive that keeps a mirror's own records. Not
#                                     ".studio": nothing that looks for a backup's records may ever take a copy for one
FOLLOW_LOG = "second-follow-log.json"   # in the backup's records: every rename made on the second drive, written first
FOLLOW_KEPT = 6             # how many finished runs the follow log keeps in full (older ones keep their counts)
GOING = "second-copy.going.json"   # in the backup's records: the one file being copied right now and the name it is going
#                                   under, written before its first byte, so a copy killed before the record heard of
#                                   the file can find it again (and give it its new name after a rename)
LATER = "second-follow-later.json"  # in the backup's records: a rename came while this computer's one second-copy lock
#                                   was held by something else, so this copy still has to follow. A note of its own:
#                                   the record itself is never written by anyone who does not hold the lock
MOVING = ".studio-moving"   # the ending of a name a file steps aside under for a moment, when names go round in a ring
REMEMBER_SECOND = False     # Nicole, Nov 23: the second drive is asked each time. True brings back "Do this after
#                             every backup" (the report's tick box, --always, and a saved second drive used by itself)

# Every line here may be shown on the report's page, so none of them ever holds a path: a drive is its name.
# All ours, all drafts for Dustin and Nicole.
OUR_WORDS = {
    "no_records": "I can't find that backup's records. Is the drive your photos are on plugged in?",
    "unfinished": "That backup isn't finished yet, so there's nothing to make a second copy of. Finish the backup first.",
    "problems": "That backup stopped with a problem, so I won't copy it yet. Sort out what its report says first.",
    "sample": "That backup was a sample of the card, for a test, so it gets no second copy.",
    "no_place": "I can't see that drive right now. Is it plugged in?",
    "onto_card": "That is the memory card itself. A second copy belongs on a drive that never gets formatted.",
    "a_card": "That is a memory card. A second copy belongs on a drive that never gets formatted.",
    "inside": "That is inside the backup's own folder. Pick a different drive for the second copy.",
    "same_drive": ("That is the drive your photos are already on ({drive}). A copy there is not a second place: "
                   "if that drive fails, both are gone. Pick a different drive."),
    "no_room": ("Not enough room on {drive}: this backup is {need} and there is {free} free. "
                "Free up about {short}, or pick another drive."),
    "another_there": ("{drive} already has a folder with this backup's name, holding a different backup. "
                      "So nothing gets mixed up, I won't copy into it."),
    "folder_there": ("{drive} already has a folder called {folder} that isn't part of this second copy. So nothing "
                     "gets mixed up, I won't copy into it. Rename that folder, or pick another drive."),
    "unsorted": ("This backup's photos aren't sorted into shoots yet, and the second copy is laid out like your "
                 "shoots. Finish the backup first."),
    "mid_rename": ("One of this backup's shoots is part way through being renamed. Tell the Assistant, and once "
                   "that's finished the second copy can be made."),
    "mid_join": ("Shoots in this backup are part way through being put in one folder. Tell the Assistant, and once "
                 "that's finished the second copy can be made."),
    # D12: a rename that is finished, and a file of it that still can't be matched with the backup
    "rename_stands": ("After a rename, {n} file{s} in this backup could not be matched with the backup, so I won't make a "
                      "second copy yet. Tell the Assistant and it will take a look."),
    # T19: the backup's own notes (its list of files, where its photos are, its renames) are there and can't be read
    "notes_unreadable": ("I can't read this backup's own notes right now, so I haven't copied anything. Try again in a "
                         "moment. If I say this again, tell the Assistant."),
    "has_one": "This backup already has a second copy, on {drive}. Nothing to do.",
    "has_one_elsewhere": "This backup already has a second copy, on {drive}. I keep one second copy of a backup.",
    "busy": "A second copy is already being made. One at a time: try again when it's done.",
    "ready": "Ready: {n} files, {size}, to {drive}.",
    "copying": "Copying to {drive}: {done} of {total}.",
    "keep_card": "Keep your card in until this is done.",
    "done": "Second copy made on {drive}: {total} files, every one checked.",
    "like_main": " It has the same folders and photo names as {photos}.",
    "card_layout": ("This second copy was made the earlier way: its folders and names are the memory card's, "
                    "not your shoots'. Every file in it is checked all the same."),
    "from_drive": " It was made from the copy on {photos}, since the card wasn't in.",
    "some_from_drive": " {n} of them came from the copy on {photos}, since the card wasn't in for those.",
    "upright": " {n} video clip{s} the upright one{s2} from your drive.",
    "nothing_removed": "Nothing was removed. Press Make a second copy to carry on.",
    "stopped_dest": "{drive} stopped answering part way, at {done} of {total}. Is it still plugged in?",
    "stopped_full": "{drive} filled up part way, at {done} of {total}.",
    "stopped_photos": "The drive your photos are on stopped answering part way, at {done} of {total}. Is it still plugged in?",
    "stopped_readback": "A file did not read back from {drive} the way it was written, so I stopped at {done} of {total}. That drive may have a fault.",
    "stopped_killed": "The copy stopped before it finished, at {done} of {total}.",
    "stopped_folder": ("{drive} has a folder called {folder} that isn't part of this second copy, so I stopped at "
                       "{done} of {total}."),
    "differs": "{n} file{s} already on {drive} {are} different from your backup, so I left {them} alone.",
    "changed": "{n} photo{s} on your drive no longer match{es} what the backup recorded, so {they} {were} not copied.",
    "edited": ("{n} photo{s} on your drive {have} been changed since the backup (saved over, by an editing program for "
               "instance), so I can't make a checked copy of {them} from your drive. {They} {are} still on your drive. "
               "If the card still has {them}, put it in and press Make a second copy."),
    "edited_no_card": ("{n} photo{s} on {photos} {have} been changed since the backup (saved over, by an editing program "
                       "for instance), and the card isn't in, so I can't make a checked second copy from the drive alone. "
                       "Your photos on {photos} are still there. If the card still has them, put it in and press Make a "
                       "second copy. If the card has been formatted, this backup can't get a checked second copy any more."),
    "missing": "{n} photo{s} could not be found on your drive, so {they} {were} not copied.",
    "not_all": "{done} of {total} files are copied and checked so far.",
    "eject_wait": "A second copy is still being made from this card. It won't be long.",
    "missed": "Your second drive wasn't plugged in, so there's one copy for now. Plug it in and press Make a second copy.",
    "saved_unused": ("You had {drive} saved for a second copy after every backup. I ask each time now instead: "
                     "press Make a second copy whenever you want one."),
    "not_remembered": "(Not saved for every backup: the second drive is asked each time now.)",
    "follow_done": "Your second copy on {drive} has the same folders and names as {photos} again.",
    "follow_waiting": ("Your second copy on {drive} still has the folders and names from before. "
                       "Plug {drive} in and it will catch up."),
    "follow_busy": "A second copy is being made right now; it takes the new names itself before it finishes.",
    "follow_later": ("Your second copy on {drive} still has the folders and names from before. Another second copy "
                     "is being made right now; this one catches up as soon as that is done."),
    "follow_part_way": ("Your second copy on {drive} was part way through taking its new folders and names. "
                        "It finishes by itself in a moment."),
    "follow_problem": ("I couldn't give your second copy on {drive} the same folders and names as {photos}: {why} "
                       "Nothing was removed or written over. Tell the Assistant and it'll sort it out."),
    "follow_folder": "a folder called {folder} is already there that isn't part of the copy.",
    "follow_in_way": "something else already has a name one of its files should take.",
    "follow_gone": "{n} file{s} of the copy {are} not where {they} {were} left.",
    "follow_unproved": "{n} file{s} could not be proved the same after the move.",
    "follow_cant": "something unexpected stopped it.",
    "follow_notes": "I can't read this backup's own notes right now.",
    # ---- drive safety, Dec 23 (all ours, all drafts)
    # T38: the copy's own record is there and can't be read, and neither can the version before or the second
    # drive's own copy of it. Nothing is written.
    "record_unreadable": ("I can't read this second copy's own record right now, so I haven't changed anything. "
                          "Tell the Assistant."),
    "record_unreadable_made": ("I can't read this second copy's own record right now, so I can't tell whether it "
                               "still has the same folders and names as {photos}. Tell the Assistant."),
    # T39: the second drive stopped answering while the copy was taking its new names
    "follow_dropped": ("Your second copy on {drive} was part way through taking its new folders and names when "
                       "{drive} stopped answering. Plug {drive} back in and it will finish by itself."),
    "follow_dropped_why": "the drive stopped answering part way.",
    # T7: a drive is plugged in where the copy's drive used to be, and none of the copy's files are on it
    "follow_not_here": ("I can't find your second copy on the drive called {drive} that is plugged in right now, "
                        "so it still has the folders and names from before. If that is a different drive with the "
                        "same name, plug in the one that has the copy and it will catch up."),
    "follow_not_here_why": "this copy's files are not on the drive that is plugged in.",
    # D15: carrying on after a stop, what was already copied is read again first
    "rechecking": "Checking what was already copied to {drive} before carrying on: {done} of {total}.",
    # D2: the copy was made, its drive is plugged in, and the copy (or some of it) is not on it any more
    "lost_some": ("{n} of the {total} files in your second copy on {drive} {are} no longer there. "
                  "Press Make a second copy, pick {drive}, and I'll copy just what's missing."),
    # (only looked for where it was put: a folder they moved or renamed by hand is not "gone")
    "lost_all": ("I can't find your second copy on {drive} any more. If you moved or renamed its folders, put them back "
                 "as they were. If not, press Make a second copy to make a new one."),
    # a drive of that name is in, and it is not known to be the one the copy was made on (erasing a drive gives it a
    # new ID, so an erased drive and another drive of the same name look alike)
    "lost_other": ("I can't find your second copy on the {drive} that's plugged in. If you erased it, press Make a second "
                   "copy and pick it. If it's another drive with that name, plug in the right one."),
    "resized": ("{n} file{s} in your second copy on {drive} {have} been changed since {they} {were} copied, so "
                "{they} no longer match{es} your backup. I never write over {them}. To have your backup's own "
                "version there again, move {them} out of that folder, then press Make a second copy."),
    "lost_elsewhere": "This backup's second copy was made on {drive}, so I won't start another one here. {line}",
    # a photo they have taken off both drives: nothing is wrong with the copy, and there is nothing to copy
    "gone_both": ("{n} photo{s} of this backup {have} been deleted or moved from both {photos} and {drive} since, so "
                  "there is nothing to copy."),
    # D15: said when a file that no longer matched was moved out of the way and copied again
    "put_aside": (" {n} file{s} already there no longer matched your backup, so I copied {them} again. What was there "
                  "is kept in a hidden folder on {drive}."),
    # D22: a file of the copy that could not be proved the same after it took its new name
    "unproved_made": ("{n} file{s} in your second copy on {drive} could not be proved the same after taking "
                      "{their} new name{s}: {names}. Press Make a second copy, pick {drive}, and I'll copy {them} again."),
    "and_more": " and {n} more",
    # T1: a photo culled or moved out of its shoot's folder before the second copy was made
    "culled": "{n} photo{s} {have} been deleted or moved from your drive since the backup, so there was nothing to copy.",
    "culled_rest": "The other {n} {are} copied and checked.",
    # N18: another partition of the drive the photos are on
    "same_device": ("That is the same drive as your photos, under a second name. A copy there would not be a "
                    "second place. Pick a different drive."),
    # D5: the computer itself names a card reader (or a card slot) for that drive, and nobody has said yes to it yet.
    # The first line is the panel's, beside the drive; the second is added when the copy is asked for without a yes.
    "in_reader": "{drive} is in a card reader. Use it for your second copy only if it is a drive you never format.",
    "in_reader_say": " If it is, tell the Assistant.",
    # D7: said (in the run's own lines, not on the page) before the drive is asked to write down all it was handed
    "settling": "Making sure everything is written to {drive}...",
    # T32: a drive in the old FAT32 format
    "too_big": ("{drive} is formatted in a way that can't hold a file over 4 GB, and one file in this backup is {size}. "
                "Pick another drive."),
}


def say(msg):
    """Print, and never let a closed pipe stop a copy part way (as backup.py's)."""
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):   # unproven on a real PC
            raise
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


def plural(n, **forms):
    """The small words a count changes: s, are, them, they, were, es."""
    one = n == 1
    return {"n": f"{n:,}", "s": "" if one else "s", "s2": "" if one else "s", "are": "is" if one else "are",
            "have": "has" if one else "have", "They": "It" if one else "They", "their": "its" if one else "their",
            "them": "it" if one else "them", "they": "it" if one else "they", "were": "was" if one else "were",
            "es": "es" if one else "", **forms}


def write_whole(path, obj, prev=False, firm=False):
    """A record written whole or not at all: a scratch name of our own, then put in place.
    prev=True (the copy's own record, second-copy.json): the version before is kept beside it as
    second-copy.prev.json (record_file.write_whole: the same bytes in the record itself); firm=True also waits for
    the drive to have it. Only ever called with prev=True by whoever read the record first and holds this
    computer's one second-copy lock, so what is being saved is the newest there is: if the file on the drive will
    not open at that instant to be kept as the version before (a PC), it is saved the plain way, as before."""
    path = Path(path)
    if prev:
        try:
            record_file.write_whole(path, obj, prev=True, sync=firm)
            return
        except record_file.Busy:
            pass
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
        # a PC: the virus checker may hold a file just written for a few seconds, so it is given longer than
        # this_computer.replace's usual three (GitHub's Windows machines left one scratch copy behind, Dec 2)
        this_computer.replace(tmp, path, tries=60 if this_computer.WINDOWS else 25)
    except BaseException:
        for i in range(40 if this_computer.WINDOWS else 1):
            try:
                tmp.unlink()        # our own scratch copy, never the real file
                break
            except FileNotFoundError:
                break
            except OSError:
                time.sleep(0.05 * (i + 1) if i < 10 else 0.5)
        raise


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def read_back(path, default=None, wait=1.0):
    """(T19) A record of the backup's own that another script saves whole, with the version before beside it: that one when
    the record itself can't be read; `default` when neither can. Only for looking: never for what is saved back."""
    try:
        got, _ = record_file.read(path, missing=default, wait=wait)
        return got
    except OSError:
        return default


def notes_readable(studio):
    """(T19) Can the backup's list of files, its list of where each photo is, and the sort's log be read? False when one is
    there and can't be. Then "that photo is nowhere" and "every name is in line" are guesses, and neither is said."""
    return not any(record_file.cant_read(record_file.look(Path(studio) / name)[0])
                   for name in ("manifest.json", "index.json", "sort-log.json"))


def save_list(mpath, m):
    """Save the backup's own list of files (manifest.json). Since Dec 23 the backup keeps the version before beside it
    (manifest.prev.json), and that one stands in for a damaged list: where there is one, it is brought along (saved
    twice, so it says the same), or it would go on naming a second copy that is gone, or none where one is made. A
    backup from before then has no such file, and gets none here."""
    if record_file.prev_path(mpath).exists():
        write_whole(mpath, m, prev=True)
        write_whole(mpath, m, prev=True)
    else:
        write_whole(mpath, m)


# ---------------------------------------------------------------- the copy's own record (second-copy.json)

def mirror_name_of(studio, manifest):
    """The name a backup's second copy keeps its own hidden records under on the second drive."""
    studio = Path(studio)
    session = (manifest or {}).get("session") or (studio.parent.name if studio.name == "_studio" else studio.name)
    return this_computer.safe_name(session, limit=120)


def read_record(studio, places=(), wait=1.0):
    """(the copy's own record, how) for a backup's records folder. Never raises. how is
      "ok"          the record, as it is on the drive
      "missing"     there is none (and no version before): this backup has no second copy on record. rec is None
      "prev"        the record is there and can't be read (cut short, emptied), or is gone, and the version
                    before (second-copy.prev.json) reads fine: that one
      "mirror"      neither can be read, and the second drive's own copy of the record (keep_mirror_record) can,
                    is this backup's, and one of its files is really there: that one
      "busy"        the record would not open just now (another program has it, on a PC). rec is None
      "unreadable"  it is there, it can't be read, and nothing stands in for it. rec is None
    "busy" and "unreadable" are never "there is no second copy": the caller stops with a plain line and writes
    nothing (T38: read as "none", the copy disowned the folders it had made). A record read as "prev" or
    "mirror" may be a save behind: every file is found again by what is really on the drive (align, and the
    copy's own compare), never trusted. `places`: folders a second copy of this backup may be in (the place just
    pressed); the place the backup's own list names and every drive plugged in are looked at too."""
    studio = Path(studio)
    path = studio / RECORD
    try:
        rec, how = record_file.read(path, wait=wait)
    except record_file.Busy:
        return None, "busy"
    except record_file.Unreadable:
        rec, how = None, "unreadable"
    except OSError:
        return None, "busy"
    if how == "prev":
        _claim_going(studio, rec)
    if how != "unreadable":
        return rec, how
    manifest = read_json(studio / "manifest.json", {}) or {}
    files = manifest.get("files") or {}
    name = mirror_name_of(studio, manifest)
    tops = [str(p) for p in places if p] + ([str(manifest["second"])] if manifest.get("second") else [])
    try:
        tops += [str(v["path"]) for v in this_computer.volumes() if not v.get("system")]
    except Exception:  # noqa: BLE001  (a look for a stand-in never stops anything)
        pass
    seen = set()
    for top in tops:
        if top in seen:
            continue
        seen.add(top)
        state, got = record_file.look(Path(top) / MIRROR_RECORDS / name / RECORD, wait=0.2)
        if (state == "ok" and got.get("layout") == LAYOUT_MAIN and got.get("mirror") == name
                and isinstance(got.get("files"), dict) and set(got["files"]) <= set(files)
                and holds_copy(Path(top), got["files"], files, Names())):
            _claim_going(studio, got)
            return got, "mirror"
    return None, "unreadable"


def _claim_going(studio, rec):
    """A record that stands in for the real one may be one save behind, and that save may have been "this folder
    is this copy's own" (written before the folder is made). The note of the file being copied says which folder:
    it is only ever written after its folder was found free and put on record, so that folder is this copy's."""
    going = read_json(Path(studio) / GOING)
    if not (isinstance(rec, dict) and rec.get("layout") == LAYOUT_MAIN and isinstance(going, dict)):
        return
    rel = going.get("at")
    if not (isinstance(rel, str) and "/" in rel and same_place(str(going.get("place") or ""), str(rec.get("place") or ""))):
        return
    top = rel.split("/")[0]
    if top != MIRROR_RECORDS and not ours(rec, top):
        rec.setdefault("folders", []).append(top)


def save_record(studio, rec, rest=False, firm=False):
    """Save the copy's own record, the version before kept beside it. rest=True (the copy has stopped, finished
    or followed: nothing more is coming): saved twice, so the version before is the record itself, and a record
    that later can't be read is stood in for by one that says exactly the same."""
    path = Path(studio) / RECORD
    write_whole(path, rec, prev=True, firm=firm or rest)
    if rest:
        write_whole(path, rec, prev=True, firm=True)


# ---------------------------------------------------------------- drives, by name

def volume_of(path):
    """The plugged-in drive a folder is on (this_computer.volumes(): path, name, shown, free), or None when it
    is on none of them (the computer's own disk on a Mac, say)."""
    try:
        p = Path(path).expanduser().resolve()
    except OSError:
        p = Path(path).expanduser()
    best = None
    for v in this_computer.volumes():
        try:
            top = Path(v["path"]).resolve()
        except OSError:
            continue
        if p == top or top in p.parents:
            if best is None or len(str(top)) > len(str(Path(best["path"]).resolve())):
                best = v
    return best


def drive_name(path):
    """How to say which drive a folder is on, never a path: "LaCie Rugged", or "this Mac" for its own disk."""
    v = volume_of(path)
    if v and not v.get("system"):
        return v.get("shown") or v.get("name") or "that drive"
    return this_computer.drive_words(path) or f"this {this_computer.COMPUTER}"


def same_drive(a, b):
    """Are two folders on one drive? By the list of plugged-in drives when both are on it; else by the
    computer's own number for the disk each is on."""
    va, vb = volume_of(a), volume_of(b)
    if va and vb:
        return same_place(va["path"], vb["path"])
    try:
        return os.stat(backup._nearest(a)).st_dev == os.stat(backup._nearest(b)).st_dev
    except (OSError, TypeError):
        return False


def room_on(path):
    """Free bytes where the copy would go: the plugged-in drive's own figure when it is one of them, else
    asked of the folder itself. None when it cannot be told."""
    v = volume_of(path)
    if v and v.get("free"):
        return int(v["free"])
    return this_computer.free_bytes(backup._nearest(path) or path)


def within(inner, outer):
    try:
        i, o = Path(inner).expanduser().resolve(), Path(outer).expanduser().resolve()
    except OSError:
        return False
    key = lambda p: os.path.normcase(str(p))
    return any(key(q) == key(o) for q in (i, *i.parents))


# ---------------------------------------------------------------- who is copying right now

def running():
    """The second copy being made on this computer right now ({pid, studio, card, to_name}), or None.
    The lock says whether one is alive (the computer lets go of it when its holder dies); the note beside it
    says which. Where this computer has no such lock, the holder's own number is asked instead."""
    info = read_json(RUNNING)
    if not isinstance(info, dict):
        return None
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(LOCK, "a+", encoding="utf-8") as f:
            got = this_computer.try_lock(f, shared=True)
            if got:
                this_computer.unlock(f)
                return None                     # nobody holds it: that note is from a copy that has ended
            if got is None and not this_computer.still_running(info.get("pid")):
                return None
    except OSError:
        return None
    return info


def reading_card(card):
    """True while a second copy is being made that reads this very card (eject_card.py asks before it lets go).
    When one is running from this card and its record cannot be read just now, the answer is True: wait."""
    info = running()
    if not info or not info.get("card"):
        return False
    try:
        same = Path(info["card"]).resolve() == Path(card).resolve()
    except OSError:
        same = same_place(str(info["card"]), str(card))
    if not same:
        return False
    rec = read_json(Path(info.get("studio") or "") / RECORD)
    if not isinstance(rec, dict):
        return True
    return rec.get("state") == "copying" and rec.get("reading", "card") == "card"


def free_words(gb):
    """ "1.2 TB free", "350 GB free": how the report's panel says a drive's room."""
    return f"{gb / 1000:.1f} TB free" if gb >= 1000 else f"{gb:,} GB free"


def in_reader(place):
    """(D5) The line to show beside a drive the computer itself names a card reader for, until they have said once that
    it is a drive of theirs (studio_file.mark_asked, or mark_mine); else None. A drive that is only blank, small
    or called Untitled is not asked about."""
    import studio_file
    v = volume_of(place)
    if not v or v.get("system") or this_computer.removable(v) is not True:
        return None
    if studio_file.asked(v["path"]) or studio_file.mine(v["path"]):
        return None
    return OUR_WORDS["in_reader"].format(drive=v.get("shown") or v.get("name") or "That drive")


def offered_drives(studio):
    """The drives a second copy of this backup could go on, for the report's panel: every drive plugged in
    (studio_file.drives(): never the computer's own disk, a memory card or Time Machine), leaving out the drive
    the photos are on and the card. Each {"path", "name", "free"}; the page is only ever given name and free. A
    drive in a card reader that they have not said yes to (D5) also has "confirm": True and "line", the one plain
    line to show beside it: the press on it is their yes, and the copy is then started with --asked."""
    import studio_file
    studio = Path(studio)
    manifest = read_json(studio / "manifest.json", {}) or {}
    try:
        root, _ = locate(studio)
    except SystemExit:
        root = None
    out = []
    for d in studio_file.drives():
        if root is not None and (same_drive(root, d["path"]) or within(root, d["path"])
                                 or this_computer.same_device(root, d["path"]) is True):    # (N18: another partition of it)
            continue
        if manifest.get("source") and within(manifest["source"], d["path"]):
            continue
        row = {"path": d["path"], "name": str(d["name"]), "free": free_words(int(d.get("free_gb") or 0))}
        line = in_reader(d["path"]) if d.get("maybe_card") else None
        if line:
            row.update({"confirm": True, "line": line})
        out.append(row)
    return out


def missed(studio):
    """The line for the top of the report when the saved second drive was not plugged in for this backup
    (night.py wrote second-missed.json) and the backup still has no second copy; else None."""
    studio = Path(studio)
    if not (studio / MISSED).exists():
        return None
    manifest = read_json(studio / "manifest.json", {}) or {}
    if manifest.get("second"):
        return None
    note = read_json(studio / MISSED, {}) or {}
    if note.get("asked_each_time"):
        # a second drive was saved for every backup, and since Nov 23 it is asked each time: said once, on the
        # report of the first backup after that (night.py wrote the note), for as long as it has no second copy
        return str(note.get("words") or "") or None
    if note.get("there"):
        # the drive was plugged in and the copy was refused before a byte was written (night.py kept the words:
        # ours, from this file, never a path). A copy that started and stopped is said by status(), not here.
        return str(note.get("words") or "") or None if read_record(studio, wait=0.3)[1] == "missing" else None
    return OUR_WORDS["missed"]


# ---------------------------------------------------------------- where each file is on their drive now

def as_listed(keys):
    """(T15) A function from a place as another record spells it to the backup's list of files' own spelling of it: as it is
    when it is on the list; else the one entry that is the same name with its accents spelled another way
    (clips.spelled_on_list, which every part looks names up by). Never one of two."""
    on_list = clips.spelled_on_list(set(keys))
    return lambda rel: on_list(rel) or rel


def drive_places(root, studio, keys=()):
    """card path -> the places, relative to root, that file may be at now, likeliest first: where the index
    says the photo is (the sort, a rename and the settle are all followed there), where the sort and rename
    logs say a sidecar went, and its card path itself. With `keys` (the manifest's), a sidecar is also looked
    for beside its photo under the photo's name now, which is where the sort, a rename and a join all put it,
    whatever log they kept: that place comes FIRST for a sidecar, since a join keeps a log this does not read and
    an older log entry may by now name a place another shoot's sidecar has taken. The set-aside leftovers are
    looked for by the caller, in the records. A wrong guess can never copy wrong bytes (every file is checked
    against the backup's hash), but in a copy that looks like the photo drive the place also decides the NAME the
    copy gets, so when more than one place fits, on_main() takes the one whose hash is this file's.
    With `keys`, a photo whose name the drive spells another way than the card did (T15: an accent, on a Mac OS Extended
    drive) is put under the list of files' own spelling."""
    places, listed = {}, as_listed(keys)

    def add(key, rel):
        if key and rel:
            got = places.setdefault(key, [])
            rel = Path(rel).as_posix()
            if rel not in got:
                got.append(rel)

    photos = (read_back(studio / "index.json", {}) or {}).get("photos", [])
    for p in photos:
        add(listed(p.get("original") or p.get("file")), p.get("file"))
    now = {}
    for m in (read_back(studio / "sort-log.json", {}) or {}).get("moves", []):
        if m.get("from") and m.get("to"):
            now[listed(m["from"])] = m["to"]
    for entry in ((_logs(studio) or ({}, {}))[0]).get("renames") or []:
        step = {m.get("from"): m.get("to") for m in entry.get("moves", []) if m.get("from") and m.get("to")}
        for key, at in list(now.items()):
            if at in step:
                now[key] = step[at]
    for key, at in now.items():
        add(key, at)
    if keys:
        beside = {Path(listed(p["original"])).with_suffix("").as_posix(): p["file"]
                  for p in photos if p.get("original") and p.get("file")}
        for key in keys:
            photo = beside.get(Path(key).with_suffix("").as_posix())
            if photo and Path(key).suffix.lower() == ".xmp":
                rel = Path(photo).with_suffix(Path(key).suffix).as_posix()
                got = places.setdefault(key, [])
                if rel in got:
                    got.remove(rel)
                got.insert(0, rel)
    return places


def find_on_drive(key, size, root, studio, places):
    """The file on their drive that was `key` on the card, at its recorded size, or None."""
    cands = [root / rel for rel in places.get(key, [])]
    cands += [studio / "from-the-card" / key, root / key]
    for c in cands:
        try:
            if c.is_file() and c.stat().st_size == size:
                return c
        except OSError:
            continue
    return None


def there_but_changed(key, root, studio, places):
    """True when the photo IS on their drive where the records say, at another size: it has been saved over
    since the backup (Lightroom writing a rating into a JPEG, say). Said as changed, never as "could not be
    found" (Nov 19 review: that read as lost photos, and they were there)."""
    cands = [root / rel for rel in places.get(key, [])]
    cands += [studio / "from-the-card" / key, root / key]
    for c in cands:
        try:
            if c.is_file():
                return True
        except OSError:
            continue
    return False


# ---------------------------------------------------------------- a copy that looks like the photo drive

def main_view(root, studio, keys=()):
    """How this backup lies on the photo drive right now: the folder its paths are relative to, its records,
    the day folder's name when it has not settled ("" once it has), and where each file may be."""
    root, studio = Path(root), Path(studio)
    return {"root": root, "studio": studio, "prefix": root.name if studio.name == "_studio" else "",
            "places": drive_places(root, studio, keys)}


def on_main(key, entry, view):
    """Where this file of the backup is on the photo drive now, or None when it is nowhere the records know:
    {"kind": "shoot" (in a shoot's folder) or "aside" (set aside in the records by the sort),
     "rel": its place there, "src": the file itself when it is there at its recorded size (else None),
     "changed": it is there at another size (saved over since the backup)}."""
    size = entry.get("size")
    root, studio = view["root"], view["studio"]
    cands = [("shoot", rel, root / rel) for rel in view["places"].get(key, [])]
    cands.append(("aside", key, studio / "from-the-card" / Path(*key.split("/"))))
    other, fits, seen = None, [], set()
    for kind, rel, at in cands:
        if str(at) in seen:
            continue
        seen.add(str(at))
        try:
            if at.is_file():
                if at.stat().st_size == size:
                    fits.append((kind, rel, at))
                else:
                    other = other or (kind, rel)
        except OSError:
            continue
    if len(fits) > 1:
        # More than one place holds a file of this size (after a join, an older log may name a place that another
        # photo or sidecar has since taken). Size alone would put this file's copy under the other one's name:
        # the place whose hash is this file's is the one, and no two files are ever given the same place.
        hashes, claimed = view.setdefault("hashes", {}), view.setdefault("claimed", {})
        right = []
        for f in fits:
            try:
                if str(f[2]) not in hashes:
                    hashes[str(f[2])] = backup.sha256_of(f[2])
            except OSError:
                continue
            if hashes[str(f[2])] == entry.get("sha256"):
                right.append(f)
        if right:
            pick = next((f for f in right if claimed.get(str(f[2]), key) == key), right[0])
            claimed[str(pick[2])] = key
            fits = [pick]
    if fits:
        kind, rel, at = fits[0]
        return {"kind": kind, "rel": Path(rel).as_posix(), "src": at, "changed": False}
    if other:
        return {"kind": other[0], "rel": Path(other[1]).as_posix(), "src": None, "changed": True}
    return None


def _logs(studio):
    """(the backup's list of renames, its join log), each {} when there is none, read the way their own scripts read them
    (rename_shoot.the_log, join_shoots.the_log): a list that can't be read, or is gone beside a version before, is
    that version only when it agrees with the drive. None when either can't be told right now. Only looks."""
    studio = Path(studio)
    if not any(p.exists() for n in ("rename-log.json", "join-log.json")
               for p in (studio / n, record_file.prev_path(studio / n))):
        return {}, {}
    try:
        import join_shoots
        import rename_shoot
        try:
            root = locate(studio)[0]
        except (OSError, SystemExit):
            root = None
        return (rename_shoot.the_log(studio, root, look_only=True) or {}, join_shoots.the_log(studio, root, look_only=True) or {})
    except (Exception, SystemExit):  # noqa: BLE001  (join_shoots.Stop, rename_shoot.LogUnreadable: can't be read)
        return None


def _log_state(studio):
    """Can the backup's own rename and join logs be read? False when one is there and can't be (T34)."""
    return _logs(studio) is not None


def join_in_hand(studio):
    """True when a join or a rename of this backup is under way right now, or was cut off and has not been finished
    (join_shoots.half_done reads both logs, written before the first file moves); else False. Never raises. While
    it is True the photos are part way between two places: nobody may conclude that they are gone (T34).
    False too when a log can't be read just now (half_done says "stuck" of that as well): that is "can't tell",
    never "a join has to finish first", and not_in_place and changed_in_place answer None for it when it matters."""
    try:
        if not _log_state(studio):
            return False
        import join_shoots
        return join_shoots.half_done(studio) is not None
    except (Exception, SystemExit):  # noqa: BLE001  (not_in_place says "can't tell" for logs that can't be read)
        return False


def _part_way(studio):
    """While a join or a rename is in hand: {a place on the photo drive: [the places the file that was there may
    have got to]}, from the moves its log planned. In the order a file passes through them (a join: the
    gathering folder, then the joined folder; a rename: the renamed folder with the old file name, then the new
    name), so a file that moves on while this looks is met further along."""
    steps = {}

    def add(was, *now):
        got = steps.setdefault(was, [])
        got += [x for x in now if x != was and x not in got]

    for log, rows in zip(_logs(studio) or ({}, {}), ("renames", "joins")):
        for e in (log.get(rows) if isinstance(log, dict) and isinstance(log.get(rows), list) else []):
            if not isinstance(e, dict):
                continue
            moves = [m for m in (e.get("moves") if isinstance(e.get("moves"), list) else [])
                     if isinstance(m, dict) and isinstance(m.get("from"), str) and isinstance(m.get("to"), str)]
            if e.get("finished") and all(m.get("moved") or m.get("gone") for m in moves):
                continue
            for m in moves:
                was, to = Path(m["from"]), Path(m["to"])
                if len(was.parts) < 2 or len(to.parts) < 2:
                    continue
                if isinstance(e.get("staging"), str) and e["staging"]:
                    mid = Path(e["staging"], *to.parts[1:])
                else:
                    mid = Path(to.parts[0], *was.parts[1:])
                add(was.as_posix(), mid.as_posix(), to.as_posix())
    return steps


def not_in_place(root, studio):
    """(how many of this backup's files are nowhere the records say they are on the photo drive, how many it
    has). A look only: names and sizes, nothing is read or changed. A photo saved over since the backup (another
    size) is still there and counts as in place. Used before a card is called "already backed up": the card
    ledger and the hidden records are not proof that one photo is still on the drive (Nov 23 review: the shoot
    folders had been moved away by hand, and the card was called safe to format with no photo looked for).

    None when it can't be told (T34): the backup's list of files can't be read or is empty, or files seem gone
    and a record that would say where they went (a rename's or a join's log, the list of where each photo is, the
    sort's log) can't be read. Never (0, 0) for that: "I
    can't tell" is neither "all there" nor "gone". While a join or a rename is in hand (join_in_hand), a file
    that is half way is looked for at its old place, on the way, and at its new one, so it is never counted gone."""
    root, studio = Path(root), Path(studio)
    try:
        manifest, _ = record_file.read(studio / "manifest.json")
    except OSError:
        return None
    files = (manifest or {}).get("files")
    if not isinstance(files, dict) or not files:
        return None

    def missing(keys):
        view, steps = main_view(root, studio, list(files)), _part_way(studio)
        out = []
        for key in keys:
            rels = list(view["places"].get(key, []))
            for rel in rels:                    # (rels grows: a file may be on its way through more than one)
                rels += [x for x in steps.get(rel, []) if x not in rels]
            cands = [root / rel for rel in rels] + [studio / "from-the-card" / Path(*key.split("/"))]
            if studio.name == "_studio":
                cands.append(root / Path(*key.split("/")))      # not sorted yet: still at its card path in the day folder
            if not any(_is_file_exactly(c) for c in cands):
                out.append(key)
        return out

    gone = missing(files)
    if gone:
        if not _log_state(studio) or not notes_readable(studio):
            return None
        gone = missing(gone)        # once more, by the records as they are now: a rename or a join may have moved on meanwhile
    return len(gone), len(files)


def _is_file_exactly(path):
    """Is there a file with exactly this name (the folder's own listing, never a case-blind look)? A drive may
    spell an accent its own way (T15: "\u00e9" kept as one letter comes back from a Mac OS Extended drive as e and an
    accent): when the drive answers to the name and lists it in the other spelling, that is the file."""
    try:
        if not path.is_file():
            return False
        names = os.listdir(path.parent)
    except OSError:
        return False
    return path.name in names or this_computer.name_key(path.name) in {this_computer.name_key(n) for n in names}


HOUR = 3600
TIME_SLACK = 2.0        # seconds: a FAT drive keeps a file's time to the nearest two


def _same_time(a, b):
    """Are two file times the same moment? Within two seconds, or whole hours apart (up to 14): a card or a drive
    that keeps its times as the clock on the wall read them gives other hours after a trip or a clock change."""
    d = abs(a - b)
    return d <= 14 * HOUR + TIME_SLACK and min(d % HOUR, HOUR - d % HOUR) <= TIME_SLACK


def damaged_files(root, studio, card=None):
    """The files changed_in_place counts as damaged, by the backup's own names for them. [] when it can't be told."""
    keys = []
    _changed_in_place(root, studio, card, keys)
    return keys


def changed_in_place(root, studio, card=None):
    """(D8) Of this backup's files that are where they belong on the photo drive at another size than the backup
    recorded: {"saved_again": how many the photographer has saved again since (the file's time changed, and to
    one after the backup finished), "damaged": how many nobody saved (the file is empty, or its time is still the
    one it was copied with, by the card's own file when `card`, the top of the card, is given and by the time the
    sort put on record)}. A file whose time is not later than the backup is never taken for an edit.

    None when it can't be told: the list of files can't be read or is empty, a join or a rename is part way, a
    folder would not list, or a file's time says nothing because the backup's own finish is not on record. A look
    only: names, sizes and times; nothing is read or changed. A file that is not there at all is not_in_place's."""
    return _changed_in_place(root, studio, card, [])


def _changed_in_place(root, studio, card, bad):
    """changed_in_place, with the damaged files' names added to `bad`."""
    root, studio = Path(root), Path(studio)
    try:
        manifest, _ = record_file.read(studio / "manifest.json")
    except OSError:
        return None
    files = (manifest or {}).get("files")
    if not isinstance(files, dict) or not files or not _log_state(studio) or join_in_hand(studio) or not notes_readable(studio):
        return None
    try:
        finished = datetime.fromisoformat(str(manifest.get("finished"))).timestamp()
    except (ValueError, OverflowError, OSError):
        finished = None
    listed = as_listed(files)
    copied = {}             # the time each file had when the sort moved it (its copy still had the card's)
    for m in (read_back(studio / "sort-log.json", {}) or {}).get("moves", []):
        if isinstance(m, dict) and isinstance(m.get("ident"), list) and len(m["ident"]) == 3:
            copied[listed(m.get("from"))] = m["ident"][2] / 1e9
    view, names = main_view(root, studio, list(files)), Names()
    out, unsure = {"saved_again": 0, "damaged": 0}, False
    odd, whole_hours = [], {}       # the files at another size; how many whole hours off this drive's good files read

    def on_record(key):
        """The times this file is known to have had: by the sort's record, and by the card's own file."""
        got = {"sort": copied[key]} if key in copied else {}
        if card is not None:
            try:
                got["card"] = os.stat(Path(card) / Path(*key.split("/"))).st_mtime
            except OSError:
                pass
        return got

    def nobody_saved(mtime, known):
        """Is this file's time still one it is known to have had? Whole hours off counts only by as many as this drive's
        good files are off too: a photo saved again the same evening may by chance be whole hours after it was
        taken (about one in 900), and that is an edit, not damage."""
        for source, x in known.items():
            seen = whole_hours.get(source)
            if (any(abs(mtime - x - h * HOUR) <= TIME_SLACK for h in seen) if seen
                    else abs(mtime - x) <= TIME_SLACK or (_same_time(mtime, x) and finished is not None and mtime < finished)):
                return True
        return False

    looked = 0
    for key, entry in files.items():
        cands = [root / rel for rel in view["places"].get(key, [])] + [studio / "from-the-card" / Path(*key.split("/"))]
        if studio.name == "_studio":
            cands.append(root / Path(*key.split("/")))
        # the likeliest place that has it, and no other: an older log may name a place another photo has since taken
        at = next((c for c in cands if names.exact(c)), None)
        if at is None:
            continue
        try:
            st = os.stat(at)
        except OSError:
            unsure = True
            continue
        if st.st_size == entry.get("size"):
            if looked < 20:                 # (a few are enough: a drive's hours are off for all of its files or for none)
                looked += 1
                for source, x in on_record(key).items():
                    if _same_time(st.st_mtime, x):
                        whole_hours.setdefault(source, set()).add(round((st.st_mtime - x) / HOUR))
            continue
        odd.append((key, st))
    for key, st in odd:
        if st.st_size == 0 or nobody_saved(st.st_mtime, on_record(key)):
            bad.append(key)
        elif finished is None:
            unsure = True
        elif st.st_mtime >= finished:
            out["saved_again"] += 1
        else:
            bad.append(key)
    out["damaged"] = len(bad)
    if names.failed or (unsure and not out["damaged"]):
        return None
    return out


def mirror_rel(loc, view, mirror_name):
    """A file's place on the second drive, from its place on the photo drive: the same shoot folder and name
    (inside the day folder too, while the backup has not settled); what the sort set aside goes in the mirror's
    own hidden records, as it sits in the backup's hidden records on the photo drive."""
    if loc["kind"] == "aside":
        return f"{MIRROR_RECORDS}/{mirror_name}/from-the-card/{loc['rel']}"
    return (view["prefix"] + "/" if view["prefix"] else "") + loc["rel"]


def fold(name):
    """A name as a drive that ignores capital letters, and spells an accent either way, would compare it."""
    return unicodedata.normalize("NFC", str(name)).casefold()


class Names:
    """What is in each folder, by name, read from the folder's own listing (never exists(), which says yes to
    another spelling on a drive that ignores capital letters) and kept in step as files are moved."""

    def __init__(self):
        self.dirs = {}
        self.failed = set()     # folders that are there and would not list (T39): the drive is not answering

    def of(self, folder):
        k = str(folder)
        if k not in self.dirs:
            try:
                got = {}
                for n in os.listdir(folder):
                    got.setdefault(fold(n), []).append(n)
                self.dirs[k] = got
            except (FileNotFoundError, NotADirectoryError):
                self.dirs[k] = None          # no such folder (yet)
            except OSError:
                self.dirs[k] = None          # there, and it would not list: never read as "nothing is in it"
                self.failed.add(k)
        return self.dirs[k]

    def answering(self, top):
        """Can the drive be listed right now? Asked afresh of the copy's own top folder. False when it can't (the
        drive was pulled, or stopped answering), or when any folder looked at since would not list: then "that
        name is not there" was never an answer, and nothing may be concluded from it (T39)."""
        self.dirs.pop(str(top), None)
        return self.of(top) is not None and not self.failed

    def has(self, path):
        """The name, as it is spelled there, of whatever holds this name in its folder (in any spelling), or None.
        On a drive that tells capital letters apart more than one may: this very spelling when it is there."""
        path = Path(path)
        got = (self.of(path.parent) or {}).get(fold(path.name)) or []
        key = this_computer.name_key(path.name)
        return next((n for n in got if n == path.name), None) or next((n for n in got if this_computer.name_key(n) == key), None) \
            or (got[0] if got else None)

    def apart(self, a, b):
        """(D21) Are these two spellings of one name, in one folder, two separate files (or folders) there? Asked of
        the drive's own listing, never worked out from the spelling: a drive that tells capital letters apart
        can hold "garcia_1.JPG" and "Garcia_1.JPG", and to rename one to the other would write over it."""
        a, b = Path(a), Path(b)
        if a.parent != b.parent or fold(a.name) != fold(b.name):
            return False
        here = (self.of(a.parent) or {}).get(fold(a.name)) or []
        return len(here) > 1 and not this_computer.same_entry(a, b, here)

    def exact(self, path):
        """True only when this very name, letter for letter, is in its folder (an accent may be spelled either
        way on a Mac, as rename_shoot.on_disk allows)."""
        got = self.has(path)
        if got is None:
            return False
        name = Path(path).name
        return got == name or (not this_computer.WINDOWS and unicodedata.normalize("NFC", got) == unicodedata.normalize("NFC", name))

    def moved(self, src, dst):
        src, dst = Path(src), Path(dst)
        a = self.of(src.parent)
        if a is not None:
            left = [n for n in a.pop(fold(src.name), []) if this_computer.name_key(n) != this_computer.name_key(src.name)]
            if left:
                a[fold(src.name)] = left
        b = self.of(dst.parent)
        if b is None:
            self.dirs[str(dst.parent)] = b = {}
        b.setdefault(fold(dst.name), []).append(dst.name)

    def forget(self):
        self.dirs = {}


def proved(path, ident, entry):
    """Is the file at path the very file that was moved there? By its identity on the drive (the same file
    number, size and modified time as just before the move: a rename never rewrites a byte), and when that
    cannot prove it (a drive that numbers no file, or a move made by a run that was cut off), by reading it in
    full against the hash the backup recorded. Never a pass without one or the other."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    if ident and ident[0] and [st.st_ino, st.st_size, st.st_mtime_ns] == list(ident):
        return True
    try:
        return st.st_size == entry.get("size") and backup.sha256_of(path) in hashes_of(entry)
    except OSError:
        return False


def reads_as(path, entry):
    """Does the file at path, read in full, hold what the backup recorded? True or False; None when it could not
    be read (which says nothing about what is in it). A video clip the backup turned upright after this copy was made is
    still the card's own clip here, sideways: right, never damaged (hashes_of)."""
    try:
        if os.stat(path).st_size != entry.get("size"):
            return False
        return backup.sha256_of(path) in hashes_of(entry)
    except OSError:
        return None


def sound(r):
    """Is this file of the copy on record as copied and checked? Not when a rename left it unproved (D22). Before Dec
    23 such a file kept "ok": True beside "unproved": True, and the next follow said all was well."""
    return bool(r) and bool(r.get("ok")) and not r.get("unproved")


def unproved_words(rec, drive):
    """The line that names the files of the copy that could not be proved after a move (D22), or ""."""
    bad = sorted(Path(r.get("at") or k).name for k, r in (rec.get("files") or {}).items()
                 if isinstance(r, dict) and r.get("unproved"))
    if not bad:
        return ""
    names = ", ".join(bad[:3]) + (OUR_WORDS["and_more"].format(n=f"{len(bad) - 3:,}") if len(bad) > 3 else "")
    return OUR_WORDS["unproved_made"].format(drive=drive, names=names, **plural(len(bad)))


def same_ident(path, ident):
    """Is the file at path the one that had this identity (file number, size, modified time)? Never a guess:
    False when there is no identity to go by."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    return bool(ident and ident[0]) and [st.st_ino, st.st_size, st.st_mtime_ns] == list(ident)


def same_hash(path, entry):
    """Is the file at path, read in full, the one the backup recorded (a clip turned upright since: either way up)?"""
    try:
        return os.stat(path).st_size == entry.get("size") and backup.sha256_of(path) in hashes_of(entry)
    except OSError:
        return False


def unlocked(do, src):
    """(T2) Do a move of one of this copy's own files. A copy made before Dec 23 took a photo's Protect mark along, and a
    Mac will not rename a locked file: every follow then stopped there for good. When the drive refuses and the file
    carries that mark, the mark comes off this copy and the move is tried once more (as the sort does)."""
    try:
        return do()
    except (this_computer.HeldOpen, FileExistsError):
        raise
    except PermissionError:
        if not this_computer.clear_lock_mark(src):
            raise
    return do()


def place_key(rel):
    return "/".join(fold(x) for x in Path(rel).parts)


def unit_of(rel, prefix):
    """The shoot's own folder in a place on the drive: the first folder, or the first inside the day folder
    while the backup has not settled. None for a file that sits in no folder, or in the hidden records."""
    parts = Path(rel).parts
    depth = len(Path(prefix).parts) if prefix else 0
    if not parts or parts[0] == MIRROR_RECORDS or len(parts) <= depth + 1:
        return None
    return "/".join(parts[:depth + 1])


def ours(rec, top):
    return fold(top) in {fold(x) for x in rec.get("folders") or []}


PROOF_TRIES = 3     # how many files that are there under the right name and size, and read as something else,
#                     are tried before a folder is said not to hold the copy


def holds_copy(place, recs, files, names, keys=None, also=()):
    """Is this copy really in this folder (T7: a copy used to be known only by its drive's path, so another
    drive plugged in under the same name had its folders renamed)? True when at least one of the copy's files is
    there under the exact name on record, at its size, and reads in full as the hash the backup recorded. A
    look and a read; nothing is changed. The smallest file is read first (one small read on an ordinary day), a
    photo in a shoot's folder before a camera's own small file in the hidden records, and after PROOF_TRIES files
    that read as something else the answer is no. `keys`: only these files (one shoot's folder); `also`: more
    (key, place) pairs to look at, for a file a cut-off run's log says may have got further than the record."""
    place = Path(place)
    cands = [(k, (recs.get(k) or {}).get("at")) for k in (recs if keys is None else keys)
             if k in files and (recs.get(k) or {}).get("ok") and (recs.get(k) or {}).get("at")]
    cands += [(k, rel) for k, rel in also if k in files and isinstance(rel, str) and rel]
    cands = [c for c in cands if (files[c[0]].get("size") or 0) > 0 and files[c[0]].get("sha256")]
    cands.sort(key=lambda c: (Path(c[1]).parts[0] == MIRROR_RECORDS, files[c[0]]["size"], c[1]))
    tried, seen = 0, set()
    for k, rel in cands:
        if (k, rel) in seen:
            continue
        seen.add((k, rel))
        p = place / Path(*rel.split("/"))
        try:
            if not names.exact(p) or os.stat(p).st_size != files[k]["size"]:
                continue
        except OSError:
            continue
        if same_hash(p, files[k]):
            return True
        tried += 1
        if tried >= PROOF_TRIES:
            break
    return False


def rec_place(rec):
    """The folder a copy's record says the copy is in: the place itself for a copy that looks like the photo
    drive; for the earlier kind, the folder its own folder (named for the backup) sits in. None when unknown."""
    if not isinstance(rec, dict):
        return None
    if rec.get("place"):
        return Path(rec["place"])
    if not rec.get("to"):
        return None
    return Path(rec["to"]) if rec.get("layout") == LAYOUT_MAIN else Path(rec["to"]).parent


def place_now(rec):
    """Where this copy's place is today, or None when its drive is not plugged in (T7). By the drive's own ID
    when the record has it (where.today): the same drive under another path ("LaCie 1") is found, and another
    drive sitting at the recorded path, when its own ID can be read and differs, is not taken for it. A record
    with no ID goes by its path, as before."""
    was = rec_place(rec)
    if was is None:
        return None
    note = rec.get("drive") if isinstance(rec.get("drive"), dict) else None
    try:
        now = today(str(was), note)
        return now if now is not None and now.is_dir() else None
    except OSError:
        return None


def same_copy_place(rec, place):
    """Is `place` (a folder on a drive plugged in now) where this record's copy is? By the drives' own IDs when
    the record has one and the drive there says its own (T7: the same drive under another path is the same
    copy, and another drive at the same path is not); otherwise by the path, as before."""
    was = rec_place(rec)
    if was is None:
        return False
    note = rec.get("drive") if isinstance(rec.get("drive"), dict) else None
    now = drive_note(place)
    if note and note.get("id") and now and now.get("id"):
        return str(note["id"]) == str(now["id"]) and place_key(note.get("rel") or "") == place_key(now.get("rel") or "")
    return same_place(str(was), str(place))


def note_drive(rec, place):
    """Put on record which drive this copy is on: its own ID, its name, and the copy's place on it (T7). An ID
    already on record is never forgotten because the drive can't say its own just now."""
    note = drive_note(place)
    if note and (note.get("id") or not (rec.get("drive") or {}).get("id")):
        rec["drive"] = note


def align(place, mirror_name, view, studio, rec, files, save, was=None):
    """Give the files of this copy that are already on the second drive the folders and names the photo drive
    has now. Returns {"moved", "problems" (plain words, never a path), "gone", "unproved"}, and, when it stopped
    for one of these two reasons, "dropped": True (the drive stopped answering part way, T39: nothing is
    concluded from a folder that would not list, and the copy's list of its own folders is as it was) or
    "not_here": True (a drive is at this place and none of the copy's files could be proved to be on it, T7:
    nothing was moved, and neither the record nor the log was changed). "only_unproved": True when all that is
    wrong is files that could not be proved after a move (D22): each is on record as not checked ("ok": False,
    "unproved": True) until it is read and found right, or copied again. `was`: the path the record knows the
    place by, when the same drive is plugged in under another one today.

    Renames on the second drive only. A whole shoot folder that only changed its name goes in one step, as on
    the photo drive; then each file whose name differs. Everything is written to the follow log before it is
    done, checked against the folders' own listings, and nothing is ever taken over: a name that is in use by
    something that is not this copy's stops the run before a file moves. Names that go round in a ring (photo 3
    takes photo 5's name and photo 5 takes photo 3's, after a join) step aside under a name of their own first.
    Safe to run twice; a run that was cut off is finished here, from the log and from what is really there."""
    place = Path(place)
    names = Names()
    out = {"moved": 0, "problems": [], "gone": 0, "unproved": 0}
    recs = rec.setdefault("files", {})
    rec.setdefault("folders", [])
    unproved = [k for k, r in recs.items() if r.get("unproved") and r.get("at") and k in files]
    for k in unproved:              # (D22: a record from before Dec 23 says "ok" of such a file as well)
        recs[k]["ok"] = False
    keys = [k for k, r in recs.items() if r.get("ok") and r.get("at") and k in files]
    was_prefix = rec.get("prefix") or ""
    log_path = Path(studio) / FOLLOW_LOG
    log = read_json(log_path)
    if not isinstance(log, dict) or not isinstance(log.get("runs"), list):
        log = {"runs": []}
    idents = {}
    dirty = False               # the record changed here and is not saved yet
    log_dirty = False           # the log changed here and is not written yet
    changed = set()             # the files whose place on the second drive this run changed
    proven = [False]            # one of this copy's files has been read here and is the backup's (T7)

    def at(k):
        return recs[k]["at"]

    def here(p):
        """Is a path a log or a note kept the place this copy is in (under the path it has today, or the one
        the record knows it by)?"""
        return same_place(str(p or ""), str(place)) or (was is not None and same_place(str(p or ""), str(was)))

    def dropped():
        """The second drive stopped answering (T39). What could not be listed is never read as "not there": no
        file is called gone, no folder leaves the copy's list of its own folders, and the run in the log is left
        unfinished, so the next follow picks it up from the log and from what is really on the drive. The record
        is saved only where a file really moved."""
        out.update({"problems": [OUR_WORDS["follow_dropped_why"]], "gone": 0, "dropped": True, "moved": len(changed)})
        try:
            if changed or dirty:
                save()
            if changed:                 # (never for a cut-off run only marked "picked up" in memory: with the drive
                write_whole(log_path, log)   # not answering, its files were not looked for, and its log must stand)
        except OSError:
            pass
        return out

    def not_here():
        """None of this copy's files could be proved to be in this place (T7): another drive under the same
        name, or the copy is no longer on this one. Nothing is moved and nothing is written."""
        out.update({"problems": [OUR_WORDS["follow_not_here_why"]], "gone": 0, "not_here": True, "moved": 0})
        return out

    def prove(only=None, also=()):
        if holds_copy(place, recs, files, names, keys=only, also=also):
            proven[0] = True
            return True
        return False

    def standing():
        """(D22) The files that are still not proved are said every time, not once: added to what is wrong."""
        n = sum(1 for r in recs.values() if r.get("unproved"))
        out["problems"] = [w for w in out["problems"] if w != OUR_WORDS["follow_unproved"]]
        if n:
            out["only_unproved"] = not out["problems"]
            out["problems"].append(OUR_WORDS["follow_unproved"].format(**plural(n)))

    if not names.answering(place):
        return dropped()
    if not notes_readable(studio):
        # (T19) where the photos are now can't be read: with no names to compare, "the same folders and names again" would
        # be said of a copy that is behind. Nothing is moved and nothing is written.
        out["problems"] = [OUR_WORDS["follow_notes"]]
        return out

    # A copy killed in the moment between a file landing under its name and the record hearing of it: the note
    # written before that file's first byte says which file and where. When it is there, in one of this copy's
    # own folders, and its hash is the backup's, it is this copy's file: on record now, so it takes a new name
    # with the others instead of staying behind under the old one.
    going = read_json(Path(studio) / GOING)
    if isinstance(going, dict) and here(going.get("place")):
        k, rel = going.get("key"), going.get("at")
        if (k in files and isinstance(rel, str) and rel and not (recs.get(k) or {}).get("ok")
                and (Path(rel).parts[0] == MIRROR_RECORDS or ours(rec, Path(rel).parts[0]))
                and not any(r.get("ok") and r.get("at") and place_key(r["at"]) == place_key(rel) for r in recs.values())
                and names.exact(place / rel) and same_hash(place / rel, files[k])):
            recs[k] = {"ok": True, "from": "there", "note": "found where a copy that was cut off had left it", "at": rel}
            dirty = True
            proven[0] = True
    keys = [k for k, r in recs.items() if r.get("ok") and r.get("at") and k in files]

    # Before a cut-off run's log is acted on (and marked picked up): is this copy really here (T7)? A file of
    # that run may be further along than the record says, so the places its log names are looked at too.
    cut = [r for r in log["runs"] if isinstance(r, dict) and not r.get("finished") and here(r.get("place"))]
    if cut and keys:
        also = []
        for r in cut:
            for m in (r.get("moves") if isinstance(r.get("moves"), list) else []):
                if isinstance(m, dict) and m.get("key") in recs:
                    also += [(m["key"], m.get(x)) for x in ("to", "via", "from")]
            for f in (r.get("folders") if isinstance(r.get("folders"), list) else []):
                if isinstance(f, dict) and f.get("from") and f.get("to"):
                    also += [(k, f["to"] + at(k)[len(f["from"]):]) for k in keys
                             if at(k) == f["from"] or at(k).startswith(f["from"] + "/")]
        if not prove(also=also):
            return dropped() if not names.answering(place) else not_here()

    # a run that was cut off: where its log says a file may have got to is looked at first
    for run in log["runs"]:
        if run.get("finished") or not here(run.get("place")):
            continue
        for f in run.get("folders", []):
            if names.exact(place / f["to"]) and not names.exact(place / f["from"]):
                if not ours(rec, Path(f["to"]).parts[0]):
                    rec["folders"].append(Path(f["to"]).parts[0])     # this copy's own folder, under the name the log gave it
                for k in keys + unproved:       # (a file left unproved went along inside its folder: D22)
                    if at(k) == f["from"] or at(k).startswith(f["from"] + "/"):
                        recs[k]["at"] = f["to"] + at(k)[len(f["from"]):]
                        dirty = True
        # Where did each file of that run get to? Never answered by "something has that name": when names were
        # changing hands (a ring after a join, or one photo taking the name another had), the name a file left
        # may hold ANOTHER file by now. Each file is found by its own identity on the drive as the log kept it
        # (a rename never changes it), and, where that cannot say, by its hash; and no two files are ever put on
        # record at one place.
        moves = [m for m in (run.get("moves") if isinstance(run.get("moves"), list) else [])
                 if isinstance(m, dict) and (m.get("key") in keys or m.get("key") in unproved)]
        claimed, found = {}, {}
        for by_hash in (False, True):
            for m in moves:
                k = m["key"]
                if k in found:
                    continue
                if m.get("ident"):
                    idents[k] = m["ident"]
                for step in (m.get("to"), m.get("via"), at(k), m.get("from")):
                    if not step or place_key(step) in claimed or not names.exact(place / step):
                        continue
                    if same_hash(place / step, files[k]) if by_hash else same_ident(place / step, m.get("ident")):
                        found[k] = step
                        claimed[place_key(step)] = k
                        break
        for k, step in found.items():
            if at(k) != step:
                recs[k]["at"] = step
                dirty = True
        # A run killed in the instant between a file getting its new name and losing its old one leaves that
        # one file under both names (Nov 23 review: 901 names for 900 files, "the same again" said all the same,
        # and a later rename was blocked for good by the leftover name). Where an earlier name of the move is
        # another name of the very same file, that old name goes; the file stays, under the name found above.
        for m in moves:
            step = found.get(m["key"])
            for other in (m.get("from"), m.get("via"), m.get("to")):
                if step and other and place_key(other) != place_key(step) and names.exact(place / other):
                    try:
                        if this_computer.drop_old_name(place / other, place / step):
                            names.forget()
                    except OSError:
                        pass
        run["finished"] = datetime.now().isoformat(timespec="seconds") + " (cut off; picked up by a later run)"
        log_dirty = True

    # (D22) A file an earlier move left unproved is read once more. Right after all (it could not be read that
    # day, say): it is the copy's again. Wrong: it stays not checked, and is not read again while it is the very
    # file that was found wrong. It is copied afresh when Make a second copy is pressed.
    for k in unproved:
        p, r = place / at(k), recs[k]
        if not names.exact(p):
            continue
        ident = backup.identity(p)
        if r.get("left") is not None and r["left"] == ident:
            continue
        got = reads_as(p, files[k])
        if got:
            for x in ("unproved", "left", "note"):
                r.pop(x, None)
            r["ok"] = True
            keys.append(k)
            proven[0] = dirty = True
        elif got is False:
            r["left"] = ident
            dirty = True

    # Never two files on record at one place (a record left that way by a run cut off before Nov 23's fix, or a
    # file that could not be found above). The file that IS there, by its hash, keeps the place; another that
    # claims it is looked for where it should be by now, and failing that is said as not where it was left: the
    # file that is there is never moved in its name.
    lost = set()
    by_place = {}
    for k in keys:
        by_place.setdefault(place_key(at(k)), []).append(k)
    for ks in by_place.values():
        if len(ks) < 2:
            continue
        holder = next((k for k in ks if same_hash(place / at(k), files[k])), None)
        for k in ks:
            if k != holder:
                lost.add(k)
    if lost:
        taken = {place_key(at(k)) for k in keys if k not in lost}
        for k in sorted(lost):
            loc = on_main(k, files[k], view)
            to = mirror_rel(loc, view, mirror_name) if loc is not None else None
            if to and place_key(to) not in taken and names.exact(place / to) and same_hash(place / to, files[k]):
                recs[k]["at"] = to
                taken.add(place_key(to))
                lost.discard(k)
                dirty = True
    if dirty:
        save()                  # the record first: the log is only marked picked-up once the record knows
        dirty = False

    want = {}
    for k in keys:
        if k in lost:
            continue
        loc = on_main(k, files[k], view)
        if loc is not None:           # (not on the photo drive just now: its copy stays where it is)
            want[k] = mirror_rel(loc, view, mirror_name)
    # (D22) A file still not proved takes its new name with the others, and stays on record as not checked. Left where
    # it was, it sat on a name another photo needed (names going round after a join), and every later follow, and the
    # very press that copies it afresh, stopped there. One that is not there, or whose place another file has, stays out.
    taken = {place_key(at(k)) for k in keys if k not in lost}
    for k in unproved:
        if recs[k].get("unproved") and place_key(at(k)) not in taken and names.exact(place / at(k)):
            taken.add(place_key(at(k)))
            loc = on_main(k, files[k], view)
            if loc is not None:
                want[k] = mirror_rel(loc, view, mirror_name)
    diffs = [k for k in want if at(k) != want[k]]
    if not names.answering(place):
        return dropped()        # (what "is not there" above was a drive that had stopped answering)
    if lost:
        out["gone"] += len(lost)
    if diffs and not proven[0] and not prove():
        # Something is to be moved, and not one of this copy's files could be proved to be here: this is not
        # the drive the copy is on (or the copy has gone from it). Nothing on it is renamed.
        return dropped() if not names.answering(place) else not_here()
    if not diffs:
        if rec.get("prefix") != view["prefix"] and not lost:
            rec["prefix"] = view["prefix"]
            save()
        if log_dirty:
            write_whole(log_path, log)
        if lost:
            out["problems"].append(OUR_WORDS["follow_gone"].format(**plural(len(lost))))
        standing()
        return out

    run = {"place": str(place), "started": datetime.now().isoformat(timespec="seconds"), "folders": [], "moves": []}
    log["runs"].append(run)
    for old in log["runs"][:-FOLLOW_KEPT]:       # older runs keep their counts, not every line
        if isinstance(old.get("moves"), list):
            old["moves"] = len(old["moves"])
    place_dev = os.stat(place).st_dev

    def stop(words, **count):
        if words not in out["problems"]:
            out["problems"].append(words)
        for name, n in count.items():
            out[name] += n

    def theirs(top):
        """Is there a folder of this name at the top that this copy did not make? (D21: on a drive that tells capital
        letters apart, "SMITH" beside this copy's own "Smith" is somebody else's.)"""
        holder = names.has(place / top)
        if holder is None:
            return False
        if not ours(rec, top):
            return True
        mine = {this_computer.name_key(x) for x in rec["folders"]}
        return this_computer.name_key(holder) not in mine and any(names.apart(place / holder, place / x) for x in rec["folders"])

    # 1. a whole shoot folder that only changed its name (or went up out of the day folder): one step, as on the photo drive
    under = {}
    for k in keys:
        if k in lost:
            continue
        u = unit_of(at(k), was_prefix)
        if u:
            under.setdefault(u, []).append(k)
    steps = []
    for u, ks in sorted(under.items()):
        to = {unit_of(want[k], view["prefix"]) if k in want else None for k in ks}
        if len(to) != 1:
            continue
        v = to.pop()
        if not v or v == u or not names.exact(place / u):
            continue
        if names.apart(place / u, place / v):
            stop(OUR_WORDS["follow_folder"].format(folder=Path(v).name))    # (D21) two folders, not one spelled two ways
            continue
        holder = names.has(place / v)
        twin = holder is not None and Path(u).parent == Path(v).parent and fold(Path(u).name) == fold(Path(v).name)
        if holder is not None and not twin:
            continue                    # something has that name already: each file is looked at on its own, below
        top = Path(v).parts[0]
        if len(Path(v).parts) > 1 and theirs(top):
            continue
        if not prove(only=ks):
            continue                    # (T7) a whole folder is renamed only when one of the copy's own files is
            #                             proved to be in it: a folder of that name that holds none of them is
            #                             not this copy's to rename. Its files are looked at one by one, below.
        steps.append({"from": u, "to": v})
    if out["problems"]:                 # nothing has moved: nothing to pick up, and the log does not grow with each try
        log["runs"].remove(run)
        if log_dirty:
            write_whole(log_path, log)
        return out
    if steps:
        run["folders"] = steps
        write_whole(log_path, log)                                  # on record before anything moves
        for f in steps:
            src, dst = place / f["from"], place / f["to"]
            top = Path(f["to"]).parts[0]
            if not ours(rec, top):
                rec["folders"].append(top)
                save()
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if os.stat(src).st_dev != place_dev or os.stat(dst.parent).st_dev != place_dev:
                    stop(OUR_WORDS["follow_cant"])
                    continue
                names.forget()
                holder = names.has(dst)
                if holder is not None and (names.apart(src, dst) or not (src.parent == dst.parent and fold(src.name) == fold(dst.name))):
                    continue            # it appeared since the look a moment ago: never taken over
                this_computer.rename(src, dst)
            except OSError:
                stop(OUR_WORDS["follow_cant"])
                continue
            f["moved"] = True
            for k in under[f["from"]]:
                recs[k]["at"] = f["to"] + at(k)[len(f["from"]):]
                changed.add(k)
            for r in recs.values():     # (D22) a file left unproved went along inside its folder
                if r.get("unproved") and str(r.get("at") or "").startswith(f["from"] + "/"):
                    r["at"] = f["to"] + r["at"][len(f["from"]):]
            names.forget()
            write_whole(log_path, log)
            save()
        if out["problems"]:
            if not names.answering(place):
                return dropped()
            run["problems"] = list(out["problems"])
            out["moved"] = len(changed)
            write_whole(log_path, log)
            return out

    # 2. each file whose place still differs
    names.forget()
    moves, taken_to = [], {}
    sources = {}
    for k in sorted(k for k in want if at(k) != want[k]):
        src, dst = place / at(k), place / want[k]
        if not names.exact(src):
            if names.exact(dst) and proved(dst, idents.get(k), files[k]):
                recs[k]["at"] = want[k]             # an earlier run got this far and could not write it down
                continue
            out["gone"] += 1
            continue
        key_to = "/".join(fold(x) for x in Path(want[k]).parts)
        if key_to in taken_to:
            stop(OUR_WORDS["follow_in_way"])
            continue
        taken_to[key_to] = k
        top = Path(want[k]).parts[0]
        if top != MIRROR_RECORDS and len(Path(want[k]).parts) > 1 and theirs(top):
            stop(OUR_WORDS["follow_folder"].format(folder=top))
            continue
        sources["/".join(fold(x) for x in Path(at(k)).parts)] = k
        moves.append({"key": k, "from": at(k), "to": want[k]})
    for m in moves:                     # is anything in the way that is not one of this copy's own files about to move?
        dst = place / m["to"]
        if names.apart(place / m["from"], dst):         # (D21) its new name, in other capitals, is another file's
            stop(OUR_WORDS["follow_in_way"])
        if names.has(dst) is not None and "/".join(fold(x) for x in Path(m["to"]).parts) not in sources \
                and not this_computer.same_file_twice(place / m["from"], dst):     # (its own second name: see one())
            stop(OUR_WORDS["follow_in_way"])
    if not names.answering(place):
        return dropped()                # (a name that "is not there" on a drive that is not answering says nothing)
    if out["problems"]:
        run["problems"] = list(out["problems"])
        out["moved"] = len(changed)
        if not changed and not run["folders"]:
            log["runs"].remove(run)     # nothing moved at all: nothing to pick up, and a try every few seconds
            #                             while something is in the way must not grow the log
            if log_dirty:
                write_whole(log_path, log)
        else:
            write_whole(log_path, log)
            save()
        return out                      # nothing in the way is ever moved or taken over: no file moved
    for m in moves:
        try:
            st = os.stat(place / m["from"])
            m["ident"] = [st.st_ino, st.st_size, st.st_mtime_ns]
        except OSError:
            m["ident"] = None
    run["moves"] = moves
    write_whole(log_path, log)                                      # on record before the first file moves

    def one(m, dst_rel):
        """Move one file to dst_rel. True when it is there and proved; None when the name is in use for now."""
        nonlocal dirty
        k = m["key"]
        src, dst = place / at(k), place / dst_rel
        twin = src.parent == dst.parent and fold(src.name) == fold(dst.name) and not names.apart(src, dst)
        if twin and os.path.lexists(dst) and not os.path.samefile(src, dst) and not this_computer.same_entry(src, dst):
            return None                 # (D21) a file of that spelling appeared since the look: never written over
        # the name it should take is already a second name of this very file (an earlier run was killed between
        # giving it that name and dropping the old one): only the old name is left to drop
        linked = not twin and this_computer.same_file_twice(src, dst)
        if names.has(dst) is not None and not twin and not linked:
            return None
        top = Path(dst_rel).parts[0]
        if top != MIRROR_RECORDS and len(Path(dst_rel).parts) > 1 and not ours(rec, top):
            rec["folders"].append(top)
            save()                      # the folder is on record as this copy's before it is made
        dst.parent.mkdir(parents=True, exist_ok=True)
        if os.stat(src).st_dev != os.stat(dst.parent).st_dev:
            raise OSError("the place it should go is on another drive")     # never a copy-and-delete
        if twin:
            unlocked(lambda: this_computer.rename(src, dst), src)          # only the capital letters change
        elif linked:
            if not unlocked(lambda: this_computer.drop_old_name(src, dst), src):
                return None
        elif not unlocked(lambda: this_computer.rename_new(src, dst), src):
            return None                 # a name that appeared since the look: never taken over
        names.moved(src, dst)
        recs[k]["at"] = dst_rel
        if not proved(dst, m.get("ident"), files[k]):
            if not names.answering(place):
                raise OSError("the drive stopped answering")    # (nothing was learned about the file: T39)
            # (D22) not checked any more, on record, until it is read and found right or copied again. Before, the
            # record went on saying "ok" and the next follow, with nothing left to move, said all was well.
            got = reads_as(dst, files[k])
            if got:
                return True             # (it could not be read a moment ago, and reads right now)
            recs[k].update({"ok": False, "unproved": True, "note": "could not be proved the same after it was renamed"})
            recs[k]["left"] = backup.identity(dst) if got is False else None
            dirty = True
            stop(OUR_WORDS["follow_unproved"], unproved=1)
            return False
        return True

    waiting, turns = list(moves), 0
    try:
        while waiting:
            m = waiting.pop(0)
            got = one(m, m["to"])
            if got is None:
                waiting.append(m)
                turns += 1
                if turns > len(waiting):        # a ring of names: one steps aside under a name of its own
                    m = next((x for x in waiting if not x.get("via")), None)
                    if m is None:               # every one has stepped aside and a name is still in use: not ours to take
                        stop(OUR_WORDS["follow_in_way"])
                        break
                    waiting.remove(m)
                    src = place / at(m["key"])
                    n, via = 0, None
                    while via is None or names.has(place / via) is not None:
                        n += 1
                        via = f".{src.name}.{n}{MOVING}"
                        if len(via.encode("utf-8")) > 250:      # (N5: a very long name leaves no room for more)
                            via = f".{backup.short_scratch(src).stem}.{n}{MOVING}"
                        via = (Path(at(m["key"])).parent / via).as_posix()
                    m["via"] = via
                    write_whole(log_path, log)
                    if one(m, via) is None:
                        stop(OUR_WORDS["follow_in_way"])
                        break
                    waiting.append(m)
                    turns = 0
                continue
            turns = 0
            if got and m["to"] == at(m["key"]):
                m["moved"] = True
                changed.add(m["key"])
                if len(changed) % 200 == 0:
                    write_whole(log_path, log)
                    save()
    except OSError:
        stop(OUR_WORDS["follow_cant"])
    if not names.answering(place):
        # (T39) the drive went away while files were taking their names. Before Dec 23 the lines below read "I
        # can't list it" as "none of this copy's folders are there" and emptied the copy's list of its own
        # folders: every later follow then found its own folders in its way, for good.
        return dropped()
    out["moved"] = len(changed)
    if out["gone"]:
        out["problems"].append(OUR_WORDS["follow_gone"].format(**plural(out["gone"])))
    standing()

    # 3. the folders the files left: a folder of this copy's that is empty now comes down (an empty folder only;
    # the computer's own hidden notes in it are set aside in the mirror's records, never deleted)
    left = set()
    for was_at in [m["from"] for m in moves] + [f["from"] + "/x" for f in steps if f.get("moved")]:
        for parent in Path(was_at).parents:
            if parent.as_posix() not in (".", "") and parent.parts[0] != MIRROR_RECORDS and ours(rec, parent.parts[0]):
                left.add(parent.as_posix())
    import settle       # here, not at the top: settle's own imports come later
    aside = place / MIRROR_RECORDS / mirror_name / "set-aside"
    for rel in sorted(left, key=lambda r: -len(Path(r).parts)):
        d = place / rel
        try:
            entries = list(d.iterdir())
            if any(not (x.is_file() and this_computer.housekeeping_file(x.name)) for x in entries):
                continue
            for x in entries:
                (aside / rel).mkdir(parents=True, exist_ok=True)
                this_computer.rename_new(x, aside / rel / x.name)
            settle.rmdir_any_spelling(d)        # (T15) an accented one too, on exFAT
        except OSError:
            continue
    names.forget()
    listed = names.of(place)
    if listed is None or names.failed:
        return dropped()        # (T39) a folder leaves the copy's list only when the drive was listed and it is not there
    rec["folders"] = [t for t in rec["folders"] if fold(t) in listed]
    if not out["problems"] or out.get("only_unproved"):     # (every file is where it belongs; which are unproved is on record)
        rec["prefix"] = view["prefix"]
        run["finished"] = datetime.now().isoformat(timespec="seconds")
    else:
        run["problems"] = list(out["problems"])
    run["done"] = out["moved"]
    save()                      # the record first: the log says "finished" only once the record knows where every
    write_whole(log_path, log)  # file is (cut between the two, the next run finds the run unfinished and checks)
    return out


def rebuild_report(studio):
    """The report's page is written again, so the page as a file says what the live page says. Never fatal."""
    for script in ("first_look.py", "report_page.py"):
        try:
            subprocess.run([sys.executable, str(HERE / script), str(studio)], capture_output=True, timeout=600,
                           **({"creationflags": 0x08000000} if this_computer.WINDOWS else {}))
        except (OSError, subprocess.SubprocessError):
            pass


def keep_mirror_record(place, mirror_name, rec):
    """The mirror's own hidden records keep a copy of where each of its files is (best effort: the record that
    counts is the one in the backup's records on the photo drive)."""
    try:
        d = Path(place) / MIRROR_RECORDS / mirror_name
        if d.is_dir():
            write_whole(d / RECORD, rec)
    except OSError:
        pass


def _held_lock():
    """This computer's one second-copy lock, taken (as main() takes it), or None when a copy holds it."""
    HOME.mkdir(parents=True, exist_ok=True)
    lock = open(LOCK, "a+", encoding="utf-8")
    got = this_computer.try_lock(lock)
    for _ in range(10):
        if got is not False:
            break
        time.sleep(0.1)
        got = this_computer.try_lock(lock)
    if got is False:
        lock.close()
        return None
    return lock, got


def follow(arg):
    """After a shoot is renamed or two are joined on the photo drive: this backup's second copy takes the same
    folders and names (align). Never raises. Returns {"state", "words", "moved"}; state is
      "none"     there is no second copy of this backup (or none of the new kind with files on it)
      "card"     its second copy is the earlier kind, laid out as the card was: left exactly as it is
      "same"     already in line: nothing was moved and nothing written
      "followed" the mirror now matches (words say so)
      "waiting"  the second drive is not plugged in: noted in second-copy.json, done when a command next sees it
      "busy"     a second copy is being made right now (it brings itself in line before it finishes)
      "problem"  something is in the way or could not be proved: nothing removed or written over (words say what)"""
    try:
        return _follow(arg)
    except (Exception, SystemExit) as e:  # noqa: BLE001  (the caller has just renamed photos; this never stops it)
        return {"state": "problem", "moved": 0, "words": "", "error": e.__class__.__name__}


def _follow(arg):
    root, studio = locate(arg)
    rec, how = read_record(studio)
    if how in ("unreadable", "busy"):
        # (T38) the record is there and can't be read: never "this backup has no second copy". Nothing is written.
        return {"state": "problem", "moved": 0, "words": OUR_WORDS["record_unreadable"]}
    if not isinstance(rec, dict) or not any(r.get("ok") for r in (rec.get("files") or {}).values()):
        return {"state": "none", "moved": 0, "words": ""}
    if rec.get("layout") != LAYOUT_MAIN:
        return {"state": "card", "moved": 0, "words": ""}
    manifest = read_json(studio / "manifest.json", {}) or {}
    files = manifest.get("files") or {}
    name = str(rec.get("to_name") or "your second drive")
    photos = drive_name(root)
    was = dict(rec.get("follow") or {})

    def note(state, line="", **more):
        rec["follow"] = dict({"state": state, "when": datetime.now().isoformat(timespec="seconds"), "line": line}, **more)
        save_record(studio, rec, rest=True)
        behind = lambda f: (f.get("state"), f.get("line")) if f.get("state") in ("waiting", "problem") else None  # noqa: E731
        if behind(was) != behind(rec["follow"]) and (studio / "report.html").is_file():
            rebuild_report(studio)      # the line under "Second copy made" comes or goes on the page as a file too

    held = _held_lock()
    if held is None:
        # Something holds this computer's one second-copy lock. Only a copy of THIS backup takes the new names
        # itself before it finishes. Anything else (another backup's copy, another backup's follow) will not: so
        # this copy is noted as waiting, the report says so, and the next look (the report's own status check,
        # a backup, follow --all) brings it in line. The record is this backup's own; the lock's holder never
        # writes it.
        info = running() or {}
        try:
            # (the note of who is copying outlives its copy, and a follow holds the lock without writing one: so
            # the note counts only while the process it names is alive)
            own = (bool(info.get("studio")) and Path(info["studio"]).resolve() == Path(studio).resolve()
                   and bool(this_computer.still_running(info.get("pid"))))
        except OSError:
            own = False
        if own or rec.get("state") == "copying":
            return {"state": "busy", "moved": 0, "words": OUR_WORDS["follow_busy"]}
        line = OUR_WORDS["follow_later"].format(drive=name)
        try:
            had = read_json(studio / LATER, {}) or {}
            if (had.get("state"), had.get("line")) != ("waiting", line):
                write_whole(studio / LATER, {"state": "waiting", "line": line, "when": datetime.now().isoformat(timespec="seconds")})
                if was.get("state") not in ("waiting", "problem") and (studio / "report.html").is_file():
                    rebuild_report(studio)
        except OSError:
            pass
        return {"state": "waiting", "moved": 0, "words": line}
    lock, got = held
    try:
        fresh, how = read_record(studio)        # as it is now that the lock is ours (a follow just before may have moved files)
        if how in ("unreadable", "busy"):
            return {"state": "problem", "moved": 0, "words": OUR_WORDS["record_unreadable"]}
        if isinstance(fresh, dict) and fresh.get("layout") == LAYOUT_MAIN:
            rec.clear()
            rec.update(fresh)
            was = dict(rec.get("follow") or {})
        later = read_json(studio / LATER, {}) or {}
        if later.get("state") == "waiting":
            # the lock is ours now: that note has done its work (kept, emptied; never removed)
            write_whole(studio / LATER, {"state": "", "when": datetime.now().isoformat(timespec="seconds")})
            if was.get("state") not in ("waiting", "problem"):
                was = {"state": "waiting", "line": str(later.get("line") or "")}
        mirror_name = rec.get("mirror") or this_computer.safe_name(manifest.get("session") or studio.name, limit=120)

        # (T7) where the copy's drive is today: by its own ID when the record has it, so the same drive under
        # another path is found, and another drive at the old path is not taken for it
        place = place_now(rec)
        if place is None:
            line = OUR_WORDS["follow_waiting"].format(drive=name)
            if (was.get("state"), was.get("line")) != ("waiting", line):
                note("waiting", line)
            return {"state": "waiting", "moved": 0, "words": line}
        view = main_view(root, studio, files)
        saved = []
        try:
            got_ = align(place, mirror_name, view, studio, rec, files, lambda: (saved.append(1), save_record(studio, rec)),
                         was=rec_place(rec))
        except OSError:
            got_ = {"moved": 0, "problems": [OUR_WORDS["follow_cant"]]}
        if got_.get("dropped") or got_.get("not_here"):
            # (T39) the drive stopped answering part way, or (T7) the drive at that place does not hold this copy:
            # the copy waits for its drive. The next look that sees the drive carries on from the log.
            line = OUR_WORDS["follow_dropped" if got_.get("dropped") else "follow_not_here"].format(drive=name)
            if got_["moved"] or saved or (was.get("state"), was.get("line")) != ("waiting", line):
                note("waiting", line, moved=got_["moved"])
            return {"state": "waiting", "moved": got_["moved"], "words": line}
        # A record that stood in for one that could not be read (T38) is saved back whole under its own name, and
        # a record with no note of its drive's own ID learns it now (T7), once this very place is known to hold
        # the copy's files.
        mend = how != "ok"
        if not (rec.get("drive") or {}).get("id"):
            learned = drive_note(place)
            if learned and learned.get("id") and holds_copy(place, rec.get("files") or {}, files, Names()):
                rec["drive"] = learned
                mend = True
        if got_.get("only_unproved"):
            # (D22) every file has its new name, and some could not be proved the same: said by name, every time,
            # until they are copied again. Never "the same folders and names again".
            line = unproved_words(rec, name)
            if got_["moved"] or saved or mend or (was.get("state"), was.get("line")) != ("problem", line):
                note("problem", line, moved=got_["moved"], only="unproved")
                keep_mirror_record(place, mirror_name, rec)
            return {"state": "problem", "moved": got_["moved"], "words": line}
        if got_["problems"]:
            line = OUR_WORDS["follow_problem"].format(drive=name, photos=photos, why=" ".join(got_["problems"]))
            if got_["moved"] or saved or mend or (was.get("state"), was.get("line")) != ("problem", line):
                note("problem", line, moved=got_["moved"])      # (the same problem met again, nothing moved: nothing rewritten)
                keep_mirror_record(place, mirror_name, rec)
            return {"state": "problem", "moved": got_["moved"], "words": line}
        if not got_["moved"] and not saved and was.get("state") not in ("waiting", "problem"):
            if mend:
                save_record(studio, rec, rest=True)
                keep_mirror_record(place, mirror_name, rec)
            return {"state": "same", "moved": 0, "words": ""}
        line = OUR_WORDS["follow_done"].format(drive=name, photos=photos)
        note("done", line, moved=got_["moved"])
        keep_mirror_record(place, mirror_name, rec)
        return {"state": "followed" if got_["moved"] or saved else "same", "moved": got_["moved"], "words": line}
    finally:
        if got:
            this_computer.unlock(lock)
        lock.close()


def behind_how(studio, rec):
    """Why this mirror may not be in line with the photo drive, or "": "waiting" (its drive was out, or another
    copy held the lock, when a shoot was renamed), "problem" (something was in the way: worth another try, since
    they may have moved it since), "cut" (a follow was cut off part way: its log has a run that never finished)."""
    f = rec.get("follow") or {}
    if f.get("state") in ("waiting", "problem"):
        return f["state"]
    if (read_json(Path(studio) / LATER, {}) or {}).get("state") == "waiting":
        return "waiting"
    log = read_json(Path(studio) / FOLLOW_LOG)
    place = str(rec.get("place") or "")
    now = []                    # where the copy's drive is today (T7), asked only when a run names another path
    for run in (log.get("runs") if isinstance(log, dict) and isinstance(log.get("runs"), list) else []):
        if isinstance(run, dict) and not run.get("finished") and "done" not in run and not run.get("problems"):
            at = str(run.get("place") or "")
            if same_place(at, place):
                return "cut"
            if not now:
                now.append(place_now(rec))
            if now[0] is not None and same_place(at, str(now[0])):
                return "cut"
    return ""


def unread(rec):
    """Has this copy a file left unproved by a rename that has not been read since (D22: on a record from before
    Dec 23 nothing says so but the mark itself)? Then one look by follow() is owed, when its drive is in."""
    return any(isinstance(r, dict) and r.get("unproved") and "left" not in r for r in (rec.get("files") or {}).values())


def learn_drive(studio, rec):
    """(T7) A record made before the drive's own ID was kept learns it, the first time a drive with an ID is at the
    recorded path and holds the copy's files. Asked only of a record with no ID; nothing but that one note is
    written, and nothing on the second drive is touched. Quiet: a drive that can't say its ID is asked again next time."""
    if (rec.get("drive") or {}).get("id") or rec.get("state") == "copying" or place_now(rec) is None:
        return
    if not (drive_note(place_now(rec)) or {}).get("id"):
        return
    held = _held_lock()
    if held is None:
        return
    lock, got = held
    try:
        rec, how = read_record(studio, wait=0.3)        # as it is now that the lock is ours
        if how != "ok" or (rec.get("drive") or {}).get("id"):
            return
        place = place_now(rec)
        files = (read_json(Path(studio) / "manifest.json", {}) or {}).get("files") or {}
        if place is not None and holds_copy(place, rec.get("files") or {}, files, Names()):
            note_drive(rec, place)
            save_record(studio, rec, rest=True)
    finally:
        if got:
            this_computer.unlock(lock)
        lock.close()


def follow_all():
    """Every backup the card ledger knows whose second copy is behind (it was waiting for its drive or for another
    copy to end, something was in the way, or a follow was cut off): followed now, when that drive is in. Quiet,
    never raises. Returns how many were brought in line."""
    n = 0
    try:        # (T6: a backup whose drive is plugged in under another name today is found there)
        sessions = [cards.folder_today(s) for entry in (cards.load().get("cards") or {}).values()
                    for s in (entry.get("sessions") or []) if isinstance(s, dict) and s.get("folder")]
    except (Exception, SystemExit):  # noqa: BLE001
        return 0
    for folder in dict.fromkeys(x for x in sessions if x):
        try:
            _, studio = locate(folder)
            rec, how = read_record(studio, wait=0.3)
            if not isinstance(rec, dict) or rec.get("layout") != LAYOUT_MAIN:
                continue
            if not behind_how(studio, rec) and how == "ok" and not unread(rec):   # (a record that stood in for an unreadable one is
                learn_drive(studio, rec)                        # brought in line and saved back whole: T38)
                continue
            if place_now(rec) is None:
                continue
            if follow(studio).get("state") in ("followed", "same"):
                n += 1
        except (Exception, SystemExit):  # noqa: BLE001
            continue
    return n


# ---------------------------------------------------------------- the questions asked before a byte is written

def rec_ok(studio, second, key, entry):
    """Is this file already on the second drive at its size, from an earlier run of this copy?"""
    try:
        return (second / Path(*key.split("/"))).stat().st_size == entry.get("size")
    except OSError:
        return False


def gate(studio):
    """What keeps a backup's shoots from being copied as they lie: settle.gates' answer, or None. (settle.gates asks
    rename_shoot.standing itself since D12, so its answer is taken as it is.) A list of renames that can't be read
    is raised as that, never said as "part way through being renamed"."""
    import settle
    why = settle.gates(studio)
    if why and "rename" in why:
        rows = settle.standing(studio)
        if rows and all(isinstance(x, dict) and x.get("unreadable") for x in rows):
            raise record_file.Unreadable(Path(studio) / "rename-log.json")
    return why


def stands(studio):
    """(D12) The line when a rename is in the way that is finished, not part way: a file of it still can't be matched with
    the backup. "" when one really is part way, or that can't be told."""
    try:
        import rename_shoot
        rows = rename_shoot.standing(studio)
        if not rows or any(x.get("unreadable") for x in rows) or join_in_hand(studio) or not _log_state(studio):
            return ""
        return OUR_WORDS["rename_stands"].format(**plural(len(rows)))
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


class Refused(Exception):
    def __init__(self, state, words):
        super().__init__(words)
        self.state, self.words = state, words


def whole(manifest):
    """Is the backup finished, clean and not a sample? None when it is, else which refusal."""
    files = manifest.get("files") or {}
    if manifest.get("sample"):
        return "sample"
    if manifest.get("problems"):
        return "problems"
    if not files or not manifest.get("finished") or not all((v.get("dest") or {}).get("ok") for v in files.values()):
        return "unfinished"
    return None


def has_second(manifest, studio=None):
    """The folder of a second copy this backup already has, every file checked; else None. By the backup's own
    list alone; with its records folder given too, None as well when that copy is known not to be whole any more
    (D2, D22: its drive is plugged in and files of it are gone, or one is on record as not proved)."""
    files = manifest.get("files") or {}
    if manifest.get("second") and files and all((v.get("second") or {}).get("ok") for v in files.values()):
        if studio is not None and trouble(look_at(studio, read_record(studio, wait=0.3)[0], manifest)):
            return None
        return manifest["second"]
    return None


# ---------------------------------------------------------------- is a copy that was made still there? (D2)

QUICK_SECONDS = 60.0        # how long the quick look remembers what is at the top of a second drive
FULL_SECONDS = 15.0         # how long the report's server remembers the full look (its page asks every few seconds)
_TOPS, _FULL = {}, {}


def drive_in(path, note=None):
    """Is the drive a second copy was on plugged in right now (asked when the copy's own folder is not there: is
    the folder gone, or the drive)? By the drive's own ID when the note has it; else by a plugged-in drive the
    path is on that can be listed. When it can't be told, False: "not plugged in", as before."""
    if isinstance(note, dict) and note.get("id"):
        top = this_computer.drive_there(note, strict=True)
    else:
        v = volume_of(path)
        top = v["path"] if v and not v.get("system") else None
    return bool(top) and this_computer.listing(top) is not None


def cut_places(studio, rec, place):
    """Where a follow that is running, or was cut off, may have got each file of the copy to: a function from a
    file's (key, place on record) to the other places its log names."""
    moves, folders = {}, []
    log = read_json(Path(studio) / FOLLOW_LOG)
    for run in (log.get("runs") if isinstance(log, dict) and isinstance(log.get("runs"), list) else []):
        if not isinstance(run, dict) or run.get("finished"):
            continue
        folders += [(f["from"], f["to"]) for f in (run.get("folders") if isinstance(run.get("folders"), list) else [])
                    if isinstance(f, dict) and f.get("from") and f.get("to")]
        for m in (run.get("moves") if isinstance(run.get("moves"), list) else []):
            if isinstance(m, dict) and m.get("key"):
                moves.setdefault(m["key"], []).extend(x for x in (m.get("via"), m.get("to")) if x)
    return lambda k, rel: moves.get(k, []) + [to + rel[len(was):] for was, to in folders if rel.startswith(was + "/")]


def follow_open(studio):
    """Is a follow (a rename or a join reaching the second drive) at work on this copy, or cut off part way? Then its
    folders may have their new names before the copy's record says so."""
    log = read_json(Path(studio) / FOLLOW_LOG)
    runs = log.get("runs") if isinstance(log, dict) else None
    return any(isinstance(r, dict) and not r.get("finished") for r in (runs if isinstance(runs, list) else []))


def top_names(folder, changed=None):
    """The names in a folder at the top of a copy, as they compare on a drive (fold), or None when it would not list.
    Remembered for a minute: Your backups asks for every row. changed: for "is this name truly NOT there?", with when the
    copy's own record last changed. A name on the remembered list was there, but one that is not may have been made since
    (another card's copy, a rename), so the folder is listed again, unless that was done within the last few seconds and
    after that change (forty rows of one drive are still one look)."""
    kept = _TOPS.get(str(folder))
    old = QUICK_SECONDS if changed is None else 5
    if kept is None or time.monotonic() - kept[0] > old or (changed is not None and kept[2] - changed <= 3):
        now, got = (time.monotonic(), time.time()), this_computer.listing(folder)
        kept = _TOPS[str(folder)] = (now[0], None if got is None else {fold(n) for n in got}, now[1])
    return kept[1]


def stand_in(rec):
    """The place the copy would be at on ANOTHER drive of the same name that is plugged in now, when the copy's own drive
    is not, and none of the copy's own hidden records are there; else None. Erasing a drive gives it a new ID, so an
    erased drive is met here too: which of the two it is, only they can say. A memory card is never taken for it."""
    note, was = rec.get("drive"), rec_place(rec)
    if was is None or not isinstance(note, dict) or not note.get("id") or not note.get("name"):
        return None
    import studio_file
    for v in this_computer.volumes():
        if v.get("system") or v.get("name") != note["name"]:
            continue
        vid = this_computer.drive_id(v["path"])
        if not vid or str(vid) == str(note["id"]) or studio_file.card_for_place(v["path"]) is not None:
            continue
        there = Path(v["path"]).joinpath(*[x for x in str(note.get("rel") or "").split("/") if x])
        own = (there / MIRROR_RECORDS / str(rec.get("mirror") or "") if rec.get("layout") == LAYOUT_MAIN
               else there / Path(str(rec.get("to") or "")).name)
        if top_names(v["path"]) is not None and not os.path.lexists(own):
            return there
    return None


def nowhere(view, key):
    """Is there truly nothing at any place the records know for this file on the photo drive, every one looked at? Not
    when a place could not be read."""
    for at in [view["root"] / rel for rel in view["places"].get(key, [])] + [view["studio"] / "from-the-card" / Path(*key.split("/"))]:
        try:
            os.lstat(at)
            return False
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return False
    return True


def on_neither(studio, keys, files):
    """Of files that are gone from the second drive: the ones that are not on the photo drive any more either (they took
    them off both). [] whenever that can't be told: the photo drive or a record of where its files are can't be read,
    or a join or a rename is part way."""
    if not keys:
        return []
    try:
        root, studio = locate(studio)
        if (not Path(root).is_dir() or record_file.look(Path(studio) / "index.json")[0] != "ok" or not notes_readable(studio)
                or not _log_state(studio) or join_in_hand(studio)):
            return []
        view = main_view(root, studio, list(files))
        return sorted(k for k in keys if nowhere(view, k))
    except (Exception, SystemExit):  # noqa: BLE001
        return []


def look_at(studio, rec, manifest, quick=False):
    """Is the second copy the backup's own list calls made still on its drive? Looked for where the COPY's record
    says its files are (its own layout, its own names, which may be behind on a rename), never by the photo
    drive's names. A look only: folder listings and sizes, nothing is read or changed, never raises. Returns
      {"where": "in"    its drive is plugged in and was looked at
                "out"   it is not, or it stopped answering, or it can't be told: nothing may be concluded
       "total", "gone": [keys], "resized": [keys], "unproved": [keys] (from the record, drive in or not),
       "all": True when none of its photos is there any more, "place": where it is, "rec": what it went by,
       "nowhere": those of "gone" that are not on the photo drive either (not a fault of the copy),
       "other": its place on another drive of the same name, when it was looked for there (stand_in)}
    quick=True: only the copy's own top folders, from one listing of its place that is remembered for a minute
    (Your backups asks this for every row). With all of them there that is the whole look, "gone" is empty and
    nothing more is read. When one is missing the place is listed again now; with none of them there "all" says so, and with
    only some of them gone the full look answers."""
    had, files = manifest.get("second"), manifest.get("files") or {}
    out = {"where": "out", "total": len(files), "gone": [], "resized": [], "unproved": [], "all": False, "place": None, "rec": None,
           "nowhere": [], "other": None}
    try:
        main = manifest.get("second_layout") == LAYOUT_MAIN
        if not (isinstance(rec, dict) and rec.get("files") and same_place(str(Path(rec.get("to") or "")), str(Path(had)))):
            if main:
                return out                  # its own record is not to be had: where its files are can't be told
            # a copy made by the backup itself long ago has no record of its own: the card's folders, in its folder
            rec = {"to": str(had), "to_name": drive_name(had), "state": "done", "finished": manifest.get("finished"),
                   "total": len(files), "files": {k: {"ok": True, "from": "card"} for k in files}}
        recs = rec["files"]
        out["rec"] = rec
        out["unproved"] = sorted(k for k, r in recs.items() if k in files and not sound(r))
        note, was = rec.get("drive"), rec_place(rec)
        place = place_now(rec)
        second = None if place is None else place if main else place / Path(rec["to"]).name
        if place is None:
            here = drive_in(was, note)
            other = None if here else stand_in(rec)
            if here or other is not None:
                out.update({"where": "in", "all": True, "other": other, "gone": sorted(k for k in files if sound(recs.get(k)))})
            return out
        out["place"] = place
        if quick:
            there = top_names(place)
            if there is None:
                return out
            tops = [str(f) for f in rec.get("folders") or []] or [MIRROR_RECORDS] if main else [Path(rec["to"]).name]
            if not all(fold(t) in there for t in tops):     # never "not there" from a list made up to a minute ago
                try:
                    changed = os.stat(Path(studio) / RECORD).st_mtime
                except OSError:
                    changed = time.time()
                there = top_names(place, changed)
                if there is None:
                    return out
            here = [t for t in tops if fold(t) in there]
            if len(here) == len(tops) or not here and not follow_open(studio):
                out.update({"where": "in", "all": not here})
                return out
            # One of its folders is truly not there: the full look says what that means, as the report has it (a rename that
            # is reaching this drive right now, a shoot they took off both drives, or files that are gone).

        dirs = {}

        def size_at(rel):
            """The size of the copy's file at this place, or None when there is none. Raises OSError when the
            folder is there and would not list (then nothing may be concluded from it)."""
            p = second / Path(*rel.split("/"))
            d = str(p.parent)
            if d not in dirs:
                try:
                    with os.scandir(d) as it:
                        got = {}
                        for e in it:                # (D21: this very spelling first, where two are two files)
                            got.setdefault(fold(e.name), e)
                            got[e.name] = e
                        dirs[d] = got
                except (FileNotFoundError, NotADirectoryError):
                    dirs[d] = {}
            e = dirs[d].get(p.name) or dirs[d].get(fold(p.name))
            if e is None or not e.is_file():
                return None
            return os.stat(e.path).st_size if this_computer.WINDOWS else e.stat().st_size

        away = []
        for k in files:
            r = recs.get(k)
            if not sound(r) or (main and not r.get("at")):
                continue
            n = size_at(r["at"] if main else k)
            if n is None:
                away.append(k)
            elif n != files[k].get("size"):
                out["resized"].append(k)
        if away and main:       # a follow may be giving them their new names this very moment, or was cut off doing so
            also = cut_places(studio, rec, place)
            dirs.clear()
            away = [k for k in away if all(size_at(x) != files[k].get("size") for x in [recs[k]["at"], *also(k, recs[k]["at"])])]
        if this_computer.listing(place) is None:
            out["resized"] = []
            return out                      # the drive went away while it was being looked at
        out.update({"where": "in", "gone": sorted(away)})
        out["resized"].sort()
        # "none of it": no photo is left in a shoot's folder (what the sort set aside is in the copy's hidden records)
        shown = [k for k in files if sound(recs.get(k)) and not (main and str(recs[k].get("at") or "").startswith(MIRROR_RECORDS + "/"))]
        out["all"] = bool(shown or away) and set(shown or away) <= set(away)
        if not out["all"]:
            out["nowhere"] = on_neither(studio, out["gone"], files)
        return out
    except (Exception, SystemExit):  # noqa: BLE001  (a look that can't be finished concludes nothing)
        return dict(out, where="out", gone=[], resized=[], all=False, nowhere=[], other=None)


def trouble(look):
    """Is a copy that was made known not to be whole any more?"""
    return bool(look["unproved"] or (look["where"] == "in" and (look["all"] or missing_there(look) or look["resized"])))


def missing_there(look):
    """The files that are gone from the second drive and still have something to be copied from."""
    return sorted(set(look["gone"]) - set(look["nowhere"]))


def lost_words(look, drive):
    """What a look found, in plain words: what is gone, what was changed, what a rename left unproved."""
    total = f"{look['total']:,}"
    if look["where"] == "in" and look["all"]:
        known = look["other"] is None and ((look["rec"] or {}).get("drive") or {}).get("id")
        return OUR_WORDS["lost_all" if known else "lost_other"].format(drive=drive)
    parts = []
    if look["where"] == "in" and missing_there(look):
        parts.append(OUR_WORDS["lost_some"].format(drive=drive, total=total, **plural(len(missing_there(look)))))
    if look["where"] == "in" and look["resized"]:
        parts.append(OUR_WORDS["resized"].format(drive=drive, **plural(len(look["resized"]))))
    if look["unproved"]:
        parts.append(unproved_words(look["rec"], drive))
    return " ".join(p for p in parts if p)


def look_kept(studio, rec, manifest, quick):
    """look_at for status(): the full look is remembered for a few seconds, since a page that is open asks again
    and again. Any save of the copy's record or of the backup's list makes it look afresh."""
    if quick:
        return look_at(studio, rec, manifest, quick=True)
    key = [str(studio)]
    for name in (RECORD, "manifest.json"):
        try:
            st = os.stat(Path(studio) / name)
            key += [st.st_mtime_ns, st.st_size]
        except OSError:
            key.append(None)
    key = tuple(key)
    kept = _FULL.get(key)
    if kept is None or time.monotonic() - kept[0] > FULL_SECONDS:
        if len(_FULL) > 50:
            _FULL.clear()
        kept = _FULL[key] = (time.monotonic(), look_at(studio, rec, manifest))
    return kept[1]


def holds_nothing(folder):
    """Is there no file of anybody's in this folder (the computer's own hidden notes aside)? False when it can't
    be listed right through."""
    failed = []
    for _, _, names in os.walk(folder, onerror=failed.append):
        if any(not this_computer.housekeeping_file(n) for n in names):
            return False
    return not failed


def forget_made(studio):
    """(D2) The backup's own list stops saying there is a second copy, just before one that was lost, or is not
    whole any more, is made again: until the new one is whole there is one copy, and every page that goes by the list
    says so. Everything else in the list is left as it is. Written whole; raises OSError when it can't be."""
    mpath = Path(studio) / "manifest.json"
    m, how = record_file.read(mpath)
    if how != "ok" or not isinstance(m.get("files"), dict):
        raise OSError("the backup's list of files can't be read")
    if not m.get("second"):
        return
    for name in ("second", "second_layout", "second_made"):
        m.pop(name, None)
    for e in m["files"].values():
        e.pop("second", None)
    save_list(mpath, m)


def hashes_of(entry):
    """The hashes a right copy of this file may have: the card's own, and (for a video clip the backup turned
    upright) the turned one on their drive."""
    return {h for h in (entry.get("sha256"), entry.get("card_sha256")) if h}


def list_lost(arg):
    """B5: no records are found for `arg`, but is there a records folder whose list of files is missing with the version
    before still beside it? Then the drive is plugged in, and "is it plugged in?" would be the wrong question. Looks only."""
    p = Path(arg).expanduser()
    try:
        return any(record_file.prev_path(x / "manifest.json").exists() for x in (p, p / "_studio", p.parent / ".studio" / p.name))
    except OSError:
        return False


def preflight(arg, to, replace_lost=False, asked=False):
    """Everything asked before a byte is written. Returns the plan, or raises Refused(state, plain words).
    Makes and changes nothing. replace_lost: the photographer has said that the drive with the second copy this
    backup has is lost or dead (only ever from the chat, after a plain yes): a new one may be made elsewhere.
    asked: they have said that this drive, which sits in a card reader, is theirs and never formatted (D5)."""
    import studio_file
    full = studio_file.own_disk_full()          # (T22) no room for the Assistant's own notes: said now, not half way
    if full:
        raise Refused("disk_full", full)
    try:
        root, studio = locate(arg)
    except SystemExit:
        why = "notes_unreadable" if list_lost(arg) else "no_records"
        raise Refused(why, OUR_WORDS[why])
    manifest = read_json(studio / "manifest.json")
    if not isinstance(manifest, dict):          # (B5: it was found a moment ago, so the drive is in: its list can't be read)
        raise Refused("notes_unreadable", OUR_WORDS["notes_unreadable"])
    why = whole(manifest)
    if why:
        raise Refused(why, OUR_WORDS[why])
    files = manifest["files"]
    session = manifest.get("session") or (studio.parent.name if studio.name == "_studio" else studio.name)
    place = this_computer.drive_root(to).expanduser()
    try:
        there = place.is_dir()
    except OSError:
        there = False
    if not there:
        raise Refused("no_place", OUR_WORDS["no_place"])
    place = place.resolve()
    mirror_name = this_computer.safe_name(session, limit=120)
    name = drive_name(place)
    # Which layout. Every new second copy looks like the photo drive. Only a copy of the earlier kind (the card's
    # own layout, in a folder named for the backup) that stopped part way is finished the way it was begun.
    old, how = read_record(studio, places=[place])
    if how in ("unreadable", "busy"):
        # (T38) the copy's own record is there and can't be read, and nothing stands in for it. Read as "no copy
        # was ever started", the folders an earlier run made were taken for somebody else's and the copy could
        # never be carried on. Stop here, in plain words, with nothing written.
        raise Refused("record_unreadable", OUR_WORDS["record_unreadable"])
    # (D2) The copy the backup's list calls made: is it still on its drive? Looked at afresh each time this is asked.
    had = has_second(manifest)
    look = look_at(studio, old, manifest) if had else None
    redo = None             # "some": only what is missing is copied again; "all": a new copy, the old one's record kept
    if had and look["rec"] is not None:
        old = look["rec"]   # (a copy the backup made itself, long ago, has no record of its own: one is worked out)
    # A copy that is only being completed is completed in the folder it is in, whichever folder of that drive was
    # picked: the page's box starts at the top of the drive, and the line only says "pick LaCie".
    at_now = None
    if had and look["where"] == "in" and not look["all"] and trouble(look):
        at_now = look["place"]
    elif not had and isinstance(old, dict) and old.get("again"):
        at_now = place_now(old)
    if at_now is not None and not same_place(str(at_now), str(place)):
        a, b = volume_of(at_now), volume_of(place)
        if a and b and same_place(a["path"], b["path"]):
            place = Path(at_now).resolve()
    layout = LAYOUT_MAIN
    if (isinstance(old, dict) and old.get("layout", LAYOUT_CARD) == LAYOUT_CARD and old.get("files")
            and same_copy_place(old, place) and same_place(Path(str(old.get("to") or "")).name, mirror_name)):
        layout = LAYOUT_CARD
    main = layout == LAYOUT_MAIN
    second = place if main else place / mirror_name
    mirror = place / MIRROR_RECORDS / mirror_name if main else second / "_studio"
    if had:
        here = same_place(str(Path(had)), str(place)) or same_place(str(Path(had)), str(place / mirror_name))
        on = drive_name(had)
        if isinstance(old, dict) and same_place(str(Path(old.get("to") or "")), str(Path(had))):
            # (T7) the record is that copy's own: where its drive is today says whether this is the same place
            # (the same drive under another path is; another drive at the same path, when both say their own
            # IDs, is not), and how to name it
            if (old.get("drive") or {}).get("id"):
                here = same_copy_place(old, place)
            now = place_now(old)
            if now is not None and not same_place(str(now), str(rec_place(old))):
                on = drive_name(now)
        bad = trouble(look)
        if bad and look["where"] == "in" and look["all"] and (look["other"] is None or same_drive(look["other"], place)):
            redo = "all"    # (a drive of the same name that may be another one: only when that very drive was picked)
        elif bad and look["where"] == "in" and here:
            redo = "some" if (manifest.get("second_layout") == LAYOUT_MAIN) == main else "all"
        elif replace_lost and not here and (bad or look["where"] == "out"):
            redo = "all"
        elif bad:
            raise Refused("lost_elsewhere", OUR_WORDS["lost_elsewhere"].format(drive=on, line=lost_words(look, on)))
        elif here:
            raise Refused("has_one", OUR_WORDS["has_one"].format(drive=on))
        else:
            raise Refused("has_one_elsewhere", OUR_WORDS["has_one_elsewhere"].format(drive=on))
        if redo == "all" and not main:      # none of a copy in the card's own layout is left: a new one looks like the shoots
            layout, main, second, mirror = LAYOUT_MAIN, True, place, place / MIRROR_RECORDS / mirror_name
    if main:
        # a copy that looks like the shoots needs the shoots: sorted, checked, and no rename half done
        try:
            why = gate(studio)
            if not notes_readable(studio):
                why = "unreadable"
        except (OSError, ValueError):
            why = "unreadable"
        if why == "unreadable":         # (T19) there, and it can't be read: never "not sorted yet"
            raise Refused("notes_unreadable", OUR_WORDS["notes_unreadable"])
        if why:
            key = "mid_rename" if "rename" in why else "mid_join" if "join" in why else "unsorted"
            raise Refused(key, (stands(studio) if key == "mid_rename" else "") or OUR_WORDS[key])
    # never onto the card, never inside the backup, never onto the drive the photos are on
    card = Path(manifest["source"]) if manifest.get("source") else None
    card_in = False
    try:
        card_in = bool(card) and card.is_dir()
    except OSError:
        pass
    if card_in and (within(place, card) or (backup.onto_itself(card, place, "the second copy")
                                              and (backup._top_of_drive(card.resolve()) / "DCIM").is_dir())):
        raise Refused("onto_card", OUR_WORDS["onto_card"])
    # never onto a memory card: this backup's own or any other (one a camera has written to, wherever on it the
    # folder is). A card gets formatted, and may hold photos not backed up yet.
    if studio_file.card_for_place(place) is not None:
        raise Refused("onto_card", OUR_WORDS["a_card"])
    shoots = [x.get("folder") for x in (read_json(studio / "shoots.json", {}) or {}).get("shoots", []) if x.get("folder")]
    if (within(place, studio) or (studio.name == "_studio" and within(place, root))
            or any(within(place, root / f) for f in shoots if isinstance(f, str))):
        raise Refused("inside", OUR_WORDS["inside"])
    if backup.onto_itself(root, place, "the second copy") or same_drive(root, place):
        raise Refused("same_drive", OUR_WORDS["same_drive"].format(drive=drive_name(root)))
    if this_computer.same_device(root, place) is True:      # (N18) another partition of the photo drive: one drive, not two
        raise Refused("same_drive", OUR_WORDS["same_device"])
    # (D5) a drive in a card reader may be a card that is blank today: one plain yes, once, before the first copy onto
    # it. A copy already begun in this very place is only being carried on, when its record says they were asked then
    # (one begun before Dec 23 never was).
    line = in_reader(place)
    asked = bool(line) and (asked or (isinstance(old, dict) and redo != "all" and old.get("asked") is True and same_copy_place(old, place)))
    if line and not asked:
        raise Refused("in_reader", line + OUR_WORDS["in_reader_say"])
    # records of that name already there, holding another backup's second copy
    theirs = read_json(mirror / "manifest.json")
    if isinstance(theirs, dict):
        other = theirs.get("files") or {}
        if set(other) != set(files) or any(not (hashes_of(other[k]) & hashes_of(files[k])) for k in files):
            raise Refused("another_there", OUR_WORDS["another_there"].format(drive=name))
    view, where_to = None, {}
    if main:
        # Where each file will go, and whose the folders are. A folder on the second drive with the name of one
        # of this backup's shoots that this copy did not make itself is never copied into: refused here, by name.
        view = main_view(root, studio, files)
        mine = (old.get("folders") or [] if isinstance(old, dict) and old.get("layout") == LAYOUT_MAIN
                and same_copy_place(old, place) else [])
        if redo == "all":
            # None of the lost copy is left. A folder it once made is still its own only while there is nothing in
            # it: anything else of that name on this drive is theirs, and is never copied into.
            mine = [f for f in mine if (place / f).is_dir() and holds_nothing(place / f)]
        names = Names()
        for key, e in files.items():
            loc = on_main(key, e, view)
            if loc is None:
                continue
            where_to[key] = (mirror_rel(loc, view, mirror_name), loc)
        for top in sorted({rel.split("/")[0] for rel, _ in where_to.values()} - {MIRROR_RECORDS}):
            holder = names.has(place / top)
            if holder is not None and fold(top) not in {fold(x) for x in mine}:
                raise Refused("folder_there", OUR_WORDS["folder_there"].format(drive=name, folder=holder))

    def dest_of(key):
        if not main:
            return second / Path(*key.split("/"))
        return place / Path(*where_to[key][0].split("/")) if key in where_to else None

    if redo and main and not where_to:      # nothing of this backup is left to copy: the backup's list stays as it is
        raise Refused("nothing_left", OUR_WORDS["culled"].format(**plural(len(files))))
    if redo == "some" and not missing_there(look) and not look["unproved"]:
        # what is wrong is only files they changed on the second drive, which are never written over: there is nothing to
        # copy, so the backup's own list goes on saying what it says
        raise Refused("changed_there", lost_words(look, name))
    in_copy = set()         # (D2) what is still there of a copy that is only being completed, whatever name it has there
    if redo == "some":
        in_copy = {k for k in files if sound(old["files"].get(k))} - set(missing_there(look)) - set(look["resized"])

    # room: what is still to copy, plus the margin the backup keeps
    need = biggest = 0
    for key, e in files.items():
        if key in in_copy:
            continue
        try:
            if dest_of(key) is not None and dest_of(key).stat().st_size == e.get("size"):
                continue
        except OSError:
            pass
        need += max(0, e.get("size") or 0)
        biggest = max(biggest, e.get("size") or 0)
    if biggest > this_computer.FAT_FILE_LIMIT:      # (T32; asked of the drive only when there is such a file)
        most = this_computer.file_limit(place)
        if most is not None and biggest > most:
            raise Refused("too_big", OUR_WORDS["too_big"].format(drive=name, size=backup.human(biggest)))
    free = room_on(place)
    if need and free is not None and free < need * 1.05 + MARGIN:
        raise Refused("no_room", OUR_WORDS["no_room"].format(
            drive=name, need=backup.human(need), free=backup.human(free), short=backup.human(need * 1.05 + MARGIN - free)))
    if running():
        raise Refused("busy", OUR_WORDS["busy"])
    if not card_in:
        # The card is not in, so every file must come from their drive. A photo that has been saved over since
        # the backup can never be copied and checked from there: said now, in words that say what happened,
        # rather than after copying the rest and calling those photos "not found". (Sizes only, a moment.)
        def there(k, e):
            if k in in_copy:
                return True
            try:
                return dest_of(k) is not None and dest_of(k).stat().st_size == e.get("size")
            except OSError:
                return False

        if main:
            edited = [k for k, e in files.items() if not there(k, e) and k in where_to and where_to[k][1]["changed"]]
        else:
            places = drive_places(root, studio, files)
            edited = [k for k, e in files.items()
                      if k not in in_copy and not (rec_ok(studio, second, k, e))
                      and find_on_drive(k, e.get("size"), root, studio, places) is None
                      and there_but_changed(k, root, studio, places)]
        if edited:
            raise Refused("edited", OUR_WORDS["edited_no_card"].format(photos=drive_name(root), **plural(len(edited))))
    return {"arg": str(arg), "root": root, "studio": studio, "manifest": manifest, "session": session, "place": place,
            "second": second, "name": name, "card": card if card_in else None, "layout": layout, "mirror": mirror,
            "mirror_name": mirror_name, "redo": redo, "gone": missing_there(look) if redo == "some" else [],
            "nowhere": look["nowhere"] if redo == "some" else [], "asked": asked,
            "old": old if redo else None, "folders": mine if main and redo == "all" else [],
            "bytes": sum(max(0, e.get("size") or 0) for e in files.values())}


# ---------------------------------------------------------------- the copy

class Stop(Exception):
    """The copy cannot go on right now (a drive went away, or filled up). Run again to finish."""
    def __init__(self, words_key, **more):
        super().__init__(words_key)
        self.key, self.more = words_key, more


def readable(path):
    try:
        with open(path, "rb") as f:
            f.read(1)
        return True
    except OSError:
        return False


def our_failed_copy(r, dst):
    """backup.ours_to_redo, believed only for a record that says a copy of OURS was really started there (D20).
    Every record this file writes for a copy that was started and failed carries "left": what that copy left
    behind. A record with no "left" (the "not found on the drive" note written before Dec 23), or one that says
    "ours": false, was never a copy of ours: whatever is under the photo's name is compared with the backup's
    fingerprint, counted when identical, and never written over."""
    if not r or r.get("ours") is False or "left" not in r:
        return False
    return backup.ours_to_redo(r, dst)


def set_aside_failed(dst, aside, rel):
    """(D15) Move a copy that was recorded as checked and no longer reads as the backup's out from under the
    photo's name, into `aside` (a folder in this copy's own hidden records on the same drive), under its own
    place and name. Never deleted, and never over a file (a second one of the same name gets a number). True
    when it is out of the way; False when it could not be moved (then it stays, and is never written over)."""
    target = Path(aside) / Path(*str(rel).split("/"))
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if os.stat(dst).st_dev != os.stat(target.parent).st_dev:
            return False                    # never a copy-and-delete
        for n in range(1, 100):
            to = target if n == 1 else target.with_name(f"{target.name}.{n}")
            if unlocked(lambda: this_computer.rename_new(dst, to), dst):
                return True
    except OSError:
        pass
    return False


def set_aside_unchecked(dst):
    """A copy that did not pass its check never stays under the photo's name on the second drive: it goes
    back to the unfinished name it was written under (which every later attempt writes afresh, and which no
    backup ever counts as a file). Our own just-written copy only; nothing of theirs is ever moved."""
    for to in (dst.with_name(dst.name + ".studio-partial"), backup.short_scratch(dst)):     # (N5: the photo's own name may
        try:                                                    # leave no room for that ending; the copy's short name then)
            this_computer.replace(dst, to)
            return
        except OSError:
            continue


MOVING_SECONDS = 120.0       # one file taking longer than this has its progress said, and again each time as long passes


class moving:
    """(T4) While one very large file is being copied and read back, neither the record nor the output moves, and the page's
    job, which stops a second copy that says nothing for ten minutes, stopped it half way through a good copy. So a
    line is said every MOVING_SECONDS, and only when bytes really moved since the last one: a drive that has stopped
    answering stays silent, as before. A file that is done sooner says nothing."""
    def __init__(self, dst):
        self.dst, self.beats, self.over = Path(dst), 0, threading.Event()
        self.thread = threading.Thread(target=self.watch, daemon=True)

    def beat(self):
        self.beats += 1

    def far(self):
        size = 0
        for p in (self.dst.with_name(self.dst.name + ".studio-partial"), backup.short_scratch(self.dst)):
            try:
                size = max(size, os.stat(p).st_size)
            except OSError:
                pass
        return size, self.beats

    def watch(self):
        was = self.far()
        while not self.over.wait(MOVING_SECONDS):
            now = self.far()
            if now != was:
                was = now
                say(f"  second copy: still on a large file ({'checking it' if now[1] else 'copying it'})")

    def __enter__(self):
        self.thread.start()
        return self.beat

    def __exit__(self, *_):
        self.over.set()
        self.thread.join(5)
        return False


def copy_all(plan, always=False):
    """Make the copy. Returns (exit code, the line for the page)."""
    arg, manifest, second, name = plan["arg"], plan["manifest"], plan["second"], plan["name"]
    main = plan.get("layout", LAYOUT_MAIN) == LAYOUT_MAIN     # looks like the photo drive; else an older copy, the card's layout
    place, mirror, mirror_name = plan["place"], plan["mirror"], plan["mirror_name"]
    files = manifest["files"]
    total = len(files)
    where = {"root": plan["root"], "studio": plan["studio"]}
    where["places"] = drive_places(where["root"], where["studio"], files)
    where["view"] = main_view(where["root"], where["studio"], files)

    def really_gone(key):
        """(T1) Is there truly nothing at any place the records know for this file, every one of them looked at? Not when a
        place could not be read, nor while a join or a rename is moving the photos: then it "could not be found"."""
        if not nowhere(where["view"], key):
            return False
        if hand[0] is None:
            hand[0] = not _log_state(where["studio"]) or not notes_readable(where["studio"]) or join_in_hand(where["studio"])
        return not hand[0]

    hand = [None]

    def relocate():
        """The backup may settle while this runs (its shoots move up, its records move): find it again."""
        try:
            where["root"], where["studio"] = locate(arg)
        except SystemExit:
            try:
                where["root"], where["studio"] = locate(where["studio"])
            except SystemExit:
                return False
        where["places"] = drive_places(where["root"], where["studio"], files)
        where["view"] = main_view(where["root"], where["studio"], files)
        info = read_json(RUNNING)
        if isinstance(info, dict) and info.get("pid") == os.getpid() and info.get("studio") != str(where["studio"]):
            try:
                write_whole(RUNNING, dict(info, studio=str(where["studio"])))
            except OSError:
                pass
        return True

    # the card: only when it is in, answers, and the ledger says it is the card of this very backup
    card = plan["card"]
    if card is not None:
        try:
            ok = cards.answers(card)
            _, held = cards.check(card) if ok else (None, None)
            if not held or Path(held["studio"]).resolve() != where["studio"].resolve():
                card = None
        except (Exception, SystemExit):  # noqa: BLE001  (anything unreadable: the card is not used)
            card = None

    # the record, log first. A copy to this same place that stopped is carried on; one to another place is kept aside.
    rec_path = where["studio"] / RECORD
    rec, how = read_record(where["studio"], places=[place])
    if how in ("unreadable", "busy"):       # (T38; preflight has just asked the same: a record that went bad since)
        say("REFUSED, before anything was written: " + OUR_WORDS["record_unreadable"])
        return 2, OUR_WORDS["record_unreadable"]
    redo, earlier = plan.get("redo"), []
    if redo:
        # (D2) this backup had a second copy, and it is lost or not whole any more: first the backup's own list stops
        # saying there is one, so nothing calls it made while it is being made again, however that ends.
        try:
            forget_made(where["studio"])
        except OSError:
            line = OUR_WORDS["stopped_photos"].format(drive=name, done="0", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"]
            say("STOPPED: " + line)
            return 3, line
        if not isinstance(rec, dict):
            rec = json.loads(json.dumps(plan["old"])) if isinstance(plan.get("old"), dict) else None
    if redo == "all":
        # the copy that is gone is never forgotten: its whole record is kept aside (below), and the new one says it was
        was = rec if isinstance(rec, dict) else {"to": manifest.get("second"), "to_name": drive_name(manifest["second"]),
                                                 "layout": manifest.get("second_layout") or LAYOUT_CARD}
        earlier = [x for x in was.get("earlier") or [] if isinstance(x, dict)] + [
            {k: was[k] for k in ("to", "to_name", "layout", "drive", "started", "finished", "total") if k in was}]
        log = read_json(where["studio"] / FOLLOW_LOG)
        open_runs = [x for x in (log.get("runs") if isinstance(log, dict) and isinstance(log.get("runs"), list) else [])
                     if isinstance(x, dict) and not x.get("finished")]
        for x in open_runs:             # a move of the lost copy is nobody's to finish on the new one
            x["finished"] = datetime.now().isoformat(timespec="seconds") + " (that copy is gone; a new one is made)"
        if open_runs:
            write_whole(where["studio"] / FOLLOW_LOG, log)
    if isinstance(rec, dict) and (redo == "all" or not (same_copy_place(rec, place)
                                      and (main or same_place(Path(str(rec.get("to") or "")).name, mirror_name))
                                      and rec.get("layout", LAYOUT_CARD) == plan.get("layout", LAYOUT_MAIN))):
        # a copy to another place: its record is kept aside, and so is that record's version before (so it can
        # never stand in for the record of the copy that starts now)
        stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
        for had_, kept_ in ((record_file.prev_path(rec_path), f"second-copy.older-{stamp}.prev.json"),
                            (rec_path, f"second-copy.older-{stamp}.json")):
            try:
                this_computer.rename_new(had_, rec_path.with_name(kept_))
            except OSError:
                pass
        rec = None
    # (D15) a copy that did not end cleanly (it was killed, or it stopped: a drive that dropped out, say) is
    # carried on by reading again every file it had recorded as checked, not by trusting that a file of the right
    # size is still the right file. A copy made in one go never comes here.
    # (Nor does one that went right through and only had photos it could not copy: "through", written once the drive
    # had put everything down and every file was seen in its place. Every later press would read it all again.)
    through = isinstance(rec, dict) and how == "ok" and bool(rec.get("finished")) and rec.get("through") is True
    reread = isinstance(rec, dict) and not through and (how != "ok" or not rec.get("finished") or rec.get("state") == "stopped")
    was_place = rec_place(rec) if isinstance(rec, dict) else None
    if not isinstance(rec, dict):
        rec = {"to": str(second), "to_name": name, "started": datetime.now().isoformat(timespec="seconds"), "files": {}}
        if main:    # where each file is on the second drive ("at"), and the folders this copy made, are kept as it goes
            rec.update({"layout": LAYOUT_MAIN, "place": str(place), "mirror": mirror_name, "folders": list(plan.get("folders") or []),
                        "prefix": where["view"]["prefix"]})
        if earlier:
            rec["earlier"] = earlier
    elif not same_place(str(Path(rec.get("to") or "")), str(second)):
        rec["to"] = str(second)             # (T7) the same drive, plugged in under another path today
        if main:
            rec["place"] = str(place)
    note_drive(rec, place)                  # (T7) which drive this is, by its own ID: a path alone is not a drive
    rec.update({"to_name": name, "state": "copying", "total": total, "bytes": plan["bytes"], "problems": [],
                "reading": "card" if card is not None else "drive", "pid": os.getpid(),
                "photos_name": drive_name(where["root"])})
    rec.setdefault("files", {})
    for k in plan.get("gone") or []:        # (D2) what the look just found missing from a copy that was made
        if rec["files"].get(k, {}).get("ok"):
            rec["files"][k] = {"ok": False, "note": "no longer on the second drive", "left": None, "ours": False}
    if redo == "some":                      # a copy that was made is being completed: known if it is cut off, too
        rec["again"] = True
        rec["gone_both"] = list(plan.get("nowhere") or [])
    # (taken off both drives since the copy was made: nothing to copy, and no reason to call that copy not made)
    both = {k for k in rec.get("gone_both") or [] if sound(rec["files"].get(k))}
    if plan.get("asked"):
        rec["asked"] = True                 # (D5) their yes to this drive, which is in a card reader
    for x in ("finished", "through"):
        rec.pop(x, None)
    recheck = sum(1 for x in rec["files"].values() if x.get("ok")) if reread else 0
    rechecked = [0, 0.0]        # how many read again so far, and when the page and the job were last told

    def counts():
        ok = [r for r in rec["files"].values() if r.get("ok")]
        rec["done"] = len(ok)
        rec["from_card"] = sum(1 for r in ok if r.get("from") == "card")
        rec["from_drive"] = sum(1 for r in ok if r.get("from") == "drive")

    def save(line=None, rest=False, firm=False):
        """rest: the copy is stopping or done (the version before is made the same as the record). firm: wait for
        the drive to have it (the first save, and a folder put on record before it is made)."""
        counts()
        if line is not None:
            rec["line"] = line
        if not where["studio"].is_dir():
            relocate()
        save_record(where["studio"], rec, rest=rest, firm=firm)

    def still_right(kept, entry, there=False):
        """(D15) Does a file recorded as checked by a run that did not end cleanly still read, in full, as the
        backup's? The page is told how far the checking has got, and so is whoever started this copy and is
        watching that it still moves (the backup job stops a second copy that says nothing for ten minutes: the
        count of files done does not change while they are only being read again)."""
        rechecked[0] += 1
        if rechecked[0] == 1 or rechecked[0] % 25 == 0 or time.time() - rechecked[1] >= 20:
            rechecked[1] = time.time()
            of = max(recheck, rechecked[0])
            save(OUR_WORDS["rechecking"].format(drive=name, done=f"{rechecked[0]:,}", total=f"{of:,}"))
            say(f"  second copy: reading again what was already copied, {rechecked[0]}/{of} files")
        return reads_right(kept, entry, there)

    def reads_right(kept, entry, there=False):
        """(there: a file this copy did not make. A clip turned upright on the photo drive since is right either way up, and
        is not ours to put aside; one this copy made is copied afresh, the way up it has there now.)"""
        try:
            with moving(kept) as beat:      # (T4) one very long clip read again: said, so nobody takes it for a stopped drive
                return backup.sha256_of(kept, beat=beat) in ({entry.get("sha256")} if main and not there else hashes_of(entry))
        except OSError as e:
            # One file that will not read while its drive still answers has failed its read-back: set aside and
            # copied afresh, or the copy would stop at it every time. A drive that is not answering stops it.
            if e.errno == errno.EIO and this_computer.listing(kept.parent) is not None:
                return False
            raise Stop("stopped_dest")

    def still_in():
        """Before "it is not there", or "it can't be moved", is put on record: is the second drive answering at all?"""
        if this_computer.listing(place) is None:
            raise Stop("stopped_dest")

    def all_there():
        """Is every file on record as copied really in its place, at its size (names and sizes only)? A drive pulled while
        its path could be made again leaves files in a plain folder of that name. What is not there is not copied."""
        short = []
        for k, x in rec["files"].items():
            if x.get("ok") and k in files and k not in both:
                try:
                    if os.stat(second / Path(*(x.get("at") or k).split("/"))).st_size == files[k].get("size"):
                        continue
                except OSError:
                    pass
                short.append(k)
        for k in short:
            rec["files"][k] = {"ok": False, "note": "not in its place at the end", "left": None, "ours": False}
        return not short

    def put_down():
        """(D7) The drive is asked to put all it was handed onto the disk itself. (A PC flushes through a file, so it is
        given one this copy wrote.) True when the drive is there afterwards, with every copied file in its place."""
        wrote = next((k for k, r in rec["files"].items() if r.get("ok") and r.get("from") in ("card", "drive") and k not in both), None)
        of_ours = second / Path(*(rec["files"][wrote].get("at") or wrote).split("/")) if wrote else mirror
        this_computer.flush_drive(of_ours if this_computer.WINDOWS else mirror)
        return this_computer.listing(place) is not None and all_there()

    def not_right(key, r, kept, rel):
        """(D15) A file an earlier run recorded as checked no longer reads as the backup's. It never stays under
        the photo's name: it is moved into this copy's own hidden records on the second drive (never deleted,
        never over a file) and the photo is copied afresh. One this copy did not make (it was already there,
        identical, when the copy first met it), or one that can't be moved out of the way, is left exactly where
        it is and said as different: never written over. Returns the record to carry on with, or None when the
        file is left alone. A drive that is not answering stops the copy, the record as it was."""
        if r.get("from") != "there" and set_aside_failed(kept, mirror / "set-aside" / "unchecked", rel):
            rec["files"][key] = {"ok": False, "note": "no longer read as the backup's after the copy had stopped; set aside, copied again",
                                 "left": None}
            if not r.get("unproved"):
                aside.append(key)
            save()
            return rec["files"][key]
        still_in()
        rec["files"][key] = {"ok": False, "note": backup.DIFFERS}
        differs.append(key)
        save()
        return None

    save(OUR_WORDS["copying"].format(drive=name, done=f"{sum(1 for r in rec['files'].values() if r.get('ok')):,}", total=f"{total:,}"),
         rest=True)     # (T38: the version before is there from the first save on)
    try:
        mirror.mkdir(parents=True, exist_ok=True)
    except OSError:
        return finish_stopped(rec, save, "stopped_dest", name, total)
    backup.hide(mirror if not main else mirror.parent)

    def in_line():
        """The files copied so far take the folders and names the photo drive has now (a shoot renamed since an
        earlier run stopped, or while this one ran). None when all is in line, else the line of a copy that stops."""
        if not where["studio"].is_dir():
            relocate()
        where["view"] = main_view(where["root"], where["studio"], files)
        try:
            got = align(place, mirror_name, where["view"], where["studio"], rec, files, save, was=was_place)
        except OSError:
            got = {"problems": [OUR_WORDS["follow_cant"]]}
        if got.get("dropped"):              # (T39) the second drive stopped answering while names were being taken
            done = sum(1 for x in rec["files"].values() if x.get("ok"))
            return OUR_WORDS["stopped_dest"].format(drive=name, done=f"{done:,}", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"]
        if not got["problems"] or got.get("only_unproved"):     # (D22: a file left unproved is this copy's to copy again)
            rec.pop("follow", None)         # (a note that it was waiting for this drive, or for something in the way)
            try:
                if (read_json(where["studio"] / LATER, {}) or {}).get("state") == "waiting":
                    write_whole(where["studio"] / LATER, {"state": "", "when": datetime.now().isoformat(timespec="seconds")})
            except OSError:
                pass
            return None
        return OUR_WORDS["follow_problem"].format(drive=name, photos=drive_name(where["root"]), why=" ".join(got["problems"]))

    if main:
        line = in_line()
        if line:
            rec["state"] = "stopped"
            rec["finished"] = datetime.now().isoformat(timespec="seconds")
            if through:
                rec["through"] = True       # (nothing was copied: what the last run knew still holds)
            save(line, rest=True)
            say("PROBLEM: " + line)
            return 1, line
    made = Names()

    pause = 0.0
    try:   # for the tests only: a wait after each file, so a copy of small pretend photos can be cut off part way
        pause = float(os.environ.get("STUDIO_SECOND_COPY_PAUSE_FOR_TESTS") or 0)
    except ValueError:
        pass
    differs, changed, missing, edited, culled, aside = [], [], [], [], [], []
    t0 = time.time()
    stop = None
    for key in sorted(files):
        entry = files[key]
        size = entry.get("size")
        r = rec["files"].get(key)
        turned = bool(entry.get("card_sha256")) and entry["card_sha256"] != entry.get("sha256")
        at, loc = {}, None
        if key in both:
            continue
        try:
            if main:
                # where this file is on the photo drive now says where its copy goes: the same folder, the same name
                if r and r.get("unproved") and r.get("at"):
                    # (D22) a file a rename left unproved. It reads right today: it counts. It does not: it goes
                    # aside in this copy's own hidden records (never deleted) and the photo is copied afresh.
                    kept = place / Path(*r["at"].split("/"))
                    if kept.is_file():
                        good = reads_as(kept, entry)
                        if good or (good is None and reads_right(kept, entry)):     # (None: it could not be read. Asked again,
                            #                               and a drive that has gone stops the copy, the record as it was)
                            for x in ("unproved", "left", "note"):
                                r.pop(x, None)
                            r["ok"] = True
                            save()
                            continue
                        r = not_right(key, r, kept, r["at"])
                        if r is None:
                            continue
                    else:
                        still_in()
                        r = rec["files"][key] = {"ok": False, "note": "no longer on the second drive", "left": None, "ours": False}
                if r and r.get("ok") and r.get("at"):
                    kept = place / Path(*r["at"].split("/"))
                    if kept.is_file() and kept.stat().st_size == size:
                        if not reread or still_right(kept, entry, r.get("from") == "there"):
                            continue    # checked on an earlier run and still there at its size: skip
                        r = not_right(key, r, kept, r["at"])
                        if r is None:
                            continue
                loc = on_main(key, entry, where["view"])
                if loc is None and relocate():
                    loc = on_main(key, entry, where["view"])
                if loc is None:
                    if not where["root"].is_dir():
                        raise Stop("stopped_photos")
                    # (D20) No copy of this file was started on this run, and the record says so: "left" is what
                    # a failed copy of OURS left behind (None: nothing), "ours" whether there is one. Before, this
                    # record had neither, and the next run took whatever was under the photo's name on the second
                    # drive for its own failed copy and wrote over it. An earlier failed copy of ours that is
                    # still on record stays on record.
                    left = r.get("left") if r and not r.get("ok") and r.get("ours") is not False else None
                    rec["files"][key] = {"ok": False, "note": "not found on the drive", "left": left, "ours": left is not None}
                    (culled if really_gone(key) else missing).append(key)
                    save()
                    continue
                rel = mirror_rel(loc, where["view"], mirror_name)
                at = {"at": rel}
                dst = place / Path(*rel.split("/"))
                top = rel.split("/")[0]
                if top != MIRROR_RECORDS and "/" in rel and not ours(rec, top):
                    made.forget()
                    holder = made.has(place / top)
                    if holder is not None:      # a folder of that name appeared since the questions were asked: not ours
                        raise Stop("stopped_folder", folder=holder)
                    rec["folders"].append(top)
                    save(firm=True)             # on record as this copy's own before it is made
            else:
                dst = second / Path(*key.split("/"))
                # checked on an earlier run and still there at its size: skip
                if r and r.get("ok") and dst.is_file() and dst.stat().st_size == size:
                    if not reread or still_right(dst, entry):
                        continue
                    r = not_right(key, r, dst, key)
                    if r is None:
                        continue
            if os.path.lexists(dst) and not our_failed_copy(r, dst):
                # something is already there that is not our own failed copy: compared, never written over
                same = False
                try:
                    right = {entry.get("sha256")} if main else hashes_of(entry)     # a mirror holds what the photo drive holds
                    if dst.is_file() and dst.stat().st_size == size:
                        with moving(dst) as beat:       # (T4)
                            same = backup.sha256_of(dst, beat=beat) in right
                except OSError:
                    pass
                if same:
                    rec["files"][key] = dict({"ok": True, "from": "there", "note": "already there, identical"}, **at)
                else:
                    rec["files"][key] = {"ok": False, "note": backup.DIFFERS}
                    differs.append(key)
                save()
                continue
            only_drive = False
            while True:   # at most twice for one file: the card, then their drive
                # (a clip the backup turned upright is on the card sideways: a mirror takes the upright one, from their drive)
                from_card = card is not None and not only_drive and not (main and turned)
                if from_card:
                    src = card / Path(*key.split("/"))
                    want = entry.get("sha256") if main else (entry.get("card_sha256") or entry.get("sha256"))
                else:
                    want = entry.get("sha256")
                    if main:
                        src, was_changed = loc["src"], loc["changed"]
                    else:
                        src = find_on_drive(key, size, where["root"], where["studio"], where["places"])
                        if src is None and relocate():
                            src = find_on_drive(key, size, where["root"], where["studio"], where["places"])
                        was_changed = src is None and there_but_changed(key, where["root"], where["studio"], where["places"])
                    if src is None:
                        if not where["root"].is_dir():
                            raise Stop("stopped_photos")
                        if only_drive:
                            changed.append(key)      # the card's differs and the drive has none: said as changed
                        elif was_changed:
                            rec["files"][key] = {"ok": False, "note": "changed on the drive since the backup", "left": backup.identity(dst)}
                            edited.append(key)
                        else:
                            rec["files"][key] = {"ok": False, "note": "not found on the drive", "left": backup.identity(dst)}
                            (culled if really_gone(key) else missing).append(key)
                        break
                if rec.get("reading") != ("card" if from_card else "drive"):
                    rec["reading"] = "card" if from_card else "drive"
                    save()
                if main:
                    # log first: which file, and the name it is going under, before its first byte (a small note
                    # of its own; align() reads it when a copy was killed before the record heard of the file)
                    try:
                        if not where["studio"].is_dir():
                            relocate()
                        write_whole(where["studio"] / GOING, {"key": key, "at": at["at"], "place": str(place)})
                    except OSError:
                        pass
                try:
                    this_computer.clear_lock_mark(dst)      # (T2) only ever our own failed copy by now, or nothing at all
                    with moving(dst) as beat:
                        read_hash, back_hash = backup.copy_with_hash(src, dst, beat=beat)
                except OSError as e:
                    rec["files"][key] = {"ok": False, "note": f"{e.__class__.__name__}: {e.strerror or e}", "left": backup.identity(dst)}
                    if not readable(src):
                        if from_card:
                            card = None        # the card came out (or went quiet): the rest comes from their drive
                            say("  the card is not answering any more; carrying on from the copy on the drive")
                            continue
                        if not where["root"].is_dir():
                            raise Stop("stopped_photos")
                        if main and relocate() and (on_main(key, entry, where["view"]) or {}).get("src") not in (None, src):
                            raise Stop("stopped_killed")    # the backup's folders moved while this ran (it settled): run again
                        missing.append(key)
                        break
                    raise Stop("stopped_full" if e.errno == errno.ENOSPC else "stopped_dest")
                if read_hash != back_hash:
                    # the new copy does not read back as it was written: that drive is not to be trusted today
                    rec["files"][key] = {"ok": False, "note": "the copy did not read back the same", "left": backup.identity(dst)}
                    raise Stop("stopped_readback")
                if not want or read_hash != want:
                    # The source is no longer what the backup recorded: not counted, and not left under the
                    # photo's name on the second drive. The card's file gets one more try, from their drive.
                    set_aside_unchecked(dst)
                    rec["files"][key] = {"ok": False, "note": f"the {'card' if from_card else 'drive'}'s file no longer matches the backup's record",
                                         "left": backup.identity(dst)}
                    if from_card:
                        rec.setdefault("notes", []).append(f"{key}: the card's file no longer matches the backup's record")
                        only_drive = True
                        continue
                    changed.append(key)
                    break
                rec["files"][key] = dict({"ok": True, "from": "card" if from_card else "drive"}, **at)
                if not from_card and turned:
                    rec["files"][key]["turned"] = True     # the upright clip from their drive, 36 bytes off the card's
                break
        except Stop as halt:
            stop = halt
            try:
                save()
            except OSError:
                pass
            break
        done = sum(1 for x in rec["files"].values() if x.get("ok"))
        save(OUR_WORDS["copying"].format(drive=name, done=f"{done:,}", total=f"{total:,}"))
        if done % 25 == 0 or done == total:
            say(f"  second copy: {done}/{total} files, {time.time() - t0:.0f} s")
        if pause:
            time.sleep(pause)

    if stop:
        return finish_stopped(rec, save, stop.key, name, total, **stop.more)
    behind = in_line() if main else None      # a shoot renamed while this ran: the copy takes the new names before it is called made
    counts()                                  # (after it: a file it could not prove is not counted, D22)
    if differs or changed or missing or culled or edited or behind or rec["done"] != total:
        settled = not behind and put_down()
        counts()
        parts = []
        if behind:
            parts.append(behind)
        if differs:
            parts.append(OUR_WORDS["differs"].format(drive=name, **plural(len(differs))))
        if changed:
            parts.append(OUR_WORDS["changed"].format(**plural(len(changed))))
        if edited:
            parts.append(OUR_WORDS["edited"].format(**plural(len(edited))))
        if missing:
            parts.append(OUR_WORDS["missing"].format(**plural(len(missing))))
        unsure = unproved_words(rec, name)
        if unsure:
            parts.append(unsure)
        if aside:
            parts.append(OUR_WORDS["put_aside"].format(drive=name, **plural(len(aside))).strip())
        rest = rec["done"]
        if culled:      # (T1) not there any more: they deleted it, or moved it out of its shoot. Not a photo that was lost.
            parts.append(OUR_WORDS["culled"].format(**plural(len(culled))))
        if culled and rest and rest == total - len(culled):
            parts.append(OUR_WORDS["culled_rest"].format(**plural(rest)))
        else:
            parts.append(OUR_WORDS["not_all"].format(done=f"{rest:,}", total=f"{total:,}"))
        rec["problems"] = ([f"{k} already exists on the second drive and is different. Not overwritten; check it by hand." for k in differs]
                           + [f"{k} no longer matches what the backup recorded. Not copied." for k in changed]
                           + [f"{k} has been changed on the drive since the backup. Not copied." for k in edited]
                           + [f"{k} could not be found on the drive. Not copied." for k in missing + culled])
        rec["state"] = "stopped"
        rec["finished"] = datetime.now().isoformat(timespec="seconds")
        if settled:
            rec["through"] = True       # the next press copies what it can and does not read all the rest again
        save(" ".join(parts), rest=True)
        for p in rec["problems"][:20]:
            say("PROBLEM: " + p)
        say(rec["line"])
        return 1, rec["line"]

    # (D7) The files were read back from the computer's own memory as likely as from the drive: the drive is asked to
    # put all it was handed onto the disk itself, once, before anything says this copy is made. (A PC flushes
    # through a file, so it is given one this copy wrote.) A drive that went away meanwhile stops the copy, and so
    # does a file that is not in its place.
    say(OUR_WORDS["settling"].format(drive=name))
    if not put_down():
        return finish_stopped(rec, save, "stopped_dest", name, total)

    # Every file is copied and checked. Only now does the backup's own manifest learn of the second copy,
    # in one whole write, with the manifest before kept beside it once.
    if not where["studio"].is_dir():
        relocate()
    studio = where["studio"]
    mpath = studio / "manifest.json"
    fresh = read_json(mpath)
    if not isinstance(fresh, dict) or set(fresh.get("files") or {}) != set(files) or any(
            not rec["files"].get(k, {}).get("ok") for k in fresh["files"]):
        rec["state"] = "stopped"
        save(OUR_WORDS["stopped_killed"].format(done=f"{rec['done']:,}", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"], rest=True)
        say("STOPPED: the backup's records changed while the copy ran. Run it again.")
        return 3, rec["line"]
    before = studio / BEFORE
    if not before.exists():
        try:
            tmp = before.with_name(f".{before.name}.{os.getpid()}.tmp")
            tmp.write_bytes(mpath.read_bytes())
            if not this_computer.rename_new(tmp, before):
                tmp.unlink()
        except OSError:
            pass
    fresh["second"] = str(second)
    if main:
        fresh["second_layout"] = LAYOUT_MAIN      # (a copy in the card's own layout has no such line, as before)
    for k, e in fresh["files"].items():
        e["second"] = {"ok": True}
        if rec["files"][k].get("turned"):
            e["second"]["turned"] = True
    fresh["second_made"] = datetime.now().isoformat(timespec="seconds")
    save_list(mpath, fresh)
    try:
        write_whole(mirror / "manifest.json", fresh)
        backup.hide(mirror if not main else mirror.parent)
    except OSError:
        pass
    upright = sum(1 for x in rec["files"].values() if x.get("turned"))
    line = OUR_WORDS["done"].format(drive=name, total=f"{total:,}")
    photos = drive_name(where["root"])
    # (in a mirror, an upright clip always comes from their drive, card in or not: it is not "the card wasn't in")
    no_card = rec["from_drive"] - (upright if main else 0)
    if no_card and not rec["from_card"]:
        line += OUR_WORDS["from_drive"].format(photos=photos)
    elif no_card:
        line += OUR_WORDS["some_from_drive"].format(n=f"{no_card:,}", photos=photos)
    if upright:
        line += OUR_WORDS["upright"].format(n=f"{upright:,}", s=" is" if upright == 1 else "s are", s2="" if upright == 1 else "s")
    if aside:
        line += OUR_WORDS["put_aside"].format(drive=name, **plural(len(aside)))
    if main:
        line += OUR_WORDS["like_main"].format(photos=photos)
    if always and not REMEMBER_SECOND:
        say(OUR_WORDS["not_remembered"])
    if always and REMEMBER_SECOND:
        try:
            import studio_file
            sf = studio_file.load()
            why = []
            if studio_file.set_drive(sf.setdefault("drives", {}), "second", str(plan["place"]), why):
                studio_file.save(sf)
                say("Saved: every backup from now on gets a second copy there.")
            elif why:
                say(why[0])
        except Exception as e:  # noqa: BLE001  (the copy is made and checked; the setting can be said again)
            say(f"(could not save it as the usual second copy: {e.__class__.__name__})")
    rebuild_report(studio)                                 # the report now says there is a second copy
    rec["state"] = "done"
    rec["finished"] = fresh["second_made"]
    rec["upright"] = upright
    rec["reading"] = None
    rec.pop("again", None)
    try:
        save(line, rest=True)
    except OSError:
        pass                 # the copy is made, checked and in the manifest; only this note of it could not be written
    if main:
        keep_mirror_record(place, mirror_name, rec)
    say(line)
    return 0, line


def finish_stopped(rec, save, key, name, total, **more):
    rec["state"] = "stopped"
    rec["finished"] = datetime.now().isoformat(timespec="seconds")
    done = sum(1 for x in rec["files"].values() if x.get("ok"))
    line = OUR_WORDS[key].format(drive=name, done=f"{done:,}", total=f"{total:,}", **more) + " " + OUR_WORDS["nothing_removed"]
    try:
        save(line, rest=True)
    except OSError:
        rec["line"] = line
    say("STOPPED: " + line.replace(OUR_WORDS["nothing_removed"], "Nothing was removed. Run it again to carry on."))
    return 3, line


def status(studio, quick=False, manifest=None):
    """How this backup's second copy stands, for the report's page: {"state": "none"|"copying"|"done"|"stopped",
    "done", "total", "name", "card" (is it reading the card right now), "line", "behind", "catch", "old", "lost"}.
    A copy that was made and is not whole any more is not "done" (D2, D22): with its drive plugged in, some of its
    files gone or changed ("lost": "some"), or none of it there ("lost": "all"); or, wherever the drive is, a file
    a rename left unproved ("lost": "unproved"). Then "state" is "stopped", "line" says which, and Make a second
    copy puts it right. "lost" is "" in every other case. With its drive not plugged in nothing is concluded: "done".
    Another drive of the same name plugged in in its place (which is what an erased drive looks like) is "lost": "all"
    too, and "line" says both ways on. Photos they took off both drives are no fault of the copy: "done", and "line" says so.
    quick=True (Your backups, for every row; ask it only of a backup whose list says it has a second copy): one
    listing of the place the copy is in, remembered for a minute, instead of every file's name and size (those only
    when one of the copy's own folders is not there); "behind" and "catch" are not worked out. manifest: the backup's own list, when the
    caller has already read it (then it is not read again).
    behind: the line to show when the copy still has the folders and names from before a rename or a join (its
    drive was not plugged in, another copy was being made, a follow was cut off, or something was in the way); ""
    when it is in line, and while it is set `line` never says the copy has the photo drive's folders and names.
    catch: it is behind and its drive is in now (the report's server then runs follow). old: it is a copy
    of the earlier kind, laid out as the card was. Never a path."""
    studio = Path(studio)
    rec, read_how = read_record(studio, wait=0.3)
    if manifest is None:
        manifest = read_back(studio / "manifest.json", {}, wait=0.3) or {}
    out = _status(studio, rec, read_how, manifest, quick)
    out.setdefault("lost", "")
    out.update({"behind": "", "catch": False, "old": False})
    both = out.pop("both", 0)
    if out["state"] == "done":
        out["old"] = manifest.get("second_layout") != LAYOUT_MAIN
        if read_how == "unreadable":
            # (T38) the backup's own list says the copy is made, every file checked; its own record, which says
            # where each file is and whether it is behind on a rename, can't be read. Said, never passed over.
            try:
                photos = drive_name(locate(studio)[0])
            except (SystemExit, OSError):
                photos = "your photo drive"
            out["behind"] = OUR_WORDS["record_unreadable_made"].format(photos=photos)
    if quick:
        return out
    if isinstance(rec, dict) and rec.get("layout") == LAYOUT_MAIN and out["state"] != "copying" and out["lost"] != "all":
        how = behind_how(studio, rec)
        if how == "problem" and (rec.get("follow") or {}).get("only") == "unproved":
            how = ""            # (D22) its names are in line; the line above already says which files are not proved
        if not how and unread(rec):
            try:
                out["catch"] = place_now(rec) is not None and not running()
            except OSError:
                pass
        if read_how in ("prev", "mirror") and not how:
            # (T38) the record itself can't be read and another copy of it stands in: worth one follow when the
            # drive is in, which finds every file by what is really there and saves the record back whole
            try:
                out["catch"] = place_now(rec) is not None and not running()
            except OSError:
                pass
        if how:
            f = rec.get("follow") or {}
            if f.get("state") not in ("waiting", "problem"):
                f = read_json(studio / LATER, {}) or {}
            out["behind"] = (str(f.get("line") or "") if how != "cut" else "") or OUR_WORDS["follow_part_way"].format(
                drive=str(rec.get("to_name") or "your second drive"))
            # worth a try whenever the drive is in: waiting catches up, a cut-off run is finished, and a problem
            # is looked at again (they may have moved what was in the way). The server asks no oftener than every
            # 20 seconds, and a try that meets the same problem moves and writes nothing.
            try:
                out["catch"] = place_now(rec) is not None and not running()     # (T7: its drive, wherever it is today)
            except OSError:
                pass
            # While it is behind, the made line must not say it has the photo drive's folders and names: cut there.
            cut = out["line"].find(OUR_WORDS["like_main"].split("{photos}")[0])
            if cut >= 0:
                out["line"] = out["line"][:cut]
    if both:                    # (they took photos off both drives: said, and the copy is as made as it was)
        try:
            photos = drive_name(locate(studio)[0])
        except (SystemExit, OSError):
            photos = "your photo drive"
        out["line"] = (out["line"] + " " + OUR_WORDS["gone_both"].format(photos=photos, drive=out["name"], **plural(both))).strip()
    return out


def _status(studio, rec, read_how, manifest, quick=False):
    n = len(manifest.get("files") or {})
    had = has_second(manifest)
    if not isinstance(rec, dict):
        rec = None
    alive = False
    if rec and rec.get("state") == "copying":
        info = running()
        try:
            alive = bool(info) and Path(info.get("studio") or "").resolve() == studio.resolve()
        except OSError:
            alive = False
    if had:
        # the backup's own manifest is what says a second copy is made; the record only adds the honest line
        mine = bool(rec) and same_place(str(Path(rec.get("to") or "")), str(Path(had)))
        if not (mine and alive):     # (alive: every file is checked and it is writing the report; a moment more)
            on = drive_name(had)
            if mine:
                now = place_now(rec)        # (T7) its drive, plugged in under another path today, by that name
                if now is not None and not same_place(str(now), str(rec_place(rec))):
                    on = drive_name(now)
            look = look_kept(studio, rec, manifest, quick)
            if trouble(look):       # (D2, D22) made once, and known not to be whole any more
                everything = look["where"] == "in" and look["all"]
                short = look["where"] == "in" and (missing_there(look) or look["resized"])
                left = 0 if everything else n - len(set(look["gone"]) | set(look["resized"]) | set(look["unproved"]))
                if everything:
                    on = str((look["rec"] or {}).get("to_name") or on)      # (its folder may be gone: by the name on record)
                return {"state": "stopped", "done": left, "total": n, "name": on, "card": False,
                        "lost": "all" if everything else "some" if short else "unproved", "line": lost_words(look, on)}
            both = len(look["nowhere"]) if look["where"] == "in" else 0
            return {"state": "done", "done": n, "total": n, "name": on, "card": False, "both": both,
                    "line": str(rec.get("line") or "") if mine and rec.get("state") == "done" else ""}
    if not rec and read_how == "unreadable":
        # (T38) a copy was started, and its record can't be read: never "no second copy" (the report would offer
        # to make one, and the press would be refused over the folders that copy made)
        return {"state": "stopped", "done": 0, "total": n, "name": "", "card": False, "line": OUR_WORDS["record_unreadable"]}
    if not rec:
        return {"state": "none", "done": 0, "total": n, "name": "", "card": False, "line": ""}
    state = rec.get("state")
    done, total, name = int(rec.get("done") or 0), int(rec.get("total") or 0), str(rec.get("to_name") or "")
    line = str(rec.get("line") or "")
    stopped = OUR_WORDS["stopped_killed"].format(done=f"{done:,}", total=f"{total:,}") + " " + OUR_WORDS["nothing_removed"]
    if state == "copying" and not alive:
        state, line = "stopped", stopped
    elif state == "done":
        state, line = "stopped", stopped   # the record says done but the backup's own manifest does not: never called made
    return {"state": state if state in ("copying", "stopped") else "none", "done": done, "total": total, "name": name,
            "card": state == "copying" and rec.get("reading") == "card", "line": line}


def follow_main(args):
    """second_copy.py follow "<backup>" [--json]   ·   second_copy.py follow --all"""
    as_json = "--json" in args
    args = [x for x in args if x != "--json"]
    if args == ["--all"]:
        n = follow_all()
        say(json.dumps({"ok": True, "followed": n}) if as_json else f"{n} second cop{'y' if n == 1 else 'ies'} brought in line.")
        return 0
    if len(args) != 1:
        sys.exit('usage: second_copy.py follow "<the backup>" [--json]   or   second_copy.py follow --all')
    got = follow(args[0])
    plain = {"none": "This backup has no second copy to bring in line.",
             "card": "This backup's second copy is the earlier kind, laid out as the card was. It is left as it is.",
             "same": "The second copy already has the same folders and names. Nothing to do."}
    line = got.get("words") or plain.get(got["state"]) or OUR_WORDS["follow_cant"]
    if as_json:
        say(json.dumps({"ok": got["state"] in ("followed", "same", "none", "card"), "state": got["state"], "words": line,
                        "moved": got.get("moved", 0)}))
    else:
        say(line)
    return 0 if got["state"] in ("followed", "same", "none", "card") else 3 if got["state"] in ("waiting", "busy") else 1


def main():
    if sys.argv[1:2] == ["follow"]:
        sys.exit(follow_main(sys.argv[2:]))
    ap = argparse.ArgumentParser(
        description=("A second copy of a finished backup, on another drive, with the same shoot folders and photo names as "
                     "the photo drive. Nothing is deleted or written over. "
                     "(second_copy.py follow \"<backup>\" brings a copy in line after a rename or a join.)"),
        epilog="Exit codes: 0 done (or nothing to do), 1 problems, 2 refused before anything was written, 3 stopped part way (run it again).")
    ap.add_argument("backup", help="the backup: its folder, where it was, or its records")
    ap.add_argument("--to", required=True, help="the drive (or a folder on it) the second copy goes on")
    ap.add_argument("--check", action="store_true", help="only ask the questions; write nothing")
    ap.add_argument("--json", action="store_true", help="end with one JSON line {ok, state, words}")
    ap.add_argument("--always", action="store_true",
                    help="no longer saves anything (the second drive is asked each time); kept so an older command still runs")
    ap.add_argument("--replace-lost", action="store_true",
                    help="the drive with this backup's second copy is lost or dead (ask first, and only on their yes): "
                         "make a new one here; the old one stays on record")
    ap.add_argument("--asked", action="store_true",
                    help="the drive is in a card reader, and they have said it is their own and never formatted (ask first)")
    a = ap.parse_args()

    def out(code, state, words):
        if a.json:
            say(json.dumps({"ok": code == 0, "state": state, "words": words}))
        sys.exit(code)

    try:
        plan = preflight(a.backup, a.to, replace_lost=a.replace_lost, asked=a.asked)
    except Refused as r:
        nothing = r.state == "has_one"
        say(("" if nothing else "REFUSED, before anything was written: ") + r.words)
        out(0 if nothing else 2, r.state, r.words)
    ready = OUR_WORDS["ready"].format(n=f"{len(plan['manifest']['files']):,}", size=backup.human(plan["bytes"]), drive=plan["name"])
    if a.check:
        say("OK. " + ready + " Nothing written (a check).")
        out(0, "ready", ready)
    if a.asked and in_reader(plan["place"]):
        import studio_file
        studio_file.mark_asked(plan["place"])       # (a drive with no ID of its own can't be remembered: asked again next time)

    HOME.mkdir(parents=True, exist_ok=True)
    lock = open(LOCK, "a+", encoding="utf-8")
    got = this_computer.try_lock(lock)
    for _ in range(10):
        # The report's page asks "is one running?" by trying this same lock for an instant (running()). A try
        # that lands in that instant is not another copy: ask again for a second before believing it.
        if got is not False:
            break
        time.sleep(0.1)
        got = this_computer.try_lock(lock)
    if got is False:
        lock.close()
        say("REFUSED, before anything was written: " + OUR_WORDS["busy"])
        out(2, "busy", OUR_WORDS["busy"])
    try:
        write_whole(RUNNING, {"pid": os.getpid(), "studio": str(plan["studio"]), "card": str(plan["card"]) if plan["card"] else None,
                              "to_name": plan["name"], "started": datetime.now().isoformat(timespec="seconds")})
        this_computer.awake_while()      # the computer stays awake for as long as this copy runs
        say(f"Second copy of {plan['session']} onto {plan['name']}: {len(plan['manifest']['files']):,} files, {backup.human(plan['bytes'])}.")
        code, line = copy_all(plan, always=a.always)
    finally:
        if got:
            this_computer.unlock(lock)
        lock.close()
    out(code, {0: "done", 1: "problems", 2: "record_unreadable", 3: "stopped"}.get(code, "stopped"), line)


if __name__ == "__main__":
    main()
