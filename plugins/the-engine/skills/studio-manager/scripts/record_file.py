#!/usr/bin/env python3
"""One way to save one of the Assistant's own records whole, and one way to read one back.

A "record" here is a small JSON file of the Assistant's own (the Studio File, a backup's list of files, the
card list, a log written before files move). Two rules, which every script that uses this file keeps:

  1. A record is saved whole or not at all. It is written under a scratch name of its own beside the real file
     and only then put in place, so a reader in that instant sees the old file or the new one, never an empty
     or half-written one. With prev=True the version before is kept beside it (manifest.json ->
     manifest.prev.json). The file under the record's own name is never moved away first, not even a damaged
     one (its bytes are kept under another name and the one swap replaces it), so there is never a moment with
     no record at all. And so a record that is MISSING while its version before reads fine is never "nothing
     there": the Assistant never deletes a record, so it only ever means a save was cut off, and read() and
     update() answer with the version before (how "prev").
  2. A record that is there and can't be read is never treated as empty, and nothing is saved over it. "Not
     there" (a first time), "in use this instant" (a PC refuses a file for a moment while another program is
     putting a new one in place) and "damaged" (cut short, not JSON) are three different answers: look() and
     read() tell them apart. A damaged file may fall back to the version before; a busy one never does (that
     copy is one save old, and saving it back would lose the newest save).

One more rule, for a log that is written BEFORE files move (sort-log.json, settle-log.json, rename-log.json, the
join log, clip-rotations.json, box-adds.json): its version before is one write behind by design, and the write it
misses can be the plan of the move in hand. When such a log can't be read the step stops with the plain line. It
may carry on from the version before only after looking at where the files really are and finding that the
version before agrees with the drive. Use read(..., prev=False) for those, and look at prev_path() by hand.

Plain Python; imports only this_computer. The same on a Mac and a PC.

Not called records.py on purpose: `records` is already a parameter or a local name in functions all over the
scripts (a backup's records folder), where a call spelled records-dot-read would be a call on a folder path.
"""
import contextlib
import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)

UNREADABLE_WORDS = "One of the Assistant's records can't be read right now. Nothing was changed."      # ours, a draft
BUSY_WORDS = ("One of the Assistant's records is in use right now. Nothing was changed. "
              "Try again in a moment.")                                                             # ours, a draft

SAME = object()    # what update()'s `change` hands back to say "nothing to save" (then nothing is written)


class Unreadable(OSError):
    """A record is there and can't be read, and there is no good version before to use instead. `path` is the
    file; `words` is a plain line for the photographer. str() keeps the file's place, for the log and the chat."""
    words = UNREADABLE_WORDS

    def __init__(self, path, why=""):
        self.path = Path(path)
        self.why = why
        super().__init__(f"{self.words} ({self.path}{': ' + why if why else ''})")


class Busy(Unreadable):
    """A record could not be opened because another program has it right now (or a lock on it was held for longer
    than the wait). A subclass of Unreadable, so one `except record_file.Unreadable` catches both."""
    words = BUSY_WORDS


# ---------------------------------------------------------------- names

def prev_path(path):
    """Where a record's version before is kept: manifest.json -> manifest.prev.json (the pattern
    talking.prev.json, vault.prev.json and post-words.prev.json already follow)."""
    path = Path(path)
    return path.with_name(path.stem + ".prev" + path.suffix)


def _prev_for(path, prev):
    """prev=True: the usual name; a Path (or text): that name, for a record whose earlier copy has one of its own."""
    return prev_path(path) if prev is True else Path(prev)


def _scratch(path):
    """This process's and this thread's own scratch name beside a record: two savers never share one."""
    return path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")


def _drop(tmp):
    """Remove one of our own scratch files (never the real file). Patient on a PC, where the virus checker can
    hold a file just written for a few seconds (as second_copy.write_whole does)."""
    for i in range(40 if this_computer.WINDOWS else 1):
        try:
            os.unlink(tmp)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.05 * (i + 1) if i < 10 else 0.5)


# ---------------------------------------------------------------- reading

def _is(obj, want):
    return want is None or isinstance(obj, want)


