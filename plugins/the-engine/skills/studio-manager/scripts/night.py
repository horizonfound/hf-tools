#!/usr/bin/env python3
"""The whole night, one command. Runs every step in order and stops only
when something is wrong or when Claude's one look is needed:

  copy + verify (backup.py)  ->  index  ->  groups  ->  contact sheet
  ->  [Claude reads the sheet, writes shoots.json]  ->  sort with the
  suggested names  ->  the morning report (verdict, numbers, the shoots
  with their previews and name boxes, where the photos are)

Safe to run again at any point; each step is skipped once its result exists.

    python3 night.py --source /Volumes/EOS_DIGITAL --dest "/Volumes/Drive" --name "Saturday card"
    python3 night.py --session "<session folder>"          continue a session already started

Exit codes: 0 done · 1 problems (read the report) · 2 stop (missing source
or drive) · 3 paused, or a rename or join was at work (run again) · 4 needs Claude's look (read
_studio/groups-sheet.png, write _studio/shoots.json, run again) · 5 needs
one question about the drive (which one, or is this one theirs: ask what
it prints, save the answer with the command it names, run again) · 7 needs the first-look picks (read the pages it names,
peek_sheets.py pick ..., run again).

One backup at a time on this computer: a second start, from the chat or from a page, says "A backup is
already running." (exit 2) and changes nothing (backup_lock.py).

With --by-time nobody looks (a backup started from the home page, backup_job.py): the card is split into shoots
wherever the camera was quiet for four hours, each shoot gets a placeholder name, and the six first-look photos
are chosen by a script; it never stops with exit 4 or 7.

Their drive and naming come from ~/.studio (studio_file.py), so after the first
run the command is just:  night.py --source /Volumes/CARD
A second copy is never made by itself (Nicole, Nov 23: the second drive is asked
each time, on the report). --second "<a drive>" names one for this one backup: it
is made by second_copy.py after the settle (step 7b), with the same shoot folders
and photo names as the photo drive.
A card the ledger (cards.py) already knows is not copied again.
"""
import argparse
import errno
import json
import os
import re
import stat
import subprocess
import threading
import unicodedata
import time
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backup_lock  # noqa: E402  (one backup at a time on this computer, from the chat or from a page)
import cards  # noqa: E402
import clips  # noqa: E402  (which files are video, and how to say a count)
import studio_file  # noqa: E402
from where import locate, same_place  # noqa: E402
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import record_file  # noqa: E402  (a record is saved whole or not at all, and "can't read it" is never "nothing there")
this_computer.utf8_output()

# v26 drive safety. What this command decided about the card, as the START of a printed line (never indented, never
# after "STOP:"), so the home page's job (backup_job.py) can tell the outcomes apart. backup_job keeps the same six
# strings; a check holds the two equal. The first two are word for word what was always printed.
SAYS = {
    "already": "This card is already safe",                               # exit 0: backed up, its photos in place
    "settled": "This backup is finished and settled",                     # exit 0: finished and put away
    "damaged": "This card was backed up, but",                            # exit 0, nothing put in the card list (D8)
    "cant_tell": "I can't tell whether this card is already backed up",   # exit 2, nothing copied (D17)
    "join": "A rename or join of this backup has to finish first",        # exit 2, nothing copied (T34)
    "unlisted": "Keep the card: not everything on it could be read",      # exit 0 at the end; not in the card list (D6)
}
# The whole lines, ours, all drafts.
OUR_WORDS = {
    "only_a_folder": ("{drive} isn't plugged in right now. There is only a plain folder with its name, on this computer's "
                      "own disk, so nothing was copied. Plug the drive in, then start the backup again."),
    "cant_tell": (SAYS["cant_tell"] + ": that backup's list of files can't be read right now. Nothing was copied. "
                  "Say 'copy it again' for a fresh copy."),
    "damaged": (SAYS["damaged"] + " {n} of its photos on your drive {are} damaged: {they} not the size {they2} copied "
                "at, and nobody saved {them}. Say 'copy it again' for a fresh copy."),
    "damaged_found": (SAYS["damaged"] + " {n} of its photos on your drive no longer {match} what came off the card, and may be "
                      "damaged. Keep the card. Say 'copy it again' for a fresh copy."),     # found by one of its own steps (R1)
    "unlisted": (SAYS["unlisted"] + ". What could be read is copied and checked; the report names the folder that "
                 "could not."),
    "cant_read": ("This backup's own records can't be read right now ({what}), so I have stopped before changing "
                  "anything. Nothing on the card or the drive was changed. Tell the Assistant."),
    "list_put_back": ("(This backup's list of files could not be read, so I put back the copy of it saved just before. "
                      "Nothing else was changed.)"),
    "join": SAYS["join"] + ". Nothing was copied. Finish it, then say backup now.",
    "cant_show": ("6b. No first-look photos for {names}: its photos are a kind this " + this_computer.COMPUTER + " can't show. "
                  "They are copied, checked and in their folder like any other."),
    "drive_question": "5. ONE QUESTION before this backup: is this drive theirs. Nothing is copied and nothing is saved yet.",
    "not_noted": ("   (I couldn't add this card to the list of cards already backed up just now, so another day I may copy "
                  "it again. The backup itself carries on.)"),
    # B4 (review, Dec 24): a list worked out from the copied photos, damaged before anything was sorted
    "list_again": "(One of this backup's own lists, {what}, could not be used, so I'm making it again from the copied photos. The old one is kept beside it.)",
    # B2 (review, Dec 24): a finished backup, and the second copy asked for with it that was never made or never finished
    "second_owed": " The second copy is still to be made.",
    "second_owed_check": ("NOTE: the second copy of this backup is not made, or not finished. Run the same command without --check "
                          "and it is; the card is not copied again."),
    "their_folder": 'You already have a folder called {folder} with files in it. Give this backup another name.',
    "their_folder_auto": '(You already have a folder called "{folder}" with files in it, so this backup is called "{name}".)',
    "set_aside_at": "What was moved out of the way is kept here: {place}",
    "not_listed": ("The backup itself is whole: every photo is copied, checked and in its folder. But I couldn't put "
                   "its shoots on Your backups just now, because the Assistant's own files on this {computer} could not "
                   "be saved. Nothing is lost. Back up the same card (or folder) again and I'll add them; nothing "
                   "is copied twice."),
    "listed_later": ("(Your list of shoots is in use right now, so this backup's shoots go on Your backups the next "
                     "time I look at it.)"),
    "listed_now": "(Its shoots were missing from Your backups, so I put them there.)",
    "still_not_listed": ("(Its shoots are not on Your backups yet, and I couldn't add them just now. The photos are fine. "
                         "I'll try again the next time I look at it.)"),
    "unlisted_not_marked": "   (not everything on the card could be read, so the card is NOT marked as backed up)",
    # the same three about a folder that was backed up instead (no memory card was read, so none is spoken of)
    "unlisted_folder": ("Not everything in the folder could be read. What could be read is copied and checked; the report "
                        "names what could not."),
    "unlisted_not_marked_folder": "   (not everything in the folder could be read, so it is not marked as fully backed up)",
    "unlisted_that_time": "Not everything on the card could be read that time, so the card is not marked safe.",
    "unlisted_that_time_folder": "Not everything in the folder could be read that time, so it is not marked as fully backed up.",
}


# A closed output never stops the backup part way (the Oct 24 rule: "say() never lets a closed pipe stop the work").
# Before Nov 6 it did, on a Mac too: run through `| head -1`, the copy stopped at its first line (exit 120), the card
# not copied; and night.py stopped at its own next line. Our outputs whose reader has gone away ("out", "err").
_GONE = set()


def _reader_gone(e):
    """Is this error the reader of our output having gone away (a `| head` that has read enough, a closed window)?
    A broken pipe on both computers; on a PC also "invalid argument" (EINVAL), which is how Windows reports it
    (as kit.py's say; unproven on a real PC). Anything else is not, and a Mac raises it as before."""
    return isinstance(e, BrokenPipeError) or (this_computer.WINDOWS and isinstance(e, OSError) and e.errno == errno.EINVAL)


def _let_go(which):
    """From now on this output ("out" or "err") goes nowhere: neither a later line nor Python's own last flush at the
    end trips over the closed pipe, which would turn night.py's exit code (0, 4, 7..., read by the skill) into 120."""
    _GONE.add(which)
    stream = sys.stdout if which == "out" else sys.stderr
    try:
        fd = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(fd, stream.fileno())
        finally:
            os.close(fd)
    except (OSError, ValueError, AttributeError):
        null = open(os.devnull, "w", encoding="utf-8")
        if which == "out":
            sys.stdout = null
        else:
            sys.stderr = null


def say(msg):
    """Print one line. If whatever reads our output has gone away, the line goes nowhere and the backup carries on."""
    try:
        print(msg, flush=True)
    except OSError as e:
        if not _reader_gone(e):
            raise
        _let_go("out")


def _can_close(stream):
    """Can the reader of this output go away while we still write to it? A pipe or a socket can (`| head`); a
    terminal or a file can't, and with those the steps write straight to it, exactly as before."""
    try:
        mode = os.fstat(stream.fileno()).st_mode
    except (OSError, ValueError, AttributeError):
        return False
    return stat.S_ISFIFO(mode) or stat.S_ISSOCK(mode)


def _same_pipe(a, b):
    """Are our two outputs one and the same pipe (`2>&1 | ...`)? Then a step's two outputs share one pipe here too,
    so its lines and its errors keep their order. Never on a PC: Windows gives every pipe the number 0, so there a
    step's errors travel apart from its lines and may land a few lines away from where they were printed (nothing
    stops, no file changes; this_computer has no way yet to ask Windows whether two outputs are one pipe)."""
    try:
        x, y = os.fstat(a.fileno()), os.fstat(b.fileno())
    except (OSError, ValueError, AttributeError):
        return False
    return x.st_ino != 0 and (x.st_dev, x.st_ino) == (y.st_dev, y.st_ino)


def _relay(src, which):
    """Pass one step's output on, byte for byte, as it comes. Once our own output has gone, the step's output is
    still read and dropped, so the step never meets the closed pipe and never waits on a full one."""
    try:
        while True:
            try:
                chunk = os.read(src.fileno(), 65536)
            except OSError:
                return
            if not chunk:
                return
            if which in _GONE:
                continue
            stream = sys.stdout if which == "out" else sys.stderr
            try:
                stream.buffer.write(chunk)
                stream.buffer.flush()
            except Exception as e:  # noqa: BLE001  (never let this die: the step would wait on a full pipe)
                if isinstance(e, OSError) and _reader_gone(e):
                    _let_go(which)
                else:
                    _GONE.add(which)
    finally:
        try:
            src.close()
        except OSError:
            pass


def run(script, *args):
    """Run one of the scripts beside this one, streaming its output; return its exit code.
    The computer is asked not to doze off in the middle of a long copy (the Mac's caffeinate; on a PC,
    Windows' own request, made in this_computer.py).
    Written to a terminal or a file, the step writes straight to it, as always. Written to a pipe, the step's output
    comes through here (_relay), so a reader that goes away part way never stops the step: a step meeting the
    closed pipe itself stops there, or ends with Python's 120 (`| head -30` on a pretend card stopped the backup
    at finding the shoots, exit 1, even with every say() of night.py and backup.py made safe).
    A step must never hand a process that outlives it this output (a page server, say): give it a log of its own, as
    fresh.start_server does. Otherwise, written to a pipe, each such step waits 10 more seconds here, and that
    process meets the closed pipe once night.py has gone. No step does today."""
    cmd = this_computer.awake_command([sys.executable, str(HERE / script), *map(str, args)])
    outputs = (("out", sys.stdout), ("err", sys.stderr))
    if not any(which in _GONE or _can_close(stream) for which, stream in outputs):
        return subprocess.run(cmd, **backup_lock.for_a_step()).returncode   # a terminal or a file: exactly as before
    for which, stream in outputs:
        if which in _GONE:
            continue
        try:   # our own lines first, so the step's come after them
            stream.flush()
        except OSError as e:
            if not _reader_gone(e):
                raise
            _let_go(which)
    # a gone output: the step's goes nowhere too; a pipe: through here; a terminal or a file: straight to it
    route = {which: subprocess.DEVNULL if which in _GONE else (subprocess.PIPE if _can_close(stream) else None)
             for which, stream in outputs}
    if route["out"] == subprocess.PIPE and route["err"] == subprocess.PIPE and _same_pipe(sys.stdout, sys.stderr):
        route["err"] = subprocess.STDOUT
    p = subprocess.Popen(cmd, stdout=route["out"], stderr=route["err"], **backup_lock.for_a_step())
    relays = [threading.Thread(target=_relay, args=(src, which), daemon=True)
              for src, which in ((p.stdout, "out"), (p.stderr, "err")) if src is not None]
    for t in relays:
        t.start()
    try:
        code = p.wait()
    except BaseException:
        p.kill()   # as subprocess.run does (Ctrl+C, say)
        p.wait()
        raise
    finally:
        for t in relays:
            t.join(timeout=10)   # the rest of its output, a moment after it ends
    return code


