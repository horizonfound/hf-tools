#!/usr/bin/env python3
"""The last step of the night: the shoots go where the photographer said, and the
day folder goes away.

During the night everything lands in one day folder ("2026-10-24 saturday card")
so a copy can be paused, resumed and checked as one job. Once every file is
copied, verified, sorted and named, that folder has done its job. Settling:

  - moves each shoot folder up into the place they chose (the drive, or the
    folder on it), next to their other shoots
  - moves the night's records (_studio: the checklist of every file, the
    report, the logs) to a hidden folder there, <their place>/.studio/<night>,
    so the report, renaming and the archive keep working
  - removes the day folder once it is empty (an empty folder only; anything
    else in it and it stays)

Same promises as everything else: only the copy on their drive, never the card;
moves on the same drive only (a rename, never copy-and-delete); nothing
overwritten (if a folder by the same name is already there, nothing moves and
it says why); every move written to settle-log.json first; every photo proved
to be the same file at its new place (its identity on the drive: inode, size,
modified time). Safe to run again at any point: a cut-off settle is finished.

    python3 settle.py "<the day folder>"            settle it
    python3 settle.py "<the day folder>" --dry-run  show what would move

Exit codes: 0 settled (or already) · 1 problems · 3 not now, run it again (a rename or a join of some backup
was at work the whole time this waited; nothing moved) · 6 left together on purpose (a name clash, something
unexpected in the folder, the night not finished, or the place the shoots go can't be written to right now).
"""
import argparse
import errno
import hashlib
import os
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from where import RECORDS, locate  # noqa: E402
import clips  # noqa: E402  (spelled_on_list: the one way a name is looked up in the backup's list of files)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import record_file  # noqa: E402  (a record saved whole, and "can't read it" told from "nothing there")
this_computer.utf8_output()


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


def leave(why):
    say(f"Left together, on purpose: {why}")
    sys.exit(6)


RECORDS_HELD = ("Another program had one of the backup's own files open for a moment (the virus checker, or something "
                "else reading it right then), so its records could not be put away yet. The photos are already in "
                "their folders and nothing is lost. Say go and I'll finish putting them away.")


# Our words (drafts for Dustin and Nicole). Plain, never a path. Each is said only when something is not as usual.
OUR_WORDS = {
    # T24: what the last check found changed in the shoot folders since the backup. Said, never a reason to stop.
    "gone": ("({n} of this backup's files {is_} no longer in {its} shoot folder (deleted or moved since the backup); "
             "left out, the rest are checked.)"),
    "saved_again": ("({n} of this backup's files {was} saved again since the backup (an edit, most likely); "
                    "left exactly as {it_is}, the rest are checked.)"),
    # T24: a photo or a clip whose bytes are not the card's and that does not look like an edit (empty, cut short, or a
    # kind no program saves over). Always a problem: the backup is not put away as done while one stands.
    "damaged": ("{n} photo{s} or video clip{s} on your drive no longer match{es} what came off the card, and may be damaged. "
                "Keep the card as it is, and tell the Assistant."),
    # ... and when a folder was backed up, not a memory card
    "damaged_folder": ("{n} photo{s} or video clip{s} on your drive no longer match{es} what was in the folder you backed up, "
                       "and may be damaged. Keep that folder as it is, and tell the Assistant."),
    # files of the backup that are not on the drive any more, found so by one of its own steps (keep_card below)
    "missing": ("{n} file{s} from this backup {is_} no longer on your drive: {names}. Keep the card as it is. If you took "
                "{it} out yourself, nothing is wrong. If not, back the card up again to get {it} back."),
    "missing_folder": ("{n} file{s} from this backup {is_} no longer where the backup put {it}: {names}. Keep the folder you backed "
                       "up as it is. If you took {it} out yourself, nothing is wrong. If not, back that folder up again to get {it} back."),
    # one of the notes keep_card goes by is there and can't be read, so nothing it may hold is known. Never "safe" then.
    "unread": ("I can't read one of my own notes about this backup right now, so I can't tell whether it is still safe. Keep the "
               "card as it is, and look again in a moment. If this keeps showing, tell the Assistant."),
    "unread_folder": ("I can't read one of my own notes about this backup right now, so I can't tell whether it is still safe. Keep "
                      "the folder you backed up as it is, and look again in a moment. If this keeps showing, tell the Assistant."),
    # T24: a rename or a join made since this settle was cut off was itself cut off
    "rename_cut": ("A rename or a join of these shoots was cut off part way, so I haven't moved anything more. "
                   "Nothing is lost. Finish that rename first, then say go."),
    # T25: a rename or a join (of any backup on this computer) kept its turn for the whole wait. Exit 3.
    "busy": ("A rename or a join is still at work on this computer, or video clips are being turned upright, so the shoots "
             "stay where they are for now. "
             "Nothing was moved. Say go and I'll put them where they belong."),
    # T25: the settle's own log names places that are not where this log itself is today (the drive is under another name)
    "drive_moved": ("The drive this backup is on shows up under a different name today than when its shoots started "
                    "moving, so I haven't moved anything. Eject it, plug it back in, and say go. If you renamed the drive or "
                    "the folder your shoots go in, give it its old name back first."),
    # N6: the computer refused the very first move, before anything had moved. Exit 6, through leave().
    "cant_write": ("I can't write to {place} right now, so the shoots stay together in their backup folder. "
                   "Nothing was moved."),
    # T49: the editing queue could not be told where this backup is now
    "queue_not_followed": ("(I couldn't bring your editing queue up to date with where this backup is now. "
                           "Say go and I'll set it right.)"),
    # a post kit that points at these photos could not be told where they are now (its own record can't be read)
    "kits_not_followed": ("(A post kit that uses these photos couldn't be told where they are now. If its page can't "
                          "find them, press Find my photos there, or tell the Assistant.)"),
    # T19: one of the backup's own records is there and can't be read (damaged), or is in use this instant (a PC)
    "cant_read_record": ("One of this backup's own records can't be read right now, so I haven't moved anything more. "
                         "Nothing is lost: every photo is in its shoot folder. Tell the Assistant."),
    "busy_record": ("One of this backup's own records is in use right now, so I haven't moved anything more. "
                    "Say go in a moment and I'll carry on."),
    "record_prev": "(this backup's list of files was damaged; I'm using the copy of it saved just before.)",
    "cant_save_record": ("I couldn't save one of this backup's own records just now, so I stopped there. Nothing is "
                         "lost: every photo is in its shoot folder. Say go and I'll carry on."),
    # T19: the settle's own log (written before folders move) can't be read
    "cant_read_log": ("I can't read my own note of where this backup's shoots were being moved, so I haven't moved "
                      "anything more. Nothing is lost: every photo is in its shoot folder. Tell the Assistant."),
    "log_prev": ("(my newest note of this move can't be read; the one saved just before it matches where the shoot "
                 "folders are, so I'm carrying on from that one.)"),
    "plan_again": ("(my note of an earlier try at this can't be read, and no shoot folder had moved yet, "
                   "so I'm starting it again from the beginning.)"),
    "settled_again": "(the note that this backup was put away can't be read, so I'm checking it all again.)",
    "settled_note_back": "(the note that this backup was put away couldn't be read, so I wrote it again.)",
    "index_unread": ("(this backup's list of photos can't be read right now. The photos themselves are checked and where "
                     "they belong. Tell the Assistant.)"),
    # any step: the drive itself refused part way (full, read-only, pulled)
    "drive_refused": ("The drive wouldn't let me carry on just now ({why}), so I stopped there. Nothing is lost: every "
                      "photo is still on your drive. Check that the drive is plugged in, has room and can be written to, and say go."),
    # T21: the list of memory cards could not be told where this backup's records are now. Never a failed settle.
    "cards_not_followed": ("(I couldn't update my list of memory cards just now. Your photos are where they belong.)"),
}

NOT_STARTED = "not started"     # N6: a settle log whose very first move was refused; the next run plans afresh
EARLIER_KEPT = 12               # T25: how many earlier runs' problem lists the log keeps under "earlier"
QUEUE_SCRIPT = HERE / "edit_queue.py"
QUEUE_FOLLOW = "follow-settle"  # T49: edit_queue.py follow-settle --from "<day folder>" --to "<records>"
QUEUE_FOLLOW_LIMIT = 120        # seconds


def now():
    return datetime.now().isoformat(timespec="seconds")


def save_log(log_path, log):
    """T19: the settle's log, saved whole or not at all, with the version before kept beside it
    (settle-log.prev.json); the same bytes as before. It was written straight over itself: a stop in that instant
    left it empty, and every later run ended in a Python error with the backup never put away."""
    record_file.write_whole(log_path, log, prev=True)