def _look(path, want, wait, text=False):
    """(state, obj, the file's bytes). See look()."""
    path = str(path)
    deadline = time.monotonic() + max(0.0, wait or 0.0)
    pause = 0.03
    while True:
        state, obj, raw = "busy", None, None
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except (FileNotFoundError, NotADirectoryError):
            return "missing", None, None
        except IsADirectoryError:
            return "damaged", None, None
        except OSError:
            raw = None                       # there, and it would not open: in use (a PC), or not ours to read
        if raw is not None:
            state = "damaged"
            if text:
                try:
                    obj = raw.decode("utf-8")
                    if obj:
                        return "ok", obj, raw
                except UnicodeDecodeError:
                    return "damaged", None, raw
            elif raw.strip():
                try:
                    obj = json.loads(raw.decode("utf-8-sig"))
                except ValueError:           # cut short, or not JSON (UnicodeDecodeError is a ValueError too)
                    obj = None
                else:
                    if _is(obj, want):
                        return "ok", obj, raw
                    return "damaged", None, raw      # whole JSON of the wrong kind: waiting will not mend it
        # busy, empty or cut short: an older writer that saves in place shows an empty or half file for an
        # instant, and a PC refuses a file while a new one is being put in place. Look again for about a second.
        left = deadline - time.monotonic()
        if left <= 0:
            return state, None, raw
        time.sleep(min(pause, left))
        pause = min(pause * 2, 0.2)


def look(path, want=dict, wait=1.0):
    """(state, obj) for a record; never raises. Four states:
      "ok"       and the record.
      "missing"  and None: no file of that name.
      "busy"     and None: the file is there and could not be opened, even after trying again for about `wait`
                 seconds.
      "damaged"  and None: the file was opened and its contents are positively not a record: not JSON, not a
                 `want` (a type, a tuple of types, or None for any JSON), or empty or cut short and still so
                 after the same wait."""
    state, obj, _ = _look(path, want, wait)
    return state, obj


def cant_read(state):
    """True for the two states that mean "it is there and I could not read it": never "nothing there"."""
    return state in ("busy", "damaged")


def read(path, *, prev=True, missing=None, prev_if_missing=True, want=dict, wait=1.0):
    """(obj, how) for a record.
      how "ok":      the record.
      how "missing": no such file AND no good version before; obj is `missing`.
      how "prev":    the file is DAMAGED, or MISSING, and the version before is good: obj is the version before,
                     and the caller says so where it matters. (A record that is missing beside a good version
                     before is a save that was cut off, never a first time: see the top of this file.)
    Raises Unreadable when the file is damaged and there is no good version before (or prev=False), and Busy
    (a subclass of Unreadable) when it is still in use after the wait. A busy file never falls back to the
    version before. prev: True (the usual name, prev_path), False (never fall back), or a Path of its own.
    prev_if_missing=False is ONLY for a record that the Assistant itself takes away on purpose when its work is
    done (a job's note, a "next card" note) and that is saved with a version before: there a missing file with a
    version before beside it is the ordinary day."""
    state, obj = look(path, want, wait)
    if state == "ok":
        return obj, "ok"
    if state == "busy":
        raise Busy(path)
    if prev and (state == "damaged" or prev_if_missing):
        pstate, pobj = look(_prev_for(path, prev), want, min(wait, 0.3))
        if pstate == "ok":
            return pobj, "prev"
    if state == "missing":
        return missing, "missing"
    raise Unreadable(path)


# ---------------------------------------------------------------- setting a damaged file aside

def set_aside(path):
    """Give a damaged file the name <stem>.damaged-<YYYYMMDD-HHMMSS>-<pid><suffix> beside itself, never over a
    file (this_computer.rename_new). The new path, or None when it could not. Never deletes.
    This MOVES the file, so afterwards there is no record under its own name until something saves one. Nothing
    in this file calls it before a save (write_whole and update keep a damaged file's bytes without moving it);
    it is for a caller that means to leave no record there."""
    path = Path(path)
    for there in _aside_names(path):
        try:
            if this_computer.rename_new(str(path), str(there)):
                return there
        except OSError:
            return None
    return None


def _aside_names(path):
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}"
    for n in ("", "-2", "-3", "-4", "-5"):
        yield path.with_name(f"{path.stem}.damaged-{stamp}{n}{path.suffix}")


