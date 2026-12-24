#!/usr/bin/env python3
"""ONE backup at a time on this computer (Nov 23), whoever starts it: the chat (night.py run by the Assistant)
or a page (backup_job.py, started from the home page). night.py takes this lock before it copies a byte and
holds it for as long as it runs; a second start says "A backup is already running." and changes nothing.

Why: night.py and backup.py took no lock. Two runs on one card would write the same .studio-partial files and
save the same manifest over each other, and two cards started in the same minute could race for the next free
folder name of the day.

The lock is the computer's own file lock (this_computer.try_lock, as second_copy.py's): the computer lets go of
it by itself when its holder dies, so a backup that was killed never leaves the next one locked out. A small
note beside it says who holds it (never shown on a page as it is: it holds paths).

    python3 backup_lock.py            says whether a backup is running (one line), exit 0 no, 3 yes

Also here (T33, v26 drive safety): the note a chat backup leaves when it stops for the Assistant's look
(note_waiting, clear_waiting, waiting_on), so a backup started from the home page never takes it over meanwhile.

Nothing here touches a card or a drive.
"""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import record_file  # noqa: E402  (one way to save a record whole, and one way to read one back)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LOCK = HOME / "backup.lock"                  # held by night.py for as long as it runs
RUNNING = HOME / "backup.running.json"       # who holds it: {pid, source, name, started}
JOB_LOCK = HOME / "backup-job.lock"          # held by a page-started job (backup_job.py) for its whole life
JOB = HOME / "backup-job.json"               # that job's record (backup_job.py writes it)

BUSY = "A backup is already running."        # the one line a second start gets, from the chat or a page
BUSY_CARD = "A backup is still running from this card. It won't be long."   # ours, a draft: eject_card.py says it

_held = []                                   # the open lock files of this process (kept so they are not let go of)