def stop_plainly(e=None, words=None):
    """T19: one of the Assistant's own records is there and can't be read, or could not be saved. Said in plain
    words, never a Python error. Exit 3 ("not now, run it again") when it was only in use at that instant, else 1."""
    busy = isinstance(e, record_file.Busy)
    say(words or OUR_WORDS["busy_record" if busy else "cant_read_record"])
    sys.exit(3 if busy else 1)


def settings_cant_be_read():
    """T20: the Studio File is there and can't be read. (the plain line, or None.) Nothing is moved while that is so:
    what follows a settle (a second copy, the queue, the card list) leans on it."""
    try:
        import studio_file
        (getattr(studio_file, "peek", None) or studio_file.load)()      # a look only: nothing is saved by asking
        return studio_file.CANT_READ if studio_file.cant_read() else None
    except Exception:  # noqa: BLE001  (a copy of the Assistant with no such check: as before)
        return None


def log_fits(studio, log):
    """T19: does this version of the settle's log describe the settle that is under way here, as the drive has
    things today? It names this very backup (these records are where it says they were, or where it says they
    go), and every shoot folder it lists is in exactly one of its two places. A plan that never began
    ("not started") only fits while no folder has moved; once the records have moved, every folder must be up."""
    try:
        session, parent, records = Path(log["session_was"]), Path(log["parent"]), Path(log["records"])
        folders = log["folders"]
        if not isinstance(folders, list) or not folders or not isinstance(log["ident"], dict):
            return False
        here, there = same_folder(studio, session / "_studio"), same_folder(studio, records)
        if not (here or there):
            return False
        down = [f for f in folders if (session / f).exists()]
        up = [f for f in folders if (parent / f).exists()]
        if set(down) & set(up) or len(down) + len(up) != len(folders):
            return False
        if log.get("status") == NOT_STARTED and up:
            return False
        if there and down:
            return False
        return True
    except (KeyError, TypeError, OSError, AttributeError):
        return False


def nothing_moved(root, studio):
    """T19: true when the records are still in the day folder and every shoot folder the index names is in it too:
    no settle has moved anything, whatever a log says or fails to say."""
    try:
        folders = shoot_folders(studio)
        return studio.name == "_studio" and bool(folders) and all((root / f).is_dir() for f in folders)
    except (OSError, KeyError, TypeError, AttributeError):
        return False


def read_log(root, studio, log_path):
    """The settle's own log as an earlier run left it: (log or None, how). T19: this log is written BEFORE folders
    move, so one that is there and can't be read is never a reason to guess, and never a Python error.
      None, "none"    no log: a first settle, as before.
      log,  "ok"      read as it is.
      log,  "prev"    the newest can't be read (or is gone) and the version saved just before it fits where the
                      shoot folders are today: carried on from that one, and said.
      None, "again"   it can't be read, nothing fits, and nothing has moved (the records and every shoot folder
                      are still in the day folder): planned afresh, and said. The damaged file's bytes are kept
                      beside it when the new plan is saved.
    Stops in plain words when the log is in use this instant (exit 3), and when it can't be read after something
    has moved and no version before fits (exit 1)."""
    state, log = record_file.look(log_path)
    if state == "ok":
        return log, "ok"
    if state == "busy":
        stop_plainly(record_file.Busy(log_path))
    pstate, prev = record_file.look(record_file.prev_path(log_path), wait=0.3)
    if state == "missing" and pstate != "ok":
        return None, "none"
    if pstate == "ok" and log_fits(studio, prev):
        say(OUR_WORDS["log_prev"])
        return prev, "prev"
    if state == "missing":
        return None, "none"     # an older note beside no log at all, and it does not fit the drive: as before
    if nothing_moved(root, studio):
        say(OUR_WORDS["plan_again"])
        return None, "again"
    stop_plainly(words=OUR_WORDS["cant_read_log"])


class _NoLock:
    """Stands in for the lock where there is none to take (a dry run that only looks; a copy of the Assistant
    with no join_shoots.py): the with-line answers True and nothing is held."""
    def __enter__(self):
        return True

    def __exit__(self, *exc):
        return False


def shoot_lock(skip=False):
    """T25: the one lock a rename and a join take before they move anything (join_shoots.held, one for the whole
    computer), so a settle and a rename can never cross: a rename that slipped in between the settle's look at
    the rename log and its own folder moves left the settle saying STOP for good. The settle waits its turn as a
    rename does (rename_shoot.RENAME_WAIT); a job that already holds the lock says so in join_shoots.LOCK_HELD and
    nothing is taken twice. With no rename running the lock is had at once."""
    if skip:
        return _NoLock()
    try:
        import join_shoots
        import rename_shoot
        return join_shoots.held(wait=float(rename_shoot.RENAME_WAIT))
    except Exception:  # noqa: BLE001  (no lock to be had in this copy of the Assistant: carry on without one, as before)
        return _NoLock()


def keep_earlier(log):
    """T25: every run starts its list of problems afresh. Before, one "both or neither exist" stop stayed in the
    log for ever: a later run that did move every folder still read the old line and said STOP, on every run.
    What earlier runs said is kept under "earlier" (the last few, the same list never twice running); a problem
    that still stands is found again by this run's own checks."""
    if log.get("problems"):
        was = list(log["problems"])
        earlier = log.setdefault("earlier", [])
        if not earlier or earlier[-1].get("problems") != was:
            earlier.append({"noted": now(), "status": log.get("status"), "problems": was})
            del earlier[:-EARLIER_KEPT]
    log["problems"] = []


def same_folder(a, b):
    """Is a the very folder b, as the drive has them today? False when either is not there."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def not_started(log, log_path, parent, e):
    """N6: the computer refused the settle's first move (the place the shoots go can't be written to right now)
    and nothing has moved. Said plainly and left together (exit 6), never a Python error. The log says nothing
    was started, so the next run plans afresh rather than finishing a plan that never began."""
    log["status"] = NOT_STARTED
    log["not_started"] = {"when": now(), "detail": str(e)}
    try:
        save_log(log_path, log)
    except OSError:
        pass    # the log could not be changed either: it still says "planned" with nothing moved, which is true
    try:
        import studio_file
        place = studio_file.place_words(parent) or parent.name
    except Exception:  # noqa: BLE001
        place = parent.name or str(parent)
    leave(OUR_WORDS["cant_write"].format(place=place))


def follow_queue(session_was, records):
    """T49: tell the editing queue (and a post kit made from this backup the older way) that the backup's records
    are in their hidden place now: edit_queue.py follow-settle --from "<day folder>" --to "<records>". Before, a
    row made while the backup was left together in its day folder kept pointing at a folder that had gone.
    None when this copy of the Assistant has no such command yet (then nothing is done, as before); True when it
    answered 0; else False and what it said."""
    try:
        if QUEUE_FOLLOW not in QUEUE_SCRIPT.read_text(encoding="utf-8"):
            return None, ""
    except OSError:
        return None, ""
    quiet = {"creationflags": 0x08000000} if this_computer.WINDOWS else {}   # no window on a PC; unproven on a real PC
    try:
        r = subprocess.run([sys.executable, str(QUEUE_SCRIPT), QUEUE_FOLLOW, "--from", str(session_was), "--to", str(records)],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=QUEUE_FOLLOW_LIMIT, **quiet)
    except (OSError, subprocess.SubprocessError) as e:
        return False, e.__class__.__name__
    said = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    return r.returncode == 0, (said[-1][:300] if said else "")


def queue_follows(log, log_path, records):
    """Run follow_queue for a settle that is done. A failure is one plain line and a note in the settle log
    ("queue_follow": retry), which the next run of the settle on this backup tries again; a success clears it."""
    ok, said = follow_queue(log.get("session_was"), records)
    waiting = (log.get("queue_follow") or {}).get("state") == "retry"
    if (ok or ok is None) and not waiting:
        return      # nothing was owed: nothing is written
    if ok or ok is None:
        log.pop("queue_follow", None)
    else:
        log["queue_follow"] = {"state": "retry", "when": now(), "detail": said}
        say(OUR_WORDS["queue_not_followed"])
    try:
        save_log(log_path, log)
    except OSError:
        pass


def kits_follow(log, log_path):
    """ours (kit points): a post kit made while the shoots were still in the day folder points at them in there, and
    is told where they went. One whose own record can't be read right now is named by kit_points.follow and left as it
    is: before, that answer was dropped without a word and the kit's photos read as gone. Now it is one plain line and
    a note in the settle log ("kits_follow": retry), which the next run on this backup tries again. A point moves
    only when the file at the new place is the one it recorded, so asking twice changes nothing."""
    session, parent = Path(log["session_was"]), Path(log["parent"])
    waiting = (log.get("kits_follow") or {}).get("state") == "retry"
    try:
        import kit_points
        unread = list(kit_points.follow([(str(session / f), str(parent / f)) for f in log["folders"]]).get("unread") or [])
    except (Exception, SystemExit):  # noqa: BLE001  (the settle is done; Find my photos is the way back)
        return
    if not unread and not waiting:
        return          # nothing was owed: nothing is written
    if unread:
        log["kits_follow"] = {"state": "retry", "when": now(), "kits": unread}
        say(OUR_WORDS["kits_not_followed"])
    else:
        log.pop("kits_follow", None)
    try:
        save_log(log_path, log)
    except OSError:
        pass


def note_words(gone, saved):
    """The plain lines for what the last check found changed since the backup (T24), one per kind."""
    out = []
    if gone:
        n = len(gone)
        out.append(OUR_WORDS["gone"].format(n=n, is_="is" if n == 1 else "are", its="its" if n == 1 else "their"))
    if saved:
        n = len(saved)
        out.append(OUR_WORDS["saved_again"].format(n=n, was="was" if n == 1 else "were", it_is="it is" if n == 1 else "they are"))
    return out


def from_a_folder(studio):
    """Was this backup made from a folder, not a memory card? (Its lines then never speak of a card.)"""
    try:
        return (record_file.read(Path(studio) / "manifest.json")[0] or {}).get("source_kind") == "folder"
    except (OSError, AttributeError, TypeError):
        return False


def damaged_words(damaged, studio=None):
    """The line about them. With the backup's records at hand, one that was made from a folder never speaks of a card."""
    n, key = len(damaged), "damaged"
    if studio is not None and from_a_folder(studio):
        key = "damaged_folder"
    return OUR_WORDS[key].format(n=n, s="" if n == 1 else "s", es="es" if n == 1 else "")