def _copy_aside(path, raw, sync=True):
    """Keep a damaged file's bytes under <stem>.damaged-<date>-<pid><suffix> beside it WITHOUT moving the file
    itself: written whole under a scratch name of their own, then given that name (never over a file). The path
    they are kept under. Raises OSError when they could not be kept (a full drive): the caller's save then stops
    with the damaged file still under its own name, the version before untouched, and nothing lost."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.aside.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            if sync:
                f.flush()
                os.fsync(f.fileno())
        for there in _aside_names(path):
            if this_computer.rename_new(str(tmp), str(there)):
                return there
    except BaseException:
        _drop(tmp)
        raise
    _drop(tmp)
    raise OSError(f"no free name to keep the damaged file under ({path})")


# ---------------------------------------------------------------- writing

def _keep_prev(path, prev, want, sync, text):
    """Just before a new version goes in (the new version is already written whole under its scratch name):
    when the file on the drive reads as a record, its bytes are kept whole as the version before (itself written
    under a scratch name, then put in place).
    A file that is there and does NOT read as a record is never copied into the version before, and is never
    moved away either: its bytes are kept under a .damaged-... name (_copy_aside) and the one swap that follows
    replaces it, so a save that fails or is cut off at any point leaves a file under the record's own name. If
    its bytes can't be kept, OSError: the save stops and nothing has changed.
    A file that is there and will not open (in use, or not ours to read) raises Busy: with a version before
    asked for, nothing is ever saved blind over a record whose contents would then be kept nowhere."""
    # A PC gets longer: there a file can be held for a few seconds by the virus checker, and "still will not open"
    # now stops the save.
    state, _, raw = _look(path, want, 3.0 if this_computer.WINDOWS else 1.0, text=text)
    if state == "damaged":
        if raw:                         # an empty file holds nothing to keep; a folder at the path stops the swap itself
            _copy_aside(path, raw, sync)
        return
    if state == "busy":
        raise Busy(path)
    if state != "ok":
        return
    keep = _prev_for(path, prev)
    tmp = _scratch(keep)
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            if sync:
                f.flush()
                os.fsync(f.fileno())
        this_computer.replace(str(tmp), str(keep), tries=60 if this_computer.WINDOWS else 25)
    except OSError:
        _drop(tmp)                      # the version before could not be kept; the save itself still goes ahead


def _write(path, text, prev, sync, patient, want, as_text):
    path = Path(path)
    tmp = _scratch(path)
    try:
        # Text mode, exactly as Path.write_text(text, encoding="utf-8") opens it: a PC writes its own line ends,
        # as every writer this replaces does, so the real file's bytes are what the old line wrote.
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            if sync:
                f.flush()
                os.fsync(f.fileno())
        if prev:
            _keep_prev(path, prev, want, sync, as_text)      # may raise (an OSError): then nothing has changed
        if patient:
            # a PC: the virus checker, or a page reading the list, may hold the file for a few seconds
            this_computer.replace(str(tmp), str(path), tries=60 if this_computer.WINDOWS else 25)
        else:
            os.replace(str(tmp), str(path))      # one try; the caller's next save carries the change
    except OSError:
        _drop(tmp)
        if patient:
            raise
        return False
    except BaseException:
        _drop(tmp)
        raise
    return True


def write_whole(path, obj, *, prev=False, sync=True, patient=True, indent=1, ensure_ascii=True, end_with_newline=False):
    """Save a record whole: json.dumps(obj, indent=indent, ensure_ascii=ensure_ascii) (plus one newline when
    end_with_newline) under a scratch name beside the record, then put in place. The real file's bytes are exactly
    what `Path.write_text(json.dumps(...), encoding="utf-8")` writes, on both computers. On any failure our own
    scratch file is removed, the real file is exactly as it was, and the error is passed on. Returns True.

    prev=True keeps the version before as prev_path(path) (a Path: under that name); see _keep_prev. With it, a
    file that is there and damaged has its bytes kept under a .damaged-... name first (it is never moved away),
    and a file that is there and will not open stops the save with Busy (False with patient=False).
    prev=False is a blind save: whatever is under the name is replaced, unread. To CHANGE a record, use update().
    sync=False is for a record written thousands of times in one run: still a scratch name and a swap, no flush
    to the drive each time.
    patient=False is for those same per-file saves: one try. If the drive or another program refuses it at that
    instant, the scratch file is removed, the record stays as it was, NOTHING is raised and it returns False."""
    text = json.dumps(obj, indent=indent, ensure_ascii=ensure_ascii) + ("\n" if end_with_newline else "")
    return _write(path, text, prev, sync, patient, (dict, list), False)


def write_text_whole(path, text, *, prev=False, sync=True, patient=True):
    """The same for a text file (a .md, a page): whole or not at all, in UTF-8."""
    return _write(path, str(text), prev, sync, patient, None, True)


# ---------------------------------------------------------------- one step: read, change, save

@contextlib.contextmanager
def held(lock_file, wait=10.0):
    """Hold a lock on a file for as long as the work takes, across programs; the computer lets go of it even if
    the holder dies. Yields "held" when it is held, "none" when it can't be had at all (a drive with no such
    locks, a folder that isn't there: the work goes on without one, as before), and False when something else
    kept it for longer than `wait` seconds. The lock file's folder is never made here. (kit._held, in one place
    for new code.)"""
    try:
        f = open(lock_file, "ab")           # never written: only held
    except OSError:
        f = None
    got = "held"
    end = time.monotonic() + wait
    while f is not None:
        mine = this_computer.try_lock(f)
        if mine:
            break
        if mine is False:                   # something else holds it right now
            if time.monotonic() > end:
                got = False
                break
            time.sleep(0.05)
            continue
        f.close()                           # None: no locks on this drive (or this computer)
        f = None
    if f is None:
        got = "none"
    try:
        yield got
    finally:
        if f is not None:
            if got:
                this_computer.unlock(f)
            f.close()


def update(path, change, *, lock=None, wait=10.0, prev=True, fall_back=True, missing=None, want=dict,
           prev_if_missing=True, **dumps):
    """Read a record, change it, save it, as one step under a lock (default: "<the record's name>.lock" beside it).
    Returns (obj, how): how is "ok", "missing" (there was no file and no good version before; `change` was handed
    `missing`, or a new `want()`: {} for a dict record, [] for want=list) or "prev" (the file was damaged, or
    missing beside a good version before: `change` was handed the version before; a damaged file's bytes are
    kept under a .damaged-... name as the new version goes in).

    change(obj) changes obj in place, or hands back a new object to save in its place; handing back
    record_file.SAME saves nothing. It must not copy pictures, start a program or wait on anything: the lock is
    held only for read, change, save.

    The lock: held, or no locks on this drive: carry on. Something else kept it longer than `wait`: Busy is
    raised and nothing is saved (it never saves unlocked because it got tired of waiting).
    The read: a damaged file with no good version before raises Unreadable; a busy file raises Busy. Nothing is
    ever saved over a file that merely could not be opened.
    prev: keep the version before on every save (True, or a Path of its own); False keeps none.
    fall_back=False: a damaged file raises Unreadable even when a version before is there (for a record whose
    earlier copy must never quietly take its place, like the editing queue's); so does a file that is missing
    beside a good version before (never a quiet new start next to an earlier copy that the save after would
    write over). With no version before, a missing file is "missing", the ordinary first time.
    prev_if_missing=False: see read().
    What is saved must be a `want` (a dict for a dict record): anything else is a TypeError before anything is
    written, so a record of the wrong kind can never be put in place.
    **dumps: indent, ensure_ascii, end_with_newline, sync, as write_whole takes them."""
    path = Path(path)
    lock = Path(lock) if lock else path.with_name(path.name + ".lock")
    with held(lock, wait) as got:
        if got is False:
            raise Busy(path, "its lock was held")
        state, obj = look(path, want)
        how = "ok"
        if state == "busy":
            raise Busy(path)
        if state in ("missing", "damaged"):
            pstate, pobj = "missing", None
            if prev and (state == "damaged" or prev_if_missing):
                pstate, pobj = look(_prev_for(path, prev), want, 0.3)
            if pstate == "ok" and fall_back:
                obj, how = pobj, "prev"     # damaged, or a save that was cut off: never "nothing there"
            elif state == "damaged":
                raise Unreadable(path)
            elif pstate == "ok":
                # fall_back=False and the record is missing beside a good version before: not a first time
                # either, and that version may not quietly take its place. Stop, as for a damaged one.
                raise Unreadable(path, "it is missing, and its version before is there")
            else:
                if missing is not None:
                    obj = missing
                else:
                    obj = want() if want in (dict, list) else {}
                how = "missing"
        new = change(obj)
        if new is SAME:
            return obj, how                 # nothing saved, and a damaged file is left exactly where it is
        if new is not None:
            obj = new
        if not _is(obj, want):
            raise TypeError(f"record_file.update: {path.name} holds a {getattr(want, '__name__', want)}, "
                            f"and the change handed back a {type(obj).__name__}")
        # No set-aside here: write_whole(prev=...) keeps a damaged file's bytes under another name only once the
        # new version is safely written, and never moves the file away, so a save that fails changes nothing.
        write_whole(path, obj, prev=prev, **dumps)
        return obj, how