def fresh(a, b):
    """True when file a exists and is newer than file b (or b is missing)."""
    return a.exists() and (not b.exists() or a.stat().st_mtime >= b.stat().st_mtime)


def gb(n):
    return f"{n / 1e12:.1f} TB" if n >= 1e12 else f"{n / 1e9:.0f} GB"


def pictures_missing():
    """None when this computer can make the small pictures the backup needs; otherwise what is missing, in
    plain words (pictures.ready()). Only ever asked where the Mac's own picture tool is not used: on a Mac
    nothing here runs. A pictures.py that cannot be loaded is not the photographer's problem, so it never
    stops the backup here; the preview step says so loudly if it really is broken."""
    try:
        import pictures
        if pictures.use_sips():
            return None
        ok, how = pictures.ready()
        return None if ok else how
    except Exception:  # noqa: BLE001
        return None


def stop_without_pictures():
    """Exit 2 with plain words when this computer cannot make the backup's previews (see pictures_missing).
    Used where a backup is picked up again, so there is nothing to copy and no preflight runs."""
    why = pictures_missing()
    if why:
        say("STOP, before going on:")
        say(f"  - {why}")
        sys.exit(2)


def preflight(source, dest, second, as_folder=False):
    """Plain-words problems that would stop the night, found now rather than at 2am."""
    problems = []
    why = pictures_missing()
    if why:
        # On a PC the previews, the contact sheet and the sneak peeks need one add-on (Pillow). Without it the
        # backup would copy everything and then stop at the first preview, so it is said now, before a byte is
        # copied. (A Mac makes them with its own tool, so on a Mac this never says anything.)
        problems.append(why)
    if not source.is_dir():
        problems.append(f"The card is not there: {source}")
        return problems
    try:
        files = cards.files_on(source)
    except OSError as e:
        return [f"Cannot read the card ({e.__class__.__name__})."]
    if not files:
        problems.append(f"Nothing on the card to copy: {source}")
        return problems
    need = sum(s for _, s in files)
    # Never onto the card itself (on a PC the card can get the letter the photo drive had yesterday). Asked
    # before the test file below is written, so not even that ever lands on the card.
    from backup import onto_itself
    # D4: nor onto any other memory card (the top of the drive looks like one), asked just as early.
    from backup import on_a_card
    onto_card = onto_itself(source, dest, "the backup") or on_a_card(dest)
    if onto_card:
        problems.append(onto_card)
    if second is not None:
        why = onto_itself(source, second, "the second copy") or on_a_card(second)
        if why and why not in problems:
            problems.append(why)
    if not dest.is_dir():
        problems.append(f"The drive is not plugged in or the folder is not there: {dest}")
    elif onto_card:
        pass
    else:
        try:
            probe = dest / ".studio-write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError:
            problems.append(f"Cannot write to the drive: {dest}")
    if second and not second.is_dir():
        problems.append(f"The second-copy folder is not there: {second}")
    # T32: a clip bigger than a drive's format can hold. Found now, not when the copy gets to it.
    from backup import biggest_does_not_fit, source_kind
    for root in (dest, second):
        if root is not None and root.is_dir():
            why = biggest_does_not_fit(files, root, folder=as_folder or source_kind(source) != "card")
            if why and why not in problems:
                problems.append(why)
    # Room: the card's size plus a margin, per physical drive. The main drive and the second copy
    # on one disk need room for both. Found now, before a byte is copied.
    per_copy = need * 1.05 + 2 * 1024 ** 3
    by_dev = {}
    for label, root in (("the drive", dest), ("the second-copy drive", second)):
        if root is None or not root.is_dir():
            continue
        dev = os.stat(root).st_dev
        by_dev.setdefault(dev, {"labels": [], "root": root, "need": 0})
        by_dev[dev]["labels"].append(label)
        by_dev[dev]["need"] += per_copy
    for d in by_dev.values():
        free = this_computer.free_bytes(d["root"])
        if free is None:
            problems.append(f"Cannot tell how much room is on {' and '.join(d['labels'])}: {d['root']}")
            continue
        if free < d["need"]:
            both = len(d["labels"]) > 1
            problems.append(f"Not enough room on {' and '.join(d['labels'])}{' (they are the same drive)' if both else ''}: "
                            f"the card holds {gb(need)}{' and both copies go there' if both else ''}, about {gb(d['need'])} is needed, "
                            f"and there is {gb(free)} free. Free up about {gb(d['need'] - free)} or pick another drive.")
    return problems


def read_or_stop(path, prev=True, missing=None):
    """One of a backup's own records that a decision hangs on (T19): the record; the version saved just before it
    when the file is damaged (prev=True: only the list of files keeps one); `missing` when there is no such file.
    There and unreadable: a plain line and exit 2, in place of a Python error part way through a backup."""
    try:
        return record_file.read(path, prev=prev, missing=missing)[0]
    except record_file.Unreadable:
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what=Path(path).name))
        sys.exit(2)


def list_or_stop(manifest):
    """This backup's list of files, for carrying the backup on (T19): read as read_or_stop reads it. When the file
    itself is damaged (or gone) and the version saved just before it is what was read, that version is first put
    back under the list's own name, whole, so every later step (the sorter, the report, putting the shoots away)
    reads the same list this step decided from, and not a file none of them can read. The damaged bytes are kept
    beside it under a .damaged-... name (record_file does that; an empty file holds nothing to keep); nothing is
    deleted. If it can't be put back just now, nothing has changed and the backup carries on as it would have."""
    try:
        m, how = record_file.read(manifest)
    except record_file.Unreadable:
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what=Path(manifest).name))
        sys.exit(2)
    if how == "prev" and m is not None:
        try:
            record_file.write_whole(manifest, m, prev=True)
            say(OUR_WORDS["list_put_back"])
        except OSError:
            pass
    return m


def groups_of(studio):
    """The groups the backup found (groups.json), or a plain line and exit 2 when that record can't be used."""
    got = read_or_stop(Path(studio) / "groups.json", prev=False)
    if not isinstance(got, dict) or not isinstance(got.get("groups"), list):
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what="groups.json"))
        sys.exit(2)
    return got["groups"]


def another_card(studio, source, name):
    """Plain words when this backup's folder already holds a backup made from a different card
    (backup.not_this_card); None when it holds nothing yet, or this card's own. Its list of files there and
    unreadable (T19): plain words too, never a Python error and never "nothing there"."""
    mpath = studio / "manifest.json"
    try:
        manifest, _ = record_file.read(mpath)
    except record_file.Unreadable:
        return OUR_WORDS["cant_read"].format(what="manifest.json")
    if manifest is None:
        return None
    from backup import inventory, not_this_card
    files, _ = inventory(source)
    return not_this_card(manifest, source, files, name)


def photos_gone(root, studio):
    """(how many of a finished backup's files are no longer where its records say, how many it has), or None when
    that cannot be worked out. The card ledger and a backup's hidden records say a card WAS backed up; only the
    photos being on the drive says it still is (Nov 23 review: shoot folders moved away by hand, the records left
    behind, and the card was called already safe with not one photo looked for).

    D17: "can't tell" is None, never (0, 0). Before, an error, or a list of files that could not be read (which
    counts as a list of none), answered (0, 0): "nothing is gone", and the card was called already safe with its
    photos nowhere on the drive. second_copy.not_in_place's own None is passed on."""
    try:
        import second_copy as rules
        got = rules.not_in_place(root, studio)
    except (Exception, SystemExit):  # noqa: BLE001  (SystemExit, B5: where.locate's "no records" when the list itself is gone)
        return None
    if got is None:
        return None
    try:
        gone, total = got
    except (TypeError, ValueError):
        return None
    if not total:
        return None       # a backup with no files on its list: the list could not be read, or holds nothing
    return gone, total


def join_in_hand(studio):
    """T34: is a rename or a join of this finished backup under way, or cut off half done? The second copy's own
    answer (second_copy.join_in_hand). When it can't be asked, no: then the photos are looked for as before."""
    try:
        import second_copy as rules
        return bool(rules.join_in_hand(studio))
    except Exception:  # noqa: BLE001
        return False


def held_backup(root, studio, card=None):
    """What can be said today of a finished backup that the records say holds this card (D17, D8, T34):
      ("join", None)         a rename or join of it is half done: its photos are between two places
      ("safe", None)         every file on its list is where the backup put it (a photo they saved again counts)
      ("gone", (n, total))   n of its files are no longer where the backup put them
      ("damaged", n)         all there, but n are damaged: no longer what was copied, and nobody saved them (by their size and
                             time, or by what one of the Assistant's own steps has on record: settle.keep_card)
      ("cant-tell", None)    its list of files is unreadable or empty, or the look itself failed
    The list of files is read here first (patient; the version saved just before it when the file is damaged), so
    an unreadable list is "can't tell" whatever the look below would have made of it."""
    if join_in_hand(studio):
        return "join", None
    try:
        manifest, _ = record_file.read(Path(studio) / "manifest.json")
    except record_file.Unreadable:
        return "cant-tell", None
    if not manifest or not manifest.get("files"):
        return "cant-tell", None
    got = photos_gone(root, studio)
    if got is None:
        return "cant-tell", None
    if got[0]:
        return "gone", got
    # D8 (the safe half): are the files that ARE there still the files that were copied? The second copy's own
    # look; None is "can't tell", and then exactly as before: the photos are in place.
    try:
        import second_copy as rules
        changed = rules.changed_in_place(root, studio, card=card)
    except Exception:  # noqa: BLE001  (then as before: the photos are in place)
        changed = None
    if isinstance(changed, dict) and changed.get("damaged"):
        try:        # on record, so every page that shows this backup says it too, not only this answer (R1)
            import settle
            settle.note_found(studio, rules.damaged_files(root, studio, card=card))
        except Exception:  # noqa: BLE001
            pass
        return "damaged", int(changed["damaged"])
    kept = keep_card(studio)            # what any of the Assistant's own steps has found and still stands
    if kept.get("damaged"):
        return "damaged", len(kept["damaged"])
    if kept.get("missing"):
        return "gone", (len(kept["missing"]), got[1])
    if changed is None and join_in_hand(studio):
        return "join", None      # it can't tell, and this is why: a rename or a join began while this was looking (T34)
    if kept.get("unread"):
        return "cant-tell", None     # one of the records that would say "keep the card" can't be read right now
    return "safe", None


def keep_card(studio):
    """settle.keep_card: the one answer to "may this backup be called safe?". Nothing against it when it can't be asked."""
    try:
        import settle
        return settle.keep_card(studio)
    except (Exception, SystemExit):  # noqa: BLE001
        return {}


def say_keep(studio):
    """Beside a line that says a card was copied, or a backup is finished: why its card must be kept all the same, when it must."""
    line = keep_card(studio).get("line")
    if line:
        say(line)


UNREAD_WAIT = 8.0       # seconds: a PC's virus checker can hold a record that was only just written


def not_safe_after_all(studio):
    """The last word of a backup that got to its end while photos of it are damaged, or not on the drive any more: said in
    plain words, with the report, and 1 (a problem), never "Done". Nothing on an ordinary backup."""
    kept, until = keep_card(studio), time.monotonic() + UNREAD_WAIT
    while kept.get("unread") and time.monotonic() < until:
        time.sleep(0.5)
        kept = keep_card(studio)
    line = kept.get("line")
    if line:
        say("\n" + line)
        say(f"Report: {Path(studio) / 'report.html'}")
        sys.exit(1)


def part_missing(studio):
    """D6, D13: do a finished backup's own records say that part of the card (or folder) was never copied?"""
    try:
        m = record_file.read(Path(studio) / "manifest.json")[0] or {}
        return bool(m.get("unlisted") or m.get("not_here"))
    except OSError:
        return False             # (held_backup has just said what an unreadable list means)