NAMED = 3                       # at most this many missing files are named in the line; the rest are counted


def missing_words(missing, studio):
    """The line about files of the backup that are not on the drive any more: how many, and their names (never a path)."""
    n, names = len(missing), [Path(x).name for x in missing]
    names = ", ".join(names[:NAMED]) + (f" and {n - NAMED:,} more" if n > NAMED else "")
    return OUR_WORDS["missing_folder" if from_a_folder(studio) else "missing"].format(
        n=f"{n:,}", s="" if n == 1 else "s", is_="is" if n == 1 else "are", it="it" if n == 1 else "them", names=names)


# How sort.py's log names a photo whose bytes it could not prove once it was in its shoot folder (its own problem lines).
SORT_UNPROVED = ("hash mismatch after the move: ", "no hash to check against: ")
SORT_NOT_THERE = ("after the move, ", " is not there")


def unproved_in_sort(studio, unread=None):
    """The photos the sort's own check at its end could not prove (a mismatch, or not there any more), by name. The backup
    stops there, and the report written when the copy ended still said the card was safe. [] on an ordinary day, and
    again once a later run of the sort has proved them."""
    out = []
    for p in _record(Path(studio) / "sort-log.json", unread).get("problems") or []:
        p = str(p)
        if p.startswith(SORT_UNPROVED):
            out.append(p.split(": ", 1)[1])
        elif p.startswith(SORT_NOT_THERE[0]) and p.endswith(SORT_NOT_THERE[1]):
            out.append(p[len(SORT_NOT_THERE[0]):-len(SORT_NOT_THERE[1])])
    return out


# ---------------------------------------------------------------- may this backup be called safe?
#
# ONE place answers it: keep_card(studio). Every page and command that says "every photo checked", "safe to format" or
# "backed up" asks it (home_base.backup_status, backup_job.damaged_in, report_page.damage_line, night.held_backup and,
# through those, the home card, the Done bar, Your backups, the report, Name your shoots, a shoot's page and Eject my card).
# The backup's list of files says every copy was proved the day it was made; this says whether one of the Assistant's own
# steps has found, since then, a copy that is not the card's file any more, or no copy at all:
#   the settle (its log and settled.json) and the sort (its log), a rename, a join, the turning of a clip, and the look at
#   the photos when the card is put in again (DAMAGE_FOUND, a note of ours in the backup's records).
# What a rename, a join, a turned clip, that look or a finished settle put on record is looked at again every time it is
# asked: it stops counting the moment the file on the drive is the card's file again, byte for byte, or is plainly one
# they saved again themselves. On an ordinary day none of those records names anything, and nothing on the drive is looked at.

DAMAGE_FOUND = "damage-found.json"      # {"files": [the backup's own names for them], "when"}
READ_AGAIN_MOST = 500 * 1024 * 1024     # a bigger file is not read by a page to clear it: the step that found it does that
READ_AGAIN_SECONDS = 8.0                # nor does one answer read for longer than this in all; what is left still counts
KEEP_SECONDS = 5.0                      # an answer that says "keep the card" is remembered this long (pages ask often)
NOT_WHERE = "not where it should be after the move: "
RENAME_FAILED = ("could not verify ", "hash mismatch after the rename: ", "no hash to check against: ")
JOIN_FAILED = ("not the same file after the join: ", "no hash to check against: ")
# ... and their lines for a file that was not there at all: (before the place, after it, which of the move's places it is)
NOT_THERE_NOW = (("after the rename, ", " is not there", "to"), ("after the join, ", " is not there", "to"), ("missing: ", "", "from"))
_FOUND, _READ, _KEEP = {}, {}, {}


def _stamp(path):
    try:
        st = os.stat(path)
        return st.st_mtime_ns, st.st_size, st.st_ino
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        return "can't be asked"         # (there or not, nobody knows: looked at below, never taken for "not there")


def _record(path, unread=None):
    """A record for a look only: the version before when the newest can't be read; {} when neither can. With a list handed in as
    `unread`, the record's name goes on it when what it holds is not known: it is in use this instant (the version before may
    lack the very thing it says), or it is damaged and there is no version before. {} is then never "it says nothing"."""
    state, obj = record_file.look(path, wait=0.3)
    if record_file.cant_read(state):
        obj = record_file.look(record_file.prev_path(path), wait=0)[1]
        if unread is not None and (state == "busy" or obj is None):
            unread.append(Path(path).name)
    return obj or {}


def _record_or_stop(path):
    """The same, for a caller that must not carry on without it: raises when what the record holds is not known."""
    unread = []
    obj = _record(path, unread)
    if unread:
        raise record_file.Unreadable(path)
    return obj


def note_found(studio, files):
    """Put on record, in the backup's own records, that copies of these files (by the backup's own names for them) were
    found damaged by a look that keeps no log of its own (the card put in again). Best effort, never raises."""
    try:
        path = Path(studio) / DAMAGE_FOUND
        was = _record_or_stop(path).get("files") or []         # (can't be read: never saved over with only today's names)
        new = [f for f in files if f not in was]
        if new:
            record_file.write_whole(path, {"files": was + new, "when": now()})
    except (OSError, TypeError, AttributeError):
        pass


def _settled(studio, unread, not_read):
    """settled.json; when that can't be read (it is then on the list `not_read`), what the settle's own finished log says,
    which it was written from; and when that can't be read either, it goes on `unread`."""
    obj = _record(studio / "settled.json", not_read)
    if not_read:
        log = record_file.look(studio / "settle-log.json", wait=0.3)[1] or {}
        if log.get("status") == "done":
            return log.get("notes") or {}
        unread += not_read
    return obj


