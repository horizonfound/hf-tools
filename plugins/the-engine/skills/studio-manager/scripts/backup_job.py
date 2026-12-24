#!/usr/bin/env python3
"""A backup started from a page (the home page's Back up a card popup, Nov 23), not from the chat.

    python3 backup_job.py start --source "<card or folder>" --dest "<the exact folder backups go in>"
                                [--second "<drive or folder>"] [--shoot-name "<name>"]
    python3 backup_job.py status            the job's record, one line of JSON
    python3 backup_job.py status --words    the same in a few plain lines (for the chat)

start begins ONE detached job (it outlives the page, the page server and the command that started it) and prints
one line of JSON: {"ok": true}, or {"ok": false, "why": "<plain words>"} (a backup is already running, the card
is gone...). The job copies nothing itself. It runs night.py --by-time, the very backup the chat runs, with
nobody looking: shoots split wherever the camera was quiet for four hours, placeholder names, six first-look
photos per shoot chosen by a script. --dest is used exactly as given (no guessing where on the drive). Then,
when a second drive was asked for, second_copy.py makes the second copy of the finished backup. A second drive
saved in the Studio File is NOT used (Nicole, Nov 23: the second drive is asked each time): only --second is. A folder is
backed up the same way as a card ("Back up a folder instead").

What the job adds around night.py:
  - one at a time: night.py's own computer-wide lock (backup_lock.py) plus the job's own, held for its whole life
  - the computer is kept awake for as long as it runs
  - the record, <STUDIO_HOME>/backup-job.json, written whole after every change: what a page shows comes from
    this file and nothing else, so a reload, a closed pane or a page server that starts over loses nothing
  - a stop that is not "done", "problems" or "stop" (a pause, a crash, a kill) is run again ONCE, under the same
    name and day, and carries on from the backup's own records
  - a watchdog: no progress for a few minutes means the card or the drive has stopped answering; the job stops
    night.py and says so in plain words
  - a job whose process has died is reported as "problem", never as "running" for ever (status() looks)

The record: {"state": "idle"|"running"|"done"|"problem", "step": "copying"|"sorting"|"second"|"done",
"done", "total", "card", "drive", "folders", "second", "shoots", "backup", "records", "line", "started",
"finished"}, plus "already" (the card was backed up before: nothing was copied), "set_aside" (what could not be
sorted into a shoot, said honestly: {"undated", "other", "kinds"}), "unsorted" (how many files, when nothing at
all could be sorted), "second_ok" and "second_line" (how the second copy went), "unlisted" (part of the card would not list: never
safe to format), "damaged" (a problem: the card was backed up before and copies of it are damaged). On a finished record "done" and
"total" are the backup's own count, whatever became of the second copy. "records" and
everything under "private" are paths, for the server only: NEVER sent to a page.

No notification is sent (Nicole, Nov 23: "no"). The shoots are registered as night.py registers them (Your
backups, Uploaded shoots); they are never put in the editing queue.
"""
import argparse
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backup_lock  # noqa: E402
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)

HOME = backup_lock.HOME
JOB = backup_lock.JOB
PROGRESS = HOME / "backup-progress.json"     # v41: backup.py's file-by-file count, for the home page's Backing up panel
START_LOCK = HOME / "backup-job.start.lock"   # held for the instant a start checks and writes, so two presses never both start
STARTING_SECONDS = 30       # a record written this recently with no process yet is a job on its way up, not a dead one
QUIET_COPY_SECONDS = 300    # copying: no line from the backup AND no change in the drive's free room for this long
QUIET_SORT_SECONDS = 1500   # after the copy (previews, sorting, the first look): no line for this long
QUIET_SECOND_SECONDS = 600  # the second copy: its own record not moving for this long
RERUNS = 1                  # a stop that is not done / problems / stop is run again this many times, same name


def _for_tests(name, default=None):
    """A number only a test sets (never a photographer's computer): STUDIO_BACKUP_JOB_<NAME>_FOR_TESTS.
    PAUSE: seconds the job waits, holding its lock, before it touches anything (so a test can press Start twice,
    eject, or take the card away while a job is plainly alive). QUIET: the watchdog's limit, in seconds, for every
    step. BUDGET: the first run of night.py is given this --budget (0 pauses it after one file: a stop to rerun)."""
    v = os.environ.get(f"STUDIO_BACKUP_JOB_{name}_FOR_TESTS")
    try:
        return float(v) if v not in (None, "") else default
    except ValueError:
        return default

# Every line here may be shown on a page, so none of them ever holds a path. All ours, all drafts for Dustin and Nicole.
OUR_WORDS = {
    "busy": backup_lock.BUSY,
    "no_source": "I can't see that memory card or folder any more. Is it still there?",
    "no_card": "I can't see that memory card any more. Is it still in?",
    "no_folder": "I can't see that folder any more.",
    "no_dest": "I can't see the folder your photos go in. Is the drive plugged in?",
    "no_second": "I can't see the drive for your second copy. Is it plugged in?",
    "no_with": "I can't find the backup this card goes with any more. Is its drive plugged in?",
    "cant_start": "I couldn't start the backup. Nothing was copied. Try again in a moment.",
    "died": "The backup stopped before it finished. Nothing is lost: press Try again and it picks up where it left off.",
    "quiet": ("Your memory card or your drive has stopped answering, so I stopped the backup. Nothing on your card was "
              "changed, and what was already copied is kept. Check the card and the drive, then press Try again."),
    "problem": "The backup stopped with a problem. Nothing on your card was changed. See the report for what it found.",
    "stopped": "The backup stopped before it started copying. Nothing was changed.",
    "already": "This card was already backed up, so there was nothing to copy.",
    "empty_card": "There is nothing on this card to back up. Nothing was copied, and nothing on it was changed.",
    "empty_folder": "There is nothing in this folder to back up. Nothing was copied, and nothing in it was changed.",
    "second_missed": "Your photos are backed up and checked. The second copy isn't made yet: {why}",
    "second_plain": "Your photos are backed up and checked. The second copy isn't finished: use Make a second copy on the report to carry on.",
    "aside_undated": "{n} with no date could not be sorted into a shoot. Copied and checked, and kept with the backup's records.",
    # every file that is not a photo or a video: the camera's own small files on a card, but in a folder also a
    # Photoshop file, a PDF, a text file of theirs. Never called "camera housekeeping": the kinds are named instead.
    "aside_other": "{n} not a photo or a video clip ({kinds}) {was} copied and checked, and set aside with the backup's records, not in a shoot's folder. Nothing was deleted. Ask the Assistant where {it}.",
    "unsorted": ("Nothing here has a date the Assistant can read, so it could not be sorted into shoots. All {n} are copied "
                 "and checked, and kept together in one folder: {folder}."),
    "still_going": ("The backup was interrupted, and one of its steps is still at work by itself. Nothing is lost. "
                    "Give it a few minutes, then press Try again."),
    # T9 (v26 drive safety): Try again pressed with another card in the reader. Nothing is started.
    "other_card": ("The card in the reader isn't the one whose backup stopped. Put that card back in and press "
                   "Try again, or start a new backup for this one."),
    # T4 (v26 drive safety): said after "quiet", on every stop by the watchdog. The chat's backup has no time
    # limit on one file, so it gets past a file that is slow to read back (a very long video clip).
    "quiet_chat": "Or say \"backup now\" to the Assistant: it carries this backup on, however long one file takes.",
    # T33 (v26 drive safety): the chat's backup of this very card has stopped for the Assistant's look. Nothing is started.
    "waiting": "This card's backup is waiting on the Assistant. Say \"backup now\" to the Assistant and it will finish it.",
    "waiting_folder": "This folder's backup is waiting on the Assistant. Say \"backup now\" to the Assistant and it will finish it.",
    # N7 (v26 drive safety): "problem", for a stop that left no report to see (the Assistant was updated mid-run)
    "problem_no_report": "The backup stopped with a problem. Nothing on your card was changed. Press Try again.",
    # D6 (v26 drive safety): a folder on the card (or in the folder backed up) would not list, so nothing in it was
    # copied. The report names it. Said in place of "Every photo checked", never beside it.
    "unlisted": "Keep the card: not everything on it could be read.",
    "unlisted_folder": "Not everything in the folder could be read. The report names what was left out.",
    # D6, D13 (v26 drive safety): in place of "already", when that earlier backup had left something out
    "already_unlisted": "This card was backed up before, as far as it could be read, so nothing was copied again.",
    "already_unlisted_folder": "This folder was backed up before, as far as it could be read, so nothing was copied again.",
    # T3 (v26 drive safety): a photo or a clip of a kind the Assistant can't show (.3fr, .mts) is not "not a photo"
    "aside_unknown": "{n} of a kind the Assistant can't show ({kinds}) {was} copied and checked, and set aside with the backup's records, not in a shoot's folder. Nothing was deleted. Ask the Assistant where {it}.",
}