def _read(path):
    try:
        got = json.loads(Path(path).read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def write_whole(path, obj):
    """A record written whole or not at all: a scratch name of our own, then put in place."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()        # our own scratch copy, never the real file
        except OSError:
            pass
        raise


def _try(path, tries=10):
    """Take the lock at `path` for this process. (file, True) held; (None, False) another program holds it;
    (file, None) this computer or drive has no such locks. A look by someone else (held()) takes the lock for an
    instant, so a refusal is asked again for a second before it is believed (as second_copy.py does)."""
    HOME.mkdir(parents=True, exist_ok=True)
    f = open(path, "a+", encoding="utf-8")
    got = this_computer.try_lock(f)
    for _ in range(tries):
        if got is not False:
            break
        time.sleep(0.1)
        got = this_computer.try_lock(f)
    if got is False:
        f.close()
        return None, False
    return f, got


def held(path, note=None):
    """Is the lock at `path` held by a living program right now? Asked by trying it for an instant. Where this
    computer has no such lock, the holder's own number in the note beside it is asked instead."""
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(path, "a+", encoding="utf-8") as f:
            got = this_computer.try_lock(f, shared=True)
            if got:
                this_computer.unlock(f)
                return False
            if got is None:
                info = _read(note) if note else None
                return bool(info) and bool(this_computer.still_running(info.get("pid")))
            return True
    except OSError:
        return False


def take(source=None, name=None):
    """night.py's own call, before anything is written: True when this process now holds the one backup lock
    (it keeps it until it ends, however it ends); False when another backup is running. With no locks on this
    computer, the note's own process number decides."""
    f, got = _try(LOCK)
    if got is False:
        return False
    if got is None:
        info = _read(RUNNING)
        if info and info.get("pid") != os.getpid() and this_computer.still_running(info.get("pid")):
            f.close()
            return False
    _held.append(f)
    try:
        write_whole(RUNNING, {"pid": os.getpid(), "source": str(source) if source else None, "name": name,
                              "started": datetime.now().isoformat(timespec="seconds")})
    except OSError:
        pass                    # the lock itself is what counts; the note only says whose it is
    return True


def for_a_step():
    """What night.py adds when it starts one of its steps (the copy, the sort, the settle...), so the step holds
    the one backup lock too: {"pass_fds": (...)} for subprocess. A Mac's lock belongs to the open lock file, and a
    step that is handed that open file keeps the lock for as long as it lives. Why (Nov 23 review): night.py
    alone held the lock, so when only night.py was killed its copy carried on with the lock free, and the next
    backup started a second copy into the same folder at the same moment, the very case the lock is for.
    A PC's lock cannot be handed on (and subprocess has no pass_fds there): {} there, a gap that is named."""
    if this_computer.WINDOWS:
        return {}
    fds = []
    for f in _held:
        try:
            fds.append(f.fileno())
        except (OSError, ValueError):
            pass
    return {"pass_fds": tuple(fds)} if fds else {}


def let_go():
    """Give the lock back before the process ends (the tests' own use; a process that ends lets go by itself)."""
    while _held:
        f = _held.pop()
        try:
            this_computer.unlock(f)
            f.close()
        except OSError:
            pass


def running():
    """The backup running on this computer right now ({pid, source, name, started}), or None."""
    if not held(LOCK, RUNNING):
        return None
    return _read(RUNNING) or {}


def job_running():
    """The page-started job that is alive right now (its record), or None."""
    if not held(JOB_LOCK, JOB):
        return None
    return _read(JOB) or {}


STARTING_SECONDS = 30   # as backup_job.STARTING_SECONDS: a job record this fresh with no process yet is on its way up


def job_starting():
    """# ours (v22 ci) A page-started job that has been started (its record says running) whose process has not
    yet taken its lock: Start was pressed a moment ago and the job is still on its way up (a PC can take a second
    or more to start it). It counts as a backup running, so "backup now" in the chat in that moment is refused
    instead of starting its own copy and leaving the page's job to stop with "A backup is already running."
    Found on GitHub's Windows machine. A record older than STARTING_SECONDS with no process is a job that never
    came up, and does not count (backup_job.status() says so)."""
    rec = _read(JOB)
    if not rec or rec.get("state") != "running":
        return None
    if (rec.get("private") or {}).get("pid"):
        return None                       # it has its process: job_running() says whether it is alive
    try:
        age = (datetime.now() - datetime.fromisoformat(rec.get("started") or "")).total_seconds()
    except (TypeError, ValueError):
        return None
    return rec if -5 <= age <= STARTING_SECONDS else None


def _same(a, b):
    if not a or not b:
        return False
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return str(a) == str(b)


BEING_MADE = "This backup is still being made. Try this again when it's done."   # ours, a draft: a rename or a join says it


def working_on(studio):
    """True while a backup is running right now that may still be working on THIS backup's folders (a rename or a
    join asks before it moves anything, Nov 23: the report's Rename and the Name your shoots page can be reached
    while a page-started backup is still sorting or putting its shoots away). A backup that has settled is
    finished with its folders, so a backup of another card never holds up a rename of an older one. One that has
    not settled counts as this one unless the running backup plainly has another name."""
    try:    # a page-started job that is alive and is about this very backup: between its steps too (the moment
        # after the shoots are put away and before its second copy has begun, when nothing else holds a lock)
        job = job_running()
        session = ((job or {}).get("private") or {}).get("session")
        if job is not None and session:
            mine = Path(studio)
            mine = mine.parent.name if mine.name == "_studio" else mine.name
            if mine and mine == Path(session).name:
                return True
    except (OSError, TypeError, ValueError):
        pass
    info = running()
    if info is None:
        return False
    try:
        studio = Path(studio)
        if (studio / "settled.json").exists():
            return False
        name = " ".join(str(info.get("name") or "").split())
        mine = studio.parent.name if studio.name == "_studio" else studio.name
        if name and mine and not (mine == name or mine.endswith(" " + name)):
            return False
    except OSError:
        pass
    return True


def reading_card(card):
    """True while a backup is running that was started on this very card (eject_card.py asks before it lets go):
    night.py itself, or a page-started job between two of its steps. A backup whose note cannot be read just now
    counts as reading it: wait."""
    info = running()
    if info is not None and (not info.get("source") or _same(info.get("source"), card)):
        return True
    job = job_running()
    if job is None:
        job = job_starting()      # ours (v22 ci): Start pressed a moment ago, its job still coming up
    src = ((job or {}).get("private") or {}).get("source")
    if job is not None and (not src or _same(src, card)):
        return True
    return False


# ---------------------------------------------------------------- a chat backup waiting for the Assistant's look
#
# T33 (v26 drive safety). The chat's "backup now" (night.py) copies and checks the card, then stops and lets go
# of the backup lock while the Assistant looks at the contact sheet (exit 4) or picks the first-look photos
# (exit 7). In that minute nothing said a backup of this card was in hand: Start on the home page began a backup
# of the same card and took the waiting one over (the Assistant's names dropped, a stray folder; with unlucky
# timing, every run after it ended in an error). So night.py leaves a small note here as it stops for the look
# and takes it away when it carries on; a page-started backup of the SAME card is not started while the note
# is fresh, and says how to carry on. The note is the Assistant's own (it holds paths: never shown on a page).

WAITING = HOME / "backup-waiting.json"       # {"waiting": [{"source", "card", "studio", "session", "at"}, ...]}
WAITING_LOCK = HOME / "backup-waiting.lock"
WAITING_SECONDS = 30 * 60   # a note older than this is ignored: the look takes a few minutes; after that a page
#                             backup of the card goes ahead and finishes it by itself, as it always did
WAITING_MOST = 8            # notes kept at once (one per backup that is waiting)


def _session_of(studio):
    """The backup's own folder for a records folder inside it (<backup>/_studio), else the path as given."""
    p = Path(str(studio))
    return p.parent if p.name == "_studio" else p


def _fresh_note(n, now=None):
    try:
        age = ((now or datetime.now()) - datetime.fromisoformat(str(n["at"])[:19])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return False
    return -60 <= age <= WAITING_SECONDS


def _notes():
    """Every note on file that is a note at all (fresh or not). A file that can't be read: none."""
    try:
        state, got = record_file.look(WAITING, dict, 0.3)
    except OSError:
        return []
    if state != "ok":
        return []
    return [n for n in (got.get("waiting") or []) if isinstance(n, dict) and n.get("studio")] if isinstance(got.get("waiting"), list) else []


def _save_notes(notes):
    """The notes written whole; no notes left: the file is taken away (it is the Assistant's own small note)."""
    if notes:
        record_file.write_whole(WAITING, {"waiting": notes[-WAITING_MOST:]}, prev=False, sync=False, indent=1, ensure_ascii=False)
        return
    try:
        WAITING.unlink()
    except OSError:
        pass


def note_waiting(studio, source=None, fingerprint=None, *_rest, **_more):
    """night.py's call as it stops for the Assistant's look (exit 4 or 7): this backup (`studio`: its records
    folder, or the backup's own folder) of this card or folder (`source`) is waiting, and is carried on by
    running the same command again. Kept: the card's path, what tells the card again later (cards.kept: its key
    and its listing; worked out here from the card when no `fingerprint` is handed in, only if the card answers
    within a few seconds), the backup's folder, and when. True when the note is on file. Never raises, and
    never holds a backup up: a note that can't be written is simply not there (everything is then as before)."""
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        card = None
        if source:
            try:
                import cards
                fp = fingerprint
                if not isinstance(fp, dict) and Path(str(source)).is_dir() and cards.answers(source, limit=10):
                    fp = cards.fingerprint(source)
                card = cards.kept(fp) if isinstance(fp, dict) else None
            except (Exception, SystemExit):  # noqa: BLE001  (then the note says where the card was, and no more)
                card = None
        note = {"source": str(source) if source else None, "card": card, "studio": str(studio),
                "session": str(_session_of(studio)), "at": datetime.now().isoformat(timespec="seconds")}
        with record_file.held(WAITING_LOCK, wait=3.0) as got:
            if got is False:
                return False
            keep = [n for n in _notes() if _fresh_note(n) and not _same(n.get("session"), note["session"])]
            _save_notes(keep + [note])
        return True
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def clear_waiting(studio=None, source=None, *_rest, **_more):
    """night.py's call when it carries a backup on (or anyone's, once the look is done): the note about this
    backup goes. With `studio` (its records folder, or the backup's own folder): that backup's note alone, never
    another's, whatever `source` says (cameras give every card the same name, so card 2's backup in the same
    reader would take away card 1's note: the review). With only the card or folder (`source`, or handed over in the
    first place): the notes about that path, except one that kept its card's fingerprint when the card there now
    is known to be another. With neither: every note. Notes that have gone stale go too.
    Returns how many notes were taken away. Never raises."""
    try:
        if not WAITING.exists():
            return 0
        with record_file.held(WAITING_LOCK, wait=3.0) as got:
            if got is False:
                return 0
            notes = _notes()

            def by_backup(n):
                return _same(n.get("session"), _session_of(studio)) or _same(n.get("studio"), studio)

            def by_card(n):
                return _same(n.get("source"), card) and not other_card(n)
            card = studio if studio is not None else source
            fresh = []

            def other_card(n):
                if not (isinstance(n.get("card"), dict) and n["card"].get("key")):
                    return False
                import cards
                if not fresh:
                    try:
                        fresh.append(cards.fingerprint(card) if Path(str(card)).is_dir() and cards.answers(card, limit=10) else None)
                    except (Exception, SystemExit):  # noqa: BLE001
                        fresh.append(None)
                return isinstance(fresh[0], dict) and not cards.same_card(n["card"], fresh[0])
            if studio is None and source is None:
                gone_ = list(notes)
            else:
                gone_ = [n for n in notes if studio is not None and by_backup(n)] or [n for n in notes if by_card(n)]

            def meant(n):
                return any(n is g for g in gone_)
            keep = [n for n in notes if _fresh_note(n) and not meant(n)]
            gone = len([n for n in notes if meant(n)])
            if len(keep) != len(notes):
                _save_notes(keep)
            return gone
    except (Exception, SystemExit):  # noqa: BLE001
        return 0


def _still_waiting(n):
    """Is the backup a note names still where it was when it stopped for the look? Once it has been carried on
    and put away, its day folder is gone (its records moved into the hidden .studio folder beside the shoots),
    so a note that was never taken away stops counting by itself. A drive that is not plugged in: not waiting."""
    try:
        for st in (Path(str(n["studio"])), Path(str(n["studio"])) / "_studio"):     # the records folder, or the backup's own
            if st.is_dir() and (st / "manifest.json").exists():
                return not (st / "settled.json").exists()
        return False
    except (KeyError, TypeError, OSError):
        return False


def waiting():
    """The notes that count right now: fresh (WAITING_SECONDS), and their backup still waiting where it was."""
    try:
        if not WAITING.exists():
            return []
        return [n for n in _notes() if _fresh_note(n) and _still_waiting(n)]
    except (Exception, SystemExit):  # noqa: BLE001
        return []


def waiting_on(source, fingerprint=None):
    """T33. The note of a chat backup of THIS card (or folder) that is waiting on the Assistant's look right
    now, or None. Cameras give every card the same name, so the path alone is not the card:
      - a note that kept the card's fingerprint: the card (or folder) at `source` now must be that one
        (cards.same_card, in the note's own form). `fingerprint` is the fresh one when the caller has it; else it
        is taken here, only when a note is there at all, and only if the card answers within a few seconds.
        Can't be told (the card does not answer): None, and everything goes on as it always did.
      - a note with no fingerprint: the same path is taken for the same card.
    Never raises."""
    try:
        notes = waiting()
        if not notes or not source:
            return None
        fp = fingerprint if isinstance(fingerprint, dict) else None
        asked = fp is not None
        for n in notes:
            if isinstance(n.get("card"), dict) and n["card"].get("key"):
                import cards
                if not asked:
                    asked = True
                    try:
                        if Path(str(source)).is_dir() and cards.answers(source, limit=10):
                            fp = cards.fingerprint(source)
                    except (Exception, SystemExit):  # noqa: BLE001
                        fp = None
                if fp is not None and cards.same_card(n["card"], fp):
                    return n
            elif _same(n.get("source"), source):
                return n
        return None
    except (Exception, SystemExit):  # noqa: BLE001
        return None


if __name__ == "__main__":
    this_computer.utf8_output()
    busy = running() is not None or job_running() is not None
    print(BUSY if busy else "No backup is running.", flush=True)
    sys.exit(3 if busy else 0)