def _found_since(studio, unread):
    """What the Assistant's own steps have on record against this backup's copies: [(kind, place or name, the backup's own
    name for it or None)], kind "damaged" or "missing"; [] on an ordinary day. Read again only when one of the
    records has changed. A record that can't be read right now goes on the list `unread`, and the answer is then not
    remembered: the record will look just the same (time, size) once it can be read again."""
    names = ("settled.json", "rename-log.json", "join-log.json", "clip-rotations.json", DAMAGE_FOUND)
    key = tuple(_stamp(studio / n) for n in names)
    was = _FOUND.get(str(studio))
    if was and was[0] == key:
        return was[1]
    stood_in = []
    out = [("missing", rel, None) for rel in (_settled(studio, unread, stood_in) if key[0] else {}).get("gone") or []]

    def failed(moves, lines, starts):
        for q in map(str, lines):
            kind, side, at = "damaged", "to", next((q[len(x):] for x in starts if q.startswith(x)), None)
            if at is None:
                kind = "missing"
                side, at = next(((s, q[len(a):len(q) - len(z)]) for a, z, s in NOT_THERE_NOW if q.startswith(a) and q.endswith(z)), ("to", None))
            m = next((m for m in moves or [] if isinstance(m, dict) and m.get(side) == at and not m.get("phantom")), None) if at else None
            if m and m.get("original"):             # (one of the backup's own files; their own sidecar is no copy of the card's)
                out.append((kind, at, m["original"]))

    def lost(moves):
        # D1: on the list when the moves were written down, and not there when a cut-off rename or join was finished: missing, as a
        # settle has it. (One culled before is on no list of moves. "gone_since": found gone only by a later look: a quiet note.)
        out.extend(("missing", m["from"], m["original"]) for m in moves or [] if isinstance(m, dict) and m.get("gone")
                   and not m.get("gone_since") and not m.get("phantom") and m.get("original") and m.get("from"))

    for e in (_record(studio / "rename-log.json", unread) if key[1] else {}).get("renames") or []:
        if isinstance(e, dict):
            # ("stood": what a later rename looked at again. One it found damaged and that is gone now still counts.)
            failed(e.get("moves"), list(e.get("problems") or []) + [x.get("problem") for x in e.get("stood") or [] if isinstance(x, dict)
                                                                     and x.get("how") == "no longer there"], RENAME_FAILED)
            lost(e.get("moves"))
    for e in (_record(studio / "join-log.json", unread) if key[2] else {}).get("joins") or []:
        if isinstance(e, dict):
            failed(e.get("moves"), e.get("problems") or [], JOIN_FAILED)
            # (what a later look cleared: only one that was found damaged and is gone now still counts)
            failed([m for m in e.get("moves") or [] if isinstance(m, dict) and m.get("gone")], e.get("problems_were") or [], JOIN_FAILED)
            lost(e.get("moves"))
    for t in (_record(studio / "clip-rotations.json", unread) if key[3] else {}).get("turns") or []:
        if isinstance(t, dict) and t.get("original") and (t.get("problem") in clips.NOT_THE_COPY or t.get("why") in clips.NOT_THE_COPY):
            out.append(("damaged", t.get("file") or t["original"], t["original"]))
    for name in (_record(studio / DAMAGE_FOUND, unread) if key[4] else {}).get("files") or []:
        out.append(("damaged", str(name), str(name)))
    if unread or stood_in:
        return out
    if len(_FOUND) > 2000:
        _FOUND.clear()
    _FOUND[str(studio)] = (key, out)
    return out


def _still_unsettled(studio, unread):
    """(damaged, missing) as the settle's and the sort's own logs have them, while the backup could not be put away
    because of it. The next run of the step decides again, so its word is taken as it is."""
    if (studio / "settled.json").exists():
        return [], []
    log = _record(studio / "settle-log.json", unread)
    damaged = list(log.get("damaged") or [])
    damaged += [f for f in unproved_in_sort(studio, unread) if f not in damaged]
    missing = [str(p)[len(NOT_WHERE):] for p in log.get("problems") or [] if str(p).startswith(NOT_WHERE)]
    lost = [f for f in log.get("folders") or [] if any(str(p).startswith(f"{f}: both or neither of ") for p in log.get("problems") or [])]
    if lost and Path(str(log.get("parent"))).is_dir():          # a whole shoot folder that is in neither of its places
        here = [Path(log[k]) for k in ("session_was", "parent") if log.get(k)]
        missing += [rel for rel in log.get("ident") or {} if Path(rel).parts[0] in lost and not any(os.path.lexists(p / rel) for p in here)]
    return damaged, missing


def _names_of(studio, on_list):
    """Every place a file of this backup has had in the shoot folders -> the backup's own names for what was there."""
    out, at = {}, {}
    for m in _record_or_stop(studio / "sort-log.json").get("moves") or []:
        if m.get("from") and m.get("to"):
            at[on_list(m["from"]) or m["from"]] = m["to"]
    for p in _record_or_stop(studio / "index.json").get("photos") or []:
        if p.get("file"):
            at.setdefault(on_list(p.get("original") or p["file"]) or p.get("original") or p["file"], p["file"])
    for k, rel in at.items():
        out.setdefault(Path(rel).as_posix(), set()).add(k)
    for _done, moves, _staging in later_moves(studio, ""):
        for k, rel in at.items():
            if rel in moves:
                at[k] = moves[rel]
                out.setdefault(moves[rel], set()).add(k)
    return out


def _look_now(studio, found):
    """What of that still stands on the drive this moment: (damaged, missing), each by the name it has. Raises when it
    can't be told (then everything found still stands)."""
    import rename_shoot
    import second_copy
    manifest = record_file.read(studio / "manifest.json")[0] or {}
    files = manifest["files"]
    root = Path(locate(studio)[0])
    on_list = clips.spelled_on_list(files)
    names, asked = None, {}
    for kind, rel, key in found:
        if key is None:
            names = _names_of(studio, on_list) if names is None else names
            for k in names.get(rel) or ():          # (none: a sidecar of their own, never on the card)
                asked.setdefault(k, (kind, rel))
        else:
            asked.setdefault(on_list(key) or key, (kind, rel))
    asked = {k: v for k, v in asked.items() if k in files}
    if not asked:
        return [], []
    view = second_copy.main_view(root, studio, list(files))
    owner = {Path(p["file"]).as_posix(): on_list(p.get("original") or p["file"]) for p in _record_or_stop(studio / "index.json").get("photos") or [] if p.get("file")}
    until, damaged, missing = time.monotonic() + READ_AGAIN_SECONDS, [], []
    try:
        finished = int(datetime.fromisoformat(str(manifest.get("finished"))).timestamp() * 1e9)
    except (ValueError, OverflowError, OSError):
        finished = 1 << 62
    for key, (kind, rel) in asked.items():
        want, there, good = files[key], False, False
        spots = [root / x for x in view["places"].get(key) or [] if owner.get(Path(x).as_posix()) in (None, key)]
        for at in dict.fromkeys(spots + [studio / "from-the-card" / Path(*key.split("/")), root / Path(*key.split("/"))]):
            try:
                st = os.stat(at)
            except OSError:
                continue
            there = True
            if st.st_size == want.get("size") and want.get("sha256"):
                k = (str(at), st.st_ino, st.st_size, st.st_mtime_ns)
                if k not in _READ and st.st_size <= READ_AGAIN_MOST and time.monotonic() < until:
                    try:
                        _READ[k] = sha256_of(at)
                    except OSError:
                        pass
                good = _READ.get(k) == want["sha256"]
            good = good or looks_edited(at, st, [0, want.get("size") or 0, rename_shoot.sorted_at(studio).get(key) or finished])
            if good:
                break
        if not good:
            (damaged if there else missing).append(rel)
    return damaged, missing


def keep_card(studio):
    """May this backup be called safe today? {"damaged": [...], "missing": [...], "line": ""}: with line "" nothing any of the
    Assistant's steps has found stands against it; else the card must be kept (or the folder it was made from) and line
    says why, in plain words with no path. "unread": True when nothing is known against it only because one of the records that
    would say so can't be read right now: the line then says that, and it is no more "safe" than the others. Whether the copy itself was finished and checked is the backup's own list of
    files' to say; both must hold before anything is called safe. Never raises."""
    out, unread = {"damaged": [], "missing": [], "line": "", "unread": False}, []
    try:
        studio = Path(studio)
        damaged, missing = _still_unsettled(studio, unread)
        found = _found_since(studio, unread)
        if found:
            was = _KEEP.get(str(studio))
            if was and was[0] is found and time.monotonic() - was[1] < KEEP_SECONDS:
                now_bad, now_gone = was[2]
            else:
                try:
                    now_bad, now_gone = _look_now(studio, found)
                except (Exception, SystemExit):  # noqa: BLE001  (it can't be told: what was found stands)
                    now_bad = [rel for kind, rel, _ in found if kind == "damaged"]
                    now_gone = [rel for kind, rel, _ in found if kind == "missing"]
                _KEEP[str(studio)] = (found, time.monotonic(), (now_bad, now_gone))
            damaged += [x for x in dict.fromkeys(now_bad) if x not in damaged]
            missing += [x for x in dict.fromkeys(now_gone) if x not in missing]
        out.update(damaged=damaged, missing=missing,
                   line=" ".join(([damaged_words(damaged, studio)] if damaged else []) + ([missing_words(missing, studio)] if missing else [])))
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        unread.append("one of them")            # it could not be told: never the same as nothing against it
    if unread and not out["line"]:
        out.update(unread=True, line=OUR_WORDS["unread_folder" if from_a_folder(studio) else "unread"])
    return out


def settled_notes(studio):
    """For the report (T24): {"gone": [...], "saved_again": [...], "damaged": [...], "missing": [...], "keep": "", "words": [...]}. The first two
    from a settled backup's settled.json; the next three are keep_card's answer (the card must be kept while "keep" says
    something, and that line then comes last in "words"). The lists are empty on an ordinary day. Never raises."""
    try:
        d = record_file.look(Path(studio) / "settled.json")[1] or {}
        gone, saved = list(d.get("gone") or []), list(d.get("saved_again") or [])
    except (OSError, ValueError, AttributeError, TypeError):
        gone, saved = [], []
    keep = keep_card(studio)
    quiet = [] if keep["missing"] else gone         # (the line that says to keep the card names them already)
    return {"gone": gone, "saved_again": saved, "damaged": keep["damaged"], "missing": keep["missing"], "keep": keep["line"],
            "words": note_words(quiet, saved) + ([keep["line"]] if keep["line"] else [])}