def damaged_words(n, held, card=None):
    """The line for a backup that `held` = (its folder, its records) answered "damaged" for: by the size of its files, or (when
    those are as they were) by what one of the Assistant's own steps has on record."""
    try:
        import second_copy as rules
        by_size = bool((rules.changed_in_place(*held, card=card) or {}).get("damaged"))
    except Exception:  # noqa: BLE001
        by_size = True
    if not by_size:
        return OUR_WORDS["damaged_found"].format(n=f"{n:,}", match="matches" if n == 1 else "match")
    return OUR_WORDS["damaged"].format(n=f"{n:,}", are="is" if n == 1 else "are", they="it is" if n == 1 else "they are",
                                       they2="it was" if n == 1 else "they were", them="it" if n == 1 else "them")


def gone_words(gone, total, root):
    return (f"{gone:,} of its {total:,} files {'is' if gone == 1 else 'are'} no longer where the backup put them in {root} "
            f"(moved, renamed or deleted since)")


# T21: a finished backup of this very card is looked for on the drive itself when the card list can't be trusted.
CARD_KEY = "card-key.json"      # in a backup's records: which card it was made from (its key, how many files, how big)
LOOK_BACK = 20                  # at most this many finished backups, the newest first


def note_card(source, session):
    """Put this card in the card list, and a small note of which card it was in the backup's own records (T21), so
    the backup can be known again if the list is ever lost. A list that can't be saved just now is said and never
    stops a backup whose photos are already copied and checked.
    True when the card is on the list now. A card part of which could not be read is never put there (D6: the
    fingerprint that comes back says partial), and that is said; and a list that was in use is asked afterwards, since
    register then hands the fingerprint back all the same."""
    fp, listed = None, False
    try:
        fp = cards.register(source, session)
        if (fp or {}).get("partial"):
            from backup import inventory_full
            folder = (record_file.look(locate(session)[1] / "manifest.json")[1] or {}).get("source_kind") == "folder"
            # (asked once more the copy's own way, so nothing is called unreadable that the copy did not find so)
            say(OUR_WORDS["not_noted"] if inventory_full(source, cloud=folder)["complete"] else
                OUR_WORDS["unlisted_not_marked" + ("_folder" if folder else "")])
        else:
            listed = cards.made_from(cards.kept(fp), locate(session)[1]) is True
            if not listed:
                say(OUR_WORDS["not_noted"])
    except (OSError, SystemExit):
        say(OUR_WORDS["not_noted"])
    try:
        fp = fp if isinstance(fp, dict) else cards.fingerprint(source)
        _, studio = locate(session)
        note = {"key": cards.key(fp), "count": fp["count"], "bytes": fp["bytes"]}
        if fp.get("listing"):
            note["listing"] = fp["listing"]
        if not fp.get("partial") and record_file.look(studio / CARD_KEY, wait=0)[1] != note:
            record_file.write_whole(studio / CARD_KEY, note)
    except (OSError, SystemExit, KeyError, TypeError):
        pass                     # a convenience: without it the backup's own list of files is read instead
    return listed


def card_list_in_doubt():
    """T21: can the card list not be trusted this run (none yet, put back from its version before, unreadable, or
    empty)? With a good list: False, and nothing more is ever read. cards.state is the card list's own answer."""
    try:
        return cards.state() != "ok" or not (cards.load() or {}).get("cards")
    except Exception:  # noqa: BLE001
        return True


def on_the_drive(source, dest, fp):
    """T21: a finished, put-away backup of this very card in the place the card is going ({"root", "studio",
    "when"}, as cards.check hands one back), or None. Looks only. The card's own photos decide, never a guess: the
    backup is whole, the count and the total size agree before anything is read, every file of the card is on its
    list at its size and three of them read the same (backup.not_this_card), nothing is left uncopied, and its
    photos are in place. One that is only damaged, or half way through a join, is handed back too when there is no
    whole one, so that is what is said of it."""
    from backup import inventory_full, not_copied, not_this_card
    if not fp or fp.get("partial"):
        return None
    found = []
    try:
        for r in (Path(dest).expanduser() / ".studio").iterdir():
            try:
                found.append(((r / "settled.json").stat().st_mtime, str(r)))
            except OSError:
                continue         # not a finished backup
    except OSError:
        return None
    files, other = None, None
    size = (fp["count"], fp["bytes"])
    for _, r in sorted(found, reverse=True)[:LOOK_BACK]:
        r = Path(r)
        note = record_file.look(r / CARD_KEY, wait=0)[1]
        if note and (note.get("count"), note.get("bytes")) != size:
            continue
        state, m = record_file.look(r / "manifest.json")
        if state != "ok" or m.get("sample") or m.get("problems") or m.get("unlisted") or m.get("not_here"):
            continue
        listed = m.get("files") or {}
        if not listed or (len(listed), sum(e.get("size") or 0 for e in listed.values())) != size:
            continue
        if not all((e.get("dest") or {}).get("ok") for e in listed.values()):
            continue
        if files is None:
            inv = inventory_full(source)
            if not inv["complete"]:
                return None
            files = inv["files"]
        if not_copied(m, Path(source), files) or not_this_card(m, Path(source), files, r.name) is not None:
            continue
        root, studio = locate(r)
        verdict, _ = held_backup(root, studio, card=source)
        held = {"root": str(root), "studio": str(studio), "folder": str(studio),
                "when": str((record_file.look(r / "settled.json")[1] or {}).get("when") or m.get("finished") or "")}
        if verdict == "safe":
            return held
        if verdict in ("damaged", "join") and other is None:
            other = held
    return other


# D6, D13: a backup that holds everything that COULD be read of a card or folder is never "already safe" and never in the
# card list. It is remembered here, in its own records, so the same thing put in again on another day, just as it was,
# is not copied whole a second time. The note is only a sign to look: the backup's own list decides.
PARTLY_READ = "partly-read.json"


def note_partly_read(studio, m):
    try:
        files = m.get("files") or {}
        record_file.write_whole(Path(studio) / PARTLY_READ, {"count": len(files), "bytes": sum(e.get("size") or 0 for e in files.values())})
    except (OSError, AttributeError, TypeError):
        pass                     # a convenience: without it the folder is copied again, as if new


def partly_read_before(source, dest):
    """The records of a finished, put-away backup of this very card or folder in the place it is going, made when the
    same things in it could not be read that can't be read today; else None. Looks only, and on an ordinary day (no
    such backup there) reads nothing at all. Everything has to agree: what can't be read, what is only in iCloud, every
    file that can be read at its size, three of them byte for byte (backup.not_this_card), and its photos in place."""
    from backup import inventory_full, not_copied, not_this_card, source_kind
    try:
        found = [r for r in (Path(dest).expanduser() / ".studio").iterdir() if (r / PARTLY_READ).exists() and (r / "settled.json").exists()]
    except OSError:
        return None
    looked = {}
    for r in sorted(found, key=lambda x: x.name, reverse=True)[:LOOK_BACK]:
        state, m = record_file.look(r / "manifest.json")
        if state != "ok" or m.get("sample") or m.get("problems") or not m.get("finished") or not (m.get("unlisted") or m.get("not_here")):
            continue
        listed = m.get("files") or {}
        if not listed or not all((e.get("dest") or {}).get("ok") for e in listed.values()):
            continue
        cloud = m.get("source_kind") == "folder" or source_kind(Path(source)) != "card"
        if cloud not in looked:
            looked[cloud] = inventory_full(source, cloud=cloud)
        inv = looked[cloud]
        if inv["unlisted"] != (m.get("unlisted") or []) or inv["not_here"] != sorted(m.get("not_here") or []) or len(inv["files"]) != len(listed):
            continue
        if not_copied(m, Path(source), inv["files"]) or not_this_card(m, Path(source), inv["files"], r.name) is not None:
            continue
        root, studio = locate(r)
        if held_backup(root, studio, card=source)[0] in ("safe", "damaged", "join"):
            return studio
    return None


def waiting_for_a_look(studio, source=None, over=False, fingerprint=None):
    """T33: note that this chat backup has stopped for the Assistant's look (exit 4 or 7), so a backup started from
    the home page does not take it over meanwhile; over=True when it carries on. The note is backup_lock's own.
    `fingerprint`: the card's, when this run has it already, so the card is not read again for it. On any trouble with
    the note, exactly as before it."""
    try:
        if over:
            backup_lock.clear_waiting(studio, source)
        else:
            backup_lock.note_waiting(studio, source, fingerprint)
    except Exception:  # noqa: BLE001
        pass


def settle_ended_badly(code, session):
    """The settle did not finish: leave the way it says. 3 (a rename or a join was at work the whole time it waited, or
    one of its records was in use): nothing is wrong and nothing moved, so this ends with 3 too, "run it again", and
    a backup started from the home page does that by itself (T25). Anything else is a problem (1), and the report is
    written again first (T24): the one on the drive was written before the settle ran and may say the card is safe to
    format when the settle has just found a photo that is damaged."""
    if code == 3:
        sys.exit(3)
    try:
        _, studio = locate(session)
        run("report_page.py", studio)
    except (OSError, SystemExit):
        pass                     # (its records can't be found: there is no report to put right)
    sys.exit(1)


def finish_settle(studio, second=None, asked=False):
    """A backup whose records had already moved into <their place>/.studio when putting it away stopped (the power
    went, or it ended "done with problems"): only that is left to finish, and nothing is copied. Without this the
    whole card was copied again into a new folder and index.py then stopped on a missing index (found Nov 6).
    second: the drive named for a second copy (--second), made here as at the end of any other backup (B2)."""
    code = run("settle.py", studio)
    if code not in (0, 6):
        settle_ended_badly(code, studio)
    run("first_look.py", studio)
    run("report_page.py", studio)
    if second:
        say("7b. The second copy")
        second_copy_after(studio, second, asked=asked)
    if not put_on_your_backups(studio):
        say(f"Report: {studio / 'report.html'}")
        sys.exit(1)
    not_safe_after_all(studio)
    say(f"\nDone. Report: {studio / 'report.html'}")


def their_own_folder(folder):
    """T31: is this folder, which holds no backup records, one of the photographer's own? True when there is any file in it
    besides the Assistant's own (_studio, a half-written .studio-partial copy) and the little files a computer leaves
    in every folder it shows, or when it can't be looked into. An empty folder, or a backup's own half-made one, is not."""
    from backup import OWN_FILES
    folder = Path(folder)
    if not folder.is_dir():
        return True
    unread = []
    for dirpath, dirnames, filenames in os.walk(folder, onerror=unread.append):
        for d in list(dirnames):
            if os.path.islink(os.path.join(dirpath, d)):
                return True
            if d == "_studio" and Path(dirpath) == folder:
                dirnames.remove(d)
        if any(not (fn in OWN_FILES or fn.startswith("._") or fn.endswith(".studio-partial")) for fn in filenames):
            return True
    return bool(unread)