# T23 (v26 drive safety): how night.py's one line starts for a backup that is whole and only could not be put on
# Your backups (its OUR_WORDS["not_listed"], exit 1). The photos are all in place, so it is no "problem".
WHOLE_BUT = "The backup itself is whole"
# T24, T25 (v26 drive safety): why the last step (settle.py) stopped, in its own words: they say what to do, which
# "See the report" does not (the report was written before that step). Its names in settle.OUR_WORDS.
SETTLE_SAYS = ("busy", "drive_moved", "rename_cut", "busy_record", "cant_read_record", "cant_save_record", "cant_read_log")

# How night.py's own lines about how a backup came out start (its SAYS: the same six, held equal by the lead's
# joined check). The line itself is what the home card says, word for word, for the ones that are not a Done.
SAYS = {
    "safe": "This card is already safe",
    "settled": "This backup is finished and settled",
    "damaged": "This card was backed up, but",                                  # D8: exit 0, never a Done
    "cant_tell": "I can't tell whether this card is already backed up",         # D17: exit 2, nothing copied
    "join": "A rename or join of this backup has to finish first",              # T34: exit 2, nothing copied
    "unlisted": "Keep the card: not everything on it could be read",            # D6: exit 0, never "safe to format"
}


def now():
    return datetime.now().isoformat(timespec="seconds")


READ_TRIES = 12                        # ours: looks at a record a PC won't open this instant, about half a second in all


def read():
    """The job's record, or None when there is none (or it can't be read). On a PC a record can't be opened in
    the instant another process is putting a newer one in its place (write_whole waits the same way on its side):
    that is asked again for about half a second before it is believed, so a job that is running is never told
    as "nothing running" for one look of the page (found on GitHub's PC, Nov 23)."""
    for i in range(READ_TRIES):
        try:
            got = json.loads(JOB.read_text(encoding="utf-8"))
            return got if isinstance(got, dict) else None
        except PermissionError:
            if i == READ_TRIES - 1:
                return None
            time.sleep(0.01 * (i + 1))
        except (OSError, ValueError):
            return None
    return None


def write(rec):
    backup_lock.write_whole(JOB, rec)


def no_path(line, private=None):
    """A line that is safe to show on a page: the places this job knows are said by name, and a line that
    still holds something that looks like a path is not shown at all (None)."""
    line = " ".join(str(line or "").split())
    names = []
    for k, word in (("source", "your card"), ("dest", "your drive"), ("second", "your second drive"), ("session", "the backup")):
        v = (private or {}).get(k)
        if v:
            names.append((str(v), word))
    names.append((str(HOME), "the Assistant's own folder"))
    names.append((str(Path.home()), "your home folder"))
    for v, word in sorted(names, key=lambda x: -len(x[0])):
        line = line.replace(v, word)
    if re.search(r"(^|[\s\"'(:])(/[^\s/]+/|~/|[A-Za-z]:\\|\\\\)", line) or "_studio" in line or ".py" in line:
        return None
    return line[:400] or None


def place_words(dest):
    """(drive, folders): how a page says where the photos go, by name. The drive is one of the drives plugged in
    (studio_file.drives(), which a test can stand in for), else the drive's own name, else this computer."""
    dest = Path(dest)
    try:
        real = dest.resolve()
    except OSError:
        real = dest
    try:
        import studio_file
        for d in studio_file.drives():
            root = Path(d["path"])
            try:
                rel = real.relative_to(root.resolve())
            except (ValueError, OSError):
                continue
            return d["name"], [p for p in rel.parts if p not in (".", "")]
    except Exception:  # noqa: BLE001
        pass
    name = this_computer.drive_words(dest)
    if name:
        parts = dest.parts
        tail = list(parts[3:]) if len(parts) > 2 and parts[1] == "Volumes" else [p for p in parts[1:] if p not in ("\\", "/")]
        return name, tail
    try:
        rel = real.relative_to(Path.home().resolve())
        return f"This {this_computer.COMPUTER}", list(rel.parts)
    except (ValueError, OSError):
        return f"This {this_computer.COMPUTER}", [dest.name] if dest.name else []


def card_words(source):
    source = Path(source)
    name = source.name or this_computer.drive_words(source) or str(source).rstrip("\\/")
    return name


def is_card(source):
    """The top of a memory card (backup.source_kind: the same answer the backup's own records will hold)."""
    try:
        from backup import source_kind
        return source_kind(source) == "card"
    except Exception:  # noqa: BLE001
        try:
            return (Path(source) / "DCIM").is_dir()
        except OSError:
            return False


def outcome_of(line):
    """Which of SAYS a line of night.py's is, as (its key, the line without a "STOP:" or "- " before it); (None, None)."""
    s = " ".join(str(line or "").split())
    for lead in ("STOP:", "- "):
        if s.startswith(lead):
            s = s[len(lead):].strip()
    for k, start_ in SAYS.items():
        if s.startswith(start_):
            return k, s
    return None, None


_UNLISTED = {}      # a manifest's (path, time, size) -> the answer: a full card's list is a megabyte, asked for often


def unlisted_in(studio):
    """D6 (v26 drive safety). Did this backup leave something out that it could not read: a folder that would not
    list (its manifest's "unlisted"), or, in a folder of theirs, photos that were only in iCloud ("not_here", D13)? False
    when there is none, or when the list can't be looked at (then nothing is claimed about the backup anyway)."""
    try:
        f = Path(studio) / "manifest.json"
        st = f.stat()
        k = (str(f), st.st_mtime_ns, st.st_size)
        if k not in _UNLISTED:
            raw = f.read_bytes()
            m = json.loads(raw.decode("utf-8")) if b'"unlisted"' in raw or b'"not_here"' in raw else {}
            got = bool(m.get("unlisted") or m.get("not_here"))
            if len(_UNLISTED) > 2000:
                _UNLISTED.clear()
            _UNLISTED[k] = got
        return _UNLISTED[k]
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def damaged_in(studio):
    """T24 (v26 drive safety). The line to say when the Assistant has found that photos of this backup on the drive no longer
    match what came off the card, or are not there any more (settle.keep_card, the one place that answers it), else
    "". The card must then be kept, whatever the list of files says about the day they were copied."""
    try:
        import settle
        return " ".join(settle.keep_card(studio)["line"].split())
    except (Exception, SystemExit):  # noqa: BLE001  (can't be told: as before)
        return ""


def gone_from(studio):
    """Are files of this backup not on the drive any more, by what the Assistant's own steps found (settle.keep_card)?"""
    try:
        import settle
        return bool(settle.keep_card(studio)["missing"])
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def cant_read_now(studio):
    """Is the line damaged_in gives only that one of the backup's own notes can't be read this instant (settle.keep_card,
    "unread")? That passes: it is shown, and never saved as how the backup ended."""
    try:
        import settle
        return bool(settle.keep_card(studio).get("unread"))
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def settle_said(tail):
    """Which of settle.py's own stops is among the last lines of a run, as the page may say it; None when none is."""
    try:
        import settle
        known = {" ".join(settle.OUR_WORDS[k].split()) for k in SETTLE_SAYS if k in settle.OUR_WORDS}
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    for ln in reversed(tail):
        line = " ".join(str(ln).split())
        if line in known:
            return line.replace("Say go", "Press Try again").replace("say go", "press Try again")
    return None


def ensure_naming():
    """A very first backup started from a page has no Studio File yet, so no folder naming is on file, and the
    shoots would be filed with no date at all. The naming every new backup gets (studio_file.OFFERED[0]:
    "Aurora_11-22-26"; photos keep the camera's own names) is written then, exactly as the chat's first backup writes it.
    A naming already on file is never touched. The drive is NOT saved here: the page that started the backup
    does that, when Start is pressed. Settings that can't be read are not a first-timer's: they are left alone
    (T20, v26 drive safety)."""
    import studio_file
    sf = studio_file.load()
    if studio_file.cant_read():
        return False
    n = sf.setdefault("naming", {})
    if n.get("folder_pattern"):
        return False
    n.update(studio_file.OFFERED[0])
    n.pop("example", None)
    n.setdefault("file_names", studio_file.FILE_NAMES_DEFAULT)
    studio_file.save(sf)
    return True