def stopped(log, log_path, e, words):
    """A PC would not move a folder or a file because another program had something in it open
    (this_computer.HeldOpen). The log was written before every move and says how far it got, so running
    settle again finishes the job. Not a problem in the log: it is not one, and the next run starts clean."""
    log.setdefault("stops", []).append({"when": datetime.now().isoformat(timespec="seconds"), "status": log.get("status"),
                                        "file": e.src, "detail": str(e)})
    save_log(log_path, log)
    what = "take down the empty folder" if e.src == e.dst else "move"
    say(f"Stopped part way: the {this_computer.COMPUTER} would not {what} {Path(e.src).name} ({e.cause}). "
        "Every move so far is in settle-log.json.")
    say(words)
    sys.exit(1)


def too_long(session, studio, parent, records, folders, ident):
    """Every place the settle would make that is too long on this PC (never on a Mac): their shoot folders and
    photos held to what File Explorer can open, the Assistant's own hidden records to what Python can."""
    theirs = [(parent / f, True) for f in folders] + [(parent / rel, False) for rel in ident]
    own = [(records, True)]
    for dirpath, _, names in os.walk(studio):
        here = records / Path(dirpath).relative_to(studio)
        own.append((here, True))
        own += [(here / n, False) for n in names]
    own += [(records / "from-the-card" / x.name, False) for x in session.iterdir()
            if x.is_file() and this_computer.housekeeping_file(x.name)]
    return ([str(p) for p, folder in theirs if this_computer.path_too_long(p, folder=folder)]
            + [str(p) for p, folder in own if this_computer.records_path_too_long(p, folder=folder)])


def shoot_folders(studio):
    """The top-level folders the sorter made: one per shoot, from where the index says the photos are."""
    index = record_file.read(studio / "index.json", prev=False, missing={})[0]   # (T19) Unreadable is an OSError
    tops = {Path(p["file"]).parts[0] for p in index["photos"] if p.get("original") and len(Path(p["file"]).parts) > 1}
    return sorted(tops)


def identity(root, folders):
    """Every file in the shoot folders -> its identity on the drive. The computer's own notes (Finder's .DS_Store,
    a PC's Thumbs.db) are never on the list (T24): Finder rewrites its note whenever a folder window changes, and
    a rewritten note used to read as "not the same file after the move" and stop a cut-off settle for good."""
    out = {}
    for name in folders:
        for dirpath, _, files in os.walk(root / name):
            for fn in files:
                if this_computer.housekeeping_file(fn):
                    continue
                p = Path(dirpath) / fn
                st = os.stat(p)
                out[p.relative_to(root).as_posix()] = [st.st_ino, st.st_size, st.st_mtime_ns]
    return out