def folder_for(source, dest, date, name, auto, again=False):
    """Which folder this card's backup is: (session folder, the settled records of a finished backup of THIS
    card or None, the name used, plain words to stop with or None).

    v26 drive safety (D17): a finished, put-away backup of this name whose list of files can't be read, or whose
    photos can't be looked for, is "can't tell": the words to stop with are OUR_WORDS["cant_tell"] (it starts
    with SAYS["cant_tell"]), with or without a name given. Never "already safe", and never a fresh copy of the
    whole card by itself. `again` (they said "copy it again", --again): with no name given, such a backup, and a
    finished backup of this very card, count as a name that is taken, so the card is copied afresh under the next
    free one; before, --again on the same day copied nothing.

    A folder with this backup's name (the day plus the name) may already be taken by another card's backup,
    still in its day folder or finished and settled, its records in .studio (Nov 19 review: with no name asked,
    every card of a day is "<weekday> card"; once card 1 had settled, card 2 was told "this backup is finished",
    was written into the card ledger as backed up, and not one file of it was copied). A backup is this card's
    only when its own records say so (backup.not_this_card: every file it copied is still on the card at its
    size, three of them read the same, and the card has nothing newer). When the name was not given (auto), the
    card quietly gets the next free one ("thursday card 2"); a name they gave is never changed: it stops.

    D19: that holds for records in .studio that were never finished being put away as well. Before, such a name was
    handed to whatever card came next, and two backups shared one day folder. This very card's own come back as the
    records (second value) with no settled.json in them: only putting them away is left to do (finish_settle)."""
    from backup import inventory, not_this_card, not_copied
    files = None
    base = name.strip()
    if not again:
        # D6, D13: backed up before (any day, any name) as far as it could be read, and nothing about it has changed
        had = partly_read_before(source, dest)
        if had is not None:
            return Path(dest).expanduser() / had.name, had, base, None
    for n in range(1, 100):
        cand = base if n == 1 else f"{base} {n}"
        session = Path(dest).expanduser() / this_computer.safe_name(f"{date} {cand}", limit=120)
        st = None
        mpath = session / "_studio" / "manifest.json"
        if not mpath.exists() and not record_file.prev_path(mpath).exists():
            try:
                _, st = locate(session)      # D19: does a backup in the hidden records already have this name?
                if st.parent.name != ".studio":
                    raise SystemExit         # a folder of theirs with some manifest.json of its own is no backup of ours
            except SystemExit:
                st = None
                if not session.exists() or not their_own_folder(session):
                    return session, None, cand, None
                # T31: a folder of their own that happens to have this name. The card never goes in among their files.
                if auto:
                    continue
                return session, None, cand, OUR_WORDS["their_folder"].format(folder=session.name)
            mpath = st / "manifest.json"
        away = st is not None and (st / "settled.json").exists()
        try:   # T19: whole or not at all; damaged, the version saved just before it (a cut-off copy then carries on)
            manifest, _ = record_file.read(mpath)
        except record_file.Unreadable:
            manifest = None
        if manifest is not None and st is not None and not manifest.get("files"):
            manifest = None   # D17: a finished, put-away backup whose list names no file at all tells nothing
        why = "unreadable"
        cant_tell = st is not None and manifest is None
        if manifest is not None:
            if files is None:
                files, _ = inventory(Path(source))
            why = not_this_card(manifest, Path(source), files, cand)
            if why is None and st is not None and not_copied(manifest, Path(source), files):
                why = (f"A finished backup called \"{cand}\" is already on the drive and does not hold everything on this "
                       f"card. Give this card its own name, like \"{cand} 2\", and run it again.")
            if why is None and st is not None and not away:
                # Only putting it away is left. With a name (the home page's job gives --again and a name by itself,
                # and runs the same command again after a stop) that is what is done, --again or not.
                if again and auto:
                    why = "taken"
            elif why is None and st is not None:
                joining = join_in_hand(st)
                if joining and not again:      # T34: its photos are between two places; never counted as gone
                    return session, None, cand, OUR_WORDS["join"]
                root = st.parent.parent     # (what where.locate answers for it; B5: it can't when the list of files is gone)
                got = (0, 1) if joining else photos_gone(root, st)
                if got is None:
                    why, cant_tell = "unreadable", True
                elif got[0]:
                    gone, total = got
                    # this card's own finished backup, but its photos are not all on the drive any more: the card
                    # is backed up again, under the next free name (or stops, when they gave the name themselves)
                    why = (f"A finished backup called \"{cand}\" is on the drive, but {gone_words(gone, total, root)}. "
                           f"Give this card its own name, like \"{cand} 2\", and run it again to copy it afresh.")
                elif again and auto:
                    # "copy it again", no name given: this card's own finished backup is a name that is taken
                    why = "taken"
        if why is None:
            return session, st, cand, None
        if cant_tell and not again:
            # D17: a finished backup that may be this card's, and nobody can tell. Stop; never copy by itself.
            return session, None, cand, OUR_WORDS["cant_tell"]
        if not auto:
            if why == "unreadable":
                why = (f"A backup called \"{cand}\" is already on the drive and I can't read its records. "
                       f"Give this card its own name, like \"{cand} 2\", and run it again.")
            return session, None, cand, why
    return session, None, cand, "Too many backups share this name today. Give this card a name of its own."


def backups_already_on(place):
    """The settings are lost, or this is another computer (v_h2): the drive just chosen for a "first" backup may
    hold a folder with earlier backups in it, the folder they picked then. (that folder, its name), or None.
    Only when it is certain: ONE place on that same drive holds backups, and it is a folder on it. A drive with none
    (every real first backup), or with more than one such place, is chosen exactly as before. Looks only."""
    try:
        top = next((d["path"] for d in studio_file.drives() if studio_file._inside(place, d["path"])), None)
        rows = [f for f in studio_file.find_existing() if f.get("backups") and studio_file._inside(f["path"], top)] if top else []
        if len(rows) == 1 and not this_computer.same_place(rows[0]["path"], place) and not this_computer.same_place(rows[0]["path"], top):
            return rows[0]["path"], Path(rows[0]["path"]).name
    except Exception:  # noqa: BLE001  (a look that fails chooses nothing: as before)
        pass
    return None


def only_a_folder(drives, dest):
    """The saved photo drive is not plugged in, and a plain folder with its name sits where it would be (a Mac can
    leave one behind): a backup into it lands on the computer's own disk and is called safe on the drive (proof
    p2). True only when both are known for certain: the drive on file had an ID of its own (never kept for the
    computer's own disk), and today that very path is on the computer's own disk. An ID that can't be read is
    neither, and nothing is stopped for it. A PC tells drives by their letter (studio_file.drive_moved)."""
    if this_computer.WINDOWS or not drives.get("session_id") or not dest or not same_place(drives.get("session"), dest):
        return False
    try:
        row, _ = this_computer._volume_at(dest)
        return bool(row and row.get("system")) and Path(dest).is_dir()
    except Exception:  # noqa: BLE001  (can't tell: as before)
        return False


def second_copy_after(session, second, asked=False):
    """The second copy onto the drive named for this backup (--second), made AFTER the backup itself is whole,
    sorted and settled (Nov 19 review: made inside the copy, any trouble with that optional drive, read-only,
    full, a file in the way, stopped or broke the whole backup, card never called safe; Nicole, Nov 23: it
    "should look just like the main drive", so it waits for the shoot folders to exist). It is the report's own
    Make a second copy (second_copy.py), run here: whatever goes wrong with it, the backup stands, the report
    says there is one copy and why, and its button carries on. Run again it does nothing when the copy is made.
    Never fatal. asked (D5): they have said that this drive, which sits in a card reader, is one they never format."""
    yes = ["--asked"] if asked else []
    try:
        code = run("second_copy.py", session, "--to", second, *yes)
        if code == 0:
            return
        words = None
        if code == 2:    # refused before anything was written (no room, a memory card, the same drive...): why
            r = subprocess.run([sys.executable, str(HERE / "second_copy.py"), str(session), "--to", str(second), "--check", "--json", *yes],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=600)
            try:
                words = json.loads((r.stdout or "").strip().splitlines()[-1]).get("words")
            except (ValueError, IndexError, AttributeError):
                words = None
            _, studio = locate(session)
            note = {"when": datetime.now().isoformat(timespec="seconds"),
                    "drive": this_computer.drive_words(second) or "your second drive", "there": True}
            if words:
                note["words"] = f"No second copy yet, so there's one copy for now. {words}"
            record_file.write_whole(studio / "second-missed.json", note)      # T19: whole or not at all
            run("report_page.py", studio)     # the report is already written by now: its top takes the line
        say("   (the second copy is not made: one copy for now. The backup itself is whole, and the report says so, "
            "with its Make a second copy button)")
    except Exception as e:  # noqa: BLE001  (an optional copy never stops the backup)
        say(f"   (the second copy could not be tried: {e.__class__.__name__}. One copy for now)")


def second_owed(studio, second):
    """B2 (review, Dec 24): a finished backup, and a second copy asked for in the same command (--second): is that copy still
    to be made, or to be finished (it was cut off)? False when it is made: then nothing is said or done, as ever. A copy
    that can't be told about is asked of second_copy.py itself, which looks at everything before it writes."""
    if not second:
        return False
    try:
        import second_copy as rules
        return rules.status(studio)["state"] != "done"
    except (Exception, SystemExit):  # noqa: BLE001
        return True


def second_now(studio, second, asked, check):
    """That copy, made or carried on now. With --check, only said."""
    if check:
        say(OUR_WORDS["second_owed_check"])
        return
    say("7b. The second copy")
    second_copy_after(studio, second, asked=asked)


# T23: the last step puts the backup's shoots on Your backups (edit_queue.py register). What it answers with when
# another program is changing the list and it waited its turn in vain: not a failed backup, only a step still owed.
QUEUE_BUSY = 3
OWED = "register-owed.json"      # in the backup's records, only while that step is owed


def _still_owed(studio, owed):
    """Note in the backup's records that its shoots are not on Your backups yet, or take the note away again.
    Best effort: shoots_missing() looks at the list itself, so a note that can't be written loses nothing."""
    note = Path(studio) / OWED
    try:
        if owed:
            record_file.write_whole(note, {"register_owed": True, "when": datetime.now().isoformat(timespec="seconds")})
        elif note.exists():
            note.unlink()
    except OSError:
        pass


def put_on_your_backups(studio):
    """The last step of a backup (T23). True when the backup may say Done: its shoots are on Your backups, or the
    list was only busy and the step is noted as owed. False when it failed, and that has been said: before, the
    backup said Done all the same and its shoots were listed nowhere."""
    code = run("edit_queue.py", "register", "--night", studio)
    # the list is saved first and its page written after: when only the page could not be written, the shoots ARE listed
    there = code == 0 or (code != QUEUE_BUSY and on_your_backups(studio) is True)
    _still_owed(studio, not there)
    if there:
        return True
    if code == QUEUE_BUSY:
        say(OUR_WORDS["listed_later"])
        return True
    say(OUR_WORDS["not_listed"].format(computer=this_computer.COMPUTER))
    return False


def on_your_backups(studio):
    """Is every shoot of this finished backup on the list right now? True, False, or None when that can't be told.
    Looks only."""
    try:
        import edit_queue
        q = edit_queue.load()
        _, st, shoots, _, _ = edit_queue.night_shoots(studio)

        def listed(sid):
            if edit_queue.existing(q, st, sid) is not None:
                return True
            # the same backup written down another way (other capitals, or its drive had another name that day):
            # listed too, or a look would put every shoot of it on the list a second time
            for x in q["shoots"]:
                if x.get("shoot") != sid or not x.get("studio") or Path(x["studio"]).name != st.name:
                    continue
                if not os.path.exists(x["studio"]) or os.path.samefile(x["studio"], st):
                    return True
            return False
        return all(listed(s["id"]) for s in shoots)
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def shoots_missing(studio):
    """Is that last step still to do for a finished backup? Looks only. The backup's note says so, or a shoot of
    its own is not on the list at all (a backup from before the note)."""
    studio = Path(studio)
    if (studio / OWED).exists():
        return True
    if not (studio / "shoots.json").exists():
        return False          # nothing was ever sorted here, so there is nothing to list
    return on_your_backups(studio) is not True      # can't tell: the step itself finds out, and says so