def facts_of(p, road=None):
    """What a backup's own records say, from the job's private notes: (records folder, its name, how many shoots,
    what was set aside, how many files could not be sorted at all). All None when the records can't be found.
    road: a list that is told HOW the records were found (D18): ("session",) for the folder this job named, or
    ("list", the card's fingerprint as it is now, the card list's row) for the card list's answer."""
    from where import locate
    try:
        _, studio = locate(p["session"])
        if road is not None:
            road.append(("session",))
    except (SystemExit, KeyError, TypeError):
        # a card backed up before, on another day or under another name: the card ledger knows where
        try:
            import cards
            fp, held = cards.check(p["source"], prefer=p.get("dest"))
            _, studio = locate(held["studio"])
            if road is not None:
                road.append(("list", fp, held))
        except (Exception, SystemExit):  # noqa: BLE001
            return None, None, None, None, None

    def load(name):
        try:
            return json.loads((studio / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    name = (load("manifest.json") or {}).get("session")
    try:
        shoots = len(load("shoots.json")["shoots"])
    except (KeyError, TypeError):
        shoots = None
    aside = unsorted = None
    log = load("sort-log.json")
    try:
        if log is not None:
            undated = set(log.get("set_aside_undated") or [])
            # what is theirs or the camera's, never the computer's own hidden notes (.DS_Store, Thumbs.db)
            other = [e["from"] for e in (log.get("set_aside") or [])
                     if e["from"] not in undated and not this_computer.housekeeping_file(Path(e["from"]).name)]
            unknown = unknown_in(other)     # T3
            other = [f for f in other if f not in set(unknown)]
            if undated or other or unknown:
                aside = {"undated": len(undated), "other": len(other),
                         "kinds": sorted({Path(f).suffix.lower().lstrip(".") or "no ending" for f in other})}
                if unknown:
                    aside.update(unknown=len(unknown), unknown_kinds=sorted({Path(f).suffix.lower().lstrip(".") for f in unknown}))
        elif not shoots:
            # nothing was sorted at all (a folder of photos with no date inside them): every file is still
            # loose in the backup's own folder, and no record said so
            unsorted = len((load("manifest.json") or {}).get("files") or {}) or None
    except (KeyError, TypeError, AttributeError):
        pass
    return studio, name or Path(str(p.get("session") or "")).name, shoots, aside, unsorted


def unknown_in(files):
    """T3 (v26 drive safety). Which of these set-aside files are a photo or a clip of a kind the Assistant can't show
    (sort.unknown_kinds: the very list the sort's own line goes by). None of them when that can't be asked."""
    try:
        import sort
        return list(sort.unknown_kinds(files))
    except (Exception, SystemExit):  # noqa: BLE001
        return []


CAMERA_FILES = {"ctg", "thm", "lrv", "bdm", "cpi", "mpl"}   # as report_page.CAMERA_FILES


def said_aside(rec, aside, unsorted, folder):
    """The lines that say honestly what was not sorted into a shoot; also noted on the record."""
    lines = []
    if unsorted:
        rec["unsorted"] = unsorted
        lines.append(OUR_WORDS["unsorted"].format(n=f"{unsorted:,} file{'s' if unsorted != 1 else ''}", folder=folder))
    if aside:
        rec["set_aside"] = aside
        n = aside["undated"]
        if n:
            lines.append(OUR_WORDS["aside_undated"].format(n=f"{n:,} photo{'s' if n != 1 else ''} or video clip{'s' if n != 1 else ''}"))
        n = aside["other"]
        # v41 (Nicole, Dec 14: the ctg line "will freak people out"): a camera's own small files (a .ctg keeps its
        # photo numbers) are explained on the report in plain words, and not said on the home card at all
        if n and not (rec.get("private", {}).get("is_card") and set(aside.get("kinds") or []) <= CAMERA_FILES):
            lines.append(OUR_WORDS["aside_other"].format(n=f"{n:,} file{'s that are' if n != 1 else ' that is'}", kinds=", ".join(aside.get("kinds") or []),
                                                         was="were" if n != 1 else "was", it="they are" if n != 1 else "it is"))
        n = aside.get("unknown") or 0       # T3
        if n:
            lines.append(OUR_WORDS["aside_unknown"].format(n=f"{n:,} file{'s' if n != 1 else ''}", kinds=", ".join(aside.get("unknown_kinds") or []),
                                                           was="were" if n != 1 else "was", it="they are" if n != 1 else "it is"))
    return lines


def files_in(studio, fallback=0):
    try:
        return len(json.loads((Path(studio) / "manifest.json").read_text(encoding="utf-8")).get("files") or {}) or fallback
    except (OSError, ValueError, AttributeError):
        return fallback


def kept_card(p):
    """What this job kept of the card (or folder) it was started on, for cards.same_card and cards.made_from:
    {"key", "listing"}; a job from before the listing was kept: its key alone; None when it kept nothing."""
    if isinstance(p.get("made_from"), dict) and p["made_from"].get("key"):
        return p["made_from"]
    if isinstance(p.get("card_key"), str) and p["card_key"]:
        return {"key": p["card_key"], "listing": None}
    return None


def in_place(root, studio):
    """Are a finished backup's photos where its records say? True; False (at least one is not); None when it
    can't be told (its list can't be read, or a rename or a join of it is half done). A look at names only."""
    try:
        import second_copy
        if getattr(second_copy, "join_in_hand", None) and second_copy.join_in_hand(studio):   # the second lane's
            return None
        got = second_copy.not_in_place(root, studio)
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    if not got or not got[1]:
        return None             # None, or (0, 0): the list could not be read
    return got[0] == 0


def this_jobs(p, studio, road):
    """D18 (v26 drive safety). A job that died WITHOUT recording its own finish may be shown as Done only when
    the finished backup that was found is provably this job's doing, or a backup of this job's very card in the
    very place this job was started for with its photos still there:
      - found as the folder this job named: the card list must say that backup was made from this job's card.
        (The name alone is no proof: a card backed up from the chat the same day takes the same day's name.)
        A backup that could not read everything is never put in the card list, so for that one the card itself is
        asked (from_this_source).
      - found through the card list (a backup from before, under another name): the card in the reader now
        must be this job's card (cards.same_card), that backup must be inside the place this job was started
        for, and its photos must all be where its records say. "Can't tell" is never Done.
    Otherwise the job reads as a problem, and Try again carries on. A job whose own record reached done never
    comes here."""
    try:
        import cards
        mine = kept_card(p)
        if not mine or not road:
            return False
        if road[0][0] == "session":
            return cards.made_from(mine, studio) is True or (unlisted_in(studio) and from_this_source(p, mine, studio))
        _, fp, held = road[0]
        if not cards.same_card(mine, fp, studio=studio, root=p.get("source")):
            return False
        root = Path(held["root"])
        if not (backup_lock._same(root, p.get("dest")) or backup_lock._same(root.parent, p.get("dest"))):
            return False
        return in_place(root, studio) is True
    except (Exception, SystemExit):  # noqa: BLE001  (anything that can't be worked out is not proof)
        return False


def from_this_source(p, mine, studio):
    """The proof for a backup that is not in the card list because it could not read everything (D6, D13): the card or folder
    that is there now is the one this job was started on (cards.same_card), the backup's own records were made from
    it (backup.not_this_card: every file it copied still there at its size, three of them read), and nothing that
    can be seen on it is missing from the backup except what the backup itself says it left out. The card out, not
    answering, or anything else that can't be told: no proof."""
    import cards
    from backup import inventory, not_this_card
    src = Path(str(p.get("source") or ""))
    if not p.get("source") or not src.is_dir() or not cards.answers(src, limit=CARD_LOOK_SECONDS):
        return False
    if not cards.same_card(mine, cards.fingerprint(src)):
        return False
    m = json.loads((Path(studio) / "manifest.json").read_text(encoding="utf-8"))
    files = inventory(src)[0]
    have = {this_computer.name_key(k) for k in list(m["files"]) + [str(x) for x in m.get("not_here") or []]}
    if any(this_computer.name_key(f.relative_to(src).as_posix()) not in have for f, _ in files):
        return False
    return not_this_card(dict(m, finished=None), src, files, str(p.get("name") or "")) is None


def left_alone(rec):
    """A record that says "running" whose job has died. The job starts night.py (and the second copy) so that they
    outlive it, so the job dying is not the backup dying (Nov 23 review: the record said "stopped, press Try
    again" while the backup carried on, Try again said "already running", and when the backup finished by itself
    the record said problem for good). So: (the record as it truly stands, whether to save it).
      - the backup, or its second copy, is still at work: still "running", nothing saved
      - it finished by itself (settled, every file checked): "done", with the same lines the job would have written
      - otherwise: a problem, Try again picks it up"""
    p = rec.get("private") or {}
    info = backup_lock.running()
    if info is not None and (not info.get("source") or not p.get("source") or backup_lock._same(info.get("source"), p.get("source"))):
        return rec, False
    studio = bname = None
    road = []
    if p.get("session"):
        studio, bname, shoots, aside, unsorted = facts_of(p, road)
    whole = False
    if studio is not None and (studio / "settled.json").exists():
        for look in range(12):  # read only: a look at the record must never change a backup's own records
            try:
                m = json.loads((studio / "manifest.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                # on a PC the list can't be read for the instant a second copy puts its newer one in place (GitHub's
                # Windows machine, Dec 7: a finished backup was called stopped, and kept so): look again for a second
                time.sleep(0.1)
                continue
            try:
                files = m.get("files") or {}
                whole = (bool(m.get("finished")) and not m.get("problems") and not m.get("sample") and bool(files)
                         and all((v.get("dest") or {}).get("ok") for v in files.values()))
            except AttributeError:
                whole = False
            break
    if whole and not this_jobs(p, studio, road):
        whole = False       # D18: a finished backup was found, but nothing proves it is this job's
    kept = damaged_in(studio) if whole else ""         # (whole when it was copied; not to be called Done now)
    if kept:            # as the job itself leaves it: the report can be opened, and when files are gone Try again copies afresh
        rec.update(records=str(studio), backup=bname)
        if gone_from(studio):
            rec["gone"] = True
    if not whole or kept:
        rec.update({"state": "problem", "line": (kept and no_path(kept, p)) or OUR_WORDS["died"], "finished": now()})
        return rec, not (kept and cant_read_now(studio))
    second_ok = None
    if p.get("second"):
        try:
            import second_copy
            at = second_copy.running()
            if at and backup_lock._same(at.get("studio"), studio):
                rec.update(step="second", records=str(studio), backup=bname)
                return rec, False
            second_ok = second_copy.status(studio).get("state") == "done"
        except Exception:  # noqa: BLE001
            second_ok = False
    lines = said_aside(rec, aside, unsorted, bname)
    if second_ok is not None:
        rec["second_ok"] = second_ok
        if not second_ok:
            rec["second_line"] = OUR_WORDS["second_plain"]
            lines.append(rec["second_line"])
    if unlisted_in(studio):
        rec["unlisted"] = True
    n = files_in(studio, rec.get("total") or 0)
    rec.update(state="done", step="done", done=n, total=n, shoots=shoots, records=str(studio), backup=bname,
               line=" ".join(lines), finished=now())
    return rec, True


def blank(**kw):
    rec = {"state": "idle", "step": "copying", "done": 0, "total": 0, "card": None, "drive": None, "folders": [],
           "second": None, "shoots": None, "backup": None, "records": None, "line": "", "started": None, "finished": None}
    rec.update(kw)
    return rec


def alive():
    """Is a page-started job's process alive right now? (Its lock is held; the computer lets go when it dies.)"""
    return backup_lock.job_running() is not None


def status():
    """The job's record, true right now. A record that says "running" whose process has died is looked into here
    (left_alone): still running when the backup itself is, done when it finished by itself, otherwise a problem
    (and saved so), unless it was written a moment ago and its process is still on its way up."""
    rec = read()
    if rec is None:
        return blank()
    if rec.get("state") == "running" and not alive():
        try:
            age = (datetime.now() - datetime.fromisoformat(rec.get("started") or "")).total_seconds()
        except ValueError:
            age = 1e9
        if (rec.get("private") or {}).get("pid") or age > STARTING_SECONDS:
            again = read() or rec           # it may have finished between the two looks
            if again.get("state") == "running" and not alive():
                try:
                    again, save = left_alone(again)
                except Exception:  # noqa: BLE001  (a record that can't be worked out is a problem, never "running" for ever)
                    again.update({"state": "problem", "line": OUR_WORDS["died"], "finished": now()})
                    save = True
                if save:
                    try:
                        write(again)
                    except OSError:
                        pass
            rec = again
    if rec.get("state") == "done" and rec.get("second") and rec.get("second_ok") is False:
        rec = second_made_since(rec)
    return rec


def second_made_since(rec):
    """A backup that ended with "second copy not made", whose second copy has been made since (the report's
    button, or second_copy.py from the chat): the record says so from then on, and its "not made" line goes
    (Nov 23 review: the home card and `status --words` kept saying the copy was not made after it was, while Your
    backups said it was). Looked up in the backup's own records; anything that can't be read leaves the record
    as it is."""
    try:
        import second_copy
        from where import locate
        _, studio = locate(rec.get("records"))
        st = second_copy.status(studio)
    except (Exception, SystemExit):  # noqa: BLE001
        return rec
    if st.get("state") != "done":
        return rec
    rec = dict(rec)
    gone = rec.pop("second_line", None)
    if gone:
        rec["line"] = " ".join(str(rec.get("line") or "").replace(gone, " ").split())
    rec["second_ok"] = True
    if st.get("name"):
        rec["second"] = st["name"]              # the drive it was made on, should it be another one
    try:
        write(rec)
    except OSError:
        pass
    return rec


def for_page(rec=None):
    """The record as a page may have it: no paths (no "records", nothing under "private")."""
    rec = dict(rec if rec is not None else status())
    rec.pop("records", None)
    rec.pop("private", None)
    return rec


def unlisted_words(rec):
    """The one line for a finished backup that could not read everything (D6): a card's, or a folder's."""
    return OUR_WORDS["unlisted_folder" if (rec.get("private") or {}).get("is_card") is False else "unlisted"]


def already_words(rec):
    """What a backup that found nothing to copy says: her card was backed up already; or, when that backup could not
    read everything (D6, D13), never that there was nothing to copy."""
    if not rec.get("unlisted"):
        return OUR_WORDS["already"]
    return OUR_WORDS["already_unlisted_folder" if (rec.get("private") or {}).get("is_card") is False else "already_unlisted"]


def words(rec=None):
    """How a page-started backup stands, in a few plain lines for the chat."""
    rec = rec if rec is not None else status()
    st = rec.get("state")
    if st == "idle":
        return ["No backup has been started from the home page."]
    where = rec.get("drive") or "your drive"
    if rec.get("folders"):
        where = f"{' / '.join(rec['folders'])} on {where}"
    out = []
    if st == "running":
        step = rec.get("step")
        if step == "copying":
            out.append(f"A backup started from the home page is running: copying and checking ({rec.get('done', 0):,} of {rec.get('total', 0):,}), from {rec.get('card')} to {where}.")
        elif step == "sorting":
            out.append(f"A backup started from the home page is running: everything is copied and checked ({rec.get('total', 0):,} files), and it is sorting into shoots.")
        else:
            out.append(f"A backup started from the home page is running: the photos are backed up and checked, and the second copy is being made on {rec.get('second')}.")
    elif st == "done":
        if rec.get("already"):
            out.append(already_words(rec))
        else:
            n = rec.get("shoots")
            out.append(f"The backup started from the home page is done: {rec.get('total', 0):,} files from {rec.get('card')} copied to {where} and checked"
                       + (f", in {n} shoot{'s' if n != 1 else ''}" if n else "") + ".")
        if rec.get("unlisted"):
            out.append(unlisted_words(rec))
        if rec.get("second"):
            out.append(f"Second copy on {rec['second']}: " + ("made and checked." if rec.get("second_ok") else "not finished."))
        if rec.get("line"):
            out.append(rec["line"])
        kept = damaged_in(rec["records"]) if rec.get("records") else ""
        if kept:
            out.append(kept)
    else:
        out.append("The backup started from the home page stopped: " + (rec.get("line") or OUR_WORDS["died"]))
        args = carry_on_args(rec)
        if args:    # T4: the way the chat carries on a backup the page's watchdog stopped (no time limit on one file)
            out.append("To carry it on from the chat, run night.py with exactly these arguments (JSON), then press "
                       "Try again on the home page so its card says Done: " + json.dumps(args, ensure_ascii=False))
    if rec.get("records"):
        # N7: a backup that stopped before any report was written has none to show
        # (said only when its records can be looked at: with the drive unplugged nothing is known about a report)
        if st == "problem" and Path(str(rec["records"])).is_dir() and not has_report(rec["records"]):
            out.append(f"Its records (no report was written): {rec['records']}")
        else:
            out.append(f"Its records (for the report): {rec['records']}")
    return out


def has_report(studio):
    """N7 (v26 drive safety). Is this backup's report there to be shown (report.html in its records, the file
    serve_report.py serves)? A backup stopped by an update mid-run can have records and no report."""
    try:
        from where import locate
        try:
            _, found = locate(studio)
        except SystemExit:
            found = Path(str(studio))
        return (Path(found) / "report.html").is_file()
    except (OSError, TypeError, ValueError):
        return False


def carry_on_args(rec):
    """T4 (v26 drive safety). For a backup the page's own watchdog stopped: what night.py is run with to carry
    on that very backup from the chat (the same card, place, name and day the job used; night.py has no time
    limit on one file). None for every other record. A list of arguments, for the Assistant to quote its own
    way on a Mac or a PC; never shown on a page."""
    p = rec.get("private") if rec.get("state") == "problem" else None
    if not isinstance(p, dict) or not p.get("stopped_quiet"):
        return None
    if not all(isinstance(p.get(k), str) and p.get(k) for k in ("source", "dest", "name", "date")):
        return None
    args = ["--source", p["source"], "--dest", p["dest"], "--name", p["name"], "--date", p["date"], "--by-time", "--no-second"]
    if p.get("shoot_name"):
        args += ["--shoot-name", p["shoot_name"]]
    if p.get("with"):
        args += ["--with", p["with"]]
    if p.get("again"):
        args += ["--again"]
    if p.get("as_folder"):
        args += ["--as-folder"]
    return args


_WAITING = {}       # (the source, its DCIM folder's own time, the note's time) -> (when, the answer): the box asks, then the start


def waiting_on_assistant(source):
    """T33 (v26 drive safety). True when the chat's backup of THIS card (or folder) has stopped for the
    Assistant's look and is waiting to be carried on (backup_lock.waiting_on: a note night.py leaves, good for
    30 minutes, and only while that backup is still where it stopped). A backup started from a page would take
    it over, so none is started. False with no note, another card, or when it can't be told."""
    try:
        if not backup_lock.waiting():
            return False            # the ordinary day: one look at a small file that is not there
        src = Path(str(source))
        try:
            stamp = os.stat(src / "DCIM").st_mtime_ns
        except OSError:
            stamp = 0
        memo = (str(src), stamp, tuple(sorted(str(n.get("at")) for n in backup_lock.waiting())))
        was = _WAITING.get(memo)
        if was and time.monotonic() - was[0] < 5:
            return was[1]
        answer = backup_lock.waiting_on(src) is not None
        _WAITING.clear()
        _WAITING[memo] = (time.monotonic(), answer)
        return answer
    except (Exception, SystemExit):  # noqa: BLE001  (can't be told: as before)
        return False


CARD_LOOK_SECONDS = 10      # T9: how long Try again waits for the card to answer before it stops asking which card it is
_ANOTHER = {}               # (the card's path, its DCIM folder's own time, the stopped job's start) -> (when, the answer)


def another_card(before):
    """T9 (v26 drive safety). True when a backup of a memory card stopped and the card in the reader now is
    known NOT to be that card (cameras give every card the same name, so the path says nothing). False when it
    is that card, or when it can't be told: then everything goes on as it always did.
      - A card that is, file for file, the one the job kept (cards.same_card) is that card, whatever the backup's
        records say by now: clips turned upright in the copy no longer have the card's own hash there.
      - When the stopped backup had copied something, its own records decide (backup.not_this_card: every file
        it copied must still be on the card at the size it had, and three of them must read the same). So the
        same card with photos taken since is still that card, and its backup carries on and copies them.
      - When it had copied nothing that can be read, the card's fingerprint is compared with the one the job
        kept (cards.same_card: in the kept one's own form, so a job stopped before this update knows its card).
      - A job that kept no fingerprint and copied nothing: can't be told.
    The card is first asked whether it answers at all, by a small program of its own with a time limit, so a
    card that has gone quiet never holds a page up: that too is "can't be told"."""
    try:
        p = before.get("private") if before.get("state") == "problem" else None
        if not isinstance(p, dict) or not p.get("source") or p.get("is_card") is not True or p.get("as_folder"):
            return False
        src = Path(str(p["source"]))
        if not src.is_dir():
            return False
        try:
            stamp = os.stat(src / "DCIM").st_mtime_ns
        except OSError:
            stamp = 0
        memo = (str(src), stamp, before.get("started"))
        was = _ANOTHER.get(memo)
        if was and time.monotonic() - was[0] < 5:       # Try again asks, and the start it leads to asks again
            return was[1]
        import cards
        if not cards.answers(src, limit=CARD_LOOK_SECONDS):
            return False
        answer = _another_card(p, src, cards)
        _ANOTHER.clear()
        _ANOTHER[memo] = (time.monotonic(), answer)
        return answer
    except (Exception, SystemExit):  # noqa: BLE001  (can't be told)
        return False


def _another_card(p, src, cards):
    import record_file
    from backup import inventory, not_this_card
    m = studio = None
    if p.get("session"):
        try:
            from where import locate
            _, studio = locate(p["session"])
            state, m = record_file.look(Path(studio) / "manifest.json", dict, 0.5)
            m = m if state == "ok" else None
        except (SystemExit, OSError, TypeError):
            m = None
    mine = kept_card(p)
    fresh = cards.fingerprint(src) if mine else None
    if mine and cards.same_card(mine, fresh, studio=studio if m is not None else None, root=src):
        return False
    if m is not None:
        try:
            copied = [k for k, e in (m.get("files") or {}).items()
                      if any((e.get(label) or {}).get("ok") for label in ("dest", "second"))]
        except AttributeError:
            copied = []
        if copied:
            # "finished" is left out on purpose: a card with photos taken since a finished copy is still this
            # card (the backup's own rules then decide what becomes of the new photos, as they always did)
            return not_this_card(dict(m, finished=None), src, inventory(src)[0], str(p.get("name") or "")) is not None
    return bool(mine)


def disk_full():
    """The plain line when the computer's own disk has no room for the Assistant's records, else None (T22)."""
    try:
        import studio_file
        return studio_file.own_disk_full()
    except Exception:  # noqa: BLE001  (can't be told: as before)
        return None


def start(source, dest, second=None, shoot_name=None, as_folder=False, with_records=None, second_asked=False):
    """Start the one detached job. {"ok": True} or {"ok": False, "why": plain words}. Nothing is copied here;
    nothing on the card is read beyond whether it is there (one thing more since T9, only when a card's backup
    that stopped would be carried on: is the card in the reader that card? another_card). as_folder: it was picked as a folder ("Back up a
    folder instead"), so it is never called a memory card, whatever is inside it.
    with_records: the records of the first card's backup of this shoot ("Card 2 is in (same shoot)", her v35):
    night.py is given --with, so both cards are on one report. Each card's photos stay in their own folders.
    second_asked (D5, v26 drive safety): the second drive is in a card reader and they said yes to it in the box; the
    second copy is then made with that yes (second_copy.py --asked), instead of refusing after the backup."""
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        gate, got = backup_lock._try(START_LOCK, tries=20)
    except OSError:
        return {"ok": False, "why": disk_full() or OUR_WORDS["cant_start"]}
    if got is False:
        return {"ok": False, "why": OUR_WORDS["busy"]}
    try:
        before = status()
        if alive() or backup_lock.running() is not None or before.get("state") == "running":
            return {"ok": False, "why": OUR_WORDS["busy"]}
        full = disk_full()          # T22 (v26 drive safety): said before anything is copied, never found out at the end
        if full:
            return {"ok": False, "why": full}
        source, dest = Path(str(source)).expanduser(), Path(str(dest)).expanduser()
        if this_computer.WINDOWS:
            source, dest = this_computer.drive_root(source), this_computer.drive_root(dest)
        second = Path(str(second)).expanduser() if second else None
        try:
            if not source.is_dir():
                return {"ok": False, "why": OUR_WORDS["no_source"]}
            if not dest.is_dir():
                return {"ok": False, "why": OUR_WORDS["no_dest"]}
            if second is not None and not second.is_dir():
                return {"ok": False, "why": OUR_WORDS["no_second"]}
        except OSError:
            return {"ok": False, "why": OUR_WORDS["no_source"]}
        # T33: the chat's backup of this very card is waiting on the Assistant's look. Nothing is started (and the
        # record of the last page backup is left as it is): a second backup of the card would take that one over.
        if waiting_on_assistant(source):
            return {"ok": False, "why": OUR_WORDS["waiting_folder" if as_folder else "waiting"]}
        with_ = None
        if with_records:
            try:
                with_ = Path(str(with_records)).expanduser()
                if not (with_ / "manifest.json").is_file():
                    return {"ok": False, "why": OUR_WORDS["no_with"]}
            except OSError:
                return {"ok": False, "why": OUR_WORDS["no_with"]}
        drive, folders = place_words(dest)
        private = {"pid": None, "source": str(source), "dest": str(dest), "second": str(second) if second else None,
                   "shoot_name": " ".join(str(shoot_name or "").split()) or None, "name": None, "date": None, "session": None,
                   "is_card": False if as_folder else is_card(source), "as_folder": bool(as_folder),
                   "with": str(with_) if with_ else None}
        if second is not None and second_asked:
            private["second_asked"] = True      # (only then: every other record is what it was)
        # a Try again after a stop: the same card to the same place carries on under the same name and day
        old = before.get("private") or {}
        # (T9: never when the card in the reader is known to be another card than the one whose backup stopped.
        # That card gets a backup of its own, under its own name: it is not "the same backup carried on".)
        if before.get("state") == "problem" and old.get("name") and old.get("date") \
                and backup_lock._same(old.get("source"), source) and backup_lock._same(old.get("dest"), dest) \
                and not another_card(before):
            private["resume"] = {"name": old["name"], "date": old["date"]}
        # Back up the next card, pressed on a backup's report just before (v35): this backup goes on that report too
        # (next_card.py; the note is taken here, by the one backup that uses it). Never for a Try again's own resume.
        try:
            import next_card
            # (only by a memory card: a folder backed up meanwhile is not "card 2" of anything, and the note waits
            # for the card it was pressed for. Review of Dec 1: a folder was linked and its page said "both cards".)
            nxt = next_card.take() if private["is_card"] else None
            # (Card 2 is in (same shoot), pressed on Your backups' Done bar, names its backup itself (with_records):
            # that press is the newer word, so it wins over a note left on some report; the note is still taken,
            # so it never links a later backup.)
            if nxt and not private.get("with"):
                private["with"] = nxt["with"]
        except Exception:  # noqa: BLE001  (a note that cannot be read never stops a backup)
            pass
        if not private.get("with") and old.get("with") and private.get("resume"):
            private["with"] = old["with"]          # the same backup carried on: it still belongs with that report
        try:        # T8: which drive this backup was started for, by its own ID, so Try again never goes onto another
            from where import drive_note
            private["dest_drive"] = drive_note(dest)
        except Exception:  # noqa: BLE001  (can't be told: the settings decide, as before)
            pass
        rec = blank(state="running", step="copying", card=card_words(source), drive=drive, folders=folders,
                    second=(place_words(second)[0] if second else None), started=now(), private=private)
        write(rec)
        try:
            logs = HOME / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            with open(logs / "backup-job.log", "ab") as log:
                this_computer.popen_detached([sys.executable, str(Path(__file__).resolve()), "run"],
                                             stdin=subprocess.DEVNULL, stdout=log, stderr=log, close_fds=True)
        except OSError:
            rec.update({"state": "problem", "line": OUR_WORDS["cant_start"], "finished": now()})
            write(rec)
            return {"ok": False, "why": OUR_WORDS["cant_start"]}
        return {"ok": True}
    finally:
        try:
            this_computer.unlock(gate)
            gate.close()
        except OSError:
            pass


# ---------------------------------------------------------------- the job itself (the detached process)

class Job:
    whole_but = None            # T23: night.py's line for a whole backup that is only not on Your backups yet (night())

    def __init__(self, rec):
        self.rec = rec
        self.p = rec["private"]
        self.log_lines = []

    def save(self, **kw):
        self.rec.update(kw)
        write(self.rec)

    def problem(self, line):
        self.save(state="problem", line=line or OUR_WORDS["died"], finished=now())
        return 1

    def log(self, text):
        try:
            print(text, flush=True)      # the job's own output is its log file (~/.studio/logs/backup-job.log)
        except OSError:
            pass

    def partial(self):
        """The file being copied right now, as (how many, their sizes added up): backup.py writes each file under
        <name>.studio-partial and only then gives it its name, so while one big file copies, this number moves
        though no line is printed. (The drive's free room would be no proof: other programs change it.)"""
        n = size = 0
        try:
            for dirpath, dirnames, filenames in os.walk(self.p["session"]):
                dirnames[:] = [d for d in dirnames if d != "_studio"]
                for fn in filenames:
                    if fn.endswith(".studio-partial"):
                        try:
                            size += os.stat(os.path.join(dirpath, fn)).st_size
                            n += 1
                        except OSError:
                            pass
        except OSError:
            pass
        return n, size

    def night(self, budget=None):
        """Run night.py once, following its lines. (exit code, why-lines after a STOP, the last lines).
        Stopped by the watchdog: code "quiet"."""
        cmd = [sys.executable, "-u", str(HERE / "night.py"), "--source", self.p["source"], "--dest", self.p["dest"],
               "--name", self.p["name"], "--date", self.p["date"], "--by-time", "--no-second"]
        if self.p.get("shoot_name"):
            cmd += ["--shoot-name", self.p["shoot_name"]]
        if self.p.get("with"):
            cmd += ["--with", self.p["with"]]     # one report for both cards (night.py links them; photos stay put)
        if self.p.get("again"):
            cmd += ["--again"]
        if self.p.get("as_folder"):
            cmd += ["--as-folder"]
        if budget is not None:
            cmd += ["--budget", str(budget)]
        env = dict(os.environ, STUDIO_BACKUP_JOB=str(os.getpid()), PYTHONUNBUFFERED="1", STUDIO_BACKUP_PROGRESS=str(PROGRESS))
        self.seen_progress = None
        self.seen_beat = self.beat_at = None      # T4: the copy's own sign of life while it reads a file back
        try:
            PROGRESS.unlink()
        except OSError:
            pass
        try:
            proc = this_computer.popen_detached(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        except OSError as e:
            self.log(f"could not start night.py: {e}")
            return None, [], []
        lines = queue.Queue()

        def pump():
            try:
                for raw in iter(proc.stdout.readline, b""):
                    lines.put(raw.decode("utf-8", "replace").rstrip("\r\n"))
            except (OSError, ValueError):
                pass
            lines.put(None)
        threading.Thread(target=pump, daemon=True).start()
        why, tail, stopping, ended = [], [], False, False
        self.outcome = {}           # which of SAYS night.py said on this run -> the line itself
        self.whole_but = None
        last, part, looked = time.monotonic(), None, 0.0
        quiet = _for_tests("QUIET")
        while not ended:
            try:
                ln = lines.get(timeout=1)
            except queue.Empty:
                ln = ""
            changed = False
            if self.rec["step"] == "copying" and self.progress():
                changed = True
                last = time.monotonic()         # a photo copied and checked is progress, whatever the lines say
            if self.beat_at is not None and self.beat_at > last:
                last = self.beat_at             # T4: so is the copy saying "still reading this file back"
            while ln is not None and ln != "":
                last = time.monotonic()
                self.log(ln)
                tail = (tail + [ln])[-30:]
                kind, said = outcome_of(ln)
                if kind:
                    self.outcome[kind] = said
                if ln.startswith(WHOLE_BUT):
                    self.whole_but = ln
                m = re.match(r"\s+dest: (\d+)/(\d+) files", ln)
                if m:
                    if self.rec["step"] != "copying" or (int(m.group(1)), int(m.group(2))) != (self.rec["done"], self.rec["total"]):
                        self.rec.update(step="copying", done=int(m.group(1)), total=int(m.group(2)))
                        changed = True
                elif re.match(r"\s*1\. Already copied and verified", ln) or re.match(r"\s*([2-7])[ab]?\. ", ln):
                    if self.rec["step"] != "sorting":
                        self.rec.update(step="sorting", done=self.rec["total"] or self.rec["done"])
                        changed = True
                elif ln.startswith(SAYS["safe"]) or ln.startswith(SAYS["settled"]):
                    self.rec["already"] = True
                    changed = True
                elif ln.startswith("This card is already copied and verified"):
                    self.rec.update(step="sorting", done=self.rec["total"] or self.rec["done"])
                    changed = True
                if ln.startswith("STOP"):
                    stopping = True
                    rest = ln.split(":", 1)[1].strip() if ":" in ln and not ln.rstrip().endswith(":") else ""
                    if rest:
                        why.append(rest)
                elif stopping and ln.strip().startswith("- "):
                    why.append(ln.strip()[2:])
                try:
                    ln = lines.get_nowait()
                except queue.Empty:
                    ln = ""
            if ln is None:
                ended = True
            if changed:
                self.save()
            # the watchdog: while copying, one big file gives no line for minutes, so the file being written
            # growing counts as progress too (looked at only once the lines have gone quiet for a little while)
            if not ended:
                limit = quiet or (QUIET_COPY_SECONDS if self.rec["step"] == "copying" else QUIET_SORT_SECONDS)
                idle = time.monotonic() - last
                if self.rec["step"] == "copying" and idle > min(10, limit / 2) and time.monotonic() - looked > min(10, limit / 4):
                    looked = time.monotonic()
                    now_part = self.partial()
                    if part is not None and now_part != part:
                        last = time.monotonic()
                    part = now_part
                if time.monotonic() - last > limit:
                    self.log(f"WATCHDOG: no progress for {limit} s; stopping the backup")
                    this_computer.stop_tree(proc.pid)
                    try:
                        proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        pass
                    return "quiet", why, tail
        try:
            code = proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            this_computer.stop_tree(proc.pid)
            code = None
        return code, why, tail

    def progress(self):
        """v41: what backup.py's own count says (PROGRESS), put on the record: "done" file by file, "left" (about
        how many seconds are left, from how long the files copied so far took) and "seq" (how many files this run
        has copied, so the page knows a new photo has landed). The file it last copied and checked goes in the
        private notes only (a path is never given to a page). True when anything moved."""
        try:
            st = PROGRESS.stat()
            if self.seen_progress == (st.st_mtime_ns, st.st_size):
                return False
            self.seen_progress = (st.st_mtime_ns, st.st_size)
            info = json.loads(PROGRESS.read_text(encoding="utf-8"))
            # T4 (v26 drive safety): "beat" is a number the copy moves on every few seconds while it reads one
            # file back (one very long clip can take more than the watchdog's five minutes: no line is printed
            # and no file grows meanwhile). A beat that moved is the copy at work: the watchdog's clock starts
            # again (night()). It is not a change in the numbers, so the record is not saved for it.
            beat = info.get("beat") if isinstance(info, dict) else None
            if beat is not None and beat != self.seen_beat:
                self.seen_beat, self.beat_at = beat, time.monotonic()
            done, total, n, secs = int(info["done"]), int(info["total"]), int(info.get("n") or 0), float(info.get("secs") or 0)
        except (OSError, ValueError, KeyError, TypeError):
            return False
        moved = False
        if total and done >= (self.rec.get("done") or 0):
            moved = (done, total) != (self.rec.get("done"), self.rec.get("total"))
            self.rec.update(done=done, total=total)
        if n >= 3 and secs >= 4:
            left = max(0, int((total - done) * secs / n))
            if left != self.rec.get("left"):
                self.rec["left"] = left
                moved = True
        if n != self.rec.get("seq"):
            self.rec["seq"] = n
            moved = True
        if isinstance(info.get("last"), str) and info["last"] != self.p.get("last"):
            self.p["last"] = info["last"]
            moved = True
        return moved

    def day_folder_would_take(self, typed, date, today):
        """ours (v41 fix): would the folder the photos land in while they copy ("2026-12-14 Aurora") carry the very
        name the shoot's own folder gets at the end? It does when folders are named year first ("2026-12-14 Aurora")
        and the photos were taken today. The sort then found that name taken, by the backup's own day folder, and
        filed the shoot as "2026-12-14 Shoot 1": the name they typed was lost. True: the day folder keeps the
        weekday's name, as it had before v41, and the shoot gets its name."""
        try:
            import night
            import studio_file
            from sort import safe_folder
            naming = studio_file.load().get("naming") or {}
            if not naming.get("folder_pattern"):
                return False
            base = this_computer.safe_name(typed, limit=80, fallback="")
            shoot = safe_folder(studio_file.render(naming, typed, today))
            return night.same_name(shoot) in {night.same_name(f"{date} {base}"), night.same_name(safe_folder(f"{date} {base}"))}
        except (Exception, SystemExit) as e:  # noqa: BLE001  (then the typed name is used, as v41 has it)
            self.log(f"could not compare the day folder's name with the shoot's: {e}")
            return False

    def finished_facts(self):
        """What a finished backup's own records say (facts_of)."""
        return facts_of(self.p)

    def wait_for_a_step(self):
        """night.py has ended, but one of its steps (the copy, most likely) is still at work and holds the backup
        lock: wait for it, so the rerun never starts a second copy beside it. False when it has not let go after
        a long while with nothing moving."""
        last, part = time.monotonic(), None
        limit = _for_tests("QUIET") or QUIET_SORT_SECONDS
        while backup_lock.running() is not None:
            now_part = self.partial()
            if now_part != part:
                part, last = now_part, time.monotonic()
            if time.monotonic() - last > limit:
                return False
            time.sleep(1)
        return True

    def second_limit(self, studio):
        """T4 (v26 drive safety). How long the second copy may go without its record moving. Its record moves a file at a
        time, and one very long clip on a slow drive is written and read back in more than the ordinary ten minutes:
        it was stopped there, and stopped again at every try. So the biggest file is allowed for, at 20 MB a
        second, written and read back; under about 6 GB that is the ordinary limit, unchanged."""
        try:
            files = json.loads((Path(studio) / "manifest.json").read_text(encoding="utf-8"))["files"]
            biggest = max((int(e.get("size") or 0) for e in files.values()), default=0)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            biggest = 0
        return _for_tests("QUIET") or max(QUIET_SECOND_SECONDS, int(2 * biggest / 20_000_000))

    def second_copy(self, studio):
        """The second copy of the finished backup (second_copy.py, exactly as night.py's step 1b runs it), followed
        through its own record. (ok, plain words when it did not finish)."""
        cmd = [sys.executable, "-u", str(HERE / "second_copy.py"), str(studio), "--to", self.p["second"], "--json"]
        if self.p.get("second_asked") is True:
            cmd += ["--asked"]          # D5: their yes, given in the box, to a drive that is in a card reader
        limit = self.second_limit(studio)
        try:
            proc = this_computer.popen_detached(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError:
            return False, None
        out = []

        def pump():
            try:
                for raw in iter(proc.stdout.readline, b""):
                    out.append(raw.decode("utf-8", "replace").rstrip("\r\n"))
            except (OSError, ValueError):
                pass
        threading.Thread(target=pump, daemon=True).start()
        last, seen = time.monotonic(), None
        while proc.poll() is None:
            time.sleep(2)
            try:
                rec = json.loads((Path(studio) / "second-copy.json").read_text(encoding="utf-8"))
                now_at = (rec.get("done"), rec.get("total"), rec.get("state"))
            except (OSError, ValueError):
                now_at = None
            if now_at != seen or len(out) != getattr(self, "_n_out", 0):
                seen, last, self._n_out = now_at, time.monotonic(), len(out)
                if now_at and isinstance(now_at[0], int) and isinstance(now_at[1], int):
                    self.save(done=now_at[0], total=now_at[1])
            if time.monotonic() - last > limit:
                self.log("WATCHDOG: the second copy has not moved; stopping it")
                this_computer.stop_tree(proc.pid)
                return False, None
        for ln in out:
            self.log(ln)
        said = None
        try:
            said = json.loads(out[-1]) if out else None
        except ValueError:
            said = None
        if proc.returncode == 0:
            return True, None
        return False, no_path((said or {}).get("words"), self.p) if isinstance(said, dict) else None

    def run(self):
        import cards
        src = self.p["source"]
        if not Path(src).is_dir():
            return self.problem(OUR_WORDS["no_card"] if self.p.get("is_card") else OUR_WORDS["no_folder"])
        if not cards.answers(src):
            return self.problem(no_path(cards.QUIET_CARD.replace("say go", "press Try again")) or OUR_WORDS["quiet"])
        # A card the ledger knows is "already backed up" only when that backup is in the place picked for THIS
        # one and its photos are still there. Backed up somewhere else (another drive or folder was picked today),
        # the card is copied to the place picked: "Done" on a page names that place, so the photos must be in it
        # (Nov 23 review: nothing was copied and the new drive was named as where the photos are).
        try:
            _, held = cards.check(src, prefer=self.p["dest"])
            if held:
                root = Path(held["root"])
                here = backup_lock._same(root, self.p["dest"]) or backup_lock._same(root.parent, self.p["dest"])
                if not here:
                    self.p["again"] = True
                    self.log("this card's earlier backup is in another place; copying it to the place picked today")
        except (Exception, SystemExit) as e:  # noqa: BLE001  (then the backup's own rules decide, as before)
            self.log(f"could not look the card up in the ledger: {e}")
        # the name and the day, chosen ONCE and used for every run of this job, so a rerun carries on in the
        # same folder (night.py's own rule for a card with no name: the weekday, and the next free one if taken)
        import night
        today = datetime.now()
        date, base = today.strftime("%Y-%m-%d"), today.strftime("%A").lower() + (" card" if self.p.get("is_card") else " folder")
        # v41 (Nicole, Dec 14: "Why is the folder called that? It should be called what I told it to name it."): the
        # folder the photos land in while they copy carries the shoot's name they typed ("2026-12-14 Aurora"), not
        # "monday card". It still becomes the shoot's own folder at the end ("Aurora_12-09-26": the date is the
        # shoot's, read from the photos). A name already taken today gets the next free one ("Aurora 2").
        typed = " ".join(str(self.p.get("shoot_name") or "").split())
        if typed and this_computer.safe_name(typed, limit=80, fallback="") and not self.day_folder_would_take(typed, date, today):
            base = this_computer.safe_name(typed, limit=80, fallback="")
        session = name = None
        res = self.p.get("resume")
        try:
            if res:
                s, st, cand, clash = night.folder_for(src, self.p["dest"], res["date"], res["name"], False)
                if not clash and st is None and (s / "_studio" / "manifest.json").exists():
                    session, name, date = s, cand, res["date"]
            if session is None:
                session, _, name, clash = night.folder_for(src, self.p["dest"], date, base, True)
                if clash:
                    return self.problem(no_path(clash, self.p) or OUR_WORDS["stopped"])
        except (OSError, SystemExit) as e:
            self.log(f"could not work out the backup's folder: {e}")
            return self.problem(OUR_WORDS["no_card"] if not Path(src).is_dir() else OUR_WORDS["cant_start"])
        self.p.update(name=name, date=date, session=str(session))
        try:
            ensure_naming()
        except Exception as e:  # noqa: BLE001  (the backup still runs; its folders then carry no date)
            self.log(f"could not write the default naming: {e}")
        try:
            from backup import inventory
            total = len(inventory(Path(src))[0])
        except OSError:
            total = None
        if total == 0:
            # nothing on it at all: said in words of its own, with nothing to try again (Nov 23 review: the
            # chat's own stop line came out as "Nothing on the card to copy: your card", with Try again under it)
            self.rec["nothing"] = True
            return self.problem(OUR_WORDS["empty_card"] if self.p.get("is_card") else OUR_WORDS["empty_folder"])
        total = total or 0
        # which card this is (the card ledger's own fingerprint), so a page can tell this card from the next one
        # put in: cameras give every card the same name
        # D9, D18 (v26 drive safety): "made_from" keeps the key and, beside it, the listing (every file's path and
        # size), for a card or a folder. "card_key" stays what it was, for a card only: the page reads it.
        try:
            fp = cards.fingerprint(src)
        except (Exception, SystemExit):  # noqa: BLE001
            fp = None
        self.p["made_from"] = cards.kept(fp) if fp else None
        if self.p.get("is_card"):
            self.p["card_key"] = cards.key(fp) if fp else None
        self.save(total=total, backup=session.name)

        code, why, tail = None, [], []
        for attempt in range(RERUNS + 1):
            code, why, tail = self.night(budget=_for_tests("BUDGET") if attempt == 0 else None)
            if code in (0, 1, 2, "quiet"):
                break
            self.log(f"night.py ended with {code}; " + ("running it again, same name" if attempt < RERUNS else "not running it again"))
            if attempt < RERUNS and backup_lock.running() is not None:
                self.log("one of its steps is still at work; waiting for it before running again")
                if not self.wait_for_a_step():
                    code = "held"
                    break
        studio, bname, shoots, aside, unsorted = self.finished_facts()
        if studio is not None:
            self.rec.update(records=str(studio), backup=bname)
        if code == "quiet":
            self.p["stopped_quiet"] = True          # T4: `status --words` then says how the chat carries it on
            return self.problem(OUR_WORDS["quiet"] + " " + OUR_WORDS["quiet_chat"])
        if code == "held":
            return self.problem(OUR_WORDS["still_going"])
        whole_but = None
        if code == 1 and self.whole_but and studio is not None:
            # T23 (v26 drive safety): every photo is copied, checked and in its folder; only the list of shoots could
            # not be saved. Finished, with night.py's own line, and the second copy is still made.
            code, whole_but = 0, no_path(self.whole_but, self.p)
        # D8, D17, T34 (v26 drive safety): nothing was copied, and nothing here may read as "Done. Every photo
        # checked.": the card says night.py's own line. (Damaged ends with exit 0: the backup is there, and copies of
        # it are not what they were. No second copy is made of it, and Try again would only say the same again.)
        told = getattr(self, "outcome", {}) if code in (0, 2) else {}
        for kind in ("damaged", "cant_tell", "join"):
            if kind in told:
                if kind == "damaged":
                    self.rec["damaged"] = True
                return self.problem(no_path(told[kind], self.p) or OUR_WORDS["stopped"])
        if code == 2:
            said = [w for w in (no_path(x, self.p) for x in why) if w]
            # (N7, v26 drive safety: a step whose own file was taken away by an update mid-run ends with a 2 and no
            # reason. With photos already copied, "it stopped before it started copying" was not true.)
            return self.problem(" ".join(said)[:600] if said else OUR_WORDS["died" if self.rec.get("done") else "stopped"])
        if code == 1:
            # T24, T25: photos on the drive that may be damaged, or the last step's own reason, before "see the report"
            told_why = (damaged_in(studio) if studio is not None else "") or settle_said(tail)
            if studio is not None and gone_from(studio):
                self.rec["gone"] = True     # (Try again then copies the card afresh: the page never says it won't)
            if told_why:
                return self.problem(no_path(told_why, self.p) or OUR_WORDS["problem"])
            last = next((w for w in (no_path(x, self.p) for x in reversed(tail) if "Close it and say go" in x) if w), None)
            # (N7: "See the report" is only said when there is one; an update mid-run can leave none)
            return self.problem(last.replace("say go", "press Try again") if last
                                else OUR_WORDS["problem"] if studio is not None and has_report(studio) else OUR_WORDS["problem_no_report"])
        if code != 0:
            # (3 again after the second try: a rename, a join or a clip being turned was still at work; said as it is)
            return self.problem((settle_said(tail) if code == 3 else None) or OUR_WORDS["died"])
        if studio is None:
            return self.problem(OUR_WORDS["died"])
        lines = []
        if "unlisted" in told or unlisted_in(studio):
            self.rec["unlisted"] = True         # D6: never "Every photo checked", never "safe to format"
        if self.rec.get("already"):
            lines.append(already_words(self.rec))
        lines += said_aside(self.rec, aside, unsorted, bname)
        if whole_but:
            lines.append(whole_but)
        self.save(step="sorting", shoots=shoots, done=self.rec["total"] or self.rec["done"], line=" ".join(lines))
        if self.p.get("second"):
            self.save(step="second", done=0)
            ok, said = self.second_copy(studio)
            self.rec["second_ok"] = bool(ok)
            if not ok:
                self.rec["second_line"] = OUR_WORDS["second_missed"].format(why=said) if said else OUR_WORDS["second_plain"]
                lines.append(self.rec["second_line"])
        # the numbers on a finished record are the BACKUP's: every file copied and checked. How far a second copy
        # got is said in words (second_line), never as "0 of 10" on a card that says Done.
        n = files_in(studio, self.rec["total"] or self.rec["done"])
        self.save(state="done", step="done", done=n, total=n, line=" ".join(lines), finished=now())
        return 0


def run_job():
    """The detached process. Holds the job's lock for its whole life."""
    this_computer.utf8_output()
    time.sleep(_for_tests("LATE") or 0)   # ours (v22 ci), tests only: a job slow to come up, as on a busy PC
    f, got = backup_lock._try(backup_lock.JOB_LOCK)
    if got is False:
        return 0                    # another job is already at work: this one was never needed
    rec = read()
    if not rec or rec.get("state") != "running" or not isinstance(rec.get("private"), dict):
        return 0
    rec["private"]["pid"] = os.getpid()
    write(rec)
    this_computer.awake_while()     # the computer stays awake for as long as this job runs
    job = Job(rec)
    try:
        time.sleep(_for_tests("PAUSE") or 0)
        return job.run()
    except BaseException as e:  # noqa: BLE001  (whatever happens, the record never stays "running")
        try:
            job.log(f"the job broke: {e.__class__.__name__}: {e}")
            job.problem(OUR_WORDS["died"])
        except Exception:  # noqa: BLE001
            pass
        return 1


def main():
    ap = argparse.ArgumentParser(description="A backup started from a page: one detached job that runs night.py --by-time.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--source", required=True, help="the memory card, or a folder to back up instead")
    s.add_argument("--dest", required=True, help="the exact folder backups go in (used as given)")
    s.add_argument("--second", default=None, help="a drive or folder for a second copy, made after the backup")
    s.add_argument("--shoot-name", default=None, help="the shoot's name; used only when the card holds exactly one shoot")
    s.add_argument("--as-folder", action="store_true", help="it was picked as a folder, whatever is inside it: never called a memory card")
    st = sub.add_parser("status")
    st.add_argument("--words", action="store_true", help="a few plain lines instead of JSON")
    st.add_argument("--page", action="store_true", help="the record as a page may have it: no paths")
    sub.add_parser("run")           # the detached job itself; started by `start`, never by hand
    a = ap.parse_args()
    this_computer.utf8_output()
    if a.cmd == "start":
        got = start(a.source, a.dest, a.second, a.shoot_name, as_folder=a.as_folder)
        print(json.dumps(got, ensure_ascii=False), flush=True)
        return 0 if got.get("ok") else 2
    if a.cmd == "status":
        rec = status()
        if a.words:
            print("\n".join(words(rec)), flush=True)
        else:
            print(json.dumps(for_page(rec) if a.page else rec, ensure_ascii=False), flush=True)
        return 0
    return run_job()


if __name__ == "__main__":
    sys.exit(main())