def sha256_of(path, chunk=4 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def list_covers(records, m):
    """Is this version before of the backup's list of files good enough to stand in for the newest one? The copy
    saves the list many times while it works, so the version before can be from half way through, or from before a
    clip was turned upright. Only when it says the copy finished, and it has every photo the index has and every
    file the sort moved, each with the same fingerprint. The index or the sort's log not reading is a no."""
    try:
        files = m.get("files") or {}
        if not m.get("finished") or not files:
            return False
        have = {}
        for k, v in files.items():
            have.setdefault(this_computer.name_key(str(k).replace("\\", "/") if this_computer.WINDOWS else k), []).append(v)
        photos = (record_file.read(Path(records) / "index.json", prev=False)[0] or {}).get("photos") or []
        moves = (record_file.read(Path(records) / "sort-log.json", prev=False, missing={})[0] or {}).get("moves") or []
        asked = [(x.get("original") or x.get("file"), x.get("sha256")) for x in photos] + [(x.get("from"), None) for x in moves]
        for rel, digest in asked:
            got = have.get(this_computer.name_key(rel)) or []
            if not got or (digest and not any(v.get("sha256") == digest for v in got)):
                return False
        return True
    except (OSError, AttributeError, TypeError):
        return False


def backup_hashes(records, strict=False):
    """Where each photo is now -> the hash the backup recorded for it when it came off the card. With strict, a
    record that is there and can't be read is passed on (record_file.Unreadable, an OSError) and never answered
    as "no hashes" (T19); without, {} as before (then nothing passes on a hash it does not have)."""
    try:
        listed, how = record_file.read(records / "manifest.json", missing={})
        if how == "prev" and not list_covers(records, listed):
            raise record_file.Unreadable(records / "manifest.json", "its version before is not the whole list")
        files = (listed or {}).get("files", {})
        photos = (record_file.read(records / "index.json", prev=False, missing={})[0] or {}).get("photos", [])
    except record_file.Unreadable:
        if strict:
            raise
        return {}
    except (OSError, ValueError):
        return {}
    on_list = clips.spelled_on_list(files)
    out = {}
    for p in photos:
        orig = p.get("original") or p.get("file")
        rec = files.get(orig) or {}
        if not rec and this_computer.WINDOWS:  # an older record spelled with backslashes; unproven on a real PC
            rec = files.get(str(orig).replace("/", "\\")) or {}
        if not rec and orig:
            # T15: the index spells a name as the drive lists it, the list of files as the card did (an accent in
            # pieces on a Mac OS Extended drive). Found by its one spelling, when exactly one entry has it.
            rec = files.get(on_list(orig)) or {}
        if rec.get("sha256"):
            out[Path(p["file"]).as_posix()] = rec["sha256"]
    return out


def moves_log(studio, name):
    """This backup's list of renames (rename-log.json) or of joins (join-log.json); {} when there never was one.
    T19, T37: both are written before files move, and both keep a version before. One that is there and can't be
    read, or that is gone with a version before beside it, is read the way its own script reads it
    (rename_shoot.the_log, join_shoots.the_log): the version before, only when the drive looks the way it says. A
    look only: nothing is put back from here. Else record_file.Unreadable (Busy when it is only in use), never
    "no rename was ever started"."""
    path = Path(studio) / name
    state, obj = record_file.look(path)
    if state == "ok":
        return obj
    if state == "busy":
        raise record_file.Busy(path)
    if state == "missing" and record_file.look(record_file.prev_path(path), wait=0.3)[0] == "missing":
        return {}
    try:
        import join_shoots
        import rename_shoot
        its = rename_shoot if name == rename_shoot.LOG else join_shoots
        return its.the_log(studio, locate(studio)[0], look_only=True) or {}
    except (Exception, SystemExit):  # noqa: BLE001  (join_shoots.Stop is not an OSError)
        raise record_file.Unreadable(path)


def gates(studio):
    """The night must be finished and clean before anything moves."""
    # T19: each of these logs is written before files move. One that is there and can't be read is never taken
    # for "no rename was ever started": record_file.Unreadable (an OSError) is passed on, and nothing moves.
    log, how = record_file.read(studio / "sort-log.json", prev=False)
    if how == "missing":
        return "the photos have not been sorted yet"
    if log.get("problems"):
        return "the sort reported problems"
    if log.get("verified", 0) < len(log.get("moves", [])):
        return "not every sorted photo has been checked"
    renames = moves_log(studio, "rename-log.json").get("renames") or []
    for e in renames:
        # half done, or finished with a problem that still stands. (D12: rename_shoot takes a problem off the entry,
        # and keeps it under "stood", once a later run has proved the file or found it was their own edit or their own
        # delete; so one still on the entry is never only a note, whatever standing() says: standing() leaves out a
        # rename that finished with moves still to make.)
        if not e.get("finished") or e.get("problems"):
            return "a rename is unfinished or had problems"
    if renames and standing(studio):
        return "a rename is unfinished or had problems"
    # two shoots being joined into one (join_shoots.py)
    for e in moves_log(studio, "join-log.json").get("joins") or []:
        if not e.get("finished") or e.get("problems"):
            return "a join of two shoots is unfinished or had problems"
    return None


def standing(studio):
    """D12: what still stands from a rename that has finished (rename_shoot.standing): a list, empty when nothing
    does. None when there is no such answer to be had: the log's own entries then decide, as before. An answer of
    any other shape is taken as "something stands", never as "nothing"."""
    try:
        import rename_shoot
        ask = getattr(rename_shoot, "standing", None)
        if not callable(ask):
            return None
        got = ask(studio)
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    if got is None:
        return None
    return list(got) if isinstance(got, (list, tuple)) else [got]


def plan(session, studio):
    parent = session.parent
    try:
        why = gates(studio)
        folders = None if why else shoot_folders(studio)
        known = None if why else backup_hashes(studio, strict=True)
    except record_file.Unreadable as e:
        stop_plainly(e)         # T19: nothing has moved, and nothing does
    if why:
        leave(why)
    if not folders:
        leave("no shoot folders found")
    extras, hidden = [], []
    shoots_here = set(folders) if this_computer.WINDOWS else {unicodedata.normalize("NFC", f) for f in folders}
    for x in session.iterdir():
        # A Mac's older drives (Mac OS Extended, like Big Kahuna) list an accented letter in pieces (the ñ of
        # "Muñoz" as n plus a separate mark) while the index holds it whole, so on a Mac the two spellings of
        # the same letter count as the same name (as rename_shoot.on_disk does). A PC keeps a name as written.
        if x.name == "_studio" or (x.name if this_computer.WINDOWS else unicodedata.normalize("NFC", x.name)) in shoots_here:
            continue
        (hidden if this_computer.housekeeping_file(x.name) and x.is_file() else extras).append(x.name)
    if extras:
        leave(f"there is something else in {session.name}: {', '.join(extras[:5])}")
    clash = [f for f in folders if (parent / f).exists()]
    if clash:
        leave(f"a folder called {clash[0]} is already in {parent.name or parent}")
    if os.stat(session).st_dev != os.stat(parent).st_dev:
        leave("the day folder is on a different drive from its parent")
    records = parent / RECORDS / session.name
    n = 2
    while records.exists():
        records = parent / RECORDS / f"{session.name} {n}"
        n += 1
    ident = identity(session, folders)
    long = too_long(session, studio, parent, records, folders, ident)
    if long:
        say(f"  too long for this {this_computer.COMPUTER}: {long[0]}" + (f" (and {len(long) - 1} more)" if len(long) > 1 else ""))
        leave(f"a photo's new place would be longer than this {this_computer.COMPUTER} allows (260 characters, counting "
              "the drive and every folder on the way), so the shoots stay together in the day folder")
    extra = {}
    for rel in ident:
        if rel not in known:
            try:
                extra[rel] = sha256_of(session / rel)
            except OSError:
                pass
    return {"session_was": str(session), "parent": str(parent), "records": str(records), "folders": folders,
            "hidden_files": hidden, "ident": ident, "extra_hash": extra, "status": "planned",
            "started": datetime.now().isoformat(timespec="seconds"), "problems": []}


def rmdir_any_spelling(path):
    """Take down an empty folder (this_computer.rmdir), whichever way its accents are spelled. T15, N21: a Mac's exFAT
    drive lists a just-made "Séance" with the accent in pieces and then says there is no such folder when asked to
    remove it under that very name; under the other spelling it goes. Only after such a "not there", and never on
    a PC (a name there is what it is written as). A folder with anything in it is refused, as ever."""
    try:
        return this_computer.rmdir(path)
    except FileNotFoundError:
        if this_computer.WINDOWS:
            raise
        for form in ("NFC", "NFD"):
            other = unicodedata.normalize(form, str(path))
            if other != str(path):
                try:
                    return this_computer.rmdir(other)
                except FileNotFoundError:
                    pass
        raise


def take_down_day_folder(session, records):
    """Set the computer's own notes aside with the records, then remove the emptied day folder. rmdir refuses a
    folder with anything else in it (OSError, and it stays); on a PC a folder window holding it is HeldOpen."""
    for x in list(session.iterdir()):
        if x.is_file() and this_computer.housekeeping_file(x.name):
            dst = records / "from-the-card" / x.name
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                this_computer.rename(x, dst)
    rmdir_any_spelling(session)


DAY_FOLDER_LEFT = ("Everything is in its place and checked. One empty folder, {name}, is still there because a folder "
                   "window has it open. It holds nothing now, so you can delete it whenever you like.")


SAVED_OVER = {".jpg", ".jpeg", ".tif", ".tiff", ".psd", ".psb", ".dng", ".png", ".heic", ".heif"}   # kinds an editing program saves over


def looks_edited(path, st, was):
    """T24: this file is there and its bytes are not the card's. Is that an edit somebody saved, or damage? The same
    pulled cable that cuts a settle off can leave a file empty, cut short or ending in nothing, so only what
    really looks like an edit is one: saved later than the plan, of a kind programs save over (a sidecar; a JPEG,
    TIFF, Photoshop, DNG, PNG or HEIC), and whole as far as its two ends can tell. A camera's own RAW or a clip is
    never edited in place. In doubt, False: the backup then says so and the card is kept."""
    kind = Path(path).suffix.lower()
    if st.st_size == 0 or st.st_mtime_ns <= was[2] or (kind != ".xmp" and kind not in SAVED_OVER):
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(16)
            f.seek(max(0, st.st_size - 4096))
            tail = f.read()
    except OSError:
        return False
    if not tail.strip(b"\0"):
        return False
    if kind == ".xmp":
        return head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<") and tail.rstrip(b"\0 \t\r\n").endswith(b">")
    if kind in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff") and b"\xff\xd9" in tail       # its end is there: never one cut short
    if kind == ".png":
        return head.startswith(b"\x89PNG") and b"IEND" in tail
    if st.st_size < was[1]:
        return False            # the other kinds carry no mark at their end: a smaller one may be one cut short
    if kind in (".heic", ".heif"):
        return head[4:8] == b"ftyp"
    if kind in (".psd", ".psb"):
        return head.startswith(b"8BPS")
    return head[:4] in (b"II*\0", b"MM\0*", b"II+\0", b"MM\0+")     # TIFF and DNG


def finish(log, log_path):
    """Everything after the shoot folders are up: records, the empty day folder, the check, the ledger."""
    session, parent, records = Path(log["session_was"]), Path(log["parent"]), Path(log["records"])
    studio_now = session / "_studio"
    log["problems"] = []  # this part is checked afresh on every run
    log.pop("day_folder_left", None)
    # the records move (one rename); the manifest learns where the photos are now
    if studio_now.exists() and not records.exists():
        # T19: the list of files is read through record_file (a damaged one falls back to the version the copy
        # kept, and says so; one that can't be read stops here in plain words) and saved whole with the version
        # before kept: it was written straight over itself, and a stop in that instant left it empty for good.
        try:
            m, how = record_file.read(studio_now / "manifest.json")
            if how == "missing" or (how == "prev" and not list_covers(studio_now, m)):
                raise record_file.Unreadable(studio_now / "manifest.json", "not there, or its version before is not the whole list")
        except record_file.Unreadable as e:
            stop_plainly(e)
        if how == "prev":
            say(OUR_WORDS["record_prev"])
        m.setdefault("dest_was", m.get("dest"))
        m["dest"] = str(parent)
        try:
            record_file.write_whole(studio_now / "manifest.json", m, prev=True)
        except record_file.Busy as e:
            stop_plainly(e)
        except OSError:
            stop_plainly(words=OUR_WORDS["cant_save_record"])
        records.parent.mkdir(parents=True, exist_ok=True)
        if this_computer.WINDOWS:  # a PC shows a folder whose name starts with a dot unless it is marked; a Mac hides it already
            this_computer.hide(records.parent)  # unproven on a real PC
        log["status"] = "records moving"
        save_log(log_path, log)
        try:
            this_computer.rename(studio_now, records)
        except this_computer.HeldOpen as e:
            stopped(log, log_path, e, RECORDS_HELD)
    log_path = records / "settle-log.json"
    # the day folder: the computer's hidden notes (Finder's .DS_Store; on a PC also Thumbs.db) are set aside
    # with the records, then the empty folder comes down
    if session.exists():
        try:
            take_down_day_folder(session, records)
        except this_computer.HeldOpen as e:
            # Only on a PC: a folder window (or File Explorer's own Thumbs.db) holds the emptied day folder. No photo
            # and none of the records are in it any more, so this is no reason to stop: the settle finishes, the
            # empty folder stays, and they are told so plainly (main). Stopping here would leave the records moved
            # and the backup not marked settled, which a later "backup now" does not pick up cleanly.
            log["day_folder_left"] = {"when": datetime.now().isoformat(timespec="seconds"), "detail": str(e)}
        except OSError:
            left = [x.name for x in session.iterdir()]
            log["problems"].append(f"the day folder still has something in it, so it stays: {', '.join(left[:5])}")
    # every photo: the same file, at its new place
    checked = hashed = 0
    hashes = None
    # T24: what changed in a shoot folder between a cut-off settle and this run is theirs to have changed (a reject
    # deleted, an edit saved). It is noted and said, never a problem: before, one deleted reject or one saved
    # sidecar meant the settle could never finish. A file is gone only when its folder's drive is answering.
    gone, saved_again, damaged = [], [], []
    place_there = parent.is_dir()
    for rel, want in log["ident"].items():
        if this_computer.housekeeping_file(Path(rel).name):
            continue    # a log written before the computer's own notes were kept off the list: never counted
        p = parent / rel
        try:
            st = os.stat(p)
        except (FileNotFoundError, NotADirectoryError):
            if place_there:
                gone.append(rel)
            else:
                log["problems"].append(f"not where it should be after the move: {rel}")
            continue
        except OSError:
            log["problems"].append(f"not where it should be after the move: {rel}")
            continue
        if [st.st_ino, st.st_size, st.st_mtime_ns] != want or not want[0]:  # a drive that numbers no file (0) proves nothing
            # Some drives give a file a new number when its folder moves (Microsoft says so of FAT drives;
            # exFAT under Windows is unproven). Then the file is proved the long way: read in full and
            # compared with the hash the backup took. Never a pass without one proof or the other.
            if hashes is None:
                hashes = dict(backup_hashes(records), **log.get("extra_hash", {}))
            want_hash = hashes.get(rel)
            try:
                same = bool(want_hash) and st.st_size == want[1] and sha256_of(p) == want_hash
            except OSError:
                same = False
            if not same:
                if looks_edited(p, st, want):
                    # T24: saved again since the plan was written (Lightroom writing a sidecar). Noted.
                    saved_again.append(rel)
                    continue
                # not the bytes the backup took, and nothing says somebody edited it: it may be damaged
                damaged.append(rel)
                log["problems"].append(f"not the same file after the move: {rel}" if want_hash
                                       else f"could not prove it is the same file after the move (no hash on record): {rel}")
                continue
            hashed += 1
        checked += 1
    if gone and not records.is_dir():
        # the drive stopped answering while this looked: "not there" then says nothing about the photos
        log["problems"] += [f"not where it should be after the move: {rel}" for rel in gone]
        gone = []
    log["checked"] = checked
    log["checked_by_reading"] = hashed
    log.pop("notes", None)
    log.pop("damaged", None)
    if damaged:
        log["damaged"] = damaged        # (T24) for the report: settled_notes() hands it on
    if gone or saved_again:
        log["notes"] = {"gone": gone, "saved_again": saved_again}
    log["status"] = "done" if not log["problems"] else "done with problems"
    log["finished"] = datetime.now().isoformat(timespec="seconds")
    if not log["problems"]:
        # Owed from here: the post kits and the editing queue are told last, after settled.json says this is over. Cut off
        # in between, nothing said they never were. Each note goes when its telling is done (kits_follow, queue_follows).
        for k in ("kits_follow", "queue_follow"):
            log.setdefault(k, {"state": "retry", "when": log["finished"]})
    save_log(log_path, log)
    if not log["problems"]:
        record_file.write_whole(records / "settled.json", settled_note(log), prev=True)    # (T19) whole or not at all
        if not cards_follow(log["session_was"], records):
            say(OUR_WORDS["cards_not_followed"])
    return records, checked


def settled_note(log):
    """What settled.json says, from a settle log that is done."""
    note = {"session_was": log["session_was"], "folders": log["folders"], "when": log["finished"], "checked": log["checked"]}
    for k in ("gone", "saved_again"):               # T24: only when there is something to say
        if (log.get("notes") or {}).get(k):
            note[k] = log["notes"][k]
    return note


def later_moves(studio, since):
    """T24: every rename and join of this backup made since `since` (when this settle was planned), oldest first:
    (finished, {old place: new place}, the folder a join gathered in or None). Raises record_file.Unreadable."""
    out = []
    for name, key in (("rename-log.json", "renames"), ("join-log.json", "joins")):
        for e in moves_log(studio, name).get(key) or []:
            when = str(e.get("started") or e.get("planned") or "")
            if when >= str(since or ""):
                moves = {m["from"]: m["to"] for m in e.get("moves") or [] if m.get("from") and m.get("to") and not m.get("phantom")}
                out.append((when, bool(e.get("finished")), moves, e.get("staging")))
    return [x[1:] for x in sorted(out, key=lambda x: x[0])]


def follow_names(log, studio):
    """T24, T25: a shoot renamed or joined between a cut-off settle and this run is followed, so its folder still goes
    up and its photos are checked where they are. Before, the settle looked for the old names: a folder "neither"
    here nor there for good, or a whole shoot called deleted. The log's folders and list of files take the names
    the rename and join logs give, and only for a file that is really there under the new one and is the same file
    or is no longer under the old one; each is proved afterwards like any other. True when something changed.
    With no rename or join since the plan, nothing is looked at and nothing changes."""
    steps = later_moves(studio, log.get("started"))
    if not steps:
        return False
    session, parent = Path(log["session_was"]), Path(log["parent"])

    def find(rel):
        for root in (session, parent):
            try:
                return os.stat(root / rel)
            except OSError:
                pass
        return None

    def names(rel):
        """Every place the logs could have it now, the newest first (a move that did not happen leaves a file
        in the renamed folder under its old name)."""
        seen = [rel]
        for _done, moves, staging in steps:
            for r in list(seen):
                if r in moves:
                    to = moves[r]
                    rest = Path(*Path(r).parts[1:])
                    seen += [(Path(staging) / Path(*Path(to).parts[1:])).as_posix()] if staging else []
                    seen += [(Path(Path(to).parts[0]) / rest).as_posix(), to]
        return [x for x in dict.fromkeys(reversed(seen)) if x != rel]

    halfway = {r for done, moves, _s in steps if not done for r in moves}
    ident, extra, changed = {}, {}, False
    for rel, want in log["ident"].items():
        old = find(rel)
        now_at = rel
        for r in names(rel):
            st = find(r)
            if st is not None and (old is None or (want[0] and [st.st_ino, st.st_size, st.st_mtime_ns] == want)):
                now_at = r
                break
        if halfway and (find(now_at) is None or now_at != rel) and ({rel, now_at} | set(names(rel))) & halfway:
            say(OUR_WORDS["rename_cut"])
            sys.exit(1)
        ident[now_at] = want
        if rel in (log.get("extra_hash") or {}):
            extra[now_at] = log["extra_hash"][rel]
        changed = changed or now_at != rel
    folders = []
    for f in log["folders"]:
        to = [Path(b).parts[0] for a, b in zip(log["ident"], ident) if Path(a).parts[0] == f and Path(b).parts[0] != f]
        gone_from = find(f) is None or any(same_folder(r / f, r / t) for r in (session, parent) for t in to)
        folders += ([] if to and gone_from else [f]) + to
    if not changed or len(ident) != len(log["ident"]):
        return False
    log["followed"] = {"when": now(), "folders_were": log["folders"]}
    log["ident"], log["folders"] = ident, list(dict.fromkeys(folders))
    if log.get("extra_hash"):
        log["extra_hash"] = extra
    return True


def cards_follow(session_was, records):
    """The list of memory cards now points at the records where they are now. A convenience: the photos are
    already settled, so a failure is one plain line from the caller and never a failed settle. False when it
    could not be done.
    T21: through cards.repoint(was, now) when this copy of the Assistant has it (read, change and save under the
    list's own lock, the version before kept). Without it, as before (load, change, save), except that a list
    which is there and can't be read is left exactly as it is: before, it was read as empty and that empty list
    was saved over it, so every card it knew was forgotten and copied again in full the next time it went in."""
    try:
        import cards
        if callable(getattr(cards, "repoint", None)):
            cards.repoint(str(session_was), str(records))
            how = getattr(cards, "state", None)
            if callable(how) and how() == "unreadable":
                return False
            # repoint never raises and answers 0 both for "no row to move" and "it could not be saved" (a full disk):
            # a row that still names the day folder says which
            return not any(this_computer.same_place(s.get("folder") or "", session_was)
                           for entry in (cards.load().get("cards") or {}).values() for s in entry.get("sessions") or [])
        if record_file.cant_read(record_file.look(cards.LEDGER)[0]):
            return False
        ledger = cards.load()
        for entry in ledger.get("cards", {}).values():
            for s in entry.get("sessions", []):
                if this_computer.same_place(s.get("folder") or "", session_was):
                    s["folder"] = str(records)
        cards.save(ledger)
        return True
    except Exception:  # noqa: BLE001
        return False


def already(root, studio, quiet=False):
    """True when this backup is put away: said, and the small things a last run could not do are done now.
    T19: a note that is there and reads as nothing (a save cut short by an older version) is written again from the
    settle's own log when that log says the settle was done; the photos are not looked for again (a shoot may have
    been renamed since). With a log that does not say so, the settle finishes it, every photo checked. A note that
    is only in use this instant is there, so the backup is put away, as before."""
    sstate, sdone = record_file.look(studio / "settled.json")
    if sstate == "damaged":
        log = record_file.look(studio / "settle-log.json")[1] or {}
        try:
            if log.get("status") != "done" or log.get("problems") or studio.name == "_studio":
                raise KeyError("status")
            sdone = settled_note(log)
            record_file.write_whole(studio / "settled.json", sdone, prev=True)
            say(OUR_WORDS["settled_note_back"])
        except (OSError, KeyError, TypeError, AttributeError):
            if not quiet:
                say(OUR_WORDS["settled_again"])
            return False
    elif sstate == "missing":
        return False
    say(f"Already settled: the shoots are in {root}.")
    try:  # an emptied day folder a PC's folder window held last time comes down now, if it is still there
        was = Path((sdone or {})["session_was"])
        if was.is_dir() and was.parent == root and all(x.is_file() and this_computer.housekeeping_file(x.name)
                                                       for x in was.iterdir()):
            take_down_day_folder(was, studio)
            say(f"The empty folder {was.name} is gone now.")
    except (OSError, ValueError, KeyError):
        pass
    try:    # T49: an editing queue that could not be told where this backup went is told now
        done = record_file.look(studio / "settle-log.json")[1] or {}
        if (done.get("queue_follow") or {}).get("state") == "retry":
            queue_follows(done, studio / "settle-log.json", studio)
        if (done.get("kits_follow") or {}).get("state") == "retry":
            kits_follow(done, studio / "settle-log.json")
    except (OSError, ValueError, AttributeError):
        pass
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session", help="the day folder (or where it was)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    root, studio = locate(a.session)
    if already(root, studio):
        return
    cant = settings_cant_be_read()      # T20
    if cant:
        say(cant)
        sys.exit(1)
    log_path = studio / "settle-log.json"
    # T25: under the lock a rename takes, from the look at the rename log to the last check, so the two never cross
    with shoot_lock(skip=a.dry_run and not log_path.exists() and not record_file.prev_path(log_path).exists()) as got:
        if not got:
            say(OUR_WORDS["busy"])
            sys.exit(3)     # not now, run it again: nothing was planned, nothing moved
        # T25: another settle of this very backup may have finished while this one waited its turn: look again
        try:
            root, studio = locate(a.session)
        except SystemExit:
            root, studio = locate(root)         # they named the records folder, and it has moved since
        if already(root, studio, quiet=True):
            return
        log_path = studio / "settle-log.json"
        done = work(a, root, studio, log_path)
    if done is None:
        return      # a dry run
    log, records, checked = done
    session, parent = Path(log["session_was"]), Path(log["parent"])
    say(f"Settled. {len(log['folders'])} shoot folders in {parent}, {checked:,} files checked, nothing overwritten.")
    for line in note_words(*[(log.get("notes") or {}).get(k) or [] for k in ("gone", "saved_again")]):
        say(line)
    try:    # a second copy made while the shoots were still in the day folder moves its shoots up the same way
        import second_copy
        got = second_copy.follow(records)
        if got.get("words"):
            say(got["words"])
    except Exception:  # noqa: BLE001  (the settle is done; the copy catches up the next time it is looked at)
        pass
    kits_follow(log, records / "settle-log.json")
    queue_follows(log, records / "settle-log.json", records)     # T49
    if log.get("day_folder_left"):
        say(DAY_FOLDER_LEFT.format(name=session.name))


def work(a, root, studio, log_path):
    """The settle itself, with the lock held: the plan (or a cut-off settle's own), the folder moves, the records,
    the check. (log, records, checked) when it is settled; None after a dry run; exits on a stop."""
    earlier = []
    log, _how = read_log(root, studio, log_path)    # (T19) a settle that was cut off: finish it
    if log is not None:
        if log.get("status") == NOT_STARTED:
            # N6: its very first move was refused and nothing moved. Nothing to finish: plan afresh, from how
            # things are today, and keep what that run said.
            earlier = list(log.get("earlier") or []) + [dict(log.get("not_started") or {}, status=NOT_STARTED)]
            log = None
    if log is not None:
        say("Finishing a settle that was cut off.")
        # T25: the log names its places in full. When this very log is at neither of them today (the drive is in
        # under another name), no folder it names can be found, and nothing here could be right: say so and
        # write nothing. Before, that one try left a "both or neither exist" line in the log that never went.
        if not (same_folder(studio, Path(log["session_was"]) / "_studio") or same_folder(studio, log["records"])):
            say(OUR_WORDS["drive_moved"])
            sys.exit(1)
        if a.dry_run:
            say("Dry run. Running this without --dry-run finishes it. Nothing moved.")
            return None
        if log.get("status") == "planned":
            # T19: folders are still to move. The backup's own records are read first, as a fresh plan reads them:
            # with one that can't be read the settle could not finish, so it moves nothing more and says so.
            try:
                backup_hashes(studio, strict=True)
            except record_file.Unreadable as e:
                stop_plainly(e)
        elif record_file.cant_read(record_file.look(studio / "index.json", wait=0.3)[0]):
            say(OUR_WORDS["index_unread"])      # the folders are up already; each file is still proved by itself
        keep_earlier(log)
        try:
            if follow_names(log, studio):       # T24, T25: renamed or joined since the cut-off
                save_log(log_path, log)         # on record before anything moves
        except record_file.Unreadable as e:
            # a rename log that can't be read only matters when something is not where this settle left it
            if not all(any((Path(log[k]) / rel).exists() for k in ("session_was", "parent")) for rel in log["ident"]):
                stop_plainly(e)
        except OSError:
            stop_plainly(words=OUR_WORDS["cant_save_record"])
    else:
        if studio.name != "_studio":
            sys.exit("STOP: these records were moved without a settle log; will not guess.")
        log = plan(root, studio)
        if earlier:
            log["earlier"] = earlier[-EARLIER_KEPT:]
        session, parent = root, root.parent
        say(f"Moving {len(log['folders'])} shoot folder{'s' if len(log['folders']) != 1 else ''} into {parent}:")
        for f in log["folders"]:
            say(f"  {f}")
        say(f"  ({len(log['ident']):,} files; the day folder {session.name} goes once it is empty)")
        if a.dry_run:
            say("Dry run. Nothing moved.")
            return None
        try:
            save_log(log_path, log)  # on record before anything moves
        except record_file.Busy as e:
            stop_plainly(e)
        except OSError as e:
            not_started(log, log_path, parent, e)   # the plan could not be written down: nothing moves

    session, parent = Path(log["session_was"]), Path(log["parent"])
    if log["status"] == "planned":
        up = 0      # shoot folders that are up in their place, moved by this run or before a cut-off
        try:
            for f in log["folders"]:
                src, dst = session / f, parent / f
                if src.exists() and not dst.exists():
                    try:
                        this_computer.rename(src, dst)  # the whole shoot folder, in one step
                    except this_computer.HeldOpen:
                        raise
                    except OSError as e:
                        if up:
                            raise
                        not_started(log, log_path, parent, e)   # N6: refused before anything moved
                    up += 1
                elif dst.exists() and not src.exists():
                    up += 1
                    continue  # moved before the cut-off
                else:
                    log["problems"].append(f"{f}: both or neither of {src} and {dst} exist; left as they are")
        except this_computer.HeldOpen as e:
            stopped(log, log_path, e, this_computer.HeldOpen.words)
        if log["problems"]:
            save_log(log_path, log)
            say("STOP:")
            for p in log["problems"]:
                say(f"  - {p}")
            sys.exit(1)
        log["status"] = "folders moved"
        save_log(log_path, log)

    records, checked = finish(log, log_path)
    if log["problems"]:
        say("PROBLEMS (every move is in settle-log.json):")
        for p in log["problems"][:10]:
            say(f"  - {p}")
        if log.get("damaged"):
            say(damaged_words(log["damaged"], records))
        sys.exit(1)
    return log, records, checked


def drive_said_no(e):
    """The plain line for a drive that refused part way (full, read-only, a read or write error, pulled), or None
    for any other error. Every move so far is in the step's own log, so running it again finishes."""
    why = {errno.ENOSPC: "it is full", errno.EROFS: "it can only be read right now", errno.EIO: "it had trouble reading or writing",
           errno.EACCES: "it isn't letting me change anything", errno.EPERM: "it isn't letting me change anything", errno.ENXIO: "it stopped answering",
           errno.ENODEV: "it stopped answering"}
    if getattr(errno, "EDQUOT", None):
        why[errno.EDQUOT] = "it is full"
    if isinstance(e, this_computer.HeldOpen):
        return e.words
    said = why.get(e.errno)
    return OUR_WORDS["drive_refused"].format(why=said) if said else None


if __name__ == "__main__":
    try:
        main()
    except OSError as e:
        line = drive_said_no(e)
        if not line:
            raise
        say(line)
        sys.exit(1)