def catch_up(studio, check):
    """A look at a finished backup adds its shoots to Your backups when they were missed (T23). With nothing missed
    it does nothing and prints nothing. Never under --check, which only looks. The same for what a settle that was cut
    off in its last moment never told (the post kits, the editing queue): its log says so, and the settle does it."""
    if check:
        return
    log = record_file.look(Path(studio) / "settle-log.json", wait=0)[1] or {}
    if any(isinstance(log.get(k), dict) and log[k].get("state") == "retry" for k in ("kits_follow", "queue_follow")):
        try:
            subprocess.run([sys.executable, str(HERE / "settle.py"), str(studio)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=600, **backup_lock.for_a_step())
        except (OSError, subprocess.SubprocessError):
            pass            # (the note stays, and the next look tries again)
    if not shoots_missing(studio):
        return
    try:
        code = subprocess.run([sys.executable, str(HERE / "edit_queue.py"), "register", "--night", str(studio)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600,
                              **backup_lock.for_a_step()).returncode
    except (OSError, subprocess.SubprocessError):
        code = 1
    if code not in (0, QUEUE_BUSY) and on_your_backups(studio) is True:
        code = 0
    _still_owed(studio, code != 0)
    say(OUR_WORDS["listed_now" if code == 0 else "still_not_listed"])


def nothing_moved_yet(studio):
    """Has the sorter never begun on this backup? It writes its log before it moves the first photo."""
    log = Path(studio) / "sort-log.json"
    return not log.exists() and not record_file.prev_path(log).exists()


def make_again(studio, name):
    """Set one damaged list aside under a dated name (never deleted), so the step that makes it makes it again. True
    when it was. When it can't be, it stays, and the backup stops on it in plain words as it did."""
    try:
        aside = record_file.set_aside(Path(studio) / name)
    except OSError:
        aside = None
    if aside:
        say(OUR_WORDS["list_again"].format(what=name))
    return bool(aside)


def mend_lists(studio, by_time):
    """B4 (review, Dec 24): the index, the groups and (split by time) the shoots are only worked out from the copied and
    checked photos. Before anything is sorted, one that is damaged is made again; before, it stopped the backup for good. One
    that is only in use this instant is left alone; and once the sorter has begun, the lists say where photos went, so
    nothing here touches them and the backup stops in plain words."""
    if not nothing_moved_yet(studio):
        return
    for name, key in (("index.json", "photos"), ("groups.json", "groups")) + ((("shoots.json", "shoots"),) if by_time else ()):
        state, got = record_file.look(Path(studio) / name)
        if state == "damaged" or (state == "ok" and not isinstance(got.get(key), list)):
            make_again(studio, name)


def check_shoots(studio):
    """shoots.json must give every group to exactly one shoot, with a suggested name each."""
    groups = [g["id"] for g in groups_of(studio)]
    try:
        shoots = json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]
    except (ValueError, KeyError, OSError) as e:
        return f"shoots.json could not be read ({e.__class__.__name__})"
    seen = []
    for s in shoots:
        if not s.get("id") or not s.get("suggested") or not s.get("groups"):
            return f"a shoot is missing id, suggested name or groups: {s}"
        seen += s["groups"]
    missing = [g for g in groups if g not in seen]
    doubled = [g for g in seen if seen.count(g) > 1]
    if missing or doubled:
        return f"groups not assigned: {missing}; assigned twice: {doubled}"
    return None


# ---------------------------------------------------------------- sorting with nobody looking (--by-time)
# A backup started from the home page has no Claude turn, so nothing can read the contact sheet (exit 4) or the
# first-look pages (exit 7). There the card is split by time alone, and the photographer names the shoots after.
BY_TIME_GAP_MIN = 240           # Nicole, Nov 23: "i think the gap should be more like four hours"
BY_TIME_PICKS = False        # True: a page-started backup has a script choose six first-look photos per shoot (off since v35)
BY_TIME_NEW_DAY_SPLITS = False  # a new day alone starts no new shoot: a wedding that runs past midnight stays one.
#                                 (Two days of shooting are always more than four quiet hours apart unless the
#                                 camera kept going through midnight. Ours to turn round: True splits at midnight.)
PLACEHOLDER = "Shoot {n}"       # ours, a draft: differs from shoot to shoot, carries no date (the folder naming adds it)
BY_TIME = "the backup, by time"  # who decided the shoots and the first-look photos (decided_by, picked_by)


def by_time_grouped(studio):
    """Were the groups on record found the by-time way (four hours, midnight not a split)? A backup the chat
    started and left at its look has 15-minute groups; picked up by a page it is grouped again."""
    try:
        g = json.loads((studio / "groups.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return float(g.get("gap_minutes") or 0) == float(BY_TIME_GAP_MIN) and bool(g.get("across_midnight")) == (not BY_TIME_NEW_DAY_SPLITS)


def same_name(name):
    """A name as a drive that ignores capitals AND the way an accent is spelled would compare it. "Zoë" can be
    written with one letter for the ë or with an e and a mark after it; a Mac's drives list names the second way
    (HFS+ always, like Big Kahuna) and treat both as one folder, so both must count as one name here too."""
    return unicodedata.normalize("NFC", str(name)).casefold()


def names_taken(folder):
    """The names in a folder exactly as its listing has them, compared as the drive would (same_name)."""
    try:
        return {same_name(x.name) for x in Path(folder).iterdir()}
    except OSError:
        return set()


def by_time_shoots(session, studio, shoot_name=None):
    """Write shoots.json with nobody looking: one shoot per group, in time order. The name is what they typed
    (--shoot-name) only when the card holds exactly one shoot; otherwise each shoot gets a placeholder that differs
    from the others AND from every folder already where the shoots will settle (two shoots must never want one
    folder: the settle would leave the whole backup in its day folder). What they typed is then kept word for word
    with what they said about the card (told.json), for the naming afterwards. No recap: nobody looked."""
    from sort import safe_folder
    groups = groups_of(studio)
    naming = studio_file.load().get("naming", {})
    taken = names_taken(Path(session).parent) | names_taken(session)
    typed = " ".join(str(shoot_name or "").split())
    shoots, n = [], 0
    for i, g in enumerate(groups, 1):
        def folder_of(name):
            return safe_folder(studio_file.render(naming, name, g["start"])) if naming.get("folder_pattern") else safe_folder(name)
        name = None
        if typed and len(groups) == 1 and same_name(folder_of(typed)) not in taken:
            name = typed
        while name is None:
            n += 1
            cand = PLACEHOLDER.format(n=n)
            if same_name(folder_of(cand)) not in taken:
                name = cand
        taken.add(same_name(folder_of(name)))
        shoots.append({"id": f"s{i}", "suggested": name, "groups": [g["id"]], "photos": g.get("photos", g.get("count", 0)),
                       "recap": "", "why": f"split by time: the camera was quiet for {BY_TIME_GAP_MIN // 60} hours or more before it"
                       if i > 1 else "the first photos on the card",
                       "placeholder": name != typed})
    record_file.write_whole(studio / "shoots.json", {"decided_by": BY_TIME, "gap_minutes": BY_TIME_GAP_MIN, "shoots": shoots},
                            ensure_ascii=False)       # T19: one way to save a record whole; the same bytes as before
    used = bool(typed) and len(shoots) == 1 and shoots[0]["suggested"] == typed
    if typed and not used:
        # more than one shoot on the card (or the name is taken): the name waits for the naming afterwards
        try:
            import client_note
            old = client_note.told(studio)
            line = f"Shoot name typed before the backup: {typed}"
            if line not in (old or ""):
                record_file.write_whole(studio / "told.json", {"text": ((old + "\n") if old else "") + line,
                                                               "at": datetime.now().isoformat(timespec="seconds")},
                                        ensure_ascii=False)
        except Exception:  # noqa: BLE001  (what they typed is a convenience; the backup goes on)
            pass
    return shoots, used


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source")
    ap.add_argument("--dest", help="the session drive or folder")
    ap.add_argument("--name")
    ap.add_argument("--second", default=None)
    ap.add_argument("--second-asked", action="store_true", help="ONLY after their yes: the --second drive sits in a card reader and they have "
                    "said it is a drive they never format (D5)")
    ap.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    ap.add_argument("--session", help="an existing session folder, to continue")
    ap.add_argument("--gap", default=None, help="quiet minutes that start a new group (15; with --by-time, 240)")
    ap.add_argument("--by-time", action="store_true", help="nobody looks: shoots are split by time alone (four quiet hours), named with placeholders, and the six first-look photos are chosen by a script; never stops with exit 4 or 7")
    ap.add_argument("--no-second", action="store_true", help="make no second copy by itself, whatever second drive is on file (a backup started from a page: the page asks each time, and the job makes that copy afterwards)")
    ap.add_argument("--shoot-name", default=None, help="with --by-time: the shoot's name, used only when the card holds exactly one shoot")
    ap.add_argument("--budget", default=None, help="seconds the copy may run before pausing cleanly")
    ap.add_argument("--no-open", action="store_true", help="(kept for old callers; the report is never opened by the backup now)")
    ap.add_argument("--open", action="store_true", help="show the report of a finished backup in the browser (via serve_report.py in its own pane)")
    ap.add_argument("--as-folder", action="store_true", help="what is backed up was picked as a folder on a page, whatever is inside it: never called a memory card")
    ap.add_argument("--again", action="store_true", help="copy even if the ledger says this card is already backed up")
    ap.add_argument("--set-aside-differing", action="store_true", help="ONLY after their yes: files on the drive that the last run reported "
                    "as different from the card's are moved into the backup's set-aside folder (never deleted) and the card's own are copied")
    ap.add_argument("--no-peeks", action="store_true", help="skip the first-look photos (the backup still finishes and settles)")
    ap.add_argument("--check", action="store_true", help="preflight only: is everything in place for the night to run unattended? (a few seconds)")
    ap.add_argument("--sample", type=int, default=None, help="a TEST only: copy just the first N files of the card; the card is never marked safe")
    ap.add_argument("--with", dest="with_", default=None, help="the first card's backup of this shoot: this card is linked to it, so the report shows every card on one page")
    a = ap.parse_args()
    if a.gap is None:
        a.gap = str(BY_TIME_GAP_MIN) if a.by_time else "15"

    # T22: the computer's own disk (where the Assistant keeps its lists) is full. Asked first of all: before, the
    # whole card was copied and the backup then stopped with a Python error.
    full = studio_file.own_disk_full()
    if full:
        say("STOP, before anything is copied:")
        say(f"  - {full}")
        sys.exit(2)

    # One backup at a time on this computer, whoever started it (Nov 23). Asked before anything touches the card
    # or the drive. A page-started job (backup_job.py) that is alive counts too, unless this run is its own.
    job = backup_lock.job_running()
    mine = job is not None and str((job.get("private") or {}).get("pid")) == os.environ.get("STUDIO_BACKUP_JOB", "")
    other_job = job is not None and not mine
    if job is None and not os.environ.get("STUDIO_BACKUP_JOB") and backup_lock.job_starting() is not None:
        other_job = True    # ours (v22 ci): Start was pressed on a page a moment ago and its job is still coming up
    if a.check:
        if other_job or backup_lock.running() is not None:
            say("STOP, before anything is copied:")
            say(f"  - {backup_lock.BUSY}")
            sys.exit(2)
    elif other_job or not backup_lock.take(a.source or a.session, a.name):
        say("STOP, before anything is copied:")
        say(f"  - {backup_lock.BUSY}")
        sys.exit(2)

    try:   # for the tests only: a wait with the lock held, so a test can stop the job that started this backup
        time.sleep(float(os.environ.get("STUDIO_NIGHT_PAUSE_FOR_TESTS") or 0) if not a.check else 0)
    except ValueError:
        pass
    if this_computer.WINDOWS and a.source:
        a.source = str(this_computer.drive_root(a.source))   # unproven on a real PC: a bare "E:" is the top of drive E
    # Does the card answer at all? Asked first, before anything else looks at it (the first backup's own choice
    # of a drive lists every drive plugged in, the card among them), by a small program of its own with a time
    # limit, so a card that has gone quiet stops the backup in plain words within half a minute, instead of a
    # silent wait with no end.
    if a.source and not cards.answers(a.source):
        say("STOP, before anything is copied:")
        say(f"  - {cards.QUIET_CARD}")
        sys.exit(2)

    # their drive and second copy come from the Studio File unless given here
    sf = studio_file.load()
    drives = sf.get("drives", {})
    # A second drive saved for every backup is no longer used by itself (Nicole, Nov 23: "ask each time"; the
    # switch is second_copy.REMEMBER_SECOND). It is said once, plainly, on the first report after that.
    saved_unused = None
    import second_copy as second_copy_rules
    if a.source and drives.get("second") and not second_copy_rules.REMEMBER_SECOND:
        if a.second is None and not drives.get("second_asked_each_time"):
            saved_unused = drives.get("second_label") or this_computer.drive_words(drives["second"]) or "a second drive"
        drives = dict(drives, second=None)
    dest_from_file = bool(a.source and not a.dest)       # the usual drive, not one named for this backup only
    second_from_file = bool(a.source and a.second is None and drives.get("second") and not a.no_second)
    if a.source and not a.dest:
        a.dest = drives.get("session")
    if dest_from_file and a.dest and not this_computer.WINDOWS:
        # T6, T8: the saved drive is known by its own ID. Plugged in under another name today, it is followed (with
        # --check, looked at only). A DIFFERENT drive at its path stops the backup below, before anything is written.
        # A PC is left as it was: there drive_moved() stops and says which letter it has today.
        today = studio_file.drive_today(drives, "session")
        if today["state"] == "elsewhere" and today.get("path"):
            a.dest = (None if a.check else studio_file.follow_drive("session")) or today["path"]
            drives = dict(drives, session=a.dest)
            say(studio_file.OUR_WORDS["followed"].format(name=today.get("name") or "Your drive"))
    second_missed = None
    first_choice, found_before = None, False
    if a.source and a.second is None and drives.get("second") and not a.no_second:
        a.second = drives["second"]
        # The second drive they saved is not plugged in today (Dustin, Nov 19): the backup no longer stops for it.
        # It carries on with one copy, and the report's top says so beside the Make a second copy button. A
        # --second typed for this one backup still stops, as before. (On a PC a letter that belongs to another
        # drive today is not "not plugged in": studio_file.drive_moved still stops that, below.)
        try:
            there = Path(this_computer.drive_root(a.second)).expanduser().is_dir()
        except OSError:
            there = False
        if not there and not studio_file.drive_moved(drives, "second"):
            second_missed = this_computer.drive_words(a.second) or drives.get("second_label") or "your second drive"
            a.second, second_from_file = None, False
    # A second drive that IS plugged in never stops or breaks the backup either: everything on the card goes onto
    # the photo drive and is checked first, and the second copy is made right after (second_copy_after).
    second_after = None
    if second_from_file and a.second and not studio_file.drive_moved(drives, "second"):
        second_after, a.second, second_from_file = a.second, None, False
    if a.source and not a.dest:
        # No drive on file: the first backup. Nothing is asked before the copy (Dustin, Nov 19): the drive, where
        # on it and the naming are chosen here and written to the Studio File, so every later backup is the same.
        # With --check nothing is written. Only when the drive cannot be told (more than one, or none) does this
        # still stop, with the one question to ask.
        # The choice is SAVED only after every check below has passed (Nov 19 review: saved first, a drive that
        # could not be written to, or had no room, stayed on file and stopped every later backup).
        got = studio_file.choose_defaults(write=False, source=a.source)
        if got["state"] == "would":
            back = backups_already_on(got["place"])
            if back:        # v_h2: the settings are gone, the backups are not: on with the folder they are in
                got = dict(got, place=back[0], where=f"in {back[1]}")
                found_before = True
            a.dest = first_choice = got["place"]
            say(f"First backup: your photos {'would ' if a.check else ''}go to {got['drive']}, {got['where']}.")
        elif got["state"] in ("ask-which", "ask-none", "ask-sure"):
            say("5. ONE QUESTION before the first backup: which drive. Nothing is copied and nothing is saved yet.")
            for ln in studio_file.ask_words(got["state"], got.get("drives", ()), got.get("skipped", ()), got.get("left_off", ())):
                say("  " + ln)
            sys.exit(5)
        else:
            say("STOP, before anything is copied:")
            say(f"  - {got.get('why') or 'I could not work out where your photos go.'}")
            sys.exit(2)
    auto_name = bool(a.source and not a.name)            # no name given: the day, and the next free one if taken
    if a.source and not a.name:
        a.name = datetime.now().strftime("%A").lower() + " card"  # "saturday card"
    if this_computer.WINDOWS:
        # unproven on a real PC: a bare "E:" means the top of drive E; Python alone reads it as wherever it last
        # was on E. (A Mac's paths are left exactly as given.)
        for k in ("dest", "second"):
            if getattr(a, k):
                setattr(a, k, str(this_computer.drive_root(getattr(a, k))))

    # the ledger: a card already backed up is not copied again
    fp = None
    if a.source and not a.session and not a.again:
        fp, held = cards.check(a.source, prefer=a.dest)
        if not held and a.dest and card_list_in_doubt():
            held = on_the_drive(a.source, a.dest, fp)          # T21: the list may have forgotten this card
            if held and not a.check and held_backup(held["root"], held["studio"], card=a.source)[0] == "safe":
                note_card(a.source, held["studio"])
        if held and (Path(held["studio"]) / "settled.json").exists():
            verdict, detail = held_backup(held["root"], held["studio"], card=a.source)
            if verdict == "join":
                say(OUR_WORDS["join"])       # T34: at the start of a line, for the home page's job; nothing is copied
                sys.exit(2)
            if verdict == "cant-tell":
                # D17: that backup's list of files can't be read (or the look for its photos failed). "Can't tell"
                # is never "already safe", and never "copy the whole card again by itself": stop, with the way out.
                say(OUR_WORDS["cant_tell"])
                sys.exit(2)
            if verdict == "damaged":
                # D8: its photos are all there, but some are not what was copied, and nobody saved them. Never
                # called safe; nothing is copied unasked, and nothing is put in the card list.
                say(damaged_words(detail, (held["root"], held["studio"]), a.source))
                say("(To copy it again, run with --again.)")
                if not a.check:
                    run("report_page.py", held["studio"])       # the one on the drive may still say the card is safe (R1)
                say(f"Report: {Path(held['studio']) / 'report.html'}")
                sys.exit(0)
            if verdict == "gone":
                gone, total = detail
                # backed up before, but the photos are not all where that backup put them: never "already safe".
                # The card is copied afresh (a backup of the same day's name takes the next free one).
                say(f"This card was backed up on {held['when'][:10]}, but {gone_words(gone, total, held['root'])}. Copying the card again.")
                held = None
            elif part_missing(held["studio"]):
                # D6, D13: that backup's own records say part of the card (or folder) could not be read, whatever the card
                # list says. Never "already safe": it goes on as a card the list does not know, and the folder it is in,
                # or a fresh copy, is what is found below.
                held = None
        if held:
            root, held_studio = Path(held["root"]), Path(held["studio"])
            # done means settled: the shoots moved up into their place and the day folder gone. first-look.html
            # plus sneak-peeks.json is not enough (Oct 28: the picks are written before they are marked and before
            # the settle, and that test called the backup done at that point, leaving the peeks unmarked and the
            # day folder in place). An old backup that never settled picks up at the settle, which is right.
            if (held_studio / "settled.json").exists():
                # the whole night ran on this card already: copied, verified, sorted, settled, report written
                owed = second_owed(held_studio, second_after or a.second)       # B2: --second, and that copy was cut off
                say(f"{SAYS['already']}: {fp['count']:,} files backed up to {root} on {held['when'][:10]}."
                    + (OUR_WORDS["second_owed"] if owed else " Nothing to do."))
                say("(To copy it again anyway, run with --again.)")
                if owed:
                    second_now(held_studio, second_after or a.second, a.second_asked, a.check)
                say(f"Report: {held_studio / 'report.html'}")
                catch_up(held_studio, a.check)
                if a.open:
                    open_report(held_studio, held_studio)
                sys.exit(0)
            # copied and verified, but the night did not finish (Claude's look, the sort, the report): pick it up there
            say(f"This card is already copied and verified, in {root}. Picking up where the backup left off.")
            say_keep(held_studio)
            if a.check:
                stop_without_pictures()
                return
            if held_studio.name != "_studio":
                finish_settle(held_studio, second_after or a.second, a.second_asked)       # its records are already in <their place>/.studio: nothing is copied
                return
            a.session = str(root)

    if a.session:
        session = Path(a.session).expanduser().resolve()
        if not (session / "_studio").exists():
            try:
                root, st = locate(session)
            except SystemExit:
                root, st = None, None
            if st is not None and (st / "settled.json").exists():
                say(f"{SAYS['settled']}: the shoots are in {root}.")
                say_keep(st)
                if second_owed(st, second_after or a.second) and not keep_card(st).get("line"):
                    second_now(st, second_after or a.second, a.second_asked, a.check)
                catch_up(st, a.check)
                if a.open:
                    open_report(st, st)
                return
    elif a.source and a.dest and a.name:
        asked = a.name
        clash = None
        if Path(a.source).is_dir():
            session, st, a.name, clash = folder_for(a.source, a.dest, a.date, a.name, auto_name, again=a.again)
        else:
            session, st = Path(a.dest).expanduser() / this_computer.safe_name(f"{a.date} {a.name.strip()}", limit=120), None
        if clash and clash.startswith((SAYS["cant_tell"], SAYS["join"])):
            say(clash)       # D17, T34: at the start of a line, so the home page's job can tell which stop this is
            sys.exit(2)
        if clash:
            say("STOP, before anything is copied:")
            say(f"  - {clash}")
            sys.exit(2)
        if a.name != asked:
            first = Path(a.dest).expanduser() / this_computer.safe_name(f"{a.date} {asked.strip()}", limit=120)
            if first.exists() and not (first / "_studio").exists() and their_own_folder(first):
                say(OUR_WORDS["their_folder_auto"].format(folder=first.name, name=a.name))    # T31
            else:
                say(f"(Another card was backed up today as \"{asked}\", so this one is \"{a.name}\".)")
        if st is not None and not (st / "settled.json").exists():
            # D19: this very card's own backup, found by its name, that was cut off while it was being put away
            say(f"This card is already copied and verified, in {locate(st)[0]}. Picking up where the backup left off.")
            say_keep(st)
            if a.check:
                stop_without_pictures()
                return
            from backup import whole_records
            if whole_records(st):
                note_card(a.source, st)
            finish_settle(st, second_after or a.second, a.second_asked)
            return
        if st is not None:
            # The same command again after the settle (the day folder is gone, its records are in .studio): a
            # finished backup of THIS card (folder_for proved it from the records), never a second copy of it.
            # If the ledger missed it (a sample that covered the whole card, or a stop between the copy and the
            # ledger), it is put in now.
            root = st.parent.parent         # (where.locate's own answer, also when the list of files itself is gone: B5)
            from backup import whole_records
            verdict, detail = held_backup(root, st, card=a.source)
            if verdict == "join":
                say(OUR_WORDS["join"])
                sys.exit(2)
            if verdict == "damaged":
                # D8: the same care through this door: never called finished and fine, never put in the card list
                if a.again:
                    # they asked for a fresh copy, under a name they gave: that name is taken by the damaged one
                    say("STOP, before anything is copied:")
                    say(f"  - {damaged_words(detail, (root, st), a.source)} Give this copy its own name, like \"{a.name} 2\", and run it again.")
                    sys.exit(2)
                say(damaged_words(detail, (root, st), a.source))
                say("(To copy it again, run with --again.)")
                if a.open:
                    open_report(st, st)
                return
            whole = whole_records(st)
            not_whole = {} if whole else (read_or_stop(st / "manifest.json", missing={}) or {})
            if whole:
                listed = True if a.check else note_card(a.source, st)
                say(f"{SAYS['settled']}: the shoots are in {root}." + (" The card is in the ledger." if listed else ""))
            elif not_whole.get("unlisted"):
                # D6: not a sample; a folder on the card could not be read that time
                kind = "_folder" if not_whole.get("source_kind") == "folder" else ""
                say(f"{SAYS['settled']}: the shoots are in {root}. {OUR_WORDS['unlisted_that_time' + kind]}")
                say(OUR_WORDS["unlisted" + kind])
                say("(To copy it again anyway, run with --again.)")
            elif not_whole.get("not_here"):
                # D13: not a sample; some of the folder's files were only in iCloud
                say(f"{SAYS['settled']}: the shoots are in {root}. Some files in the folder were only in iCloud, so it is not marked as fully backed up.")
                say("(To copy it again anyway, run with --again.)")
            elif record_file.look(st / "manifest.json")[0] != "ok":
                # T19: whole_records would not answer from the version saved just before; that is not a sample
                say(OUR_WORDS["cant_tell"])
                sys.exit(2)
            else:
                say(f"{SAYS['settled']}: the shoots are in {root}. It was a sample of the card, so the card is not marked safe.")
            if second_owed(st, second_after or a.second):       # B2
                second_now(st, second_after or a.second, a.second_asked, a.check)
            catch_up(st, a.check)
            if a.open:
                open_report(st, st)
            return
    else:
        sys.exit("usage: --source [--dest --name], or --session <folder>")
    studio = session / "_studio"
    if a.session:
        stop_without_pictures()   # picking up a backup: the next steps make previews (on a Mac this says nothing)

    # preflight: everything the night needs, checked before they walk away, so nothing stops it later
    if a.source and not a.session:
        # On a PC, the usual drive's letter may belong to another drive today (often the memory card itself).
        # Asked first, so not even the preflight's test file lands on the wrong drive. Never on a Mac (None there).
        moved = [w for w in (studio_file.drive_moved(drives, "session") if dest_from_file else None,
                             studio_file.drive_moved(drives, "second") if second_from_file else None,
                             OUR_WORDS["only_a_folder"].format(drive=drives.get("session_label") or "Your photo drive")
                             if only_a_folder(drives, a.dest) else None) if w]
        if not moved and not a.by_time and Path(a.source).is_dir() and Path(a.dest).is_dir():
            # D4: a drive the Assistant already uses, with a camera folder at its top. The one yes-or-no question,
            # once (a yes is remembered by the drive's own ID), before the preflight's test file. A backup started
            # from the home page carries on as always, and so does a drive with no ID to remember a yes by.
            from backup import onto_itself
            looks = studio_file.card_like_in_use(a.dest)
            if looks is not None and this_computer.drive_id(looks) and not onto_itself(Path(a.source), Path(a.dest), "the backup"):
                name = this_computer.drive_called(looks) or Path(looks).name
                say(OUR_WORDS["drive_question"])
                for ln in ("ASK is-this-the-drive",
                           f"Why: {studio_file.card_line(looks)}",
                           f'  "Should your photos go on {name}?"  [Yes, on {name}]  [No, I\'ll plug my drive in]',
                           f'Yes:  studio_file.py set --mine "{looks}"   and run the backup again. It is not asked again.',
                           "No: wait for them to say their drive is in, then  studio_file.py set --drive \"<that drive's path>\"   "
                           "and run the backup again. Ask nothing else."):
                    say("  " + ln)
                sys.exit(5)
        problems = moved or preflight(Path(a.source), Path(a.dest), Path(a.second) if a.second else None,
                                      as_folder=a.as_folder)
        if Path(a.source).is_dir() and not moved:
            # a folder of the same name from earlier today may hold a different card's backup (two cards, no name
            # given: both "<weekday> card"); the card ledger did not know this card, so it is checked here
            why = another_card(studio, Path(a.source), a.name)
            if why:
                problems.append(why)
        if problems:
            say("STOP, before anything is copied:")
            for p in problems:
                say(f"  - {p}")
            sys.exit(2)
        if first_choice and not a.check:
            saved = studio_file.adopt(place=first_choice) if found_before else studio_file.choose_defaults(drive=first_choice, source=a.source)
            if saved["state"] not in ("chose", "set", "saved", "same"):
                say("STOP, before anything is copied:")
                say(f"  - {saved.get('why') or 'I could not save where your photos go.'}")
                sys.exit(2)
            drives = studio_file.load().get("drives", {})
        if not a.check:
            try:      # T8: the drive has passed its checks: from now on it is known by its own ID (a Mac; saved once)
                if same_place(drives.get("session"), a.dest):
                    studio_file.learn_drive_facts("session")
            except Exception:  # noqa: BLE001  (a note only; the backup goes on)
                pass
        if a.check:
            say("PREFLIGHT OK: card readable, drive there with room to spare, Studio File set. You can walk away once it starts.")
            if second_after:
                say("NOTE: the second copy is made right after the backup itself, and never holds it up. Say nothing more.")
            if a.second and not a.second_asked:
                # D5: said now, while they are there; otherwise that copy is refused after the whole backup
                try:
                    line = second_copy_rules.in_reader(a.second)
                except Exception:  # noqa: BLE001  (then second_copy.py says it, as it always does)
                    line = None
                if line:
                    say(f"NOTE: {line} Ask them. If they say yes, run the backup with --second-asked as well; without it the "
                        "backup is made and the second copy is not.")
            if second_missed:
                say(f"NOTE: the second drive ({second_missed}) is not plugged in, so this backup makes one copy. "
                    "Say nothing before the copy; the report says so afterwards, with its Make a second copy button.")
            if saved_unused:
                say(f"NOTE: a second drive ({saved_unused}) was saved for every backup. That is no longer done by itself: "
                    "a second copy is asked for each time, with Make a second copy on the report. Say nothing before the "
                    "copy; this backup's report says so once.")
            try:  # the one gentle nudge for shoots kept on the computer's own disk (Dustin, Oct 30)
                if studio_file.on_internal_disk(a.dest):
                    total, free = this_computer.disk(a.dest)
                    if free / max(total, 1) < 0.15:
                        say(f"NOTE: your shoots are on this computer's own disk and it is down to {free / 1e9:.0f} GB free. "
                            "An external drive would keep the photos safe if anything happens to the computer and give it room to breathe.")
            except Exception:
                pass
            return

    # A second drive named for this one backup (--second): its copy is made after the settle, by second_copy.py,
    # with the same shoot folders and names as the photo drive (Nicole, Nov 23), never inside the copy itself in the
    # card's layout. The questions above were still asked of it, so a drive that is not there still stops up front.
    if a.second:
        second_after, a.second = second_after or a.second, None

    if not a.check:
        waiting_for_a_look(studio, a.source, over=True)       # T33: it carries on now

    # 1. copy and verify (backup.py also builds the index and the report page)
    manifest = studio / "manifest.json"
    done = False
    # T19: the list of files is read whole or not at all (damaged: the version saved just before it, which holds
    # every file's own record). There and unreadable: a plain line and exit 2, never a Python error.
    m = list_or_stop(manifest)
    if m is not None:
        done = not m.get("problems") and all(v.get("dest", {}).get("ok") for v in m.get("files", {}).values()) and bool(m.get("files"))
        # D16, D7: every file recorded is not yet a verdict. Cut off after the last file and before the end (the drive was
        # still being told to write everything down), the copy is carried on: read again, flushed, and only then
        # called safe. (Already being sorted: an older version went on without one, and the photos have moved since.)
        if done and not m.get("finished") and not (studio / "sort-log.json").exists():
            done = False
        if done and a.source and Path(a.source).is_dir():
            # Done means every file on the card is copied and checked, not just every file the records reached: a
            # backup cut off part way (paused, or the computer went off mid-copy) has only good records, and was
            # taken for finished, so the rest of the card was never copied (found Nov 6). It carries on now.
            from backup import inventory, not_copied
            card_files, _ = inventory(Path(a.source))
            if not_copied(m, Path(a.source), card_files, sampling=bool(a.sample)):
                done = False   # (a sample run again without --sample copies the rest and becomes a whole backup)
            elif m.get("sample") and not a.sample:
                from backup import whole_records
                whole_records(studio)   # the sample covered the whole card: the marker goes, the ledger gets it below
    if not done:
        if not (a.source and a.dest and a.name):
            sys.exit(f"STOP: {session} is not fully backed up, and I need --source, --dest and --name to continue it.")
        if a.session:
            # carried on in the backup's own folder, whatever day it is and whatever it was called
            day = re.match(r"(\d{4}-\d\d-\d\d) (.+)$", session.name)
            if not day or this_computer.safe_name(session.name, limit=120) != session.name:
                sys.exit(f"STOP: {session} is not fully backed up, and I need --source, --dest and --name to continue it.")
            a.dest, a.date, a.name = str(session.parent), day.group(1), day.group(2)
        say("1. Copying and verifying")
        args = ["--source", a.source, "--dest", a.dest, "--name", a.name, "--date", a.date]
        if a.second:
            args += ["--second", a.second]
        if a.budget:
            args += ["--budget", a.budget]
        if a.sample:
            args += ["--sample", str(a.sample)]
        if a.as_folder:
            args += ["--as-folder"]
        if a.set_aside_differing:
            args += ["--set-aside-differing"]     # T30: only after their yes
        code = run("backup.py", *args)
        if second_missed and (studio / "manifest.json").exists():
            # on record for the report (report_page.py reads it while the backup has no second copy); never fatal
            try:
                record_file.write_whole(studio / "second-missed.json",
                                        {"when": datetime.now().isoformat(timespec="seconds"), "drive": second_missed})
                say(f"   (the second drive, {second_missed}, was not plugged in: one copy for now, and the report says so)")
            except OSError:
                pass
        if code != 0:
            sys.exit(code)  # 1 problems, 2 stop, 3 paused: backup.py already said why
    else:
        say("1. Already copied and verified")
    m = read_or_stop(manifest, missing={}) or {}
    unlisted = bool(m.get("unlisted"))     # D6: a folder on the card could not be read; said again at the end
    if a.source:
        if m.get("sample"):
            say("   (a sample, so the card is NOT marked as backed up)")
        elif unlisted or m.get("not_here"):
            # D6, D13: what was copied is not all of it, so the card never goes in the card list (and Eject stays
            # refused). The backup itself goes on: the shoots that could be read are sorted and shown.
            note_partly_read(studio, m)
            say(OUR_WORDS["unlisted_not_marked" + ("_folder" if m.get("source_kind") == "folder" else "")] if unlisted else
                "   (some files in that folder are only in iCloud, so it is not marked as fully backed up)")
        else:
            note_card(a.source, session)  # now the ledger knows this card (it is told only once)
    if saved_unused and (studio / "manifest.json").exists() and not (studio / "second-missed.json").exists():
        # said once (the Studio File remembers it was said), on this backup's report, beside the button
        try:
            record_file.write_whole(studio / "second-missed.json",
                                    {"when": datetime.now().isoformat(timespec="seconds"), "drive": saved_unused, "asked_each_time": True,
                                     "words": second_copy_rules.OUR_WORDS["saved_unused"].format(drive=saved_unused)})
            fresh_sf = studio_file.load()
            fresh_sf.setdefault("drives", {})["second_asked_each_time"] = datetime.now().isoformat(timespec="seconds")
            studio_file.save(fresh_sf)
            say(f"   (a second drive, {saved_unused}, was saved for every backup; it is asked each time now, and the report says so once)")
        except Exception:  # noqa: BLE001  (a note only; the backup goes on)
            pass
    if a.with_:
        # one shoot on several cards (Dustin, Nov 12): link this card to the first one's backup, so one report
        # shows every card. The pages come at step 6; a link that fails leaves this card's report on its own.
        if run("shoot_report.py", "link", a.with_, str(session)) not in (0, 2):
            say("   (could not link this card to the shoot's other cards; its report stands on its own)")

    mend_lists(studio, a.by_time)       # B4

    # 2. the index (backup.py makes it; make sure)
    if not (studio / "index.json").exists():
        say("2. Indexing")
        code = run("index.py", session)
        if code != 0:
            sys.exit(2 if code == 2 else 1)    # 2: index.py said in plain words that a record can't be read (T19)
    else:
        say("2. Index is there")

    # a dozen previews spread across the card, for the report's teasers (seconds)
    if not (studio / "previews").is_dir():
        run("previews.py", session, "--count", "12")

    # 3. groups and the sheet
    regroup = a.by_time and not (studio / "shoots.json").exists() and not by_time_grouped(studio)
    if regroup or not fresh(studio / "groups.json", studio / "index.json"):
        say("3. Finding the shoots")
        extra = ["--across-midnight"] if a.by_time and not BY_TIME_NEW_DAY_SPLITS else []
        code = run("groups.py", session, "--gap", a.gap, *extra)
        if code != 0:
            sys.exit(2 if code == 2 else 1)
    else:
        say("3. Groups are there")
    if not fresh(studio / "groups-sheet.png", studio / "groups.json"):
        code = run("sheet.py", session)
        if code != 0:
            sys.exit(2 if code == 2 else 1)     # 2: sheet.py said in plain words that a record can't be read (B4)

    groups = groups_of(studio)
    # groups of nothing but video clips: three frames from each clip (start, middle, end) on pages of their
    # own, so the look can tell what happens in them and name them for it (Dustin, Nov 11). A Mac, or a PC with its add-on.
    if not a.by_time and not (studio / "clip-sheets.json").exists() and any(g.get("clips") and not g.get("photos") for g in groups):
        run("clips.py", "sheets", session)

    # 3b. sideways video clips stand up in the backup copy (Dustin, Nov 11). The card is never changed; the copy
    # has been verified; the log is written first and the change is proved against the card's hash. A Mac only
    # (it needs Vision to tell which way up a clip is).
    if any(g.get("clips") for g in groups) and this_computer.MAC and not clips.rotations_done(studio):
        say("3b. Turning sideways video clips upright in the backup")
        if run("clips.py", "rotate", session) != 0:
            # as after the sort below: the report on the drive says the card is safe to format, and a clip's copy may just
            # have been found not to be the card's. It is written again and says so (R2, v26 drive safety).
            run("report_page.py", session)
            sys.exit(1)

    # 4. Claude's one look; or, with nobody looking, the shoots by time
    if a.by_time and not (studio / "shoots.json").exists():
        made, used = by_time_shoots(session, studio, a.shoot_name)
        say(f"4. Shoots by time: {len(made)} (a new shoot wherever the camera was quiet for {BY_TIME_GAP_MIN // 60} hours)")
        if a.shoot_name and not used:
            say("   (the shoot name typed before the backup is kept for the naming afterwards: the card holds more than one shoot, or that name is taken)")
    if not (studio / "shoots.json").exists():
        say("\n4. NEEDS A LOOK. Read this image: " + str(studio / "groups-sheet.png"))
        say("   One row per group, in this order:")
        for i, g in enumerate(groups, 1):
            gap = f"after a {g['gap_before_min']} min gap" if g.get("gap_before_min") is not None else "first of the day"
            what = clips.words(g.get("photos", g["count"]), g.get("clips", 0))
            say(f"   {i:02d} {g['id']}  {g['start'][:16].replace('T', ' ')} to {g['end'][11:16]}  {what:>22}  {gap}")
        for line in clips.sheet_words(studio):
            say(line)
        if any(g.get("clips") for g in groups):
            say("   Some of these are video clips. On the first image, a row of clips shows one still from each clip (no picture on a PC without its add-on):")
            say("   clips shot the same day and place as photos belong to that shoot (behind the scenes). In a recap, say")
            say("   \"video clips\", never \"photos\" and never \"clips\" on its own, for video, and if a row shows no picture say only what the times tell you.")
        say("   Decide which rows are one shoot (same people, same place, same day) and write " + str(studio / "shoots.json") + ".")
        say("   The suggested name is the place or subject only (\"Black-sand beach\"); the date goes on by the folder naming, so never put it in the name:")
        say('   {"decided_by": "Claude, from the contact sheet", "shoots": [{"id": "s1", "suggested": "<place or subject, no date: the folder naming adds the date>",'
            ' "groups": ["g01", "g02"], "photos": 1234, "recap": "<two or three warm sentences about what is in it>", "why": "<one line>"}, ...]}')
        say("   Then run this command again.")
        waiting_for_a_look(studio, a.source or m.get("source"), fingerprint=fp)
        sys.exit(4)
    err = check_shoots(studio)
    if err and a.by_time and nothing_moved_yet(studio) and not record_file.cant_read(record_file.look(studio / "shoots.json")[0]) \
            and make_again(studio, "shoots.json"):
        # B4: the groups were made again a different way than these shoots were told apart by, and nobody is looking
        by_time_shoots(session, studio, a.shoot_name)
        err = check_shoots(studio)
    if err and not nothing_moved_yet(studio) and record_file.cant_read(record_file.look(studio / "shoots.json")[0]):
        # B4: the sort has begun, so this list says where photos went and is never made again. Before, a backup started
        # from a page said "press Try again and it picks up where it left off", and it never did.
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what="shoots.json"))
        sys.exit(2)
    if err:
        say(f"\n4. shoots.json needs fixing: {err}")
        if not a.by_time:
            waiting_for_a_look(studio, a.source or m.get("source"), fingerprint=fp)
        sys.exit(4)
    say("4. Shoots decided")

    # 5. sort with the names there are (theirs, or the suggested ones)
    index = read_or_stop(studio / "index.json", prev=False)
    if not isinstance(index, dict) or not isinstance(index.get("photos"), list):
        say("STOP, before going on:")
        say("  - " + OUR_WORDS["cant_read"].format(what="index.json"))
        sys.exit(2)
    # "sorted" means the sorter's own log says it finished: a sort cut off after it wrote the index and before
    # its log said so (a kill, the power) is run again, and finishes from its log (Nov 23 review: it was called
    # already sorted, the settle then refused for good, and the page called the backup Done)
    # (T19: looked at patiently, so a log being saved at this instant is not taken for no log. One that is there and
    # can't be read says nothing about how far the sort got, so the sorter runs: its own rules carry on from the version
    # before, or from the drive, or stop in plain words. Before, "Already sorted" was said and the settle refused for good.)
    state, sort_log = record_file.look(studio / "sort-log.json")
    lost = record_file.cant_read(state) or state == "missing" and record_file.prev_path(studio / "sort-log.json").exists()
    cut_off = lost or state == "ok" and (not sort_log.get("finished") or bool(sort_log.get("problems"))
                                         or sort_log.get("verified", 0) < len(sort_log.get("moves", [])))
    if cut_off or any(not p.get("original") for p in index["photos"] if p.get("taken")):
        say("5. Sorting into folders")
        if run("sort.py", session) != 0:
            # The report on the drive was written when the copy ended and says the card is safe to format. The sort may
            # just have found a photo that does not check out: the report is written again and says so.
            run("report_page.py", session)
            sys.exit(1)
    else:
        say("5. Already sorted")

    # 6. the pages
    say("6. Writing the report")
    if run("first_look.py", session) != 0 or run("report_page.py", session) != 0:
        sys.exit(1)

    # 6b. the sneak peeks: the script thins each shoot to its moments and lays them on numbered pages;
    # Claude picks six per shoot (exit 7, then run again); then they are marked for Lightroom and shown
    # on the report. Nothing is on screen yet: Claude shows the report once, after the picks and the notes.
    # (v35: a backup started from a page, with nobody looking, no longer chooses first-look photos at all: the report
    # shows three previews of each shoot, as it always has before the picks. BY_TIME_PICKS puts the script's six back.
    # The chat's own backup still stops for the Assistant's picks, as before.)
    if not a.no_peeks and not (a.by_time and not BY_TIME_PICKS) and not (studio / "sneak-peeks.json").exists():
        # (T19: a damaged list of pages is made again, it is only worked out from the photos; its bytes are kept)
        if record_file.look(studio / "peek-sheets.json")[0] in ("missing", "damaged"):
            say("6b. Thinning each shoot to its moments, for the first look")
            if run("peek_sheets.py", "make", studio) != 0:
                say("   (could not make the pages; going on without the first-look photos)")
        sheets, hidden = {}, []
        if record_file.look(studio / "peek-sheets.json")[0] not in ("missing", "damaged"):     # (busy: the read below waits, or stops)
            sheets = (read_or_stop(studio / "peek-sheets.json", prev=False) or {}).get("shoots") or {}
            # T3: a shoot of photos this computer can't show (a raw kind it does not know) has no moments either, and is
            # never called "video clips only"
            hidden = [sh["name"] for sh in sheets.values() if not sh.get("moments") and sh.get("photos")]
            # sneak peeks are photos only: a shoot of nothing but video clips has none, and is never asked about
            none = [sh["name"] for sh in sheets.values() if not sh.get("moments") and not sh.get("photos")]
            sheets = {sid: sh for sid, sh in sheets.items() if sh.get("moments")}
            if a.by_time and sheets:
                # nobody looking: the six are chosen by a script, spread across each shoot's moments (never Claude)
                say("6b. Choosing six first-look photos per shoot, by script")
                if run("peek_sheets.py", "auto", studio) != 0:
                    say("   (the first-look photos could not be chosen; the report shows three previews per shoot instead)")
                sheets = {}
            if hidden:
                say(OUR_WORDS["cant_show"].format(names=", ".join(hidden)))
            if none and not sheets and not hidden:
                say("6b. No photos on this card, only video clips, so there are no first-look photos to pick.")
            elif none:
                say("6b. No first-look photos for " + ", ".join(none) + ": video clips only.")
        if sheets:
            say("\n6b. NEEDS THE PICKS. For each shoot, read its page(s) and choose six first-look photos by number:")
            for sid, sh in sheets.items():
                say(f"   {sid} {sh['name']}: {sh['moments']} moments on {len(sh['pages'])} page(s)")
                for pg in sh["pages"]:
                    say(f"      {pg}")
            say("   Pick six per shoot, in the order they will sit on the report: the hero first (a scroll-stopper that")
            say("   survives a square crop), two that set it off, three that keep changing (a wide, a medium, a close, a")
            say("   detail, a different look); no two neighbors alike; every one a frame they'd be glad to see.")
            say("   First, the close look: shortlist 10 to 16 per shoot from the pages, then")
            say("      python3 " + str(HERE / "peek_sheets.py") + " closer \"" + str(studio) + "\" s1=61,64,71,18,... s2=...")
            say("   and read the -close pages it writes (four per page, full size). On a Mac each photo carries the face")
            say("   check's words beside its number (red capitals are a fault: half-closed eyes, an open mouth). Drop those,")
            say("   and anything soft, awkward, cut off, or with crew in the frame. Choose the six from what is left.")
            say("   Then pick with one checked line per photo, saying what you saw of the eyes and the mouth (hero first):")
            say(f"      python3 {HERE / 'peek_sheets.py'} pick \"{studio}\" s1=14,3,27,9,41,18 s2=... --checked \"s1 14: eyes open to camera, mouth closed, sharp, nothing cut off\" ...")
            say("   A flagged photo is refused (the hero always); the pick says what to fix. Then run this command again.")
            waiting_for_a_look(studio, a.source or m.get("source"), fingerprint=fp)
            sys.exit(7)
    if (studio / "sneak-peeks.json").exists():
        say("6b. Making the first-look pictures for the report")
        if run("sneak_peeks.py", "--night", studio) not in (0, 2):
            say("   (the first-look pictures could not all be made; the report shows what there is)")
        run("first_look.py", session)
        run("report_page.py", session)

    # 7. settle: the shoot folders go up into the place they chose, the day folder goes away,
    # the records move to a hidden .studio folder there. Left together (exit 6) only for a good reason.
    say("7. Putting the shoots where they belong")
    code = run("settle.py", session)
    if code not in (0, 6):
        settle_ended_badly(code, session)
    if code == 0:
        root, studio = locate(session)
        session = studio  # every script finds the photos from the records now
        run("first_look.py", studio)
        run("report_page.py", studio)  # the report's "where your photos are" now points at the new place
    # 1b (it was step 1b until Nov 23, right after the copy). The second copy, when a drive was named for it: now
    # that the shoots are in their folders, so it has the same folders and names. And any second copy that was
    # waiting for its drive to take a rename catches up, now that a command is looking.
    if second_after:
        say("7b. The second copy")
        second_copy_after(session, second_after, asked=a.second_asked)
    try:
        second_copy_rules.follow_all()
    except Exception:  # noqa: BLE001
        pass
    # every shoot of the night goes on "your shoots" (the archive below the queue); the queue question comes when they're back
    listed = put_on_your_backups(studio)       # T23: looked at, never taken for granted
    if unlisted:
        say(OUR_WORDS["unlisted_folder" if m.get("source_kind") == "folder" else "unlisted"])     # D6: at the start of a line, for the home page's job; the card is not in the card list
    if a.set_aside_differing and m.get("moved_aside"):
        say(OUR_WORDS["set_aside_at"].format(place=studio / "set-aside"))     # T30: where it is now, after the shoots moved
    if not listed:
        say(f"Report: {studio / 'report.html'}")
        sys.exit(1)
    not_safe_after_all(studio)
    say(f"\nDone. Report: {studio / 'report.html'}")
    # The report is not opened here: it is shown once, by Claude, when the first-look photos are in it
    # (Dustin, Oct 28: it opened early, twice, in two browsers). `night.py --open` shows it on request.
    if not a.by_time:
        say("Not on screen yet: show the report once, now that the first-look photos are in it.")


def open_report(session, studio):
    """Start the little report server (unless one is already up for this session) and open the report
    in the default browser. Falls back to opening the file itself if the server will not start."""
    url_file = studio / "report-url.txt"
    url = None
    if url_file.exists():
        old = url_file.read_text(encoding="utf-8").strip()
        try:  # is that server still alive? (asked never through a proxy, which can't see this computer's own pages)
            this_computer.open_local(old, timeout=1).read(1)
            url = old
        except Exception:
            url = None
    if not url:
        try:
            # The server's log lives in ~/.studio/logs, not in the backup's records: on a PC a log held open by the
            # running server would stop the settle step from moving that folder. It is one file per backup that
            # grows, so only what this server writes after it starts is read.
            import fresh
            from serve_report import log_name
            log, before = fresh.start_server([sys.executable, str(HERE / "serve_report.py"), str(session)], log_name(studio))
            for _ in range(30):  # the server prints its address on the first line
                time.sleep(0.1)
                text = fresh.log_since(log, before)
                hit = [ln for ln in text.splitlines() if "http://" in ln]
                if hit:
                    url = hit[-1].split("http://", 1)[1].split()[0]
                    url = "http://" + url
                    break
        except Exception:
            url = None
    if url:
        url_file.write_text(url, encoding="utf-8")
    target = url or str(studio / "report.html")
    if this_computer.WINDOWS:
        # unproven on a real PC. Windows' own "open this with whatever opens it". Not `cmd /c start`, which reads
        # the & in an address as the start of another command.
        try:
            os.startfile(target)
        except OSError as e:
            say(f"(could not open it: {e})")
    else:
        opener = {"darwin": ["open"], "linux": ["xdg-open"]}.get(sys.platform)  # pc-ok: Mac and Linux branch
        if opener:
            subprocess.run([*opener, target], check=False)
    say(f"Report on screen: {target}")


if __name__ == "__main__":
    main()
